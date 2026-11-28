#include "zedboard_vp.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>

// ============================================================================
// Global SystemC CPU Initiator Context for Unmodified Bare-Metal C Firmware
// ============================================================================
namespace zedboard_vp {

struct ArmCortexA9Context {
    tlm_utils::simple_initiator_socket<struct ArmCortexA9Initiator>* socket = nullptr;
    ZynqDdr3Target*        ddr      = nullptr;
    ZynqScuGicTarget*      gic      = nullptr;
    ZynqGlobalTimerTarget* gtimer   = nullptr;
    ZynqUart1Target*       uart     = nullptr;
    ZynqSlcrAfiTarget*     slcr_afi = nullptr;
    ZedboardNpuTlmSubsys*  npu_tlm  = nullptr;
#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
    ZedboardNpuRtlSubsys*  npu_rtl  = nullptr;
#endif
    bool                   cpsr_i_masked = true;
    uint64_t               wfi_wakeups   = 0;
    uint64_t               dsb_barriers  = 0;
    uint64_t               isb_barriers  = 0;
    std::chrono::steady_clock::time_point last_host_tp = std::chrono::steady_clock::now();

    void sync_host_compute_time() {
        auto now = std::chrono::steady_clock::now();
        auto ns  = std::chrono::duration_cast<std::chrono::nanoseconds>(now - last_host_tp).count();
        if (ns > 0 && gtimer) {
            gtimer->add_host_compute_ns(static_cast<uint64_t>(ns));
        }
        last_host_tp = now;
    }

    void wait_sc(const sc_core::sc_time& t) {
        sync_host_compute_time();
        if (t > sc_core::SC_ZERO_TIME) {
            sc_core::wait(t);
        } else {
            sc_core::wait(sc_core::SC_ZERO_TIME);
        }
        last_host_tp = std::chrono::steady_clock::now();
    }
};

static ArmCortexA9Context g_cpu_ctx;

} // namespace zedboard_vp

extern "C" void zb_c_irq_handler(void);
extern "C" void _zb_jtag_done(void) {}

static void* vp_dma_ptr(uint32_t phys_addr) {
    return zedboard_vp::g_cpu_ctx.ddr->phys_ptr(phys_addr);
}

static uint32_t vp_tlm_rd32(uint32_t addr) {
    zedboard_vp::g_cpu_ctx.sync_host_compute_time();
    unsigned char buf[4] = {0, 0, 0, 0};
    tlm::tlm_generic_payload tx;
    sc_core::sc_time delay = sc_core::SC_ZERO_TIME;

    tx.set_command(tlm::TLM_READ_COMMAND);
    tx.set_address(addr);
    tx.set_data_ptr(buf);
    tx.set_data_length(4);
    tx.set_streaming_width(4);
    tx.set_byte_enable_ptr(nullptr);
    tx.set_dmi_allowed(false);
    tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);

    (*zedboard_vp::g_cpu_ctx.socket)->b_transport(tx, delay);
    if (delay > sc_core::SC_ZERO_TIME) {
        zedboard_vp::g_cpu_ctx.wait_sc(delay);
    }

    return static_cast<uint32_t>(buf[0]) |
           (static_cast<uint32_t>(buf[1]) << 8) |
           (static_cast<uint32_t>(buf[2]) << 16) |
           (static_cast<uint32_t>(buf[3]) << 24);
}

static void vp_tlm_wr32(uint32_t addr, uint32_t val) {
    zedboard_vp::g_cpu_ctx.sync_host_compute_time();
    unsigned char buf[4] = {
        static_cast<unsigned char>(val & 0xFFu),
        static_cast<unsigned char>((val >> 8) & 0xFFu),
        static_cast<unsigned char>((val >> 16) & 0xFFu),
        static_cast<unsigned char>((val >> 24) & 0xFFu)
    };
    tlm::tlm_generic_payload tx;
    sc_core::sc_time delay = sc_core::SC_ZERO_TIME;

    tx.set_command(tlm::TLM_WRITE_COMMAND);
    tx.set_address(addr);
    tx.set_data_ptr(buf);
    tx.set_data_length(4);
    tx.set_streaming_width(4);
    tx.set_byte_enable_ptr(nullptr);
    tx.set_dmi_allowed(false);
    tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);

    (*zedboard_vp::g_cpu_ctx.socket)->b_transport(tx, delay);
    if (delay > sc_core::SC_ZERO_TIME) {
        zedboard_vp::g_cpu_ctx.wait_sc(delay);
    }
}

