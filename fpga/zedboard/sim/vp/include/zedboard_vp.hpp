#pragma once
// ============================================================================
// ZedBoard Zynq-7020 (ARM Cortex-A9 PS + 100 MHz PL NPU) SystemC/TLM-2.0 VP
// Pre-Bring-Up Virtual Platform Header
// Supports:
//   - SystemC 2.3.4 (/opt/systemc-2.3.4) & SystemC 3.0.2 (/usr/include)
//   - Engine A (--engine=tlm) : Loosely-Timed / Cycle-Faithful TLM-2.0 NPU
//   - Engine B (--engine=rtl) : Cycle-Accurate Verilator --sc SystemC RTL Co-Sim
// ============================================================================

#include <systemc>
#include <tlm>
#include <tlm_utils/simple_initiator_socket.h>
#include <tlm_utils/simple_target_socket.h>

#include <array>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
class Vzedboard_npu_subsys;
#endif

namespace zedboard_vp {

// 100 MHz PL FCLK_CLK0 (10 ns) and 333.333 MHz ARM PERIPHCLK (3 ns)
inline const sc_core::sc_time kPlClkPeriod(10, sc_core::SC_NS);
inline const sc_core::sc_time kArmGtimerTick(3, sc_core::SC_NS);

// Physical Memory Map of ZedBoard Zynq-7020 SoC
constexpr uint32_t kDmaWindowFirst   = 0x10000000u;
constexpr uint32_t kDmaWindowLast    = 0x10FFFFFFu;
constexpr uint32_t kDmaWindowBytes   = 16u * 1024u * 1024u;
constexpr uint32_t kJtagMailboxAddr  = 0x10FFFF00u;

constexpr uint32_t kNpuBaseAddr      = 0x43C00000u;
constexpr uint32_t kNpuCsrBase       = 0x43C00000u;
constexpr uint32_t kNpuIsoBase       = 0x43C01000u;
constexpr uint32_t kNpuExtBase       = 0x43C02000u;
constexpr uint32_t kNpuSubsysLast    = 0x43C02FFFu;

constexpr uint32_t kZynqUart1Base    = 0xE0001000u;
constexpr uint32_t kZynqUart1Last    = 0xE0001FFFu;

constexpr uint32_t kZynqSlcrBase     = 0xF8000000u;
constexpr uint32_t kZynqSlcrLast     = 0xF8000FFFu;
constexpr uint32_t kZynqAfiHp0Base   = 0xF8008000u;
constexpr uint32_t kZynqAfiHp0Last   = 0xF8008FFFu;

constexpr uint32_t kArmGiccBase      = 0xF8F00100u;
constexpr uint32_t kArmGiccLast      = 0xF8F001FFu;
constexpr uint32_t kArmGtimerBase    = 0xF8F00200u;
constexpr uint32_t kArmGtimerLast    = 0xF8F002FFu;
constexpr uint32_t kArmGicdBase      = 0xF8F01000u;
constexpr uint32_t kArmGicdLast      = 0xF8F01FFFu;

constexpr uint32_t kZynqNpuIrqId     = 61u; // IRQ_F2P[0] -> SPI ID 61

// ============================================================================
// 1. Zynq SLCR & S_AXI_HP0 AFI Write-FIFO Controller (0xF800_0000 / 0xF800_8000)
// ============================================================================
struct ZynqSlcrAfiTarget : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqSlcrAfiTarget> socket{"socket"};

    uint32_t fpga_rst_ctrl      = 0u; // 0xF800_0240: bit 0 = FPGA0_OUT_RST (0 = PL out of reset)
    uint32_t wrdatafifo_level   = 0u; // 0xF800_8020: bits [7:0] occupancy
    uint32_t wrdebug_out_cmds   = 0u; // 0xF800_8024: bits [4:1] OutWriteCommands
    uint64_t dma_write_bursts   = 0u;
    uint64_t afi_poll_reads     = 0u;
    uint64_t afi_drain_events   = 0u;
    bool     freeze_afi_fifo    = false; // For fault-injection test

    explicit ZynqSlcrAfiTarget(sc_core::sc_module_name name);
    void notify_dma_write_burst(unsigned beats);
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

// ============================================================================
// 2. Zynq PS DDR3 16 MiB Non-Cacheable DMA Target (0x1000_0000 .. 0x10FF_FFFF)
// ============================================================================
struct DmaBurstRecord {
    uint32_t addr;
    uint32_t bytes;
    bool     is_write;
    uint64_t time_ns;
};

struct ZynqDdr3Target : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqDdr3Target> hp0_socket{"hp0_socket"};
    tlm_utils::simple_target_socket<ZynqDdr3Target> cpu_socket{"cpu_socket"};

