#include "zedboard_vp.hpp"
#include <algorithm>
#include <cstring>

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

ZedboardNpuTlmSubsys::ZedboardNpuTlmSubsys(sc_core::sc_module_name name)
    : sc_core::sc_module(name) {
    s_axil_tlm.register_b_transport(this, &ZedboardNpuTlmSubsys::b_transport);
    SC_THREAD(worker_thread);
    SC_METHOD(drive_outputs_method);
    sensitive << outputs_changed_ev;
}

void ZedboardNpuTlmSubsys::update_outputs() {
    outputs_changed_ev.notify(sc_core::SC_ZERO_TIME);
}

void ZedboardNpuTlmSubsys::drive_outputs_method() {
    bool irq_asserted = ((irq_enable & irq_status) != 0u);
    irq_o.write(irq_asserted);

    // ZedBoard LED mapping (LD0..LD7):
    // LD0: 100 MHz heartbeat, LD1: Busy/Quiesce, LD2: Done, LD3: Error,
    // LD4: Compute, LD5: AXI DMA, LD6: Ping-Pong Overlap, LD7: IRQ
    uint32_t leds = 0x01u; // LD0 heartbeat active
    if (status_reg == 1u || status_reg == 9u) leds |= (1u << 1);
    if (status_reg == 2u || last_tot_cyc > 0u) leds |= (1u << 2);
    if (status_reg == 4u)                      leds |= (1u << 3);
    if (last_comp_cyc > 0u)                    leds |= (1u << 4);
    if (last_rd_cyc > 0u || last_wr_cyc > 0u)  leds |= (1u << 5);
    if (last_ovl_cyc > 0u)                     leds |= (1u << 6);
    if (irq_asserted)                          leds |= (1u << 7);
    leds_o.write(leds);
}

uint32_t ZedboardNpuTlmSubsys::validate_job(uint64_t a, uint64_t b, uint64_t c,
                                            uint32_t m, uint32_t n, uint32_t k,
                                            bool bcast, uint32_t& out_actions) const {
    bool dim_bad = (m == 0u || m > 1024u || n == 0u || n > 256u || k == 0u || k > 4096u);
    uint32_t mt = (m + 7u) / 8u;
    uint32_t nt = (n + 7u) / 8u;
    uint32_t q  = (k + 63u) / 64u;
    uint32_t tiles   = mt * nt;
    uint32_t a_tiles = bcast ? mt : tiles;
    uint32_t apt     = 3u * q + 2u;
    out_actions      = tiles * apt;

    if (dim_bad || out_actions > 65536u) return 1u; // BAD_DIM
    if ((a & 7ull) != 0ull) return 2u; // UNALIGNED A

    uint64_t a_bytes = static_cast<uint64_t>(a_tiles) * static_cast<uint64_t>(q) * 512ull;
    uint64_t b_bytes = static_cast<uint64_t>(tiles)   * static_cast<uint64_t>(q) * 512ull;
    uint64_t c_bytes = static_cast<uint64_t>(tiles)   * 256ull;

    if (a + (a_bytes - 1ull) < a) return 3u;
    if ((b & 7ull) != 0ull) return 2u;
    if (b + (b_bytes - 1ull) < b) return 3u;
    if ((c & 7ull) != 0ull) return 2u;
    if (c + (c_bytes - 1ull) < c) return 3u;

    uint64_t a_last = a + a_bytes - 1ull;
    uint64_t b_last = b + b_bytes - 1ull;
    uint64_t c_last = c + c_bytes - 1ull;

    if ((a <= b_last && b <= a_last) ||
        (a <= c_last && c <= a_last) ||
        (b <= c_last && c <= b_last)) {
        return 4u; // ADDRESS_OVERLAP
    }

    if ((a_last >> 32) != 0ull || (b_last >> 32) != 0ull || (c_last >> 32) != 0ull ||
        a < kDmaWindowFirst || a_last > kDmaWindowLast ||
        b < kDmaWindowFirst || b_last > kDmaWindowLast ||
        c < kDmaWindowFirst || c_last > kDmaWindowLast) {
        return 9u; // OUT_OF_WINDOW
    }

    return 0u;
}

