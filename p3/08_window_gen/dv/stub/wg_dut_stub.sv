// ============================================================================================
//  COMPILE-ONLY STUB.  NOT A MODEL OF THE WINDOW GENERATOR.  NEVER COUNTS AS EVIDENCE.
// ============================================================================================
// Purpose: let the B3 testbench compile and elaborate standalone (Questa, Verilator) before
// the B2 RTL exists. It exposes the SPEC-level port list the testbench drives: the
// zedboard_npu_subsys AXI4-Lite slave / AXI4 HP0 master / IRQ ports plus the scratch-A
// observation ports that the Part 2 adapter (adapter/wg_dut_adapter.sv) binds to the real
// design. The stub answers AXI4-Lite with OKAY and read data 0 and never issues DMA, so every
// legal job must FAIL against it. run_*: "stub" mode expects B3_RESULT FAIL (negative control
// showing the testbench is not vacuous).
`timescale 1ns/1ps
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
  // ---- AXI4-Lite: accept everything, answer OKAY / zero (STUB) ----
  logic aw_got, w_got;
  assign s_axil_awready = !aw_got && !s_axil_bvalid;
  assign s_axil_wready  = !w_got  && !s_axil_bvalid;
  assign s_axil_bresp   = 2'b00;
  assign s_axil_rresp   = 2'b00;
  assign s_axil_rdata   = 32'd0;
  assign s_axil_arready = !s_axil_rvalid;
  always_ff @(posedge aclk) begin
    if (!aresetn) begin
      aw_got <= 1'b0; w_got <= 1'b0; s_axil_bvalid <= 1'b0; s_axil_rvalid <= 1'b0;
    end else begin
      if (s_axil_awvalid && s_axil_awready) aw_got <= 1'b1;
      if (s_axil_wvalid && s_axil_wready)   w_got  <= 1'b1;
      if ((aw_got || (s_axil_awvalid && s_axil_awready)) && (w_got || (s_axil_wvalid && s_axil_wready))
          && !s_axil_bvalid) begin
        s_axil_bvalid <= 1'b1; aw_got <= 1'b0; w_got <= 1'b0;
      end
      if (s_axil_bvalid && s_axil_bready) s_axil_bvalid <= 1'b0;
      if (s_axil_arvalid && s_axil_arready) s_axil_rvalid <= 1'b1;
      else if (s_axil_rvalid && s_axil_rready) s_axil_rvalid <= 1'b0;
    end
  end
  // ---- AXI4 master: idle (STUB) ----
  assign {m_awid, m_awaddr, m_awlen, m_awlock, m_awcache, m_awprot, m_awqos, m_awvalid} = '0;
  assign m_awsize = 3'd3; assign m_awburst = 2'b01;
  assign {m_wdata, m_wstrb, m_wlast, m_wvalid} = '0;
  assign {m_arid, m_araddr, m_arlen, m_arlock, m_arcache, m_arprot, m_arqos, m_arvalid} = '0;
  assign m_arsize = 3'd3; assign m_arburst = 2'b01;
  assign m_bready = 1'b1;
  assign m_rready = 1'b1;
  assign irq_o = 1'b0;
  assign {obs_a_we, obs_a_bank, obs_a_addr, obs_a_data, obs_a_ready, obs_a_ready_bank} = '0;
  assign {obs_comp_start, obs_comp_bank, obs_comp_busy} = '0;
  assign obs_b_we = '0;
  assign obs_b_bank = '0;
  assign obs_b_valid = '0;
  assign obs_chunk = '0;
  assign obs_epoch_clear = '0;
  assign obs_epoch_dirty = '0;
  assign obs_abort = '0;
  assign obs_hold = '0;
  assign obs_tme_owner = '0;
  assign obs_row_offer = '0;
  assign obs_row_pending = '0;
  assign obs_gather_second = '0;
  assign obs_collect = '0;

  assign obs_buffer_drain = '0;
  assign obs_validate = '0;
  assign obs_a_end = '0;
  assign obs_job_start = '0;

  assign obs_isolate = '0;
  assign obs_pending_commit = '0;

  assign obs_row_write_mask = '0;
  assign obs_row_publish = '0;

  wire unused_stub = &{1'b0, m_bid, m_bresp, m_bvalid, m_rid, m_rdata, m_rresp, m_rlast, m_rvalid,
                       s_axil_awaddr, s_axil_wdata, s_axil_wstrb, s_axil_araddr, ENABLE_PINGPONG};
  assign obs_priv_fire = 0;
  assign obs_priv_addr = 0;
  assign obs_priv_bytes = 0;
  assign obs_action_index = 0;
  assign obs_job_done = 0;
  assign obs_rd_pending = 0;
  assign obs_drop_r = 0;
  assign obs_drop_b = 0;
endmodule
