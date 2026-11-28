#include "zedboard_vp.hpp"
#include <cstdio>
#include <cstring>
#include <stdexcept>

namespace zedboard_vp {

static uint32_t load_le32(const unsigned char* p) {
    return static_cast<uint32_t>(p[0]) |
           (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}

static void store_le32(unsigned char* p, uint32_t v) {
    p[0] = static_cast<unsigned char>(v & 0xFFu);
    p[1] = static_cast<unsigned char>((v >> 8) & 0xFFu);
    p[2] = static_cast<unsigned char>((v >> 16) & 0xFFu);
    p[3] = static_cast<unsigned char>((v >> 24) & 0xFFu);
}

// ============================================================================
// 1. Zynq SLCR & S_AXI_HP0 AFI Write-FIFO Controller
// ============================================================================
ZynqSlcrAfiTarget::ZynqSlcrAfiTarget(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    socket.register_b_transport(this, &ZynqSlcrAfiTarget::b_transport);
}

void ZynqSlcrAfiTarget::notify_dma_write_burst(unsigned beats) {
    ++dma_write_bursts;
    wrdatafifo_level = (beats > 0xFFu) ? 0xFFu : beats;
    wrdebug_out_cmds = (1u << 1); // 1 outstanding write command in flight to SAM/DDRI
}

void ZynqSlcrAfiTarget::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    unsigned char* ptr = tx.get_data_ptr();
    unsigned len = tx.get_data_length();
    if (len != 4 || (addr & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    delay += sc_core::sc_time(10, sc_core::SC_NS);

    if (tx.is_write()) {
        uint32_t val = load_le32(ptr);
        if (addr == 0xF8000240u) {
            fpga_rst_ctrl = val & 0x1u;
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    // Read
    uint32_t rval = 0u;
    if (addr == 0xF8000240u) {
        rval = fpga_rst_ctrl;
    } else if (addr == 0xF8008020u) {
        ++afi_poll_reads;
        rval = wrdatafifo_level & 0xFFu;
        // Simulate realistic FIFO drain on poll so drain_hp0_wbufs() loops at least once
        if (!freeze_afi_fifo && wrdatafifo_level > 0u) {
            wrdatafifo_level = 0u;
        }
    } else if (addr == 0xF8008024u) {
        ++afi_poll_reads;
        rval = wrdebug_out_cmds & 0x1Eu;
        if (!freeze_afi_fifo && wrdatafifo_level == 0u && wrdebug_out_cmds > 0u) {
            wrdebug_out_cmds = 0u;
            ++afi_drain_events;
        }
    } else {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    store_le32(ptr, rval);
    tx.set_response_status(tlm::TLM_OK_RESPONSE);
}

// ============================================================================
// 2. Zynq PS DDR3 16 MiB Non-Cacheable DMA Target
// ============================================================================
ZynqDdr3Target::ZynqDdr3Target(sc_core::sc_module_name name, ZynqSlcrAfiTarget* afi_target)
    : sc_core::sc_module(name), mem(kDmaWindowBytes, 0u), afi(afi_target) {
    hp0_socket.register_b_transport(this, &ZynqDdr3Target::b_transport_hp0);
    hp0_socket.register_get_direct_mem_ptr(this, &ZynqDdr3Target::get_direct_mem_ptr);
    cpu_socket.register_b_transport(this, &ZynqDdr3Target::b_transport_cpu);
    cpu_socket.register_get_direct_mem_ptr(this, &ZynqDdr3Target::get_direct_mem_ptr);
}

uint8_t* ZynqDdr3Target::phys_ptr(uint32_t phys_addr) {
    if (phys_addr < kDmaWindowFirst || phys_addr > kDmaWindowLast) {
        std::fprintf(stderr, "[ZynqDdr3Target] FATAL: Out-of-window physical address 0x%08x\n", phys_addr);
        std::abort();
    }
    return &mem[phys_addr - kDmaWindowFirst];
}

void ZynqDdr3Target::b_transport_hp0(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint64_t addr = tx.get_address();
    unsigned len  = tx.get_data_length();
    unsigned char* ptr = tx.get_data_ptr();

    if (len == 0 || len > 128u || (addr & 7u) != 0u || (len & 7u) != 0u ||
        addr < kDmaWindowFirst || (addr + len - 1u) > kDmaWindowLast) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    // AXI4 4 KiB boundary rule check
    if ((addr >> 12) != ((addr + len - 1u) >> 12)) {
        ++boundary_4k_violations;
        tx.set_response_status(tlm::TLM_BURST_ERROR_RESPONSE);
        return;
    }

    uint32_t offset = static_cast<uint32_t>(addr - kDmaWindowFirst);
    if (tx.is_write()) {
        std::memcpy(&mem[offset], ptr, len);
        write_bytes += len;
        if (afi) {
            afi->notify_dma_write_burst(len / 8u);
        }
    } else {
        std::memcpy(ptr, &mem[offset], len);
        read_bytes += len;
    }

    bursts.push_back(DmaBurstRecord{
        static_cast<uint32_t>(addr),
        len,
        tx.is_write(),
        static_cast<uint64_t>(sc_core::sc_time_stamp().to_double())
    });

    delay += sc_core::sc_time((len / 8u) * 10u, sc_core::SC_NS);
    tx.set_response_status(tlm::TLM_OK_RESPONSE);
}

void ZynqDdr3Target::b_transport_cpu(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint64_t addr = tx.get_address();
    unsigned len  = tx.get_data_length();
    unsigned char* ptr = tx.get_data_ptr();

    if (len == 0 || addr < kDmaWindowFirst || (addr + len - 1u) > kDmaWindowLast) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    uint32_t offset = static_cast<uint32_t>(addr - kDmaWindowFirst);
    if (tx.is_write()) {
        std::memcpy(&mem[offset], ptr, len);
    } else {
        std::memcpy(ptr, &mem[offset], len);
    }

    delay += sc_core::sc_time(10, sc_core::SC_NS);
    tx.set_response_status(tlm::TLM_OK_RESPONSE);
}

bool ZynqDdr3Target::get_direct_mem_ptr(tlm::tlm_generic_payload& tx, tlm::tlm_dmi& dmi_data) {
    uint64_t addr = tx.get_address();
    if (addr < kDmaWindowFirst || addr > kDmaWindowLast) return false;
    dmi_data.set_dmi_ptr(mem.data());
    dmi_data.set_start_address(kDmaWindowFirst);
    dmi_data.set_end_address(kDmaWindowLast);
    dmi_data.allow_read_write();
    return true;
}

// ============================================================================
// 3. Zynq PS UART1 Target (0xE000_1000)
// ============================================================================
ZynqUart1Target::ZynqUart1Target(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    socket.register_b_transport(this, &ZynqUart1Target::b_transport);
}

uint32_t ZynqUart1Target::computed_baud_hz() const {
    if (baudgen == 0u) return 0u;
    // Zynq UART1 refclk = 50,000,000 Hz; Baud = 50e6 / (BAUDGEN * (BAUDDIV + 1))
    return 50000000u / (baudgen * (bauddiv + 1u));
}

void ZynqUart1Target::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    uint32_t off  = addr - kZynqUart1Base;
    unsigned char* ptr = tx.get_data_ptr();

    if (tx.get_data_length() != 4 || (off & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    delay += sc_core::sc_time(10, sc_core::SC_NS);

    if (tx.is_write()) {
        uint32_t val = load_le32(ptr);
        switch (off) {
            case 0x00u: // CR
                // TXRST (bit 1) and RXRST (bit 0) self-clear after reset pulse
                cr = val & ~0x03u;
                tx_enabled = ((cr & (1u << 4)) != 0u) && ((cr & (1u << 5)) == 0u);
                if (tx_enabled && mr == 0x20u && baudgen == 62u && bauddiv == 6u) {
                    hw_init_verified = true;
                }
                break;
            case 0x04u: // MR
                mr = val;
                break;
            case 0x0Cu: // IDR
                idr |= val;
                break;
            case 0x14u: // ISR (W1C)
                isr &= ~val;
                break;
            case 0x18u: // BAUDGEN
                baudgen = val;
                break;
            case 0x30u: { // FIFO
                char c = static_cast<char>(val & 0xFFu);
                if (!hw_init_verified) {
                    ++tx_Bytes_before_init;
                }
                if (c != '\r') {
                    tx_log.push_back(c);
                    if (echo_stdout) {
                        std::putchar(c);
                    }
                }
                break;
            }
            case 0x34u: // BAUDDIV
                bauddiv = val;
                break;
            default:
                break;
        }
        tx.set_response_status(tlm::TLM_OK_RESPONSE);
        return;
    }

    // Read
    uint32_t rval = 0u;
    switch (off) {
        case 0x00u: rval = cr; break;
        case 0x04u: rval = mr; break;
        case 0x14u: rval = isr; break;
        case 0x18u: rval = baudgen; break;
        case 0x2Cu: // SR: TXEMPTY=bit3 (1), TXFULL=bit4 (0), TACTIVE=bit11 (0)
            rval = (1u << 3);
            break;
        case 0x34u: rval = bauddiv; break;
        default:    rval = 0u; break;
    }
    store_le32(ptr, rval);
    tx.set_response_status(tlm::TLM_OK_RESPONSE);
}

// ============================================================================
// 4. ARM Cortex-A9 MPCore Global Timer (0xF8F0_0200)
// ============================================================================
ZynqGlobalTimerTarget::ZynqGlobalTimerTarget(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    socket.register_b_transport(this, &ZynqGlobalTimerTarget::b_transport);
}

uint64_t ZynqGlobalTimerTarget::current_ticks() const {
    if ((ctrl & 1u) == 0u) return 0u;
    uint64_t sim_ns = static_cast<uint64_t>(sc_core::sc_time_stamp().to_seconds() * 1e9 + 0.5);
    uint64_t total_ns = sim_ns + host_ns_accum;
    // PERIPHCLK = 333.333 MHz => 1 tick every 3 ns
    return total_ns / 3u;
}

void ZynqGlobalTimerTarget::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    uint32_t off  = addr - kArmGtimerBase;
    unsigned char* ptr = tx.get_data_ptr();

    if (tx.get_data_length() != 4 || (off & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    delay += sc_core::sc_time(3, sc_core::SC_NS);

    if (tx.is_write()) {
        uint32_t val = load_le32(ptr);
        if (off == 0x08u) {
            ctrl = val;
        }
        tx.set_response_status(tlm::TLM_OK_RESPONSE);
        return;
    }

    uint64_t ticks = current_ticks();
    uint32_t rval  = 0u;
    if (off == 0x00u) {
        ++read_count;
        rval = static_cast<uint32_t>(ticks & 0xFFFFFFFFull);
    } else if (off == 0x04u) {
        rval = static_cast<uint32_t>((ticks >> 32) & 0xFFFFFFFFull);
    } else if (off == 0x08u) {
        rval = ctrl;
    }
    store_le32(ptr, rval);
    tx.set_response_status(tlm::TLM_OK_RESPONSE);
}

// ============================================================================
// 5. ARM Cortex-A9 ScuGIC (GICC @ 0xF8F0_0100, GICD @ 0xF8F0_1000)
// ============================================================================
ZynqScuGicTarget::ZynqScuGicTarget(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    socket.register_b_transport(this, &ZynqScuGicTarget::b_transport);
    SC_METHOD(on_irq_line_changed);
    sensitive << irq_f2p_61;
    dont_initialize();
}

bool ZynqScuGicTarget::is_id61_properly_configured() const {
    constexpr uint32_t bit29 = (1u << (kZynqNpuIrqId - 32u));
    // ICFGR3 bits [27:26] must be 0b01 (Active-HIGH level-sensitive)
    uint32_t cfg_bits = (icfgr3 >> 26) & 0x3u;
    return (gicd_ctlr & 1u) != 0u &&
           (gicc_ctlr & 1u) != 0u &&
           (isenabler1 & bit29) != 0u &&
           (cfg_bits == 0x1u) &&
           (ipriority_id61 < gicc_pmr) &&
           ((itargets_id61 & 0x1u) != 0u);
}

bool ZynqScuGicTarget::is_cpu_irq_pending() const {
    if (!is_id61_properly_configured()) return false;
    return !id61_active && (irq_f2p_61.read() || id61_pending_lat);
}

void ZynqScuGicTarget::on_irq_line_changed() {
    if (irq_f2p_61.read()) {
        id61_pending_lat = true;
        irq_asserted_ev.notify(sc_core::SC_ZERO_TIME);
    } else {
        id61_pending_lat = false;
    }
}

void ZynqScuGicTarget::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    unsigned char* ptr = tx.get_data_ptr();

    if (tx.get_data_length() != 4 || (addr & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    delay += sc_core::sc_time(10, sc_core::SC_NS);

    // GICC (0xF8F0_0100 .. 0xF8F0_01FF)
    if (addr >= kArmGiccBase && addr <= kArmGiccLast) {
        uint32_t off = addr - kArmGiccBase;
        if (tx.is_write()) {
            uint32_t val = load_le32(ptr);
            if (off == 0x00u) {
                gicc_ctlr = val;
            } else if (off == 0x04u) {
                gicc_pmr = val & 0xFFu;
            } else if (off == 0x10u) { // EOIR
                uint32_t id = val & 0x3FFu;
                if (id == kZynqNpuIrqId && id61_active) {
                    id61_active = false;
                    ++eoir_completions;
                    // Level-sensitive check: if PL irq_o is STILL high when EOIR is written,
                    // the ISR failed to clear NPU_REG_IRQ_STATUS before EOIR!
                    if (irq_f2p_61.read()) {
                        ++unconfigured_eoir_whilst_high;
                        id61_pending_lat = true;
                        irq_asserted_ev.notify(sc_core::SC_ZERO_TIME);
                    } else {
                        id61_pending_lat = false;
                    }
                }
            }
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        } else {
            uint32_t rval = 0u;
            if (off == 0x00u) {
                rval = gicc_ctlr;
            } else if (off == 0x04u) {
                rval = gicc_pmr;
            } else if (off == 0x0Cu) { // IAR
                if (is_cpu_irq_pending()) {
                    id61_active      = true;
                    id61_pending_lat = false;
                    ++iar_acks;
                    rval = kZynqNpuIrqId;
                } else {
                    rval = 1023u; // Spurious ID
                }
            }
            store_le32(ptr, rval);
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
    }

    // GICD (0xF8F0_1000 .. 0xF8F0_1FFF)
    if (addr >= kArmGicdBase && addr <= kArmGicdLast) {
        uint32_t off = addr - kArmGicdBase;
        if (tx.is_write()) {
            uint32_t val = load_le32(ptr);
            if (off == 0x000u) {
                gicd_ctlr = val;
            } else if (off == 0x104u) { // ISENABLER1
                isenabler1 |= val;
                if (irq_f2p_61.read()) {
                    id61_pending_lat = true;
                    irq_asserted_ev.notify(sc_core::SC_ZERO_TIME);
                }
            } else if (off == 0x284u) { // ICPENDR1
                if ((val & (1u << (kZynqNpuIrqId - 32u))) && !irq_f2p_61.read()) {
                    id61_pending_lat = false;
                }
            } else if (off == 0x43Cu) { // IPRIORITYR for ID 60..63 (ID 61 is byte 1)
                ipriority_id61 = (val >> 8) & 0xFFu;
            } else if (off == 0x83Cu) { // ITARGETSR for ID 60..63 (ID 61 is byte 1)
                itargets_id61 = (val >> 8) & 0xFFu;
            } else if (off == 0xC0Cu) { // ICFGR3 for ID 48..63
                icfgr3 = val;
            }
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        } else {
            uint32_t rval = 0u;
            if (off == 0x000u) rval = gicd_ctlr;
            else if (off == 0x104u) rval = isenabler1;
            else if (off == 0x43Cu) rval = (ipriority_id61 << 8);
            else if (off == 0x83Cu) rval = (itargets_id61 << 8);
            else if (off == 0xC0Cu) rval = icfgr3;
            store_le32(ptr, rval);
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
    }

    tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
}

// ============================================================================
// 6. Zynq-7020 AXI Interconnect Router
// ============================================================================
ZynqAxiInterconnect::ZynqAxiInterconnect(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    cpu_target.register_b_transport(this, &ZynqAxiInterconnect::b_transport);
}

void ZynqAxiInterconnect::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    if (tx.is_write()) ++total_mmio_writes;
    else               ++total_mmio_reads;

    if (addr >= kNpuBaseAddr && addr <= kNpuSubsysLast) {
        npu_init->b_transport(tx, delay);
    } else if (addr >= kDmaWindowFirst && addr <= kDmaWindowLast) {
        ddr_init->b_transport(tx, delay);
    } else if (addr >= kZynqUart1Base && addr <= kZynqUart1Last) {
        uart_init->b_transport(tx, delay);
    } else if ((addr >= kZynqSlcrBase && addr <= kZynqSlcrLast) ||
               (addr >= kZynqAfiHp0Base && addr <= kZynqAfiHp0Last)) {
        slcr_afi_init->b_transport(tx, delay);
    } else if ((addr >= kArmGiccBase && addr <= kArmGiccLast) ||
               (addr >= kArmGicdBase && addr <= kArmGicdLast)) {
        gic_init->b_transport(tx, delay);
    } else if (addr >= kArmGtimerBase && addr <= kArmGtimerLast) {
        gtimer_init->b_transport(tx, delay);
    } else {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
    }
}

} // namespace zedboard_vp