bool ZedboardNpuTlmSubsys::dma_burst(uint32_t addr, uint8_t* ptr, uint32_t len, bool is_write) {
    uint32_t cur_addr = addr;
    uint8_t* cur_ptr  = ptr;
    uint32_t rem      = len;

    while (rem > 0u) {
        // Respect 128-byte max burst and 4 KiB AXI boundary
        uint32_t page_rem  = 4096u - (cur_addr & 0xFFFu);
        uint32_t burst_len = std::min({rem, 128u, page_rem});

        tlm::tlm_generic_payload tx;
        sc_core::sc_time delay = sc_core::SC_ZERO_TIME;
        tx.set_command(is_write ? tlm::TLM_WRITE_COMMAND : tlm::TLM_READ_COMMAND);
        tx.set_address(cur_addr);
        tx.set_data_ptr(cur_ptr);
        tx.set_data_length(burst_len);
        tx.set_streaming_width(burst_len);
        tx.set_byte_enable_ptr(nullptr);
        tx.set_dmi_allowed(false);
        tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);

        m_axi_hp0_tlm->b_transport(tx, delay);
        if (tx.get_response_status() != tlm::TLM_OK_RESPONSE) {
            return false;
        }
        cur_addr += burst_len;
        cur_ptr  += burst_len;
        rem      -= burst_len;
    }
    return true;
}

