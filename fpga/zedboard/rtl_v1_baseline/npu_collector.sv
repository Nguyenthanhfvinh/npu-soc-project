module npu_collector (
 input logic clk_i,rst_ni,sync_clear_i,start_i,input logic [2047:0] accumulators_i,
 output logic ready_o,done_o,input logic done_ready_i,
 output logic we_o,output logic [4:0] addr_o,output logic [63:0] data_o,
 output logic [5:0] words_o
);
 logic active_q;
 assign ready_o=!active_q && !done_o;assign we_o=active_q;
 assign addr_o=words_o[4:0];assign data_o=accumulators_i[words_o[4:0]*64+:64];
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin active_q<=0;done_o<=0;words_o<=0;end
  else if(sync_clear_i) begin active_q<=0;done_o<=0;words_o<=0;end
  else begin
   if(done_o && done_ready_i) done_o<=0;
   if(start_i && ready_o) begin active_q<=1;words_o<=0;end
   else if(active_q) begin
    words_o<=words_o+1'b1;
    if(words_o==31) begin active_q<=0;done_o<=1;end
   end
  end
 end
endmodule
