// ZedBoard VP harness for the robustness self-test firmware (sw/zedboard_selftest_app.c).
// Runs the unmodified self-test C code + the real hardware driver path against the
// Verilator --sc RTL co-simulation of zedboard_npu_subsys. AXI-Lite SLVERR / bus errors
// are delivered to the firmware's data-abort bookkeeping exactly like the ARM handler does
// (expected -> counted, unexpected -> reported as a CPU exception).
#include "zedboard_vp.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

namespace zedboard_vp {
struct ArmCortexA9Context {
    tlm_utils::simple_initiator_socket<struct SelftestCpu>* socket = nullptr;
    ZynqDdr3Target*        ddr      = nullptr;
    ZynqScuGicTarget*      gic      = nullptr;
    ZynqGlobalTimerTarget* gtimer   = nullptr;
    ZynqUart1Target*       uart     = nullptr;
    ZynqSlcrAfiTarget*     slcr_afi = nullptr;
    bool                   cpsr_i_masked = true;
    uint64_t               bus_errors = 0;
    uint64_t               unexpected_bus_errors = 0;
    std::chrono::steady_clock::time_point last_host_tp = std::chrono::steady_clock::now();

    // The global timer follows simulated time only. (vp_main adds host wall time for CPU work,
    // but here that would also count the Verilator run time of long PL jobs and trip the
    // firmware's 2 s job timeouts on jobs that take ~50 ms on the board.)
    void sync_host_compute_time() { last_host_tp = std::chrono::steady_clock::now(); }
    void wait_sc(const sc_core::sc_time& t) {
        sync_host_compute_time();
        sc_core::wait(t > sc_core::SC_ZERO_TIME ? t : sc_core::SC_ZERO_TIME);
        last_host_tp = std::chrono::steady_clock::now();
    }
};
static ArmCortexA9Context g_cpu_ctx;
} // namespace zedboard_vp

extern "C" void zb_c_irq_handler(void);
extern "C" void _zb_jtag_done(void) {}
static void st_vp_bus_error(uint32_t addr, bool is_write);

static void* vp_dma_ptr(uint32_t phys_addr) { return zedboard_vp::g_cpu_ctx.ddr->phys_ptr(phys_addr); }

static uint32_t vp_tlm_access(uint32_t addr, uint32_t val, bool wr) {
    auto& ctx = zedboard_vp::g_cpu_ctx;
    ctx.sync_host_compute_time();
    unsigned char buf[4] = {static_cast<unsigned char>(val), static_cast<unsigned char>(val >> 8),
                            static_cast<unsigned char>(val >> 16), static_cast<unsigned char>(val >> 24)};
    tlm::tlm_generic_payload tx;
    sc_core::sc_time delay = sc_core::SC_ZERO_TIME;
    tx.set_command(wr ? tlm::TLM_WRITE_COMMAND : tlm::TLM_READ_COMMAND);
    tx.set_address(addr);
    tx.set_data_ptr(buf);
    tx.set_data_length(4);
    tx.set_streaming_width(4);
    tx.set_byte_enable_ptr(nullptr);
    tx.set_dmi_allowed(false);
    tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);
    (*ctx.socket)->b_transport(tx, delay);
    if (delay > sc_core::SC_ZERO_TIME) ctx.wait_sc(delay);
    if (tx.get_response_status() != tlm::TLM_OK_RESPONSE) {
        ++ctx.bus_errors;
        st_vp_bus_error(addr, wr);
        return 0u;
    }
    return static_cast<uint32_t>(buf[0]) | (static_cast<uint32_t>(buf[1]) << 8) |
           (static_cast<uint32_t>(buf[2]) << 16) | (static_cast<uint32_t>(buf[3]) << 24);
}

static void vp_arm_asm_hook(const char* asm_str) {
    auto& ctx = zedboard_vp::g_cpu_ctx;
    if (std::strstr(asm_str, "wfi") != nullptr) {
        ctx.sync_host_compute_time();
        while (!ctx.gic->is_cpu_irq_pending()) sc_core::wait(ctx.gic->irq_asserted_ev);
        ctx.last_host_tp = std::chrono::steady_clock::now();
        ctx.cpsr_i_masked = false;
        if (ctx.gic->is_cpu_irq_pending()) zb_c_irq_handler();
        if (std::strstr(asm_str, "cpsid i") != nullptr) ctx.cpsr_i_masked = true;
        return;
    }
    if (std::strstr(asm_str, "cpsid i") != nullptr) {
        ctx.cpsr_i_masked = true;
    } else if (std::strstr(asm_str, "cpsie i") != nullptr) {
        ctx.cpsr_i_masked = false;
        if (ctx.gic && ctx.gic->is_cpu_irq_pending()) zb_c_irq_handler();
    }
}

struct zb_jtag_mailbox;
struct VpMmioAddr {
    uint32_t addr;
    uint32_t slot = 0;
    bool     is_mmio_write = false;
    VpMmioAddr(uint32_t a) : addr(a) {}
    operator void*() const { return vp_dma_ptr(addr); }
    operator volatile struct zb_jtag_mailbox*() const {
        return reinterpret_cast<volatile struct zb_jtag_mailbox*>(vp_dma_ptr(addr));
    }
    operator volatile const uint32_t*() {
        if (addr >= zedboard_vp::kDmaWindowFirst && addr <= zedboard_vp::kDmaWindowLast)
            return reinterpret_cast<volatile const uint32_t*>(vp_dma_ptr(addr));
        slot = vp_tlm_access(addr, 0u, false);
        return &slot;
    }
    operator volatile uint32_t*() {
        if (addr >= zedboard_vp::kDmaWindowFirst && addr <= zedboard_vp::kDmaWindowLast)
            return reinterpret_cast<volatile uint32_t*>(vp_dma_ptr(addr));
        is_mmio_write = true;
        return &slot;
    }
    ~VpMmioAddr() { if (is_mmio_write) (void)vp_tlm_access(addr, slot, true); }
};