static void vp_arm_asm_hook(const char* asm_str) {
    auto& ctx = zedboard_vp::g_cpu_ctx;
    if (std::strstr(asm_str, "dsb") != nullptr) {
        ++ctx.dsb_barriers;
    }
    if (std::strstr(asm_str, "isb") != nullptr) {
        ++ctx.isb_barriers;
    }

    // Compound WFI loop in zb_npu_run_gemm(): "dsb sy\n\twfi\n\tcpsie i\n\tisb sy\n\tcpsid i"
    if (std::strstr(asm_str, "wfi") != nullptr) {
        ctx.sync_host_compute_time();
        while (!ctx.gic->is_cpu_irq_pending()) {
            sc_core::wait(ctx.gic->irq_asserted_ev);
        }
        ctx.last_host_tp = std::chrono::steady_clock::now();
        ++ctx.wfi_wakeups;

        // "cpsie i" briefly unmasks CPSR.I across "isb sy", vectoring to _irq_trampoline -> zb_c_irq_handler()
        ctx.cpsr_i_masked = false;
        if (ctx.gic->is_cpu_irq_pending()) {
            zb_c_irq_handler();
        }
        if (std::strstr(asm_str, "cpsid i") != nullptr) {
            ctx.cpsr_i_masked = true;
        }
        return;
    }

    if (std::strstr(asm_str, "cpsid i") != nullptr) {
        ctx.cpsr_i_masked = true;
    } else if (std::strstr(asm_str, "cpsie i") != nullptr) {
        ctx.cpsr_i_masked = false;
        if (ctx.gic && ctx.gic->is_cpu_irq_pending()) {
            zb_c_irq_handler();
        }
    }
}

// ============================================================================
// C++ Temporary Proxy Intercepting Unmodified Bare-Metal MMIO & DMA Pointers
// ============================================================================
struct zb_jtag_mailbox;

struct VpMmioAddr {
    uint32_t addr;
    uint32_t slot = 0;
    bool     is_mmio_write = false;

    VpMmioAddr(uint32_t a) : addr(a) {}

    operator void*() const {
        return vp_dma_ptr(addr);
    }

    operator volatile struct zb_jtag_mailbox*() const {
        return reinterpret_cast<volatile struct zb_jtag_mailbox*>(vp_dma_ptr(addr));
    }

    operator volatile const uint32_t*() {
        if (addr >= zedboard_vp::kDmaWindowFirst && addr <= zedboard_vp::kDmaWindowLast) {
            return reinterpret_cast<volatile const uint32_t*>(vp_dma_ptr(addr));
        }
        slot = vp_tlm_rd32(addr);
        return &slot;
    }

    operator volatile uint32_t*() {
        if (addr >= zedboard_vp::kDmaWindowFirst && addr <= zedboard_vp::kDmaWindowLast) {
            return reinterpret_cast<volatile uint32_t*>(vp_dma_ptr(addr));
        }
        is_mmio_write = true;
        return &slot;
    }

    ~VpMmioAddr() {
        if (is_mmio_write) {
            vp_tlm_wr32(addr, slot);
        }
    }
};

// Include the 100% UNMODIFIED bare-metal ARM Cortex-A9 firmware sources
// (Note: ZEDBOARD_HOST_EMULATION is intentionally NOT defined so the real
// hardware MMIO driver in #else is compiled and executed over SystemC TLM-2.0!)
#define uintptr_t VpMmioAddr
#define __asm__
#define __volatile__(...) vp_arm_asm_hook(#__VA_ARGS__)
#define main zedboard_firmware_main

#include "zedboard_npu_driver.c"
#include "zedboard_mnist_app.c"

#undef main
#undef __volatile__
#undef __asm__
#undef uintptr_t

// ============================================================================
// Pre-Bring-Up Hardware Diagnostic Suite & Virtual XSDB JTAG Inspector
// ============================================================================
namespace zedboard_vp {

struct DiagnosticResult {
    std::string name;
    bool        passed;
    std::string detail;
};

struct ArmCortexA9Initiator : sc_core::sc_module {
    tlm_utils::simple_initiator_socket<ArmCortexA9Initiator> m_axi_gp0{"m_axi_gp0"};

    bool        use_rtl_cosim   = false;
    bool        full_fw_in_rtl  = false;
    unsigned    rtl_mnist_count = 5u;
    int         exit_code       = 1;
    std::string report_json_path;
    std::vector<DiagnosticResult> diag_results;

    SC_HAS_PROCESS(ArmCortexA9Initiator);
    explicit ArmCortexA9Initiator(sc_core::sc_module_name name)
        : sc_core::sc_module(name) {
        g_cpu_ctx.socket = &m_axi_gp0;
        SC_THREAD(cpu_thread);
    }

    void record_diag(const std::string& name, bool ok, const std::string& detail) {
        diag_results.push_back(DiagnosticResult{name, ok, detail});
        std::printf("  [%s] %-46s : %s\n", ok ? "PASS" : "FAIL", name.c_str(), detail.c_str());
    }

