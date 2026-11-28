// ZedBoard-optimized Output-Stationary INT8->INT32 PE:
// 2-stage local MAC pipeline (Stage 1: 8x8 signed product register; Stage 2: 32-bit accumulate)
// while preserving 1-cycle systolic neighbour forwarding (a_o, b_o, av_o, bv_o).
module npu_pe (
 input logic clk_i,rst_ni,ce_i,flush_i,clear_acc_i,
 input logic signed [7:0] a_i,b_i,
 input logic av_i,bv_i,
 output logic signed [7:0] a_o,b_o,
 output logic av_o,bv_o,
 output logic signed [31:0] acc_o
);
 logic signed [15:0] prod_q;
 logic mul_v_q;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   a_o<='0;b_o<='0;av_o<=0;bv_o<=0;acc_o<='0;prod_q<='0;mul_v_q<=0;
  end else if(ce_i) begin
   if(flush_i) begin
    av_o<=0;bv_o<=0;a_o<=0;b_o<=0;prod_q<='0;mul_v_q<=0;
   end else begin
    a_o<=a_i;b_o<=b_i;av_o<=av_i;bv_o<=bv_i;
    prod_q<=a_i*b_i;
    mul_v_q<=av_i && bv_i;
   end
   if(clear_acc_i) acc_o<='0;
   else if(!flush_i && mul_v_q) acc_o<=acc_o+{{16{prod_q[15]}},prod_q};
  end
 end
`ifndef SYNTHESIS
 SVA_07_PE_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !ce_i |=> $stable({a_o,b_o,av_o,bv_o,acc_o,prod_q,mul_v_q}));
`endif
endmodule