    std::vector<uint8_t>        mem;
    std::vector<DmaBurstRecord> bursts;
    ZynqSlcrAfiTarget*          afi = nullptr;
    uint64_t                    read_bytes  = 0;
    uint64_t                    write_bytes = 0;
    uint64_t                    boundary_4k_violations = 0;

    explicit ZynqDdr3Target(sc_core::sc_module_name name, ZynqSlcrAfiTarget* afi_target);
    uint8_t* phys_ptr(uint32_t phys_addr);
    void b_transport_hp0(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
    void b_transport_cpu(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
    bool get_direct_mem_ptr(tlm::tlm_generic_payload& tx, tlm::tlm_dmi& dmi_data);
};

// ============================================================================
// 3. Zynq PS UART1 Target (0xE000_1000, UG585 Appendix B.33)
// ============================================================================
struct ZynqUart1Target : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqUart1Target> socket{"socket"};

    uint32_t cr      = 0x00000128u;
    uint32_t mr      = 0u;
    uint32_t idr     = 0u;
    uint32_t isr     = 0u;
    uint32_t baudgen = 0u;
    uint32_t bauddiv = 0u;
    bool     tx_enabled = false;
    bool     hw_init_verified = false;
    uint64_t tx_Bytes_before_init = 0;
    std::string tx_log;
    bool     echo_stdout = true;

    explicit ZynqUart1Target(sc_core::sc_module_name name);
    uint32_t computed_baud_hz() const;
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

// ============================================================================
// 4. ARM Cortex-A9 MPCore Global Timer (0xF8F0_0200, PERIPHCLK = 333.333 MHz)
// ============================================================================
struct ZynqGlobalTimerTarget : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqGlobalTimerTarget> socket{"socket"};

    uint32_t ctrl          = 0u;
    uint32_t latched_hi    = 0u;
    uint64_t host_ns_accum = 0u;
    uint64_t read_count    = 0u;

    explicit ZynqGlobalTimerTarget(sc_core::sc_module_name name);
    uint64_t current_ticks() const;
    void add_host_compute_ns(uint64_t ns) { host_ns_accum += ns; }
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

// ============================================================================
// 5. ARM Cortex-A9 ScuGIC (GICC @ 0xF8F0_0100, GICD @ 0xF8F0_1000, SPI ID 61)
// ============================================================================
struct ZynqScuGicTarget : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqScuGicTarget> socket{"socket"};
    sc_core::sc_in<bool>  irq_f2p_61{"irq_f2p_61"};
    sc_core::sc_event     irq_asserted_ev{"irq_asserted_ev"};

    uint32_t gicd_ctlr        = 0u;
    uint32_t gicc_ctlr        = 0u;
    uint32_t gicc_pmr         = 0u;
    uint32_t isenabler1       = 0u; // bit 29 = ID 61
    uint32_t icfgr3           = 0u; // bits [27:26] = 0b01 (Active-HIGH level)
    uint32_t ipriority_id61   = 0u;
    uint32_t itargets_id61    = 0u;
    bool     id61_active      = false;
    bool     id61_pending_lat = false;
    uint64_t iar_acks         = 0u;
    uint64_t eoir_completions = 0u;
    uint64_t unconfigured_eoir_whilst_high = 0u;

    SC_HAS_PROCESS(ZynqScuGicTarget);
    explicit ZynqScuGicTarget(sc_core::sc_module_name name);
    bool is_cpu_irq_pending() const;
    bool is_id61_properly_configured() const;
    void on_irq_line_changed();
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

// ============================================================================
// 6. Zynq-7020 AXI Interconnect Router (M_AXI_GP0 + PS Peripherals)
// ============================================================================
struct ZynqAxiInterconnect : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZynqAxiInterconnect>    cpu_target{"cpu_target"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> npu_init{"npu_init"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> ddr_init{"ddr_init"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> uart_init{"uart_init"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> slcr_afi_init{"slcr_afi_init"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> gic_init{"gic_init"};
    tlm_utils::simple_initiator_socket<ZynqAxiInterconnect> gtimer_init{"gtimer_init"};

    uint64_t total_mmio_reads  = 0;
    uint64_t total_mmio_writes = 0;

    explicit ZynqAxiInterconnect(sc_core::sc_module_name name);
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

// ============================================================================
// 7. Engine A: Pure SystemC/TLM-2.0 ZedBoard NPU Subsystem (0x43C0_0000)
//    Models ABI 1.0 CSRs (0x0000), Isolation Supervisor (0x1000),
//    and ZedBoard ZED1 Extension + Cycle-Faithful 100 MHz PerfCounters (0x2000)
// ============================================================================
struct ZedboardNpuTlmSubsys : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZedboardNpuTlmSubsys>    s_axil_tlm{"s_axil_tlm"};
    tlm_utils::simple_initiator_socket<ZedboardNpuTlmSubsys> m_axi_hp0_tlm{"m_axi_hp0_tlm"};
    sc_core::sc_out<bool>                                    irq_o{"irq_o"};
    sc_core::sc_out<uint32_t>                                leds_o{"leds_o"};

    // CSR ABI 1.0 (0x0000)
    uint32_t status_reg       = 16u; // IDLE=16, BUSY=1, DONE=2, ERROR=4, QUIESCE=9
    uint32_t irq_enable       = 0u;
    uint32_t irq_status       = 0u;
    uint32_t error_code       = 0u;
    uint32_t reject_status    = 0u;
    std::array<uint32_t, 9> cfg{}; // A_LO, A_HI, B_LO, B_HI, C_LO, C_HI, M, N, K
    uint32_t action_index     = 0u;
    uint32_t action_count     = 0u;
    uint32_t jobs_completed   = 0u;

    // Isolation Supervisor (0x1000)
    bool     isolate_req      = false;
    bool     isolation_ack    = false;
    bool     recovered        = false;
    uint32_t iso_epoch        = 0u;
    uint32_t suppressed_r     = 0u;
    uint32_t suppressed_b     = 0u;

    // ZedBoard ZED1 Extension & 100 MHz Hardware Performance Counters (0x2000)
    bool     opt_a_bcast      = false;
    uint32_t last_tot_cyc     = 0u;
    uint32_t last_comp_cyc    = 0u;
    uint32_t last_rd_cyc      = 0u;
    uint32_t last_wr_cyc      = 0u;
    uint32_t last_ovl_cyc     = 0u;
    uint64_t sum_tot_cyc      = 0u;
    uint32_t sum_comp_cyc     = 0u;
    uint32_t sum_rd_cyc       = 0u;
    uint32_t sum_ovl_cyc      = 0u;

    // Defer START by one delta/clock step when testing BUSY reject or immediate isolation
    bool     hold_busy_Next   = false;
    sc_core::sc_time  job_finish_time = sc_core::SC_ZERO_TIME;
    sc_core::sc_event start_ev{"start_ev"};
    sc_core::sc_event resume_busy_ev{"resume_busy_ev"};
    sc_core::sc_event outputs_changed_ev{"outputs_changed_ev"};

    SC_HAS_PROCESS(ZedboardNpuTlmSubsys);
    explicit ZedboardNpuTlmSubsys(sc_core::sc_module_name name);

    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
    void worker_thread();
    void drive_outputs_method();
    void update_outputs();
    bool dma_burst(uint32_t addr, uint8_t* ptr, uint32_t len, bool is_write);
    uint32_t validate_job(uint64_t a, uint64_t b, uint64_t c,
                          uint32_t m, uint32_t n, uint32_t k,
                          bool bcast, uint32_t& out_actions) const;
};

#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
// ============================================================================
// 8. Engine B: Cycle-Accurate SystemC + Verilated RTL Co-Simulation Subsystem
//    Wraps Vzedboard_npu_subsys (14 synthesizable RTL modules + 132 SVAs)
//    with a TLM-2.0 <-> AXI4-Lite Master Bridge & 64-bit AXI4 HP0 DMA Slave Bridge
// ============================================================================
struct ZedboardNpuRtlSubsys : sc_core::sc_module {
    tlm_utils::simple_target_socket<ZedboardNpuRtlSubsys>    s_axil_tlm{"s_axil_tlm"};
    tlm_utils::simple_initiator_socket<ZedboardNpuRtlSubsys> m_axi_hp0_tlm{"m_axi_hp0_tlm"};
    sc_core::sc_out<bool>                                    irq_o{"irq_o"};
    sc_core::sc_out<uint32_t>                                leds_o{"leds_o"};

    sc_core::sc_clock aclk{"aclk", kPlClkPeriod};
    sc_core::sc_signal<bool> aresetn{"aresetn"};

    // AXI4-Lite Slave Signals
    sc_core::sc_signal<uint32_t> s_axil_awaddr{"s_axil_awaddr"};
    sc_core::sc_signal<uint32_t> s_axil_awprot{"s_axil_awprot"};
    sc_core::sc_signal<bool>     s_axil_awvalid{"s_axil_awvalid"};
    sc_core::sc_signal<bool>     s_axil_awready{"s_axil_awready"};
    sc_core::sc_signal<uint32_t> s_axil_wdata{"s_axil_wdata"};
    sc_core::sc_signal<uint32_t> s_axil_wstrb{"s_axil_wstrb"};
    sc_core::sc_signal<bool>     s_axil_wvalid{"s_axil_wvalid"};
    sc_core::sc_signal<bool>     s_axil_wready{"s_axil_wready"};
    sc_core::sc_signal<uint32_t> s_axil_bresp{"s_axil_bresp"};
    sc_core::sc_signal<bool>     s_axil_bvalid{"s_axil_bvalid"};
    sc_core::sc_signal<bool>     s_axil_bready{"s_axil_bready"};
    sc_core::sc_signal<uint32_t> s_axil_araddr{"s_axil_araddr"};
    sc_core::sc_signal<uint32_t> s_axil_arprot{"s_axil_arprot"};
    sc_core::sc_signal<bool>     s_axil_arvalid{"s_axil_arvalid"};
    sc_core::sc_signal<bool>     s_axil_arready{"s_axil_arready"};
    sc_core::sc_signal<uint32_t> s_axil_rdata{"s_axil_rdata"};
    sc_core::sc_signal<uint32_t> s_axil_rresp{"s_axil_rresp"};
    sc_core::sc_signal<bool>     s_axil_rvalid{"s_axil_rvalid"};
    sc_core::sc_signal<bool>     s_axil_rready{"s_axil_rready"};

    // AXI4 64-bit Master DMA Signals (S_AXI_HP0)
    sc_core::sc_signal<uint32_t> m_axi_dma_awid{"m_axi_dma_awid"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awaddr{"m_axi_dma_awaddr"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awlen{"m_axi_dma_awlen"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awsize{"m_axi_dma_awsize"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awburst{"m_axi_dma_awburst"};
    sc_core::sc_signal<bool>     m_axi_dma_awlock{"m_axi_dma_awlock"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awcache{"m_axi_dma_awcache"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awprot{"m_axi_dma_awprot"};
    sc_core::sc_signal<uint32_t> m_axi_dma_awqos{"m_axi_dma_awqos"};
    sc_core::sc_signal<bool>     m_axi_dma_awvalid{"m_axi_dma_awvalid"};
    sc_core::sc_signal<bool>     m_axi_dma_awready{"m_axi_dma_awready"};
    sc_core::sc_signal<uint64_t> m_axi_dma_wdata{"m_axi_dma_wdata"};
    sc_core::sc_signal<uint32_t> m_axi_dma_wstrb{"m_axi_dma_wstrb"};
    sc_core::sc_signal<bool>     m_axi_dma_wlast{"m_axi_dma_wlast"};
    sc_core::sc_signal<bool>     m_axi_dma_wvalid{"m_axi_dma_wvalid"};
    sc_core::sc_signal<bool>     m_axi_dma_wready{"m_axi_dma_wready"};
    sc_core::sc_signal<uint32_t> m_axi_dma_bid{"m_axi_dma_bid"};
    sc_core::sc_signal<uint32_t> m_axi_dma_bresp{"m_axi_dma_bresp"};
    sc_core::sc_signal<bool>     m_axi_dma_bvalid{"m_axi_dma_bvalid"};
    sc_core::sc_signal<bool>     m_axi_dma_bready{"m_axi_dma_bready"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arid{"m_axi_dma_arid"};
    sc_core::sc_signal<uint32_t> m_axi_dma_araddr{"m_axi_dma_araddr"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arlen{"m_axi_dma_arlen"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arsize{"m_axi_dma_arsize"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arburst{"m_axi_dma_arburst"};
    sc_core::sc_signal<bool>     m_axi_dma_arlock{"m_axi_dma_arlock"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arcache{"m_axi_dma_arcache"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arprot{"m_axi_dma_arprot"};
    sc_core::sc_signal<uint32_t> m_axi_dma_arqos{"m_axi_dma_arqos"};
    sc_core::sc_signal<bool>     m_axi_dma_arvalid{"m_axi_dma_arvalid"};
    sc_core::sc_signal<bool>     m_axi_dma_arready{"m_axi_dma_arready"};
    sc_core::sc_signal<uint32_t> m_axi_dma_rid{"m_axi_dma_rid"};
    sc_core::sc_signal<uint64_t> m_axi_dma_rdata{"m_axi_dma_rdata"};
    sc_core::sc_signal<uint32_t> m_axi_dma_rresp{"m_axi_dma_rresp"};
    sc_core::sc_signal<bool>     m_axi_dma_rlast{"m_axi_dma_rlast"};
    sc_core::sc_signal<bool>     m_axi_dma_rvalid{"m_axi_dma_rvalid"};
    sc_core::sc_signal<bool>     m_axi_dma_rready{"m_axi_dma_rready"};

    std::unique_ptr<::Vzedboard_npu_subsys> rtl;
    bool reset_done = false;
    uint64_t axi_hp0_rd_beats = 0;
    uint64_t axi_hp0_wr_beats = 0;
    bool cache_attr_verified  = false;

    SC_HAS_PROCESS(ZedboardNpuRtlSubsys);
    explicit ZedboardNpuRtlSubsys(sc_core::sc_module_name name);
    ~ZedboardNpuRtlSubsys() override;

    void ensure_reset_released();
    void b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
    void hp0_dma_responder_thread();
};
#endif

} // namespace zedboard_vp
