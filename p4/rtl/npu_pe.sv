module npu_pe (
 input logic clk_i,rst_ni,ce_i,flush_i,clear_acc_i,
 input logic signed [7:0] a_i,b_i,
 input logic av_i,bv_i,
 output logic signed [7:0] a_o,b_o,
 output logic av_o,bv_o,
 output logic signed [31:0] acc_o
);
 logic signed [15:0] product;
 assign product=a_i*b_i;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin a_o<='0;b_o<='0;av_o<=0;bv_o<=0;acc_o<='0;end
  else if(ce_i) begin
   if(flush_i) begin av_o<=0;bv_o<=0;a_o<=0;b_o<=0;end
   else begin
    a_o<=a_i;b_o<=b_i;av_o<=av_i;bv_o<=bv_i;
    if(av_i && bv_i) acc_o<=acc_o+{{16{product[15]}},product};
   end
   if(clear_acc_i) acc_o<=0;
  end
 end
`ifndef SYNTHESIS
 SVA_07_PE_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !ce_i |=> $stable({a_o,b_o,av_o,bv_o,acc_o}));
`endif
endmodule