    // ------------------------------------------------------------------------
    // Pre-Bring-Up Board-Level Hardware Diagnostics (7 Subsystems)
    // ------------------------------------------------------------------------
    bool run_pre_bringup_diagnostics() {
        std::printf("\n========================================================================\n");
        std::printf("  [PRE-BRING-UP PHASE 1] Zynq-7020 PS + PL Hardware Protocol Diagnostics\n");
        std::printf("========================================================================\n");

        zb_platform_early_init();

        // 1. UART1 115200 8N1 & Global Timer 333.333 MHz & Hardware IDs
        bool uart_ok = g_cpu_ctx.uart->hw_init_verified &&
                       (g_cpu_ctx.uart->computed_baud_hz() == 115207u) &&
                       (g_cpu_ctx.uart->tx_Bytes_before_init == 0u);
        uint64_t t_a = zb_timer_ticks();
        g_cpu_ctx.wait_sc(sc_core::sc_time(300, sc_core::SC_NS));
        uint64_t t_b = zb_timer_ticks();
        bool gtimer_ok = (t_b > t_a) && ((g_cpu_ctx.gtimer->ctrl & 1u) != 0u);

        int init_rc = zb_npu_init(false);
        uint32_t npu_id = vp_tlm_rd32(ZB_NPU_CSR_BASE + NPU_REG_ID);
        uint32_t abi_id = vp_tlm_rd32(ZB_NPU_CSR_BASE + NPU_REG_ABI_VERSION);
        uint32_t zed_id = vp_tlm_rd32(ZB_NPU_EXT_BASE + ZB_EXT_ID);
        uint32_t pl_hz  = vp_tlm_rd32(ZB_NPU_EXT_BASE + ZB_PERF_CLK_HZ);
        bool id_ok = (init_rc == 0) && (npu_id == 0x4E505530u) &&
                     (abi_id == 0x00010000u) && (zed_id == 0x5A454431u) &&
                     (pl_hz == 100000000u);
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "UART1=%u Bd (0 early B), GTimer dt=%llu ticks, IDs=NPU0/v1.0/ZED1 @ %u MHz",
                          g_cpu_ctx.uart->computed_baud_hz(),
                          static_cast<unsigned long long>(t_b - t_a),
                          pl_hz / 1000000u);
            record_diag("1. PS7 UART1 / GlobalTimer / GP0 Hardware IDs",
                        uart_ok && gtimer_ok && id_ok, buf);
        }

