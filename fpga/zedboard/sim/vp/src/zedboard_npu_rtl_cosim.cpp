#include "zedboard_vp.hpp"

#ifdef ZB_VP_ENABLE_VERILATOR_COSIM
#include "Vzedboard_npu_subsys.h"
#include <verilated.h>
#include <array>
#include <cstdio>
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

static uint64_t load_le64(const unsigned char* p) {
    uint64_t v = 0;
    for (unsigned b = 0; b < 8; ++b) {
        v |= (static_cast<uint64_t>(p[b]) << (8u * b));
    }
    return v;
}

static void store_le64(unsigned char* p, uint64_t v) {
    for (unsigned b = 0; b < 8; ++b) {
        p[b] = static_cast<unsigned char>((v >> (8u * b)) & 0xFFu);
    }
}

ZedboardNpuRtlSubsys::ZedboardNpuRtlSubsys(sc_core::sc_module_name name)
    : sc_core::sc_module(name),
      rtl(std::make_unique<::Vzedboard_npu_subsys>("u_rtl_zedboard_npu_subsys")) {
    s_axil_tlm.register_b_transport(this, &ZedboardNpuRtlSubsys::b_transport);

    // Bind clock, reset, IRQ, and LEDs
    rtl->aclk(aclk);
    rtl->aresetn(aresetn);
    rtl->irq_o(irq_o);
    rtl->leds_o(leds_o);

    // Bind AXI4-Lite Slave (M_AXI_GP0)
    rtl->s_axil_awaddr(s_axil_awaddr);
    rtl->s_axil_awprot(s_axil_awprot);
    rtl->s_axil_awvalid(s_axil_awvalid);
    rtl->s_axil_awready(s_axil_awready);
    rtl->s_axil_wdata(s_axil_wdata);
    rtl->s_axil_wstrb(s_axil_wstrb);
    rtl->s_axil_wvalid(s_axil_wvalid);
    rtl->s_axil_wready(s_axil_wready);
    rtl->s_axil_bresp(s_axil_bresp);
    rtl->s_axil_bvalid(s_axil_bvalid);
    rtl->s_axil_bready(s_axil_bready);
    rtl->s_axil_araddr(s_axil_araddr);
    rtl->s_axil_arprot(s_axil_arprot);
    rtl->s_axil_arvalid(s_axil_arvalid);
    rtl->s_axil_arready(s_axil_arready);
    rtl->s_axil_rdata(s_axil_rdata);
    rtl->s_axil_rresp(s_axil_rresp);
    rtl->s_axil_rvalid(s_axil_rvalid);
    rtl->s_axil_rready(s_axil_rready);

    // Bind AXI4 64-bit Master DMA (S_AXI_HP0)
    rtl->m_axi_dma_awid(m_axi_dma_awid);
    rtl->m_axi_dma_awaddr(m_axi_dma_awaddr);
    rtl->m_axi_dma_awlen(m_axi_dma_awlen);
    rtl->m_axi_dma_awsize(m_axi_dma_awsize);
    rtl->m_axi_dma_awburst(m_axi_dma_awburst);
    rtl->m_axi_dma_awlock(m_axi_dma_awlock);
    rtl->m_axi_dma_awcache(m_axi_dma_awcache);
    rtl->m_axi_dma_awprot(m_axi_dma_awprot);
    rtl->m_axi_dma_awqos(m_axi_dma_awqos);
    rtl->m_axi_dma_awvalid(m_axi_dma_awvalid);
    rtl->m_axi_dma_awready(m_axi_dma_awready);
    rtl->m_axi_dma_wdata(m_axi_dma_wdata);
    rtl->m_axi_dma_wstrb(m_axi_dma_wstrb);
    rtl->m_axi_dma_wlast(m_axi_dma_wlast);
    rtl->m_axi_dma_wvalid(m_axi_dma_wvalid);
    rtl->m_axi_dma_wready(m_axi_dma_wready);
    rtl->m_axi_dma_bid(m_axi_dma_bid);
    rtl->m_axi_dma_bresp(m_axi_dma_bresp);
    rtl->m_axi_dma_bvalid(m_axi_dma_bvalid);
    rtl->m_axi_dma_bready(m_axi_dma_bready);
    rtl->m_axi_dma_arid(m_axi_dma_arid);
    rtl->m_axi_dma_araddr(m_axi_dma_araddr);
    rtl->m_axi_dma_arlen(m_axi_dma_arlen);
    rtl->m_axi_dma_arsize(m_axi_dma_arsize);
    rtl->m_axi_dma_arburst(m_axi_dma_arburst);
    rtl->m_axi_dma_arlock(m_axi_dma_arlock);
    rtl->m_axi_dma_arcache(m_axi_dma_arcache);
    rtl->m_axi_dma_arprot(m_axi_dma_arprot);
    rtl->m_axi_dma_arqos(m_axi_dma_arqos);
    rtl->m_axi_dma_arvalid(m_axi_dma_arvalid);
    rtl->m_axi_dma_arready(m_axi_dma_arready);
    rtl->m_axi_dma_rid(m_axi_dma_rid);
    rtl->m_axi_dma_rdata(m_axi_dma_rdata);
    rtl->m_axi_dma_rresp(m_axi_dma_rresp);
    rtl->m_axi_dma_rlast(m_axi_dma_rlast);
    rtl->m_axi_dma_rvalid(m_axi_dma_rvalid);
    rtl->m_axi_dma_rready(m_axi_dma_rready);

    SC_THREAD(hp0_dma_responder_thread);
}

