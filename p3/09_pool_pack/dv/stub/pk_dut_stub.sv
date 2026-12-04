// ============================================================================================
//  COMPILE-ONLY STUB.  NOT A MODEL OF POOL/PACK.  NEVER COUNTS AS EVIDENCE.
// ============================================================================================
// Purpose: allow the C3 testbench and SVA suite to compile and elaborate standalone in
// QuestaSim 10.7c and WSL Verilator before binding to pinned C2 RTL in Part 2.
//
// Exposes the specification-level zedboard_npu_subsys AXI4-Lite slave, AXI4 64-bit HP0 master
// and IRQ ports plus the observation ports that the Part 2 adapter binds to the design.
//
// Behavior: answers AXI4-Lite writes/reads with OKAY and zero, never issues HP0 DMA, never
// asserts IRQ or observation pulses. Every CSR readback and every legal job therefore FAILS
// against this stub with a per-case targeted checker signature (EXPECTED_STUB_FAIL).
`timescale 1ns/1ps
module pk_dut (
  input  logic        aclk,
  input  logic        aresetn,
  // AXI4-Lite slave (Zynq PS GP0 -> zedboard_npu_subsys)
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
  // AXI4 64-bit master (HP0 DDR)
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
  // Observation ports (VERIFICATION.md & C3_PART1_FIXES_R2.md observation contract)
  output logic        obs_col_we,        // collector packed row word committed
  output logic [7:0]  obs_col_mt,        // M-tile index of collector word
  output logic [2:0]  obs_col_nt,        // N-tile index of collector word
  output logic [2:0]  obs_col_lane,      // tile row lane 0..7
  output logic [63:0] obs_col_data,      // 8 x INT8 collector row word
  output logic        obs_buf_we,        // row-buffer slot write committed
  output logic        obs_buf_slot,      // slot index (py & 1)
  output logic [7:0]  obs_buf_addr,      // word address px*NT + nt (0..255)
  output logic        obs_buf_odd,       // 0 = even half write, 1 = odd vmax writeback
  output logic [63:0] obs_buf_data,      // 64-bit pooled word written to slot
  output logic        obs_buf_re,        // row-buffer emission read beat valid
  output logic        obs_buf_rslot,     // slot read during emission
  output logic [7:0]  obs_buf_raddr,     // sequential word address 0..Wp*NT-1
  output logic [63:0] obs_buf_rdata,     // 64-bit word returned during emission
  output logic        obs_hold_valid,    // horizontal even-ow hold register occupied
  output logic        obs_tile_end,      // tile collection end pulse
  output logic        obs_emit_start,    // WRITE_C starts emitting a completed pooled row
  output logic        obs_emit_slot,     // slot emitted by WRITE_C
  output logic [2:0]  obs_emit_nt,       // nt of emitting tile (must equal NT-1)
  output logic [10:0] obs_emit_tile,     // completing tile index mt*NT + nt
  output logic        obs_cmd_valid,     // WRITE_C offers a pooled DMA write command
  output logic [10:0] obs_cmd_tile,      // tile index mt*NT + nt issuing the command
  output logic [31:0] obs_cmd_addr,      // command base byte address
  output logic [11:0] obs_cmd_bytes,     // command byte length (wide to expose >512 B faults)
  output logic        obs_write_c_active,// level: logical WRITE_C stage active (entire row)
  output logic        obs_write_c_silent,// level: silent WRITE_C stage active (zero txns)
  output logic        obs_scratch_we,    // any scratchpad A/B/C write enable
  output logic        obs_bg_done, obs_fg_retire, obs_mmio_ext,
  output logic        obs_col_any_we, obs_reset_complete, obs_recovery_ack,
  output logic        obs_job_launch, obs_pool_empty, obs_pk_geometry_empty,
  output logic        obs_compute_launch, obs_collect_launch,
  output logic        obs_bg_launch, obs_bg_retire,
  output logic        obs_action_step,   // 1-cycle pulse on every logical action retirement
  output logic [16:0] obs_action_idx,    // zero-based logical action index 0..65535 (17-bit safe)
  output logic [2:0]  obs_action_kind,   // 0=READ_A, 1=READ_B, 2=COMPUTE, 3=COLLECT, 4=WRITE_C
  output logic [10:0] obs_action_tile,   // tile index mt*NT + nt of the retired action
  output logic [10:0] obs_tile_idx,      // current controller tile index mt*NT + nt
  output logic [1:0]  obs_phase,         // 0=idle, 1=validation, 2=collect/compute, 3=emit
  output logic        obs_wr_pend,       // internal write-pending indicator (LAST_DMA_WR ref)
  output logic        obs_done_pulse,
  output logic        obs_mmio_effect, obs_rmw_active, obs_done_status, obs_protocol_fault,
  output logic        obs_mmio_committed,
  output logic [15:0] obs_mmio_addr,
  output logic [31:0] obs_mmio_data,
  output logic        obs_store_begin, obs_store_end
);
  // ---- AXI4-Lite: accept all requests, answer OKAY / zero (INERT STUB) ----
  logic aw_got, w_got;
  assign s_axil_awready = !aw_got && !s_axil_bvalid;
  assign s_axil_wready  = !w_got  && !s_axil_bvalid;
  assign s_axil_bresp   = 2'b00;
  assign s_axil_rresp   = 2'b00;
  assign s_axil_rdata   = 32'd0;
  assign s_axil_arready = !s_axil_rvalid;
  always_ff @(posedge aclk) begin
    if (!aresetn) begin
      aw_got <= 1'b0; w_got <= 1'b0;
      s_axil_bvalid <= 1'b0; s_axil_rvalid <= 1'b0;
    end else begin
      if (s_axil_awvalid && s_axil_awready) aw_got <= 1'b1;
      if (s_axil_wvalid  && s_axil_wready)  w_got  <= 1'b1;
      if ((aw_got || (s_axil_awvalid && s_axil_awready)) &&
          (w_got  || (s_axil_wvalid  && s_axil_wready))  && !s_axil_bvalid) begin
        s_axil_bvalid <= 1'b1; aw_got <= 1'b0; w_got <= 1'b0;
      end
      if (s_axil_bvalid && s_axil_bready) s_axil_bvalid <= 1'b0;
      if (s_axil_arvalid && s_axil_arready) s_axil_rvalid <= 1'b1;
      else if (s_axil_rvalid && s_axil_rready) s_axil_rvalid <= 1'b0;
    end
  end

  // ---- AXI4 master: permanently idle (INERT STUB) ----
  assign {m_awid, m_awaddr, m_awlen, m_awlock, m_awcache, m_awprot, m_awqos, m_awvalid} = '0;
  assign m_awsize = 3'd3; assign m_awburst = 2'b01;
  assign {m_wdata, m_wstrb, m_wlast, m_wvalid} = '0;
  assign {m_arid, m_araddr, m_arlen, m_arlock, m_arcache, m_arprot, m_arqos, m_arvalid} = '0;
  assign m_arsize = 3'd3; assign m_arburst = 2'b01;
  assign m_bready = 1'b1;
  assign m_rready = 1'b1;
  assign irq_o    = 1'b0;

  // ---- Observation ports: permanently idle (INERT STUB) ----
  assign {obs_col_we, obs_col_mt, obs_col_nt, obs_col_lane, obs_col_data} = '0;
  assign {obs_buf_we, obs_buf_slot, obs_buf_addr, obs_buf_odd, obs_buf_data} = '0;
  assign {obs_buf_re, obs_buf_rslot, obs_buf_raddr, obs_buf_rdata} = '0;
  assign {obs_hold_valid, obs_tile_end, obs_emit_start, obs_emit_slot, obs_emit_nt, obs_emit_tile} = '0;
  assign {obs_cmd_valid, obs_cmd_tile, obs_cmd_addr, obs_cmd_bytes} = '0;
  assign {obs_write_c_active, obs_write_c_silent, obs_scratch_we} = '0;
  assign {obs_bg_done, obs_fg_retire, obs_mmio_ext,
          obs_col_any_we, obs_reset_complete, obs_recovery_ack,
          obs_job_launch, obs_pool_empty, obs_pk_geometry_empty} = '0;
  assign {obs_compute_launch, obs_collect_launch, obs_bg_launch, obs_bg_retire} = '0;
  assign {obs_action_step, obs_action_idx, obs_action_kind, obs_action_tile, obs_tile_idx} = '0;
  assign {obs_phase, obs_wr_pend, obs_done_pulse} = '0;

  assign {obs_mmio_effect, obs_mmio_committed, obs_rmw_active, obs_done_status, obs_protocol_fault,
          obs_mmio_addr, obs_mmio_data, obs_store_begin, obs_store_end} = '0;

  wire unused_stub = &{1'b0, m_awready, m_wready, m_bid, m_bresp, m_bvalid,
                       m_arready, m_rid, m_rdata, m_rresp, m_rlast, m_rvalid,
                       s_axil_awaddr, s_axil_wdata, s_axil_wstrb, s_axil_araddr};
endmodule
