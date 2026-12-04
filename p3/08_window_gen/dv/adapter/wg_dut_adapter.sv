`timescale 1ns/1ps

// Port and observation binding for the frozen B3 harness.
module wg_dut #(parameter bit ENABLE_PINGPONG = 1'b1) (
  input  logic        aclk,
  input  logic        aresetn,
  input  logic [15:0] s_axil_awaddr,
  input  logic        s_axil_awvalid,
  output logic        s_axil_awready,
  input  logic [31:0] s_axil_wdata,
  input  logic [3:0]  s_axil_wstrb,
  input  logic        s_axil_wvalid,
  output logic        s_axil_wready,
  output logic [1:0]  s_axil_bresp,
  output logic        s_axil_bvalid,
  input  logic        s_axil_bready,
  input  logic [15:0] s_axil_araddr,
  input  logic        s_axil_arvalid,
  output logic        s_axil_arready,
  output logic [31:0] s_axil_rdata,
  output logic [1:0]  s_axil_rresp,
  output logic        s_axil_rvalid,
  input  logic        s_axil_rready,
  output logic [1:0]  m_awid,
  output logic [31:0] m_awaddr,
  output logic [7:0]  m_awlen,
  output logic [2:0]  m_awsize,
  output logic [1:0]  m_awburst,
  output logic        m_awlock,
  output logic [3:0]  m_awcache,
  output logic [2:0]  m_awprot,
  output logic [3:0]  m_awqos,
  output logic        m_awvalid,
  input  logic        m_awready,
  output logic [63:0] m_wdata,
  output logic [7:0]  m_wstrb,
  output logic        m_wlast,
  output logic        m_wvalid,
  input  logic        m_wready,
  input  logic [1:0]  m_bid,
  input  logic [1:0]  m_bresp,
  input  logic        m_bvalid,
  output logic        m_bready,
  output logic [1:0]  m_arid,
  output logic [31:0] m_araddr,
  output logic [7:0]  m_arlen,
  output logic [2:0]  m_arsize,
  output logic [1:0]  m_arburst,
  output logic        m_arlock,
  output logic [3:0]  m_arcache,
  output logic [2:0]  m_arprot,
  output logic [3:0]  m_arqos,
  output logic        m_arvalid,
  input  logic        m_arready,
  input  logic [1:0]  m_rid,
  input  logic [63:0] m_rdata,
  input  logic [1:0]  m_rresp,
  input  logic        m_rlast,
  input  logic        m_rvalid,
  output logic        m_rready,
  output logic        irq_o,
  // scratch-A observation (SPEC WG-A-03/04; bound to the design by the Part 2 adapter)
  output logic        obs_a_we,          // one scratch-A word committed this cycle
  output logic        obs_a_bank,        // physical scratch bank of the commit
  output logic [5:0]  obs_a_addr,        // word address u inside the bank
  output logic [63:0] obs_a_data,        // committed word, lane i = bits 8i+7..8i
  output logic        obs_a_ready,       // bank marked complete for compute
  output logic        obs_a_ready_bank,
  output logic        obs_comp_start,    // COMPUTE launch
  output logic        obs_comp_bank,     // A bank read by that launch
  output logic        obs_comp_busy,     // compute is reading obs_comp_bank
  output logic        obs_b_we,
  output logic        obs_b_bank,
  output logic [1:0]  obs_b_valid,
  output logic [31:0] obs_chunk,
  output logic        obs_epoch_clear,
  output logic        obs_epoch_dirty,
  output logic        obs_abort,
  output logic        obs_hold,
  output logic        obs_tme_owner,
  output logic        obs_row_offer,
  output logic        obs_priv_fire,
  output logic [63:0] obs_priv_addr,
  output logic [9:0]  obs_priv_bytes,
  output logic [31:0] obs_action_index,
  output logic        obs_job_done,
  output logic        obs_rd_pending,
  output logic [31:0] obs_drop_r, obs_drop_b,
  output logic        obs_row_pending,
  output logic        obs_gather_second,
  output logic        obs_collect,
  output logic        obs_buffer_drain,
  output logic        obs_validate,
  output logic [64:0] obs_a_end,
  output logic        obs_job_start,
  output logic        obs_isolate,
  output logic        obs_pending_commit,
  output logic [7:0]  obs_row_write_mask,
  output logic        obs_row_publish
);
  zedboard_npu_subsys u_subsys (
    .aclk(aclk),
    .aresetn(aresetn),
    .s_axil_awaddr(s_axil_awaddr),
    .s_axil_awvalid(s_axil_awvalid),
    .s_axil_awready(s_axil_awready),
    .s_axil_wdata(s_axil_wdata),
    .s_axil_wstrb(s_axil_wstrb),
    .s_axil_wvalid(s_axil_wvalid),
    .s_axil_wready(s_axil_wready),
    .s_axil_bresp(s_axil_bresp),
    .s_axil_bvalid(s_axil_bvalid),
    .s_axil_bready(s_axil_bready),
    .s_axil_araddr(s_axil_araddr),
    .s_axil_arvalid(s_axil_arvalid),
    .s_axil_arready(s_axil_arready),
    .s_axil_rdata(s_axil_rdata),
    .s_axil_rresp(s_axil_rresp),
    .s_axil_rvalid(s_axil_rvalid),
    .s_axil_rready(s_axil_rready),
    .m_axi_dma_awid(m_awid),
    .m_axi_dma_awaddr(m_awaddr),
    .m_axi_dma_awlen(m_awlen),
    .m_axi_dma_awsize(m_awsize),
    .m_axi_dma_awburst(m_awburst),
    .m_axi_dma_awlock(m_awlock),
    .m_axi_dma_awcache(m_awcache),
    .m_axi_dma_awprot(m_awprot),
    .m_axi_dma_awqos(m_awqos),
    .m_axi_dma_awvalid(m_awvalid),
    .m_axi_dma_awready(m_awready),
    .m_axi_dma_wdata(m_wdata),
    .m_axi_dma_wstrb(m_wstrb),
    .m_axi_dma_wlast(m_wlast),
    .m_axi_dma_wvalid(m_wvalid),
    .m_axi_dma_wready(m_wready),
    .m_axi_dma_bid(m_bid),
    .m_axi_dma_bresp(m_bresp),
    .m_axi_dma_bvalid(m_bvalid),
    .m_axi_dma_bready(m_bready),
    .m_axi_dma_arid(m_arid),
    .m_axi_dma_araddr(m_araddr),
    .m_axi_dma_arlen(m_arlen),
    .m_axi_dma_arsize(m_arsize),
    .m_axi_dma_arburst(m_arburst),
    .m_axi_dma_arlock(m_arlock),
    .m_axi_dma_arcache(m_arcache),
    .m_axi_dma_arprot(m_arprot),
    .m_axi_dma_arqos(m_arqos),
    .m_axi_dma_arvalid(m_arvalid),
    .m_axi_dma_arready(m_arready),
    .m_axi_dma_rid(m_rid),
    .m_axi_dma_rdata(m_rdata),
    .m_axi_dma_rresp(m_rresp),
    .m_axi_dma_rlast(m_rlast),
    .m_axi_dma_rvalid(m_rvalid),
    .m_axi_dma_rready(m_rready),
    .irq_o(irq_o),
    .s_axil_awprot(3'b000),
    .s_axil_arprot(3'b000),
    .leds_o()
  );

  // The WSL build selects the bank parameter in the scratch wrapper.
`ifndef VERILATOR
  defparam u_subsys.u_npu_wrapper.core.ENABLE_PINGPONG = ENABLE_PINGPONG;
