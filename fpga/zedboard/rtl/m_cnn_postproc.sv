/* Project: NPU ZedBoard
 * Author: Vinh (user)
 * AI Flow: VLSIT RTL Specification Change Implementation
 * AI Flow Page: fpga/zedboard/rtl_change_review.md
 * Date: 2026-11-27
 * Description: Fixed MNIST convolution requantization of two adjacent channels per clock.
 */
`timescale 1ns/1ps

module m_cnn_postproc #(
  localparam logic [31:0] LPARA_MULT = 32'd1697394386
) (
  // PL clock and reset
  input  wire         i_clk_pl,
  input  wire         i_rst_n_pl,

  // Input pair and recovery control
  input  wire         i_clear,
  input  wire         i_valid,
  input  wire         i_pad,
  input  wire  [4:0]  i_pair,
  input  wire  [63:0] i_data,

  // Requantized channel pair and tile position
  output logic        o_valid,
  output logic [4:0]  o_pair,
  output logic [15:0] o_data
);
  logic [2:0] reg_valid;
  logic [4:0] reg_pair_0, reg_pair_1, reg_pair_2;

  always_ff @(posedge i_clk_pl or negedge i_rst_n_pl) begin : p_ff_valid
    if (!i_rst_n_pl) begin
      reg_valid <= '0;
    end else if (i_clear) begin
      reg_valid <= '0;
    end else begin
      reg_valid <= {reg_valid[1:0], i_valid};
    end
  end

  // Pair indices and payload are observable only with the corresponding reset valid flag.
  always_ff @(posedge i_clk_pl) begin : p_ff_pair
    reg_pair_0 <= i_pair;
    reg_pair_1 <= reg_pair_0;
    reg_pair_2 <= reg_pair_1;
  end
  assign o_pair = reg_pair_2;
  assign o_valid = reg_valid[2];

  for (genvar gen_idx = 0; gen_idx < 2; gen_idx++) begin : gen_lane
    logic [31:0] w_acc, w_bias;
    logic [32:0] w_sum, reg_sum;
    logic reg_pad;
    logic [15:0] w_mag, reg_mag;
    logic [8:0] reg_round_bits;
    logic [7:0] w_rounded;
    assign w_acc = i_data[32*gen_idx+:32];
    // Two's-complement model biases in channel order from cnn.json/conv_bias.
    always_comb begin : p_com_bias
      w_bias = '0;
      case (i_pair[1:0])
        2'd0: w_bias = (gen_idx == 0) ? -32'd1863 : 32'd2573;
        2'd1: w_bias = (gen_idx == 0) ? -32'd51 : -32'd324;
        2'd2: w_bias = (gen_idx == 0) ? 32'd1492 : -32'd1080;
        2'd3: w_bias = (gen_idx == 0) ? -32'd195 : -32'd12;
        default: w_bias = '0;
      endcase
    end
    assign w_sum = 33'({w_acc[31], w_acc} + {w_bias[31], w_bias});
    // At 65535 the rounded quotient is 202. Every larger positive sum also saturates.
    assign w_mag = (reg_sum[32] || reg_pad) ? 16'd0 :
                   (|reg_sum[31:16]) ? 16'hffff : reg_sum[15:0];
    always_ff @(posedge i_clk_pl) begin : p_ff_data
      reg_sum <= w_sum;
      reg_pad <= i_pad;
      reg_mag <= w_mag;
      reg_round_bits <= 9'(47'(reg_mag * LPARA_MULT) >> 38);
    end
    assign w_rounded = 8'(reg_round_bits[8:1] + 8'(reg_round_bits[0]));
    assign o_data[8*gen_idx+:8] = w_rounded[7] ? 8'd127 : w_rounded;
  end
endmodule
