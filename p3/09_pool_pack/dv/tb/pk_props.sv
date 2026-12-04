// C3 interface and datapath SVA properties for inline 2x2 max-pool & compact NHWC output (PK).
// Derived from p3/09_pool_pack/SPEC.md, VERIFICATION.md and ARM IHI 0022H (ID040120).
// Every assertion has a natural-language comment ("antecedent -> consequence"), an explicit
// antecedent cover property and an execution counter; any required assertion whose antecedent
// never fires is reported as UNEXERCISED by pk_tb_top.
//
// Partition (73 assertions total):
//   IDs  0..19 : AXI4-Lite slave protocol & ZED1 profile (20 assertions; ALL 20 required)
//   IDs 20..43 : AXI4 HP0 write channel protocol & PK write profile (24 assertions)
//   IDs 44..54 : AXI4 HP0 read channel protocol & profile (11 assertions)
//   IDs 55..72 : CSR/IRQ, PK command/action/row-ownership/scratch/readiness checks (18 assertions)
`define PK_P(ID, NAME, ANTE, CONS) \
  NAME: assert property (@(posedge clk) disable iff (!rstn) (ANTE) |-> (CONS)) \
    else begin note_fail(ID); $display("SVA_FAIL %s", `"NAME`"); end \
  NAME``_ante: cover property (@(posedge clk) disable iff (!rstn) (ANTE)); \
  always @(posedge clk) if (rstn && (ANTE)) ante_cnt[ID]++; \
  initial names[ID] = `"NAME`";

`define PK_PN(ID, NAME, ANTE, CONS) \
  NAME: assert property (@(posedge clk) disable iff (!rstn) (ANTE) |=> (CONS)) \
    else begin note_fail(ID); $display("SVA_FAIL %s", `"NAME`"); end \
  NAME``_ante: cover property (@(posedge clk) disable iff (!rstn) (ANTE)); \
  always @(posedge clk) if (rstn && (ANTE)) ante_cnt[ID]++; \
  initial names[ID] = `"NAME`";

