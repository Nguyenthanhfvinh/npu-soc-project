// B3 independent testbench for the direct 3x3 window generator (Phase B3, part 1).
// Expected values come only from oracle/wg_oracle.py vectors (SPEC.md, golden.reference_span,
// direct convolution). Nothing here reads or mirrors B2 RTL; the DUT is reached through the
// SPEC-level port list of module wg_dut (stub/wg_dut_stub.sv for compiling, the Part 2 adapter
// for evidence).
//
// Plusargs: +VEC=<campaign dir> +SEED=<n> +BP=<0|1> +REQUIRE_COV +MAXJOBS=<n>
// Negative stub replay can select one frozen descriptor with +ONLY_JOB=<name>.
// Result line: "B3_RESULT PASS|FAIL jobs=.. job_fail=.. sb_err=.. sva_fail=.. sva_unexercised=..
//               cov=hit/required"
`timescale 1ns/1ps
module wg_tb_top;
`ifdef WG_SINGLE_BANK
  localparam bit PP = 1'b0;
`else
  localparam bit PP = 1'b1;
`endif
  // ---------------------------------------------------------------- register map (ABI 1.0 + ZED1)
  localparam logic [15:0] R_CONTROL = 16'h0004, R_STATUS = 16'h0008, R_IRQ_EN = 16'h000C,
                          R_IRQ_ST = 16'h0010, R_ERR = 16'h0014, R_REJECT = 16'h0018,
                          R_A_LO = 16'h0020, R_A_HI = 16'h0024, R_B_LO = 16'h0028, R_B_HI = 16'h002C,
                          R_C_LO = 16'h0030, R_C_HI = 16'h0034, R_M = 16'h0038, R_N = 16'h003C,
                          R_K = 16'h0040, R_ACT_IDX = 16'h0044, R_ACT_CNT = 16'h0048;
  localparam logic [15:0] X_CTRL = 16'h2000, X_BIAS = 16'h2400, X_M0 = 16'h2480, X_SHIFT = 16'h2500,
                          X_GEOM = 16'h2600, X_CAP = 16'h2604, X_STS = 16'h2608;
  localparam int ST_BUSY = 1, ST_DONE = 2, ST_ERROR = 4, ST_IDLE = 16;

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
  logic        a_we, a_bank, a_ready, a_ready_bank, comp_start, comp_bank, comp_busy;
  logic [5:0]  a_addr;
  logic [63:0] a_data;

  wire obs_b_we, obs_b_bank, obs_epoch_clear, obs_epoch_dirty, obs_abort, obs_hold;
  wire obs_tme_owner, obs_row_offer, obs_row_pending, obs_gather_second, obs_collect;
  wire obs_buffer_drain, obs_validate, obs_job_start, obs_isolate, obs_pending_commit;
  wire [7:0] obs_row_write_mask;
  wire obs_row_publish;
  wire obs_priv_fire, obs_job_done, obs_rd_pending;
  wire [63:0] obs_priv_addr;
  wire [9:0] obs_priv_bytes;
  wire [31:0] obs_action_index, obs_drop_r, obs_drop_b;
  bit r_offer_clean = 0, r_extra = 0, b_extra = 0;
  wire malformed_b_offer = bvalid && b_extra;
  bit response_history_dirty = 0, response_recovered = 0;
  wire malformed_r_offer = rvalid && !r_offer_clean;
  wire r_legal = r_offer_clean && !response_history_dirty && !malformed_b_offer;
  wire b_legal = !response_history_dirty && !malformed_r_offer && !malformed_b_offer;
  int unsigned legal_r_offers = 0, legal_b_offers = 0;
  int unsigned dirty_r_stalls = 0, dirty_b_stalls = 0;
  bit check_recovery_successor = 0;

  // Taint both response channels from the first malformed offer until recovery.
  always @(posedge clk) begin
    if (!rstn || response_recovered) response_history_dirty <= 0;
    else if (malformed_r_offer || malformed_b_offer) response_history_dirty <= 1;
    if (rstn) begin
      if (rvalid && r_legal) legal_r_offers++;
      if (bvalid && b_legal) legal_b_offers++;
      if (rvalid && !rready && !r_legal) dirty_r_stalls++;
      if (bvalid && !bready && !b_legal) dirty_b_stalls++;
    end
  end
  wire [64:0] obs_a_end;
  wire [1:0] obs_b_valid;
  wire [31:0] obs_chunk;

  wg_dut #(.ENABLE_PINGPONG(PP)) dut (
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
    .obs_a_we(a_we), .obs_a_bank(a_bank), .obs_a_addr(a_addr), .obs_a_data(a_data),
    .obs_a_ready(a_ready), .obs_a_ready_bank(a_ready_bank),
    .obs_comp_start(comp_start), .obs_comp_bank(comp_bank), .obs_comp_busy(comp_busy),
    .obs_b_we(obs_b_we),
    .obs_b_bank(obs_b_bank),
    .obs_b_valid(obs_b_valid),
    .obs_chunk(obs_chunk),
    .obs_epoch_clear(obs_epoch_clear),
    .obs_epoch_dirty(obs_epoch_dirty),
    .obs_abort(obs_abort),
    .obs_hold(obs_hold),
    .obs_tme_owner(obs_tme_owner),
    .obs_row_offer(obs_row_offer),
    .obs_row_pending(obs_row_pending),
    .obs_priv_fire(obs_priv_fire), .obs_priv_addr(obs_priv_addr), .obs_priv_bytes(obs_priv_bytes),
    .obs_action_index(obs_action_index), .obs_job_done(obs_job_done), .obs_rd_pending(obs_rd_pending),
    .obs_drop_r(obs_drop_r), .obs_drop_b(obs_drop_b),
    .obs_gather_second(obs_gather_second),
    .obs_collect(obs_collect),
    .obs_buffer_drain(obs_buffer_drain),
    .obs_validate(obs_validate),
    .obs_a_end(obs_a_end),
    .obs_job_start(obs_job_start), .obs_isolate(obs_isolate),
    .obs_pending_commit(obs_pending_commit),
    .obs_row_write_mask(obs_row_write_mask), .obs_row_publish(obs_row_publish));

  // ---------------------------------------------------------------- job context
  logic        ctx_active = 0, ctx_reject = 0;
  logic [63:0] ctx_a_lo = 0, ctx_a_hi = 0, ctx_b_lo = 0, ctx_b_hi = 0, ctx_c_lo = 0, ctx_c_hi = 0;
  logic        csr_sample = 0;
  logic [31:0] csr_expected = 0, csr_observed = 0;

  wg_props #(.ENABLE_PINGPONG(PP)) u_props (
    .clk(clk), .rstn(rstn),
    .s_awvalid(s_awvalid), .s_awready(s_awready), .s_wvalid(s_wvalid), .s_wready(s_wready),
    .s_awaddr(s_awaddr), .s_araddr(s_araddr), .s_wdata(s_wdata), .s_wstrb(s_wstrb),
    .s_bvalid(s_bvalid), .s_bready(s_bready), .s_bresp(s_bresp), .s_arvalid(s_arvalid),
    .s_arready(s_arready), .s_rvalid(s_rvalid), .s_rready(s_rready), .s_rdata(s_rdata), .s_rresp(s_rresp),
    .awid(awid), .arid(arid), .awaddr(awaddr), .araddr(araddr), .awlen(awlen), .arlen(arlen),
    .awsize(awsize), .arsize(arsize), .awprot(awprot), .arprot(arprot), .awburst(awburst),
    .arburst(arburst), .awlock(awlock), .arlock(arlock), .awcache(awcache), .arcache(arcache),
    .awqos(awqos), .arqos(arqos), .awvalid(awvalid), .awready(awready), .wdata(wdata), .wstrb(wstrb),
    .wlast(wlast), .wvalid(wvalid), .wready(wready), .bvalid(bvalid), .bready(bready),
    .arvalid(arvalid), .arready(arready), .rvalid(rvalid), .rready(rready), .rlast(rlast), .irq(irq),
    .r_legal(r_legal), .b_legal(b_legal), .abort_active(ctx_active && obs_abort),
    .bid(bid), .bresp(bresp), .rid(rid), .rdata(rdata), .rresp(rresp),
    .a_we(a_we), .a_bank(a_bank), .a_addr(a_addr), .a_data(a_data), .a_ready(a_ready),
    .a_ready_bank(a_ready_bank), .comp_start(comp_start), .comp_bank(comp_bank), .comp_busy(comp_busy),
    .ctx_active(ctx_active), .ctx_reject(ctx_reject),
    .tme_owner(obs_tme_owner), .epoch_clear(obs_epoch_clear), .ctx_a_lo(ctx_a_lo), .ctx_a_hi(ctx_a_hi),
    .ctx_b_lo(ctx_b_lo), .ctx_b_hi(ctx_b_hi), .ctx_c_lo(ctx_c_lo), .ctx_c_hi(ctx_c_hi),
    .csr_sample(csr_sample), .csr_expected(csr_expected), .csr_observed(csr_observed));

  // ---------------------------------------------------------------- run state
  int unsigned seed = 1, bp = 0, sb_err = 0, job_err = 0, job_fail = 0, jobs_run = 0, maxjobs = 0;
  int unsigned cyc = 0;
  always @(posedge clk) cyc <= cyc + 1;

  task automatic sb_error(input string what);
    sb_err++; job_err++;
    if (sb_err <= 200) $display("[%0t] SB_ERR %s", $time, what);
  endtask

  // independent xorshift streams, one per backpressure source
  function automatic logic [31:0] xs(input logic [31:0] s);
    logic [31:0] x; x = s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return x;
  endfunction
  logic [31:0] rs_ar = 1, rs_r = 2, rs_aw = 3, rs_w = 4, rs_b = 5, rs_l = 6;

  // ---------------------------------------------------------------- DDR model (byte address -> word)
  logic [63:0] mem [longint unsigned];
  longint unsigned guard_q [$];
  function automatic logic [63:0] rd_mem(input longint unsigned a);
    if (mem.exists(a)) return mem[a];
    return 64'hDEAD_BEEF_0BAD_F00D;
  endfunction

  // job expectations and observations
  logic [31:0] exp_tag  [$];
  logic [63:0] exp_word [$];
  int unsigned src_exp  [longint unsigned];
  int unsigned src_seen [longint unsigned];
  int unsigned a_idx = 0, a_extra = 0, legacy_a_words = 0;
  longint unsigned b_bytes = 0, leg_a_bytes = 0, src_bytes = 0, c_wr_bytes = 0, last_src_ar = 0;
  int unsigned ar_cnt = 0, aw_cnt = 0, comp_cnt = 0, rd_out = 0, rd_out_max = 0;
  bit          job_wg = 0, sb_on = 0, after_abort = 0;
  logic [63:0] j_a_base = 0, j_a_span = 0, j_b_base = 0, j_b_span = 0, j_c_base = 0, j_c_span = 0;

  // ---------------------------------------------------------------- AXI4 slave: read side
  typedef struct packed { logic [1:0] id; logic [31:0] addr; logic [7:0] len; } ar_t;
  ar_t rq [$];
  int unsigned rbeat = 0;
  int unsigned fault_mode = 0, reset_phase = 0;
  string r5_control = "";
  longint unsigned kv [string];
  bit isolate_probe = 0;
  int unsigned abort_pending_hits = 0;
  int unsigned r_tme_hits = 0, b_tme_hits = 0, r_iso_hits = 0;
  int unsigned legal_credit_hits [6];
  always @(posedge clk) if (rstn) begin
    if (obs_abort && obs_pending_commit) abort_pending_hits++;
    if (rvalid && r_legal && obs_tme_owner) r_tme_hits++;
    if (bvalid && b_legal && obs_tme_owner) b_tme_hits++;
    if (rvalid && r_legal && obs_isolate) r_iso_hits++;
    if (rd_out <= 4) legal_credit_hits[rd_out]++;
  end
  localparam logic [31:0] TME_SRC = 32'h10C0_0000, TME_DST = 32'h10C1_0000;
  localparam int TME_BYTES = 4096;
  int unsigned tm_wait_cycles = 0;
  always @(posedge clk) if (rstn && ctx_active && obs_tme_owner && obs_row_offer)
    tm_wait_cycles++;
  bit r_injected = 0, b_injected = 0;
  always @(posedge clk) begin
    if (!rstn) begin
      r_injected <= 0;
      r_offer_clean <= 0; r_extra <= 0;
      arready <= 0; rvalid <= 0; rlast <= 0; rq.delete(); rbeat = 0; rd_out = 0;
    end else begin
      if (fault_mode == 0) r_injected <= 0;
      rs_ar <= xs(rs_ar); rs_r <= xs(rs_r);
      if (arvalid && arready) begin
        rq.push_back('{id: arid, addr: araddr, len: arlen});
        rd_out++; if (rd_out > rd_out_max) rd_out_max = rd_out;
      end
      if (rvalid && rready) begin
        if (!r_extra && rlast && !(fault_mode == 6 && rbeat < rq[0].len)) begin
          void'(rq.pop_front()); rbeat = 0; rd_out--;
        end
        else if (!r_extra) rbeat++;
        rvalid <= 1'b0;
      end
      if (fault_mode == 7 && ctx_active && !r_injected && !rvalid) begin
        rvalid <= 1; r_offer_clean <= 0; r_extra <= 1; r_injected <= 1;
        rid <= 0; rdata <= 0; rresp <= 0; rlast <= 1;
      end else if ((!rvalid || rready) && rq.size() > 0 && (!isolate_probe || obs_isolate) &&
          (bp == 0 || rs_r[2:0] != 3'd0)) begin
        // The queue supplies ordered legal responses unless this burst is deliberately malformed.
        r_offer_clean <= (rbeat <= rq[0].len);
        r_extra <= 0;
        rvalid <= 1'b1;
        rid    <= rq[0].id;
        rdata  <= rd_mem({32'd0, rq[0].addr} + 8*rbeat);
        rlast  <= (rbeat >= rq[0].len);
        rresp  <= 2'b00;
        if (!r_injected) begin
          case (fault_mode)
            1: begin rid <= 2'd1; r_injected <= 1; r_offer_clean <= 0; end
            2, 6: if (rq[0].len != 0) begin rlast <= 1; r_injected <= 1; r_offer_clean <= 0; end
            3: if (rbeat == rq[0].len) begin rlast <= 0; r_injected <= 1; r_offer_clean <= 0; end
            4: begin rresp <= 2'b10; r_injected <= 1; end
            default: begin end
          endcase
        end
      end
      arready <= (reset_phase != 1) && (rq.size() < 8) && (bp == 0 || rs_ar[1:0] != 2'd0);
    end
  end

  // read monitor: attribution of every accepted AR by physical address range
  always @(posedge clk) if (rstn && arvalid && arready) begin
    longint unsigned a, e;
    a = {32'd0, araddr}; e = a + 8*(arlen + 1);
    ar_cnt++;
    if (obs_tme_owner) begin
      if (a < TME_SRC || e > TME_SRC + TME_BYTES)
        sb_error("CHK_TME_READ_OWNER");
    end else if (ctx_reject) sb_error($sformatf("AR 0x%08x on a rejected START", araddr));
    else if (!ctx_active && !after_abort) sb_error($sformatf("AR 0x%08x outside a job", araddr));
    else if (job_wg && a >= j_a_base && e <= j_a_base + j_a_span) begin
      if (a + 8 < last_src_ar)
        sb_error($sformatf("CHK_ROW_ORDER source AR 0x%08x after 0x%08x", araddr, last_src_ar));
      last_src_ar = a;
      for (longint unsigned x = a; x < e; x += 8) begin
        if (src_seen.exists(x)) src_seen[x]++; else src_seen[x] = 1;
        src_bytes += 8;
      end
    end else if (!job_wg && a >= j_a_base && e <= j_a_base + j_a_span) leg_a_bytes += e - a;
    else if (a >= j_b_base && e <= j_b_base + j_b_span) b_bytes += e - a;
    else if (!after_abort) sb_error($sformatf("AR 0x%08x len %0d outside A/B spans", araddr, arlen));
  end

  // ---------------------------------------------------------------- AXI4 slave: write side
  ar_t wq [$];
  logic [1:0] bq [$];
  int unsigned wq_n = 0, wbeat = 0;
  int unsigned b_bad_offers = 0, b_final_wait = 0;
  bit r5_final_b = 0;
  assign wready = (wq_n > 0) && (bp == 0 || rs_w[1:0] != 2'd0);
  always @(posedge clk) begin
    if (!rstn) begin
      b_injected <= 0; b_extra <= 0; b_bad_offers <= 0; b_final_wait <= 0;
      awready <= 0; bvalid <= 0; wq.delete(); bq.delete(); wq_n = 0; wbeat = 0;
    end else begin
      if (fault_mode == 0) begin b_injected <= 0; b_bad_offers <= 0; end
      if (!ctx_active) b_final_wait <= 0;
      rs_aw <= xs(rs_aw); rs_w <= xs(rs_w); rs_b <= xs(rs_b);
      if (awvalid && awready) begin
        wq.push_back('{id: awid, addr: awaddr, len: awlen}); aw_cnt++;
        if (obs_tme_owner) begin
          if (awaddr < TME_DST || awaddr + 8*(awlen + 1) > TME_DST + TME_BYTES)
            sb_error("CHK_TME_WRITE_OWNER");
        end else if (ctx_reject) sb_error($sformatf("AW 0x%08x on a rejected START", awaddr));
        else if ({32'd0, awaddr} < j_c_base ||
                 {32'd0, awaddr} + 8*(awlen + 1) > j_c_base + j_c_span)
          sb_error($sformatf("AW 0x%08x len %0d outside the C span", awaddr, awlen));
      end
      if (wvalid && wready) begin
        longint unsigned wa;
        logic [63:0] old;
        wa = {32'd0, wq[0].addr} + 8*wbeat;
        old = rd_mem(wa);
        for (int b = 0; b < 8; b++) if (wstrb[b]) begin old[8*b +: 8] = wdata[8*b +: 8]; if (!obs_tme_owner) c_wr_bytes++; end
        mem[wa] = old;
        if (wlast != (wbeat == wq[0].len)) sb_error($sformatf("WLAST mismatch at beat %0d", wbeat));
        if (wlast || wbeat == wq[0].len) begin
          bq.push_back(wq[0].id); void'(wq.pop_front()); wbeat = 0;
        end else wbeat++;
      end
      if (r5_control == "b_stability" && b_extra && bvalid && !bready)
        bid <= bid ^ 1;
      if (bvalid && bready) begin
        bvalid <= 0;
        if (!b_extra) void'(bq.pop_front());
      end
      if ((!bvalid || bready) &&
          ((fault_mode == 8 && ctx_active && !b_injected) ||
           (fault_mode == 9 && (b_bad_offers == 1 ||
             (b_bad_offers == 0 && awvalid && awready))))) begin
        bvalid <= 1; b_extra <= 1; b_injected <= 1;
        bid <= 0; bresp <= 0; b_bad_offers <= b_bad_offers + 1;
      end else if ((!bvalid || bready) && bq.size() > 0 && r5_final_b &&
                   c_wr_bytes == kv["exp_c_bytes"] && b_final_wait < 20) begin
        b_final_wait <= b_final_wait + 1;
      end else if ((!bvalid || bready) && bq.size() > 0 && (bp == 0 || rs_b[1:0] != 2'd0)) begin
        b_extra <= 0;
        bvalid <= 1'b1; bid <= bq[0]; bresp <= 2'b00;
        if (fault_mode == 5 && !b_injected) begin
          bresp <= 2'b10;
          b_injected <= 1;
        end
      end
      awready <= (wq.size() < 4) && (bp == 0 || rs_aw[1:0] != 2'd0);
      wq_n = wq.size();
    end
  end

  // coverage: dynamic event counts and bins credited by clean jobs
  int unsigned cov_dyn [string];
  int unsigned cov_job [string];

  // ---------------------------------------------------------------- scratch-A scoreboard
  int unsigned stage_words = 0;
  logic [31:0] stage_tag = '1;
  always @(posedge clk) if (rstn && a_we) begin
    if (!sb_on) begin
      if (!after_abort) sb_error("scratch-A commit outside an active job");
      else sb_error("scratch-A commit after abort/soft reset (WG-R-01)");
    end else if (!job_wg) legacy_a_words++;
    else if (a_idx >= exp_tag.size()) begin a_extra++; sb_error("extra scratch-A commit"); end
    else begin
      logic [31:0] t;
      t = exp_tag[a_idx];
      if (a_addr != t[5:0])
        sb_error($sformatf("CHK_A_ADDR idx %0d mt=%0d nt=%0d q=%0d exp u=%0d got %0d",
                           a_idx, t[30:20], t[19:13], t[12:6], t[5:0], a_addr));
      if (a_data !== exp_word[a_idx])
        sb_error($sformatf("CHK_A_DATA mt=%0d nt=%0d q=%0d u=%0d exp %016x got %016x",
                           t[30:20], t[19:13], t[12:6], t[5:0], exp_word[a_idx], a_data));
      if (a_bank != (PP ? t[6] : 1'b0))
        sb_error($sformatf("CHK_BANK_PARITY mt=%0d q=%0d bank %0d", t[30:20], t[12:6], a_bank));
      if (t[31]) cov_dyn["dyn_straddle_commit"]++;
      a_idx++;
    end
  end

  // WG-A-03/04: score publication against accepted words and the descriptor K.
  // WG-R-02: after a job start or recovery acknowledgement, no epoch state is valid.
  int unsigned a_stage_words[2], b_stage_words[2];
  bit [1:0] a_published = 0, b_published = 0, b_valid_prev = 0;
  bit clear_pending = 0;
  int unsigned expected_k = 0, expected_row_bytes = 0;
  int unsigned row_bytes_written = 0;
  always @(posedge clk) begin
    if (!rstn || !ctx_active || !job_wg || obs_epoch_clear || obs_abort || obs_isolate)
      row_bytes_written = 0;
    else begin
      row_bytes_written += $countones(obs_row_write_mask);
      if (obs_row_publish) begin
        if (row_bytes_written != expected_row_bytes)
          sb_error($sformatf("CHK_ROW_PUBLISH_BYTES: got %0d expected %0d",
                            row_bytes_written, expected_row_bytes));
        row_bytes_written = 0;
      end
    end
  end
  bit trim_enabled = 0;
  bit check_a_end = 0;
  bit validated = 0;
  always @(posedge clk) begin
    if (!rstn || !ctx_active) validated = 0;
    if (rstn && ctx_active && job_wg) begin
      if (obs_validate) begin
        validated = 1;
        if (check_a_end && obs_a_end !== ({1'b0, j_a_base} + {1'b0, j_a_span} - 65'd1))
          sb_error("CHK_ROUNDED_A_END: validator omitted part of the rounded source span");
      end
      if (obs_job_start && (ctx_reject || !validated))
        sb_error("CHK_VALIDATE_BEFORE_DMA: job launched before successful validation");
    end
  end
  always @(posedge clk) begin
    if (clear_pending && obs_epoch_dirty)
      sb_error("CHK_EPOCH_CLEAR: old row, partial word or scratch readiness");
    clear_pending = !rstn || obs_epoch_clear;
    if (!rstn || !ctx_active || obs_epoch_clear || obs_abort) begin
      a_stage_words[0] = 0; a_stage_words[1] = 0;
      b_stage_words[0] = 0; b_stage_words[1] = 0;
      a_published = 0; b_published = 0;
    end else if (job_wg) begin
      int unsigned remaining, vk;
      remaining = expected_k - 64*obs_chunk;
      vk = remaining > 64 ? 64 : remaining;
      if (a_we) a_stage_words[a_bank]++;
      if (obs_b_we) b_stage_words[obs_b_bank]++;
      if (a_ready) begin
        if (a_stage_words[a_ready_bank] != vk)
          sb_error($sformatf("CHK_A_READY_VK: bank %0d committed %0d of %0d words",
                            a_ready_bank, a_stage_words[a_ready_bank], vk));
        a_published[a_ready_bank] = 1;
      end
      for (int bank = 0; bank < 2; bank++) begin
        if (obs_b_valid[bank] && !b_valid_prev[bank]) begin
          if (b_stage_words[bank] != (trim_enabled ? vk : 64))
            sb_error("CHK_B_READY_VK: B published before the expected transfer completed");
          b_published[bank] = 1;
        end
      end
      if (comp_start) begin
        if (!a_published[comp_bank] || !b_published[comp_bank])
          sb_error("CHK_LAUNCH_READY: operands not published for the compute bank");
        a_published[comp_bank] = 0; b_published[comp_bank] = 0;
        a_stage_words[comp_bank] = 0; b_stage_words[comp_bank] = 0;
      end
    end
    b_valid_prev = obs_b_valid;
  end

  // ---------------------------------------------------------------- dynamic coverage
  always @(posedge clk) if (rstn) begin
    if (arvalid && !arready) cov_dyn["dyn_ar_stall"]++;
    if (awvalid && !awready) cov_dyn["dyn_aw_stall"]++;
    if (wvalid && !wready)   cov_dyn["dyn_w_stall"]++;
    if (rvalid && !rready)   cov_dyn["dyn_r_backpressure_by_dut"]++;
    if (!rvalid && rq.size() > 0) cov_dyn["dyn_r_gap"]++;
    if (bvalid && !bready)   cov_dyn["dyn_b_backpressure_by_dut"]++;
    if (arvalid && arready && arlen == 0)  cov_dyn["dyn_arlen_1"]++;
    if (arvalid && arready && arlen == 15) cov_dyn["dyn_arlen_16"]++;
    if (arvalid && arready && (({20'd0, araddr[11:0]} + 8*(arlen + 1)) == 4096)) cov_dyn["dyn_ar_ends_at_4k"]++;
    if (rd_out >= 2) cov_dyn["dyn_rd_outstanding_ge2"]++;
    if (rd_out >= 4) cov_dyn["dyn_rd_outstanding_4"]++;
    if (a_we && comp_busy)   cov_dyn["dyn_gen_during_compute"]++;
    if (comp_start)          comp_cnt++;
  end

  // ---------------------------------------------------------------- AXI4-Lite master BFM
  task automatic lite_wait();
    if (bp) begin
      rs_l = xs(rs_l);
      repeat (rs_l[1:0]) @(posedge clk);
    end
  endtask
  task automatic csr_wr_s(input logic [15:0] a, input logic [31:0] d, input logic [3:0] st,
                          output logic [1:0] resp);
    bit aw_done, w_done;
    int unsigned deadline;
    lite_wait();
    @(negedge clk);
    s_awaddr = a; s_wdata = d; s_wstrb = st; s_awvalid = 1; s_wvalid = 1;
    aw_done = 0; w_done = 0;
    deadline = cyc + 4096;
    while (!(aw_done && w_done)) begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR AW/W timeout at %04x", a);
      aw_done |= s_awvalid && s_awready;
      w_done |= s_wvalid && s_wready;
      @(negedge clk);
      s_awvalid = !aw_done;
      s_wvalid = !w_done;
    end
    lite_wait();
    @(negedge clk);
    s_bready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR B timeout at %04x", a);
    end while (!s_bvalid);
    resp = s_bresp;
    @(negedge clk);
    s_bready = 0;
  endtask
  task automatic csr_wr(input logic [15:0] a, input logic [31:0] d);
    logic [1:0] r;
    csr_wr_s(a, d, 4'hF, r);
    if (r != 2'b00) sb_error($sformatf("CSR write 0x%04x got resp %0d", a, r));
  endtask
  task automatic csr_rd_s(input logic [15:0] a, output logic [31:0] d, output logic [1:0] resp);
    int unsigned deadline;
    lite_wait();
    @(negedge clk);
    s_araddr = a; s_arvalid = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR AR timeout at %04x", a);
    end while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    lite_wait();
    @(negedge clk);
    s_rready = 1;
    deadline = cyc + 4096;
    do begin
      @(posedge clk);
      if (cyc >= deadline) $fatal(1, "CSR R timeout at %04x", a);
    end while (!s_rvalid);
    d = s_rdata; resp = s_rresp;
    @(negedge clk);
    s_rready = 0;
  endtask
  task automatic csr_rd(input logic [15:0] a, output logic [31:0] d);
    logic [1:0] r;
    csr_rd_s(a, d, r);
    if (r != 2'b00) sb_error($sformatf("CSR read 0x%04x got resp %0d", a, r));
  endtask
  task automatic expect_rd(input logic [15:0] a, input logic [31:0] e, input string chk);
    logic [31:0] d;
    csr_rd(a, d);
    if (d !== e) sb_error($sformatf("%s: 0x%04x read 0x%08x expected 0x%08x", chk, a, d, e));
    csr_expected = e;
    csr_observed = d;
    csr_sample = 1;
    @(negedge clk);
    csr_sample = 0;
  endtask

  // A3.2.2 and B1.1: hold each response, and offer the next request during that hold.
  task automatic lite_stalls();
    @(negedge clk);
    s_araddr = X_CAP;
    s_arvalid = 1;
    do @(posedge clk); while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    do @(posedge clk); while (!s_rvalid);
    @(negedge clk);
    s_araddr = X_STS;
    s_arvalid = 1;
    repeat (2) @(negedge clk);
    s_rready = 1;
    @(posedge clk);
    if (!s_rvalid || s_rresp != 0 || s_rdata != 1) sb_error("CHK_LITE_STALL first read");
    do @(posedge clk); while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    do @(posedge clk); while (!s_rvalid);
    if (s_rresp != 0 || s_rdata != 0) sb_error("CHK_LITE_STALL second read");
    @(negedge clk);
    s_rready = 0;

    for (int request = 0; request < 2; request++) begin
      bit aw_done, w_done;
      s_awaddr = X_GEOM;
      s_wdata = 32'(request);
      s_wstrb = 4'hf;
      s_awvalid = 1;
      s_wvalid = 1;
      if (request == 1) begin
        repeat (2) @(negedge clk);
        s_bready = 1;
        @(posedge clk);
        if (!s_bvalid || s_bresp != 0) sb_error("CHK_LITE_STALL first write");
      end
      aw_done = 0;
      w_done = 0;
      do begin
        @(posedge clk);
        aw_done |= s_awvalid && s_awready;
        w_done |= s_wvalid && s_wready;
        @(negedge clk);
        s_bready = 0;
        s_awvalid = !aw_done;
        s_wvalid = !w_done;
      end while (!aw_done || !w_done);
      do @(posedge clk); while (!s_bvalid);
      @(negedge clk);
    end
    s_bready = 1;
    @(posedge clk);
    if (!s_bvalid || s_bresp != 0) sb_error("CHK_LITE_STALL second write");
    @(negedge clk);
    s_bready = 0;
    expect_rd(X_GEOM, 32'h1, "CHK_LITE_STALL scratch register");
    csr_wr(X_GEOM, 32'h0);
  endtask

  // ---------------------------------------------------------------- CSR checks (WG-I-01, WG-C-01)
  task automatic csr_checks();
    logic [1:0] r;
    logic [31:0] d;
    job_err = 0;
    expect_rd(X_CTRL, 32'h0, "CHK_CSR_RESET_CTRL");
    expect_rd(X_GEOM, 32'h0, "CHK_CSR_RESET_GEOM");
    expect_rd(X_CAP,  32'h1, "CHK_CSR_RESET_CAP");
    expect_rd(X_STS,  32'h0, "CHK_CSR_RESET_STS");
    csr_wr(X_GEOM, 32'hFFFF_FFFF);
    expect_rd(X_GEOM, 32'h01FF_FFFF, "CHK_CSR_RSVD_GEOM");
    csr_wr_s(X_CAP, 32'h0, 4'hF, r);
    expect_rd(X_CAP, 32'h1, "CHK_CSR_RO_CAP");
    csr_wr_s(X_STS, 32'h3, 4'hF, r);
    expect_rd(X_STS, 32'h0, "CHK_CSR_RO_STS");
    csr_wr(X_GEOM, 32'h0034_5678);
    csr_wr_s(X_GEOM, 32'h0000_0000, 4'h3, r);
    if (r == 2'b00) sb_error("CHK_CSR_PARTIAL_RESP: partial write to wg_geom answered OKAY");
    expect_rd(X_GEOM, 32'h0034_5678, "CHK_CSR_PARTIAL_NOEFFECT");
    csr_wr_s(X_CTRL, 32'h0000_0080, 4'h1, r);
    expect_rd(X_CTRL, 32'h0, "CHK_CSR_PARTIAL_CTRL");
    csr_wr_s(16'h260C, 32'hFFFF_FFFF, 4'hF, r);
    csr_wr_s(16'h25FC, 32'hFFFF_FFFF, 4'hF, r);
    expect_rd(X_GEOM, 32'h0034_5678, "CHK_CSR_DECODE_GEOM");
    expect_rd(X_CAP, 32'h1, "CHK_CSR_DECODE_CAP");
    expect_rd(X_STS, 32'h0, "CHK_CSR_DECODE_STS");
    // idle probe of the enable bit with existing options preserved (WG-I-01, WG-S-01)
    csr_wr(X_CTRL, 32'h0000_008C);
    expect_rd(X_CTRL, 32'h0000_008C, "CHK_CSR_PROBE_SET");
    csr_wr(X_CTRL, 32'h0000_000C);
    expect_rd(X_CTRL, 32'h0000_000C, "CHK_CSR_PROBE_RESTORE");
    csr_wr(X_CTRL, 32'h0000_0002);
    expect_rd(X_CTRL, 32'h0000_0000, "CHK_CSR_PERF_CLEAR_WO");
    csr_wr(X_GEOM, 32'h0);
    if (job_err == 0) cov_job["csr_checks_pass"]++;
    else job_fail++;
    $display("[CSR checks] %s (%0d errors)", job_err ? "FAIL" : "PASS", job_err);
  endtask

  // ---------------------------------------------------------------- vector loading
  string           jcov [$];
  logic [31:0]     vgu_b [32], vgu_m [32], vgu_s [32];
  longint unsigned c_addr [$];
  logic [63:0]     c_val [$];
  logic [7:0]      c_msk [$];
  logic [7:0]      c_snap [int][$];     // C bytes per job index for differential checks

  function automatic int open_r(input string p);
    int fd;
    fd = $fopen(p, "r");
    if (fd == 0) $fatal(1, "cannot open %s", p);
    return fd;
  endfunction

  task automatic load_job(input string d);
    int fd, n;
    string line, key;
    longint unsigned v, v2, v3, v4;
    logic [63:0] w;
    kv.delete(); jcov.delete();
    fd = open_r({d, "/job.txt"});
    while (!$feof(fd)) begin
      line = "";
      n = $fgets(line, fd);
      if (n <= 1) continue;
      if (line.substr(0, 3) == "cov ") begin
        jcov.push_back(line.substr(4, line.len() - 2));
        continue;
      end
      if (line.substr(0, 8) == "vgu_coef ") begin
        n = $sscanf(line, "vgu_coef %h %h %h %h", v, v2, v3, v4);
        vgu_b[v] = v2; vgu_m[v] = v3; vgu_s[v] = v4;
        continue;
      end
      n = $sscanf(line, "%s %h", key, v);
      if (n == 2) kv[key] = v;
    end
    $fclose(fd);
    fd = open_r({d, "/ddr.txt"});
    while ($fscanf(fd, "%h %h\n", v, w) == 2) begin
      mem[v] = w;
      if (w == 64'h5A5A_5A5A_5A5A_5A5A) guard_q.push_back(v);
    end
    $fclose(fd);
    exp_tag.delete(); exp_word.delete();
    fd = open_r({d, "/exp_a.txt"});
    begin
      logic [31:0] t;
      while ($fscanf(fd, "%h %h\n", t, w) == 2) begin exp_tag.push_back(t); exp_word.push_back(w); end
    end
    $fclose(fd);
    src_exp.delete(); src_seen.delete();
    fd = open_r({d, "/exp_src.txt"});
    while ($fscanf(fd, "%h\n", v) == 1)
      if (src_exp.exists(v)) src_exp[v]++; else src_exp[v] = 1;
    $fclose(fd);
    c_addr.delete(); c_val.delete(); c_msk.delete();
    fd = open_r({d, "/exp_c.txt"});
    begin
      logic [7:0] m;
      while ($fscanf(fd, "%h %h %h\n", v, w, m) == 3) begin c_addr.push_back(v); c_val.push_back(w); c_msk.push_back(m); end
    end
    $fclose(fd);
    if (exp_tag.size() != kv["exp_awords"]) $fatal(1, "vector inconsistency in %s", d);
  endtask

  // WG-R-01: use externally observable handshakes and bound stage qualifiers.
  function automatic bit reset_witness(input int phase);
    case (phase)
      1: return obs_row_offer && !arready;
      2: return obs_row_pending && rvalid && rready && rbeat > 0 && !rlast;
      3: return obs_row_pending && rvalid && rready && rlast;
      4: return obs_gather_second;
      5: return comp_busy && !comp_bank;
      6: return comp_busy && comp_bank;
      7: return obs_collect;
      8: return bvalid && bq.size() == 1 && c_wr_bytes == kv["exp_c_bytes"];
      9: return obs_buffer_drain;
      default: return 0;
    endcase
  endfunction

  task automatic fault_disposition();
    logic [31:0] st, ec, irqs, iso;
    bit malformed;
    malformed = fault_mode <= 3 || fault_mode == 6 || fault_mode == 9;
    if (!(r_injected || b_injected)) sb_error("CHK_FAULT_NOT_INJECTED");
    csr_rd(R_STATUS, st);
    csr_rd(R_ERR, ec);
    csr_rd(R_IRQ_ST, irqs);
    if (irqs[0]) sb_error("CHK_FAULT_NO_DONE");
    if (fault_mode == 2) begin
      if (st != 9 || !obs_hold || ec != 5 || !irqs[1] || aw_cnt != 0 || c_wr_bytes != 0)
        sb_error($sformatf("CHK_TRUNCATED_SAFE_HOLD st=%0d error=%0d irq=%0d", st, ec, irqs));
      csr_wr(R_CONTROL, 2);
      csr_wr(16'h1000, 1);
      repeat (8) begin
        expect_rd(R_STATUS, 9, "CHK_TRUNCATED_STABLE_HOLD");
        expect_rd(R_ERR, 5, "CHK_TRUNCATED_ERROR_LATCH");
      end
      expect_rd(R_IRQ_ST, 2, "CHK_TRUNCATED_ERROR_IRQ");
      if (aw_cnt != 0 || c_wr_bytes != 0 || !obs_hold) sb_error("CHK_TRUNCATED_QUIET_HOLD");
      $display("B3_TRUNCATED_HARD_RESET");
      @(negedge clk);
      rstn = 0;
      repeat (4) @(negedge clk);
      rstn = 1;
      expect_rd(R_STATUS, ST_IDLE, "CHK_TRUNCATED_RESET_IDLE");
    end else if (malformed) begin
      if (st != 9 || !obs_hold)
        sb_error($sformatf("CHK_PROTOCOL_HOLD: status=%0d hold=%b error=%0d", st, obs_hold, ec));
      csr_wr(R_CONTROL, 32'd2);
      expect_rd(R_STATUS, 32'd9, "CHK_HOLD_BLOCKS_SOFT_RESET");
      csr_wr(16'h1000, 32'd1);
      for (int poll = 0; poll < 32; poll++) begin
        csr_rd(16'h1004, iso);
        if (iso[1]) break;
      end
      if (!iso[1]) sb_error("CHK_HOLD_ISOLATION_ACK");
      csr_wr(16'h1000, 32'd2);
      csr_rd(16'h1004, iso);
      if (!iso[2]) sb_error("CHK_HOLD_RECOVER_ACK");
      csr_wr(16'h1000, 32'd4);
      expect_rd(R_STATUS, ST_IDLE, "CHK_HOLD_RECOVER_IDLE");
      csr_rd(R_STATUS, st);
      if (st == ST_IDLE && iso[2] && !obs_isolate && rd_out == 0 &&
          wq.size() == 0 && bq.size() == 0 && !rvalid && !bvalid) begin
        @(negedge clk);
        response_recovered = 1;
        @(negedge clk);
        response_recovered = 0;
      end else begin
        sb_error("CHK_RESPONSE_HISTORY_RECOVERY");
        // Contain a failed recovery before starting the next independent case.
        $display("B3_FAULT_RECOVERY_FALLBACK hard_reset");
        @(negedge clk);
        rstn = 0;
        repeat (4) @(negedge clk);
        rstn = 1;
      end
    end else begin
      if (st != ST_ERROR || !irqs[1] || ec != (fault_mode == 4 ? 5 : 6))
        sb_error($sformatf("CHK_RESPONSE_ERROR: status=%0d error=%0d irq=%0d", st, ec, irqs));
      csr_wr(R_IRQ_ST, 32'h3);
      csr_wr(R_CONTROL, 32'd2);
      expect_rd(R_STATUS, ST_IDLE, "CHK_ERROR_RECOVER_IDLE");
    end
  endtask

  // WG-F-02: an independently scored TME copy competes with WG for the same AXI port.
  task automatic stage_tme();
    for (int i = 0; i < TME_BYTES; i += 8) begin
      mem[TME_SRC + i] = 64'h1234_5A9B_6CCF_E18D ^ 64'(i);
      mem[TME_DST + i] = '0;
    end
    csr_wr(16'h2120, TME_SRC); csr_wr(16'h2124, TME_BYTES);
    csr_wr(16'h2150, TME_DST); csr_wr(16'h2154, TME_BYTES);
    for (int dim = 0; dim < 4; dim++) begin
      csr_wr(16'h2128 + 16'(8*dim), 1);
      csr_wr(16'h212C + 16'(8*dim), 0);
      csr_wr(16'h2158 + 16'(8*dim), 1);
      csr_wr(16'h215C + 16'(8*dim), 0);
    end
    tm_wait_cycles = 0;
  endtask

  task automatic check_tme();
    logic [31:0] st;
    for (int poll = 0; poll < 4096; poll++) begin
      csr_rd(16'h2108, st);
      if (!st[0]) break;
    end
    if (st[15:0] != 16'h0002 || tm_wait_cycles == 0)
      sb_error($sformatf("CHK_TME_OVERLAP status=%h WG wait=%0d", st, tm_wait_cycles));
    for (int i = 0; i < TME_BYTES; i += 8)
      if (rd_mem(TME_DST+i) !== rd_mem(TME_SRC+i)) sb_error("CHK_TME_COPY");
    $display("B3_TME_WAIT %0d", tm_wait_cycles);
    csr_wr(16'h2108, 2);
  endtask

  bit r5_measure = 0, r5_trace = 0;
  int unsigned r5_row, r5_rows, r5_row_bytes, r5_start, r5_total, r5_rd, r5_overlap;
  int unsigned r5_prior_index;
  longint unsigned r5_next;
  bit r5_live, r5_prior_private, r5_final_seen;

  always @(posedge clk) begin : p_r5_observe
    longint unsigned row_end, address;
    if (!rstn || !ctx_active) begin
      r5_live = 0; r5_prior_private = 0; r5_final_seen = 0;
    end else begin
      if (r5_trace) begin
        if (arvalid && arready)
          $display("R5_HP0 AR %0d %08h %0d", cyc, araddr, arlen);
        if (awvalid && awready)
          $display("R5_HP0 AW %0d %08h %0d", cyc, awaddr, awlen);
        if (wvalid && wready)
          $display("R5_HP0 W %0d %016h %02h %0d", cyc, wdata, wstrb, wlast);
      end
      if (r5_measure) begin
        if (obs_job_start) begin
          r5_live = 1; r5_start = cyc;
          r5_rd = 0; r5_overlap = 0;
          r5_row = 0; r5_next = j_a_base;
        end else if (r5_live) begin
          if (obs_rd_pending) begin
            r5_rd++;
            if (comp_busy) r5_overlap++;
          end
          if (obs_job_done) begin
            r5_total = cyc - r5_start;
            r5_live = 0;
          end
        end
        if (obs_priv_fire) begin
          row_end = (j_a_base + (r5_row + 1) * r5_row_bytes + 7) & ~64'd7;
          address = obs_priv_addr + (r5_control == "row" ? 8 : 0);
          if (r5_row >= r5_rows || address != r5_next || obs_priv_bytes == 0 ||
              obs_priv_bytes > 512 || obs_priv_bytes[2:0] != 0 ||
              address + obs_priv_bytes > row_end)
            sb_error("CHK_R5_PRIVATE_ROW");
          r5_next += longint'(obs_priv_bytes);
          if (r5_next == row_end) begin
            r5_row++;
            r5_next = (j_a_base + r5_row * r5_row_bytes) & ~64'd7;
          end
        end
        if (r5_prior_private && obs_row_pending &&
            (obs_action_index != r5_prior_index + (r5_control == "action_index" ? 1 : 0)))
          sb_error("CHK_R5_PRIVATE_INDEX");
        r5_prior_private = obs_row_pending;
        r5_prior_index = obs_action_index;
      end
      if (r5_final_b) begin
        if ((obs_job_done || (r5_control == "final_b" && b_final_wait == 1)) &&
            !r5_final_seen && !(bvalid && bready && !b_extra &&
              b_final_wait >= 20 && bresp == 0))
          sb_error("CHK_R5_DONE_BEFORE_B");
        if (bvalid && bready && !b_extra && b_final_wait >= 20 && bresp == 0)
          r5_final_seen = 1;
      end
    end
  end

  // ---------------------------------------------------------------- one job
  task automatic run_job(input string d, input int idx);
    logic [31:0] st, ec, rs, act_idx, act_cnt, irqs, rd;
    logic [31:0] ctrl, geom;
    int unsigned tmo, t0, prior_abort_hits, prior_legal_r, prior_legal_b, prior_dirty_stalls;
    bit reject, aborted, restaged, recovery_control, discarded_response;
    int unsigned prior_drop_r, prior_drop_b, prior_dirty_b;
    discarded_response = 0;
    prior_drop_r = obs_drop_r;
    prior_drop_b = obs_drop_b;
    prior_dirty_b = dirty_b_stalls;
    recovery_control = check_recovery_successor;
    check_recovery_successor = 0;
    prior_legal_r = legal_r_offers;
    prior_legal_b = legal_b_offers;
    prior_dirty_stalls = dirty_r_stalls;
    load_job(d);
    job_err = 0; jobs_run++;
    prior_abort_hits = abort_pending_hits;
    reject = kv["exp_err"] != 0;
    r5_final_b = kv.exists("r5_final_b");
    r5_measure = kv.exists("r5_measure");
    r5_rows = int'(kv["h"]);
    r5_row_bytes = int'(kv["w"] * kv["cin"]);
    fault_mode = kv.exists("fault_mode") ? int'(kv["fault_mode"]) : 0;
    reset_phase = kv.exists("reset_phase") ? int'(kv["reset_phase"]) : 0;
    isolate_probe = kv.exists("isolate_probe");
    job_wg = kv["wg_en"];
    expected_k = kv["k"];
    expected_row_bytes = kv["w"] * kv["cin"];
    trim_enabled = kv["trim_k"] != 0;
    check_a_end = kv["exp_err"] != 1 && kv["a_span"] != 0;
    j_a_base = kv["a_base"]; j_a_span = kv["a_span"]; j_b_base = kv["b_base"]; j_b_span = kv["b_span"];
    j_c_base = kv["c_base"]; j_c_span = kv["c_span"];
    a_idx = 0; a_extra = 0; legacy_a_words = 0; b_bytes = 0; leg_a_bytes = 0; src_bytes = 0;
    c_wr_bytes = 0; last_src_ar = 0; ar_cnt = 0; aw_cnt = 0; comp_cnt = 0; after_abort = 0;
    ctrl = (kv["wg_en"] << 7) | (kv["vgu_relu"] << 6) | (kv["vgu_en"] << 5) | (kv["cnn_int8"] << 4) |
           (kv["dma_pipe"] << 3) | (kv["trim_k"] << 2) | kv["a_bcast"];
    geom = kv["stage_geom"];
    // program (WG-S-02 order: staging, options, readback, START)
    csr_wr(R_IRQ_ST, 32'h3);
    csr_wr(R_IRQ_EN, 32'h3);
    if (kv["vgu_en"]) for (int c = 0; c < 32; c++) begin
      csr_wr(X_BIAS + 16'(4*c), c < kv["n"] ? vgu_b[c] : 32'h0);
      csr_wr(X_M0 + 16'(4*c), c < kv["n"] ? vgu_m[c] : 32'h4000_0000);
      csr_wr(X_SHIFT + 16'(4*c), c < kv["n"] ? vgu_s[c] : 32'd31);
    end
    csr_wr(X_GEOM, geom);
    csr_wr(X_CTRL, ctrl);
    csr_wr(R_A_LO, j_a_base[31:0]); csr_wr(R_A_HI, j_a_base[63:32]);
    csr_wr(R_B_LO, j_b_base[31:0]); csr_wr(R_B_HI, j_b_base[63:32]);
    csr_wr(R_C_LO, j_c_base[31:0]); csr_wr(R_C_HI, j_c_base[63:32]);
    csr_wr(R_M, kv["m"]); csr_wr(R_N, kv["n"]); csr_wr(R_K, kv["k"]);
    expect_rd(X_GEOM, geom, "CHK_STAGE_READBACK_GEOM");
    expect_rd(X_CTRL, ctrl, "CHK_STAGE_READBACK_CTRL");
    ctx_a_lo = kv["a_base"]; ctx_a_hi = kv["a_base"] + kv["a_span"] - 1;
    ctx_b_lo = kv["b_base"]; ctx_b_hi = kv["b_base"] + kv["b_span"] - 1;
    ctx_c_lo = kv["c_base"]; ctx_c_hi = kv["c_base"] + kv["c_span"] - 1;
    if (kv.exists("tme_overlap")) stage_tme();
    ctx_reject = reject; ctx_active = 1; sb_on = 1;
    csr_wr(R_CONTROL, 32'h1);                                  // START
    if (kv.exists("tme_overlap")) csr_wr(16'h2104, 1);
    tmo = 200000 + 20*(kv["exp_awords"] + kv["exp_b_bytes"]/8 + kv["exp_c_bytes"]/8 +
                       kv["exp_a_legacy_bytes"]/8 + kv["exp_src_bytes"]/8);
    t0 = cyc; aborted = 0; restaged = 0;
    while (!irq && (fault_mode == 0 || !obs_hold) && (cyc - t0) < tmo) begin
      @(negedge clk);
      if (kv.exists("r5_action_probe") && !reject && ar_cnt > 0) begin
        csr_rd(R_ACT_CNT, rd);
        if (rd != kv["exp_actions"] + (r5_control == "action_limit" ? 1 : 0))
          sb_error("CHK_R5_ACTION_LIMIT");
        $display("R5_ACTION_ACCEPT actions=%0d", rd);
        csr_wr(R_CONTROL, 32'h2);
        aborted = 1; sb_on = 0; after_abort = 1;
        break;
      end
      if (!aborted && reset_witness(reset_phase)) begin
        $display("B3_RESET_PHASE %0d cycle=%0d", reset_phase, cyc);
        aborted = 1;
        rstn = 0;
        sb_on = 0;
        repeat (4) @(negedge clk);
        rstn = 1;
        reset_phase = 0;
        break;
      end
      @(posedge clk);
      if (isolate_probe && ar_cnt != 0) break;
      if (!aborted && kv["abort_after"] != 0 && a_idx >= kv["abort_after"]) begin
        aborted = 1;
        if (kv.exists("abort_delay")) repeat (kv["abort_delay"]) @(posedge clk);
        csr_wr(R_CONTROL, 32'h2);                              // soft reset mid-job (WG-R-01)
        sb_on = 0; after_abort = 1;
        break;
      end
      if (!restaged && kv["restage_after"] != 0 && a_idx >= kv["restage_after"]) begin
        logic [1:0] r;
        restaged = 1;
        csr_wr_s(X_GEOM, 32'h0001_0101, 4'hF, r);           // invalid geometry staged mid-job
        csr_wr_s(R_CONTROL, 32'h1, 4'hF, r);                // busy START (WG-I-02)
        csr_rd(R_REJECT, rd);
        if (rd == 0) sb_error("CHK_BUSY_START_REJECT: REJECT_STATUS stayed 0 after a busy START");
      end
    end
    if (fault_mode == 7 || fault_mode == 8) begin
      // The boundary must discard an uncredited response without accepting it as job data.
      if (fault_mode == 7 && (obs_drop_r - prior_drop_r != (r5_control == "unsolicited_r" ? 0 : 1) || !r_injected))
        sb_error("CHK_UNSOLICITED_R_DISCARD");
      if (fault_mode == 8 && (obs_drop_b - prior_drop_b != (r5_control == "unsolicited_b" ? 0 : 1) || !b_injected))
        sb_error("CHK_UNSOLICITED_B_DISCARD");
      $display("R5_UNSOLICITED r_drop=%0d b_drop=%0d hold=%b",
               obs_drop_r - prior_drop_r, obs_drop_b - prior_drop_b, obs_hold);
      fault_mode = 0;
      discarded_response = 1;
    end
    if (isolate_probe) begin
      if (ar_cnt == 0) sb_error("CHK_ISOLATE_NO_OUTSTANDING_READ");
      csr_wr(16'h1000, 32'd1);
      for (int poll = 0; poll < 64; poll++) begin
        csr_rd(16'h1004, rd);
        if (rd[1]) break;
      end
      if (!rd[1]) sb_error("CHK_ISOLATE_READ_NOT_DRAINED");
      csr_wr(16'h1000, 32'd2);
      csr_rd(16'h1004, rd);
      if (!rd[2]) sb_error("CHK_ISOLATE_RECOVER_ACK");
      csr_wr(16'h1000, 32'd4);
      expect_rd(R_STATUS, ST_IDLE, "CHK_ISOLATE_IDLE");
      csr_rd(R_IRQ_ST, irqs);
      if (irqs[0]) sb_error("CHK_ISOLATE_DONE");
      csr_wr(R_IRQ_ST, 3);
      isolate_probe = 0;
      sb_on = 0; ctx_active = 0;
    end else if (fault_mode != 0) begin
      if (fault_mode <= 3 || fault_mode == 6 || fault_mode == 9) begin
        if (!response_history_dirty) sb_error("CHK_MALFORMED_HISTORY_NOT_LATCHED");
        check_recovery_successor = 1;
      end
      fault_disposition();
      if (fault_mode == 9) begin
        if (dirty_b_stalls == prior_dirty_b) sb_error("CHK_DIRTY_B_STALL_UNEXERCISED");
        $display("R5_DIRTY_B_STALL %0d", dirty_b_stalls - prior_dirty_b);
      end
      if (fault_mode == 1 && dirty_r_stalls == prior_dirty_stalls)
        sb_error("CHK_DIRTY_R_STALL_UNEXERCISED");
      if (check_recovery_successor)
        $display("B3_DIRTY_RESPONSE %s r_stalls=%0d", d, dirty_r_stalls - prior_dirty_stalls);
      ctx_active = 0;
      sb_on = 0;
      fault_mode = 0;
      repeat (4) @(posedge clk);
    end else if (reset_phase != 0 && !aborted) begin
      sb_error("CHK_RESET_PHASE_UNREACHED");
      reset_phase = 0;
      ctx_active = 0;
      sb_on = 0;
    end else if (aborted) begin
      // WG-R-01: drain, no DONE, quiescent IDLE, then no further commits or requests
      t0 = cyc;
      do begin csr_rd(R_STATUS, st); end while (st != ST_IDLE && (cyc - t0) < 20000);
      if (st != ST_IDLE) sb_error($sformatf("CHK_ABORT_IDLE: STATUS 0x%0x after soft reset", st));
      repeat (50) @(posedge clk);
      if (rd_out != 0 || wq.size() != 0 || bq.size() != 0 || bvalid)
        sb_error("CHK_ABORT_DRAIN: AXI transactions outstanding after soft reset");
      csr_rd(R_IRQ_ST, irqs);
      if (irqs[0]) sb_error("CHK_ABORT_NO_DONE: DONE interrupt after soft reset");
      expect_rd(X_STS, 32'h0, "CHK_ABORT_STS_CLEAR");
      ctx_active = 0;
      repeat (200) @(posedge clk);                            // any late commit/AR is an error
      after_abort = 0;
      csr_wr(R_IRQ_ST, 32'h3);
    end else begin
      if (!irq) sb_error($sformatf("CHK_TIMEOUT: no interrupt within %0d cycles", tmo));
      csr_rd(R_STATUS, st); csr_rd(R_ERR, ec); csr_rd(X_STS, rs); csr_rd(R_IRQ_ST, irqs);
      csr_rd(R_ACT_IDX, act_idx); csr_rd(R_ACT_CNT, act_cnt);
      if (r5_measure) begin
        expect_rd(16'h2008, r5_total, "CHK_R5_LAST_TOTAL");
        expect_rd(16'h2010, r5_rd + (r5_control == "perf" ? 1 : 0), "CHK_R5_LAST_RD");
        expect_rd(16'h2018, r5_overlap, "CHK_R5_LAST_OVERLAP");
        if (r5_live || r5_row != r5_rows || r5_rd == 0)
          sb_error("CHK_R5_PRIVATE_OR_PERF_UNEXERCISED");
        $display("R5_PERF total=%0d rd=%0d overlap=%0d rows=%0d",
                 r5_total, r5_rd, r5_overlap, r5_row);
      end
      if (r5_final_b && (!r5_final_seen || b_final_wait < 20))
        sb_error("CHK_R5_FINAL_B_UNEXERCISED");
      repeat (20) @(posedge clk);
      ctx_active = 0; sb_on = 0;
      if (reject) begin
        if (kv.exists("r5_action_probe"))
          $display("R5_ACTION_REJECT error=%0d reason=%0d", ec, rs);
        if ((r5_control == "coefficient" && kv.exists("r5_bad_coef")) ||
            (r5_control == "span" && kv.exists("r5_span"))) kv["exp_err"] = 0;
        if (st != ST_ERROR) sb_error($sformatf("CHK_REJECT_STATUS: STATUS %0d expected ERROR", st));
        if (ec != kv["exp_err"]) sb_error($sformatf("CHK_ERROR_CODE: got %0d expected %0d", ec, kv["exp_err"]));
        if (rs != kv["exp_reason"]) sb_error($sformatf("CHK_WG_REASON: got %0d expected %0d", rs, kv["exp_reason"]));
        if (!irqs[1] || irqs[0]) sb_error($sformatf("CHK_REJECT_IRQ: IRQ_STATUS 0x%0x", irqs));
        if (ar_cnt || aw_cnt || a_idx || comp_cnt || legacy_a_words)
          sb_error($sformatf("CHK_REJECT_QUIET: ar=%0d aw=%0d commits=%0d launches=%0d", ar_cnt, aw_cnt, a_idx + legacy_a_words, comp_cnt));
        // recovery as the shipping driver: W1C, reject ack, soft reset
        csr_wr(R_IRQ_ST, 32'h3); csr_wr(R_REJECT, 32'h1); csr_wr(R_CONTROL, 32'h2);
        t0 = cyc;
        do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 5000);
        if (st != ST_IDLE) sb_error("CHK_RECOVER_IDLE");
        expect_rd(X_STS, 32'h0, "CHK_RECOVER_STS_CLEAR");
      end else begin
        if (st != ST_DONE) sb_error($sformatf("CHK_DONE_STATUS: STATUS %0d (ERROR_CODE %0d reason %0d)", st, ec, rs));
        if (ec != 0) sb_error($sformatf("CHK_DONE_ERRCODE: %0d", ec));
        if (rs != 0) sb_error($sformatf("CHK_DONE_REASON: %0d", rs));
        if (!irqs[0] || irqs[1]) sb_error($sformatf("CHK_DONE_IRQ: IRQ_STATUS 0x%0x", irqs));
        if (act_cnt != kv["exp_actions"] || act_idx != kv["exp_actions"])
          sb_error($sformatf("CHK_ACTIONS (WG-C-03): index %0d count %0d expected %0d",
                             act_idx, act_cnt, kv["exp_actions"]));
        if (job_wg) begin
          if (a_idx != exp_tag.size()) sb_error($sformatf("CHK_A_COUNT: %0d commits, expected %0d", a_idx, exp_tag.size()));
          foreach (src_exp[x])
            if (!src_seen.exists(x) || src_seen[x] != src_exp[x])
              sb_error($sformatf("CHK_SRC_BEATS (WG-F-01): beat 0x%0x read %0d times, expected %0d",
                                 x, src_seen.exists(x) ? src_seen[x] : 0, src_exp[x]));
          foreach (src_seen[x]) if (!src_exp.exists(x))
            sb_error($sformatf("CHK_SRC_BEATS: unexpected source beat 0x%0x", x));
          if (leg_a_bytes != 0) sb_error("CHK_NO_PACKED_A: legacy A span read in a WG job");
        end else if (leg_a_bytes != kv["exp_a_legacy_bytes"])
          sb_error($sformatf("CHK_LEGACY_A_BYTES: %0d expected %0d", leg_a_bytes, kv["exp_a_legacy_bytes"]));
        if (b_bytes != kv["exp_b_bytes"])
          sb_error($sformatf("CHK_B_BYTES (WG-C-02 trim): %0d expected %0d", b_bytes, kv["exp_b_bytes"]));
        if (kv["vgu_en"] == 0 && kv["cnn_int8"] == 0 && c_wr_bytes != kv["exp_c_bytes"])
          sb_error($sformatf("CHK_C_BYTES: %0d strobed bytes, expected %0d", c_wr_bytes, kv["exp_c_bytes"]));
        foreach (c_addr[i]) begin
          logic [63:0] got;
          got = rd_mem(c_addr[i]);
          for (int b = 0; b < 8; b++)
            if (c_msk[i][b] && got[8*b +: 8] !== c_val[i][8*b +: 8]) begin
              sb_error($sformatf("CHK_C_DATA at 0x%0x byte %0d exp %02x got %02x", c_addr[i], b,
                                 c_val[i][8*b +: 8], got[8*b +: 8]));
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
          ref_i = kv["cmp_with"];
          if (c_snap[ref_i].size() != c_snap[idx].size()) sb_error("CHK_DIFF_C size");
          else for (int i = 0; i < c_snap[idx].size(); i++) if (c_snap[idx][i] !== c_snap[ref_i][i]) begin
            sb_error($sformatf("CHK_DIFF_C (WG-C-02): byte %0d differs from job %0d", i, ref_i));
            break;
          end
        end
        csr_wr(R_IRQ_ST, 32'h3);
        if (restaged) expect_rd(X_GEOM, 32'h0001_0101, "CHK_RESTAGE_HELD_FOR_NEXT_START");
      end
    end
    if (discarded_response) begin
      csr_wr(R_CONTROL, 32'h2);
      expect_rd(R_STATUS, ST_IDLE, "CHK_UNSOLICITED_RESET_IDLE");
      @(negedge clk); response_recovered = 1;
      @(negedge clk); response_recovered = 0;
      check_recovery_successor = 1;
    end
    if (recovery_control) begin
      if (response_history_dirty || legal_r_offers == prior_legal_r ||
          legal_b_offers == prior_legal_b) sb_error("CHK_RECOVERED_RESPONSE_CLASS");
      $display("B3_RECOVERED_RESPONSE %s r=%0d b=%0d", d,
               legal_r_offers - prior_legal_r, legal_b_offers - prior_legal_b);
    end
    if (kv.exists("tme_overlap")) check_tme();
    foreach (guard_q[i]) if (rd_mem(guard_q[i]) !== 64'h5A5A_5A5A_5A5A_5A5A)
      sb_error($sformatf("CHK_GUARD: guard word 0x%0x overwritten", guard_q[i]));
    guard_q.delete();
    ctx_reject = 0;
    if (job_err == 0) foreach (jcov[i]) begin
      if (cov_job.exists(jcov[i])) cov_job[jcov[i]]++; else cov_job[jcov[i]] = 1;
    end else job_fail++;
    if (kv["abort_after"] != 0)
      $display("B3_ABORT_PENDING %s hits=%0d", d, abort_pending_hits - prior_abort_hits);
    $display("[job %0d %s] %s (%0d errors, commits %0d/%0d, src %0d B, B %0d B, C %0d B)", idx, d,
             job_err ? "FAIL" : "PASS", job_err, a_idx, exp_tag.size(), src_bytes, b_bytes, c_wr_bytes);
  endtask

  // ---------------------------------------------------------------- campaign
  initial begin
    string vec, name, only_job, aux_vec, req [$];
    int fd, n, idx, unexercised, cov_hit;
    void'($value$plusargs("SEED=%d", seed));
    void'($value$plusargs("BP=%d", bp));
    void'($value$plusargs("MAXJOBS=%d", maxjobs));
    void'($value$plusargs("ONLY_JOB=%s", only_job));
    if (!$value$plusargs("VEC=%s", vec)) $fatal(1, "+VEC=<campaign dir> required");
    rs_ar = 32'h9E37_79B9 ^ seed; rs_r = 32'h85EB_CA6B ^ (seed << 3); rs_aw = 32'hC2B2_AE35 ^ (seed << 7);
    rs_w = 32'h27D4_EB2F ^ (seed << 11); rs_b = 32'h1656_67B1 ^ (seed << 13); rs_l = 32'hD3A2_646C ^ (seed << 17);
    $display("B3 TB: VEC=%s SEED=%0d BP=%0d PINGPONG=%0d", vec, seed, bp, PP);
    $fflush();
    repeat (20) @(negedge clk);
    rstn = 1;
    repeat (20) @(posedge clk);
    r5_trace = $test$plusargs("R5_TRACE");
    void'($value$plusargs("R5_CONTROL=%s", r5_control));
    if ($value$plusargs("READY_AUX=%s", aux_vec)) begin
      run_job({aux_vec, "/ready_tme"}, -2);
      run_job({aux_vec, "/ready_isolate"}, -1);
      $display("B3_READY_AUX jobs=%0d", jobs_run);
      if (r_tme_hits == 0 || b_tme_hits == 0 || r_iso_hits == 0)
        sb_error("CHK_READY_AUX_UNEXERCISED");
      jobs_run = 0;
      cov_job.delete();
      @(negedge clk);
      rstn = 0;
      repeat (4) @(negedge clk);
      rstn = 1;
    end
    csr_checks();
    if ($test$plusargs("REQUIRE_COV") || $test$plusargs("LITE_STALLS")) begin
      lite_stalls();
    end
    fd = open_r({vec, "/campaign.txt"});
    idx = 0;
    while ($fscanf(fd, "%s\n", name) == 1) begin
      if (maxjobs != 0 && idx >= maxjobs) break;
      if (only_job == "" || name == only_job) run_job({vec, "/", name}, idx);
      idx++;
    end
    $fclose(fd);
    if (only_job != "" && jobs_run != 1) $fatal(1, "expected one frozen case named %s", only_job);
    // Required antecedents depend on the bank configuration and backpressure mode.
    unexercised = 0;
    for (int i = 0; i < u_props.NP; i++) begin
      $display("SVA %-28s ante=%0d fail=%0d", u_props.names[i], u_props.ante_cnt[i], u_props.fail_cnt[i]);
      if (u_props.required(i, bp != 0) && u_props.ante_cnt[i] == 0) unexercised++;
    end
    $display("B3_READY_WITNESS tme_r=%0d tme_b=%0d iso_r=%0d abort_pending=%0d",
             r_tme_hits, b_tme_hits, r_iso_hits, abort_pending_hits);
    for (int credits = 0; credits <= 4; credits++)
      $display("B3_READ_CREDIT %0d cycles=%0d", credits, legal_credit_hits[credits]);
    foreach (cov_dyn[k]) $display("COV %-30s %0d", k, cov_dyn[k]);
    cov_hit = 0;
    fd = open_r({vec, "/required_bins.txt"});
    while ($fscanf(fd, "%s\n", name) == 1) begin
      req.push_back(name);
      if (cov_job.exists(name)) cov_hit++;
      else $display("COV_MISS %s", name);
    end
    $fclose(fd);
    $display("SVA_TOTAL=%0d SVA_FAILS=%0d SVA_UNEXERCISED=%0d", u_props.NP, u_props.fails, unexercised);
    if (sb_err == 0 && job_fail == 0 && u_props.fails == 0 &&
        (!$test$plusargs("REQUIRE_COV") || (cov_hit == req.size() && unexercised == 0)))
      $display("B3_RESULT PASS jobs=%0d job_fail=%0d sb_err=%0d sva_fail=%0d sva_unexercised=%0d cov=%0d/%0d seed=%0d bp=%0d pp=%0d",
               jobs_run, job_fail, sb_err, u_props.fails, unexercised, cov_hit, req.size(), seed, bp, PP);
    else
      $display("B3_RESULT FAIL jobs=%0d job_fail=%0d sb_err=%0d sva_fail=%0d sva_unexercised=%0d cov=%0d/%0d seed=%0d bp=%0d pp=%0d",
               jobs_run, job_fail, sb_err, u_props.fails, unexercised, cov_hit, req.size(), seed, bp, PP);
    $finish;
  end
endmodule