#define uintptr_t VpMmioAddr
#define __asm__
#define __volatile__(...) vp_arm_asm_hook(#__VA_ARGS__)
#define main zedboard_selftest_main
#include "zedboard_npu_driver.c"
#include "zedboard_selftest_app.c"
#undef main
#undef __volatile__
#undef __asm__
#undef uintptr_t

static void st_vp_bus_error(uint32_t addr, bool is_write) {
    if (st_abort_expect) {
        st_abort_count = st_abort_count + 1u;
        st_abort_last_fsr = is_write ? 0x1C06u : 0x1008u;
        return;
    }
    ++zedboard_vp::g_cpu_ctx.unexpected_bus_errors;
    std::printf("\n!!! UNEXPECTED BUS ERROR (%s 0x%08X) - on the board this is a CPU data abort !!!\n",
                is_write ? "write" : "read", addr);
}

namespace zedboard_vp {
struct SelftestCpu : sc_core::sc_module {
    tlm_utils::simple_initiator_socket<SelftestCpu> m_axi_gp0{"m_axi_gp0"};
    int exit_code = 1;
    SC_HAS_PROCESS(SelftestCpu);
    explicit SelftestCpu(sc_core::sc_module_name n) : sc_core::sc_module(n) {
        g_cpu_ctx.socket = &m_axi_gp0;
        SC_THREAD(cpu_thread);
    }
    void cpu_thread() {
        g_cpu_ctx.last_host_tp = std::chrono::steady_clock::now();
        int rc = zedboard_selftest_main();
        const auto* mb = reinterpret_cast<const zb_jtag_mailbox*>(vp_dma_ptr(kJtagMailboxAddr));
        std::printf("\n[VP selftest] firmware rc=%d | mailbox state=%u stage=%u tests=%u passed=%u failed=%u "
                    "SLVERR caught=%u | bus errors=%llu (unexpected %llu) | DMA 4K violations=%llu\n",
                    rc, mb->state, mb->stage, mb->progress, mb->mlp_ok, mb->mismatches, mb->gemm256_cyc,
                    static_cast<unsigned long long>(g_cpu_ctx.bus_errors),
                    static_cast<unsigned long long>(g_cpu_ctx.unexpected_bus_errors),
                    static_cast<unsigned long long>(g_cpu_ctx.ddr->boundary_4k_violations));
        exit_code = (rc == 0 && mb->state == 2u && g_cpu_ctx.unexpected_bus_errors == 0u &&
                     g_cpu_ctx.ddr->boundary_4k_violations == 0u) ? 0 : 1;
        sc_core::sc_stop();
    }
};
} // namespace zedboard_vp

int sc_main(int, char*[]) {
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    zedboard_vp::SelftestCpu cpu("arm_cortex_a9_core0");
    zedboard_vp::ZynqAxiInterconnect bus("zynq_axi_interconnect");
    zedboard_vp::ZynqSlcrAfiTarget   slcr_afi("zynq_slcr_afi_hp0");
    zedboard_vp::ZynqDdr3Target      ddr("zynq_ddr3_16mib", &slcr_afi);
    zedboard_vp::ZynqUart1Target     uart1("zynq_uart1");
    zedboard_vp::ZynqGlobalTimerTarget gtimer("arm_global_timer");
    zedboard_vp::ZynqScuGicTarget    gic("arm_scugic");
    sc_core::sc_signal<bool>     irq_f2p_61{"irq_f2p_61"};
    sc_core::sc_signal<uint32_t> leds_sig{"leds_sig"};

    cpu.m_axi_gp0.bind(bus.cpu_target);
    bus.ddr_init.bind(ddr.cpu_socket);
    bus.uart_init.bind(uart1.socket);
    bus.slcr_afi_init.bind(slcr_afi.socket);
    bus.gic_init.bind(gic.socket);
    bus.gtimer_init.bind(gtimer.socket);
    gic.irq_f2p_61(irq_f2p_61);

    zedboard_vp::g_cpu_ctx.ddr      = &ddr;
    zedboard_vp::g_cpu_ctx.gic      = &gic;
    zedboard_vp::g_cpu_ctx.gtimer   = &gtimer;
    zedboard_vp::g_cpu_ctx.uart     = &uart1;
    zedboard_vp::g_cpu_ctx.slcr_afi = &slcr_afi;

    zedboard_vp::ZedboardNpuRtlSubsys npu("zedboard_npu_rtl_subsys");
    bus.npu_init.bind(npu.s_axil_tlm);
    npu.m_axi_hp0_tlm.bind(ddr.hp0_socket);
    npu.irq_o(irq_f2p_61);
    npu.leds_o(leds_sig);

    sc_core::sc_start();
    std::printf("[VP selftest] %s | sim_time=%.3f ms\n", cpu.exit_code == 0 ? "PASS" : "FAIL",
                sc_core::sc_time_stamp().to_seconds() * 1e3);
    return cpu.exit_code;
}
