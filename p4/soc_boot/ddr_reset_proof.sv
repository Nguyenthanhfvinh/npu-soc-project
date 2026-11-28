// Payload abstraction only. Actual four-slot, three-stage DDR RTL and actual
// reset controller are retained; admission is cut while supervisor ACK holds.
module ddr_reset_proof(input clk);
 (* anyseq *)reg aw,w,ar,req,reset_request,ready;
 (* anyseq *)reg [3:0] len;
 reg rst=0,iso=0;wire reset,done,idle,memv;wire [31:0] owner,generation;wire [3:0] master;
 always @(posedge clk)begin
  rst<=1;if(rst && req)iso<=1;
  if(rst)begin
   assert(!(memv && master==8 && owner!=generation));
   assert(!(reset && master==8) || !memv);
   assert(!reset || iso);
  end
 end
 npu_target_reset_supervisor supervisor(.clk_i(clk),.rst_ni(rst),.request_i(reset_request),.isolate_i(iso),.target_idle_i(idle),.reset_o(reset),.reset_done_o(done));
 npu_ddr_queued_target target(.clk_i(clk),.rst_ni(rst),.iso_i(iso),.target_reset_i(reset),.npu_epoch_i(32'b0),.hang_i(2'd2),.stale_replay_i(1'b0),.replay_epoch_i(32'b0),
 .awaddr_i(48'h807c0000),.araddr_i(48'h80400000),.awlen_i({4'b0,len}),.arlen_i({4'b0,len}),.awid_i(4'h8),.arid_i(4'h8),
 .awvalid_i(aw && !iso),.wvalid_i(w && !done),.wlast_i(1'b0),.arvalid_i(ar && !iso),.bready_i(1'b1),.rready_i(1'b1),.wdata_i(64'b0),.wstrb_i(8'hff),
 .mem_rdata_i(64'b0),.mem_valid_o(memv),.mem_ready_i(ready),.mem_epoch_o(owner),.mem_id_o(master),.domain_epoch_o(generation),.npu_idle_o(idle));
endmodule