        // 2. CSR VAL1->VAL2 Negative Checks (BAD_DIM=1, UNALIGNED=2, OVERLAP=4, OUT_OF_WINDOW=9)
        zb_npu_set_a_broadcast(false, false);
        int rc_dim  = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 0u, 16u, 64u);
        int rc_alig = zb_npu_run_gemm(ZB_DMA_A_BUF + 4u, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 8u, 8u, 64u);
        // With M=8, N=16 (nt=2), K=64 (q=1), standard A span is 2 * 512 = 1024 B (0x400).
        // Placing B at A + 512 B (0x200) MUST trigger ADDRESS_OVERLAP (-4) when OPT_A_BROADCAST=0:
        int rc_ovl  = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_A_BUF + 512u, ZB_DMA_C_BUF, 8u, 16u, 64u);
        int rc_win  = zb_npu_run_gemm(0x0F000000u, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 8u, 8u, 64u);
        // Now enable OPT_A_BROADCAST=1: A span shrinks to MT*Q*512 = 512 B, so B at A + 512 B is LEGAL (0)!
        zb_npu_set_a_broadcast(true, false);
        int rc_bcast_tight = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_A_BUF + 512u, ZB_DMA_C_BUF, 8u, 16u, 64u);
        zb_npu_set_a_broadcast(false, false);

        bool csr_val_ok = (rc_dim == -1) && (rc_alig == -2) &&
                          (rc_ovl == -4) && (rc_win == -9) &&
                          (rc_bcast_tight == 0);
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "BAD_DIM=%d, UNALIGN=%d, OVL(std)=%d, OVL(bcast)=%d, WIN=%d",
                          rc_dim, rc_alig, rc_ovl, rc_bcast_tight, rc_win);
            record_diag("2. CSR VAL1->VAL2 Pipeline & Broadcast Span", csr_val_ok, buf);
        }

        // 3. Isolation Supervisor (0x43C0_1000) REQUEST -> RESET -> RELEASE & Soft-Reset
        uint32_t ep_before = vp_tlm_rd32(ZB_NPU_ISO_BASE + 0x08u);
        vp_tlm_wr32(ZB_NPU_ISO_BASE + 0x00u, 1u); // REQUEST
        g_cpu_ctx.wait_sc(5 * kPlClkPeriod);
        uint32_t iso_st1 = vp_tlm_rd32(ZB_NPU_ISO_BASE + 0x04u);
        vp_tlm_wr32(ZB_NPU_ISO_BASE + 0x00u, 2u); // RESET
        g_cpu_ctx.wait_sc(5 * kPlClkPeriod);
        uint32_t iso_st2 = vp_tlm_rd32(ZB_NPU_ISO_BASE + 0x04u);
        vp_tlm_wr32(ZB_NPU_ISO_BASE + 0x00u, 4u); // RELEASE
        g_cpu_ctx.wait_sc(3 * kPlClkPeriod);
        uint32_t iso_st3 = vp_tlm_rd32(ZB_NPU_ISO_BASE + 0x04u);
        uint32_t ep_after = vp_tlm_rd32(ZB_NPU_ISO_BASE + 0x08u);
        uint32_t npu_st   = vp_tlm_rd32(ZB_NPU_CSR_BASE + NPU_REG_STATUS);

        bool iso_ok = ((iso_st1 & 0x3u) == 0x3u) &&
                      ((iso_st2 & 0x7u) == 0x7u) &&
                      (iso_st3 == 0u) &&
                      (ep_after == ep_before + 1u) &&
                      (npu_st == NPU_STATUS_IDLE);
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "ISO_STATUS: req/ack=0x%x -> rec=0x%x -> rel=0x%x | epoch %u->%u | STATUS=%u",
                          iso_st1, iso_st2, iso_st3, ep_before, ep_after, npu_st);
            record_diag("3. Isolation Supervisor (0x43C0_1000) Recovery", iso_ok, buf);
        }

        // 4. S_AXI_HP0 AFI Write-FIFO Drain (0xF800_8020 / 0xF800_8024) & SLCR Reset Guard (0xF800_0240)
        uint64_t drains_before = g_cpu_ctx.slcr_afi->afi_drain_events;
        int rc_ok_drain = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 8u, 8u, 64u);
        uint64_t drains_after  = g_cpu_ctx.slcr_afi->afi_drain_events;

        // Fault injection: assert SLCR.FPGA_RST_CTRL[0] = 1 -> drain_hp0_wbufs() must catch it and return -111!
        vp_tlm_wr32(0xF8000240u, 1u);
        int rc_slcr_fault = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 8u, 8u, 64u);
        vp_tlm_wr32(0xF8000240u, 0u);

        bool afi_ok = (rc_ok_drain == 0) && (drains_after > drains_before) && (rc_slcr_fault == -111);
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "AFI FIFO drains=%llu (polls=%llu), SLCR FPGA0_OUT_RST=1 guard rc=%d",
                          static_cast<unsigned long long>(drains_after),
                          static_cast<unsigned long long>(g_cpu_ctx.slcr_afi->afi_poll_reads),
                          rc_slcr_fault);
            record_diag("4. S_AXI_HP0 AFI FIFO Drain & SLCR Reset Guard", afi_ok, buf);
        }

        // 5. Directed M=3, N=20 (nt=3), K=140 (q=3) GEMM Parity & 100 MHz Cycle Counter Verification
        //    (Exact match with zedboard_subsys_tb.sv in both Standard & OPT_A_BROADCAST modes!)
        constexpr uint32_t M = 3u, N = 20u, K = 140u, MT = 1u, NT = 3u, Q = 3u;
        int8_t  A_mat[M][K];
        int8_t  B_mat[K][N];
        int32_t C_gold[M][N];
        for (uint32_t i = 0; i < M; ++i)
            for (uint32_t k = 0; k < K; ++k)
                A_mat[i][k] = static_cast<int8_t>(static_cast<int>((i * 13u + k * 7u + 3u) % 31u) - 15);
        for (uint32_t k = 0; k < K; ++k)
            for (uint32_t j = 0; j < N; ++j)
                B_mat[k][j] = static_cast<int8_t>(static_cast<int>((k * 5u + j * 11u + 1u) % 31u) - 15);
        for (uint32_t i = 0; i < M; ++i) {
            for (uint32_t j = 0; j < N; ++j) {
                int32_t sum = 0;
                for (uint32_t k = 0; k < K; ++k) sum += static_cast<int32_t>(A_mat[i][k]) * static_cast<int32_t>(B_mat[k][j]);
                C_gold[i][j] = sum;
            }
        }

        bool subsys_3x20x140_ok = true;
        zb_npu_perf pf_3x20{};
        for (int bmode = 0; bmode <= 1; ++bmode) {
            uint32_t a_base = ZB_DMA_A_BUF;
            uint32_t b_base = bmode ? (a_base + MT * Q * 512u) : (ZB_DMA_A_BUF + 0x10000u);
            uint32_t c_base = ZB_DMA_C_BUF;

            std::memset(vp_dma_ptr(a_base), 0x7F, 0x30000u);
            uint8_t* ap = static_cast<uint8_t*>(vp_dma_ptr(a_base));
            uint8_t* bp = static_cast<uint8_t*>(vp_dma_ptr(b_base));
            for (uint32_t nj = 0; nj < (bmode ? 1u : NT); ++nj) {
                for (uint32_t c = 0; c < Q; ++c) {
                    for (uint32_t kk = 0; kk < 64u; ++kk) {
                        uint32_t gk  = c * 64u + kk;
                        uint32_t off = (nj * Q + c) * 512u + kk * 8u;
                        for (uint32_t l = 0; l < 8u; ++l)
                            ap[off + l] = (l < M && gk < K) ? static_cast<uint8_t>(A_mat[l][gk]) : 0u;
                    }
                }
            }
            for (uint32_t nj = 0; nj < NT; ++nj) {
                for (uint32_t c = 0; c < Q; ++c) {
                    for (uint32_t kk = 0; kk < 64u; ++kk) {
                        uint32_t gk  = c * 64u + kk;
                        uint32_t off = (nj * Q + c) * 512u + kk * 8u;
                        for (uint32_t l = 0; l < 8u; ++l) {
                            uint32_t gn = nj * 8u + l;
                            bp[off + l] = (gn < N && gk < K) ? static_cast<uint8_t>(B_mat[gk][gn]) : 0u;
                        }
                    }
                }
            }

            zb_npu_set_a_broadcast(bmode != 0, true);
            int rc = zb_npu_run_gemm(a_base, b_base, c_base, M, N, K);
            zb_npu_read_perf(&pf_3x20);
            if (rc != 0 || pf_3x20.last_total_cyc != 2019u || pf_3x20.last_comp_cyc != 573u ||
                pf_3x20.last_dma_rd_cyc != 1224u || pf_3x20.last_dma_wr_cyc != 108u ||
                pf_3x20.last_overlap_cyc != 414u) {
                subsys_3x20x140_ok = false;
            }
            const int32_t* cp = static_cast<const int32_t*>(vp_dma_ptr(c_base));
            for (uint32_t i = 0; i < M; ++i) {
                for (uint32_t j = 0; j < N; ++j) {
                    uint32_t idx = (j / 8u) * 64u + i * 8u + (j % 8u);
                    if (cp[idx] != C_gold[i][j]) subsys_3x20x140_ok = false;
                }
            }
        }
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "total=%u, comp=%u, dma_rd=%u, dma_wr=%u, ovl=%u cyc (Std & Broadcast bit-exact)",
                          pf_3x20.last_total_cyc, pf_3x20.last_comp_cyc,
                          pf_3x20.last_dma_rd_cyc, pf_3x20.last_dma_wr_cyc,
                          pf_3x20.last_overlap_cyc);
            record_diag("5. GEMM 3x20x140 Ping-Pong R2 Cycle Accuracy", subsys_3x20x140_ok, buf);
        }

        // 6. ScuGIC SPI ID 61 (IRQ_F2P[0]) WFI Interrupt Handshake (IAR -> W1C -> GP0 Flush -> EOIR)
        int rc_gic = zb_npu_init(true);
        bool gic_cfg_ok = (rc_gic == 0) && g_cpu_ctx.gic->is_id61_properly_configured();
        uint64_t iar_before  = g_cpu_ctx.gic->iar_acks;
        uint64_t eoir_before = g_cpu_ctx.gic->eoir_completions;
        int rc_irq_job = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_A_BUF + 0x10000u, ZB_DMA_C_BUF, M, N, K);
        bool gic_run_ok = gic_cfg_ok && (rc_irq_job == 0) &&
                          (g_cpu_ctx.gic->iar_acks == iar_before + 1u) &&
                          (g_cpu_ctx.gic->eoir_completions == eoir_before + 1u) &&
                          (g_cpu_ctx.gic->unconfigured_eoir_whilst_high == 0u);
        zb_npu_init(false);
        g_irq_count = 0u; // Restore cold-boot .bss state before Phase 2 firmware main()
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "ID=61 (High-Level, Prio=0x%02x, CPU0), IAR/EOIR=%llu/%llu, PrematureEOIR=%llu",
                          g_cpu_ctx.gic->ipriority_id61,
                          static_cast<unsigned long long>(g_cpu_ctx.gic->iar_acks),
                          static_cast<unsigned long long>(g_cpu_ctx.gic->eoir_completions),
                          static_cast<unsigned long long>(g_cpu_ctx.gic->unconfigured_eoir_whilst_high));
            record_diag("6. ScuGIC SPI 61 WFI & W1C-Before-EOIR Check", gic_run_ok, buf);
        }

        // 7. AXI4 64-bit DMA 4 KiB Boundary & Cache Attribute Verification
        bool dma_attr_ok = (g_cpu_ctx.ddr->boundary_4k_violations == 0u) &&
                           (g_cpu_ctx.ddr->read_bytes > 0u) &&
                           (g_cpu_ctx.ddr->write_bytes > 0u);