ZedboardNpuRtlSubsys::~ZedboardNpuRtlSubsys() {
    if (rtl) {
        rtl->final();
    }
}

void ZedboardNpuRtlSubsys::ensure_reset_released() {
    if (reset_done) return;
    aresetn.write(false);
    s_axil_awaddr.write(0u);
    s_axil_awprot.write(0u);
    s_axil_awvalid.write(false);
    s_axil_wdata.write(0u);
    s_axil_wstrb.write(0u);
    s_axil_wvalid.write(false);
    s_axil_bready.write(false);
    s_axil_araddr.write(0u);
    s_axil_arprot.write(0u);
    s_axil_arvalid.write(false);
    s_axil_rready.write(false);

    for (int i = 0; i < 5; ++i) {
        sc_core::wait(aclk.negedge_event());
    }
    aresetn.write(true);
    for (int i = 0; i < 5; ++i) {
        sc_core::wait(aclk.negedge_event());
    }
    reset_done = true;
}

void ZedboardNpuRtlSubsys::b_transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    // Wait out any pending delay before driving pin-level AXI4-Lite
    if (delay > sc_core::SC_ZERO_TIME) {
        sc_core::wait(delay);
        delay = sc_core::SC_ZERO_TIME;
    }

    ensure_reset_released();

    uint32_t addr = static_cast<uint32_t>(tx.get_address()) & 0xFFFFu;
    unsigned char* ptr = tx.get_data_ptr();
    if (tx.get_data_length() != 4 || (addr & 3u) != 0u) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE);
        return;
    }

    // Align to 1 ns after posedge aclk (same as #1 in SystemVerilog TB)
    sc_core::wait(aclk.posedge_event());
    sc_core::wait(1, sc_core::SC_NS);

    if (tx.is_write()) {
        uint32_t wval = load_le32(ptr);
        bool aw_done = false;
        bool w_done  = false;

        s_axil_awaddr.write(addr);
        s_axil_awvalid.write(true);
        s_axil_wdata.write(wval);
        s_axil_wstrb.write(0xFu);
        s_axil_wvalid.write(true);
        s_axil_bready.write(true);

        while (!(aw_done && w_done)) {
            sc_core::wait(aclk.negedge_event()); // Sample 4 ns later (mid-cycle, stable)
            if (s_axil_awvalid.read() && s_axil_awready.read()) aw_done = true;
            if (s_axil_wvalid.read()  && s_axil_wready.read())  w_done  = true;

            sc_core::wait(aclk.posedge_event()); // Let RTL capture at posedge
            sc_core::wait(1, sc_core::SC_NS);
            if (aw_done) s_axil_awvalid.write(false);
            if (w_done)  s_axil_wvalid.write(false);
        }

        // Wait for BVALID
        for (;;) {
            sc_core::wait(aclk.negedge_event());
            if (s_axil_bvalid.read()) break;
            sc_core::wait(aclk.posedge_event());
            sc_core::wait(1, sc_core::SC_NS);
        }
        uint32_t bresp = s_axil_bresp.read();
        sc_core::wait(aclk.posedge_event()); // Complete B handshake at posedge
        sc_core::wait(1, sc_core::SC_NS);
        s_axil_bready.write(false);

        tx.set_response_status((bresp == 0u) ? tlm::TLM_OK_RESPONSE : tlm::TLM_COMMAND_ERROR_RESPONSE);
    } else {
        s_axil_araddr.write(addr);
        s_axil_arvalid.write(true);
        s_axil_rready.write(true);

        for (;;) {
            sc_core::wait(aclk.negedge_event());
            if (s_axil_arvalid.read() && s_axil_arready.read()) {
                sc_core::wait(aclk.posedge_event()); // RTL latches AR at posedge
                sc_core::wait(1, sc_core::SC_NS);
                s_axil_arvalid.write(false);
                break;
            }
            sc_core::wait(aclk.posedge_event());
            sc_core::wait(1, sc_core::SC_NS);
        }

        // Wait for RVALID
        for (;;) {
            sc_core::wait(aclk.negedge_event());
            if (s_axil_rvalid.read()) break;
            sc_core::wait(aclk.posedge_event());
            sc_core::wait(1, sc_core::SC_NS);
        }
        uint32_t rval  = s_axil_rdata.read();
        uint32_t rresp = s_axil_rresp.read();
        sc_core::wait(aclk.posedge_event()); // Complete R handshake at posedge
        sc_core::wait(1, sc_core::SC_NS);
        s_axil_rready.write(false);

        store_le32(ptr, rval);
        tx.set_response_status((rresp == 0u) ? tlm::TLM_OK_RESPONSE : tlm::TLM_COMMAND_ERROR_RESPONSE);
    }
}

