// B3 interface properties for the window-generator subsystem (SPEC.md WG-*, VERIFICATION.md).
// Written from the specification and the AXI4 / AXI4-Lite handshake rules only. Every assertion
// has a natural-language comment "antecedent -> consequence" and an antecedent cover counter;
// an assertion whose antecedent never fires is reported as UNEXERCISED by wg_tb_top.
// The module observes ports only, so it can be instantiated by the testbench or bound to the
// subsystem adapter. ctx_* inputs carry the active job's expectations from the testbench.
`define WG_P(ID, NAME, ANTE, CONS) \
  NAME: assert property (@(posedge clk) disable iff (!rstn) (ANTE) |-> (CONS)) \
    else begin note_fail(ID); $display("SVA_FAIL %s", `"NAME`"); end \
  NAME``_ante: cover property (@(posedge clk) disable iff (!rstn) (ANTE)); \
  always @(posedge clk) if (rstn && (ANTE)) ante_cnt[ID]++; \
  initial names[ID] = `"NAME`";
`define WG_PN(ID, NAME, ANTE, CONS) \
  NAME: assert property (@(posedge clk) disable iff (!rstn) (ANTE) |=> (CONS)) \
    else begin note_fail(ID); $display("SVA_FAIL %s", `"NAME`"); end \
  NAME``_ante: cover property (@(posedge clk) disable iff (!rstn) (ANTE)); \
  always @(posedge clk) if (rstn && (ANTE)) ante_cnt[ID]++; \
  initial names[ID] = `"NAME`";