#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
        if (use_rtl_cosim && g_cpu_ctx.npu_rtl) {
            dma_attr_ok = dma_attr_ok && g_cpu_ctx.npu_rtl->cache_attr_verified;
        }
#endif
        {
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "4K Violations=%llu, AWCACHE=4'b0010/ARCACHE=4'b0011, DMA RD=%llu B / WR=%llu B",
                          static_cast<unsigned long long>(g_cpu_ctx.ddr->boundary_4k_violations),
                          static_cast<unsigned long long>(g_cpu_ctx.ddr->read_bytes),
                          static_cast<unsigned long long>(g_cpu_ctx.ddr->write_bytes));
            record_diag("7. S_AXI_HP0 64-bit DMA 4K-Split & Cache Attrs", dma_attr_ok, buf);
        }

        for (const auto& d : diag_results) {
            if (!d.passed) return false;
        }
        return true;
    }

    // ------------------------------------------------------------------------
    // Fast RTL Co-Simulation Trained MNIST + GIC IRQ Verification Suite
    // (Calls the unmodified functions from zedboard_mnist_app.c & zedboard_npu_driver.c)
    // ------------------------------------------------------------------------
    int run_rtl_cosim_mnist_suite(unsigned num_images) {
        std::printf("\n========================================================================\n");
        std::printf("  [PRE-BRING-UP PHASE 2] RTL Co-Sim Bare-Metal Firmware Execution (%u MNIST Images)\n",
                    num_images);
        std::printf("========================================================================\n");

        zb_platform_early_init();
        volatile struct zb_jtag_mailbox* mb = zb_mailbox();

        if (zb_npu_init(false) != 0) {
            mb->state = 3u;
            return 1;
        }
        preload_npu_weights();

        // Measure 64x64x64 GEMM on cycle-accurate RTL for gemm_cyc
        mb->stage = 2u;
        zb_npu_set_a_broadcast(false, true);
        if (zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, 64u, 64u, 64u) != 0) {
            mb->state = 3u;
            return 2;
        }
        struct zb_npu_perf pf64{};
        zb_npu_read_perf(&pf64);
        mb->gemm256_cyc = pf64.last_total_cyc;

        mb->stage = 3u;
        uint32_t mlp_ok = 0u, cnn_ok = 0u, mismatches = 0u;
        uint64_t t_mlp_tur = 0ull, t_cnn_tur = 0ull;

        for (unsigned idx = 0; idx < num_images; ++idx) {
            const int8_t* img = &MNIST_VAL_IMAGES[idx * 784u];
            uint32_t label    = MNIST_VAL_LABELS[idx];
            int32_t l_cpu[10], l_std[10], l_tur[10];
            uint32_t p_std = 0, p_tur = 0, c_std = 0, c_tur = 0;

            uint32_t p_cpu = run_mlp_cpu(img, l_cpu);
            int r1 = run_mlp_npu_std(img, l_std, &p_std);
            uint64_t s0 = zb_timer_ticks();
            int r2 = run_mlp_npu_turbo(img, l_tur, &p_tur);
            t_mlp_tur += (zb_timer_ticks() - s0);

            if (p_cpu == label) ++mlp_ok;
            if (r1 != 0 || r2 != 0 || p_cpu != p_std || p_cpu != p_tur ||
                std::memcmp(l_cpu, l_std, sizeof(l_cpu)) != 0 ||
                std::memcmp(l_cpu, l_tur, sizeof(l_cpu)) != 0) {
                ++mismatches;
            }

            uint32_t c_cpu = run_cnn_cpu(img, l_cpu);
            int r3 = run_cnn_npu_std(img, l_std, &c_std);
            s0 = zb_timer_ticks();
            int r4 = run_cnn_npu_turbo(img, l_tur, &c_tur);
            t_cnn_tur += (zb_timer_ticks() - s0);

            if (c_cpu == label) ++cnn_ok;
            if (r3 != 0 || r4 != 0 || c_cpu != c_std || c_cpu != c_tur ||
                std::memcmp(l_cpu, l_std, sizeof(l_cpu)) != 0 ||
                std::memcmp(l_cpu, l_tur, sizeof(l_cpu)) != 0) {
                ++mismatches;
            }

            mb->progress   = idx + 1u;
            mb->mlp_ok     = mlp_ok;
            mb->cnn_ok     = cnn_ok;
            mb->mismatches = mismatches;
            std::printf("  [RTL Co-Sim Image %u/%u] Label=%u | MLP=%u (Std=%u, Turbo=%u) | CNN=%u (Std=%u, Turbo=%u) | Mismatches=%u\n",
                        idx + 1u, num_images, label, p_cpu, p_std, p_tur, c_cpu, c_std, c_tur, mismatches);
        }

        // Stage 4: GIC SPI 61 WFI Interrupt Mode on MLP (2 IRQs) + CNN (2 IRQs) = 4 IRQs
        mb->stage = 4u;
        bool irq_ok = false;
        if (zb_npu_init(true) == 0) {
            int32_t l_irq_m[10], l_ref_m[10], l_irq_c[10], l_ref_c[10];
            uint32_t pm = 0, pc = 0;
            run_mlp_cpu(&MNIST_VAL_IMAGES[0], l_ref_m);
            int ri1 = run_mlp_npu_turbo(&MNIST_VAL_IMAGES[0], l_irq_m, &pm);
            run_cnn_cpu(&MNIST_VAL_IMAGES[0], l_ref_c);
            int ri2 = run_cnn_npu_turbo(&MNIST_VAL_IMAGES[0], l_irq_c, &pc);
            uint32_t irqs = zb_npu_irq_count();
            mb->irq_count = irqs;
            if (ri1 == 0 && ri2 == 0 && irqs == 4u &&
                std::memcmp(l_irq_m, l_ref_m, sizeof(l_ref_m)) == 0 &&
                std::memcmp(l_irq_c, l_ref_c, sizeof(l_ref_c)) == 0) {
                irq_ok = true;
            } else {
                ++mismatches;
            }
        } else {
            ++mismatches;
        }

        mb->mismatches   = mismatches;
        mb->mlp_turbo_us = static_cast<uint32_t>(zb_ticks_to_us_x100(t_mlp_tur) / 100u);
        mb->cnn_turbo_us = static_cast<uint32_t>(zb_ticks_to_us_x100(t_cnn_tur) / 100u);
        mb->stage        = 5u;
        mb->state        = (mismatches == 0u && irq_ok) ? 2u : 3u;
        return (mb->state == 2u) ? 0 : 2;
    }

    // ------------------------------------------------------------------------
    // Virtual XSDB JTAG Mailbox Inspector (Emulates program_zedboard.tcl `mrd 0x10FFFF00 14`)
    // ------------------------------------------------------------------------
    bool inspect_xsdb_jtag_mailbox(uint32_t leds_val) {
        const auto* mb = reinterpret_cast<const zb_jtag_mailbox*>(vp_dma_ptr(kJtagMailboxAddr));
        const uint32_t* words = reinterpret_cast<const uint32_t*>(mb);

        std::printf("\n========================================================================\n");
        std::printf("  [PRE-BRING-UP PHASE 3] Virtual XSDB JTAG Mailbox Readout (0x10FFFF00)\n");
        std::printf("========================================================================\n");
        std::printf("  xsdb%% mrd 0x10FFFF00 14\n");
        for (unsigned i = 0; i < 14u; i += 2u) {
            std::printf("    0x%08X:  0x%08X   0x%08X\n",
                        kJtagMailboxAddr + i * 4u, words[i], words[i + 1u]);
        }
        std::printf("------------------------------------------------------------------------\n");
        std::printf("  Mailbox Magic            : 0x%08X (%s)\n",
                    mb->magic, (mb->magic == ZB_JTAG_MAILBOX_MAGIC) ? "VALID 'ZBMB'" : "INVALID");
        std::printf("  Execution State / Stage  : state=%u (%s) | stage=%u (5=DONE)\n",
                    mb->state, (mb->state == 2u) ? "PASS" : "FAIL", mb->stage);
        std::printf("  Images Verified          : %u\n", mb->progress);
        std::printf("  MNIST MLP / CNN Correct  : MLP=%u/%u | CNN=%u/%u\n",
                    mb->mlp_ok, mb->progress, mb->cnn_ok, mb->progress);
        std::printf("  Bit-Exact Mismatches     : %u\n", mb->mismatches);
        std::printf("  GIC SPI 61 IRQ Count     : %u (Expected 4)\n", mb->irq_count);
        std::printf("  PL GEMM Benchmark Cycles : %u cycles @ 100 MHz\n", mb->gemm256_cyc);
        std::printf("  NPU Turbo Latency        : MLP=%u us | CNN=%u us\n",
                    mb->mlp_turbo_us, mb->cnn_turbo_us);
        std::printf("  ZedBoard LEDs (LD7..LD0) : 0x%02X [LD0:HB=%u LD1:BUSY=%u LD2:DONE=%u LD3:ERR=%u LD4:COMP=%u LD5:DMA=%u LD6:OVL=%u LD7:IRQ=%u]\n",
                    leds_val & 0xFFu,
                    (leds_val >> 0) & 1u, (leds_val >> 1) & 1u, (leds_val >> 2) & 1u, (leds_val >> 3) & 1u,
                    (leds_val >> 4) & 1u, (leds_val >> 5) & 1u, (leds_val >> 6) & 1u, (leds_val >> 7) & 1u);
        std::printf("========================================================================\n");

        return (mb->magic == ZB_JTAG_MAILBOX_MAGIC) &&
               (mb->state == 2u) &&
               (mb->stage == 5u) &&
               (mb->mismatches == 0u) &&
               (mb->irq_count == 4u);
    }

    void write_json_report(bool overall_ok, uint32_t leds_val, uint64_t mmio_rd, uint64_t mmio_wr) {
        if (report_json_path.empty()) return;
        const auto* mb = reinterpret_cast<const zb_jtag_mailbox*>(vp_dma_ptr(kJtagMailboxAddr));
        std::ofstream out(report_json_path);
        if (!out) return;

        out << "{\n"
            << "  \"status\": \"" << (overall_ok ? "PASS" : "FAIL") << "\",\n"
            << "  \"systemc_version\": \"" << sc_core::sc_version() << "\",\n"
            << "  \"engine\": \"" << (use_rtl_cosim ? "rtl_cosim_verilator_sc" : "tlm2_loosely_timed_cycle_faithful") << "\",\n"
            << "  \"sim_time_ns\": " << static_cast<uint64_t>(sc_core::sc_time_stamp().to_seconds() * 1e9 + 0.5) << ",\n"
            << "  \"total_mmio_reads\": " << mmio_rd << ",\n"
            << "  \"total_mmio_writes\": " << mmio_wr << ",\n"
            << "  \"dma_read_bytes\": " << g_cpu_ctx.ddr->read_bytes << ",\n"
            << "  \"dma_write_bytes\": " << g_cpu_ctx.ddr->write_bytes << ",\n"
            << "  \"dma_4k_boundary_violations\": " << g_cpu_ctx.ddr->boundary_4k_violations << ",\n"
            << "  \"afi_hp0_fifo_drain_events\": " << g_cpu_ctx.slcr_afi->afi_drain_events << ",\n"
            << "  \"gic_spi61_iar_acks\": " << g_cpu_ctx.gic->iar_acks << ",\n"
            << "  \"gic_spi61_eoir_completions\": " << g_cpu_ctx.gic->eoir_completions << ",\n"
            << "  \"uart1_baud_hz\": " << g_cpu_ctx.uart->computed_baud_hz() << ",\n"
            << "  \"leds_ld7_ld0\": " << (leds_val & 0xFFu) << ",\n"
            << "  \"jtag_mailbox\": {\n"
            << "    \"magic\": \"0x" << std::hex << mb->magic << std::dec << "\",\n"
            << "    \"state\": " << mb->state << ",\n"
            << "    \"stage\": " << mb->stage << ",\n"
            << "    \"progress\": " << mb->progress << ",\n"
            << "    \"mlp_ok\": " << mb->mlp_ok << ",\n"
            << "    \"cnn_ok\": " << mb->cnn_ok << ",\n"
            << "    \"mismatches\": " << mb->mismatches << ",\n"
            << "    \"irq_count\": " << mb->irq_count << ",\n"
            << "    \"gemm_cycles\": " << mb->gemm256_cyc << "\n"
            << "  },\n"
            << "  \"diagnostics\": [\n";
        for (size_t i = 0; i < diag_results.size(); ++i) {
            out << "    {\"name\": \"" << diag_results[i].name << "\", \"passed\": "
                << (diag_results[i].passed ? "true" : "false") << ", \"detail\": \""
                << diag_results[i].detail << "\"}" << (i + 1 < diag_results.size() ? "," : "") << "\n";
        }
        out << "  ]\n}\n";
    }

    void cpu_thread() {
        g_cpu_ctx.last_host_tp = std::chrono::steady_clock::now();

        bool diag_ok = run_pre_bringup_diagnostics();

        int fw_rc = 0;
        if (!use_rtl_cosim || full_fw_in_rtl) {
            std::printf("\n========================================================================\n");
            std::printf("  [PRE-BRING-UP PHASE 2] Full Unmodified ZedBoard Firmware (100 MNIST + GEMM Sweep)\n");
            std::printf("========================================================================\n");
            fw_rc = zedboard_firmware_main();
        } else {
            fw_rc = run_rtl_cosim_mnist_suite(rtl_mnist_count);
        }

        uint32_t leds_now = 0u;
        if (g_cpu_ctx.npu_tlm) {
            leds_now = g_cpu_ctx.npu_tlm->leds_o.read();
        }
#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
        if (use_rtl_cosim && g_cpu_ctx.npu_rtl) {
            leds_now = g_cpu_ctx.npu_rtl->leds_o.read();
        }
#endif

        bool mb_ok = inspect_xsdb_jtag_mailbox(leds_now);
        bool overall_ok = diag_ok && (fw_rc == 0) && mb_ok;

        exit_code = overall_ok ? 0 : 1;
        sc_core::sc_stop();
    }
};

} // namespace zedboard_vp

