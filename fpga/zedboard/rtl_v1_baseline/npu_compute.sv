// ZedBoard-optimized compute engine:
// 1. Registered per-row active/flush/clear replicas eliminate the 5,112-endpoint combinational start fanout.
// 2. Registered SRAM response pipe (a_pipe_q, b_pipe_q) severs the RAMB36E1 -> skew lane 0 -> PE MAC path.
// 3. Drain horizon k_q + 16 matches +1 cycle SRAM pipe and +1 cycle PE product pipe.
// 4. Synchronous recovery clear avoids combinational async-reset LUTAR-1 hazards and 3,591-FF reset fanout.
module npu_compute (
 input logic clk_i,rst_ni,sync_clear_i,ce_i,start_i,clear_acc_i,
 input logic [3:0] rows_i,cols_i,input logic [6:0] k_valid_i,
 input logic [63:0] a_data_i,b_data_i,input logic a_valid_i,b_valid_i,
 output logic ready_o,done_o,input logic done_ready_i,
 output logic ram_re_o,output logic [5:0] ram_addr_o,output logic ram_ce_o,
 output wire [2047:0] accumulators_o,output logic active_o
);
 logic [6:0] issued_q,ticks_q,k_q;
 logic [3:0] rows_q,cols_q;
 logic [63:0] a_pipe_q,b_pipe_q;
 logic av_pipe_q,bv_pipe_q;
 (* equivalent_register_removal = "no", max_fanout = 32 *) logic [7:0] row_active_q,row_flush_q,row_clear_q;
 (* equivalent_register_removal = "no", max_fanout = 32 *) logic skew_a_act_q,skew_b_act_q,skew_a_fl_q,skew_b_fl_q;
 wire [63:0] ax,bx;wire [7:0] av,bv;
 wire [7:0] row_ce = row_active_q & {8{ce_i}};
 assign ready_o=!active_o && !done_o && ce_i;
 assign ram_re_o=active_o && issued_q<k_q;
 assign ram_addr_o=issued_q[5:0];
 assign ram_ce_o=active_o && ce_i;
 npu_skew a_skew(.clk_i,.rst_ni,.ce_i(skew_a_act_q && ce_i),.flush_i(skew_a_fl_q),.data_i(a_pipe_q),
  .valid_i(av_pipe_q && active_o),.lanes_i(rows_q),.data_o(ax),.valid_o(av));
 npu_skew b_skew(.clk_i,.rst_ni,.ce_i(skew_b_act_q && ce_i),.flush_i(skew_b_fl_q),.data_i(b_pipe_q),
  .valid_i(bv_pipe_q && active_o),.lanes_i(cols_q),.data_o(bx),.valid_o(bv));
 npu_array array(.clk_i,.rst_ni,.ce_row_i(row_ce),.flush_row_i(row_flush_q),.clear_acc_row_i(row_clear_q),
  .a_i(ax),.b_i(bx),.av_i(av),.bv_i(bv),.accumulators_o);
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   active_o<=0;done_o<=0;issued_q<=0;ticks_q<=0;k_q<=0;rows_q<=0;cols_q<=0;
   a_pipe_q<='0;b_pipe_q<='0;av_pipe_q<=0;bv_pipe_q<=0;
   row_active_q<='0;row_flush_q<='0;row_clear_q<='0;
   skew_a_act_q<=0;skew_b_act_q<=0;skew_a_fl_q<=0;skew_b_fl_q<=0;
  end else if(sync_clear_i) begin
   active_o<=0;done_o<=0;issued_q<=0;ticks_q<=0;k_q<=0;rows_q<=0;cols_q<=0;
   a_pipe_q<='0;b_pipe_q<='0;av_pipe_q<=0;bv_pipe_q<=0;
   row_active_q<='0;row_flush_q<='0;row_clear_q<='0;
   skew_a_act_q<=0;skew_b_act_q<=0;skew_a_fl_q<=0;skew_b_fl_q<=0;
  end else begin
   if(done_o && done_ready_i) done_o<=0;
   if(start_i && ready_o) begin
    active_o<=1;issued_q<=0;ticks_q<=0;k_q<=k_valid_i;rows_q<=rows_i;cols_q<=cols_i;
    a_pipe_q<='0;b_pipe_q<='0;av_pipe_q<=0;bv_pipe_q<=0;
    row_active_q<=8'hff;row_flush_q<=8'hff;row_clear_q<={8{clear_acc_i}};
    skew_a_act_q<=1;skew_b_act_q<=1;skew_a_fl_q<=1;skew_b_fl_q<=1;
   end else if(active_o && ce_i) begin
    row_flush_q<='0;row_clear_q<='0;skew_a_fl_q<=0;skew_b_fl_q<=0;
    a_pipe_q<=a_data_i;b_pipe_q<=b_data_i;
    av_pipe_q<=!skew_a_fl_q && a_valid_i;
    bv_pipe_q<=!skew_b_fl_q && b_valid_i;
    if(issued_q<k_q) issued_q<=issued_q+1'b1;
    ticks_q<=ticks_q+1'b1;
    if(ticks_q==k_q+7'd16) begin
     active_o<=0;row_active_q<='0;skew_a_act_q<=0;skew_b_act_q<=0;
     av_pipe_q<=0;bv_pipe_q<=0;done_o<=1;
    end
   end
  end
 end
`ifndef SYNTHESIS
 SVA_07_counter_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  active_o && !ce_i && !sync_clear_i |=> $stable({issued_q,ticks_q,k_q,rows_q,cols_q,av_pipe_q,bv_pipe_q}));
`endif
endmodule
