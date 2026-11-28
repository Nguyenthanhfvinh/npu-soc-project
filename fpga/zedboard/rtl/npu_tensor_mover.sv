// Tensor Move Engine (TME, ZED1 extension @ +0x2100): byte-granular DDR -> DDR gather/scatter DMA
// for the tensor-layout operators the GEMM controller does not cover:
//   Concat / Slice     : strided copy of a sub-block (destination / source row pitch > run length)
//   Upsample (nearest) : stride-0 repeat dimensions on the source walk
//   Transpose / permute: element-sized source runs with permuted strides, contiguous destination
//   Reshape / Flatten  : contiguous copy (or no hardware at all when the byte order is unchanged)
//
// Programming model: two independent 5-level walks over the same byte stream.
//   walk  = { ADDR, RUN, (CNT1,STR1), (CNT2,STR2), (CNT3,STR3), (CNT4,STR4) }
//   for i4<CNT4, i3<CNT3, i2<CNT2, i1<CNT1:  segment = ADDR + i1*STR1 + i2*STR2 + i3*STR3 + i4*STR4,
//                                            RUN contiguous bytes starting at segment
//   STRk are signed 32-bit byte strides (0 = repeat). RUN, CNTk in 1..65535.
// The source walk's byte stream is written, in order, to the destination walk's byte positions.
// Both walks must cover the same number of bytes (<= 16 MiB), checked at START.
//
// Datapath: reader issues aligned INCR bursts (<= 16 x 64 bit, never across 4 KiB) for each piece of a
// source segment, packs the valid bytes of every R beat into a 512-byte byte-lane FIFO (8 LUTRAM lanes,
// any byte alignment), the writer pops bytes and emits aligned W beats with WSTRB for partial words.
// Reads are credit-checked against FIFO space (no back-pressure on R), AW is only issued once all bytes
// of that burst are in the FIFO (W can never stall the bus waiting for data).
// Every burst is checked against [WIN_FIRST, WIN_LAST] before it is issued (error 4, nothing issued).
// Bus ownership is requested from the subsystem (bus_req_o / bus_gnt_i) and held for the whole job.
module npu_tm_walker (
 input  logic             clk_i, rst_ni,
 input  logic             load_i,
 input  logic [31:0]      base_i,
 input  logic [3:0][15:0] cnt_i,
 input  logic [3:0][31:0] str_i,
 input  logic             next_i,
 output logic             valid_o,
 output logic [31:0]      addr_o
);
 logic [3:0][15:0] i_q;
 logic [3:0][31:0] p_q;
 logic             valid_q;
 logic [3:0]       wrap;
 for (genvar k = 0; k < 4; k++) begin : g_wrap
  assign wrap[k] = (i_q[k] == cnt_i[k] - 16'd1);
 end
 assign valid_o = valid_q;
 assign addr_o  = p_q[0];

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   i_q <= '0; p_q <= '0; valid_q <= 1'b0;
  end else if (load_i) begin
   i_q <= '0; p_q <= {4{base_i}}; valid_q <= 1'b1;
  end else if (next_i && valid_q) begin
   if (!wrap[0]) begin
    i_q[0] <= i_q[0] + 16'd1; p_q[0] <= p_q[0] + str_i[0];
   end else if (!wrap[1]) begin
    i_q[0] <= '0; i_q[1] <= i_q[1] + 16'd1;
    p_q[1] <= p_q[1] + str_i[1]; p_q[0] <= p_q[1] + str_i[1];
   end else if (!wrap[2]) begin
    i_q[1:0] <= '0; i_q[2] <= i_q[2] + 16'd1;
    p_q[2:0] <= {3{p_q[2] + str_i[2]}};
   end else if (!wrap[3]) begin
    i_q[2:0] <= '0; i_q[3] <= i_q[3] + 16'd1;
    p_q <= {4{p_q[3] + str_i[3]}};
   end else begin
    valid_q <= 1'b0;
   end
  end
 end
endmodule

module npu_tensor_mover #(
 parameter logic [31:0] WIN_FIRST  = 32'h1000_0000,
 parameter logic [31:0] WIN_LAST   = 32'h10FF_FFFF,
 parameter int          BUF_BYTES  = 512,   // power of two, >= 256
 parameter int          RD_MAX_OUT = 4,     // read bursts in flight (power of two)
 parameter int          WR_MAX_OUT = 4      // write bursts awaiting B
) (
 input  logic        clk_i, rst_ni,
 // register port: single-cycle access, offset inside the 256-byte TME block
 input  logic        reg_valid_i, reg_write_i,
 input  logic [7:0]  reg_addr_i,
 input  logic [31:0] reg_wdata_i,
 input  logic [3:0]  reg_wstrb_i,
 output logic [31:0] reg_rdata_o,
 output logic        reg_error_o,
 // exclusive ownership of the shared AXI master
 output logic        bus_req_o,
 input  logic        bus_gnt_i,
 output logic        busy_o, irq_o,
 // AXI4 64-bit master (ID 0, INCR, 8-byte beats)
 output logic [31:0] araddr_o,
 output logic [7:0]  arlen_o,
 output logic        arvalid_o,
 input  logic        arready_i,
 input  logic        rvalid_i, rlast_i,
 input  logic [63:0] rdata_i,
 input  logic [1:0]  rresp_i, rid_i,
 output logic        rready_o,
 output logic [31:0] awaddr_o,
 output logic [7:0]  awlen_o,
 output logic        awvalid_o,
 input  logic        awready_i,
 output logic [63:0] wdata_o,
 output logic [7:0]  wstrb_o,
 output logic        wlast_o, wvalid_o,
 input  logic        wready_i,
 input  logic        bvalid_i,
 input  logic [1:0]  bresp_i, bid_i,
 output logic        bready_o
);
 localparam int PW    = $clog2(BUF_BYTES) + 1;   // byte pointer incl. wrap bit
 localparam int DEPTH = BUF_BYTES / 8;
 localparam int RW    = $clog2(DEPTH);
 localparam int MW    = $clog2(RD_MAX_OUT);
 localparam logic [31:0] TME_ID = 32'h544D_4531;   // "TME1"

 // error codes (STATUS[15:8])
 localparam logic [7:0] E_DESC = 8'd1, E_SIZE = 8'd2, E_BIG = 8'd3, E_RANGE = 8'd4,
                        E_RRESP = 8'd5, E_BRESP = 8'd6, E_PROTO = 8'd7, E_ABORT = 8'd8;

 typedef enum logic [1:0] {S_IDLE, S_VAL, S_GRANT, S_RUN} state_t;
 state_t st_q;

 // ------------------------------------------------------------------ registers
 logic [31:0] src_q [0:9], dst_q [0:9];   // ADDR, RUN, CNT1, STR1, .. CNT4, STR4
 logic        irq_en_q, done_q, err_q;
 logic [7:0]  code_q;
 // Outcome of the running job. STATUS.DONE/ERROR (and the IRQ) are only published when the job has
 // retired (BUSY=0): an error seen while bursts are still draining stays in jerr_q/jcode_q, so neither
 // a W1C nor an IRQ handler can clear it before the job ends and turn the job into a DONE.
 logic        jerr_q;
 logic [7:0]  jcode_q;
 logic [31:0] cyc_q;
 logic [24:0] ts_q, td_q;
 logic [2:0]  vstep_q;
 logic [15:0] vcs_q, vcd_q;      // CNT used by the next validation multiply (selected one cycle early)
 logic        stop_q;

 wire [3:0][15:0] s_cnt = {src_q[8][15:0], src_q[6][15:0], src_q[4][15:0], src_q[2][15:0]};
 wire [3:0][31:0] s_str = {src_q[9], src_q[7], src_q[5], src_q[3]};
 wire [3:0][15:0] d_cnt = {dst_q[8][15:0], dst_q[6][15:0], dst_q[4][15:0], dst_q[2][15:0]};
 wire [3:0][31:0] d_str = {dst_q[9], dst_q[7], dst_q[5], dst_q[3]};
 wire [15:0] s_run = src_q[1][15:0];
 wire [15:0] d_run = dst_q[1][15:0];

 wire        is_src  = (reg_addr_i >= 8'h20) && (reg_addr_i <= 8'h44);
 wire        is_dst  = (reg_addr_i >= 8'h50) && (reg_addr_i <= 8'h74);
 wire [3:0]  d_idx   = 4'((reg_addr_i - (is_src ? 8'h20 : 8'h50)) >> 2);
 wire        aligned = (reg_addr_i[1:0] == 2'b00);
 wire        mapped  = aligned && (is_src || is_dst || reg_addr_i <= 8'h14);
 wire        idle    = (st_q == S_IDLE);
 wire        ro_reg  = (reg_addr_i == 8'h00) || (reg_addr_i == 8'h0C) ||
                       (reg_addr_i == 8'h10) || (reg_addr_i == 8'h14);

 always_comb begin
  reg_error_o = 1'b0;
  if (reg_valid_i) begin
   if (!mapped) reg_error_o = 1'b1;
   else if (reg_write_i) begin
    if (reg_wstrb_i != 4'hf || ro_reg) reg_error_o = 1'b1;
    else if ((is_src || is_dst) && !idle) reg_error_o = 1'b1;              // descriptor locked
    else if (reg_addr_i == 8'h04 && reg_wdata_i[0] && !idle) reg_error_o = 1'b1; // START while busy
   end
  end
  reg_rdata_o = 32'd0;
  if (is_src && aligned) reg_rdata_o = src_q[d_idx];
  else if (is_dst && aligned) reg_rdata_o = dst_q[d_idx];
  else case (reg_addr_i)
   8'h00: reg_rdata_o = TME_ID;
   8'h04: reg_rdata_o = {29'd0, irq_en_q, 2'b00};
   8'h08: reg_rdata_o = {16'd0, code_q, 4'd0, bus_gnt_i && !idle, err_q, done_q, !idle};
   8'h0C: reg_rdata_o = cyc_q;
   8'h10: reg_rdata_o = {7'd0, ts_q};
   8'h14: reg_rdata_o = {8'd4, 4'(WR_MAX_OUT), 4'(RD_MAX_OUT), 16'(BUF_BYTES)};
   default: reg_rdata_o = 32'd0;
  endcase
 end

 wire reg_wr     = reg_valid_i && reg_write_i && !reg_error_o;
 wire start_req  = reg_wr && reg_addr_i == 8'h04 && reg_wdata_i[0];
 wire abort_req  = reg_wr && reg_addr_i == 8'h04 && reg_wdata_i[1];

 // ------------------------------------------------------------------ walkers
 logic rw_next, ww_next, rw_valid, ww_valid;
 logic [31:0] rw_addr, ww_addr;
 npu_tm_walker u_src_walk(.clk_i, .rst_ni, .load_i(start_req), .base_i(src_q[0]), .cnt_i(s_cnt), .str_i(s_str),
                          .next_i(rw_next), .valid_o(rw_valid), .addr_o(rw_addr));
 npu_tm_walker u_dst_walk(.clk_i, .rst_ni, .load_i(start_req), .base_i(dst_q[0]), .cnt_i(d_cnt), .str_i(d_str),
                          .next_i(ww_next), .valid_o(ww_valid), .addr_o(ww_addr));

 // ------------------------------------------------------------------ byte FIFO (8 LUTRAM lanes)
 logic [PW-1:0] wp_q, rp_q;
 logic [PW:0]   rsv_q;                         // bytes of issued, not yet received reads
 wire  [PW-1:0] fcnt  = wp_q - rp_q;
 wire  [PW:0]   ffree = (PW+1)'(BUF_BYTES) - {1'b0, fcnt} - rsv_q;

 logic [7:0]    lane_we;
 logic [RW-1:0] lane_wrow [8], lane_rrow [8];
 logic [7:0]    lane_wdat [8], lane_rdat [8];
 for (genvar L = 0; L < 8; L++) begin : g_lane
  logic [7:0] mem [0:DEPTH-1];
  always_ff @(posedge clk_i) if (lane_we[L]) mem[lane_wrow[L]] <= lane_wdat[L];
  assign lane_rdat[L] = mem[lane_rrow[L]];
 end

 // ------------------------------------------------------------------ reader
 logic r_issue, w_issue;
 logic [15:0] r_off_q;
 logic        ar_pend_q;
 logic [31:0] araddr_q;
 logic [3:0]  arlen_q;
 logic [2:0]  mq_s [RD_MAX_OUT];
 logic [7:0]  mq_n [RD_MAX_OUT];
 logic [MW-1:0] mwr_q, mrd_q;
 logic [MW:0]   mcnt_q;                         // bursts latched (incl. pending AR), not yet RLAST
 logic        r_first_q;
 logic [7:0]  r_brem_q;

 // Burst geometry, two registered stages (timing: 100 MHz on xc7z020-1):
 //   stage 1: segment address, bytes left in the segment, distance to the end of the DMA window
 //   stage 2: burst size (128 B / segment end / 4 KiB page), last beat, window check, segment end
 // r_age_q blocks the next issue for two cycles, so both stages always reflect the updated walk.
 logic [31:0] r_a1_q, r_room1_q;
 logic [16:0] r_rem1_q;
 logic        r_in1_q;
 logic [31:0] r_a_q;
 logic [7:0]  r_n_q;
 logic [6:0]  r_endb_q;
 logic        r_win_ok_q, r_segend_q;
 logic [1:0]  r_age_q;
 wire  [31:0] r_a  = rw_addr + {16'd0, r_off_q};
 wire  [12:0] r_pg = 13'd4096 - {1'b0, r_a1_q[11:0]};
 logic [7:0]  r_n;
 always_comb begin
  r_n = 8'd128 - {5'd0, r_a1_q[2:0]};
  if (r_rem1_q < 17'(r_n)) r_n = r_rem1_q[7:0];
  if (r_pg     < 13'(r_n)) r_n = r_pg[7:0];
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   r_a1_q <= '0; r_room1_q <= '0; r_rem1_q <= '0; r_in1_q <= 1'b0;
   r_a_q <= '0; r_n_q <= '0; r_endb_q <= '0; r_win_ok_q <= 1'b0; r_segend_q <= 1'b0; r_age_q <= '0;
  end else begin
   r_a1_q     <= r_a;
   r_rem1_q   <= {1'b0, s_run} - {1'b0, r_off_q};
   r_in1_q    <= (r_a >= WIN_FIRST) && (r_a <= WIN_LAST);
   r_room1_q  <= WIN_LAST - r_a;
   r_a_q      <= r_a1_q;
   r_n_q      <= r_n;
   r_endb_q   <= 7'(r_a1_q[2:0]) + 7'(r_n) - 7'd1;
   r_win_ok_q <= r_in1_q && (r_room1_q >= 32'(r_n) - 32'd1);
   r_segend_q <= (r_rem1_q == 17'(r_n));
   r_age_q    <= r_issue ? 2'b11 : (r_age_q >> 1);
  end
 end
 wire       r_try    = (st_q == S_RUN) && rw_valid && !stop_q && (r_age_q == 2'd0) && !ar_pend_q &&
                       (mcnt_q < (MW+1)'(RD_MAX_OUT)) && (ffree >= (PW+1)'(r_n_q));
 assign     r_issue  = r_try && r_win_ok_q;
 assign     rw_next  = r_issue && r_segend_q;

 wire [2:0] h_s    = mq_s[mrd_q];
 wire [7:0] h_n    = mq_n[mrd_q];
 wire [7:0] r_left = r_first_q ? h_n : r_brem_q;
 wire [2:0] r_lo   = r_first_q ? h_s : 3'd0;
 wire [3:0] r_av   = 4'd8 - {1'b0, r_lo};
 wire [3:0] r_cnt  = (r_left < 8'(r_av)) ? r_left[3:0] : r_av;
 wire       r_explast = (r_left == 8'(r_cnt));
 wire [MW:0] r_outst  = mcnt_q - (MW+1)'(ar_pend_q);
 assign rready_o   = (st_q == S_RUN);
 wire       r_beat = rvalid_i && rready_o;
 wire       r_bad  = r_beat && (r_outst == '0 || rid_i != 2'd0 || rlast_i != r_explast);
 wire       r_pop  = r_beat && rlast_i && r_outst != '0;
 wire       r_push = r_beat && !r_bad && rresp_i == 2'b00 && !jerr_q;

 always_comb begin
  for (int L = 0; L < 8; L++) begin
   logic [2:0] j;
   j = 3'(L) - wp_q[2:0];
   lane_we[L]   = r_push && ({1'b0, j} < r_cnt);
   lane_wrow[L] = wp_q[RW+2:3] + RW'(3'(L) < wp_q[2:0]);
   lane_wdat[L] = rdata_i[8*(3'(r_lo + j)) +: 8];
  end
 end

 // ------------------------------------------------------------------ writer
 logic [15:0] w_off_q;
 logic        aw_pend_q;
 logic [31:0] awaddr_q;
 logic [3:0]  awlen_q;
 logic        w_act_q, w_first_q;
 logic [2:0]  w_d_q;
 logic [7:0]  w_brem_q;
 logic [3:0]  boc_q;                            // AW latched, B not yet received
 logic        wvalid_q, wlast_q;
 logic [63:0] wdata_q;
 logic [7:0]  wstrb_q;

 // Burst geometry, two registered stages (timing: 100 MHz on xc7z020-1):
 //   stage 1: segment address, bytes left in the segment, distance to the end of the DMA window
 //   stage 2: burst size (128 B / segment end / 4 KiB page), last beat, window check, segment end
 // w_age_q blocks the next issue for two cycles, so both stages always reflect the updated walk.
 logic [31:0] w_a1_q, w_room1_q;
 logic [16:0] w_rem1_q;
 logic        w_in1_q;
 logic [31:0] w_a_q;
 logic [7:0]  w_n_q;
 logic [6:0]  w_endb_q;
 logic        w_win_ok_q, w_segend_q;
 logic [1:0]  w_age_q;
 wire  [31:0] w_a  = ww_addr + {16'd0, w_off_q};
 wire  [12:0] w_pg = 13'd4096 - {1'b0, w_a1_q[11:0]};
 logic [7:0]  w_n;
 always_comb begin
  w_n = 8'd128 - {5'd0, w_a1_q[2:0]};
  if (w_rem1_q < 17'(w_n)) w_n = w_rem1_q[7:0];
  if (w_pg     < 13'(w_n)) w_n = w_pg[7:0];
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   w_a1_q <= '0; w_room1_q <= '0; w_rem1_q <= '0; w_in1_q <= 1'b0;
   w_a_q <= '0; w_n_q <= '0; w_endb_q <= '0; w_win_ok_q <= 1'b0; w_segend_q <= 1'b0; w_age_q <= '0;
  end else begin
   w_a1_q     <= w_a;
   w_rem1_q   <= {1'b0, d_run} - {1'b0, w_off_q};
   w_in1_q    <= (w_a >= WIN_FIRST) && (w_a <= WIN_LAST);
   w_room1_q  <= WIN_LAST - w_a;
   w_a_q      <= w_a1_q;
   w_n_q      <= w_n;
   w_endb_q   <= 7'(w_a1_q[2:0]) + 7'(w_n) - 7'd1;
   w_win_ok_q <= w_in1_q && (w_room1_q >= 32'(w_n) - 32'd1);
   w_segend_q <= (w_rem1_q == 17'(w_n));
   w_age_q    <= w_issue ? 2'b11 : (w_age_q >> 1);
  end
 end
 wire       w_try    = (st_q == S_RUN) && ww_valid && !stop_q && (w_age_q == 2'd0) && !aw_pend_q && !w_act_q &&
                       (boc_q < 4'(WR_MAX_OUT)) && ({1'b0, fcnt} >= (PW+1)'(w_n_q));
 assign     w_issue  = w_try && w_win_ok_q;
 assign     ww_next  = w_issue && w_segend_q;

 wire [2:0] w_lo   = w_first_q ? w_d_q : 3'd0;
 wire [3:0] w_av   = 4'd8 - {1'b0, w_lo};
 wire [3:0] w_cnt  = (w_brem_q < 8'(w_av)) ? w_brem_q[3:0] : w_av;
 wire       w_last = (w_brem_q == 8'(w_cnt));
 wire       w_load = w_act_q && (!wvalid_q || wready_i);
 logic [7:0]  win [8];
 logic [63:0] w_data;
 logic [7:0]  w_strb;
 always_comb begin
  for (int L = 0; L < 8; L++)
   lane_rrow[L] = rp_q[RW+2:3] + RW'(3'(L) < rp_q[2:0]);
  for (int j = 0; j < 8; j++) win[j] = lane_rdat[3'(rp_q[2:0] + 3'(j))];
  for (int k = 0; k < 8; k++) begin
   logic [2:0] idx;
   idx = 3'(k) - w_lo;
   w_strb[k] = (3'(k) >= w_lo) && ({1'b0, idx} < w_cnt);
   w_data[8*k +: 8] = w_strb[k] ? win[idx] : 8'd0;
  end
 end

 assign bready_o = (st_q == S_RUN);
 wire   b_beat   = bvalid_i && bready_o;
 wire [3:0] b_outst = boc_q - 4'(aw_pend_q);
 wire   b_bad    = b_beat && (b_outst == 4'd0 || bid_i != 2'd0);

 // ------------------------------------------------------------------ completion / errors
 wire rd_fin = (stop_q || !rw_valid) && (mcnt_q == '0);
 wire wr_fin = (stop_q || !ww_valid) && !w_act_q && !wvalid_q && (boc_q == 4'd0);
 wire run_end = (st_q == S_RUN) && rd_fin && wr_fin;

 logic       err_set;
 logic [7:0] err_code;
 always_comb begin
  err_set = 1'b1; err_code = 8'd0;
  if (r_bad || b_bad)                                   err_code = E_PROTO;
  else if (r_beat && rresp_i != 2'b00)                  err_code = E_RRESP;
  else if (b_beat && bresp_i != 2'b00)                  err_code = E_BRESP;
  else if ((r_try && !r_win_ok_q) || (w_try && !w_win_ok_q)) err_code = E_RANGE;
  else if (abort_req && (st_q == S_RUN))                err_code = E_ABORT;
  else err_set = 1'b0;
 end

 assign busy_o    = !idle;
 assign bus_req_o = (st_q == S_GRANT) || (st_q == S_RUN);
 assign irq_o     = irq_en_q && (done_q || err_q);
 assign araddr_o  = araddr_q;
 assign arlen_o   = {4'd0, arlen_q};
 assign arvalid_o = ar_pend_q;
 assign awaddr_o  = awaddr_q;
 assign awlen_o   = {4'd0, awlen_q};
 assign awvalid_o = aw_pend_q;
 assign wvalid_o  = wvalid_q;
 assign wdata_o   = wdata_q;
 assign wstrb_o   = wstrb_q;
 assign wlast_o   = wlast_q;

 wire [40:0] ts_mul = ts_q * vcs_q;
 wire [40:0] td_mul = td_q * vcd_q;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   st_q <= S_IDLE;
   for (int i = 0; i < 10; i++) begin src_q[i] <= 32'd0; dst_q[i] <= 32'd0; end
   irq_en_q <= 1'b0; done_q <= 1'b0; err_q <= 1'b0; code_q <= 8'd0; cyc_q <= 32'd0;
   jerr_q <= 1'b0; jcode_q <= 8'd0;
   ts_q <= '0; td_q <= '0; vstep_q <= '0; vcs_q <= '0; vcd_q <= '0; stop_q <= 1'b0;
   wp_q <= '0; rp_q <= '0; rsv_q <= '0;
   r_off_q <= '0; ar_pend_q <= 1'b0; araddr_q <= '0; arlen_q <= '0;
   for (int i = 0; i < RD_MAX_OUT; i++) begin mq_s[i] <= '0; mq_n[i] <= '0; end
   mwr_q <= '0; mrd_q <= '0; mcnt_q <= '0; r_first_q <= 1'b1; r_brem_q <= '0;
   w_off_q <= '0; aw_pend_q <= 1'b0; awaddr_q <= '0; awlen_q <= '0;
   w_act_q <= 1'b0; w_first_q <= 1'b0; w_d_q <= '0; w_brem_q <= '0; boc_q <= '0;
   wvalid_q <= 1'b0; wlast_q <= 1'b0; wdata_q <= '0; wstrb_q <= '0;
  end else begin
   // ---- register writes
   if (reg_wr) begin
    if (is_src) src_q[d_idx] <= reg_wdata_i;
    if (is_dst) dst_q[d_idx] <= reg_wdata_i;
    if (reg_addr_i == 8'h04) irq_en_q <= reg_wdata_i[2];
    if (reg_addr_i == 8'h08) begin
     if (reg_wdata_i[1]) done_q <= 1'b0;
     if (reg_wdata_i[2]) begin err_q <= 1'b0; code_q <= 8'd0; end
    end
   end
   if (!idle) cyc_q <= cyc_q + 32'd1;

   case (st_q)
    S_IDLE: if (start_req) begin
     st_q <= S_VAL; vstep_q <= 3'd0; stop_q <= 1'b0; cyc_q <= 32'd1;
     done_q <= 1'b0; err_q <= 1'b0; code_q <= 8'd0; jerr_q <= 1'b0; jcode_q <= 8'd0;
     wp_q <= '0; rp_q <= '0; rsv_q <= '0;
     r_off_q <= '0; mwr_q <= '0; mrd_q <= '0; mcnt_q <= '0; r_first_q <= 1'b1;
     w_off_q <= '0; w_act_q <= 1'b0; boc_q <= '0;
    end
    S_VAL: begin
     vstep_q <= vstep_q + 3'd1;
     vcs_q   <= s_cnt[2'(vstep_q)];   // consumed at vstep_q + 1 (steps 1..4 use CNT1..CNT4)
     vcd_q   <= d_cnt[2'(vstep_q)];
     if (vstep_q == 3'd0) begin
      ts_q <= 25'(s_run); td_q <= 25'(d_run);
      if (src_q[1][31:16] != 16'd0 || dst_q[1][31:16] != 16'd0 || s_run == 16'd0 || d_run == 16'd0 ||
          src_q[2][31:16] != 0 || src_q[4][31:16] != 0 || src_q[6][31:16] != 0 || src_q[8][31:16] != 0 ||
          dst_q[2][31:16] != 0 || dst_q[4][31:16] != 0 || dst_q[6][31:16] != 0 || dst_q[8][31:16] != 0 ||
          s_cnt[0] == 0 || s_cnt[1] == 0 || s_cnt[2] == 0 || s_cnt[3] == 0 ||
          d_cnt[0] == 0 || d_cnt[1] == 0 || d_cnt[2] == 0 || d_cnt[3] == 0) begin
       st_q <= S_IDLE; err_q <= 1'b1; code_q <= E_DESC;
      end
     end else if (vstep_q <= 3'd4) begin
      ts_q <= (ts_mul > 41'h100_0000) ? 25'h100_0001 : ts_mul[24:0];   // saturate above 16 MiB
      td_q <= (td_mul > 41'h100_0000) ? 25'h100_0001 : td_mul[24:0];
     end else begin
      if (ts_q > 25'h100_0000)  begin st_q <= S_IDLE; err_q <= 1'b1; code_q <= E_BIG;  end
      else if (ts_q != td_q)    begin st_q <= S_IDLE; err_q <= 1'b1; code_q <= E_SIZE; end
      else st_q <= S_GRANT;
     end
     if (abort_req) begin st_q <= S_IDLE; err_q <= 1'b1; code_q <= E_ABORT; end
    end
    S_GRANT: begin
     if (abort_req) begin st_q <= S_IDLE; err_q <= 1'b1; code_q <= E_ABORT; end
     else if (bus_gnt_i) st_q <= S_RUN;
    end
    default: begin // S_RUN
     if (err_set) begin
      stop_q <= 1'b1;
      if (!jerr_q) begin jerr_q <= 1'b1; jcode_q <= err_code; end
     end
     if (run_end) begin
      st_q <= S_IDLE;
      if (jerr_q || err_set) begin err_q <= 1'b1; code_q <= jerr_q ? jcode_q : err_code; end
      else done_q <= 1'b1;
     end
    end
   endcase

   // ---- reader: AR issue
   if (r_issue) begin
    ar_pend_q <= 1'b1;
    araddr_q  <= {r_a_q[31:3], 3'b000};
    arlen_q   <= r_endb_q[6:3];
    mq_s[mwr_q] <= r_a_q[2:0]; mq_n[mwr_q] <= r_n_q; mwr_q <= mwr_q + 1'b1;
    r_off_q   <= r_segend_q ? 16'd0 : r_off_q + 16'(r_n_q);
   end else if (arvalid_o && arready_i) ar_pend_q <= 1'b0;
   // ---- reader: R beats
   if (r_beat) begin
    if (rlast_i) r_first_q <= 1'b1;
    else begin r_first_q <= 1'b0; r_brem_q <= r_left - 8'(r_cnt); end
    if (r_pop) mrd_q <= mrd_q + 1'b1;
   end
   mcnt_q <= mcnt_q + (MW+1)'(r_issue) - (MW+1)'(r_pop);
   if (r_push) wp_q <= wp_q + PW'(r_cnt);
   rsv_q <= rsv_q + (r_issue ? (PW+1)'(r_n_q) : '0) - ((r_beat && !r_bad) ? (PW+1)'(r_cnt) : '0);

   // ---- writer: AW issue
   if (w_issue) begin
    aw_pend_q <= 1'b1;
    awaddr_q  <= {w_a_q[31:3], 3'b000};
    awlen_q   <= w_endb_q[6:3];
    w_act_q <= 1'b1; w_first_q <= 1'b1; w_d_q <= w_a_q[2:0]; w_brem_q <= w_n_q;
    w_off_q <= w_segend_q ? 16'd0 : w_off_q + 16'(w_n_q);
   end else if (awvalid_o && awready_i) aw_pend_q <= 1'b0;
   // ---- writer: W stage
   if (w_load) begin
    wvalid_q <= 1'b1; wdata_q <= w_data; wstrb_q <= w_strb; wlast_q <= w_last;
    rp_q <= rp_q + PW'(w_cnt);
    w_brem_q <= w_brem_q - 8'(w_cnt); w_first_q <= 1'b0;
    if (w_last) w_act_q <= 1'b0;
   end else if (wvalid_q && wready_i) begin
    wvalid_q <= 1'b0; wlast_q <= 1'b0;
   end
   boc_q <= boc_q + 4'(w_issue) - 4'(b_beat && b_outst != 4'd0);

   // START has the last word: the running counters above are updated unconditionally, so a clear in
   // the state case would be overwritten. After a protocol error (early RLAST / bad RID) the bytes
   // reserved for the broken burst never arrive; without this clear rsv_q leaked into the next job.
   if (start_req) begin
    rsv_q <= '0; mcnt_q <= '0; boc_q <= '0;
   end
  end
 end

`ifndef SYNTHESIS
 TME_fifo_bound: assert property (@(posedge clk_i) disable iff(!rst_ni)
  ({1'b0, fcnt} + rsv_q) <= (PW+1)'(BUF_BYTES));
 TME_ar_stable: assert property (@(posedge clk_i) disable iff(!rst_ni)
  arvalid_o && !arready_i |=> arvalid_o && $stable({araddr_o, arlen_o}));
 TME_aw_stable: assert property (@(posedge clk_i) disable iff(!rst_ni)
  awvalid_o && !awready_i |=> awvalid_o && $stable({awaddr_o, awlen_o}));
 TME_w_stable: assert property (@(posedge clk_i) disable iff(!rst_ni)
  wvalid_o && !wready_i |=> wvalid_o && $stable({wdata_o, wstrb_o, wlast_o}));
 TME_4k_ar: assert property (@(posedge clk_i) disable iff(!rst_ni)
  arvalid_o |-> 13'(araddr_o[11:0]) + 13'(arlen_o) * 13'd8 + 13'd8 <= 13'd4096);
 TME_4k_aw: assert property (@(posedge clk_i) disable iff(!rst_ni)
  awvalid_o |-> 13'(awaddr_o[11:0]) + 13'(awlen_o) * 13'd8 + 13'd8 <= 13'd4096);
 TME_owned: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (arvalid_o || awvalid_o || wvalid_o) |-> bus_gnt_i && st_q == S_RUN);
 // DONE / ERROR / IRQ only exist for a retired job.
 TME_status_retired: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (done_q || err_q || irq_o) |-> st_q == S_IDLE);
 TME_clean_start: assert property (@(posedge clk_i) disable iff(!rst_ni)
  st_q == S_GRANT && bus_gnt_i |-> rsv_q == '0 && mcnt_q == '0 && boc_q == 4'd0 && fcnt == '0);
 TME_clean_done: assert property (@(posedge clk_i) disable iff(!rst_ni)
  run_end && !stop_q |-> fcnt == '0 && rsv_q == '0);
`endif
endmodule
