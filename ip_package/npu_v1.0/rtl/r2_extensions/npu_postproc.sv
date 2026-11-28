// Direction 3: In-pipeline Post-Processing Unit (Bias + Requantization + ReLU + INT8 Saturation)
// Implements exact bit-accurate parity with cpu_ops.c (npu_bias + npu_requant + npu_relu + npu_sat8):
//   sum      = int64(raw_i) + int64(bias_i)
//   prod     = sum * int64(mult_i)
//   half     = 1 << (shift_i - 1)
//   rounded  = (prod >= 0) ? ((prod + half) >> shift_i) : -((-prod + half) >> shift_i)
//   relu_val = (relu_en_i && rounded < 0) ? 0 : rounded
//   out_int8 = clip(relu_val, -128, 127)
// Processes 2 lanes per cycle (matching the 64-bit / 2xINT32 output rate of npu_collector).
module npu_postproc (
 input  logic                clk_i,
 input  logic                rst_ni,
 input  logic                post_en_i,
 input  logic                relu_en_i,
 input  logic signed [31:0]  mult_i,
 input  logic [5:0]          shift_i,
 input  logic [255:0]        tile_bias_i, // 8 x 32-bit signed biases for the 8 columns of the current tile
 input  logic                in_valid_i,
 input  logic [4:0]          in_addr_i,   // 0..31: [4:2] = row (0..7), [1:0] = col pair (0..3)
 input  logic [63:0]         in_data_i,   // {raw_odd[31:0], raw_even[31:0]}
 output logic                out_valid_o,
 output logic [4:0]          out_addr_o,
 output logic [63:0]         out_data_int32_o, // Bypass or post-scaled INT32 pair
 output logic [15:0]         out_data_int8_o   // {int8_odd[7:0], int8_even[7:0]}
);
 function automatic signed [7:0] quant_lane(
  input logic signed [31:0] raw_v,
  input logic signed [31:0] bias_v,
  input logic signed [31:0] mult_v,
  input logic [5:0]         sh_v,
  input logic               do_relu
 );
  logic signed [63:0] sum64, prod64, mag64, half64, shifted64, rounded64;
  begin
   sum64     = 64'(raw_v) + 64'(bias_v);
   prod64    = sum64 * 64'(mult_v);
   half64    = 64'sd1 <<< (sh_v - 6'd1);
   mag64     = (prod64 >= 0) ? (prod64 + half64) : (-prod64 + half64);
   shifted64 = mag64 >>> sh_v;
   rounded64 = (prod64 >= 0) ? shifted64 : -shifted64;
   if (do_relu && rounded64 < 0)
    quant_lane = 8'sd0;
   else if (rounded64 > 64'sd127)
    quant_lane = 8'sd127;
   else if (rounded64 < -64'sd128)
    quant_lane = -8'sd128;
   else
    quant_lane = rounded64[7:0];
  end
 endfunction

 wire [2:0] col_even = {in_addr_i[1:0], 1'b0};
 wire [2:0] col_odd  = {in_addr_i[1:0], 1'b1};
 wire signed [31:0] bias_even = tile_bias_i[col_even * 32 +: 32];
 wire signed [31:0] bias_odd  = tile_bias_i[col_odd  * 32 +: 32];
 wire signed [31:0] raw_even  = in_data_i[31:0];
 wire signed [31:0] raw_odd   = in_data_i[63:32];

 wire signed [7:0] q_even = quant_lane(raw_even, bias_even, mult_i, shift_i, relu_en_i);
 wire signed [7:0] q_odd  = quant_lane(raw_odd,  bias_odd,  mult_i, shift_i, relu_en_i);

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   out_valid_o      <= 1'b0;
   out_addr_o       <= 5'd0;
   out_data_int32_o <= 64'd0;
   out_data_int8_o  <= 16'd0;
  end else begin
   out_valid_o <= in_valid_i;
   out_addr_o  <= in_addr_i;
   if (in_valid_i) begin
    out_data_int8_o  <= {q_odd, q_even};
    out_data_int32_o <= post_en_i ? {{24{q_odd[7]}}, q_odd, {24{q_even[7]}}, q_even} : in_data_i;
   end
  end
 end
endmodule
