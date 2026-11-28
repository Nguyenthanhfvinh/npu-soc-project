/* Project: NPU ZedBoard
 * Author: Vinh (user)
 * AI Flow: VLSIT RTL Specification Change Implementation
 * AI Flow Page: fpga/zedboard/rtl_change_review.md
 * Date: 2026-11-29
 * Description: Programmable 32-channel and fixed MNIST two-lane inline VGU post-processor.
 */
`timescale 1ns/1ps

module m_cnn_postproc #(
  // Parameter Description: number of programmable VGU output channels supported.
  // Parameter values: 32; fixed by the VGU v1 architecture contract.
  // Parameter unit: channels
  parameter logic [31:0] PARA_CHANNELS = 32'd32,
  localparam logic [31:0] LPARA_MULT = 32'd1697394386,
  localparam logic [31:0] LPARA_MNIST_S = 32'd39,
  localparam logic [31:0] LPARA_SAFE_M0 = 32'h40000000,
  localparam logic [31:0] LPARA_SAFE_S = 32'd31,
  localparam logic [31:0] LPARA_PAIR_W = 32'd5,
  localparam logic [31:0] LPARA_NTILE_W = 32'd2,
  localparam logic [31:0] LPARA_DATA_IN_W = 32'd64,
  localparam logic [31:0] LPARA_DATA_OUT_W = 32'd16,
  localparam logic [31:0] LPARA_WORD_W = 32'd32,
  localparam logic [31:0] LPARA_M0_W = 32'd31,
  localparam logic [31:0] LPARA_SHIFT_W = 32'd6,
  localparam logic [31:0] LPARA_SAT_POS_9 = 32'd127,
  localparam logic [31:0] LPARA_SAT_NEG_9 = 32'd128,
  localparam logic [31:0] LPARA_MAX_INT8 = 32'd127
) (
  // PL clock and reset
  input  wire                                         i_clk_pl,
  input  wire                                         i_rst_n_pl,

  // Mode, tile channel group, and coefficient tables
  input  wire                                         i_cnn_int8,
  input  wire                                         i_vgu_relu,
  input  wire  [LPARA_NTILE_W-1:0]                    i_n_tile,
  input  wire  [PARA_CHANNELS-1:0][LPARA_WORD_W-1:0]  i_vgu_bias,
  input  wire  [PARA_CHANNELS-1:0][LPARA_M0_W-1:0]    i_vgu_m0,
  input  wire  [PARA_CHANNELS-1:0][LPARA_SHIFT_W-1:0] i_vgu_shift,

  // Input pair, per-lane pad flags, and recovery control
  input  wire                                         i_clear,
  input  wire                                         i_valid,
  input  wire                                         i_pad_0,
  input  wire                                         i_pad_1,
  input  wire  [LPARA_PAIR_W-1:0]                     i_pair,
  input  wire  [LPARA_DATA_IN_W-1:0]                  i_data,

  // Requantized channel pair and tile position
  output logic                                        o_valid,
  output logic [LPARA_PAIR_W-1:0]                     o_pair,
  output logic [LPARA_DATA_OUT_W-1:0]                 o_data
);
  logic [3:0] reg_valid;
  logic [LPARA_PAIR_W-1:0] reg_pair_0, reg_pair_1, reg_pair_2, reg_pair_3;

  // Four-stage valid shift register with synchronous recovery clear.
  always_ff @(posedge i_clk_pl or negedge i_rst_n_pl) begin : p_ff_valid
    if (!i_rst_n_pl) begin
      reg_valid <= '0;
    end else if (i_clear) begin
      reg_valid <= '0;
    end else begin
      reg_valid <= {reg_valid[2:0], i_valid};
    end
  end

  // Pair indices travel alongside the 4-stage arithmetic pipeline.
  always_ff @(posedge i_clk_pl) begin : p_ff_pair
    reg_pair_0 <= i_pair;
    reg_pair_1 <= reg_pair_0;
    reg_pair_2 <= reg_pair_1;
    reg_pair_3 <= reg_pair_2;
  end

  // Drive output valid and pair index from stage 4.
  assign o_pair = reg_pair_3;
  assign o_valid = reg_valid[3];

  for (genvar gen_idx = 0; gen_idx < 2; gen_idx++) begin : gen_lane
    logic [LPARA_WORD_W-1:0] w_acc, w_mnist_bias, w_bias, w_abs;
    logic [LPARA_M0_W-1:0] w_m0;
    logic [LPARA_SHIFT_W-1:0] w_shift, w_shift_m1;
    logic [4:0] w_ch;
    logic w_pad, w_neg, w_relu_eff, w_round_bit;
    logic [32:0] w_sum;
    logic [LPARA_WORD_W-1:0] reg_s1_abs;
    logic [LPARA_M0_W-1:0] reg_s1_m0;
    logic [LPARA_SHIFT_W-1:0] reg_s1_shift;
    logic reg_s1_neg, reg_s1_pad, reg_s1_relu;
    logic [62:0] w_prod, reg_s2_prod, w_shifted;
    logic [LPARA_SHIFT_W-1:0] reg_s2_shift;
    logic reg_s2_neg, reg_s2_pad, reg_s2_relu;
    logic [7:0] w_q_sat, reg_s3_q, w_out, reg_s4_out;
    logic reg_s3_rbit, reg_s3_neg, reg_s3_pad, reg_s3_relu;
    logic [8:0] w_mag_rounded;

    // Extract lane accumulator, padding flag, effective ReLU flag, and channel index.
    assign w_acc = i_data[32*gen_idx+:32];
    assign w_pad = (gen_idx == 0) ? i_pad_0 : i_pad_1;
    assign w_relu_eff = i_cnn_int8 | i_vgu_relu;
    assign w_ch = i_cnn_int8 ? {2'b00, i_pair[1:0], gen_idx[0]} : {i_n_tile, i_pair[1:0], gen_idx[0]};

    // Fixed MNIST conv1 two's-complement biases in channel order.
    always_comb begin : p_com_mnist_bias
      w_mnist_bias = '0;
      case (i_pair[1:0])
        2'd0: w_mnist_bias = (gen_idx == 0) ? -32'd1863 : 32'd2573;
        2'd1: w_mnist_bias = (gen_idx == 0) ? -32'd51 : -32'd324;
        2'd2: w_mnist_bias = (gen_idx == 0) ? 32'd1492 : -32'd1080;
        2'd3: w_mnist_bias = (gen_idx == 0) ? -32'd195 : -32'd12;
        default: w_mnist_bias = '0;
      endcase
    end

    // Gate coefficients to safe defaults on padded lanes so out-of-range slots are never read.
    assign w_bias = w_pad ? 32'd0 : (i_cnn_int8 ? w_mnist_bias : i_vgu_bias[w_ch]);
    assign w_m0 = w_pad ? LPARA_SAFE_M0[30:0] : (i_cnn_int8 ? LPARA_MULT[30:0] : i_vgu_m0[w_ch]);
    assign w_shift = w_pad ? LPARA_SAFE_S[5:0] : (i_cnn_int8 ? LPARA_MNIST_S[5:0] : i_vgu_shift[w_ch]);

    // Stage 0 -> Stage 1: exact 33-bit bias addition and sign/magnitude split.
    assign w_sum = 33'({w_acc[31], w_acc} + {w_bias[31], w_bias});
    assign w_neg = w_sum[32];
    assign w_abs = w_neg ? (32'd0 - w_sum[31:0]) : w_sum[31:0];

    // Stage 1 -> Stage 2: exact 32x31 unsigned multiply (maps to 2 DSP48E1 slices per lane).
    assign w_prod = 63'(reg_s1_abs) * 63'(reg_s1_m0);

    // Stage 2 -> Stage 3: variable right shift by S-1 and rounding bit extraction.
    assign w_shift_m1 = reg_s2_shift - 6'd1;
    assign w_shifted = reg_s2_prod >> w_shift_m1;
    assign w_q_sat = (|w_shifted[62:9]) ? 8'hff : w_shifted[8:1];
    assign w_round_bit = w_shifted[0];

    // Stage 3 -> Stage 4: round-half-away-from-zero increment.
    assign w_mag_rounded = 9'(reg_s3_q) + 9'(reg_s3_rbit);

    // Apply RELU or signed INT8 saturation and force padded lanes to zero.
    always_comb begin : p_com_clamp
      w_out = '0;
      if (reg_s3_pad) begin
        w_out = 8'h00;
      end else if (reg_s3_neg) begin
        if (reg_s3_relu) begin
          w_out = 8'h00;
        end else if (w_mag_rounded >= LPARA_SAT_NEG_9[8:0]) begin
          w_out = 8'h80;
        end else begin
          w_out = 8'd0 - w_mag_rounded[7:0];
        end
      end else begin
        if (w_mag_rounded >= LPARA_SAT_POS_9[8:0]) begin
          w_out = LPARA_MAX_INT8[7:0];
        end else begin
          w_out = w_mag_rounded[7:0];
        end
      end
    end

    // Pipeline registers for stages 1 through 4.
    always_ff @(posedge i_clk_pl) begin : p_ff_data
      reg_s1_abs <= w_abs;
      reg_s1_m0 <= w_m0;
      reg_s1_shift <= w_shift;
      reg_s1_neg <= w_neg;
      reg_s1_pad <= w_pad;
      reg_s1_relu <= w_relu_eff;

      reg_s2_prod <= w_prod;
      reg_s2_shift <= reg_s1_shift;
      reg_s2_neg <= reg_s1_neg;
      reg_s2_pad <= reg_s1_pad;
      reg_s2_relu <= reg_s1_relu;

      reg_s3_q <= w_q_sat;
      reg_s3_rbit <= w_round_bit;
      reg_s3_neg <= reg_s2_neg;
      reg_s3_pad <= reg_s2_pad;
      reg_s3_relu <= reg_s2_relu;

      reg_s4_out <= w_out;
    end

    // Pack the two lane bytes into the 16-bit pair output.
    assign o_data[8*gen_idx+:8] = reg_s4_out;
  end
endmodule
