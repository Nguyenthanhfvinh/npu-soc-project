module npu_compute (
 input logic clk_i,rst_ni,ce_i,start_i,clear_acc_i,
 input logic [3:0] rows_i,cols_i,input logic [6:0] k_valid_i,
 input logic [63:0] a_data_i,b_data_i,input logic a_valid_i,b_valid_i,
 output logic ready_o,done_o,input logic done_ready_i,
 output logic ram_re_o,output logic [5:0] ram_addr_o,output logic ram_ce_o,
 output wire [2047:0] accumulators_o,output logic active_o
);
 logic [6:0] issued_q,ticks_q,k_q;logic [3:0] rows_q,cols_q;
 wire [63:0] ax,bx;wire [7:0] av,bv;
 assign ready_o=!active_o && !done_o && ce_i;
 assign ram_re_o=active_o && issued_q<k_q;
 assign ram_addr_o=issued_q[5:0];assign ram_ce_o=active_o && ce_i;
 npu_skew a_skew(.clk_i,.rst_ni,.ce_i(ram_ce_o || start_i),.flush_i(start_i),.data_i(a_data_i),
  .valid_i(a_valid_i && active_o),.lanes_i(rows_q),.data_o(ax),.valid_o(av));
 npu_skew b_skew(.clk_i,.rst_ni,.ce_i(ram_ce_o || start_i),.flush_i(start_i),.data_i(b_data_i),
  .valid_i(b_valid_i && active_o),.lanes_i(cols_q),.data_o(bx),.valid_o(bv));
 npu_array array(.clk_i,.rst_ni,.ce_i(ram_ce_o || start_i),.flush_i(start_i),
  .clear_acc_i(start_i && clear_acc_i),.a_i(ax),.b_i(bx),.av_i(av),.bv_i(bv),.accumulators_o);
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin active_o<=0;done_o<=0;issued_q<=0;ticks_q<=0;k_q<=0;rows_q<=0;cols_q<=0;end
  else begin
   if(done_o && done_ready_i) done_o<=0;
   if(start_i && ready_o) begin active_o<=1;issued_q<=0;ticks_q<=0;k_q<=k_valid_i;rows_q<=rows_i;cols_q<=cols_i;end
   else if(active_o && ce_i) begin
    if(issued_q<k_q) issued_q<=issued_q+1'b1;
    ticks_q<=ticks_q+1'b1;
    if(ticks_q==k_q+7'd14) begin active_o<=0;done_o<=1;end
   end
  end
 end
`ifndef SYNTHESIS
 SVA_07_counter_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  active_o && !ce_i |=> $stable({issued_q,ticks_q,k_q,rows_q,cols_q}));
`endif
endmodule