void ZedboardNpuTlmSubsys::worker_thread() {
    update_outputs();
    for (;;) {
        sc_core::wait(start_ev);

        // Snapshot job parameters at START
        uint64_t a_base = (static_cast<uint64_t>(cfg[1]) << 32) | cfg[0];
        uint64_t b_base = (static_cast<uint64_t>(cfg[3]) << 32) | cfg[2];
        uint64_t c_base = (static_cast<uint64_t>(cfg[5]) << 32) | cfg[4];
        uint32_t m = cfg[6];
        uint32_t n = cfg[7];
        uint32_t k = cfg[8];
        bool bcast = opt_a_bcast;

        // 2-cycle validation pipeline (IDLE -> VAL1 -> VAL2)
        sc_core::wait(2 * kPlClkPeriod);

        uint32_t total_actions = 0u;
        uint32_t val_err = validate_job(a_base, b_base, c_base, m, n, k, bcast, total_actions);

        // Priority 1: Invalid job always enters ERROR(4) even if isolate_req was asserted during VAL1/VAL2
        if (val_err != 0u) {
            status_reg    = 4u; // ERROR
            error_code    = val_err;
            irq_status   |= 2u; // ERROR_IRQ
            action_index  = 0u;
            action_count  = 0u;
            update_outputs();
            continue;
        }

        // Priority 2: Valid job interrupted by isolation during VAL1/VAL2 enters QUIESCE(9) without starting
        if (isolate_req) {
            status_reg    = 9u; // QUIESCE
            isolation_ack = true;
            update_outputs();
            continue;
        }

        // Optional hold for busy-reject test
        if (hold_busy_Next) {
            hold_busy_Next = false;
            sc_core::wait(resume_busy_ev);
            if (isolate_req) {
                status_reg    = 9u;
                isolation_ack = true;
                update_outputs();
                continue;
            }
        }

        action_count = total_actions;
        action_index = 0u;

        uint32_t mt = (m + 7u) / 8u;
        uint32_t nt = (n + 7u) / 8u;
        uint32_t q  = (k + 63u) / 64u;
        uint32_t tiles = mt * nt;

        std::array<uint8_t, 512> abuf{};
        std::array<uint8_t, 512> bbuf{};
        std::array<uint8_t, 256> cbuf{};
        bool dma_failed = false;

        uint32_t comp_cyc = 0u;
        uint32_t ovl_cyc  = 0u;

        for (uint32_t mi = 0; mi < mt && !dma_failed; ++mi) {
            for (uint32_t nj = 0; nj < nt && !dma_failed; ++nj) {
                uint32_t tile = mi * nt + nj;
                int32_t acc[8][8] = {{0}};

                for (uint32_t c = 0; c < q; ++c) {
                    uint32_t a_slot = bcast ? (mi * q + c) : (tile * q + c);
                    uint32_t b_slot = tile * q + c;
                    uint32_t a_addr = static_cast<uint32_t>(a_base) + a_slot * 512u;
                    uint32_t b_addr = static_cast<uint32_t>(b_base) + b_slot * 512u;

                    if (!dma_burst(a_addr, abuf.data(), 512u, false) ||
                        !dma_burst(b_addr, bbuf.data(), 512u, false)) {
                        dma_failed = true;
                        break;
                    }
                    action_index += 2u;

                    uint32_t valid_k = (k - c * 64u < 64u) ? (k - c * 64u) : 64u;
                    comp_cyc += (valid_k + 17u);
                    if (c + 1u < q) {
                        ovl_cyc += (valid_k + 5u);
                    }

                    for (uint32_t kk = 0; kk < valid_k; ++kk) {
                        for (uint32_t r = 0; r < 8u; ++r) {
                            if (mi * 8u + r >= m) continue;
                            int32_t av = static_cast<int8_t>(abuf[kk * 8u + r]);
                            for (uint32_t col = 0; col < 8u; ++col) {
                                if (nj * 8u + col >= n) continue;
                                int32_t bv = static_cast<int8_t>(bbuf[kk * 8u + col]);
                                acc[r][col] += av * bv;
                            }
                        }
                    }
                    action_index += 1u;
                }

                if (dma_failed) break;

                // Drain & write C tile (64 x INT32 = 256 B)
                action_index += 1u;
                for (uint32_t r = 0; r < 8u; ++r) {
                    for (uint32_t col = 0; col < 8u; ++col) {
                        store_le32(&cbuf[(r * 8u + col) * 4u], static_cast<uint32_t>(acc[r][col]));
                    }
                }
                uint32_t c_addr = static_cast<uint32_t>(c_base) + tile * 256u;
                if (!dma_burst(c_addr, cbuf.data(), 256u, true)) {
                    dma_failed = true;
                    break;
                }
                action_index += 1u;
            }
        }

        if (dma_failed) {
            status_reg  = 4u; // ERROR
            error_code  = 5u; // DMA_FAULT
            irq_status |= 2u;
            update_outputs();
            continue;
        }

        // Cycle-accurate 100 MHz performance counter formulas matching zedboard_npu_subsys.sv RTL
        uint32_t rd_cyc  = tiles * q * 136u;
        uint32_t wr_cyc  = tiles * 36u;
        uint32_t tot_cyc = rd_cyc + comp_cyc - ovl_cyc + wr_cyc + tiles * 176u;

        // Advance SystemC time so total job duration from START to DONE equals tot_cyc * 10 ns
        uint32_t rem_cyc = (tot_cyc > 2u) ? (tot_cyc - 2u) : 1u;
        job_finish_time = sc_core::sc_time_stamp() + rem_cyc * kPlClkPeriod;
        sc_core::wait(rem_cyc * kPlClkPeriod);
        job_finish_time = sc_core::SC_ZERO_TIME;

        last_tot_cyc  = tot_cyc;
        last_comp_cyc = comp_cyc;
        last_rd_cyc   = rd_cyc;
        last_wr_cyc   = wr_cyc;
        last_ovl_cyc  = ovl_cyc;

        sum_tot_cyc  += tot_cyc;
        sum_comp_cyc += comp_cyc;
        sum_rd_cyc   += rd_cyc;
        sum_ovl_cyc  += ovl_cyc;

        ++jobs_completed;
        status_reg  = 2u; // DONE
        error_code  = 0u;
        irq_status |= 1u; // DONE_IRQ
        update_outputs();
    }
}

