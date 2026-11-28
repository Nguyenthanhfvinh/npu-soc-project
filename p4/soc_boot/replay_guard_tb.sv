`timescale 1ns/1ps
module replay_guard_tb;
 logic clk=0,rst=0,iso=0,reset=0,replay=0,rr=0,br=0,ar=0;
 logic [31:0] epoch=0,replay_epoch=0;
 wire rv,bv,rl,arr;wire [63:0] rd;wire [1:0] resp,bresp;
 wire [31:0] generation,drops;wire [3:0] rid,bid;
 always #5 clk=~clk;
 npu_ddr_queued_target dut(.clk_i(clk),.rst_ni(rst),.iso_i(iso),.target_reset_i(reset),.npu_epoch_i(epoch),
  .hang_i(2'b0),.stale_replay_i(replay),.replay_epoch_i(replay_epoch),
  .awaddr_i(48'b0),.awlen_i(8'b0),.awid_i(4'h8),.awvalid_i(1'b0),
  .wvalid_i(1'b0),.wlast_i(1'b0),.wdata_i(64'b0),.wstrb_i(8'hff),
  .araddr_i(48'h80400000),.arlen_i(8'b0),.arid_i(4'h8),.arvalid_i(ar),.arready_o(arr),
  .bready_i(br),.rready_i(rr),.bvalid_o(bv),.rvalid_o(rv),.rlast_o(rl),
  .bresp_o(bresp),.rresp_o(resp),.bid_o(bid),.rid_o(rid),.rdata_o(rd),
  .mem_rdata_i(64'h0123456789abcdef),.mem_ready_i(1'b1),
  .domain_epoch_o(generation),.dropped_replays_o(drops));
 task tick; @(posedge clk);#1;endtask
 task require(input logic ok,input string why);if(!ok)$fatal(1,"%s",why);endtask
 initial begin
  tick();rst=1;tick();
  // Positive control: matching metadata must reach the physical R/B outputs.
  replay=1;tick();replay=0;
  require(rv && bv && rd==64'hbad0bad0bad0bad0 && resp==2 && bresp==2 && rid==8 && bid==8,"current replay never reached output");
  // Real AR can be accepted while injection is stalled. It must be retained.
  ar=1;require(arr,"real AR not admitted");tick();ar=0;tick();
  repeat(3)begin tick();require(rv && bv && rd==64'hbad0bad0bad0bad0,"held replay changed");end
  br=1;tick();require(rv && !bv,"R/B consumption not independent");
  rr=1;tick();require(rv && rd==64'h0123456789abcdef && resp==0 && rl,"real read lost behind replay");
  tick();require(!rv,"real read did not complete");rr=0;br=0;
  // Reset retires the old response domain; old ID=0 metadata cannot re-enter.
  iso=1;reset=1;tick();require(generation==1,"generation did not retire");
  reset=0;epoch=1;tick();iso=0;replay=1;replay_epoch=0;
  repeat(4)begin tick();require(!rv && !bv,"retired replay escaped guard");end
  require(drops==4,"stale injection was not exercised");
  // New real traffic still succeeds while retired responses are injected.
  ar=1;tick();ar=0;tick();require(rv && rd==64'h0123456789abcdef && resp==0,"stale replay corrupted new frame");
  rr=1;tick();rr=0;replay=0;
  replay_epoch=1;replay=1;tick();replay=0;
  require(rv && bv && rd==64'hbad0bad0bad0bad0,"new-generation positive control blocked");
  $display("PASS: actual R/B replay positive controls, independent holds, retired-generation suppression and new real AR parity");$finish;
 end
endmodule