`endif
  initial begin
    if (u_subsys.u_npu_wrapper.core.ENABLE_PINGPONG != ENABLE_PINGPONG)
      $fatal(1, "B3 bank parameter does not match the core");
  end

  assign obs_a_we = u_subsys.u_npu_wrapper.core.a_ram_we;
  assign obs_a_bank = u_subsys.u_npu_wrapper.core.wr_bank;
  assign obs_a_addr = u_subsys.u_npu_wrapper.core.a_ram_waddr[5:0];
  assign obs_a_data = u_subsys.u_npu_wrapper.core.a_ram_wdata;
  wire [1:0] a_valid = u_subsys.u_npu_wrapper.core.a_valid_q;
  logic [1:0] prev_a_valid;
  wire [1:0] new_a_valid = a_valid & ~prev_a_valid;
  always_ff @(posedge aclk) begin
    if (!aresetn) prev_a_valid <= '0;
    else prev_a_valid <= a_valid;
  end
  assign obs_a_ready = |new_a_valid;
  assign obs_a_ready_bank = new_a_valid[1];
  assign obs_comp_start = u_subsys.u_npu_wrapper.core.comp_start &&
                          u_subsys.u_npu_wrapper.core.comp_ready;
  assign obs_comp_busy = u_subsys.u_npu_wrapper.core.mon_comp_active_o;
  assign obs_comp_bank = obs_comp_start ? u_subsys.u_npu_wrapper.core.start_bank :
                                          u_subsys.u_npu_wrapper.core.rd_bank;

  assign obs_b_we = u_subsys.u_npu_wrapper.core.b_ram_we;
  assign obs_b_bank = u_subsys.u_npu_wrapper.core.wr_bank;
  assign obs_b_valid = u_subsys.u_npu_wrapper.core.b_valid_q;
  assign obs_chunk = u_subsys.u_npu_wrapper.core.mon_chunk_o;
  assign obs_epoch_clear = u_subsys.u_npu_wrapper.core.csr_start || u_subsys.u_npu_wrapper.core.reset_ack || u_subsys.u_npu_wrapper.core.recovery_ack_o;
  assign obs_epoch_dirty = (|u_subsys.u_npu_wrapper.core.u_window_gen.slot_valid_q) ||
                          (|u_subsys.u_npu_wrapper.core.u_window_gen.slot_tag_q[0]) || (|u_subsys.u_npu_wrapper.core.u_window_gen.slot_tag_q[1]) ||
                          (|u_subsys.u_npu_wrapper.core.u_window_gen.slot_tag_q[2]) || (|u_subsys.u_npu_wrapper.core.u_window_gen.slot_tag_q[3]) ||
                          (|u_subsys.u_npu_wrapper.core.u_window_gen.buf_wr_q) || (|u_subsys.u_npu_wrapper.core.u_window_gen.buf_rd_q) ||
                          (|u_subsys.u_npu_wrapper.core.u_window_gen.partial_word_q) || u_subsys.u_npu_wrapper.core.u_window_gen.s1_valid_q ||
                          u_subsys.u_npu_wrapper.core.u_window_gen.fast_beat_v_q || (|u_subsys.u_npu_wrapper.core.a_valid_q) || (|u_subsys.u_npu_wrapper.core.b_valid_q);
  assign obs_abort = u_subsys.u_npu_wrapper.core.abort_req;
  assign obs_hold = u_subsys.u_npu_wrapper.core.mon_fault_hold_o;
  assign obs_tme_owner = u_subsys.tm_owner_q;
  assign obs_row_offer = u_subsys.u_npu_wrapper.core.mon_wg_row_dma_o && u_subsys.npu_arvalid;
  assign obs_row_pending = u_subsys.u_npu_wrapper.core.mon_wg_row_dma_o && u_subsys.u_npu_wrapper.core.ar_owned;
  assign obs_gather_second = u_subsys.u_npu_wrapper.core.u_window_gen.s1_valid_q && u_subsys.u_npu_wrapper.core.u_window_gen.s1_pass1_q;
  assign obs_collect = u_subsys.u_npu_wrapper.core.col_we;

  assign obs_buffer_drain = u_subsys.u_npu_wrapper.core.u_window_gen.buf_rd_q != u_subsys.u_npu_wrapper.core.u_window_gen.buf_wr_q && !u_subsys.u_npu_wrapper.core.ar_owned;
  assign obs_validate = u_subsys.u_npu_wrapper.core.csr.phase_q == u_subsys.u_npu_wrapper.core.csr.VAL2;
  assign obs_a_end = u_subsys.u_npu_wrapper.core.csr.a_sum_v2_q;
  assign obs_job_start = u_subsys.u_npu_wrapper.core.mon_job_start_o;

  assign obs_priv_fire = u_subsys.u_npu_wrapper.core.wg_dma_cmd_valid &&
                         u_subsys.u_npu_wrapper.core.dma_ready;
  assign obs_priv_addr = u_subsys.u_npu_wrapper.core.wg_dma_cmd_addr;
  assign obs_priv_bytes = u_subsys.u_npu_wrapper.core.wg_dma_cmd_bytes;
  assign obs_action_index = u_subsys.u_npu_wrapper.core.mon_csrindex_o;
  assign obs_job_done = u_subsys.job_done_w;
  assign obs_rd_pending = u_subsys.rd_pend_w;
  assign obs_drop_r = u_subsys.sup_r_w;
  assign obs_drop_b = u_subsys.sup_b_w;

  assign obs_isolate = u_subsys.iso_req_w;
  assign obs_pending_commit = u_subsys.u_npu_wrapper.core.u_window_gen.a_we_q;

  wire [3:0] row_valid = u_subsys.u_npu_wrapper.core.u_window_gen.slot_valid_q;
  logic [3:0] prev_rows;
  always_ff @(posedge aclk) begin
    if (!aresetn) prev_rows <= 0;
    else prev_rows <= row_valid;
  end
  assign obs_row_write_mask = u_subsys.u_npu_wrapper.core.u_window_gen.lb_wbe_q;
  assign obs_row_publish = |(row_valid & ~prev_rows);

`ifdef VERILATOR
  initial begin
    string trace_name;
    if ($value$plusargs("B3_TRACE=%s", trace_name)) begin
      $dumpfile(trace_name);
      $dumpvars(1, wg_tb_top);
    end
  end
`endif
endmodule