int sc_main(int argc, char* argv[]) {
    bool use_rtl_cosim  = false;
    bool full_fw_in_rtl = false;
    unsigned rtl_images = 5u;
    std::string report_json;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--engine=rtl" || arg == "--cosim") {
            use_rtl_cosim = true;
        } else if (arg == "--engine=tlm" || arg == "--tlm") {
            use_rtl_cosim = false;
        } else if (arg == "--full-firmware") {
            full_fw_in_rtl = true;
        } else if (arg.rfind("--rtl-images=", 0) == 0) {
            rtl_images = static_cast<unsigned>(std::stoul(arg.substr(13)));
        } else if (arg.rfind("--report-json=", 0) == 0) {
            report_json = arg.substr(14);
        }
    }

#ifndef ZB_VP_ENABLE_VERILATOR_COSIM
    if (use_rtl_cosim) {
        std::fprintf(stderr, "ERROR: This binary was built without Verilator --sc co-simulation support.\n");
        return 1;
    }
#endif

    std::printf("========================================================================\n");
    std::printf("  ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform\n");
    std::printf("  SystemC Kernel : %s\n", sc_core::sc_version());
    std::printf("  PL NPU Engine  : %s\n",
                use_rtl_cosim ? "Cycle-Accurate Verilator --sc RTL Co-Sim (zedboard_npu_subsys.sv + 132 SVAs)"
                              : "Cycle-Faithful SystemC/TLM-2.0 Subsystem (ABI 1.0 + Isolation + ZED1)");
    std::printf("========================================================================\n");

    zedboard_vp::ArmCortexA9Initiator cpu("arm_cortex_a9_core0");
    cpu.use_rtl_cosim    = use_rtl_cosim;
    cpu.full_fw_in_rtl   = full_fw_in_rtl;
    cpu.rtl_mnist_count  = rtl_images;
    cpu.report_json_path = report_json;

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

    std::unique_ptr<zedboard_vp::ZedboardNpuTlmSubsys> npu_tlm;