void ZedboardNpuTlmSubsys::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    uint32_t addr = static_cast<uint32_t>(tx.get_address());
    unsigned char* ptr = tx.get_data_ptr();

    if (tx.get_data_length() != 4 || (addr & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    delay += 2 * kPlClkPeriod;
    uint32_t page = (addr >> 12) & 0xFu;
    uint32_t off  = addr & 0xFFFu;

    // ------------------------------------------------------------------------
    // Page 0 (0x43C0_0000): NPU CSR ABI 1.0 (25 registers)
    // ------------------------------------------------------------------------
    if (page == 0x0u) {
        if (off > 96u) {
            tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
            return;
        }
        if (tx.is_write()) {
            uint32_t val = load_le32(ptr);
            if (off >= 32u && off <= 64u) {
                if (status_reg != 16u) { // Config only writable in IDLE(16)
                    tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                    return;
                }
                cfg[(off - 32u) >> 2] = val;
                tx.set_response_status(tlm::TLM_OK_RESPONSE);
                return;
            }
            switch (off) {
                case 0x04u: // CONTROL
                    if (val > 2u) {
                        tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                        return;
                    }
                    if (val == 1u) { // START
                        if (status_reg == 16u && !isolate_req) {
                            status_reg = 1u; // BUSY
                            error_code = 0u;
                            update_outputs();
                            start_ev.notify(sc_core::SC_ZERO_TIME);
                        } else if (status_reg == 16u && isolate_req) {
                            status_reg    = 9u; // QUIESCE
                            isolation_ack = true;
                            update_outputs();
                        } else {
                            reject_status = 1u;
                        }
                    } else if (val == 2u) { // SOFT_RESET
                        if (status_reg == 2u || status_reg == 4u) {
                            status_reg    = 16u;
                            irq_status    = 0u;
                            error_code    = 0u;
                            reject_status = 0u;
                            action_index  = 0u;
                            action_count  = 0u;
                            update_outputs();
                        }
                    }
                    tx.set_response_status(tlm::TLM_OK_RESPONSE);
                    return;

                case 0x0Cu: // IRQ_ENABLE
                    if (val > 3u) {
                        tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                        return;
                    }
                    irq_enable = val;
                    update_outputs();
                    tx.set_response_status(tlm::TLM_OK_RESPONSE);
                    return;

                case 0x10u: // IRQ_STATUS (W1C)
                    if (val > 3u) {
                        tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                        return;
                    }
                    irq_status &= ~val;
                    if (((status_reg == 2u) && (val & 1u)) ||
                        ((status_reg == 4u) && (val & 2u))) {
                        status_reg   = 16u; // Return to IDLE
                        error_code   = 0u;
                        action_index = 0u;
                        action_count = 0u;
                    }
                    update_outputs();
                    tx.set_response_status(tlm::TLM_OK_RESPONSE);
                    return;

                case 0x18u: // REJECT_STATUS (W1C)
                    if (val > 1u) {
                        tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                        return;
                    }
                    if (val & 1u) reject_status = 0u;
                    tx.set_response_status(tlm::TLM_OK_RESPONSE);
                    return;

                default:
                    tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                    return;
            }
        } else {
            uint32_t rval = 0u;
            if (off >= 32u && off <= 64u) {
                rval = cfg[(off - 32u) >> 2];
            } else {
                switch (off) {
                    case 0x00u: rval = 0x4E505530u; break; // "NPU0"
                    case 0x04u: rval = 0u; break;
                    case 0x08u:
                        rval = status_reg;
                        if (status_reg == 1u && !hold_busy_Next &&
                            job_finish_time > sc_core::sc_time_stamp()) {
                            sc_core::sc_time rem = job_finish_time - sc_core::sc_time_stamp();
                            if (rem > 4 * kPlClkPeriod) {
                                delay = rem / 2;
                            }
                        }
                        break;
                    case 0x0Cu: rval = irq_enable; break;
                    case 0x10u: rval = irq_status; break;
                    case 0x14u: rval = error_code; break;
                    case 0x18u: rval = reject_status; break;
                    case 0x1Cu: rval = 0x00010000u; break; // ABI v1.0
                    case 0x44u: rval = action_index; break;
                    case 0x48u: rval = action_count; break;
                    case 0x4Cu: rval = jobs_completed; break;
                    case 0x50u: rval = 15u; break;
                    case 0x54u: rval = 1024u; break;
                    case 0x58u: rval = 256u; break;
                    case 0x5Cu: rval = 4096u; break;
                    case 0x60u: rval = 65536u; break;
                    default:    rval = 0u; break;
                }
            }
            store_le32(ptr, rval);
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
    }

    // ------------------------------------------------------------------------
    // Page 1 (0x43C0_1000): NPU Isolation Supervisor
    // ------------------------------------------------------------------------
    if (page == 0x1u) {
        if (off > 16u) {
            tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
            return;
        }
        if (tx.is_write()) {
            uint32_t val = load_le32(ptr);
            if (off != 0x00u || (val != 1u && val != 2u && val != 4u)) {
                tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                return;
            }
            if (val == 1u) { // REQUEST
                if (!isolate_req) {
                    isolate_req   = true;
                    isolation_ack = true;
                    recovered     = false;
                    ++iso_epoch;
                    if (status_reg == 1u) {
                        status_reg = 9u; // QUIESCE
                    }
                    update_outputs();
                }
            } else if (val == 2u) { // RESET
                if (!isolation_ack) {
                    tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                    return;
                }
                recovered     = true;
                status_reg    = 16u; // Clean IDLE
                irq_status    = 0u;
                error_code    = 0u;
                reject_status = 0u;
                action_index  = 0u;
                action_count  = 0u;
                update_outputs();
            } else if (val == 4u) { // RELEASE
                if (!recovered) {
                    tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                    return;
                }
                isolate_req   = false;
                isolation_ack = false;
                recovered     = false;
                update_outputs();
            }
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        } else {
            uint32_t rval = 0u;
            switch (off) {
                case 0x04u:
                    rval = (static_cast<uint32_t>(recovered) << 2) |
                           (static_cast<uint32_t>(isolation_ack) << 1) |
                           static_cast<uint32_t>(isolate_req);
                    break;
                case 0x08u: rval = iso_epoch; break;
                case 0x0Cu: rval = suppressed_r; break;
                case 0x10u: rval = suppressed_b; break;
                default:    rval = 0u; break;
            }
            store_le32(ptr, rval);
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
    }

    // ------------------------------------------------------------------------
    // Page 2 (0x43C0_2000): ZedBoard ZED1 Extension & 100 MHz PerfCounters
    // ------------------------------------------------------------------------
    if (page == 0x2u) {
        if (tx.is_write()) {
            uint32_t val = load_le32(ptr);
            if (off != 0x00u) {
                tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE);
                return;
            }
            opt_a_bcast = ((val & 1u) != 0u);
            if ((val & 2u) != 0u) { // PERF_CLEAR pulse
                last_tot_cyc  = 0u;
                last_comp_cyc = 0u;
                last_rd_cyc   = 0u;
                last_wr_cyc   = 0u;
                last_ovl_cyc  = 0u;
                sum_tot_cyc   = 0u;
                sum_comp_cyc  = 0u;
                sum_rd_cyc    = 0u;
                sum_ovl_cyc   = 0u;
            }
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        } else {
            uint32_t rval = 0u;
            switch (off) {
                case 0x00u: rval = static_cast<uint32_t>(opt_a_bcast); break;
                case 0x04u: rval = 0x5A454431u; break; // "ZED1"
                case 0x08u: rval = last_tot_cyc; break;
                case 0x0Cu: rval = last_comp_cyc; break;
                case 0x10u: rval = last_rd_cyc; break;
                case 0x14u: rval = last_wr_cyc; break;
                case 0x18u: rval = last_ovl_cyc; break;
                case 0x1Cu: rval = static_cast<uint32_t>(sum_tot_cyc & 0xFFFFFFFFull); break;
                case 0x20u: rval = static_cast<uint32_t>((sum_tot_cyc >> 32) & 0xFFFFFFFFull); break;
                case 0x24u: rval = sum_comp_cyc; break;
                case 0x28u: rval = sum_rd_cyc; break;
                case 0x2Cu: rval = sum_ovl_cyc; break;
                case 0x30u: rval = 100000000u; break; // 100 MHz
                case 0x34u: rval = kDmaWindowFirst; break;
                case 0x38u: rval = kDmaWindowLast; break;
                default:
                    tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
                    return;
            }
            store_le32(ptr, rval);
            tx.set_response_status(tlm::TLM_OK_RESPONSE);
            return;
        }
    }

    tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
}

} // namespace zedboard_vp