`timescale 1ns/1ps
module wg_props #(parameter bit ENABLE_PINGPONG = 1'b1) (
  input logic        clk, rstn,
  // AXI4-Lite slave port of the DUT
  input logic        s_awvalid, s_awready, s_wvalid, s_wready, s_bvalid, s_bready,
  input logic [15:0] s_awaddr, s_araddr,
  input logic [31:0] s_wdata,
  input logic [3:0]  s_wstrb,
  input logic [1:0]  s_bresp,
  input logic        s_arvalid, s_arready, s_rvalid, s_rready,
  input logic [31:0] s_rdata,
  input logic [1:0]  s_rresp,
  // AXI4 master port of the DUT (HP0)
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
  input logic        irq, r_legal, b_legal, abort_active,
  // scratch-A observation (adapter-bound, see wg_dut port list)
  input logic        a_we, a_bank,
  input logic [5:0]  a_addr,
  input logic [63:0] a_data,
  input logic        a_ready, a_ready_bank, comp_start, comp_bank, comp_busy,
  // job context from the testbench
  input logic        tme_owner, epoch_clear,
  input logic        ctx_active,      // between accepted START and terminal status
  input logic        ctx_reject,      // the active START is expected to be rejected
  input logic [63:0] ctx_a_lo, ctx_a_hi, ctx_b_lo, ctx_b_hi, ctx_c_lo, ctx_c_hi,
  input logic        csr_sample,
  input logic [31:0] csr_expected, csr_observed
);
  localparam int NP = 58;
  int unsigned fails = 0;
  int unsigned ante_cnt [NP];
  int unsigned fail_cnt [NP];
  string       names    [NP];
  initial for (int i = 0; i < NP; i++) begin ante_cnt[i] = 0; fail_cnt[i] = 0; end
  // failure accounting lives in a function: Verilator 5.032 cannot write variables directly
  // inside an assertion action block
  function automatic void note_fail(input int id);
    fails++; fail_cnt[id]++;
  endfunction

  function automatic bit required(input int id, input bit randomized);
    case (id)
      8, 9, 10: return randomized;
      27: return ENABLE_PINGPONG;
      32: return !ENABLE_PINGPONG;
      // Gate B legal-response exclusion. Assertions 47 and 48 still run on all offers.
      47, 48: return 0;
      55, 56: return 1;
      default: return 1;
    endcase
  endfunction

  // ---------------------------------------------------------------- auxiliary state
  int unsigned l_wr_aw = 0, l_wr_w = 0, l_wr_b = 0, l_rd_ar = 0, l_rd_r = 0;
  always @(posedge clk) if (!rstn) begin
      l_wr_aw <= 0; l_wr_w <= 0; l_wr_b <= 0; l_rd_ar <= 0; l_rd_r <= 0;
    end else begin
      l_wr_aw <= l_wr_aw + (s_awvalid && s_awready);
      l_wr_w  <= l_wr_w  + (s_wvalid && s_wready);
      l_wr_b  <= l_wr_b  + (s_bvalid && s_bready);
      l_rd_ar <= l_rd_ar + (s_arvalid && s_arready);
      l_rd_r  <= l_rd_r  + (s_rvalid && s_rready);
    end

  logic [7:0]  aw_len_q [16];
  int unsigned aw_n = 0, wb_n = 0, w_beat = 0;
  always @(posedge clk) if (!rstn) begin aw_n <= 0; wb_n <= 0; w_beat <= 0; end
    else begin
      if (awvalid && awready) begin aw_len_q[aw_n % 16] <= awlen; aw_n <= aw_n + 1; end
      if (wvalid && wready) begin
        if (wlast) begin wb_n <= wb_n + 1; w_beat <= 0; end else w_beat <= w_beat + 1;
      end
    end
  wire w_len_known = (wb_n < aw_n);
  wire [7:0] w_len_cur = aw_len_q[wb_n % 16];

  logic [1:0] bank_ready = 2'b00;
  int unsigned words_since [2];
  always @(posedge clk) if (!rstn || epoch_clear) begin bank_ready <= 0; words_since[0] <= 0; words_since[1] <= 0; end
    else begin
      if (a_we) words_since[a_bank] <= words_since[a_bank] + 1;
      if (a_ready) begin bank_ready[a_ready_bank] <= 1'b1; words_since[a_ready_bank] <= 0; end
      if (comp_start) bank_ready[comp_bank] <= 1'b0;
    end

  wire [63:0] ar_beg = {32'd0, araddr};
  wire [63:0] aw_beg = {32'd0, awaddr};
  wire [63:0] ar_end = ar_beg + {53'd0, arlen, 3'd7};
  wire [63:0] aw_end = aw_beg + {53'd0, awlen, 3'd7};
  wire ar_in_a = ar_beg >= ctx_a_lo && ar_end <= ctx_a_hi;
  wire ar_in_b = ar_beg >= ctx_b_lo && ar_end <= ctx_b_hi;
  wire aw_in_c = aw_beg >= ctx_c_lo && aw_end <= ctx_c_hi;

  // ---------------------------------------------------------------- AXI4-Lite (DUT as slave)
  // Write response offered and not accepted -> it stays offered with the same BRESP.
  `WG_PN(0, P_AXIL_B_STABLE, s_bvalid && !s_bready, s_bvalid && $stable(s_bresp))
  // Read data offered and not accepted -> RDATA/RRESP stay stable and RVALID stays high.
  `WG_PN(1, P_AXIL_R_STABLE, s_rvalid && !s_rready, s_rvalid && $stable(s_rdata) && $stable(s_rresp))
  // A write response is offered -> an address and a data beat were accepted before it.
  `WG_P (2, P_AXIL_B_CAUSAL, s_bvalid, l_wr_aw > l_wr_b && l_wr_w > l_wr_b)
  // Read data is offered -> a read address was accepted before it.
  `WG_P (3, P_AXIL_R_CAUSAL, s_rvalid, l_rd_ar > l_rd_r)
  // Response offered -> the response code is OKAY or SLVERR (no EXOKAY/DECERR in ZED1 decode).
  `WG_P (4, P_AXIL_BRESP_LEGAL, s_bvalid, s_bresp == 2'b00 || s_bresp == 2'b10)
  `WG_P (5, P_AXIL_RRESP_LEGAL, s_rvalid, s_rresp == 2'b00 || s_rresp == 2'b10)
  // Read data offered -> it carries no X/Z bits.
  `WG_P (6, P_AXIL_RDATA_KNOWN, s_rvalid, !$isunknown(s_rdata))
  // Out of reset -> slave handshake outputs are known.
  `WG_P (7, P_AXIL_CTRL_KNOWN, 1'b1, !$isunknown({s_awready, s_wready, s_bvalid, s_arready, s_rvalid}))

  // ---------------------------------------------------------------- AXI4 master (HP0)
  // AR offered and stalled -> the request stays offered with identical attributes.
  `WG_PN(8, P_AR_STABLE, arvalid && !arready,
         arvalid && $stable({arid, araddr, arlen, arsize, arburst, arlock, arcache, arprot, arqos}))
  // AW offered and stalled -> the request stays offered with identical attributes.
  `WG_PN(9, P_AW_STABLE, awvalid && !awready,
         awvalid && $stable({awid, awaddr, awlen, awsize, awburst, awlock, awcache, awprot, awqos}))
  // W offered and stalled -> data, strobes and last stay stable.
  `WG_PN(10, P_W_STABLE, wvalid && !wready, wvalid && $stable({wdata, wstrb, wlast}))
  // AR offered -> 64-bit INCR beats (WG-F-02).
  `WG_P (11, P_AR_SIZE_BURST, arvalid, arsize == 3'd3 && arburst == 2'b01)
  `WG_P (12, P_AW_SIZE_BURST, awvalid, awsize == 3'd3 && awburst == 2'b01)
  // AR/AW offered -> at most 16 beats (WG-F-02).
  `WG_P (13, P_AR_LEN16, arvalid, arlen <= 8'd15)
  `WG_P (14, P_AW_LEN16, awvalid, awlen <= 8'd15)
  // AR/AW offered -> the burst does not cross a 4 KiB boundary (WG-F-02, AXI A3.4.1).
  `WG_P (15, P_AR_4K, arvalid, araddr[31:12] == ar_end[31:12])
  `WG_P (16, P_AW_4K, awvalid, awaddr[31:12] == aw_end[31:12])
  // AR/AW offered -> address aligned to the 8-byte beat (WG-F-01 aligned reads).
  `WG_P (17, P_AR_ALIGN, arvalid, araddr[2:0] == 3'd0)
  `WG_P (18, P_AW_ALIGN, awvalid, awaddr[2:0] == 3'd0)
  // W beat accepted with a known burst length -> WLAST marks exactly beat awlen.
  `WG_P (19, P_WLAST_POS, wvalid && wready && w_len_known, wlast == (w_beat == w_len_cur))
  // Out of reset -> master valid/ready outputs are known.
  `WG_P (20, P_M_CTRL_KNOWN, 1'b1, !$isunknown({arvalid, awvalid, wvalid, rready, bready}))
  // W offered -> data and strobes are known.
  `WG_P (21, P_W_KNOWN, wvalid, !$isunknown({wdata, wstrb, wlast}))
  // AR/AW offered -> normal (non-exclusive) access.
  `WG_P (22, P_AXLOCK_NORMAL, arvalid || awvalid, (!arvalid || !arlock) && (!awvalid || !awlock))
  // AR offered during a job -> the burst lies entirely inside the A source/legacy span or the
  // B span (WG-F-01 reserved source, WG-V-01 containment).
  `WG_P (23, P_AR_IN_SPAN, arvalid && ctx_active && !ctx_reject && !tme_owner,
         ar_in_a || ar_in_b)
  // AW offered during a job -> the burst lies inside the selected C span (WG-F-02: expanded A
  // is never written to DDR).
  `WG_P (24, P_AW_IN_C, awvalid && ctx_active && !ctx_reject && !tme_owner,
         aw_in_c)
  // START expected to be rejected -> no physical transaction is offered (WG-V-01/02).
  `WG_P (25, P_REJECT_NO_AXI, ctx_reject, !arvalid && !awvalid && !wvalid)

  // ---------------------------------------------------------------- scratch A / compute
  // Scratch-A commit -> bank, address and data are known.
  `WG_P (26, P_A_WE_KNOWN, a_we, !$isunknown({a_bank, a_addr, a_data}))
  // Commit while compute reads a bank -> ping-pong is enabled and the commit targets the other
  // bank (WG-A-04: no write to the active read bank; single-bank serializes).
  `WG_P (27, P_A_NO_WRITE_ACTIVE_BANK, a_we && comp_busy, ENABLE_PINGPONG && a_bank != comp_bank)
  // Compute launch -> its A bank was marked complete and not yet consumed (WG-A-04).
  `WG_P (28, P_COMP_NEEDS_READY, comp_start, bank_ready[comp_bank])
  // Bank marked ready -> at least one word was committed to it since the last ready (WG-A-03).
  `WG_P (29, P_READY_HAS_WORDS, a_ready, words_since[a_ready_bank] > 0)
  // Bank marked ready -> it was not already ready and unconsumed (premature ready, WG-A-04).
  `WG_P (30, P_READY_NOT_DOUBLE, a_ready, !bank_ready[a_ready_bank])
  // Scratch-A commit -> a job is active (no commit after terminal status or abort drain).
  `WG_P (31, P_A_WE_IN_JOB, a_we, ctx_active)
  // Single-bank configuration -> every commit targets bank 0.
  `WG_P (32, P_SINGLE_BANK, a_we && !ENABLE_PINGPONG, a_bank == 1'b0)
  // START expected to be rejected -> no scratch commit and no compute launch (WG-V-02).
  `WG_P (33, P_REJECT_NO_BANK, ctx_reject, !a_we && !comp_start)
  // Interrupt rises -> a job was active (no spontaneous IRQ).
  `WG_P (34, P_IRQ_IN_JOB, irq && !$past(irq), ctx_active || $past(ctx_active))

  // NL: Stalled Lite AW retains VALID and address until handshake.
  `WG_PN(35, P_AXIL_AW_STABLE, s_awvalid && !s_awready, s_awvalid && $stable(s_awaddr))
  // NL: Stalled Lite W retains VALID, data and byte enables until handshake.
  `WG_PN(36, P_AXIL_W_STABLE, s_wvalid && !s_wready, s_wvalid && $stable({s_wdata, s_wstrb}))
  // NL: Stalled Lite AR retains VALID and address until handshake.
  `WG_PN(37, P_AXIL_AR_STABLE, s_arvalid && !s_arready, s_arvalid && $stable(s_araddr))
  // NL: A Lite AW offer has a known address.
  `WG_P (38, P_AXIL_AWADDR_KNOWN, s_awvalid, !$isunknown(s_awaddr))
  // NL: A Lite AR offer has a known address.
  `WG_P (39, P_AXIL_ARADDR_KNOWN, s_arvalid, !$isunknown(s_araddr))
  // NL: A Lite W offer has known data.
  `WG_P (40, P_AXIL_WDATA_KNOWN, s_wvalid, !$isunknown(s_wdata))
  // NL: A Lite W offer has known byte enables.
  `WG_P (41, P_AXIL_WSTRB_KNOWN, s_wvalid, !$isunknown(s_wstrb))
  // NL: A Lite write response transfer consumes one accepted address.
  `WG_P (42, P_AXIL_B_AW_CREDIT, s_bvalid && s_bready, l_wr_aw > l_wr_b)
  // NL: A Lite write response transfer consumes one accepted data beat.
  `WG_P (43, P_AXIL_B_W_CREDIT, s_bvalid && s_bready, l_wr_w > l_wr_b)
  // NL: A Lite read response transfer consumes one accepted read address.
  `WG_P (44, P_AXIL_R_AR_CREDIT, s_rvalid && s_rready, l_rd_ar > l_rd_r)
  // NL: Lite transfers use known BREADY and RREADY.
  `WG_P (45, P_AXIL_BREADY_KNOWN, s_bvalid, !$isunknown(s_bready))
  `WG_P (46, P_AXIL_RREADY_KNOWN, s_rvalid, !$isunknown(s_rready))

  // NL: Stalled HP0 R retains VALID, ID, data, response and LAST.
  `WG_PN(47, P_R_STABLE, rvalid && !rready, rvalid && $stable({rid, rdata, rresp, rlast}))
  // NL: Stalled HP0 B retains VALID, ID and response.
  `WG_PN(48, P_B_STABLE, bvalid && !bready, bvalid && $stable({bid, bresp}))
  // NL: HP0 response offers identify a transaction with known ID and response.
  `WG_P (49, P_R_FIELDS_KNOWN, rvalid, !$isunknown({rid, rdata, rresp, rlast}))
  `WG_P (50, P_B_FIELDS_KNOWN, bvalid, !$isunknown({bid, bresp}))
  // NL: HP0 request offers carry known IDs and addresses.
  `WG_P (51, P_AR_FIELDS_KNOWN, arvalid, !$isunknown({arid, araddr, arlen, arsize, arburst}))
  `WG_P (52, P_AW_FIELDS_KNOWN, awvalid, !$isunknown({awid, awaddr, awlen, awsize, awburst}))
  // NL: The non-exclusive HP0 workload returns a response other than EXOKAY.
  `WG_P (53, P_HP0_RESP, rvalid || bvalid, (!rvalid || rresp != 2'b01) && (!bvalid || bresp != 2'b01))
  // NL: At a directed CSR readback, the observed value equals the workbook-derived expectation.
  `WG_P (54, P_CSR_READBACK, csr_sample, csr_observed === csr_expected)
  // NL: A solicited ordered R offer from a protocol-compliant burst has READY high.
  `WG_P (55, P_LEGAL_R_READY, rvalid && r_legal, rready)
  // NL: A solicited ordered B offer after final W has READY high.
  `WG_P (56, P_LEGAL_B_READY, bvalid && b_legal, bready)
  // NL: An active abort suppresses every scratch-A commit at its sampling edge. WG-R-01.
  `WG_P (57, P_ABORT_NO_COMMIT, abort_active, !a_we)
endmodule

`undef WG_P
`undef WG_PN