`timescale 1ns/1ps
module pk_props (
  input logic        clk, rstn,
  // AXI4-Lite slave port of DUT
  input logic        s_awvalid, s_awready, s_wvalid, s_wready, s_bvalid, s_bready,
  input logic [15:0] s_awaddr, s_araddr,
  input logic [31:0] s_wdata,
  input logic [3:0]  s_wstrb,
  input logic [1:0]  s_bresp,
  input logic        s_arvalid, s_arready, s_rvalid, s_rready,
  input logic [31:0] s_rdata,
  input logic [1:0]  s_rresp,
  // AXI4 master port of DUT (HP0)
  input logic [1:0]  awid, arid,
  input logic [31:0] awaddr, araddr,
  input logic [7:0]  awlen, arlen,
  input logic [2:0]  awsize, arsize, awprot, arprot,
  input logic [1:0]  awburst, arburst,
  input logic        awlock, arlock,
  input logic [3:0]  awcache, arcache, awqos, arqos,
  input logic        awvalid, awready,
  input logic [63:0] wdata,
  input logic [7:0]  wstrb,
  input logic        wlast, wvalid, wready,
  input logic        bvalid, bready, arvalid, arready, rvalid, rready, rlast,
  input logic [1:0]  bid, bresp, rid, rresp,
  input logic [63:0] rdata,
  input logic        irq,
  // Observation ports (Part 2 adapter binds these to C2 RTL)
  input logic        obs_col_we,
  input logic [7:0]  obs_col_mt,
  input logic [2:0]  obs_col_nt,
  input logic [2:0]  obs_col_lane,
  input logic [63:0] obs_col_data,
  input logic        obs_buf_we,
  input logic        obs_buf_slot,
  input logic [7:0]  obs_buf_addr,
  input logic        obs_buf_odd,
  input logic [63:0] obs_buf_data,
  input logic        obs_buf_re,
  input logic        obs_buf_rslot,
  input logic [7:0]  obs_buf_raddr,
  input logic [63:0] obs_buf_rdata,
  input logic        obs_hold_valid,
  input logic        obs_tile_end,
  input logic        obs_emit_start,
  input logic        obs_emit_slot,
  input logic [2:0]  obs_emit_nt,
  input logic [10:0] obs_emit_tile,
  input logic        obs_cmd_valid,
  input logic [10:0] obs_cmd_tile,
  input logic [31:0] obs_cmd_addr,
  input logic [11:0] obs_cmd_bytes,
  input logic        obs_write_c_active,
  input logic        obs_write_c_silent,
  input logic        obs_scratch_we,
  input logic        obs_action_step,
  input logic [16:0] obs_action_idx,
  input logic [2:0]  obs_action_kind,
  input logic [10:0] obs_action_tile,
  input logic        obs_compute_launch, obs_collect_launch,
  input logic        obs_bg_launch, obs_bg_retire,
  input logic [10:0] obs_tile_idx,
  input logic [1:0]  obs_phase,
  input logic        obs_wr_pend,
  input logic        obs_done_pulse,
  // Job context from testbench
  input logic        ctx_active,
  input logic        ctx_reject,
  input logic        ctx_pk,
  input logic        ctx_after_abort,
  input logic        ctx_response_legal,
  input logic        staging_effect, staging_ext, staging_main,
  input logic        obs_bg_done, obs_fg_retire, obs_col_any_we,
  input logic        obs_reset_complete, obs_recovery_ack, obs_job_launch, obs_pool_empty,
  input logic [2:0]  ctx_nt,
  input logic [7:0]  ctx_q,
  input logic [11:0] ctx_row_bytes,
  input logic [63:0] ctx_a_lo, ctx_a_hi, ctx_b_lo, ctx_b_hi, ctx_c_lo, ctx_c_hi,
  input logic        csr_sample,
  input logic [31:0] csr_expected, csr_observed
);
  localparam int NP = 79;
  int unsigned fails = 0;
  int unsigned ante_cnt [NP];
  int unsigned fail_cnt [NP];
  string       names    [NP];
  initial for (int i = 0; i < NP; i++) begin ante_cnt[i] = 0; fail_cnt[i] = 0; end

  function automatic void note_fail(input int id);
    fails++; fail_cnt[id]++;
  endfunction

  function automatic bit required(input int id, input bit randomized);
    case (id)
      // HP0 master request backpressure stalls require randomized transport (+BP=1)
      20, 21, 44: return randomized;
      // P22 (P_B_STABLE) and P45 (P_R_STABLE) remain active whenever a stall occurs;
      // their legal-response antecedent exemption is lead-approved and backed by mandatory
      // always-on checks P71 (P_B_READY_ON_VALID) and P72 (P_R_READY_ON_VALID).
      22, 45: return 0;
      default: return 1;
    endcase
  endfunction

  // ---------------------------------------------------------------- auxiliary trackers
  int unsigned l_wr_aw = 0, l_wr_w = 0, l_wr_b = 0, l_rd_ar = 0, l_rd_r = 0;
  always @(posedge clk) if (!rstn) begin
    l_wr_aw <= 0; l_wr_w <= 0; l_wr_b <= 0; l_rd_ar <= 0; l_rd_r <= 0;
  end else begin
    l_wr_aw <= l_wr_aw + (s_awvalid && s_awready);
    l_wr_w  <= l_wr_w  + (s_wvalid  && s_wready);
    l_wr_b  <= l_wr_b  + (s_bvalid  && s_bready);
    l_rd_ar <= l_rd_ar + (s_arvalid && s_arready);
    l_rd_r  <= l_rd_r  + (s_rvalid  && s_rready);
  end

  logic [7:0]  aw_len_q [32];
  logic [1:0]  aw_id_q  [32];
  int unsigned aw_acc = 0, wlast_acc = 0, b_acc = 0, w_beat = 0;
  bit          pk_aw_seen = 0;
  logic [63:0] pk_next_aw_addr = 64'd0;
`ifdef C3_SINGLE_BANK
  localparam bit PING_PONG = 0;
