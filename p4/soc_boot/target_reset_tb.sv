`timescale 1ns/1ps
module target_reset_tb;
 logic clk=0,rst=0,iso=0,idle=0;wire reset,done;
 wire request=iso && !done;
 always #5 clk=~clk;
 npu_target_reset_supervisor dut(.clk_i(clk),.rst_ni(rst),.request_i(request),.isolate_i(iso),.target_idle_i(idle),.reset_o(reset),.reset_done_o(done));
 task tick;@(posedge clk);#1;endtask
 initial begin
  tick();rst=1;tick();
  repeat(2)begin
   iso=1;tick();if(!reset || done)$fatal(1,"reset request not accepted");
   repeat(8)tick();if(!reset || done)$fatal(1,"hung target incorrectly acknowledged");
   idle=1;
   repeat(4)tick();if(reset || !done)$fatal(1,"held request prevented qualified reset completion");
   repeat(4)begin tick();if(reset || !done)$fatal(1,"reset repeated inside one isolation episode");end
   iso=0;idle=0;tick();if(reset || done)$fatal(1,"reset episode did not release");
  end
  $display("PASS: two consecutive isolation/reset/release episodes, held request, hung target and clean qualification");$finish;
 end
endmodule
