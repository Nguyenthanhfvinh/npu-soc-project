module npu_collector (
 input logic clk_i,rst_ni,sync_clear_i,start_i,input logic cnn_int8_i, input logic [3:0] rows_i, input logic [2047:0] accumulators_i,
 output logic ready_o,done_o,input logic done_ready_i,
 output logic we_o,output logic [4:0] addr_o,output logic [63:0] data_o,
 output logic [5:0] words_o
);
 logic active_q, draining_q;
 wire [63:0] pair_data = accumulators_i[words_o[4:0]*64+:64];
 wire packed_valid;
 wire [4:0] packed_pair;
 wire [15:0] packed_data;
 logic [47:0] partial_q;
 wire row_write = packed_valid && packed_pair[1:0]==2'd3;
 assign ready_o = !active_q && !draining_q && !done_o;
 assign we_o = cnn_int8_i ? row_write : active_q;
 assign addr_o = cnn_int8_i ? {2'b00,packed_pair[4:2]} : words_o[4:0];
 assign data_o = cnn_int8_i ? {packed_data,partial_q} : pair_data;

 m_cnn_postproc u_postproc(
  .i_clk_pl(clk_i), .i_rst_n_pl(rst_ni), .i_clear(sync_clear_i),
  .i_valid(active_q && cnn_int8_i), .i_pad({1'b0,words_o[4:2]} >= rows_i),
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
    if(words_o==31) begin active_q<=0;done_o<=!cnn_int8_i;draining_q<=cnn_int8_i;end
   end
  end
 end
endmodule
