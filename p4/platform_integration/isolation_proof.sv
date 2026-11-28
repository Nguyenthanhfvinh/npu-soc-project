// Composed real gasket + real commit fence. Arbitrary request ordering, stalls,
// burst lengths 1..16 and early B. Payloads abstracted to constants: safety
// depends only on handshakes/ownership; all datapath bits run in simulation.
module isolation_proof(input clk);
 (* anyseq *) reg request,uvaw,uvw,commit_ready,early_b;
 (* anyseq *) reg [3:0] length;
 reg rst=0,iso=0,ack=0;reg [31:0] epoch=0;
 wire clean,fack,idle,awvalid,awready,wvalid,wready,wlast,bvalid,bready,commit;
 wire [47:0] awaddr,ca;wire [7:0] awlen;wire [63:0] wd,cd;wire [7:0] ws,cs;
 wire [31:0] ce;wire [1:0] br,bi;wire [4:0] pending;
 always @(posedge clk) begin
  rst<=1;
  if(rst) begin
   if(request)iso<=1;
   if(iso && clean && fack && !commit) begin ack<=1;if(!ack)epoch<=epoch+1;end
   assert(!ack || (clean && fack && !commit && pending==0));
   assert(!commit || ce==epoch);
   assert(!ack || !(awvalid || wvalid));
  end
 end
 npu_axi_isolation g(.clk_i(clk),.rst_ni(rst),.isolate_i(iso),.isolation_ack_i(ack),.recover_i(1'b0),.commit_idle_i(idle),.receiver_reset_i(iso && clean && fack),
 .u_araddr_i(64'b0),.u_arlen_i(8'b0),.u_arvalid_i(1'b0),.u_rready_i(1'b1),
 .u_awaddr_i(64'h80400000),.u_awlen_i({4'b0,length}),.u_awvalid_i(uvaw),.u_wvalid_i(uvw),.u_wlast_i(1'b0),.u_bready_i(1'b1),
 .u_wdata_i(64'b0),.u_wstrb_i(8'hff),.awaddr_o(awaddr),.awlen_o(awlen),.awvalid_o(awvalid),.awready_i(awready),
 .wdata_o(wd),.wstrb_o(ws),.wvalid_o(wvalid),.wlast_o(wlast),.wready_i(wready),
 .bvalid_i(bvalid),.bready_o(bready),.bresp_i(br),.bid_i(bi),
 .arready_i(1'b1),.rvalid_i(1'b0),.rlast_i(1'b0),.rdata_i(64'b0),.rresp_i(2'b0),.rid_i(2'b0),.clean_o(clean));
 npu_ddr_commit_fence f(.clk_i(clk),.rst_ni(rst),.isolate_req_i(iso),.epoch_i(epoch),
 .awaddr_i(awaddr),.awlen_i(awlen),.awvalid_i(awvalid),.awready_o(awready),
 .wdata_i(wd),.wstrb_i(ws),.wvalid_i(wvalid),.wlast_i(wlast),.wready_o(wready),
 .bvalid_o(bvalid),.bready_i(bready),.bresp_o(br),.bid_o(bi),
 .commit_valid_o(commit),.commit_ready_i(commit_ready),.commit_addr_o(ca),.commit_data_o(cd),.commit_strb_o(cs),.commit_epoch_o(ce),
 .early_b_i(early_b),.fence_ack_o(fack),.idle_o(idle),.pending_o(pending));
endmodule
