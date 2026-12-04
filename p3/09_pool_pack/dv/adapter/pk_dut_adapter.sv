`timescale 1ns/1ps
// Verification-only adapter to the pinned ZedBoard subsystem.
// Keep observations tied to actual interface events and never to vector data.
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

  wire hp_bready, hp_rready;
`ifdef C3_SINGLE_BANK
  c3_single_subsystem subsystem (
`else
  zedboard_npu_subsys subsystem (
`endif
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
    .m_axi_dma_bready(hp_bready),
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
    .m_axi_dma_rready(hp_rready),
    .irq_o(irq_o),
    .s_axil_awprot(3'd0),
    .s_axil_arprot(3'd0),
    .leds_o()
  );

`define WRAP subsystem.u_npu_wrapper
`define CORE `WRAP.core
`define BOUNDARY subsystem.u_npu_wrapper.boundary
`define POOL `CORE.u_pool_pack
`define CTRL `CORE.controller
`define CSR `CORE.csr

  bit drop_b, drop_r, b_control_sampled = 0, r_control_sampled = 0;
  initial begin
    drop_b = $test$plusargs("DROP_HP_BREADY");
    drop_r = $test$plusargs("DROP_HP_RREADY");
  end
  assign m_bready = hp_bready && !(drop_b && m_bvalid && !b_control_sampled);
  assign m_rready = hp_rready && !(drop_r && m_rvalid && !r_control_sampled);
  always @(posedge aclk) begin
    if (m_bvalid) b_control_sampled <= 1;
    if (m_rvalid) r_control_sampled <= 1;
  end

  assign obs_col_any_we = `CORE.col_we;
  assign obs_col_we = `CORE.col_we && (`CORE.csr_vgu_en || `CORE.csr_cnn_int8);
  assign obs_col_mt = `CORE.ctrl_m_tile;
  assign obs_col_nt = {1'b0, `CORE.ctrl_n_tile};
  assign obs_col_lane = `CORE.col_addr[2:0];
  assign obs_col_data = `CORE.col_data;
  assign obs_tile_end = `CORE.col_done;
  assign obs_hold_valid = `POOL.ow_q[0] && `CORE.csr_pk_en &&
                          {1'b0, `POOL.row_i} < `POOL.rows_i;
  assign obs_buf_we = `POOL.row_ram.macro_ram.we_i;
  assign obs_buf_slot = `POOL.pair_addr_q[8];
  assign obs_buf_addr = `POOL.pair_addr_q[7:0];
  assign obs_buf_odd = `POOL.odd_q;
  assign obs_buf_data = `POOL.wr_data_q;
  logic emit_read_q = 0;
  always @(posedge aclk) begin
    emit_read_q <= aresetn && `POOL.c_re_i && `POOL.emit_w;
    if (`POOL.c_re_i && `POOL.emit_w) begin
      obs_buf_rslot <= `POOL.row_ram.raddr_i[8];
      obs_buf_raddr <= `POOL.row_ram.raddr_i[7:0];
    end
  end
  assign obs_buf_re = emit_read_q && `POOL.c_valid_o;
  assign obs_buf_rdata = `POOL.c_data_o;
  assign obs_rmw_active = `POOL.odd_q && `POOL.pipe_busy_w;

  wire pk_stage_fire = `POOL.stage_valid_i && `POOL.stage_ready_o;
  assign obs_emit_start = pk_stage_fire && `POOL.pend_q &&
                          `POOL.live_q[`POOL.pend_slot_q] && !`POOL.abort_i;
  assign obs_emit_slot = `POOL.pend_slot_q;
  assign obs_emit_nt = {1'b0, `CORE.ctrl_n_tile};
  assign obs_emit_tile = `CORE.mon_tile_o[10:0];
  assign obs_cmd_valid = `POOL.dma_cmd_valid_o && `POOL.dma_cmd_ready_i;
  assign obs_cmd_tile = `CORE.mon_tile_o[10:0];
  assign obs_cmd_addr = `POOL.dma_cmd_addr_o[31:0];
  assign obs_cmd_bytes = {2'b0, `POOL.dma_cmd_bytes_o};
  assign obs_write_c_active = `CORE.mon_owner_o && `CORE.mon_kind_o == 3'd4;
  assign obs_reset_complete = `CORE.reset_ack && !`CORE.isolate_req_o;
  assign obs_recovery_ack = `CORE.recovery_ack_o;
  assign obs_job_launch = `CORE.mon_job_start_o;
  assign obs_pk_geometry_empty = {`CSR.pk_en_o, `CSR.pk_wout_o, `CSR.pk_hout_q,
                                  `CSR.pk_op_q, `CSR.pk_row_words_o} == '0;
  assign obs_pool_empty = {`POOL.live_q, `POOL.pend_q, `POOL.hold_q,
                           `POOL.pend_slot_q, `POOL.ow_q, `POOL.oh_q,
                           `POOL.org_ow_q, `POOL.org_oh_q,
                           `POOL.s1_q, `POOL.s2_q, `POOL.s3_q} == '0
                          && `POOL.state_q == `POOL.E_IDLE;
  logic silent_q = 0;
  always @(posedge aclk) begin
    if (!aresetn || `CORE.stage_advance || `CORE.abort_req) silent_q <= 0;
    else if (pk_stage_fire) silent_q <= !obs_emit_start;
  end
  assign obs_write_c_silent = silent_q || (pk_stage_fire && !obs_emit_start && !`CORE.abort_req);
  assign obs_scratch_we = `CORE.a_ram.macro_ram.we_i || `CORE.b_ram.macro_ram.we_i ||
                          `CORE.c_ram.macro_ram.we_i;

  logic [16:0] compute_index_q = 0;
  logic [10:0] compute_tile_q = 0;
  always @(posedge aclk) if (`CTRL.bg_launch) begin
    compute_index_q <= `CORE.mon_index_o[16:0];
    compute_tile_q <= `CORE.mon_tile_o[10:0];
  end
  assign obs_compute_launch = `CTRL.compute_start_o;
  assign obs_collect_launch = `CTRL.collect_start_o;
  assign obs_bg_launch = `CTRL.bg_launch;
  assign obs_bg_done = `CTRL.bg_busy_q && `CTRL.compute_done_i && !`CTRL.abort_o && !`CTRL.external_fault_i;
  assign obs_fg_retire = `CTRL.fg_advance;
  assign obs_bg_retire = `CORE.bg_advance;
  assign obs_action_step = `CORE.stage_advance;
  assign obs_action_idx = `CORE.bg_advance ? compute_index_q : `CORE.mon_index_o[16:0];
  assign obs_action_kind = `CORE.bg_advance ? 3'd2 : `CORE.mon_kind_o;
  assign obs_action_tile = `CORE.bg_advance ? compute_tile_q : `CORE.mon_tile_o[10:0];
  assign obs_tile_idx = `CORE.mon_tile_o[10:0];
  wire running = `CSR.phase_q == 4'd1 || `CSR.phase_q == 4'd4;
  assign obs_phase = (`CSR.phase_q inside {4'd6, 4'd7, 4'd8, 4'd9}) ? 2'd1 :
                     (running && `CORE.mon_kind_o == 3'd3) ? 2'd2 :
                     (running && `CORE.mon_kind_o == 3'd4) ? 2'd3 : 2'd0;

  wire ext_apply = subsystem.u_zed_ctrl.w_issue_write;
  wire main_apply = `WRAP.mmio_pend_q && `WRAP.mmio_write_q && `WRAP.core_csr_ready;
  wire blocked_apply = subsystem.csr_valid && subsystem.ctrl_busy_lock;
  assign obs_mmio_effect = ext_apply || main_apply || blocked_apply;
  assign obs_mmio_committed = subsystem.u_zed_ctrl.w_wr_en || main_apply;
  assign obs_mmio_ext = ext_apply || blocked_apply;
  assign obs_mmio_addr = ext_apply ? {4'h2, subsystem.u_zed_ctrl.reg_addr} :
                         main_apply ? `WRAP.mmio_addr_q[15:0] : subsystem.csr_addr[15:0];
  assign obs_mmio_data = ext_apply ? subsystem.u_zed_ctrl.reg_wdata :
                         main_apply ? `WRAP.mmio_wdata_q : subsystem.csr_wdata;
  assign obs_done_pulse = subsystem.job_done_w;
  assign obs_done_status = `CORE.mon_irqstatus_o[0];
  // Gate C P22/P45: hold the illegal-response class through platform recovery.
  assign obs_protocol_fault = `CORE.mon_protocol_fault_o || subsystem.fault_w;
  assign obs_wr_pend = subsystem.wr_pend_w;

  // Independently recover forwarding ownership from accepted upstream AW/W.
  // The boundary acquires ownership after all data for the burst is buffered.
  // The accepted physical B is the final sample of that interval.
  int unsigned queued_beats = 0, expected_beats = 0;
  assign obs_store_begin = expected_beats != 0 && queued_beats == expected_beats &&
                           !subsystem.iso_req_w;
  assign obs_store_end = m_bvalid && m_bready;
  always @(posedge aclk) begin
    if (!aresetn || subsystem.rec_ack_w || obs_store_begin) begin
      queued_beats <= 0;
      expected_beats <= 0;
    end else begin
      if (`BOUNDARY.u_awvalid_i && `BOUNDARY.u_awready_o)
        expected_beats <= int'(`BOUNDARY.u_awlen_i) + 1;
      if (`BOUNDARY.u_wvalid_i && `BOUNDARY.u_wready_o)
        queued_beats <= queued_beats + 1;
    end
  end

  initial begin
    for (int i = 0; i < 512; i++)
      `POOL.row_ram.macro_ram.memory[i] = 64'hA635_F9DC_51E7_20B4;
  end

`undef CSR
`undef CTRL
`undef POOL
`undef BOUNDARY
`undef WRAP
`undef CORE
endmodule
