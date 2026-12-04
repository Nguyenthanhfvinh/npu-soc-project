module npu_collector (
 input logic clk_i,rst_ni,sync_clear_i,start_i,
 input logic cnn_int8_i,
 input logic vgu_en_i = 1'b0,
 input logic vgu_relu_i = 1'b1,
 input logic [3:0] rows_i,
 input logic [3:0] cols_i = 4'd8,
 input logic [1:0] n_tile_i = 2'd0,
 input logic [31:0][31:0] vgu_bias_i = '0,
 input logic [31:0][30:0] vgu_m0_i = '0,
 input logic [31:0][5:0]  vgu_shift_i = '0,
 input logic [2047:0] accumulators_i,
 output logic ready_o,done_o,input logic done_ready_i,
 output logic we_o,output logic [4:0] addr_o,output logic [63:0] data_o,
 output logic [5:0] words_o
);
 logic active_q, draining_q;
 wire packed_mode = cnn_int8_i || vgu_en_i;
 wire [63:0] pair_data = accumulators_i[words_o[4:0]*64+:64];
 wire packed_valid;
 wire [4:0] packed_pair;
 wire [15:0] packed_data;
 logic [47:0] partial_q;
 wire row_write = packed_valid && packed_pair[1:0]==2'd3;
 wire row_pad = {1'b0,words_o[4:2]} >= rows_i;
 wire col_pad_0 = vgu_en_i && ({1'b0,words_o[1:0],1'b0} >= cols_i);
 wire col_pad_1 = vgu_en_i && ({1'b0,words_o[1:0],1'b1} >= cols_i);
 assign ready_o = !active_q && !draining_q && !done_o;
 assign we_o = packed_mode ? row_write : active_q;
 assign addr_o = packed_mode ? {2'b00,packed_pair[4:2]} : words_o[4:0];
 assign data_o = packed_mode ? {packed_data,partial_q} : pair_data;

 m_cnn_postproc u_postproc(
  .i_clk_pl(clk_i), .i_rst_n_pl(rst_ni),
  .i_cnn_int8(cnn_int8_i), .i_vgu_relu(vgu_relu_i), .i_n_tile(n_tile_i),
  .i_vgu_bias(vgu_bias_i), .i_vgu_m0(vgu_m0_i), .i_vgu_shift(vgu_shift_i),
  .i_clear(sync_clear_i), .i_valid(active_q && packed_mode),
  .i_pad_0(row_pad || col_pad_0), .i_pad_1(row_pad || col_pad_1),
  .i_pair(words_o[4:0]), .i_data(pair_data), .o_valid(packed_valid),
  .o_pair(packed_pair), .o_data(packed_data));

 // All three pairs are replaced before row_write can assert after a clear.
 always_ff @(posedge clk_i) begin
  if(packed_valid) partial_q <= {packed_data,partial_q[47:16]};
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin draining_q<=0;active_q<=0;done_o<=0;words_o<=0;end
  else if(sync_clear_i) begin draining_q<=0;active_q<=0;done_o<=0;words_o<=0;end
  else begin
   if(draining_q && row_write && packed_pair==5'd31) begin draining_q<=0;done_o<=1;end
   if(done_o && done_ready_i) done_o<=0;
   if(start_i && ready_o) begin active_q<=1;words_o<=0;end
   else if(active_q) begin
    words_o<=words_o+1'b1;
    if(words_o==31) begin active_q<=0;done_o<=!packed_mode;draining_q<=packed_mode;end
   end
  end
 end
endmodule
