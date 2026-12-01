// Direct 3x3 convolution window generator (Phase B2, Gate B decisions B-D1..B-D6).
// Owns logical READ_A stages when wg_en_i == 1, issues private <=512 B aligned row refills
// on the shared npu_axi_dma port, scatters dense INT8 NHWC input rows into an 8-bank x 4-row
// distributed-RAM line buffer, and emits valid_k 64-bit Packed-A words into scratchpad A.
module npu_window_gen (
 input  logic        clk_i,
 input  logic        rst_ni,
 input  logic        job_start_i,
 input  logic        sync_clear_i,
 input  logic        abort_i,

 // Active job geometry (latched in npu_csr at accepted START)
 input  logic        wg_en_i,
 input  logic [7:0]  wg_w_i,
 input  logic [7:0]  wg_h_i,
 input  logic [7:0]  wg_cin_i,
 input  logic        wg_pad_i,
 input  logic [7:0]  wg_wout_i,
 input  logic [10:0] wg_row_bytes_i,
 input  logic [63:0] a_base_i,

 // Logical READ_A stage handshake with npu_controller
 input  logic        stage_valid_i,
 input  logic [7:0]  mt_i,
 input  logic [5:0]  q_i,
 input  logic [3:0]  rows_i,
 input  logic [6:0]  valid_k_i,
 output logic        stage_ready_o,
 output logic        done_valid_o,
 output logic        done_ok_o,
 output logic        done_quiesced_o,
 input  logic        done_ready_i,

 // Private row-refill DMA master port (muxed onto npu_axi_dma during READ_A)
 output logic        dma_cmd_valid_o,
 output logic [63:0] dma_cmd_addr_o,
 output logic [9:0]  dma_cmd_bytes_o,
 input  logic        dma_cmd_ready_i,
 input  logic        dma_done_valid_i,
 input  logic        dma_done_ok_i,
 input  logic        dma_done_quiesced_i,
 output logic        dma_done_ready_o,
 input  logic        dma_beat_valid_i,
 input  logic [63:0] dma_beat_data_i,

 // Registered Packed-A write port to scratchpad A
 output logic        a_we_o,
 output logic [5:0]  a_word_o,
 output logic [63:0] a_data_o
);
 localparam logic [3:0]
  ST_IDLE         = 4'd0,
  ST_PREP         = 4'd1,
  ST_ROW_SETUP    = 4'd2,
  ST_CMD_ISSUE    = 4'd3,
  ST_CMD_WAIT     = 4'd4,
  ST_SLOW_LOAD    = 4'd5,
  ST_SLOW_SCATTER = 4'd6,
  ST_GEN          = 4'd7,
  ST_GEN_DRAIN1   = 4'd8,
  ST_GEN_DRAIN2   = 4'd9,
  ST_DONE         = 4'd10;

 logic [3:0] state_q;

 // Job-scoped precomputed constants (captured on job_start_i)
 logic [7:0]  cin_m1_q;
 logic [3:0]  wg_cg_lo_q;
 logic [3:0]  wg_cg_m1_q;
 logic        fast_f1_q; // Cin % 8 == 0 (8, 16, ..., 128)
 logic        fast_f2_q; // Cin < 8 (1..7)
 logic        fast_any_q;

 // Tile & resident-row tracking across the job
 logic [7:0]  prev_mt_q;
 logic [7:0]  oh0_q, ow0_q;
 logic [8:0]  next_fetch_y_q;
 logic [23:0] next_row_start_q;
 logic [3:0]  slot_valid_q;
 logic [7:0]  slot_tag_q [0:3];

 // Current READ_A stage descriptors
 logic [3:0]  rows_q;
 logic [5:0]  vk_m1_q;
 logic        straddle_q;
 logic [3:0]  split_lane_q;

 // Row-refill DMA & scatter state
 logic [63:0] cur_dma_addr_q;
 logic [10:0] rem_aligned_q;
 logic [2:0]  row_skip_q;
 logic [10:0] row_rem_q;
 logic [7:0]  sc_ix_q;
 logic [7:0]  sc_ci_q;
 logic [3:0]  sc_pix_wbase_q;
 logic        fast_beat_v_q;
 logic [63:0] fast_beat_d_q;

 // Slow-path 512 B (64 x 64-bit) command staging buffer in distributed RAM
 (* ram_style = "distributed" *) logic [63:0] cmd_buf [0:63];
 logic [6:0]  buf_wr_q, buf_rd_q;
 logic [63:0] slow_beat_d_q;
 logic [3:0]  slow_j_q;

 // Output generation counters & 2-stage pipeline (R1: linebuf read+byte mux, R2: rotate+mask+merge)
 logic [1:0]  kh_q, kw_q;
 logic [7:0]  ci_gen_q;
 logic [5:0]  u_q;
 logic        pass_q;

 logic        s1_valid_q;
 logic [5:0]  s1_u_q;
 logic        s1_commit_q;
 logic        s1_pass1_q;
 logic [2:0]  s1_rot_q;
 logic [7:0]  s1_lane_valid_q;
 logic [7:0][7:0] s1_bank_bytes_q;

 logic [63:0] partial_word_q;
 logic        a_we_q;
 logic [5:0]  a_word_q;
 logic [63:0] a_data_q;

 logic        done_ok_q, done_quiesced_q;

 // Line buffer interconnect
 logic [7:0][5:0]  lb_waddr;
 logic [7:0][7:0]  lb_wbe;
 logic [7:0][63:0] lb_wdata;
 logic [7:0][5:0]  lb_raddr;
 logic [2:0]       lb_rbyte_sel;
 logic [7:0][7:0]  lb_rdata_byte;

 npu_window_linebuf u_linebuf (
  .clk_i        (clk_i),
  .waddr_i      (lb_waddr),
  .wbe_i        (lb_wbe),
  .wdata_i      (lb_wdata),
  .raddr_i      (lb_raddr),
  .rbyte_sel_i  (lb_rbyte_sel),
  .rdata_byte_o (lb_rdata_byte)
 );

 // ---------------------------------------------------------------------------
 // Precomputed helpers for tile advance, row bounds, and scatter
 // ---------------------------------------------------------------------------
 wire [4:0] init_cg_w = 5'(wg_cin_i[7:3]) + 5'(|wg_cin_i[2:0]);

 // Advance (oh0_q, ow0_q) by +8 mod wg_wout_i when mt advances
 wire [8:0] ow0_plus8_w = {1'b0, ow0_q} + 9'd8;
 wire       ow0_wrap_w  = (ow0_plus8_w >= {1'b0, wg_wout_i});
 wire [7:0] oh0_next_w  = ow0_wrap_w ? (oh0_q + 8'd1) : oh0_q;
 wire [7:0] ow0_next_w  = ow0_wrap_w ? 8'(ow0_plus8_w - {1'b0, wg_wout_i}) : ow0_plus8_w[7:0];

 // ST_PREP geometry
 wire [8:0] last_ow_w    = {1'b0, ow0_q} + {5'd0, rows_q - 4'd1};
 wire       prep_strad_w = (last_ow_w >= {1'b0, wg_wout_i});
 wire [3:0] prep_split_w = prep_strad_w ? 4'({1'b0, wg_wout_i} - {1'b0, ow0_q}) : rows_q;
 wire [7:0] prep_oh_hi_w = oh0_q + {7'd0, prep_strad_w};
 wire [8:0] prep_yhi_u_w = {1'b0, prep_oh_hi_w} + 9'd2 - {8'd0, wg_pad_i};
 wire [7:0] prep_yhi_w   = (prep_yhi_u_w >= {1'b0, wg_h_i}) ? (wg_h_i - 8'd1) : prep_yhi_u_w[7:0];

 // ST_ROW_SETUP aligned byte bounds (exact 11-bit arithmetic, max 1032 B)
 wire [23:0] row_lo_off_w  = {next_row_start_q[23:3], 3'b000};
 wire [10:0] row_aligned_w = ({8'd0, next_row_start_q[2:0]} + wg_row_bytes_i + 11'd7) & 11'h7F8;

 // Slow-path chunk size (1..8 bytes within current (ix, cg) word)
 wire [3:0] slow_left_beat_w = 4'd8 - slow_j_q;
 wire [3:0] slow_left_cg_w   = 4'd8 - {1'b0, sc_ci_q[2:0]};
 wire [7:0] slow_pix_rem_w   = wg_cin_i - sc_ci_q;
 wire [3:0] slow_left_pix_w  = (slow_pix_rem_w >= 8'd8) ? 4'd8 : slow_pix_rem_w[3:0];
 wire [3:0] slow_left_row_w  = (row_rem_q >= 11'd8) ? 4'd8 : row_rem_q[3:0];
 wire [3:0] slow_min0_w      = (slow_left_beat_w < slow_left_cg_w) ? slow_left_beat_w : slow_left_cg_w;
 wire [3:0] slow_min1_w      = (slow_left_pix_w  < slow_left_row_w) ? slow_left_pix_w  : slow_left_row_w;
 wire [3:0] slow_take_w      = (slow_min0_w < slow_min1_w) ? slow_min0_w : slow_min1_w;

 // Fast-path F2 (Cin < 8) combinational scatter decode
 logic [7:0]  f2_ix_next;
 logic [2:0]  f2_ci_next;
 logic [3:0]  f2_valid_cnt;
 logic [7:0][5:0]  f2_waddr;
 logic [7:0][7:0]  f2_wbe;
 logic [7:0][63:0] f2_wdata;

 always_comb begin
  logic [3:0] max_in_beat;
  logic [7:0] t_ix;
  logic [2:0] t_ci;
  max_in_beat  = 4'd8 - {1'b0, row_skip_q};
  f2_valid_cnt = (row_rem_q >= {7'd0, max_in_beat}) ? max_in_beat : row_rem_q[3:0];
  t_ix = sc_ix_q;
  t_ci = sc_ci_q[2:0];
  for (int b = 0; b < 8; b++) begin
   f2_waddr[b] = 6'd0;
   f2_wbe[b]   = 8'd0;
   f2_wdata[b] = 64'd0;
  end
  for (int j = 0; j < 8; j++) begin
   if (({1'b0, j[2:0]} >= {1'b0, row_skip_q}) &&
       ({1'b0, j[2:0]} < ({1'b0, row_skip_q} + f2_valid_cnt))) begin
    f2_waddr[t_ix[2:0]]                = {next_fetch_y_q[1:0], t_ix[6:3]};
    f2_wbe[t_ix[2:0]][t_ci]            = 1'b1;
    f2_wdata[t_ix[2:0]][8*t_ci +: 8]   = fast_beat_d_q[8*j +: 8];
    if (t_ci == cin_m1_q[2:0]) begin
     t_ci = 3'd0;
     t_ix = t_ix + 8'd1;
    end else begin
     t_ci = t_ci + 3'd1;
    end
   end
  end
  f2_ix_next = t_ix;
  f2_ci_next = t_ci;
 end

 // Line-buffer write port mux (F1 / F2 / Slow scatter)
 always_comb begin
  logic [2:0] sb;
  logic [2:0] src_j;
  sb    = sc_ix_q[2:0];
  src_j = 3'd0;
  for (int b = 0; b < 8; b++) begin
   lb_waddr[b] = 6'd0;
   lb_wbe[b]   = 8'd0;
   lb_wdata[b] = 64'd0;
  end
  if (!abort_i && !sync_clear_i) begin
   if (state_q == ST_CMD_WAIT && fast_beat_v_q) begin
    if (fast_f1_q) begin
     lb_waddr[sc_ix_q[2:0]] = {next_fetch_y_q[1:0], 4'(sc_pix_wbase_q + sc_ci_q[3:0])};
     lb_wbe[sc_ix_q[2:0]]   = 8'hFF;
     lb_wdata[sc_ix_q[2:0]] = fast_beat_d_q;
    end else if (fast_f2_q) begin
     lb_waddr = f2_waddr;
     lb_wbe   = f2_wbe;
     lb_wdata = f2_wdata;
    end
   end else if (state_q == ST_SLOW_SCATTER) begin
    lb_waddr[sb] = {next_fetch_y_q[1:0], 4'(sc_pix_wbase_q + sc_ci_q[6:3])};
    for (int k = 0; k < 8; k++) begin
     if (({1'b0, k[2:0]} >= {1'b0, sc_ci_q[2:0]}) &&
         ({1'b0, k[2:0]} < ({1'b0, sc_ci_q[2:0]} + slow_take_w))) begin
      src_j = 3'(slow_j_q[2:0] + k[2:0] - sc_ci_q[2:0]);
      lb_wbe[sb][k]            = 1'b1;
      lb_wdata[sb][8*k +: 8]   = slow_beat_d_q[8*src_j +: 8];
     end
    end
   end
  end
 end

 // ---------------------------------------------------------------------------
 // Output generation Stage R1 (issue read addresses & masks to line buffer)
 // ---------------------------------------------------------------------------
 logic signed [9:0] gen_iy_s;
 logic              gen_iy_valid;
 logic signed [9:0] gen_ix_base_s;
 logic [2:0]        gen_rot;
 logic [3:0]        gen_word0, gen_word1;
 logic [7:0]        gen_lane_valid;

 always_comb begin
  logic [7:0] oh_cur;
  logic       gen_slot_hit;
  oh_cur       = pass_q ? (oh0_q + 8'd1) : oh0_q;
  gen_iy_s     = $signed({2'b00, oh_cur}) + $signed({8'd0, kh_q}) - $signed({9'd0, wg_pad_i});
  gen_iy_valid = (gen_iy_s >= 10'sd0) && (gen_iy_s < $signed({2'b00, wg_h_i}));
  gen_slot_hit = slot_valid_q[gen_iy_s[1:0]] && (slot_tag_q[gen_iy_s[1:0]] == gen_iy_s[7:0]);
  if (!pass_q) begin
   gen_ix_base_s = $signed({2'b00, ow0_q}) + $signed({8'd0, kw_q}) - $signed({9'd0, wg_pad_i});
  end else begin
   gen_ix_base_s = $signed({8'd0, kw_q}) - $signed({9'd0, wg_pad_i}) - $signed({6'd0, split_lane_q});
  end
  gen_rot   = gen_ix_base_s[2:0];
  gen_word0 = 4'((gen_ix_base_s[6:3] * wg_cg_lo_q) + ci_gen_q[6:3]);
  gen_word1 = 4'(gen_word0 + wg_cg_lo_q);

  for (int b = 0; b < 8; b++) begin
   lb_raddr[b] = {gen_iy_s[1:0], (b[2:0] >= gen_rot) ? gen_word0 : gen_word1};
  end
  lb_rbyte_sel = ci_gen_q[2:0];

  for (int i = 0; i < 8; i++) begin
   logic signed [9:0] ix_i;
   logic lane_in_pass;
   ix_i = gen_ix_base_s + $signed({7'd0, i[2:0]});
   if (!pass_q) begin
    lane_in_pass = ({1'b0, i[2:0]} < split_lane_q);
   end else begin
    lane_in_pass = ({1'b0, i[2:0]} >= split_lane_q) && ({1'b0, i[2:0]} < rows_q);
   end
   gen_lane_valid[i] = lane_in_pass && gen_iy_valid && gen_slot_hit &&
                       (ix_i >= 10'sd0) && (ix_i < $signed({2'b00, wg_w_i}));
  end
 end

 // ---------------------------------------------------------------------------
 // Output generation Stage R2 (rotate bank bytes into lanes, mask & merge)
 // ---------------------------------------------------------------------------
 logic [63:0] s2_masked_word;
 always_comb begin
  for (int i = 0; i < 8; i++) begin
   logic [2:0] b_sel;
   b_sel = 3'(s1_rot_q + i[2:0]);
   s2_masked_word[8*i +: 8] = s1_lane_valid_q[i] ? s1_bank_bytes_q[b_sel] : 8'h00;
  end
 end

 // ---------------------------------------------------------------------------
 // External handshakes and outputs
 // ---------------------------------------------------------------------------
 assign stage_ready_o    = (state_q == ST_IDLE);
 assign done_valid_o     = (state_q == ST_DONE);
 assign done_ok_o        = done_ok_q;
 assign done_quiesced_o  = done_quiesced_q;

 assign dma_cmd_valid_o  = (state_q == ST_CMD_ISSUE) && !abort_i;
 assign dma_cmd_addr_o   = cur_dma_addr_q;
 assign dma_cmd_bytes_o  = (rem_aligned_q > 11'd512) ? 10'd512 : rem_aligned_q[9:0];
 assign dma_done_ready_o = (state_q == ST_CMD_WAIT);

 assign a_we_o           = a_we_q && !abort_i && !sync_clear_i;
 assign a_word_o         = a_word_q;
 assign a_data_o         = a_data_q;

 // Command buffer distributed RAM write
 always_ff @(posedge clk_i) begin
  if (state_q == ST_CMD_WAIT && !fast_any_q && dma_beat_valid_i && !abort_i && !sync_clear_i) begin
   cmd_buf[buf_wr_q[5:0]] <= dma_beat_data_i;
  end
 end

 // ---------------------------------------------------------------------------
 // Main sequential control & pipelines
 // ---------------------------------------------------------------------------
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   state_q          <= ST_IDLE;
   cin_m1_q         <= 8'd0;
   wg_cg_lo_q       <= 4'd1;
   wg_cg_m1_q       <= 4'd0;
   fast_f1_q        <= 1'b0;
   fast_f2_q        <= 1'b0;
   fast_any_q       <= 1'b0;
   prev_mt_q        <= 8'd0;
   oh0_q            <= 8'd0;
   ow0_q            <= 8'd0;
   next_fetch_y_q   <= 9'd0;
   next_row_start_q <= 24'd0;
   slot_valid_q     <= 4'd0;
   for (int s = 0; s < 4; s++) slot_tag_q[s] <= 8'd0;
   rows_q           <= 4'd0;
   vk_m1_q          <= 6'd0;
   straddle_q       <= 1'b0;
   split_lane_q     <= 4'd0;
   cur_dma_addr_q   <= 64'd0;
   rem_aligned_q    <= 11'd0;
   row_skip_q       <= 3'd0;
   row_rem_q        <= 11'd0;
   sc_ix_q          <= 8'd0;
   sc_ci_q          <= 8'd0;
   sc_pix_wbase_q   <= 4'd0;
   fast_beat_v_q    <= 1'b0;
   fast_beat_d_q    <= 64'd0;
   buf_wr_q         <= 7'd0;
   buf_rd_q         <= 7'd0;
   slow_beat_d_q    <= 64'd0;
   slow_j_q         <= 4'd0;
   kh_q             <= 2'd0;
   kw_q             <= 2'd0;
   ci_gen_q         <= 8'd0;
   u_q              <= 6'd0;
   pass_q           <= 1'b0;
   s1_valid_q       <= 1'b0;
   s1_u_q           <= 6'd0;
   s1_commit_q      <= 1'b0;
   s1_pass1_q       <= 1'b0;
   s1_rot_q         <= 3'd0;
   s1_lane_valid_q  <= 8'd0;
   s1_bank_bytes_q  <= '0;
   partial_word_q   <= 64'd0;
   a_we_q           <= 1'b0;
   a_word_q         <= 6'd0;
   a_data_q         <= 64'd0;
   done_ok_q        <= 1'b0;
   done_quiesced_q  <= 1'b1;
  end else if (sync_clear_i || job_start_i) begin
   state_q          <= ST_IDLE;
   prev_mt_q        <= 8'd0;
   oh0_q            <= 8'd0;
   ow0_q            <= 8'd0;
   next_fetch_y_q   <= 9'd0;
   next_row_start_q <= 24'd0;
   slot_valid_q     <= 4'd0;
   for (int s = 0; s < 4; s++) slot_tag_q[s] <= 8'd0;
   fast_beat_v_q    <= 1'b0;
   buf_wr_q         <= 7'd0;
   buf_rd_q         <= 7'd0;
   kh_q             <= 2'd0;
   kw_q             <= 2'd0;
   ci_gen_q         <= 8'd0;
   u_q              <= 6'd0;
   pass_q           <= 1'b0;
   s1_valid_q       <= 1'b0;
   partial_word_q   <= 64'd0;
   a_we_q           <= 1'b0;
   done_ok_q        <= 1'b0;
   done_quiesced_q  <= 1'b1;
   if (job_start_i && wg_en_i) begin
    cin_m1_q   <= wg_cin_i - 8'd1;
    wg_cg_lo_q <= init_cg_w[3:0];
    wg_cg_m1_q <= 4'(init_cg_w - 5'd1);
    fast_f1_q  <= (wg_cin_i[2:0] == 3'd0);
    fast_f2_q  <= (wg_cin_i < 8'd8);
    fast_any_q <= (wg_cin_i < 8'd8) || (wg_cin_i[2:0] == 3'd0);
   end
  end else begin
   // Default pipeline advance for Stage R2
   if (s1_valid_q && !abort_i) begin
    if (!s1_commit_q) begin
     partial_word_q <= s2_masked_word;
     a_we_q         <= 1'b0;
    end else begin
     a_we_q   <= 1'b1;
     a_word_q <= s1_u_q;
     a_data_q <= s1_pass1_q ? (partial_word_q | s2_masked_word) : s2_masked_word;
    end
   end else begin
    a_we_q <= 1'b0;
   end

   case (state_q)
    ST_IDLE: begin
     s1_valid_q    <= 1'b0;
     fast_beat_v_q <= 1'b0;
     if (stage_valid_i) begin
      rows_q  <= rows_i;
      vk_m1_q <= 6'(valid_k_i - 7'd1);
      if (q_i == 6'd0) begin
       kh_q     <= 2'd0;
       kw_q     <= 2'd0;
       ci_gen_q <= 8'd0;
      end
      if (mt_i != prev_mt_q) begin
       oh0_q     <= oh0_next_w;
       ow0_q     <= ow0_next_w;
       prev_mt_q <= mt_i;
      end
      state_q <= ST_PREP;
     end
    end

    ST_PREP: begin
     straddle_q   <= prep_strad_w;
     split_lane_q <= prep_split_w;
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else if (next_fetch_y_q <= {1'b0, prep_yhi_w}) begin
      state_q <= ST_ROW_SETUP;
     end else begin
      u_q        <= 6'd0;
      pass_q     <= 1'b0;
      s1_valid_q <= 1'b0;
      state_q    <= ST_GEN;
     end
    end

    ST_ROW_SETUP: begin
     slot_valid_q[next_fetch_y_q[1:0]] <= 1'b0;
     cur_dma_addr_q <= a_base_i + {40'd0, row_lo_off_w};
     rem_aligned_q  <= row_aligned_w;
     row_skip_q     <= next_row_start_q[2:0];
     row_rem_q      <= wg_row_bytes_i;
     sc_ix_q        <= 8'd0;
     sc_ci_q        <= 8'd0;
     sc_pix_wbase_q <= 4'd0;
     fast_beat_v_q  <= 1'b0;
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else begin
      state_q <= ST_CMD_ISSUE;
     end
    end

    ST_CMD_ISSUE: begin
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else if (dma_cmd_ready_i) begin
      cur_dma_addr_q <= cur_dma_addr_q + {54'd0, dma_cmd_bytes_o};
      rem_aligned_q  <= rem_aligned_q - {1'b0, dma_cmd_bytes_o};
      buf_wr_q       <= 7'd0;
      buf_rd_q       <= 7'd0;
      fast_beat_v_q  <= 1'b0;
      state_q        <= ST_CMD_WAIT;
     end
    end

    ST_CMD_WAIT: begin
     if (fast_any_q) begin
      fast_beat_v_q <= dma_beat_valid_i && !abort_i;
      if (dma_beat_valid_i) fast_beat_d_q <= dma_beat_data_i;
      if (fast_beat_v_q && !abort_i) begin
       if (fast_f1_q) begin
        if (sc_ci_q[3:0] == wg_cg_m1_q) begin
         sc_ci_q <= 8'd0;
         sc_ix_q <= sc_ix_q + 8'd1;
         if (sc_ix_q[2:0] == 3'd7) begin
          sc_pix_wbase_q <= 4'(sc_pix_wbase_q + wg_cg_lo_q);
         end
        end else begin
         sc_ci_q <= sc_ci_q + 8'd1;
        end
       end else begin
        sc_ix_q    <= f2_ix_next;
        sc_ci_q    <= {5'd0, f2_ci_next};
        row_rem_q  <= row_rem_q - {7'd0, f2_valid_cnt};
        row_skip_q <= 3'd0;
       end
      end
     end else begin
      if (dma_beat_valid_i && !abort_i) begin
       buf_wr_q <= buf_wr_q + 7'd1;
      end
     end

     if (dma_done_valid_i) begin
      fast_beat_v_q <= 1'b0;
      if (!dma_done_quiesced_i) begin
       done_ok_q       <= 1'b0;
       done_quiesced_q <= 1'b0;
       state_q         <= ST_DONE;
      end else if (!dma_done_ok_i || abort_i) begin
       done_ok_q       <= 1'b0;
       done_quiesced_q <= 1'b1;
       state_q         <= ST_DONE;
      end else if (fast_any_q) begin
       if (rem_aligned_q != 11'd0) begin
        state_q <= ST_CMD_ISSUE;
       end else begin
        slot_valid_q[next_fetch_y_q[1:0]] <= 1'b1;
        slot_tag_q[next_fetch_y_q[1:0]]   <= next_fetch_y_q[7:0];
        next_fetch_y_q                    <= next_fetch_y_q + 9'd1;
        next_row_start_q                  <= next_row_start_q + {13'd0, wg_row_bytes_i};
        state_q                           <= ST_PREP;
       end
      end else begin
       state_q <= ST_SLOW_LOAD;
      end
     end
    end

    ST_SLOW_LOAD: begin
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else if (buf_rd_q == buf_wr_q || row_rem_q == 11'd0) begin
      if (rem_aligned_q != 11'd0) begin
       state_q <= ST_CMD_ISSUE;
      end else begin
       slot_valid_q[next_fetch_y_q[1:0]] <= 1'b1;
       slot_tag_q[next_fetch_y_q[1:0]]   <= next_fetch_y_q[7:0];
       next_fetch_y_q                    <= next_fetch_y_q + 9'd1;
       next_row_start_q                  <= next_row_start_q + {13'd0, wg_row_bytes_i};
       state_q                           <= ST_PREP;
      end
     end else begin
      slow_beat_d_q <= cmd_buf[buf_rd_q[5:0]];
      buf_rd_q      <= buf_rd_q + 7'd1;
      slow_j_q      <= {1'b0, row_skip_q};
      row_skip_q    <= 3'd0;
      state_q       <= ST_SLOW_SCATTER;
     end
    end

    ST_SLOW_SCATTER: begin
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else begin
      row_rem_q <= row_rem_q - {7'd0, slow_take_w};
      slow_j_q  <= slow_j_q + slow_take_w;
      if ({1'b0, sc_ci_q} + {5'd0, slow_take_w} == {1'b0, wg_cin_i}) begin
       sc_ci_q <= 8'd0;
       sc_ix_q <= sc_ix_q + 8'd1;
       if (sc_ix_q[2:0] == 3'd7) begin
        sc_pix_wbase_q <= 4'(sc_pix_wbase_q + wg_cg_lo_q);
       end
      end else begin
       sc_ci_q <= sc_ci_q + {4'd0, slow_take_w};
      end
      if ((slow_j_q + slow_take_w == 4'd8) || (row_rem_q == {7'd0, slow_take_w})) begin
       state_q <= ST_SLOW_LOAD;
      end
     end
    end

    ST_GEN: begin
     if (abort_i) begin
      s1_valid_q      <= 1'b0;
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else begin
      s1_valid_q      <= 1'b1;
      s1_u_q          <= u_q;
      s1_commit_q     <= (!straddle_q) || pass_q;
      s1_pass1_q      <= pass_q;
      s1_rot_q        <= gen_rot;
      s1_lane_valid_q <= gen_lane_valid;
      s1_bank_bytes_q <= lb_rdata_byte;

      if ((!straddle_q) || pass_q) begin
       pass_q <= 1'b0;
       if (ci_gen_q == cin_m1_q) begin
        ci_gen_q <= 8'd0;
        if (kw_q == 2'd2) begin
         kw_q <= 2'd0;
         kh_q <= kh_q + 2'd1;
        end else begin
         kw_q <= kw_q + 2'd1;
        end
       end else begin
        ci_gen_q <= ci_gen_q + 8'd1;
       end

       if (u_q == vk_m1_q) begin
        state_q <= ST_GEN_DRAIN1;
       end else begin
        u_q <= u_q + 6'd1;
       end
      end else begin
       pass_q <= 1'b1;
      end
     end
    end

    ST_GEN_DRAIN1: begin
     s1_valid_q <= 1'b0;
     if (abort_i) begin
      done_ok_q       <= 1'b0;
      done_quiesced_q <= 1'b1;
      state_q         <= ST_DONE;
     end else begin
      state_q <= ST_GEN_DRAIN2;
     end
    end

    ST_GEN_DRAIN2: begin
     s1_valid_q      <= 1'b0;
     done_ok_q       <= !abort_i;
     done_quiesced_q <= 1'b1;
     state_q         <= ST_DONE;
    end

    ST_DONE: begin
     s1_valid_q <= 1'b0;
     if (done_ready_i) begin
      state_q <= ST_IDLE;
     end
    end

    default: begin
     state_q <= ST_IDLE;
    end
   endcase
  end
 end

`ifndef SYNTHESIS
 WG_slot_hit: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (state_q == ST_GEN) && !abort_i && (gen_lane_valid != 8'd0)
  |-> slot_valid_q[gen_iy_s[1:0]] && (slot_tag_q[gen_iy_s[1:0]] == gen_iy_s[7:0]));
 WG_cmd_aligned: assert property (@(posedge clk_i) disable iff(!rst_ni)
  dma_cmd_valid_o |-> (dma_cmd_addr_o[2:0] == 3'd0) && (dma_cmd_bytes_o[2:0] == 3'd0) &&
                      (dma_cmd_bytes_o >= 10'd8) && (dma_cmd_bytes_o <= 10'd512));
 WG_buf_bound: assert property (@(posedge clk_i) disable iff(!rst_ni)
  buf_wr_q <= 7'd64 && buf_rd_q <= buf_wr_q);
`endif
endmodule
