// C3 independent testbench and scoreboard for inline 2x2 max-pool & compact NHWC output (PK).
// Expected values come solely from oracle/pk_oracle.py (derived from SPEC.md).
// Nothing here reads or mirrors C2 RTL; the DUT is instantiated through module pk_dut
// (stub/pk_dut_stub.sv for standalone compile/negative sanity, Part 2 adapter for RTL).
//
// Plusargs:
//   +VEC=<campaign dir>  +SEED=<n>  +BP=<0|1>  +REQUIRE_COV  +MAXJOBS=<n>  +ONLY_JOB=<name>
// Result line:
//   C3_RESULT PASS|FAIL jobs=.. job_fail=.. sb_err=.. sva_fail=.. sva_unexercised=..
//             cov=hit/required seed=.. bp=..
`timescale 1ns/1ps
module pk_tb_top;
  // ---------------------------------------------------------------- register map (ABI 1.0 + ZED1 + PK)
  localparam logic [15:0] R_CONTROL  = 16'h0004, R_STATUS  = 16'h0008, R_IRQ_EN  = 16'h000C,
                          R_IRQ_ST   = 16'h0010, R_ERR     = 16'h0014, R_REJECT  = 16'h0018,
                          R_A_LO     = 16'h0020, R_A_HI    = 16'h0024, R_B_LO    = 16'h0028,
                          R_B_HI     = 16'h002C, R_C_LO    = 16'h0030, R_C_HI    = 16'h0034,
                          R_M        = 16'h0038, R_N       = 16'h003C, R_K       = 16'h0040,
                          R_ACT_IDX  = 16'h0044, R_ACT_CNT = 16'h0048;
  localparam logic [15:0] ISO_CTRL   = 16'h1000, ISO_STAT  = 16'h1004;
  localparam logic [15:0] X_CTRL     = 16'h2000, X_LAST_WR = 16'h2014,
                          X_BIAS     = 16'h2400, X_M0      = 16'h2480, X_SHIFT   = 16'h2500,
                          X_WG_GEOM  = 16'h2600, X_WG_STS  = 16'h2608,
                          X_PK_GEOM  = 16'h2700, X_PK_CAP  = 16'h2704, X_PK_STS  = 16'h2708;
  localparam logic [31:0] PK_CAP_EXP = 32'h0020_8001;
  localparam int          ST_BUSY = 1, ST_DONE = 2, ST_ERROR = 4, ST_QUIESCE = 9, ST_IDLE = 16;

  // ---------------------------------------------------------------- clock, reset, DUT
  logic clk = 1'b0, rstn = 1'b0;
  always #5 clk = ~clk;

  logic [15:0] s_awaddr = '0, s_araddr = '0;
  logic        s_awvalid = 0, s_wvalid = 0, s_bready = 0, s_arvalid = 0, s_rready = 0;
  logic [31:0] s_wdata = '0;
  logic [3:0]  s_wstrb = '0;
  logic        s_awready, s_wready, s_bvalid, s_arready, s_rvalid;
  logic [1:0]  s_bresp, s_rresp;
  logic [31:0] s_rdata;

  logic [1:0]  awid, arid, bid = '0, rid = '0, bresp = '0, rresp = '0;
  logic [31:0] awaddr, araddr;
  logic [7:0]  awlen, arlen, wstrb;
  logic [2:0]  awsize, arsize, awprot, arprot;
  logic [1:0]  awburst, arburst;
  logic        awlock, arlock;
  logic [3:0]  awcache, arcache, awqos, arqos;
  logic        awvalid, wvalid, wlast, bready, arvalid, rready;
  logic        awready = 0, arready = 0, bvalid = 0, rvalid = 0, rlast = 0;
  logic        wready;
  logic [63:0] wdata, rdata = '0;
  logic        irq;

  logic        obs_col_we, obs_buf_we, obs_buf_slot, obs_buf_odd;
  logic        obs_buf_re, obs_buf_rslot;
  logic        obs_hold_valid, obs_tile_end, obs_emit_start, obs_emit_slot;
  logic        obs_cmd_valid, obs_write_c_active, obs_write_c_silent;
  logic        obs_scratch_we, obs_action_step, obs_wr_pend, obs_done_pulse;
  logic [7:0]  obs_col_mt, obs_buf_addr, obs_buf_raddr;
  logic [2:0]  obs_col_nt, obs_col_lane, obs_emit_nt, obs_action_kind;
  logic [10:0] obs_emit_tile, obs_cmd_tile, obs_action_tile, obs_tile_idx;
  logic [31:0] obs_cmd_addr;
  logic [11:0] obs_cmd_bytes;
  logic [16:0] obs_action_idx;
  logic obs_bg_done, obs_fg_retire, obs_mmio_ext;
  logic obs_col_any_we, obs_reset_complete, obs_recovery_ack;
  logic obs_job_launch, obs_pool_empty, obs_pk_geometry_empty;
  logic obs_compute_launch, obs_collect_launch, obs_bg_launch, obs_bg_retire;
  logic [1:0]  obs_phase;
  logic [63:0] obs_col_data, obs_buf_data, obs_buf_rdata;

  logic obs_mmio_effect, obs_rmw_active, obs_done_status, obs_protocol_fault;
  logic obs_mmio_committed;
  logic [15:0] obs_mmio_addr;
  logic [31:0] obs_mmio_data;
  logic obs_store_begin, obs_store_end;
  `ifdef C3_SINGLE_BANK
  localparam bit PING_PONG = 0;
  `else
  localparam bit PING_PONG = 1;
  `endif
  bit fault_recovery_mode, isolated_endpoint;
  bit bind_checks, abort_guard = 0, abort_effective_seen = 0;
  int unsigned mmio_seq = 0;
  logic [15:0] effective_addr;
  logic [31:0] effective_data;
  logic [1:0] effective_phase;
  logic effective_rmw;
  int unsigned effective_abort_condition;
  int unsigned store_ref_cyc = 0, tile_ends = 0, done_pulses = 0, hold_hits = 0;
  bit store_owned = 0, write_active_idle_seen = 0, done_status_seen = 0;
  longint unsigned row_end_by_tile[int unsigned];
  longint unsigned write_acked_end = 0;

  pk_dut dut (
    .aclk(clk), .aresetn(rstn),
    .s_axil_awaddr(s_awaddr), .s_axil_awvalid(s_awvalid), .s_axil_awready(s_awready),
    .s_axil_wdata(s_wdata), .s_axil_wstrb(s_wstrb), .s_axil_wvalid(s_wvalid), .s_axil_wready(s_wready),
    .s_axil_bresp(s_bresp), .s_axil_bvalid(s_bvalid), .s_axil_bready(s_bready),
    .s_axil_araddr(s_araddr), .s_axil_arvalid(s_arvalid), .s_axil_arready(s_arready),
    .s_axil_rdata(s_rdata), .s_axil_rresp(s_rresp), .s_axil_rvalid(s_rvalid), .s_axil_rready(s_rready),
    .m_awid(awid), .m_awaddr(awaddr), .m_awlen(awlen), .m_awsize(awsize), .m_awburst(awburst),
    .m_awlock(awlock), .m_awcache(awcache), .m_awprot(awprot), .m_awqos(awqos),
    .m_awvalid(awvalid), .m_awready(awready),
    .m_wdata(wdata), .m_wstrb(wstrb), .m_wlast(wlast), .m_wvalid(wvalid), .m_wready(wready),
    .m_bid(bid), .m_bresp(bresp), .m_bvalid(bvalid), .m_bready(bready),
    .m_arid(arid), .m_araddr(araddr), .m_arlen(arlen), .m_arsize(arsize), .m_arburst(arburst),
    .m_arlock(arlock), .m_arcache(arcache), .m_arprot(arprot), .m_arqos(arqos),
    .m_arvalid(arvalid), .m_arready(arready),
    .m_rid(rid), .m_rdata(rdata), .m_rresp(rresp), .m_rlast(rlast), .m_rvalid(rvalid), .m_rready(rready),
    .irq_o(irq),
    .obs_col_we(obs_col_we), .obs_col_mt(obs_col_mt), .obs_col_nt(obs_col_nt),
    .obs_col_lane(obs_col_lane), .obs_col_data(obs_col_data),
    .obs_buf_we(obs_buf_we), .obs_buf_slot(obs_buf_slot), .obs_buf_addr(obs_buf_addr),
    .obs_buf_odd(obs_buf_odd), .obs_buf_data(obs_buf_data),
    .obs_buf_re(obs_buf_re), .obs_buf_rslot(obs_buf_rslot), .obs_buf_raddr(obs_buf_raddr),
    .obs_buf_rdata(obs_buf_rdata),
    .obs_hold_valid(obs_hold_valid), .obs_tile_end(obs_tile_end),
    .obs_emit_start(obs_emit_start), .obs_emit_slot(obs_emit_slot),
    .obs_emit_nt(obs_emit_nt), .obs_emit_tile(obs_emit_tile),
    .obs_cmd_valid(obs_cmd_valid), .obs_cmd_tile(obs_cmd_tile),
    .obs_cmd_addr(obs_cmd_addr), .obs_cmd_bytes(obs_cmd_bytes),
    .obs_write_c_active(obs_write_c_active), .obs_write_c_silent(obs_write_c_silent),
    .obs_scratch_we(obs_scratch_we),
    .obs_mmio_ext(obs_mmio_ext),
    .obs_bg_done(obs_bg_done), .obs_fg_retire(obs_fg_retire),
    .obs_col_any_we(obs_col_any_we), .obs_reset_complete(obs_reset_complete),
    .obs_recovery_ack(obs_recovery_ack), .obs_job_launch(obs_job_launch), .obs_pool_empty(obs_pool_empty),
    .obs_pk_geometry_empty(obs_pk_geometry_empty),
    .obs_compute_launch(obs_compute_launch), .obs_collect_launch(obs_collect_launch),
    .obs_bg_launch(obs_bg_launch), .obs_bg_retire(obs_bg_retire),
    .obs_action_step(obs_action_step), .obs_action_idx(obs_action_idx),
    .obs_action_kind(obs_action_kind), .obs_action_tile(obs_action_tile),
    .obs_tile_idx(obs_tile_idx), .obs_phase(obs_phase),
    .obs_wr_pend(obs_wr_pend), .obs_done_pulse(obs_done_pulse),
    .obs_mmio_effect(obs_mmio_effect), .obs_mmio_addr(obs_mmio_addr), .obs_mmio_data(obs_mmio_data),
    .obs_mmio_committed(obs_mmio_committed),
    .obs_rmw_active(obs_rmw_active), .obs_done_status(obs_done_status),
    .obs_protocol_fault(obs_protocol_fault), .obs_store_begin(obs_store_begin), .obs_store_end(obs_store_end)
  );

  // ---------------------------------------------------------------- job context -> SVA
  logic        ctx_active = 0, ctx_reject = 0, ctx_pk = 0, ctx_after_abort = 0;
  logic [2:0]  ctx_nt = 3'd1;
  logic [7:0]  ctx_q  = 8'd1;
  logic [11:0] ctx_row_bytes = 12'd0;
  logic [63:0] ctx_a_lo = 0, ctx_a_hi = 0, ctx_b_lo = 0, ctx_b_hi = 0, ctx_c_lo = 0, ctx_c_hi = 0;
  logic        csr_sample = 0;
  logic [31:0] csr_expected = 0, csr_observed = 0;

  // Gate C PK-I-02: all descriptor, extension staging, and coefficient windows.
  wire staging_effect = obs_mmio_committed &&
      ((obs_mmio_addr >= R_A_LO && obs_mmio_addr <= R_K) ||
       obs_mmio_addr inside {X_CTRL, X_WG_GEOM, X_PK_GEOM} ||
       (obs_mmio_addr >= X_BIAS && obs_mmio_addr < X_SHIFT + 16'h0080));

  pk_props u_props (
    .clk(clk), .rstn(rstn),
    .s_awvalid(s_awvalid), .s_awready(s_awready), .s_wvalid(s_wvalid), .s_wready(s_wready),
    .s_awaddr(s_awaddr), .s_araddr(s_araddr), .s_wdata(s_wdata), .s_wstrb(s_wstrb),
    .s_bvalid(s_bvalid), .s_bready(s_bready), .s_bresp(s_bresp),
    .s_arvalid(s_arvalid), .s_arready(s_arready), .s_rvalid(s_rvalid), .s_rready(s_rready),
    .s_rdata(s_rdata), .s_rresp(s_rresp),
    .awid(awid), .arid(arid), .awaddr(awaddr), .araddr(araddr), .awlen(awlen), .arlen(arlen),
    .awsize(awsize), .arsize(arsize), .awprot(awprot), .arprot(arprot),
    .awburst(awburst), .arburst(arburst), .awlock(awlock), .arlock(arlock),
    .awcache(awcache), .arcache(arcache), .awqos(awqos), .arqos(arqos),
    .awvalid(awvalid), .awready(awready), .wdata(wdata), .wstrb(wstrb),
    .wlast(wlast), .wvalid(wvalid), .wready(wready),
    .bvalid(bvalid), .bready(bready), .bid(bid), .bresp(bresp),
    .arvalid(arvalid), .arready(arready), .rvalid(rvalid), .rready(rready),
    .rlast(rlast), .rid(rid), .rdata(rdata), .rresp(rresp), .irq(irq),
    .obs_col_we(obs_col_we), .obs_col_mt(obs_col_mt), .obs_col_nt(obs_col_nt),
    .obs_col_lane(obs_col_lane), .obs_col_data(obs_col_data),
    .obs_buf_we(obs_buf_we), .obs_buf_slot(obs_buf_slot), .obs_buf_addr(obs_buf_addr),
    .obs_buf_odd(obs_buf_odd), .obs_buf_data(obs_buf_data),
    .obs_buf_re(obs_buf_re), .obs_buf_rslot(obs_buf_rslot), .obs_buf_raddr(obs_buf_raddr),
    .obs_buf_rdata(obs_buf_rdata),
    .obs_hold_valid(obs_hold_valid), .obs_tile_end(obs_tile_end),
    .obs_emit_start(obs_emit_start), .obs_emit_slot(obs_emit_slot),
    .obs_emit_nt(obs_emit_nt), .obs_emit_tile(obs_emit_tile),
    .obs_cmd_valid(obs_cmd_valid), .obs_cmd_tile(obs_cmd_tile),
    .obs_cmd_addr(obs_cmd_addr), .obs_cmd_bytes(obs_cmd_bytes),
    .obs_write_c_active(obs_write_c_active), .obs_write_c_silent(obs_write_c_silent),
    .obs_scratch_we(obs_scratch_we),
    .obs_bg_done(obs_bg_done), .obs_fg_retire(obs_fg_retire),
    .obs_col_any_we(obs_col_any_we), .obs_reset_complete(obs_reset_complete),
    .obs_recovery_ack(obs_recovery_ack), .obs_job_launch(obs_job_launch), .obs_pool_empty(obs_pool_empty),
    .obs_compute_launch(obs_compute_launch), .obs_collect_launch(obs_collect_launch),
    .obs_bg_launch(obs_bg_launch), .obs_bg_retire(obs_bg_retire),
    .obs_action_step(obs_action_step), .obs_action_idx(obs_action_idx),
    .obs_action_kind(obs_action_kind), .obs_action_tile(obs_action_tile),
    .obs_tile_idx(obs_tile_idx), .obs_phase(obs_phase),
    .obs_wr_pend(obs_wr_pend), .obs_done_pulse(obs_done_pulse),
    .ctx_active(ctx_active), .ctx_reject(ctx_reject), .ctx_pk(ctx_pk),
    .ctx_after_abort(ctx_after_abort), .ctx_nt(ctx_nt), .ctx_q(ctx_q),
    .ctx_response_legal(!obs_protocol_fault), .staging_effect(staging_effect),
    .staging_ext(staging_effect && obs_mmio_ext), .staging_main(staging_effect && !obs_mmio_ext),
    .ctx_row_bytes(ctx_row_bytes),
    .ctx_a_lo(ctx_a_lo), .ctx_a_hi(ctx_a_hi), .ctx_b_lo(ctx_b_lo), .ctx_b_hi(ctx_b_hi),
    .ctx_c_lo(ctx_c_lo), .ctx_c_hi(ctx_c_hi),
    .csr_sample(csr_sample), .csr_expected(csr_expected), .csr_observed(csr_observed)
  );

  // ---------------------------------------------------------------- run state & PRNG
  int unsigned seed = 1, bp = 0, sb_err = 0, job_err = 0, job_fail = 0, jobs_run = 0, maxjobs = 0;
  int unsigned cyc = 0;
  int unsigned iso_pair_delay = 2;
  initial void'($value$plusargs("ISO_PAIR_DELAY=%d", iso_pair_delay));
  always @(posedge clk) cyc <= cyc + 1;

  // Lite observation is retained for inert stub and legacy harness controls only.
  logic [1:0] last_lite_wr_phase = 2'd0;
  always @(posedge clk) begin
    if (!rstn) last_lite_wr_phase <= 2'd0;
    else if ((s_awvalid && s_awready) || (s_wvalid && s_wready))
      last_lite_wr_phase <= obs_phase;
  end

  int unsigned sb_errors_by_type[string];
  task automatic sb_error(input string what);
    string category;
    if ($sscanf(what, "%s", category) != 1) category = "UNCLASSIFIED";
    if (category.len() > 0 && category[category.len()-1] == ":")
      category = category.substr(0, category.len()-2);
    sb_errors_by_type[category]++;
    sb_err++; job_err++;
    if (sb_err <= 250) $display("[%0t] SB_ERR %s", $time, what);
  endtask

  function automatic logic [31:0] xs(input logic [31:0] s);
    logic [31:0] x; x = s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return x;
  endfunction
  logic [31:0] rs_ar = 1, rs_r = 2, rs_aw = 3, rs_w = 4, rs_b = 5, rs_l = 6;

  always @(posedge clk) begin
    if (rstn && bind_checks) begin
      if ($test$plusargs("TRACE_PHASE") && ctx_active && obs_col_we)
        $display("C3_COL cycle=%0d mt=%0d nt=%0d lane=%0d", cyc, obs_col_mt, obs_col_nt, obs_col_lane);
      if ($test$plusargs("TRACE_PHASE") && ctx_active)
        if (obs_mmio_effect || obs_phase == 1 || obs_rmw_active)
          $display("C3_PHASE cycle=%0d phase=%0d rmw=%b effective=%b addr=%h aw=%b w=%b b=%b",
                   cyc, obs_phase, obs_rmw_active, obs_mmio_effect, obs_mmio_addr,
                   s_awvalid && s_awready, s_wvalid && s_wready, s_bvalid && s_bready);
      if (obs_mmio_effect) begin
        mmio_seq <= mmio_seq + 1;
        effective_addr <= obs_mmio_addr;
        effective_data <= obs_mmio_data;
        effective_phase <= obs_phase;
        effective_rmw <= obs_rmw_active;
        effective_abort_condition <= awvalid && !awready ? 2 :
            wvalid && !wready ? 3 : (bq.size() > 0 && !bvalid ? 4 : 0);
        if (abort_guard && ((obs_mmio_addr == R_CONTROL && obs_mmio_data == 2) ||
                            (obs_mmio_addr == ISO_CTRL && obs_mmio_data == 1)))
          abort_effective_seen <= 1;
      end
      if ($isunknown({obs_mmio_effect, obs_mmio_committed, obs_rmw_active, obs_done_status, obs_protocol_fault,
                      obs_store_begin, obs_store_end, obs_col_we, obs_buf_we, obs_buf_re,
                      obs_hold_valid, obs_tile_end, obs_emit_start, obs_cmd_valid,
                      obs_write_c_active, obs_write_c_silent, obs_scratch_we, obs_action_step,
                      obs_compute_launch, obs_collect_launch, obs_bg_launch, obs_bg_retire,
                      obs_bg_done, obs_fg_retire, obs_mmio_ext, obs_col_any_we,
                      obs_reset_complete, obs_recovery_ack, obs_job_launch,
                      obs_pool_empty, obs_pk_geometry_empty,
                      obs_phase, obs_wr_pend, obs_done_pulse}))
        sb_error("CHK_OBS_UNKNOWN");
      if (abort_guard && (obs_done_pulse || obs_done_status))
        sb_error("CHK_ABORT_CONTINUOUS_DONE");
      if (abort_effective_seen && (obs_emit_start || obs_cmd_valid))
        sb_error("CHK_ABORT_NEW_EMISSION");
      if (ctx_active && !ctx_reject) begin
        if (obs_tile_end) tile_ends++;
        if (obs_hold_valid) hold_hits++;
        if (obs_done_pulse) done_pulses++;
        if (obs_done_status) done_status_seen = 1;
        if (!obs_write_c_active && obs_phase != 3) write_active_idle_seen = 1;
        // Count the independent DMA command ownership interval. The launch edge opens
        // the interval and the completion edge is its final pending sample.
        if (store_owned) store_ref_cyc++;
        if (obs_store_begin && store_owned && !obs_store_end)
          sb_error("CHK_STORE_OVERLAP");
        if (obs_store_end && !store_owned)
          sb_error("CHK_STORE_WITHOUT_BEGIN");
        if (obs_store_end || obs_store_begin)
          store_owned = obs_store_begin;
      end
    end
  end

  function automatic logic [1:0] job_write_phase();
    return bind_checks ? effective_phase : last_lite_wr_phase;
  endfunction

  // ---------------------------------------------------------------- DDR model & scoreboards
  logic [63:0]     mem [longint unsigned];
  longint unsigned guard_q [$];
  int unsigned     c_byte_cnt [longint unsigned];

  function automatic logic [63:0] rd_mem(input longint unsigned a);
    if (mem.exists(a)) return mem[a];
    return 64'hDEAD_BEEF_0BAD_F00D;
  endfunction

  // per-job tracking
  longint unsigned j_a_base = 0, j_a_span = 0, j_b_base = 0, j_b_span = 0, j_c_base = 0, j_c_span = 0;
  longint unsigned a_rd_bytes = 0, b_rd_bytes = 0, c_wr_bytes = 0;
  int unsigned     ar_cnt = 0, aw_cnt = 0, b_cnt = 0, rd_out = 0;
  int unsigned     bresp_err_target = 0, delay_final_b_cfg = 0, final_b_hold = 0;
  int unsigned     wr_pend_obs_cyc = 0, hp0_wr_busy_cyc = 0;
  bit              sb_on = 0, final_b_stall_active = 0;
  bit              bresp_err_sent = 0, delayed_final_b_observed = 0;
  bit fault_case = 0, wrong_bid_seen = 0;
  bit              hold_aw_for_restage = 0;
  bit              hold_aw_for_abort = 0, hold_w_for_abort = 0, hold_b_for_abort = 0;
  longint unsigned aw_rec_addr [$];
  int unsigned     aw_rec_bytes [$];

  // Expected fixtures
  typedef struct packed {
    logic [10:0] tile;
    logic [7:0]  py;
    logic [31:0] addr;
    logic [11:0] nbytes;
  } cmd_exp_t;
  typedef struct packed {
    logic [7:0]  mt;
    logic [2:0]  nt;
    logic [2:0]  lane;
    logic        is_pad;
    logic [63:0] data;
  } col_exp_t;
  typedef struct packed {
    logic        slot;
    logic [7:0]  waddr;
    logic        is_odd;
    logic [63:0] data;
  } buf_exp_t;
  typedef struct packed {
    logic [7:0]  py;
    logic        slot;
    logic [7:0]  waddr;
    logic [63:0] data;
  } emit_rd_exp_t;

  cmd_exp_t     exp_cmd [$];
  logic [10:0]  exp_row_emit_tile [$];
  col_exp_t     exp_col [$];
  buf_exp_t     exp_buf [$];
  emit_rd_exp_t exp_emit_rd [$];
  int unsigned  cmd_idx = 0, col_idx = 0, buf_idx = 0, emit_cnt = 0, emit_rd_idx = 0;
  int unsigned  scratch_we_cnt = 0, action_step_cnt = 0;
  int unsigned compute_launch_cnt = 0, collect_launch_cnt = 0;
  int unsigned sb_gap, sb_actions, sb_bg_id, sb_bg_completed;
  bit sb_seen[int unsigned], sb_bg_owned, sb_deferred;
  bit sb_pass_a, sb_pass_b, sb_coincident;

  // coverage
  int unsigned cov_dyn [string];
  int unsigned cov_job [string];

  // ---------------------------------------------------------------- AXI4 slave: read side
  typedef struct packed { logic [1:0] id; logic [31:0] addr; logic [7:0] len; int unsigned seq_id; } axi_req_t;
  axi_req_t rq [$];
  localparam int OVERLAP_LAST_STALL = 96;
  int unsigned rbeat = 0, overlap_stall = 1, last_overlap_stall = 0, read_pause_until = 0;
  bit sweep_overlap = 0;
  wire pause_after_launch = sweep_overlap && obs_bg_launch && !sb_coincident;
  wire directed_pause = sweep_overlap && (cyc < read_pause_until || pause_after_launch);
  always @(posedge clk) begin
    if (!rstn) begin
      arready <= 0; rvalid <= 0; rlast <= 0; rq.delete(); rbeat = 0; rd_out = 0; read_pause_until <= 0;
    end else begin
      if (pause_after_launch) begin
        // Try one delay per background launch until real coincidence credit.
        read_pause_until <= cyc + overlap_stall;
        last_overlap_stall <= overlap_stall;
        if (overlap_stall < OVERLAP_LAST_STALL) overlap_stall <= overlap_stall + 1;
      end
      rs_ar <= xs(rs_ar); rs_r <= xs(rs_r);
      if (arvalid && arready) begin
        rq.push_back('{id: arid, addr: araddr, len: arlen, seq_id: ar_cnt + 1});
        rd_out++;
      end
      if (rvalid && rready) begin
        if (rq.size() == 0) sb_error("CHK_R_WITHOUT_AR");
        else begin
          longint unsigned addr;
          addr = {32'd0, rq[0].addr} + 8*rbeat;
          if (addr >= j_a_base && addr + 8 <= j_a_base + j_a_span) a_rd_bytes += 8;
          else if (addr >= j_b_base && addr + 8 <= j_b_base + j_b_span) b_rd_bytes += 8;
        end
        if (rlast) begin void'(rq.pop_front()); rbeat = 0; rd_out--; end
        else rbeat++;
        rvalid <= 1'b0;
      end
      if ((!rvalid || rready) && rq.size() > 0 && !directed_pause && (sweep_overlap || bp == 0 || rs_r[2:0] != 3'd0)) begin
        rvalid <= 1'b1;
        rid    <= rq[0].id;
        rdata  <= rd_mem({32'd0, rq[0].addr} + 8*rbeat);
        rlast  <= (rbeat == rq[0].len);
        rresp  <= 2'b00;
      end
      arready <= (rq.size() < 8) && (sweep_overlap || bp == 0 || rs_ar[1:0] != 2'd0);
    end
  end

  always @(posedge clk) if (rstn && arvalid && arready) begin
    longint unsigned a, e;
    a = {32'd0, araddr}; e = a + 8*(arlen + 1);
    ar_cnt++;
    if (ctx_reject) sb_error($sformatf("CHK_AR_ON_REJECT: AR 0x%08x on rejected START", araddr));
    else if (!ctx_active && !ctx_after_abort) sb_error($sformatf("CHK_AR_OUTSIDE_JOB: AR 0x%08x outside active job", araddr));
    else if (!ctx_after_abort && !(a >= j_a_base && e <= j_a_base + j_a_span) &&
             !(a >= j_b_base && e <= j_b_base + j_b_span)) sb_error($sformatf("CHK_AR_RANGE: AR 0x%08x len %0d outside A/B spans", araddr, arlen));
  end

  // ---------------------------------------------------------------- AXI4 slave: write side
  typedef struct packed { logic [1:0] id; logic [1:0] resp; logic is_last_span; int unsigned seq_id; longint unsigned end_addr; } b_pend_t;
  axi_req_t    wq [$];
  b_pend_t     bq [$];
  int unsigned wq_n = 0, wbeat = 0;
  assign wready = !hold_w_for_abort && (wq_n > 0) && (bp == 0 || rs_w[1:0] != 2'd0);

  always @(posedge clk) begin
    if (!rstn) begin
      awready <= 0; bvalid <= 0; wq.delete(); bq.delete(); wq_n = 0; wbeat = 0;
      final_b_hold <= 0; final_b_stall_active <= 0;
      wrong_bid_seen <= 0;
      bresp_err_sent <= 0; delayed_final_b_observed <= 0;
    end else begin
      rs_aw <= xs(rs_aw); rs_w <= xs(rs_w); rs_b <= xs(rs_b);
      if (ctx_active && obs_wr_pend) wr_pend_obs_cyc <= wr_pend_obs_cyc + 1;
      if (ctx_active && (awvalid || wvalid || wq.size() > 0 || bq.size() > 0 || bvalid))
        hp0_wr_busy_cyc <= hp0_wr_busy_cyc + 1;

      if (awvalid && awready) begin
        longint unsigned a, e;
        int unsigned next_seq;
        a = {32'd0, awaddr}; e = a + 8*(awlen + 1);
        next_seq = aw_cnt + 1;
        wq.push_back('{id: awid, addr: awaddr, len: awlen, seq_id: next_seq});
        aw_cnt++;
        aw_rec_addr.push_back(a);
        aw_rec_bytes.push_back(8*(awlen + 1));
        if (ctx_reject) sb_error($sformatf("CHK_AW_ON_REJECT: AW 0x%08x on rejected START", awaddr));
        else if (ctx_after_abort) sb_error($sformatf("CHK_AW_AFTER_ABORT: AW 0x%08x after abort quiescence", awaddr));
        else if (a < j_c_base || e > j_c_base + j_c_span)
          sb_error($sformatf("CHK_AW_RANGE: AW 0x%08x len %0d outside C span [0x%08x..0x%08x)",
                             awaddr, awlen, j_c_base, j_c_base + j_c_span));
      end
      if (wvalid && wready) begin
        longint unsigned wa;
        logic [63:0] old;
        wa = {32'd0, wq[0].addr} + 8*wbeat;
        old = rd_mem(wa);
        for (int b = 0; b < 8; b++) if (wstrb[b]) begin
          old[8*b +: 8] = wdata[8*b +: 8];
          c_wr_bytes++;
          if (c_byte_cnt.exists(wa + b)) c_byte_cnt[wa + b]++;
          else c_byte_cnt[wa + b] = 1;
        end
        mem[wa] = old;
        if (wlast != (wbeat == wq[0].len)) sb_error($sformatf("CHK_WLAST_FRAME: WLAST mismatch at beat %0d", wbeat));
        if (wlast || wbeat == wq[0].len) begin
          logic [1:0] rcode;
          logic       is_last;
          rcode   = (bresp_err_target != 0 && wq[0].seq_id == bresp_err_target) ? 2'b10 : 2'b00;
          is_last = ({32'd0, wq[0].addr} + 8*(wq[0].len + 1)) == (j_c_base + j_c_span);
          bq.push_back('{id: wq[0].id, resp: rcode, is_last_span: is_last, seq_id: wq[0].seq_id,
                          end_addr: {32'd0, wq[0].addr} + 8*(int'(wq[0].len) + 1)});
          void'(wq.pop_front());
          wbeat = 0;
        end else wbeat++;
      end
      if (bvalid && bready) begin
        if (fault_case && bq.size() != 0 && bid !== bq[0].id) wrong_bid_seen <= 1;
        if (bresp == 2'b10) bresp_err_sent <= 1'b1;
        bvalid <= 1'b0;
        b_cnt++;
        if (bresp == 0 && bq.size() != 0 && bid == bq[0].id) write_acked_end <= bq[0].end_addr;
        void'(bq.pop_front());
      end
      if (final_b_stall_active) begin
        if (irq) sb_error("CHK_FINAL_B_CAUSAL (PK-F-03): IRQ asserted before final B response");
        if (final_b_hold > 0) final_b_hold <= final_b_hold - 1;
        else begin
          final_b_stall_active <= 1'b0;
          delayed_final_b_observed <= 1'b1;
        end
      end
      if ((!bvalid || bready) && bq.size() > 0 && !hold_b_for_abort) begin
        if (delay_final_b_cfg > 0 && bq[0].is_last_span && !final_b_stall_active && !delayed_final_b_observed) begin
          final_b_stall_active <= 1'b1;
          final_b_hold <= delay_final_b_cfg;
          delay_final_b_cfg <= 0;
        end else if (!final_b_stall_active && (bp == 0 || rs_b[1:0] != 2'd0)) begin
          bvalid <= 1'b1;
          bid    <= bq[0].id ^ ((fault_case && bq[0].seq_id == 1) ? 2'b01 : 2'b00);
          bresp  <= bq[0].resp;
        end
      end
      awready <= !hold_aw_for_abort && !hold_aw_for_restage && (wq.size() < 4) && (bp == 0 || rs_aw[1:0] != 2'd0);
      wq_n = wq.size();
    end
  end

  // ---------------------------------------------------------------- observation scoreboards
  always @(posedge clk) if (rstn && sb_on) begin
    if (obs_scratch_we) scratch_we_cnt++;
    if (bind_checks && !fault_case && obs_protocol_fault !== 1'b0)
      sb_error("CHK_UNEXPECTED_PROTOCOL_FAULT");
    if (obs_collect_launch) collect_launch_cnt++;
    if (sb_bg_owned && (obs_collect_launch || obs_compute_launch)) begin
      if (obs_collect_launch ||
          !(obs_bg_retire && sb_deferred && sb_bg_completed < cyc))
        sb_error("CHK_ACTION_SEQ: background deadline");
      else sb_coincident = 1;
    end
    if (obs_bg_done) begin
      if (!sb_bg_owned || sb_deferred || !(obs_fg_retire ^ obs_bg_retire))
        sb_error("CHK_ACTION_SEQ: unaccounted actual background completion");
      sb_bg_completed = cyc;
      sb_deferred = obs_fg_retire;
    end
    if (obs_bg_retire) begin
      if (!sb_bg_owned || obs_action_idx !== 17'(sb_bg_id) ||
          !(obs_bg_done || sb_deferred))
        sb_error("CHK_ACTION_SEQ: background report identity or causality");
      sb_bg_owned = 0;
      sb_deferred = 0;
    end
    if (obs_bg_launch) begin
      int unsigned qn;
      qn=int'(ctx_q);
      if (!PING_PONG || !obs_compute_launch || qn == 0)
        sb_error("CHK_ACTION_SEQ: unexpected background launch");
      else
        sb_bg_id = (compute_launch_cnt / qn) * (3*qn+2) + 3*(compute_launch_cnt % qn)+2;
      sb_bg_owned = 1;
      sb_deferred = 0;
    end
    if (obs_compute_launch) compute_launch_cnt++;
    if (obs_action_step) begin
      int unsigned et, ek, pt, idx, rem;
      bit a_pass, b_pass, ordered;
      idx=int'(obs_action_idx);
      pt=3*int'(ctx_q)+2;
      rem=idx%pt;
      ordered=idx==sb_gap;
      a_pass=PING_PONG && sb_bg_owned && sb_bg_id==sb_gap && idx==sb_gap+1 &&
             rem<pt-2 && rem%3==0;
      b_pass=PING_PONG && sb_bg_owned && sb_bg_id==sb_gap && idx==sb_gap+2 &&
             sb_seen.exists(sb_gap+1) && rem<pt-2 && rem%3==1;
      if ($isunknown({obs_action_idx,obs_action_kind,obs_action_tile}) ||
          idx>=sb_actions || sb_seen.exists(idx) || !(ordered || a_pass || b_pass) ||
          obs_action_tile !== 11'(idx/pt) ||
          obs_action_kind !== 3'(rem<pt-2 ? rem%3 : rem-pt+5))
        sb_error($sformatf("CHK_ACTION_SEQ: observed idx=%0d while earliest unretired=%0d",idx,sb_gap));
      sb_pass_a |= a_pass;
      sb_pass_b |= b_pass;
      et=sb_gap/pt;
      ek=ordered ? (sb_gap%pt<pt-2 ? sb_gap%pt%3 : sb_gap%pt-pt+5) : 0;
      if (idx<sb_actions) begin
        sb_seen[idx]=1;
        while (sb_seen.exists(sb_gap)) sb_gap++;
      end
      if (bind_checks && ctx_pk && ek == 4 && row_end_by_tile.exists(et) &&
          write_acked_end < row_end_by_tile[et] &&
          !(bvalid && bready && bresp == 0 && bq.size() != 0 &&
            bid == bq[0].id && bq[0].end_addr >= row_end_by_tile[et]))
        sb_error("CHK_RETIRE_BEFORE_ROW_B");
      if (bind_checks && ctx_pk && ek == 4 && !row_end_by_tile.exists(et) &&
          obs_write_c_silent !== 1'b1)
        sb_error("CHK_SILENT_RETIREMENT");
      action_step_cnt++;
    end

    if (obs_col_we) begin
      if (col_idx >= exp_col.size()) sb_error("CHK_COL_EXTRA: extra collector row word");
      else begin
        col_exp_t e;
        e = exp_col[col_idx];
        if (obs_col_mt !== e.mt || obs_col_nt !== e.nt || obs_col_lane !== e.lane)
          sb_error($sformatf("CHK_COL_COORD idx=%0d exp (%0d,%0d,%0d) got (%0d,%0d,%0d)",
                             col_idx, e.mt, e.nt, e.lane, obs_col_mt, obs_col_nt, obs_col_lane));
        if (obs_col_data !== e.data)
          sb_error($sformatf("CHK_COL_DATA idx=%0d exp %016x got %016x", col_idx, e.data, obs_col_data));
        col_idx++;
      end
    end

    if (obs_buf_we && ctx_pk) begin
      if (buf_idx >= exp_buf.size()) sb_error("CHK_BUF_EXTRA: extra row-buffer write (padded row leak?)");
      else begin
        buf_exp_t e;
        e = exp_buf[buf_idx];
        if (obs_buf_slot !== e.slot || obs_buf_addr !== e.waddr || obs_buf_odd !== e.is_odd)
          sb_error($sformatf("CHK_BUF_ADDR idx=%0d exp (s=%0d,a=%0d,odd=%0d) got (s=%0d,a=%0d,odd=%0d)",
                             buf_idx, e.slot, e.waddr, e.is_odd, obs_buf_slot, obs_buf_addr, obs_buf_odd));
        if (obs_buf_data !== e.data)
          sb_error($sformatf("CHK_BUF_DATA idx=%0d exp %016x got %016x", buf_idx, e.data, obs_buf_data));
        buf_idx++;
      end
    end

    if (obs_cmd_valid && ctx_pk) begin
      if (cmd_idx >= exp_cmd.size()) sb_error("CHK_CMD_EXTRA: extra pooled write command");
      else begin
        cmd_exp_t c;
        c = exp_cmd[cmd_idx];
        if (obs_cmd_bytes == 12'd0 || obs_cmd_bytes > 12'd512)
          sb_error($sformatf("CHK_CMD_BYTES (PK-F-01): cmd %0d bytes=%0d exceeds 512", cmd_idx, obs_cmd_bytes));
        if (obs_cmd_tile !== c.tile)
          sb_error($sformatf("CHK_CMD_TILE (PK-B-04): cmd %0d tile=%0d exp=%0d", cmd_idx, obs_cmd_tile, c.tile));
        if (obs_cmd_addr !== c.addr)
          sb_error($sformatf("CHK_CMD_ADDR (PK-F-01): cmd %0d addr=0x%08x exp=0x%08x", cmd_idx, obs_cmd_addr, c.addr));
        if (obs_cmd_bytes !== c.nbytes)
          sb_error($sformatf("CHK_CMD_SIZE (PK-F-01): cmd %0d bytes=%0d exp=%0d", cmd_idx, obs_cmd_bytes, c.nbytes));
        cmd_idx++;
      end
    end

    if (obs_emit_start && ctx_pk) begin
      if (emit_cnt >= exp_row_emit_tile.size()) sb_error("CHK_EMIT_EXTRA: extra pooled row emission");
      else if (obs_emit_tile !== exp_row_emit_tile[emit_cnt])
        sb_error($sformatf("CHK_EMIT_TILE (PK-B-04): row %0d emitted at tile %0d exp %0d",
                           emit_cnt, obs_emit_tile, exp_row_emit_tile[emit_cnt]));
      if (bind_checks && obs_emit_slot !== emit_cnt[0])
        sb_error("CHK_EMIT_SLOT");
      emit_cnt++;
    end

    if (obs_buf_re && ctx_pk) begin
      if (emit_rd_idx >= exp_emit_rd.size()) sb_error("CHK_EMIT_RD_EXTRA: extra row-buffer emission read");
      else begin
        emit_rd_exp_t r;
        r = exp_emit_rd[emit_rd_idx];
        if (obs_buf_rslot !== r.slot || obs_buf_raddr !== r.waddr)
          sb_error($sformatf("CHK_EMIT_RD_SEQ idx=%0d exp (s=%0d,a=%0d) got (s=%0d,a=%0d)",
                             emit_rd_idx, r.slot, r.waddr, obs_buf_rslot, obs_buf_raddr));
        if (obs_buf_rdata !== r.data)
          sb_error($sformatf("CHK_EMIT_RD_DATA idx=%0d exp %016x got %016x", emit_rd_idx, r.data, obs_buf_rdata));
        emit_rd_idx++;
      end
    end
  end

  // ---------------------------------------------------------------- dynamic coverage counters
  always @(posedge clk) if (rstn) begin
    if (awvalid && !awready) cov_dyn["dyn_aw_stall"]++;
    if (wvalid && !wready)   cov_dyn["dyn_w_stall"]++;
    if (arvalid && !arready) cov_dyn["dyn_ar_stall"]++;
    if (s_awvalid && !s_awready) cov_dyn["dyn_axil_aw_stall"]++;
    if (s_wvalid  && !s_wready)  cov_dyn["dyn_axil_w_stall"]++;
    if (s_arvalid && !s_arready) cov_dyn["dyn_axil_ar_stall"]++;
    if (awvalid && awready && awlen == 0)  cov_dyn["dyn_awlen_1"]++;
    if (awvalid && awready && awlen == 15) cov_dyn["dyn_awlen_16"]++;
    if (awvalid && awready && (({20'd0, awaddr[11:0]} + 8*(awlen + 1)) == 4096))
      cov_dyn["dyn_aw_ends_at_4k"]++;
    if (obs_emit_start) cov_dyn["dyn_obs_emit"]++;
    if (obs_write_c_silent) cov_dyn["dyn_obs_silent_wc"]++;
  end

  // ---------------------------------------------------------------- AXI4-Lite BFM
  task automatic lite_wait();
    if (bp) begin
      rs_l = xs(rs_l);
      repeat (rs_l[1:0]) @(posedge clk);
    end
  endtask

  task automatic csr_wr_s_raw(input logic [15:0] a, input logic [31:0] d, input logic [3:0] st,
                              input bit no_wait, output logic [1:0] resp);
    bit aw_done, w_done;
    int unsigned deadline;
    int unsigned before_effect;
    if (!no_wait) lite_wait();
    @(negedge clk);
    s_awaddr = a; s_wdata = d; s_wstrb = st; s_awvalid = 1; s_wvalid = 1;
    before_effect = mmio_seq;
    aw_done = 0; w_done = 0;
    deadline = cyc + 4096;
    while (!(aw_done && w_done)) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR AW/W timeout at 0x%04x", a);
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      s_awvalid = !aw_done;
      s_wvalid  = !w_done;
    end
    if (!no_wait) lite_wait();
    @(negedge clk);
    s_bready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR B timeout at 0x%04x", a);
    end while (!s_bvalid);
    resp = s_bresp;
    @(negedge clk);
    s_bready = 0;
    if (bind_checks && ctx_active && no_wait &&
        (mmio_seq != before_effect + 1 || effective_addr !== a || effective_data !== d))
      sb_error($sformatf("CHK_EFFECTIVE_MMIO: addr=%h data=%h", a, d));
  endtask

  task automatic csr_wr_s(input logic [15:0] a, input logic [31:0] d, input logic [3:0] st,
                          output logic [1:0] resp);
    csr_wr_s_raw(a, d, st, 1'b0, resp);
  endtask

  task automatic csr_wr_fast(input logic [15:0] a, input logic [31:0] d);
    logic [1:0] r;
    csr_wr_s_raw(a, d, 4'hF, 1'b1, r);
    if (r != 2'b00) sb_error($sformatf("CHK_CSR_FAST_WRITE_RESP: CSR fast write 0x%04x got resp %0d", a, r));
  endtask

  task automatic csr_wr_skewed(input logic [15:0] a, input logic [31:0] d, input bit aw_first,
                               output logic [1:0] resp);
    bit aw_done, w_done;
    int unsigned deadline;
    @(negedge clk);
    s_awaddr = a; s_wdata = d; s_wstrb = 4'hF;
    s_awvalid = aw_first; s_wvalid = !aw_first;
    aw_done = 0; w_done = 0;
    repeat (3) begin
      @(posedge clk);
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      if (aw_done) s_awvalid = 0;
      if (w_done)  s_wvalid  = 0;
    end
    if (!aw_done) s_awvalid = 1;
    if (!w_done)  s_wvalid  = 1;
    deadline = cyc + 4096;
    while (!(aw_done && w_done)) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR skewed AW/W timeout at 0x%04x", a);
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      s_awvalid = !aw_done;
      s_wvalid  = !w_done;
    end
    @(negedge clk);
    s_bready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR skewed B timeout at 0x%04x", a);
    end while (!s_bvalid);
    resp = s_bresp;
    @(negedge clk);
    s_bready = 0;
  endtask

  task automatic csr_stall_aw_w_on_b(input logic [15:0] a1, input logic [31:0] d1,
                                     input logic [15:0] a2, input logic [31:0] d2);
    bit aw_done, w_done;
    int unsigned deadline;
    @(negedge clk);
    s_awaddr = a1; s_wdata = d1; s_wstrb = 4'hF; s_awvalid = 1; s_wvalid = 1; s_bready = 0;
    aw_done = 0; w_done = 0;
    deadline = cyc + 4096;
    while (!(aw_done && w_done)) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall w1 AW/W timeout");
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      s_awvalid = !aw_done; s_wvalid = !w_done;
    end
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall w1 BVALID timeout");
    end while (!s_bvalid);
    @(negedge clk);
    s_awaddr = a2; s_wdata = d2; s_wstrb = 4'hF; s_awvalid = 1; s_wvalid = 1;
    aw_done = 0; w_done = 0;
    repeat (2) begin
      @(posedge clk);
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      if (aw_done) s_awvalid = 0;
      if (w_done)  s_wvalid  = 0;
    end
    s_bready = 1;
    @(posedge clk);
    aw_done |= s_awvalid && s_awready;
    w_done  |= s_wvalid  && s_wready;
    @(negedge clk);
    s_bready = 0;
    s_awvalid = !aw_done; s_wvalid = !w_done;
    deadline = cyc + 4096;
    while (!(aw_done && w_done)) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall w2 AW/W timeout");
      aw_done |= s_awvalid && s_awready;
      w_done  |= s_wvalid  && s_wready;
      @(negedge clk);
      s_awvalid = !aw_done; s_wvalid = !w_done;
    end
    s_bready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall w2 B timeout");
    end while (!s_bvalid);
    @(negedge clk);
    s_bready = 0;
  endtask

  task automatic csr_stall_ar_on_r(input logic [15:0] a1, input logic [15:0] a2);
    bit ar_done;
    int unsigned deadline;
    @(negedge clk);
    s_araddr = a1; s_arvalid = 1; s_rready = 0;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall r1 AR timeout");
    end while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall r1 RVALID timeout");
    end while (!s_rvalid);
    @(negedge clk);
    s_araddr = a2; s_arvalid = 1;
    ar_done = 0;
    repeat (2) begin
      @(posedge clk);
      ar_done |= s_arvalid && s_arready;
      @(negedge clk);
      if (ar_done) s_arvalid = 0;
    end
    s_rready = 1;
    @(posedge clk);
    ar_done |= s_arvalid && s_arready;
    @(negedge clk);
    s_rready = 0;
    s_arvalid = !ar_done;
    deadline = cyc + 4096;
    while (!ar_done) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall r2 AR timeout");
      ar_done |= s_arvalid && s_arready;
      @(negedge clk);
      s_arvalid = !ar_done;
    end
    s_rready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR stall r2 R timeout");
    end while (!s_rvalid);
    @(negedge clk);
    s_rready = 0;
  endtask

  task automatic csr_wr(input logic [15:0] a, input logic [31:0] d);
    logic [1:0] r;
    csr_wr_s(a, d, 4'hF, r);
    if (r != 2'b00) sb_error($sformatf("CHK_CSR_WRITE_RESP: CSR write 0x%04x got resp %0d", a, r));
  endtask

  task automatic csr_rd_s(input logic [15:0] a, output logic [31:0] d, output logic [1:0] resp);
    int unsigned deadline;
    lite_wait();
    @(negedge clk);
    s_araddr = a; s_arvalid = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR AR timeout at 0x%04x", a);
    end while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    lite_wait();
    @(negedge clk);
    s_rready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR R timeout at 0x%04x", a);
    end while (!s_rvalid);
    d = s_rdata; resp = s_rresp;
    @(negedge clk);
    s_rready = 0;
  endtask

  task automatic csr_rd(input logic [15:0] a, output logic [31:0] d);
    logic [1:0] r;
    csr_rd_s(a, d, r);
    if (r != 2'b00) sb_error($sformatf("CHK_CSR_READ_RESP: CSR read 0x%04x got resp %0d", a, r));
  endtask

  task automatic expect_rd(input logic [15:0] a, input logic [31:0] e, input string chk);
    logic [31:0] d;
    csr_rd(a, d);
    if (d !== e) sb_error($sformatf("%s: 0x%04x read 0x%08x expected 0x%08x", chk, a, d, e));
    csr_expected = e; csr_observed = d; csr_sample = 1;
    @(posedge clk);
    @(negedge clk);
    csr_sample = 0;
  endtask

  // ---------------------------------------------------------------- CSR & Lite protocol checks
  task automatic csr_checks();
    logic [1:0]  r;
    logic [31:0] d;
    job_err = 0;
    expect_rd(X_CTRL,    32'h0,      "CHK_CSR_RESET_CTRL");
    expect_rd(X_PK_GEOM, 32'h0,      "CHK_CSR_RESET_PK_GEOM");
    expect_rd(X_PK_CAP,  PK_CAP_EXP, "CHK_CSR_RESET_PK_CAP");
    expect_rd(X_PK_STS,  32'h0,      "CHK_CSR_RESET_PK_STS");
    csr_wr_skewed(X_PK_GEOM, 32'h0000_0408, 1'b1, r);
    if (r != 2'b00) sb_error("CHK_AXIL_SKEW_AW_FIRST");
    expect_rd(X_PK_GEOM, 32'h0000_0408, "CHK_AXIL_SKEW_AW_RD");
    csr_wr_skewed(X_PK_GEOM, 32'h0000_0810, 1'b0, r);
    if (r != 2'b00) sb_error("CHK_AXIL_SKEW_W_FIRST");
    expect_rd(X_PK_GEOM, 32'h0000_0810, "CHK_AXIL_SKEW_W_RD");
    csr_stall_aw_w_on_b(X_PK_GEOM, 32'h0000_0208, X_PK_GEOM, 32'h0000_0410);
    expect_rd(X_PK_GEOM, 32'h0000_0410, "CHK_AXIL_STALL_AWW_RD");
    csr_stall_ar_on_r(X_PK_CAP, X_PK_GEOM);
    csr_wr(X_PK_GEOM, 32'hFFFF_FFFF);
    expect_rd(X_PK_GEOM, 32'h0003_FFFF, "CHK_CSR_RSVD_PK_GEOM");
    csr_wr_s(X_PK_CAP, 32'h1234_5678, 4'hF, r);
    expect_rd(X_PK_CAP, PK_CAP_EXP, "CHK_CSR_RO_PK_CAP");
    csr_wr_s(X_PK_STS, 32'h0000_0007, 4'hF, r);
    expect_rd(X_PK_STS, 32'h0, "CHK_CSR_RO_PK_STS");
    csr_wr(X_PK_GEOM, 32'h0001_2010);
    csr_wr_s(X_PK_GEOM, 32'h0000_0000, 4'h3, r);
    if (r == 2'b00) sb_error("CHK_CSR_PARTIAL_PK_GEOM: partial write answered OKAY");
    expect_rd(X_PK_GEOM, 32'h0001_2010, "CHK_CSR_PARTIAL_PK_GEOM_NOEFF");
    csr_wr_s(X_CTRL, 32'h0000_0100, 4'h2, r);
    if (r == 2'b00) sb_error("CHK_CSR_PARTIAL_CTRL: partial write answered OKAY");
    expect_rd(X_CTRL, 32'h0, "CHK_CSR_PARTIAL_CTRL_NOEFF");
    begin
      logic [15:0] unmapped [4];
      unmapped[0] = 16'h270C; unmapped[1] = 16'h2710;
      unmapped[2] = 16'h27FC; unmapped[3] = 16'h26FC;
      for (int i = 0; i < 4; i++) begin
        csr_wr_s(unmapped[i], 32'hDEAD_BEEF, 4'hF, r);
        if (r != 2'b10) sb_error($sformatf("CHK_CSR_SLVERR_WR 0x%04x got resp %0d", unmapped[i], r));
        csr_rd_s(unmapped[i], d, r);
        if (r != 2'b10) sb_error($sformatf("CHK_CSR_SLVERR_RD 0x%04x got resp %0d", unmapped[i], r));
      end
    end
    expect_rd(X_PK_GEOM, 32'h0001_2010, "CHK_CSR_DECODE_PK_GEOM");
    expect_rd(X_PK_CAP,  PK_CAP_EXP,    "CHK_CSR_DECODE_PK_CAP");
    expect_rd(X_PK_STS,  32'h0,         "CHK_CSR_DECODE_PK_STS");
    csr_wr(X_CTRL, 32'h0000_01AC);
    expect_rd(X_CTRL, 32'h0000_01AC, "CHK_CSR_PROBE_PK_SET");
    csr_wr(X_CTRL, 32'h0000_00AC);
    expect_rd(X_CTRL, 32'h0000_00AC, "CHK_CSR_PROBE_PK_RESTORE");
    csr_wr(X_CTRL, 32'h0000_0002);
    expect_rd(X_CTRL, 32'h0000_0000, "CHK_CSR_PERF_CLEAR_WO");
    csr_wr(X_PK_GEOM, 32'h0);
    if (job_err != 0) job_fail++;
    else if (!fault_recovery_mode && !isolated_endpoint) cov_job["csr_checks_pass"]++;
    $display("[CSR checks] %s (%0d errors)", job_err ? "FAIL" : "PASS", job_err);
  endtask

  // ---------------------------------------------------------------- vector loading
  longint unsigned kv [string];
  string           jcov [$];
  logic [31:0]     vgu_b [32], vgu_m [32], vgu_s [32];
  longint unsigned c_addr [$];
  logic [63:0]     c_val [$];
  logic [7:0]      c_msk [$];
  logic [7:0]      c_snap [int][$];

  function automatic int open_r(input string p);
    int fd;
    fd = $fopen(p, "r");
    if (fd == 0) $fatal(1, "cannot open %s", p);
    return fd;
  endfunction

  function automatic bit addr_in_live(input longint unsigned a, input bit is_legal);
    if (!is_legal) return 1'b0;
    if (a >= j_a_base && a < j_a_base + j_a_span) return 1'b1;
    if (a >= j_b_base && a < j_b_base + j_b_span) return 1'b1;
    if (a >= j_c_base && a < j_c_base + j_c_span) return 1'b1;
    return 1'b0;
  endfunction

  task automatic load_job(input string d);
    int fd, n;
    string line, key;
    longint unsigned v, v2, v3, v4;
    logic [63:0] w;
    bit is_legal;
    kv.delete(); jcov.delete(); mem.delete(); guard_q.delete(); c_byte_cnt.delete();
    for (int c = 0; c < 32; c++) begin
      vgu_b[c] = 32'h0; vgu_m[c] = 32'h4000_0000; vgu_s[c] = 32'd31;
    end
    fd = open_r({d, "/job.txt"});
    while (!$feof(fd)) begin
      line = "";
      n = $fgets(line, fd);
      if (n <= 1) continue;
      if (line.len() >= 4 && line.substr(0, 3) == "cov ") begin
        jcov.push_back(line.substr(4, line.len() - 2));
        continue;
      end
      if (line.len() >= 9 && line.substr(0, 8) == "vgu_coef ") begin
        n = $sscanf(line, "vgu_coef %h %h %h %h", v, v2, v3, v4);
        vgu_b[v] = v2[31:0]; vgu_m[v] = v3[31:0]; vgu_s[v] = v4[31:0];
        continue;
      end
      n = $sscanf(line, "%s %h", key, v);
      if (n == 2) kv[key] = v;
    end
    $fclose(fd);

    is_legal = (kv["exp_err"] == 0);
    j_a_base = kv["a_base"]; j_a_span = kv["a_span"];
    j_b_base = kv["b_base"]; j_b_span = kv["b_span"];
    j_c_base = kv["c_base"]; j_c_span = kv["c_span"];

    fd = open_r({d, "/ddr.txt"});
    while ($fscanf(fd, "%h %h\n", v, w) == 2) mem[v] = w;
    $fclose(fd);

    fd = open_r({d, "/guards.txt"});
    while ($fscanf(fd, "%h\n", v) == 1) guard_q.push_back(v);
    $fclose(fd);
    if (guard_q.size() != kv["exp_guards"][31:0])
      $fatal(1, "CHK_GUARD_COUNT mismatch in %s: loaded %0d expected %0d", d, guard_q.size(), kv["exp_guards"]);
    foreach (guard_q[i]) begin
      if (addr_in_live(guard_q[i], is_legal))
        $fatal(1, "FIXTURE_GUARD_OVERLAP at 0x%08x in %s", guard_q[i], d);
      if (rd_mem(guard_q[i]) !== 64'h5A5A_5A5A_5A5A_5A5A)
        $fatal(1, "CHK_GUARD_INIT at 0x%08x in %s got 0x%016x", guard_q[i], d, rd_mem(guard_q[i]));
    end

    c_addr.delete(); c_val.delete(); c_msk.delete();
    fd = open_r({d, "/exp_c.txt"});
    begin
      logic [7:0] m;
      while ($fscanf(fd, "%h %h %h\n", v, w, m) == 3) begin
        c_addr.push_back(v); c_val.push_back(w); c_msk.push_back(m);
      end
    end
    $fclose(fd);

    exp_cmd.delete(); exp_row_emit_tile.delete(); row_end_by_tile.delete();
    fd = open_r({d, "/exp_cmd.txt"});
    begin
      int last_py;
      last_py = -1;
      while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, v4) == 4) begin
        exp_cmd.push_back('{tile: v[10:0], py: v2[7:0], addr: v3[31:0], nbytes: v4[11:0]});
        row_end_by_tile[int'(v)] = v3 + v4;
        if (int'(v2[7:0]) != last_py) begin
          exp_row_emit_tile.push_back(v[10:0]);
          last_py = int'(v2[7:0]);
        end
      end
    end
    $fclose(fd);

    exp_col.delete();
    fd = open_r({d, "/exp_col.txt"});
    while ($fscanf(fd, "%h %h %h %h %h\n", v, v2, v3, v4, w) == 5)
      exp_col.push_back('{mt: v[7:0], nt: v2[2:0], lane: v3[2:0], is_pad: v4[0], data: w});
    $fclose(fd);

    exp_buf.delete();
    fd = open_r({d, "/exp_buf.txt"});
    while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, w) == 4)
      exp_buf.push_back('{slot: v[0], waddr: v2[7:0], is_odd: v3[0], data: w});
    $fclose(fd);

    exp_emit_rd.delete();
    fd = open_r({d, "/exp_emit_rd.txt"});
    while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, w) == 4)
      exp_emit_rd.push_back('{py: v[7:0], slot: v2[0], waddr: v3[7:0], data: w});
    $fclose(fd);
  endtask

  // ---------------------------------------------------------------- one job
  task automatic run_job(input string d, input int idx);
    logic [31:0] st, ec, pk_rs, wg_rs, act_idx, act_cnt, irqs, rd_pre, rd_post, last_wr;
    logic [31:0] ctrl, pk_geom, wg_geom, orig_bias0, restage_g, restage_c;
    int unsigned tmo, t0;
    bit reject, aborted, iso_aborted, restaged, bresp_cfg, coeff_tested;
    bit pending_compute_at_end;
    bit ev_abort, ev_iso, ev_restage, ev_bresp_err, ev_delayed_b;
    int unsigned odd_pair_even_col;
    bit ev_peak_slots_1, ev_peak_slots_2, ev_retained, ev_bus_cond;
    logic [1:0] ev_abort_phase, ev_restage_geom_phase;

    load_job(d);
    job_err = 0; jobs_run++;
    reject = kv["exp_err"] != 0;
    a_rd_bytes = 0; b_rd_bytes = 0; c_wr_bytes = 0;
    ar_cnt = 0; aw_cnt = 0; b_cnt = 0;
    cmd_idx = 0; col_idx = 0; buf_idx = 0; emit_cnt = 0; emit_rd_idx = 0;
    scratch_we_cnt = 0; action_step_cnt = 0;
    compute_launch_cnt = 0; collect_launch_cnt = 0;
    sb_gap=0; sb_actions=int'(kv["exp_actions"]); sb_seen.delete();
    sb_bg_id=0; sb_bg_completed=0; sb_bg_owned=0; sb_deferred=0;
    sb_pass_a=0; sb_pass_b=0; sb_coincident=0;
    sweep_overlap = PING_PONG && kv["direct_overlap"] != 0;
    overlap_stall = 1;
    last_overlap_stall = 0;
    read_pause_until = 0;
    wr_pend_obs_cyc = 0; hp0_wr_busy_cyc = 0;
    store_ref_cyc = 0; store_owned = 0; write_acked_end = 0;
    tile_ends = 0; done_pulses = 0; hold_hits = 0;
    write_active_idle_seen = 0; done_status_seen = 0;
    abort_guard = 0;
    abort_effective_seen = 0;
    aw_rec_addr.delete(); aw_rec_bytes.delete();
    bresp_err_target  = kv["bresp_err_aw"][31:0];
    delay_final_b_cfg = kv["delay_final_b"][31:0];
    final_b_hold = 0; final_b_stall_active = 0;
    bresp_err_sent = 0; delayed_final_b_observed = 0;
    // Keep a real WRITE_C command live through the CSR sequence (PK-I-02).
    // Holding AWREADY is legal HP0 request backpressure and never alters obs_phase.
    hold_aw_for_restage = bind_checks && kv["restage_phase"] == 3;
    hold_aw_for_abort = (kv["abort_bus_cond"] == 2);
    hold_w_for_abort  = (kv["abort_bus_cond"] == 3);
    hold_b_for_abort  = (kv["abort_bus_cond"] == 4);
    ev_abort = 0; ev_iso = 0; ev_restage = 0; ev_bresp_err = 0;
    ev_delayed_b = 0; ev_peak_slots_1 = 0; ev_peak_slots_2 = 0;
    ev_retained = 0; ev_bus_cond = 0;
    ev_abort_phase = 2'd0; ev_restage_geom_phase = 2'd0;
    coeff_tested = 0;

    ctrl = (kv["pk_en"][0]    << 8) | (kv["wg_en"][0]    << 7) | (kv["vgu_relu"][0] << 6) |
           (kv["vgu_en"][0]   << 5) | (kv["cnn_int8"][0] << 4) | (kv["dma_pipe"][0] << 3) |
           (kv["trim_k"][0]   << 2) |  kv["a_bcast"][0];
    pk_geom = kv["pk_geom"][31:0];
    wg_geom = kv["wg_geom"][31:0];
    orig_bias0 = vgu_b[0];
    restage_g = kv["restage_pk_geom"][31:0];
    restage_c = kv["restage_ctrl"][31:0];

    csr_wr(R_IRQ_ST, 32'h3);
    csr_wr(R_IRQ_EN, 32'h3);
    csr_wr(R_REJECT, 32'h1); // clear any sticky reject before START (M3)
    if (kv["vgu_en"]) begin
      for (int c = 0; c < 32; c++) begin
        csr_wr(X_BIAS  + 16'(4*c), vgu_b[c]);
        csr_wr(X_M0    + 16'(4*c), vgu_m[c]);
        csr_wr(X_SHIFT + 16'(4*c), vgu_s[c]);
      end
    end
    csr_wr(X_WG_GEOM, wg_geom);
    if (kv["use_retained_staging"] == 0) begin
      csr_wr(X_PK_GEOM, pk_geom);
      csr_wr(X_CTRL,    ctrl);
    end else begin
      ev_retained = 1;
    end
    csr_wr(R_A_LO, j_a_base[31:0]); csr_wr(R_A_HI, j_a_base[63:32]);
    csr_wr(R_B_LO, j_b_base[31:0]); csr_wr(R_B_HI, j_b_base[63:32]);
    csr_wr(R_C_LO, j_c_base[31:0]); csr_wr(R_C_HI, j_c_base[63:32]);
    csr_wr(R_M, kv["m"][31:0]); csr_wr(R_N, kv["n"][31:0]); csr_wr(R_K, kv["k"][31:0]);
    expect_rd(X_PK_GEOM, pk_geom & 32'h0003_FFFF, "CHK_STAGE_READBACK_PK_GEOM");
    expect_rd(X_CTRL,    ctrl,                    "CHK_STAGE_READBACK_CTRL");

    ctx_a_lo = j_a_base; ctx_a_hi = j_a_base + j_a_span - 1;
    ctx_b_lo = j_b_base; ctx_b_hi = j_b_base + j_b_span - 1;
    ctx_c_lo = j_c_base; ctx_c_hi = j_c_base + j_c_span - 1;
    ctx_pk   = kv["pk_en"][0];
    ctx_nt   = kv["nt"][2:0];
    ctx_q    = kv["q"][7:0];
    ctx_row_bytes = kv["exp_row_bytes"][11:0];
    ctx_reject = reject;
    ctx_after_abort = 0;
    ctx_active = 1;
    sb_on = 1;

    if (kv["prove_start_clear"])
      expect_rd(X_PK_STS, 32'd2, "CHK_START_CLEAR_PRECONDITION");
    csr_wr(R_CONTROL, 32'h1);
    if (kv["prove_start_clear"])
      expect_rd(X_PK_STS, 32'h0, "CHK_PK_STS_CLEAR_ON_START");

    tmo = 120000 + 25*(kv["exp_a_bytes"][31:0]/8 + kv["exp_b_bytes"][31:0]/8 +
                       kv["exp_c_bytes"][31:0]/8 + kv["exp_actions"][31:0]);
    t0 = cyc; aborted = 0; iso_aborted = 0; restaged = 0;
    bresp_cfg = (bresp_err_target != 0);
    odd_pair_even_col = 0;

    while ((!irq || fault_case) && (cyc - t0) < tmo) begin
      @(posedge clk);
      // PK-R-01/R-02 with inherited WG-R-01 HOLD: deliberately violate BID at HP0.
      if (fault_case && obs_protocol_fault) begin
        if (!wrong_bid_seen) sb_error("CHK_FAULT_NO_BAD_BID");
        iso_aborted = 1;
        abort_guard = 1;
        sb_on = 0;
        csr_wr(R_CONTROL, 32'h2);
        if (obs_protocol_fault !== 1'b1) sb_error("CHK_FAULT_SOFT_RESET_ESCAPE");
        csr_rd(ISO_STAT, st);
        if (!st[0]) sb_error("CHK_FAULT_NO_ISOLATION_REQUEST");
        break;
      end
      // Bus-state soft-reset abort triggers (H2)
      if (!aborted && !iso_aborted && kv["iso_abort_bus"] == 0 && kv["abort_bus_cond"] != 0) begin
        bit hit_cond;
        hit_cond = (kv["abort_bus_cond"] == 2 && awvalid && !awready && obs_phase == 2'd3) ||
                   (kv["abort_bus_cond"] == 3 && wvalid  && !wready  && obs_phase == 2'd3) ||
                   (kv["abort_bus_cond"] == 4 && bq.size() > 0 && !bvalid && obs_phase == 2'd3);
        if (hit_cond) begin
          aborted = 1;
          abort_guard = 1;
          csr_wr_fast(R_CONTROL, 32'h2);
          ev_abort_phase = job_write_phase(); // true phase at actual soft-reset handshake!
          ev_bus_cond = !bind_checks ||
              (effective_phase == 3 && effective_abort_condition == kv["abort_bus_cond"]);
          if (kv.exists("quiesce_coeff") && kv["quiesce_coeff"]) begin
            logic [1:0] coeff_resp;
            // Existing coefficient protection also covers QUIESCE. Withhold
            // the pending B response until both writes and readbacks finish.
            expect_rd(R_STATUS, ST_QUIESCE, "CHK_QUIESCE_COEFF_STATUS");
            csr_wr_s_raw(X_BIAS, ~orig_bias0, 4'hF, 1'b1, coeff_resp);
            if (coeff_resp != 2'b00 && coeff_resp != 2'b10)
              sb_error("CHK_QUIESCE_COEFF_RESP");
            expect_rd(X_BIAS, orig_bias0, "CHK_QUIESCE_COEFF_PROTECT");
            expect_rd(R_STATUS, ST_QUIESCE, "CHK_QUIESCE_COEFF_STATUS");
          end
          hold_aw_for_abort = 0; hold_w_for_abort = 0; hold_b_for_abort = 0;
          sb_on = 0;
          break;
        end
      end
      // Phase/AW soft-reset abort trigger (NO obs_phase=0 fallback!)
      if (!aborted && !iso_aborted && kv["abort_bus_cond"] == 0 &&
          ((kv["abort_after_aw"] != 0 && aw_cnt >= kv["abort_after_aw"]) ||
           (kv["abort_after_cyc"] != 0 && (cyc - t0) >= kv["abort_after_cyc"]) ||
           (kv["abort_phase"] != 0 && kv["abort_after_aw"] == 0 && obs_phase == kv["abort_phase"][1:0]))) begin
        aborted = 1;
        abort_guard = 1;
        csr_wr_fast(R_CONTROL, 32'h2);
        ev_abort_phase = job_write_phase(); // strict observed phase, never substituted!
        sb_on = 0;
        break;
      end
      // PK-B-02: odd rows fetch a vertical partner after the horizontal pair.
      // Schedule from the left input of that pair. ISO_PAIR_DELAY sweeps the
      // driver's phase offset; only a real RMW at the CSR event earns credit.
      if (kv["iso_abort_bus"] != 0 && obs_col_we && obs_phase == 2) begin
        int unsigned spatial, width;
        width = int'(kv["wout"]);
        spatial = 8 * int'(obs_col_mt) + int'(obs_col_lane);
        if (((spatial / width) % 2) == 1 && ((spatial % width) % 2) == 0 &&
            odd_pair_even_col == 0)
          odd_pair_even_col = cyc;
      end
      // Isolation abort trigger (observed mid-RMW bus condition or cycle timer)
      if (!iso_aborted && !aborted &&
          ((kv["iso_abort_bus"] != 0 && kv["abort_bus_cond"] == 1 &&
            obs_phase == 2'd2 &&
            (bind_checks ? (odd_pair_even_col != 0 && cyc - odd_pair_even_col == iso_pair_delay) :
                           (obs_buf_we && obs_buf_odd))) ||
           (kv["iso_abort_cyc"] != 0 && (cyc - t0) >= kv["iso_abort_cyc"]))) begin
        iso_aborted = 1;
        abort_guard = 1;
        csr_wr_fast(ISO_CTRL, 32'h1);
        if (kv["iso_abort_bus"] != 0)
          ev_bus_cond = !bind_checks || (effective_rmw === 1'b1 && job_write_phase() == 2);
        sb_on = 0;
        break;
      end
      // Phase-targeted mid-job restage with handshake-time phase & before/after REJECT checks (M3)
      if (!restaged &&
          ((kv["restage_phase"] != 0 && obs_phase == kv["restage_phase"][1:0] &&
            (!bind_checks || kv["restage_phase"] != 3 || obs_emit_start)) ||
           (kv["restage_after_cyc"] != 0 && (cyc - t0) >= kv["restage_after_cyc"]))) begin
        logic [1:0] r_coeff, r_busy;
        restaged = 1;
        csr_wr_fast(X_PK_GEOM, restage_g);
        ev_restage_geom_phase = job_write_phase(); // actual phase AT X_PK_GEOM handshake!
        if (kv["restage_phase"] != 0 && ev_restage_geom_phase != kv["restage_phase"][1:0])
          sb_error($sformatf("CHK_RESTAGE_PHASE_PK_GEOM: handshake phase=%0d exp=%0d",
                             ev_restage_geom_phase, kv["restage_phase"]));
        csr_wr_fast(X_CTRL, restage_c);
        if (job_write_phase() == 0 ||
            (kv["restage_phase"] != 0 && job_write_phase() !== kv["restage_phase"][1:0]))
          sb_error("CHK_RESTAGE_PHASE_CTRL: X_CTRL write landed outside the requested phase");
        csr_wr_s_raw(X_BIAS, ~orig_bias0, 4'hF, 1'b1, r_coeff);
        if (job_write_phase() == 2'd0)
          sb_error("CHK_RESTAGE_PHASE_COEFF: X_BIAS busy-protect write landed while IDLE");
        if (r_coeff != 2'b00 && r_coeff != 2'b10)
          sb_error($sformatf("CHK_BUSY_COEFF_RESP: illegal Lite resp %0d", r_coeff));
        coeff_tested = 1;
        // Before/after REJECT_STATUS check (catches sticky/pre-existing REJECT!)
        csr_rd(R_REJECT, rd_pre);
        if (rd_pre != 32'h0)
          sb_error($sformatf("CHK_BUSY_REJECT_STICKY: REJECT_STATUS was 0x%0x before busy START", rd_pre));
        csr_wr_s_raw(R_CONTROL, 32'h1, 4'hF, 1'b1, r_busy);
        if (job_write_phase() == 2'd0)
          sb_error("CHK_RESTAGE_PHASE_START: busy START landed after job went IDLE");
        if (r_busy != 2'b00 && r_busy != 2'b10)
          sb_error($sformatf("CHK_BUSY_START_RESP: illegal Lite resp %0d", r_busy));
        csr_rd(R_REJECT, rd_post);
        if (rd_post == 32'h0)
          sb_error("CHK_BUSY_START_REJECT: REJECT_STATUS remained 0 after busy START");
        csr_wr(R_REJECT, 32'h1);
        hold_aw_for_restage = 0;
      end
    end

    hold_aw_for_abort = 0; hold_w_for_abort = 0; hold_b_for_abort = 0;
    hold_aw_for_restage = 0;

    if (fault_case && !iso_aborted) sb_error("CHK_FAULT_HOLD_NOT_OBSERVED");
    // Mandatory firing & phase checks (H2, M3)
    if ((kv["abort_after_aw"] != 0 || kv["abort_after_cyc"] != 0 || kv["abort_phase"] != 0) && !aborted)
      sb_error("CHK_ABORT_NOT_TRIGGERED: configured soft-reset abort never fired before completion");
    if (aborted && kv["abort_phase"] != 0 && ev_abort_phase != kv["abort_phase"][1:0])
      sb_error($sformatf("CHK_ABORT_WRONG_PHASE: observed phase=%0d expected=%0d",
                         ev_abort_phase, kv["abort_phase"]));
    if (kv["abort_bus_cond"] != 0 && !ev_bus_cond)
      sb_error($sformatf("CHK_ABORT_BUS_COND_NOT_OBSERVED: bus cond %0d never hit", kv["abort_bus_cond"]));
    if ((kv["iso_abort_cyc"] != 0 || kv["iso_abort_bus"] != 0) && !iso_aborted)
      sb_error("CHK_ISO_NOT_TRIGGERED: configured isolation abort never fired before completion");
    if ((kv["restage_after_cyc"] != 0 || kv["restage_phase"] != 0) && !restaged)
      sb_error("CHK_RESTAGE_NOT_TRIGGERED: configured mid-job restage never fired before completion");

    if (aborted) begin
      t0 = cyc;
      do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 20000);
      if (st != ST_IDLE) sb_error($sformatf("CHK_ABORT_IDLE: STATUS 0x%0x after soft reset", st));
      if (bind_checks && obs_pk_geometry_empty !== 1'b1)
        sb_error("CHK_RESET_CAPTURED_GEOMETRY");
      repeat (50) @(posedge clk);
      if (rd_out != 0 || wq.size() != 0 || bq.size() != 0 || bvalid)
        sb_error("CHK_ABORT_DRAIN: AXI transactions still outstanding after soft reset");
      csr_rd(R_IRQ_ST, irqs);
      if (irqs[0]) sb_error("CHK_ABORT_NO_DONE: DONE interrupt asserted after soft reset");
      expect_rd(X_PK_STS, 32'h0, "CHK_ABORT_PK_STS_CLEAR");
      ctx_active = 0; ctx_after_abort = 1;
      repeat (200) @(posedge clk);
      ctx_after_abort = 0;
      csr_wr(R_IRQ_ST, 32'h3);
      ev_abort = 1;
    end else if (iso_aborted) begin
      t0 = cyc;
      do csr_rd(ISO_STAT, st); while (!st[1] && (cyc - t0) < 20000);
      if (!st[1]) sb_error($sformatf("CHK_ISO_ACK: ISO_STAT 0x%0x", st));
      repeat (50) @(posedge clk);
      if (rd_out != 0 || wq.size() != 0 || bq.size() != 0 || bvalid)
        sb_error("CHK_ISO_DRAIN: AXI transactions still outstanding at isolation_ack");
      csr_rd(R_IRQ_ST, irqs);
      if (irqs[0]) sb_error("CHK_ISO_NO_DONE: DONE interrupt asserted before isolation recovery");
      csr_wr(ISO_CTRL, 32'h2);
      t0 = cyc;
      do csr_rd(ISO_STAT, st); while (!st[2] && (cyc - t0) < 20000);
      if (!st[2]) sb_error("CHK_ISO_RECOVERY_ACK");
      if (bind_checks && obs_pk_geometry_empty !== 1'b1)
        sb_error("CHK_RECOVERY_CAPTURED_GEOMETRY");
      if (fault_case && obs_protocol_fault !== 1'b0) sb_error("CHK_FAULT_NOT_CLEARED");
      csr_wr(ISO_CTRL, 32'h4);
      csr_wr(R_CONTROL, 32'h2);
      t0 = cyc;
      do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 10000);
      if (st != ST_IDLE) sb_error($sformatf("CHK_ISO_IDLE: STATUS 0x%0x", st));
      csr_rd(R_IRQ_ST, irqs);
      if (irqs[0]) sb_error("CHK_ISO_NO_DONE: DONE interrupt asserted after isolation recovery");
      expect_rd(X_PK_STS, 32'h0, "CHK_ISO_PK_STS_CLEAR");
      ctx_active = 0; ctx_after_abort = 1;
      repeat (100) @(posedge clk);
      ctx_after_abort = 0;
      csr_wr(R_IRQ_ST, 32'h3);
      ev_iso = 1;
      if (fault_case && job_err == 0) $display("C3_FAULT_RECOVERY_OK bad_bid=1 fault_hold=1 recovered=1");
    end else begin
      if (!irq) sb_error($sformatf("CHK_TIMEOUT: no interrupt within %0d cycles", tmo));
      ev_peak_slots_1 = u_props.slot_peak1_seen;
      ev_peak_slots_2 = u_props.slot_peak2_seen;
      ev_bresp_err    = bresp_err_sent;
      ev_delayed_b    = delayed_final_b_observed;
      ev_restage      = restaged;

      csr_rd(R_STATUS, st); csr_rd(R_ERR, ec); csr_rd(X_PK_STS, pk_rs); csr_rd(X_WG_STS, wg_rs);
      csr_rd(R_IRQ_ST, irqs); csr_rd(R_ACT_IDX, act_idx); csr_rd(R_ACT_CNT, act_cnt);
      csr_rd(X_LAST_WR, last_wr);
      repeat (20) @(posedge clk);
      pending_compute_at_end = sb_bg_owned;
      ctx_active = 0; sb_on = 0;

      if (reject) begin
        if (st != ST_ERROR) sb_error($sformatf("CHK_REJECT_STATUS: STATUS %0d expected ERROR", st));
        if (ec != kv["exp_err"][31:0])
          sb_error($sformatf("CHK_ERROR_CODE: got %0d expected %0d", ec, kv["exp_err"]));
        if (pk_rs != kv["exp_pk_reason"][31:0])
          sb_error($sformatf("CHK_PK_REASON: got %0d expected %0d", pk_rs, kv["exp_pk_reason"]));
        if (kv["wg_en"] && kv["exp_wg_reason"] != 0 && wg_rs != kv["exp_wg_reason"][31:0])
          sb_error($sformatf("CHK_WG_REASON: got %0d expected %0d", wg_rs, kv["exp_wg_reason"]));
        if (!irqs[1] || irqs[0]) sb_error($sformatf("CHK_REJECT_IRQ: IRQ_STATUS 0x%0x", irqs));
        if (ar_cnt != 0 || aw_cnt != 0 || col_idx != 0 || buf_idx != 0 ||
            cmd_idx != 0 || scratch_we_cnt != 0 || action_step_cnt != 0 ||
            compute_launch_cnt != 0 || collect_launch_cnt != 0)
          sb_error($sformatf("CHK_REJECT_QUIET: ar=%0d aw=%0d col=%0d buf=%0d cmd=%0d scratch_we=%0d act=%0d",
                             ar_cnt, aw_cnt, col_idx, buf_idx, cmd_idx, scratch_we_cnt, action_step_cnt));
        csr_wr(R_IRQ_ST, 32'h3); csr_wr(R_REJECT, 32'h1);
        if (!kv["leave_reject_sticky"]) csr_wr(R_CONTROL, 32'h2);
        t0 = cyc;
        do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 5000);
        if (st != ST_IDLE) sb_error("CHK_RECOVER_IDLE");
        if (kv["leave_reject_sticky"])
          expect_rd(X_PK_STS, kv["exp_pk_reason"][31:0], "CHK_START_CLEAR_PRECONDITION");
        else expect_rd(X_PK_STS, 32'h0, "CHK_RECOVER_PK_STS_CLEAR");
      end else if (bresp_cfg) begin
        if (!bresp_err_sent)
          sb_error("CHK_BRESP_ERR_NOT_INJECTED: configured SLVERR B response was never delivered");
        if (st != ST_ERROR) sb_error($sformatf("CHK_BRESP_ERR_STATUS: STATUS %0d expected ERROR", st));
        if (!irqs[1] || irqs[0]) sb_error($sformatf("CHK_BRESP_ERR_IRQ: IRQ_STATUS 0x%0x", irqs));
        csr_wr(R_IRQ_ST, 32'h3); csr_wr(R_CONTROL, 32'h2);
        t0 = cyc;
        do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 5000);
        if (st != ST_IDLE) sb_error("CHK_BRESP_RECOVER_IDLE");
        expect_rd(X_PK_STS, 32'h0, "CHK_BRESP_PK_STS_CLEAR");
      end else begin
        // Legal normal completion
        if (st != ST_DONE)
          sb_error($sformatf("CHK_DONE_STATUS: STATUS %0d (ERROR_CODE %0d pk_reason %0d)", st, ec, pk_rs));
        if (ec != 0) sb_error($sformatf("CHK_DONE_ERRCODE: %0d", ec));
        if (pk_rs != 0) sb_error($sformatf("CHK_DONE_PK_REASON: %0d", pk_rs));
        if (!irqs[0] || irqs[1]) sb_error($sformatf("CHK_DONE_IRQ: IRQ_STATUS 0x%0x", irqs));
        if (act_cnt != kv["exp_actions"][31:0] || act_idx != kv["exp_actions"][31:0])
          sb_error($sformatf("CHK_ACTIONS (PK-F-02): idx=%0d cnt=%0d exp=%0d",
                             act_idx, act_cnt, kv["exp_actions"]));
        // Independent liveness of the two deadline observation wires (PK-F-02).
        if (bind_checks &&
            (collect_launch_cnt != kv["mt"] * kv["nt"] ||
             compute_launch_cnt != kv["mt"] * kv["nt"] * kv["q"]))
          sb_error($sformatf("CHK_ACTION_LAUNCH_COUNT: compute=%0d collect=%0d expected=%0d/%0d",
                             compute_launch_cnt, collect_launch_cnt,
                             kv["mt"] * kv["nt"] * kv["q"], kv["mt"] * kv["nt"]));
        if (pending_compute_at_end)
          sb_error("CHK_ACTION_PENDING_AT_DONE: background COMPUTE remains at normal completion");
        // H1: MANDATORY observed action count (never skips zero; catches dropped final action!)
        if (action_step_cnt != kv["exp_actions"][31:0])
          sb_error($sformatf("CHK_ACTION_COUNT (PK-F-02): observed %0d action steps, expected %0d",
                             action_step_cnt, kv["exp_actions"]));

        if (bind_checks) begin
          if (scratch_we_cnt == 0 || done_pulses != 1 || !done_status_seen)
            sb_error("CHK_OBS_LIVENESS: missing legal scratch write or DONE observation");
          if (ctx_pk && (tile_ends != kv["mt"] * kv["nt"] || hold_hits == 0 ||
                         !write_active_idle_seen))
            sb_error("CHK_OBS_PK_LIVENESS: missing tile ends, hold activity, or inactive WRITE_C");
          if (store_owned || store_ref_cyc == 0 || last_wr != store_ref_cyc ||
              wr_pend_obs_cyc != store_ref_cyc)
            sb_error($sformatf("CHK_STORE_INTERVAL: CSR=%0d pending=%0d independent=%0d",
                               last_wr, wr_pend_obs_cyc, store_ref_cyc));
        end
        // Non-vacuous LAST_DMA_WR & obs_wr_pend checks (disconnected obs_wr_pend ALWAYS fails!)
        if (kv["exp_c_bytes"] > 0) begin
          if (last_wr == 0)
            sb_error("CHK_LAST_DMA_WR (PK-F-02): LAST_DMA_WR was 0 despite C writes");
          if (wr_pend_obs_cyc == 0)
            sb_error("CHK_WR_PEND_OBS (PK-F-02): obs_wr_pend was 0 despite C writes (missing binding)");
          if (last_wr != wr_pend_obs_cyc)
            sb_error($sformatf("CHK_LAST_DMA_WR_EXACT (PK-F-02): CSR=%0d obs_wr_pend=%0d",
                               last_wr, wr_pend_obs_cyc));
          if (wr_pend_obs_cyc < hp0_wr_busy_cyc)
            sb_error($sformatf("CHK_WR_PEND_VS_HP0 (PK-F-02): obs_wr_pend=%0d < hp0_wr_busy=%0d",
                               wr_pend_obs_cyc, hp0_wr_busy_cyc));
          if (aw_cnt != b_cnt)
            sb_error($sformatf("CHK_WR_B_BALANCE: aw=%0d b=%0d at DONE", aw_cnt, b_cnt));
        end
        if (kv["delay_final_b"] != 0 && !delayed_final_b_observed)
          sb_error("CHK_DELAYED_B_NOT_OBSERVED: delayed final B stall was never exercised");
        // H2: observed peak_slots_1 AND peak_slots_2 runtime verification
        if (kv["exp_peak_slots"] == 1) begin
          if (!ev_peak_slots_1)
            sb_error("CHK_PEAK_SLOTS_1_NOT_OBSERVED: PK job never held a live row-buffer slot");
          if (ev_peak_slots_2)
            sb_error("CHK_PEAK_SLOTS_EXCEEDED: non-straddling PK job held 2 live slots simultaneously");
        end
        if (kv["exp_peak_slots"] == 2 && !ev_peak_slots_2)
          sb_error("CHK_PEAK_SLOTS_2_NOT_OBSERVED: straddling job never held two live slots simultaneously");

        if (a_rd_bytes != kv["exp_a_bytes"])
          sb_error($sformatf("CHK_A_READ_BYTES (PK-F-02): read %0d B expected %0d B",
                             a_rd_bytes, kv["exp_a_bytes"]));
        if (b_rd_bytes != kv["exp_b_bytes"])
          sb_error($sformatf("CHK_B_READ_BYTES (PK-F-02): read %0d B expected %0d B",
                             b_rd_bytes, kv["exp_b_bytes"]));
        if (c_wr_bytes != kv["exp_c_bytes"])
          sb_error($sformatf("CHK_C_BYTES (PK-L-01/03): wrote %0d B expected %0d B",
                             c_wr_bytes, kv["exp_c_bytes"]));

        if (kv["pk_en"]) begin
          int ci;
          longint unsigned c_cur;
          int unsigned c_rem;
          ci = 0;
          c_cur = (exp_cmd.size() > 0) ? {32'd0, exp_cmd[0].addr} : j_c_base;
          c_rem = (exp_cmd.size() > 0) ? {20'd0, exp_cmd[0].nbytes} : 0;
          foreach (aw_rec_addr[k]) begin
            if (ci >= exp_cmd.size()) begin
              sb_error($sformatf("CHK_AW_CMD_EXTRA burst %0d addr 0x%08x beyond exp_cmd", k, aw_rec_addr[k]));
              break;
            end
            if (aw_rec_addr[k] != c_cur)
              sb_error($sformatf("CHK_PK_AW_CONTIG burst %0d addr 0x%08x exp 0x%08x", k, aw_rec_addr[k], c_cur));
            if (aw_rec_bytes[k] > c_rem)
              sb_error($sformatf("CHK_AW_CMD_BOUNDARY (PK-F-01): burst %0d (%0d B at 0x%08x) crosses cmd %0d boundary (%0d B rem)",
                                 k, aw_rec_bytes[k], aw_rec_addr[k], ci, c_rem));
            if (aw_rec_bytes[k] > 512)
              sb_error($sformatf("CHK_PK_AW_MAX512 burst %0d bytes %0d", k, aw_rec_bytes[k]));
            c_cur += aw_rec_bytes[k];
            if (aw_rec_bytes[k] >= c_rem) begin
              ci++;
              if (ci < exp_cmd.size()) begin
                c_cur = {32'd0, exp_cmd[ci].addr};
                c_rem = {20'd0, exp_cmd[ci].nbytes};
              end else c_rem = 0;
            end else c_rem -= aw_rec_bytes[k];
          end
          if (ci != exp_cmd.size() || c_rem != 0)
            sb_error($sformatf("CHK_PK_AW_SPAN: completed %0d/%0d cmds, rem=%0d B", ci, exp_cmd.size(), c_rem));

          for (longint unsigned a = j_c_base; a < j_c_base + j_c_span; a++) begin
            int unsigned cnt;
            cnt = c_byte_cnt.exists(a) ? c_byte_cnt[a] : 0;
            if (cnt != 1) begin
              sb_error($sformatf("CHK_C_WRITE_ONCE (PK-L-01): addr 0x%08x written %0d times (exp 1)", a, cnt));
              break;
            end
          end
        end

        foreach (c_addr[i]) begin
          logic [63:0] got;
          got = rd_mem(c_addr[i]);
          for (int b = 0; b < 8; b++)
            if (c_msk[i][b] && got[8*b +: 8] !== c_val[i][8*b +: 8]) begin
              sb_error($sformatf("CHK_C_DATA at 0x%08x byte %0d exp 0x%02x got 0x%02x",
                                 c_addr[i], b, c_val[i][8*b +: 8], got[8*b +: 8]));
              break;
            end
        end

        foreach (c_addr[i]) for (int b = 0; b < 8; b++) begin
          logic [63:0] got;
          got = rd_mem(c_addr[i]);
          c_snap[idx].push_back(got[8*b +: 8]);
        end
        if (kv.exists("cmp_with")) begin
          int ref_i;
          ref_i = kv["cmp_with"][31:0];
          if (c_snap[ref_i].size() != c_snap[idx].size()) sb_error("CHK_DIFF_C: size mismatch");
          else for (int i = 0; i < c_snap[idx].size(); i++)
            if (c_snap[idx][i] !== c_snap[ref_i][i]) begin
              sb_error($sformatf("CHK_DIFF_C: byte %0d differs from job %0d", i, ref_i));
              break;
            end
        end

        // Mandatory per-job observation counts
        if ((kv["vgu_en"] || kv["cnn_int8"]) && exp_col.size() > 0 && col_idx != exp_col.size())
          sb_error($sformatf("CHK_COL_COUNT (PK-T-01): observed %0d collector words, expected %0d",
                             col_idx, exp_col.size()));
        if (kv["pk_en"]) begin
          if (buf_idx != exp_buf.size())
            sb_error($sformatf("CHK_BUF_COUNT (PK-B-02): observed %0d buffer writes, expected %0d",
                               buf_idx, exp_buf.size()));
          if (emit_cnt != kv["hp"][31:0])
            sb_error($sformatf("CHK_EMIT_COUNT (PK-B-04): emitted %0d rows, expected %0d",
                               emit_cnt, kv["hp"]));
          if (cmd_idx != exp_cmd.size())
            sb_error($sformatf("CHK_CMD_COUNT (PK-F-01): observed %0d commands, expected %0d",
                               cmd_idx, exp_cmd.size()));
          if (emit_rd_idx != exp_emit_rd.size())
            sb_error($sformatf("CHK_EMIT_RD_COUNT (PK-B-04): observed %0d emission reads, expected %0d",
                               emit_rd_idx, exp_emit_rd.size()));
        end

        csr_wr(R_IRQ_ST, 32'h3);
        if (coeff_tested)
          expect_rd(X_BIAS, orig_bias0, "CHK_BUSY_COEFF_PROTECT");
        if (restaged) begin
          expect_rd(X_PK_GEOM, restage_g & 32'h0003_FFFF, "CHK_RESTAGE_PK_GEOM_HELD");
          expect_rd(X_CTRL,    restage_c,                  "CHK_RESTAGE_CTRL_HELD");
        end
      end
    end

    if (kv.exists("idle_recover") && kv["idle_recover"]) begin
      // A completed job may leave held data. No owner can reset it before RECOVER.
      expect_rd(R_STATUS, ST_IDLE, "CHK_IDLE_RECOVER_PRECONDITION");
      csr_wr(ISO_CTRL, 32'h1);
      t0 = cyc;
      do csr_rd(ISO_STAT, st); while (!st[1] && (cyc - t0) < 20000);
      if (!st[1]) sb_error("CHK_IDLE_RECOVER_ISOLATION");
      csr_wr(ISO_CTRL, 32'h2);
      t0 = cyc;
      do csr_rd(ISO_STAT, st); while (!st[2] && (cyc - t0) < 20000);
      if (!st[2]) sb_error("CHK_IDLE_RECOVER_ACK");
      if (bind_checks && obs_pk_geometry_empty !== 1'b1)
        sb_error("CHK_RECOVERY_CAPTURED_GEOMETRY");
      csr_wr(ISO_CTRL, 32'h4);
    end

    foreach (guard_q[i]) begin
      if (rd_mem(guard_q[i]) !== 64'h5A5A_5A5A_5A5A_5A5A) begin
        sb_error($sformatf("CHK_GUARD: guard word 0x%08x overwritten (got 0x%016x)",
                           guard_q[i], rd_mem(guard_q[i])));
        break;
      end
    end
    ctx_reject = 0;
    abort_guard = 0;

    // Runtime event bins credited STRICTLY from observed runtime events!
    if (job_err == 0 && isolated_endpoint && action_step_cnt == 65536 &&
        act_cnt == 65536 && act_idx == 65536)
      $display("C3_ENDPOINT_OK env_max_actions_65536 observed=65536 idx=65536 count=65536");
    if (job_err == 0 && sweep_overlap) begin
      if (!sb_coincident) sb_error("CHK_DIRECT_OVERLAP_MISSING");
      else $display("C3_PP_WITNESS last_swept_stall=%0d", last_overlap_stall);
    end
    if (job_err == 0 && !fault_recovery_mode && !isolated_endpoint) begin
      if (kv["prove_start_clear"]) cov_job["pk_sts_clear_on_start"]++;
      if (ev_abort && ev_abort_phase == 3 && aw_cnt > 0 && ctx_row_bytes > 512)
        cov_job["abort_multicmd"]++;
      if (sb_pass_a) cov_job["pp_read_a_pass"]++;
      if (sb_pass_b) cov_job["pp_read_b_pass"]++;
      if (sb_coincident) cov_job["pp_coincident"]++;
      foreach (jcov[i]) begin
        string bn;
        bit allow;
        bn = jcov[i];
        allow = 1'b1;
        if      (bn == "soft_reset_abort")          allow = ev_abort;
        else if (bn == "abort_phase_collect")       allow = ev_abort && (ev_abort_phase == 2'd2);
        else if (bn == "abort_phase_emit")          allow = ev_abort && (ev_abort_phase == 2'd3);
        else if (bn == "abort_bus_mid_rmw")         allow = ev_iso   && ev_bus_cond && (kv["abort_bus_cond"] == 1);
        else if (bn == "abort_bus_aw_stall")        allow = ev_abort && ev_bus_cond && (kv["abort_bus_cond"] == 2);
        else if (bn == "abort_bus_w_stall")         allow = ev_abort && ev_bus_cond && (kv["abort_bus_cond"] == 3);
        else if (bn == "abort_bus_b_wait")          allow = ev_abort && ev_bus_cond && (kv["abort_bus_cond"] == 4);
        else if (bn == "iso_abort")                 allow = ev_iso;
        else if (bn == "mid_job_restage")           allow = ev_restage;
        else if (bn == "restage_phase_collect")     allow = ev_restage && (ev_restage_geom_phase == 2'd2);
        else if (bn == "restage_phase_emit")        allow = ev_restage && (ev_restage_geom_phase == 2'd3);
        else if (bn == "retained_staging_consumed") allow = ev_retained;
        else if (bn == "bresp_error")               allow = ev_bresp_err;
        else if (bn == "delayed_final_b")           allow = ev_delayed_b;
        else if (bn == "peak_slots_1")              allow = ev_peak_slots_1 && !ev_peak_slots_2;
        else if (bn == "peak_slots_2")              allow = ev_peak_slots_2;
        if (allow) begin
          if (cov_job.exists(bn)) cov_job[bn]++; else cov_job[bn] = 1;
        end
      end
    end else if (job_err != 0) job_fail++;
    $display("[job %0d %s] %s (%0d errors, act=%0d/%0d, aw=%0d, cmd=%0d/%0d, C=%0d/%0d B, guards=%0d)",
             idx, d, job_err ? "FAIL" : "PASS", job_err, action_step_cnt, kv["exp_actions"],
             aw_cnt, cmd_idx, exp_cmd.size(), c_wr_bytes, kv["exp_c_bytes"], guard_q.size());
  endtask

  // ---------------------------------------------------------------- campaign driver
  initial begin
    string vec, name, only_job, req [$];
    int fd, idx, unexercised, cov_hit, omitted_jobs, omitted_bins;
    bit separate_endpoint, fault_recovery;
    fault_recovery = $test$plusargs("FAULT_RECOVERY");
    fault_recovery_mode = fault_recovery;
    isolated_endpoint = $test$plusargs("ISOLATED_ENDPOINT");
    bind_checks = $test$plusargs("REQUIRE_COV") || $test$plusargs("CHECK_BIND") || fault_recovery;
    void'($value$plusargs("SEED=%d", seed));
    void'($value$plusargs("BP=%d", bp));
    void'($value$plusargs("MAXJOBS=%d", maxjobs));
    void'($value$plusargs("ONLY_JOB=%s", only_job));
    if (!$value$plusargs("VEC=%s", vec)) $fatal(1, "+VEC=<campaign dir> required");
    separate_endpoint = $test$plusargs("SEPARATE_MAX_ACTIONS");
    if (isolated_endpoint && (only_job != "env_max_actions_65536" || fault_recovery || separate_endpoint))
      $fatal(1, "ISOLATED_ENDPOINT requires only the exact full endpoint case");
    if (separate_endpoint && (!$test$plusargs("REQUIRE_COV") || maxjobs != 0 || only_job != ""))
      $fatal(1, "Separate endpoint mode requires an otherwise unfiltered coverage campaign");

    rs_ar = 32'h9E37_79B9 ^ seed;
    rs_r  = 32'h85EB_CA6B ^ (seed << 3);
    rs_aw = 32'hC2B2_AE35 ^ (seed << 7);
    rs_w  = 32'h27D4_EB2F ^ (seed << 11);
    rs_b  = 32'h1656_67B1 ^ (seed << 13);
    rs_l  = 32'hD3A2_646C ^ (seed << 17);

    $display("C3 TB: VEC=%s SEED=%0d BP=%0d", vec, seed, bp);
    $fflush();
    repeat (20) @(negedge clk);
    rstn = 1;
    repeat (20) @(posedge clk);

    csr_checks();

    fd = open_r({vec, "/campaign.txt"});
    idx = 0;
    omitted_jobs = 0;
    while ($fscanf(fd, "%s\n", name) == 1) begin
      if (maxjobs != 0 && idx >= maxjobs) break;
      if (separate_endpoint && name == "env_max_actions_65536") omitted_jobs++;
      else if (only_job == "" || name == only_job) begin
        if (fault_recovery) begin
          if (only_job != "env_min_2x8_n8_relu")
            $fatal(1, "FAULT_RECOVERY requires ONLY_JOB=env_min_2x8_n8_relu");
          fault_case = 1;
          run_job({vec, "/", name}, idx);
          fault_case = 0;
        end
        run_job({vec, "/", name}, idx);
      end
      idx++;
    end
    $fclose(fd);
    if (separate_endpoint && omitted_jobs != 1) $fatal(1, "Expected one separate endpoint job");
    if (only_job != "" && jobs_run != (fault_recovery ? 2 : 1)) $fatal(1, "expected one frozen case named %s", only_job);

    unexercised = 0;
    $display("C3_POOL_DIRTY reset=%0d recovery=%0d start=%0d",
             u_props.pool_dirty_reset, u_props.pool_dirty_recovery, u_props.pool_dirty_start);
    if ($test$plusargs("REQUIRE_COV") &&
        (u_props.pool_dirty_reset == 0 || u_props.pool_dirty_recovery == 0 ||
         u_props.pool_dirty_start == 0))
      sb_error("CHK_POOL_DIRTY_EVIDENCE");
    for (int i = 0; i < u_props.NP; i++) begin
      $display("SVA %-24s ante=%0d fail=%0d", u_props.names[i], u_props.ante_cnt[i], u_props.fail_cnt[i]);
      if (u_props.required(i, bp != 0) && u_props.ante_cnt[i] == 0) unexercised++;
    end
    foreach (cov_dyn[k]) $display("COV %-26s %0d", k, cov_dyn[k]);

    cov_hit = 0;
    omitted_bins = 0;
    fd = open_r({vec, "/required_bins.txt"});
    while ($fscanf(fd, "%s\n", name) == 1) begin
      if (!PING_PONG && name inside {"pp_read_a_pass", "pp_read_b_pass", "pp_coincident"}) begin
        if (cov_job.exists(name)) sb_error("CHK_SINGLE_BANK_OVERLAP");
      end else if (separate_endpoint && name == "max_actions_65536") omitted_bins++;
      else begin
        req.push_back(name);
        if (cov_job.exists(name)) begin
          cov_hit++;
          $display("C3_BIN %s", name);
        end
        else $display("COV_MISS %s", name);
      end
    end
    $fclose(fd);
    if (separate_endpoint && omitted_bins != 1) $fatal(1, "Expected one separate endpoint bin");
    if (separate_endpoint) $display("C3_ENDPOINT_SEPARATE env_max_actions_65536");

    foreach (sb_errors_by_type[category])
      $display("SB_COUNT %s %0d", category, sb_errors_by_type[category]);
    $display("SVA_TOTAL=%0d SVA_FAILS=%0d SVA_UNEXERCISED=%0d", u_props.NP, u_props.fails, unexercised);
    if (sb_err == 0 && job_fail == 0 && u_props.fails == 0 &&
        (!$test$plusargs("REQUIRE_COV") || (cov_hit == req.size() && unexercised == 0)))
      $display("C3_RESULT PASS jobs=%0d job_fail=%0d sb_err=%0d sva_fail=%0d sva_unexercised=%0d cov=%0d/%0d seed=%0d bp=%0d",
               jobs_run, job_fail, sb_err, u_props.fails, unexercised, cov_hit, req.size(), seed, bp);
    else
      $display("C3_RESULT FAIL jobs=%0d job_fail=%0d sb_err=%0d sva_fail=%0d sva_unexercised=%0d cov=%0d/%0d seed=%0d bp=%0d",
               jobs_run, job_fail, sb_err, u_props.fails, unexercised, cov_hit, req.size(), seed, bp);
    $finish;
  end
endmodule