`else
  localparam bit PING_PONG = 1;
`endif


  // Continuous multi-command row ownership tracker (H1):
  // stays high from obs_emit_start across ALL commands & inter-command gaps of a row
  // until all ctx_row_bytes have completed B responses.
  bit          row_emit_active_q = 1'b0;
  logic [10:0] row_emit_tile_q   = 11'd0;
  logic [11:0] row_bytes_rem_q   = 12'd0;

  always @(posedge clk) if (!rstn) begin
    aw_acc <= 0; wlast_acc <= 0; b_acc <= 0; w_beat <= 0;
    pk_aw_seen <= 0; pk_next_aw_addr <= 64'd0;
    row_emit_active_q <= 1'b0; row_emit_tile_q <= 11'd0; row_bytes_rem_q <= 12'd0;
  end else begin
    if (!ctx_active) begin
      pk_aw_seen <= 1'b0;
      pk_next_aw_addr <= ctx_c_lo;
      row_emit_active_q <= 1'b0;
      row_bytes_rem_q <= 12'd0;
    end else begin
      if (obs_emit_start && ctx_pk) begin
        row_emit_active_q <= 1'b1;
        row_emit_tile_q   <= obs_emit_tile;
        row_bytes_rem_q   <= ctx_row_bytes;
      end else if (bvalid && bready && row_emit_active_q && (b_acc < aw_acc)) begin
        logic [11:0] bbytes;
        bbytes = ({4'd0, aw_len_q[b_acc % 32]} + 12'd1) << 3;
        if (bbytes >= row_bytes_rem_q) begin
          row_bytes_rem_q <= 12'd0;
          row_emit_active_q <= 1'b0;
        end else begin
          row_bytes_rem_q <= row_bytes_rem_q - bbytes;
        end
      end
    end
    if (awvalid && awready) begin
      aw_len_q[aw_acc % 32] <= awlen;
      aw_id_q [aw_acc % 32] <= awid;
      aw_acc <= aw_acc + 1;
      if (ctx_active && !ctx_reject && ctx_pk) begin
        pk_aw_seen <= 1'b1;
        pk_next_aw_addr <= {32'd0, awaddr} + {53'd0, awlen, 3'd0} + 64'd8;
      end
    end
    if (wvalid && wready) begin
      if (wlast) begin wlast_acc <= wlast_acc + 1; w_beat <= 0; end
      else w_beat <= w_beat + 1;
    end
    if (bvalid && bready) b_acc <= b_acc + 1;
  end

  wire        w_len_known  = (wlast_acc < aw_acc);
  wire [7:0]  w_len_cur    = aw_len_q[wlast_acc % 32];
  wire        b_id_known   = (b_acc < aw_acc);
  wire [1:0]  b_id_cur     = aw_id_q[b_acc % 32];
  wire [10:0] col_tile_now = ({3'd0, obs_col_mt} * {8'd0, ctx_nt}) + {8'd0, obs_col_nt};

  // PK-F-02: tile-major actions, with at most one pending background COMPUTE.
  // Only the immediately following READ_A and READ_B may pass that COMPUTE.
  int unsigned next_action = 0, delayed_action = 0;
  bit delayed_valid = 0, background_live = 0, deferred = 0;
  int unsigned background_action = 0;
  int unsigned act_per_tile, act_chunk_span, act_actual_rem, bg_candidate;
  logic [2:0] act_actual_kind;
  logic [10:0] act_actual_tile;
  logic act_in_order, act_late_compute, act_read_a_pass, act_read_b_pass;
  logic act_event, act_ok, coincident;
  always_comb begin
    act_chunk_span = 3 * int'(ctx_q);
    act_per_tile = act_chunk_span + 2;
    act_actual_rem = int'(obs_action_idx) % act_per_tile;
    act_actual_tile = 11'(int'(obs_action_idx) / act_per_tile);
    act_actual_kind = 3'(act_actual_rem < act_chunk_span ? act_actual_rem % 3 :
                         3 + act_actual_rem - act_chunk_span);
    act_late_compute = delayed_valid && obs_bg_retire && int'(obs_action_idx) == delayed_action;
    act_in_order = !delayed_valid && int'(obs_action_idx) == next_action;
    act_read_a_pass = PING_PONG && background_live && !delayed_valid && !obs_bg_retire &&
                      int'(obs_action_idx) == next_action + 1 &&
                      act_actual_rem >= 3 && act_actual_rem < act_chunk_span &&
                      act_actual_rem % 3 == 0;
    act_read_b_pass = delayed_valid && !obs_bg_retire &&
                      int'(obs_action_idx) == delayed_action + 2 &&
                      int'(obs_action_idx) == next_action;
    // A serial READ_B may retire on the same edge that its COMPUTE launches.
    bg_candidate = next_action + int'(obs_action_step && act_in_order && act_actual_kind == 1);
    coincident = background_live && deferred && obs_bg_retire && obs_compute_launch &&
                 !obs_bg_done;
    // With a coincident older report, next_action already points to the new COMPUTE.
    act_event = obs_bg_done || obs_action_step || obs_compute_launch || obs_collect_launch || obs_bg_launch ||
                obs_bg_retire;
    act_ok = !$isunknown({obs_action_step, obs_compute_launch, obs_collect_launch,
                         obs_bg_launch, obs_bg_retire, obs_bg_done, obs_fg_retire}) &&
             (!obs_bg_launch || (PING_PONG && obs_compute_launch &&
                                 bg_candidate % act_per_tile < act_chunk_span &&
                                 bg_candidate % act_per_tile % 3 == 2)) &&
             (!background_live || (!obs_collect_launch && (!obs_compute_launch || coincident))) &&
             (!obs_bg_done || (background_live && !deferred && (obs_fg_retire ^ obs_bg_retire))) &&
             (!obs_fg_retire || (obs_action_step && !obs_bg_retire)) &&
             (!obs_bg_retire || (background_live && obs_action_step &&
                                 int'(obs_action_idx) == background_action && act_actual_kind == 2 &&
                                 (deferred || obs_bg_done))) &&
             (!(obs_action_step && background_live && int'(obs_action_idx) == background_action) ||
               obs_bg_retire) &&
             (!obs_action_step ||
              (obs_action_kind == act_actual_kind && obs_action_tile == act_actual_tile &&
               (act_in_order || act_late_compute || act_read_a_pass || act_read_b_pass)));
  end
  always @(posedge clk) begin
    if (!rstn || !ctx_active) begin
      next_action <= 0;
      delayed_action <= 0;
      delayed_valid <= 0;
      background_live <= 0;
      background_action <= 0;
      deferred <= 0;
    end else if (!ctx_reject && act_ok) begin
      if (obs_bg_retire) begin
        background_live <= 0;
        deferred <= 0;
      end
      if (obs_bg_launch) begin
        background_live <= 1;
        background_action <= bg_candidate;
        deferred <= 0;
      end
      if (obs_bg_done && obs_fg_retire) deferred <= 1;
      if (obs_action_step) begin
        if (act_late_compute) delayed_valid <= 0;
        else if (act_read_a_pass) begin
          delayed_action <= next_action;
          delayed_valid <= 1;
          next_action <= next_action + 2;
        end else next_action <= next_action + 1;
      end
    end
  end

  // Row-buffer two-slot per-word ownership tracker (PK-B-02, PK-B-04) + runtime peak-1/peak-2 observers
  logic [255:0] slot_even_wr [2];
  logic [255:0] slot_odd_wr  [2];
  logic [1:0]   slot_live = 2'b00;
  bit           slot_peak1_seen = 1'b0;
  bit           slot_peak2_seen = 1'b0;
  always @(posedge clk) if (!rstn || !ctx_active) begin
    slot_even_wr[0] <= 256'd0; slot_even_wr[1] <= 256'd0;
    slot_odd_wr[0]  <= 256'd0; slot_odd_wr[1]  <= 256'd0;
    slot_live <= 2'b00; slot_peak1_seen <= 1'b0; slot_peak2_seen <= 1'b0;
  end else begin
    logic [255:0] ne0, ne1, no0, no1;
    logic [1:0]   next_live;
    ne0 = slot_even_wr[0]; ne1 = slot_even_wr[1];
    no0 = slot_odd_wr[0];  no1 = slot_odd_wr[1];
    if (obs_buf_we) begin
      if (!obs_buf_odd) begin
        if (obs_buf_slot == 1'b0) ne0[obs_buf_addr] = 1'b1;
        else                      ne1[obs_buf_addr] = 1'b1;
      end else begin
        if (obs_buf_slot == 1'b0) no0[obs_buf_addr] = 1'b1;
        else                      no1[obs_buf_addr] = 1'b1;
      end
    end
    if (obs_emit_start) begin
      if (obs_emit_slot == 1'b0) begin ne0 = 256'd0; no0 = 256'd0; end
      else                       begin ne1 = 256'd0; no1 = 256'd0; end
    end
    slot_even_wr[0] <= ne0; slot_even_wr[1] <= ne1;
    slot_odd_wr[0]  <= no0; slot_odd_wr[1]  <= no1;
    next_live = {(|ne1 || |no1), (|ne0 || |no0)};
    slot_live <= next_live;
    if (next_live != 2'b00 || slot_live != 2'b00) slot_peak1_seen <= 1'b1;
    if (next_live == 2'b11 || slot_live == 2'b11) slot_peak2_seen <= 1'b1;
  end

  wire [63:0] ar_beg = {32'd0, araddr};
  wire [63:0] aw_beg = {32'd0, awaddr};
  wire [63:0] ar_end = ar_beg + {53'd0, arlen, 3'd7};
  wire [63:0] aw_end = aw_beg + {53'd0, awlen, 3'd7};
  wire ar_in_a = ar_beg >= ctx_a_lo && ar_end <= ctx_a_hi;
  wire ar_in_b = ar_beg >= ctx_b_lo && ar_end <= ctx_b_hi;
  wire aw_in_c = aw_beg >= ctx_c_lo && aw_end <= ctx_c_hi;

  // ================================================================ AXI4-Lite (IDs 0..19)
  `PK_PN(0,  P_AXIL_B_STABLE,      s_bvalid && !s_bready, s_bvalid && $stable(s_bresp))
  `PK_PN(1,  P_AXIL_R_STABLE,      s_rvalid && !s_rready, s_rvalid && $stable(s_rdata) && $stable(s_rresp))
  `PK_P (2,  P_AXIL_B_CAUSAL,      s_bvalid, l_wr_aw > l_wr_b && l_wr_w > l_wr_b)
  `PK_P (3,  P_AXIL_R_CAUSAL,      s_rvalid, l_rd_ar > l_rd_r)
  `PK_P (4,  P_AXIL_BRESP_LEGAL,   s_bvalid, s_bresp == 2'b00 || s_bresp == 2'b10)
  `PK_P (5,  P_AXIL_RRESP_LEGAL,   s_rvalid, s_rresp == 2'b00 || s_rresp == 2'b10)
  `PK_P (6,  P_AXIL_RDATA_KNOWN,   s_rvalid, !$isunknown(s_rdata))
  `PK_P (7,  P_AXIL_CTRL_KNOWN,    1'b1, !$isunknown({s_awready, s_wready, s_bvalid, s_arready, s_rvalid}))
  `PK_PN(8,  P_AXIL_AW_STABLE,     s_awvalid && !s_awready, s_awvalid && $stable(s_awaddr))
  `PK_PN(9,  P_AXIL_W_STABLE,      s_wvalid && !s_wready, s_wvalid && $stable({s_wdata, s_wstrb}))
  `PK_PN(10, P_AXIL_AR_STABLE,     s_arvalid && !s_arready, s_arvalid && $stable(s_araddr))
  `PK_P (11, P_AXIL_AWADDR_KNOWN,  s_awvalid, !$isunknown(s_awaddr))
  `PK_P (12, P_AXIL_ARADDR_KNOWN,  s_arvalid, !$isunknown(s_araddr))
  `PK_P (13, P_AXIL_WDATA_KNOWN,   s_wvalid, !$isunknown(s_wdata))
  `PK_P (14, P_AXIL_WSTRB_KNOWN,   s_wvalid, !$isunknown(s_wstrb))
  `PK_P (15, P_AXIL_B_AW_CREDIT,   s_bvalid && s_bready, l_wr_aw > l_wr_b)
  `PK_P (16, P_AXIL_B_W_CREDIT,    s_bvalid && s_bready, l_wr_w > l_wr_b)
  `PK_P (17, P_AXIL_R_AR_CREDIT,   s_rvalid && s_rready, l_rd_ar > l_rd_r)
  `PK_P (18, P_AXIL_BREADY_KNOWN,  s_bvalid, !$isunknown(s_bready))
  `PK_P (19, P_AXIL_RREADY_KNOWN,  s_rvalid, !$isunknown(s_rready))

  // ================================================================ AXI4 HP0 Write (IDs 20..43)
  `PK_PN(20, P_AW_STABLE,          awvalid && !awready,
         awvalid && $stable({awid, awaddr, awlen, awsize, awburst, awlock, awcache, awprot, awqos}))
  `PK_PN(21, P_W_STABLE,           wvalid && !wready, wvalid && $stable({wdata, wstrb, wlast}))
  `PK_PN(22, P_B_STABLE,           bvalid && !bready, bvalid && $stable({bid, bresp}))
  `PK_P (23, P_AW_SIZE_BURST,      awvalid, awsize == 3'd3 && awburst == 2'b01)
  `PK_P (24, P_AW_LEN16,           awvalid, awlen <= 8'd15)
  `PK_P (25, P_AW_4K,              awvalid, awaddr[31:12] == aw_end[31:12])
  `PK_P (26, P_AW_ALIGN,           awvalid, awaddr[2:0] == 3'd0)
  `PK_P (27, P_AW_LOCK_NORMAL,     awvalid, !awlock)
  `PK_P (28, P_AW_FIELDS_KNOWN,    awvalid, !$isunknown({awid, awaddr, awlen, awsize, awburst, awlock, awcache, awprot, awqos}))
  `PK_P (29, P_W_KNOWN,            wvalid, !$isunknown({wdata, wstrb, wlast}))
  `PK_P (30, P_W_FULL_STRB,        wvalid && ctx_active && !ctx_reject && ctx_pk, wstrb == 8'hFF)
  `PK_P (31, P_WLAST_POS,          wvalid && wready && w_len_known, wlast == (w_beat == w_len_cur))
  `PK_P (32, P_W_NOT_OVERRUN,      wvalid && wready && w_len_known, w_beat <= w_len_cur)
  `PK_P (33, P_B_CAUSAL_AW,        bvalid, aw_acc > b_acc)
  `PK_P (34, P_B_CAUSAL_WLAST,     bvalid, wlast_acc > b_acc)
  `PK_P (35, P_B_ID_MATCH,         bvalid && bready && b_id_known, bid == b_id_cur)
  `PK_P (36, P_B_FIELDS_KNOWN,     bvalid, !$isunknown({bid, bresp}))
  `PK_P (37, P_B_RESP_NO_EXOKAY,   bvalid, bresp != 2'b01)
  `PK_P (38, P_WR_CTRL_KNOWN,      1'b1, !$isunknown({awvalid, wvalid, bready}))
  `PK_P (39, P_WR_RESET_QUIET,     $rose(rstn), !awvalid && !wvalid)
  `PK_P (40, P_AW_IN_C,            awvalid && ctx_active && !ctx_reject, aw_in_c)
  `PK_P (41, P_AW_PK_CONTIGUOUS,   awvalid && awready && ctx_active && !ctx_reject && ctx_pk,
         !pk_aw_seen ? (aw_beg == ctx_c_lo) : (aw_beg == pk_next_aw_addr))
  `PK_P (42, P_REJECT_NO_WR,       ctx_reject, !awvalid && !wvalid)
  `PK_P (43, P_DONE_AFTER_B,       obs_done_pulse,
         (aw_acc == b_acc) && (wlast_acc == b_acc) && !awvalid && !wvalid && !row_emit_active_q)

  // ================================================================ AXI4 HP0 Read (IDs 44..54)
  `PK_PN(44, P_AR_STABLE,          arvalid && !arready,
         arvalid && $stable({arid, araddr, arlen, arsize, arburst, arlock, arcache, arprot, arqos}))
  `PK_PN(45, P_R_STABLE,           rvalid && !rready, rvalid && $stable({rid, rdata, rresp, rlast}))
  `PK_P (46, P_AR_SIZE_BURST,      arvalid, arsize == 3'd3 && arburst == 2'b01)
  `PK_P (47, P_AR_LEN16,           arvalid, arlen <= 8'd15)
  `PK_P (48, P_AR_4K,              arvalid, araddr[31:12] == ar_end[31:12])
  `PK_P (49, P_AR_ALIGN,           arvalid, araddr[2:0] == 3'd0)
  `PK_P (50, P_AR_LOCK_NORMAL,     arvalid, !arlock)
  `PK_P (51, P_AR_FIELDS_KNOWN,    arvalid, !$isunknown({arid, araddr, arlen, arsize, arburst}))
  `PK_P (52, P_R_FIELDS_KNOWN,     rvalid, !$isunknown({rid, rdata, rresp, rlast}) && rresp != 2'b01)
  `PK_P (53, P_RD_CTRL_KNOWN,      1'b1, !$isunknown({arvalid, rready}))
  `PK_P (54, P_AR_IN_AB_NO_REJ,    arvalid && ctx_active, !ctx_reject && (ar_in_a || ar_in_b))

  // ================================================================ CSR, IRQ, PK Datapath & Readiness (IDs 55..72)
  `PK_P (55, P_CSR_READBACK,       csr_sample, csr_observed === csr_expected)
  `PK_P (56, P_IRQ_IN_JOB,         irq && !$past(irq), ctx_active || $past(ctx_active))
  `PK_P (57, P_HOLD_EMPTY_END,     obs_tile_end && ctx_pk, !obs_hold_valid)
  `PK_P (58, P_BUF_WE_KNOWN,       obs_buf_we, !$isunknown({obs_buf_slot, obs_buf_addr, obs_buf_odd, obs_buf_data}))
  `PK_P (59, P_BUF_WE_ACTIVE,      obs_buf_we, ctx_active && !ctx_reject)
  `PK_P (60, P_SLOT_NO_OVERWRITE,  obs_buf_we && !obs_buf_odd && ctx_pk,
         !slot_even_wr[obs_buf_slot][obs_buf_addr] && !slot_odd_wr[obs_buf_slot][obs_buf_addr])
  `PK_P (61, P_EMIT_LAST_NT,       obs_emit_start && ctx_pk, obs_emit_nt == (ctx_nt - 3'd1))
  `PK_P (62, P_SILENT_WC_NO_AW,    obs_write_c_silent && ctx_pk, !awvalid && !obs_cmd_valid)
  `PK_P (63, P_NO_BUF_AT_DONE,     obs_done_pulse && ctx_pk, !slot_live[0] && !slot_live[1])
  `PK_P (64, P_ABORT_QUIET_WR,     ctx_after_abort, !awvalid && !wvalid && !obs_buf_we && !obs_cmd_valid)
  `PK_P (65, P_CMD_MAX512,         obs_cmd_valid && ctx_pk,
         obs_cmd_bytes > 12'd0 && obs_cmd_bytes <= 12'd512 &&
         obs_cmd_bytes[2:0] == 3'd0 && obs_cmd_addr[2:0] == 3'd0)
  // Continuous multi-command row ownership (H1): throughout an entire pooled row emission
  // (from obs_emit_start across all commands until all row_bytes complete B), controller tile
  // must not advance, collector must not write another tile, and actions must not leave the tile.
  `PK_P (66, P_NO_TILE_OVERLAP,    row_emit_active_q && ctx_active && !ctx_reject && ctx_pk,
         (obs_tile_idx == row_emit_tile_q) &&
         !(obs_col_we && (col_tile_now != row_emit_tile_q)) &&
         !(obs_action_step && (obs_action_tile != row_emit_tile_q)))
  // NL: A background COMPUTE can retire after only the next chunk's ordered READs
  // and may report at the next COMPUTE launch only after a real foreground collision. PK-F-02.
  `PK_P (67, P_ACTION_MONOTONIC,   act_event && ctx_active && !ctx_reject, act_ok)
  `PK_P (68, P_REJECT_NO_SCRATCH,  ctx_reject,
         !obs_scratch_we && !obs_col_any_we && !obs_buf_we && !obs_cmd_valid)
  `PK_P (69, P_EMIT_RD_KNOWN,      obs_buf_re && ctx_pk,
         ctx_active && !ctx_reject && !$isunknown({obs_buf_rslot, obs_buf_raddr, obs_buf_rdata}))
  // Correlate every physical pooled write command & AW offer to active non-silent WRITE_C of the completing tile (H1).
  `PK_P (70, P_WR_IN_WRITE_C,      (obs_cmd_valid || awvalid) && ctx_active && !ctx_reject && ctx_pk,
         obs_write_c_active && !obs_write_c_silent &&
         ((obs_emit_start && obs_tile_idx == obs_emit_tile) ||
          (row_emit_active_q && obs_tile_idx == row_emit_tile_q)))
  // Mandatory always-on HP0 response readiness checks (backing P22/P45 conditional exemption).
  `PK_P (71, P_B_READY_ON_VALID,   bvalid && ctx_response_legal, bready)
  `PK_P (72, P_R_READY_ON_VALID,   rvalid && ctx_response_legal, rready)

  // NL: No staging or coefficient update may take effect in a validation state. PK-I-02.
  `PK_P (73, P_VAL_NO_STAGE, obs_phase == 2'd1, staging_effect === 1'b0)
  // NL: All effective staging or coefficient writes must occur outside validation. PK-I-02.
  `PK_P (74, P_EXT_STAGE_OUTSIDE_VAL, staging_ext, !$isunknown(obs_phase) && obs_phase != 2'd1)

  // NL: Main-CSR descriptor writes use the same validation prohibition. PK-I-02.
  `PK_P (75, P_MAIN_STAGE_OUTSIDE_VAL, staging_main, !$isunknown(obs_phase) && obs_phase != 2'd1)
  // The event sources are controller handshakes independent of the pool clear.
  // Sample post-ack state on the following rising edge, before another CSR action.
  // NL: Acknowledged non-isolated soft reset clears physical pool state. PK-R-02.
  `PK_PN (76, P_POOL_RESET_CLEAR, obs_reset_complete, obs_pool_empty === 1'b1)
  // NL: Acknowledged isolation recovery clears physical pool state. PK-R-02.
  `PK_PN (77, P_POOL_RECOVERY_CLEAR, obs_recovery_ack, obs_pool_empty === 1'b1)

  bit pool_start_pending = 0, pool_start_dirty = 0;
  int unsigned pool_dirty_reset = 0, pool_dirty_recovery = 0, pool_dirty_start = 0;
  always @(posedge clk) begin
    if (!rstn || !ctx_active || ctx_reject) begin
      pool_start_pending <= 0;
      pool_start_dirty <= 0;
    end else if (obs_job_launch && ctx_pk) begin
      pool_start_pending <= 1;
      pool_start_dirty <= obs_pool_empty === 1'b0;
    end else if (obs_col_we) begin
      pool_start_pending <= 0;
    end
    if (rstn && obs_pool_empty === 1'b0) begin
      if (obs_reset_complete) pool_dirty_reset++;
      if (obs_recovery_ack) pool_dirty_recovery++;
    end
    if (rstn && pool_start_pending && pool_start_dirty && obs_col_we)
      pool_dirty_start++;
  end
  // NL: A new PK job must see an empty pool before consuming its first word. PK-R-02.
  `PK_P (78, P_POOL_START_CLEAR, pool_start_pending && obs_col_we,
         obs_pool_empty === 1'b1)

  wire unused_props = &{1'b0, obs_col_lane, obs_col_data, obs_phase, obs_wr_pend};
endmodule
`undef PK_P
`undef PK_PN
