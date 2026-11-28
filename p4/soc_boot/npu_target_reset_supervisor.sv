// Separate supervisor extension +0x14. REQUEST/ACK/RECOVER ABI remains intact.
module npu_target_reset_supervisor(input wire clk_i,rst_ni,request_i,isolate_i,target_idle_i,
 output logic reset_o,reset_done_o);
 logic [2:0] hold_q;logic clean_q;
 always_ff @(posedge clk_i or negedge rst_ni)begin
  if(!rst_ni)begin reset_o<=0;reset_done_o<=0;hold_q<=0;clean_q<=0;end
  else if(!isolate_i)begin reset_o<=0;reset_done_o<=0;hold_q<=0;clean_q<=0;end
  else begin
   if(request_i && !reset_o && !reset_done_o)begin reset_o<=1;hold_q<=4;end
   else if(hold_q!=0)hold_q<=hold_q-1;
   clean_q<=target_idle_i && reset_o && hold_q==0;
   if(clean_q && target_idle_i)begin reset_o<=0;reset_done_o<=1;end
  end
 end
`ifndef SYNTHESIS
 RESET_qualified:assert property(@(posedge clk_i)disable iff(!rst_ni)reset_done_o && isolate_i |-> target_idle_i);
`endif
endmodule