void ZedboardNpuRtlSubsys::hp0_dma_responder_thread() {
    bool     rd_busy = false;
    bool     wr_busy = false;
    uint32_t rd_addr = 0u;
    uint32_t wr_addr = 0u;
    uint32_t rd_rem  = 0u;
    uint32_t wr_beats_cur = 0u;
    std::array<uint8_t, 128> rd_burst_buf{};
    std::array<uint8_t, 128> wr_burst_buf{};
    uint32_t rd_beat_idx = 0u;
    uint32_t wr_base_addr = 0u;

    m_axi_dma_arready.write(true);
    m_axi_dma_awready.write(true);
    m_axi_dma_wready.write(false);
    m_axi_dma_rvalid.write(false);
    m_axi_dma_rlast.write(false);
    m_axi_dma_rdata.write(0ull);
    m_axi_dma_rresp.write(0u);
    m_axi_dma_rid.write(0u);
    m_axi_dma_bvalid.write(false);
    m_axi_dma_bresp.write(0u);
    m_axi_dma_bid.write(0u);

    for (;;) {
        // Sample stable signal values at negedge (5 ns before posedge aclk)
        sc_core::wait(aclk.negedge_event());

        bool rst_n   = aresetn.read();
        bool arvalid = m_axi_dma_arvalid.read();
        bool arready = m_axi_dma_arready.read();
        uint32_t araddr = m_axi_dma_araddr.read();
        uint32_t arlen  = m_axi_dma_arlen.read();
        bool rvalid  = m_axi_dma_rvalid.read();
        bool rready  = m_axi_dma_rready.read();

        bool awvalid = m_axi_dma_awvalid.read();
        bool awready = m_axi_dma_awready.read();
        uint32_t awaddr = m_axi_dma_awaddr.read();
        bool wvalid  = m_axi_dma_wvalid.read();
        bool wready  = m_axi_dma_wready.read();
        uint64_t wdata = m_axi_dma_wdata.read();
        uint32_t wstrb = m_axi_dma_wstrb.read();
        bool wlast   = m_axi_dma_wlast.read();
        bool bvalid  = m_axi_dma_bvalid.read();
        bool bready  = m_axi_dma_bready.read();

        if (rst_n && (arvalid || awvalid)) {
            if (m_axi_dma_awcache.read() == 0x2u && m_axi_dma_arcache.read() == 0x3u) {
                cache_attr_verified = true;
            }
        }

        // Wait until 1 ns AFTER posedge aclk to update slave registered outputs
        sc_core::wait(aclk.posedge_event());
        sc_core::wait(1, sc_core::SC_NS);

        if (!rst_n) {
            rd_busy = false;
            wr_busy = false;
            m_axi_dma_arready.write(true);
            m_axi_dma_awready.write(true);
            m_axi_dma_wready.write(false);
            m_axi_dma_rvalid.write(false);
            m_axi_dma_rlast.write(false);
            m_axi_dma_bvalid.write(false);
            continue;
        }

        // 1. Read Channel State Machine (matching zedboard_subsys_tb.sv lines 125-141)
        if (arvalid && arready) {
            rd_busy = true;
            rd_addr = araddr;
            rd_rem  = arlen;
            rd_beat_idx = 0u;
            uint32_t total_bytes = (arlen + 1u) * 8u;

            // Fetch burst via TLM-2.0 from ZynqDdr3Target
            tlm::tlm_generic_payload tx;
            sc_core::sc_time delay = sc_core::SC_ZERO_TIME;
            tx.set_command(tlm::TLM_READ_COMMAND);
            tx.set_address(rd_addr);
            tx.set_data_ptr(rd_burst_buf.data());
            tx.set_data_length(total_bytes);
            tx.set_streaming_width(total_bytes);
            tx.set_byte_enable_ptr(nullptr);
            tx.set_dmi_allowed(false);
            tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);
            m_axi_hp0_tlm->b_transport(tx, delay);

            m_axi_dma_rdata.write(load_le64(&rd_burst_buf[0]));
            m_axi_dma_rvalid.write(true);
            m_axi_dma_rlast.write(arlen == 0u);
        } else if (rvalid && rready) {
            ++axi_hp0_rd_beats;
            if (rd_rem == 0u) {
                m_axi_dma_rvalid.write(false);
                m_axi_dma_rlast.write(false);
                rd_busy = false;
            } else {
                rd_addr += 8u;
                rd_rem  -= 1u;
                ++rd_beat_idx;
                m_axi_dma_rdata.write(load_le64(&rd_burst_buf[rd_beat_idx * 8u]));
                m_axi_dma_rlast.write(rd_rem == 0u);
            }
        }

        // 2. Write Channel State Machine (matching zedboard_subsys_tb.sv lines 143-157)
        if (bvalid && bready) {
            m_axi_dma_bvalid.write(false);
            bvalid = false;
        }
        if (awvalid && awready) {
            wr_busy      = true;
            wr_addr      = awaddr;
            wr_base_addr = awaddr;
            wr_beats_cur = 0u;
        }
        if (wvalid && wready) {
            ++axi_hp0_wr_beats;
            store_le64(&wr_burst_buf[wr_beats_cur * 8u], wdata);
            (void)wstrb;
            wr_addr += 8u;
            ++wr_beats_cur;
            if (wlast) {
                uint32_t total_bytes = wr_beats_cur * 8u;
                tlm::tlm_generic_payload tx;
                sc_core::sc_time delay = sc_core::SC_ZERO_TIME;
                tx.set_command(tlm::TLM_WRITE_COMMAND);
                tx.set_address(wr_base_addr);
                tx.set_data_ptr(wr_burst_buf.data());
                tx.set_data_length(total_bytes);
                tx.set_streaming_width(total_bytes);
                tx.set_byte_enable_ptr(nullptr);
                tx.set_dmi_allowed(false);
                tx.set_response_status(tlm::TLM_INCOMPLETE_RESPONSE);
                m_axi_hp0_tlm->b_transport(tx, delay);

                wr_busy = false;
                m_axi_dma_bvalid.write(true);
                bvalid = true;
            }
        }

        // Update combinational ready flags
        m_axi_dma_arready.write(!rd_busy);
        m_axi_dma_awready.write(!wr_busy && !bvalid);
        m_axi_dma_wready.write(wr_busy);
    }
}

} // namespace zedboard_vp
#endif