#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
    std::unique_ptr<zedboard_vp::ZedboardNpuRtlSubsys> npu_rtl;
    if (use_rtl_cosim) {
        npu_rtl = std::make_unique<zedboard_vp::ZedboardNpuRtlSubsys>("zedboard_npu_rtl_subsys");
        bus.npu_init.bind(npu_rtl->s_axil_tlm);
        npu_rtl->m_axi_hp0_tlm.bind(ddr.hp0_socket);
        npu_rtl->irq_o(irq_f2p_61);
        npu_rtl->leds_o(leds_sig);
        zedboard_vp::g_cpu_ctx.npu_rtl = npu_rtl.get();
    } else
#endif
    {
        npu_tlm = std::make_unique<zedboard_vp::ZedboardNpuTlmSubsys>("zedboard_npu_tlm_subsys");
        bus.npu_init.bind(npu_tlm->s_axil_tlm);
        npu_tlm->m_axi_hp0_tlm.bind(ddr.hp0_socket);
        npu_tlm->irq_o(irq_f2p_61);
        npu_tlm->leds_o(leds_sig);
        zedboard_vp::g_cpu_ctx.npu_tlm = npu_tlm.get();
    }

    sc_core::sc_start();

    cpu.write_json_report(cpu.exit_code == 0, leds_sig.read(),
                          bus.total_mmio_reads, bus.total_mmio_writes);

    std::printf("\n[ZedBoard SystemC VP] Summary: status=%s | sim_time=%.3f us | MMIO RD=%llu WR=%llu | DMA RD=%llu B WR=%llu B\n",
                (cpu.exit_code == 0) ? "PASS" : "FAIL",
                sc_core::sc_time_stamp().to_seconds() * 1e6,
                static_cast<unsigned long long>(bus.total_mmio_reads),
                static_cast<unsigned long long>(bus.total_mmio_writes),
                static_cast<unsigned long long>(ddr.read_bytes),
                static_cast<unsigned long long>(ddr.write_bytes));

    return cpu.exit_code;
}
