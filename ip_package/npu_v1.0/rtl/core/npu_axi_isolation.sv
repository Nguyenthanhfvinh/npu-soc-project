// Fixed-ID, one-frame boundary gasket. Writes are buffered completely before
// exposure to the fabric. Already exposed frames drain; partial local frames
// can only be discarded after the qualified recovery handshake.
module npu_axi_isolation (
 input wire clk_i,rst_ni,isolate_i,isolation_ack_i,recover_i,commit_idle_i,receiver_reset_i,
 input wire [63:0] u_araddr_i,u_awaddr_i,input wire [7:0] u_arlen_i,u_awlen_i,
 input wire u_arvalid_i,u_awvalid_i,u_wvalid_i,u_wlast_i,u_rready_i,u_bready_i,
 input wire [63:0] u_wdata_i,input wire [7:0] u_wstrb_i,
 output wire u_arready_o,u_awready_o,u_wready_o,u_rvalid_o,u_bvalid_o,u_rlast_o,
 output wire [63:0] u_rdata_o,output wire [1:0] u_rresp_o,u_bresp_o,u_rid_o,u_bid_o,
 output wire [47:0] araddr_o,awaddr_o,output wire [7:0] arlen_o,awlen_o,
 output wire arvalid_o,awvalid_o,wvalid_o,wlast_o,rready_o,bready_o,
 output wire [63:0] wdata_o,output wire [7:0] wstrb_o,
 input wire arready_i,awready_i,wready_i,rvalid_i,bvalid_i,rlast_i,
 input wire [63:0] rdata_i,input wire [1:0] rresp_i,bresp_i,rid_i,bid_i,
 output wire clean_o,output logic [31:0] dropped_r_o,dropped_b_o,
 output wire read_pending_o,write_pending_o
);
 logic ar_offer,read_active;logic [47:0] ra;logic [7:0] rn;logic [8:0] rseen;
 logic aw_have,forwarding,aw_sent;logic [47:0] wa;logic [7:0] wn;
 logic [4:0] wc,ws;logic [63:0] wd[0:15];logic [7:0] wb[0:15];
 logic rv,rl,bv;logic [63:0] rd;logic [1:0] rr,ri,br,bi;
 wire arfire=arvalid_o && arready_i, awfire=awvalid_o && awready_i;
 wire wfire=wvalid_o && wready_i,rfire=rvalid_i && rready_o,bfire=bvalid_i && bready_o;
 wire good_b=forwarding && aw_sent && ws=={1'b0,wn[3:0]}+1;
 assign u_arready_o=!ar_offer && !read_active && !rv && !isolate_i;
 assign u_awready_o=!aw_have && !forwarding && !bv && !isolate_i;
 assign u_wready_o=wc<16 && !forwarding && !bv && !isolate_i;
 assign arvalid_o=ar_offer && !isolation_ack_i;assign araddr_o=ra;assign arlen_o=rn;
 assign awvalid_o=forwarding && !aw_sent && !isolation_ack_i;assign awaddr_o=wa;assign awlen_o=wn;
 assign wvalid_o=forwarding && ws<wc && !isolation_ack_i;assign wdata_o=wd[ws[3:0]];assign wstrb_o=wb[ws[3:0]];
 assign wlast_o=ws+1==wc;
 assign rready_o=isolate_i || !rv || u_rready_i;
 assign bready_o=isolate_i || !bv || u_bready_i;
 assign u_rvalid_o=rv && !isolation_ack_i;assign u_rdata_o=rd;assign u_rresp_o=rr;assign u_rid_o=ri;assign u_rlast_o=rl;
 // A corrupt response reports the fault promptly; normal B waits for the
 // actual downstream write-commit fence, not just target response issuance.
 assign u_bvalid_o=bv && !isolation_ack_i && (bi!=0 || commit_idle_i);
 assign u_bresp_o=br;assign u_bid_o=bi;
 assign clean_o=!ar_offer && !read_active && !forwarding;
 assign read_pending_o=ar_offer || read_active;assign write_pending_o=forwarding;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   ar_offer<=0;read_active<=0;ra<=0;rn<=0;rseen<=0;aw_have<=0;forwarding<=0;aw_sent<=0;wa<=0;wn<=0;wc<=0;ws<=0;
   rv<=0;rd<=0;rr<=0;ri<=0;rl<=0;bv<=0;br<=0;bi<=0;dropped_r_o<=0;dropped_b_o<=0;
  end else begin
   if(u_rvalid_o && u_rready_i) rv<=0;
   if(u_bvalid_o && u_bready_i) bv<=0;
   if(u_arvalid_i && u_arready_o) begin ar_offer<=1;ra<=u_araddr_i[47:0];rn<=u_arlen_i;rseen<=0;end
   if(arfire) begin ar_offer<=0;read_active<=1;rseen<=0;end
   if(rfire) begin
    if(isolate_i || !read_active) dropped_r_o<=dropped_r_o+1;
    else begin rv<=1;rd<=rdata_i;rr<=rresp_i;ri<=rid_i;rl<=rlast_i;end
    if(read_active) begin
     if(rseen<511) rseen<=rseen+1;
     // Early LAST is not permission to forget the remaining expected frame.
     // Missing LAST holds isolation until an actual tail terminator arrives.
     if(rlast_i && rseen>=9'(rn)) read_active<=0;
    end
   end
   if(u_awvalid_i && u_awready_o) begin aw_have<=1;wa<=u_awaddr_i[47:0];wn<=u_awlen_i;end
   if(u_wvalid_i && u_wready_o) begin wd[wc[3:0]]<=u_wdata_i;wb[wc[3:0]]<=u_wstrb_i;wc<=wc+1;end
   if(!forwarding && aw_have && 9'(wc)==9'(wn)+1 && !isolate_i) begin forwarding<=1;ws<=0;aw_sent<=0;end
   if(awfire) aw_sent<=1;
   if(wfire) ws<=ws+1;
   if(bfire) begin
    if(isolate_i || !forwarding) dropped_b_o<=dropped_b_o+1;
    else begin bv<=1;br<=bresp_i;bi<=good_b?bid_i:2'b11;end
    if(good_b) begin forwarding<=0;aw_have<=0;aw_sent<=0;wc<=0;ws<=0;end
   end
   if(recover_i && isolation_ack_i) begin rv<=0;bv<=0;aw_have<=0;wc<=0;ws<=0;end
   // Reset the receiver epoch only after the physical frame boundary drained.
   // The upstream controller retains FAULT_HOLD ownership until RECOVER.
   if(receiver_reset_i && isolate_i && clean_o) begin
    rv<=0;bv<=0;aw_have<=0;wc<=0;ws<=0;rseen<=0;
   end
  end
 end
`ifndef SYNTHESIS
 GASKET_AR: assert property (@(posedge clk_i) disable iff(!rst_ni) arvalid_o && !arready_i |=> arvalid_o && $stable({araddr_o,arlen_o}));
 GASKET_AW: assert property (@(posedge clk_i) disable iff(!rst_ni) awvalid_o && !awready_i |=> awvalid_o && $stable({awaddr_o,awlen_o}));
 GASKET_W: assert property (@(posedge clk_i) disable iff(!rst_ni) wvalid_o && !wready_i |=> wvalid_o && $stable({wdata_o,wstrb_o,wlast_o}));
 GASKET_full_frame: assert property (@(posedge clk_i) disable iff(!rst_ni) forwarding |-> 9'(wc)==9'(wn)+1 && wc<=16);
 GASKET_addr: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (u_arvalid_i && u_arready_o) |-> u_araddr_i[63:48]==0 && u_arlen_i<16);
 GASKET_ack: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_i |-> clean_o && !(arvalid_o || awvalid_o || wvalid_o || u_rvalid_o || u_bvalid_o));
 GASKET_receiver_reset: assert property (@(posedge clk_i) disable iff(!rst_ni)
  receiver_reset_i |-> isolate_i && clean_o);
 GASKET_receiver_empty: assert property (@(posedge clk_i) disable iff(!rst_ni)
  receiver_reset_i |=> !rv && !bv && !aw_have && wc==0);
`endif
endmodule
