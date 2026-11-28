// Shared post-interconnect DDR model: four burst slots, three beat queues and
// a separate array-retirement handshake. All NPU payloads retain admission
// epoch until the physical write point. Reset cancels old payloads but emits
// terminal AXI errors to retire the fabric's outstanding routing state.
module npu_ddr_queued_target #(parameter [3:0] NPU_ID=4'h8)(
 input wire clk_i,rst_ni,iso_i,target_reset_i,input wire [31:0] npu_epoch_i,
 input wire [1:0] hang_i,input wire stale_replay_i,input wire [31:0] replay_epoch_i,
 input wire [47:0] awaddr_i,araddr_i,input wire [7:0] awlen_i,arlen_i,input wire [3:0] awid_i,arid_i,
 input wire awvalid_i,wvalid_i,wlast_i,arvalid_i,bready_i,rready_i,
 input wire [63:0] wdata_i,input wire [7:0] wstrb_i,
 output wire awready_o,wready_o,arready_o,output logic bvalid_o,rvalid_o,rlast_o,
 output logic [1:0] bresp_o,rresp_o,output logic [3:0] bid_o,rid_o,output logic [63:0] rdata_o,
 output wire [47:0] mem_raddr_o,input wire [63:0] mem_rdata_i,
 output wire mem_valid_o,input wire mem_ready_i,output wire [47:0] mem_addr_o,
 output wire [63:0] mem_data_o,output wire [7:0] mem_strb_o,output wire [3:0] mem_id_o,
 output wire [31:0] mem_epoch_o,domain_epoch_o,output logic npu_idle_o,
 output logic [31:0] dropped_replays_o,reset_count_o,retired_bytes_o,cancelled_beats_o
);
 // Injection traverses the same generation guard as a queued response.
 // Positive controls deliver both channels for a current epoch. Reset retires
 // pending injected responses; forged metadata beyond this guard is out of scope.
 logic bvalid_q,rvalid_q,rlast_q;logic [1:0] bresp_q,rresp_q;
 logic [3:0] bid_q,rid_q;logic [63:0] rdata_q;
 logic inject_r,inject_b;logic [31:0] inject_epoch;
 wire pass_r=inject_r && inject_epoch==generation && !target_reset_i;
 wire pass_b=inject_b && inject_epoch==generation && !target_reset_i;
 assign rvalid_o=pass_r || rvalid_q;assign bvalid_o=pass_b || bvalid_q;
 assign rdata_o=pass_r?64'hbad0bad0bad0bad0:rdata_q;
 assign rid_o=pass_r?NPU_ID:rid_q;assign bid_o=pass_b?NPU_ID:bid_q;
 assign rlast_o=pass_r?1'b1:rlast_q;
 assign rresp_o=pass_r?2'b10:rresp_q;assign bresp_o=pass_b?2'b10:bresp_q;
 always_ff @(posedge clk_i or negedge rst_ni)begin
  if(!rst_ni)begin inject_r<=0;inject_b<=0;inject_epoch<=0;end
  else begin
   if(inject_epoch!=generation || target_reset_i)begin inject_r<=0;inject_b<=0;end
   else begin
    if(pass_r && rready_i)inject_r<=0;
    if(pass_b && bready_i)inject_b<=0;
   end
   if(stale_replay_i && replay_epoch_i==generation && !target_reset_i && !inject_r && !inject_b)begin
    inject_r<=1;inject_b<=1;inject_epoch<=replay_epoch_i;
   end
  end
 end
 logic have_aw;logic [47:0] aa;logic [7:0] al;logic [3:0] ai;
 logic [4:0] wc;logic [63:0] wd[16];logic [7:0] wm[16];
 logic [47:0] qa[4];logic [7:0] ql[4];logic [3:0] qi[4];logic [31:0] qe[4];
 logic [63:0] qd[4][16];logic [7:0] qm[4][16];
 logic [1:0] wp,rp;logic [2:0] used;logic [4:0] beat;
 logic [2:0] pv,plast;logic [47:0] pa[3];logic [63:0] pd[3];logic [7:0] pm[3];logic [3:0] pi[3];logic [31:0] pe[3];
 logic [31:0] generation;logic reset_seen;logic [31:0] bep,rep,ar_epoch;
 logic reading,read_hung,read_cancel;logic [47:0] ra;logic [7:0] rl;logic [8:0] rc;logic [3:0] ri;
 wire cancel=pv[2] && pi[2]==NPU_ID && (pe[2]!=generation || target_reset_i);
 wire retire=pv[2] && (cancel || (mem_ready_i && !(hang_i==2 && reset_count_o==0 && pi[2]==NPU_ID))) && (!plast[2] || !bvalid_q || (bready_i && !pass_b));
 wire move2=!pv[2] || retire,move1=!pv[1] || move2,move0=!pv[0] || move1;
 wire push=have_aw && 9'(wc)==9'(al)+1 && used<4;
 wire pop=used!=0 && move0 && beat==5'(ql[rp]);
 assign awready_o=!have_aw;assign wready_o=wc<16 && !push;
 assign arready_o=!reading && !rvalid_q;
 assign mem_raddr_o=(ra+48'(rc)*8)&48'hfffffffffff8;
 assign mem_valid_o=pv[2] && !cancel && !(hang_i==2 && reset_count_o==0 && pi[2]==NPU_ID) && (!plast[2] || !bvalid_q || (bready_i && !pass_b));
 assign mem_addr_o=pa[2];assign mem_data_o=pd[2];assign mem_strb_o=pm[2];assign mem_id_o=pi[2];assign mem_epoch_o=pe[2];assign domain_epoch_o=generation;
 always_comb begin
  // An unpaired W has no ID. The supervisor also requires the NPU gasket's
  // boundary_idle: that stays false until the AW/W/B frame retires, including
  // W-before-AW. Unrelated CPU W traffic must not revoke an established ACK.
  npu_idle_o=!pass_r && !pass_b && !(have_aw && ai==NPU_ID) && !(bvalid_q && bid_q==NPU_ID) && !(reading && ri==NPU_ID) && !(rvalid_q && rid_q==NPU_ID);
  for(integer j=0;j<3;j++)if(pv[j] && pi[j]==NPU_ID)npu_idle_o=0;
  for(integer j=0;j<4;j++)if(j<used && qi[(rp+2'(j))%4]==NPU_ID)npu_idle_o=0;
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni)begin
   have_aw<=0;aa<=0;al<=0;ai<=0;wc<=0;wp<=0;rp<=0;used<=0;beat<=0;pv<=0;plast<=0;
   generation<=0;reset_seen<=0;bvalid_q<=0;bid_q<=0;bresp_q<=0;bep<=0;
   reading<=0;read_hung<=0;read_cancel<=0;ra<=0;rl<=0;ri<=0;rc<=0;rvalid_q<=0;rdata_q<=0;rid_q<=0;rlast_q<=0;rresp_q<=0;rep<=0;ar_epoch<=0;
   dropped_replays_o<=0;reset_count_o<=0;retired_bytes_o<=0;cancelled_beats_o<=0;
   for(integer j=0;j<3;j++)begin pa[j]<=0;pd[j]<=0;pm[j]<=0;pi[j]<=0;pe[j]<=0;end
  end else begin
   reset_seen<=target_reset_i;
   if(target_reset_i && !reset_seen)begin
    generation<=npu_epoch_i+1;reset_count_o<=reset_count_o+1;
    if(reading && ri==NPU_ID)begin read_cancel<=1;read_hung<=0;if(rc>9'(rl))rc<=9'(rl);end
   end
   if(stale_replay_i && replay_epoch_i!=generation)dropped_replays_o<=dropped_replays_o+1;
   if(awvalid_i && awready_o)begin have_aw<=1;aa<=awaddr_i;al<=awlen_i;ai<=awid_i;end
   if(wvalid_i && wready_o)begin wd[wc[3:0]]<=wdata_i;wm[wc[3:0]]<=wstrb_i;wc<=wc+1;end
   if(push)begin
    qa[wp]<=aa;ql[wp]<=al;qi[wp]<=ai;qe[wp]<=ai==NPU_ID?npu_epoch_i:generation;
    for(integer j=0;j<16;j++)begin qd[wp][j]<=wd[j];qm[wp][j]<=wm[j];end
    wp<=wp+1;have_aw<=0;wc<=0;
   end
   case({push,pop})2'b10:used<=used+1;2'b01:used<=used-1;default:begin end endcase
   if(move0)begin
    pv[0]<=used!=0;
    if(used!=0)begin pa[0]<=qa[rp]+48'(beat)*8;pd[0]<=qd[rp][beat[3:0]];pm[0]<=qm[rp][beat[3:0]];pi[0]<=qi[rp];pe[0]<=qe[rp];plast[0]<=beat==5'(ql[rp]);
     if(pop)begin rp<=rp+1;beat<=0;end else beat<=beat+1;
    end
   end
   for(integer j=1;j<3;j++)if(j==1?move1:move2)begin pv[j]<=pv[j-1];pa[j]<=pa[j-1];pd[j]<=pd[j-1];pm[j]<=pm[j-1];pi[j]<=pi[j-1];pe[j]<=pe[j-1];plast[j]<=plast[j-1];end
   if(bvalid_q && bready_i && !pass_b)bvalid_q<=0;
   if(retire)begin
    if(cancel)cancelled_beats_o<=cancelled_beats_o+1;else retired_bytes_o<=retired_bytes_o+8;
    if(plast[2])begin bvalid_q<=1;bid_q<=pi[2];bresp_q<=cancel?2:0;bep<=pe[2];end
   end
   if(arvalid_i && arready_o)begin reading<=1;read_hung<=0;read_cancel<=arid_i==NPU_ID && npu_epoch_i!=generation;ra<=araddr_i;rl<=arlen_i;ri<=arid_i;rc<=0;ar_epoch<=arid_i==NPU_ID?npu_epoch_i:generation;end
   if(rvalid_q && rready_i && !pass_r)begin
    rvalid_q<=0;
    if(rlast_q)reading<=0;
    else begin rc<=rc+1;if(rc==9'(rl))read_hung<=1;end
   end
   if(reading && !rvalid_q && !read_hung)begin
    rvalid_q<=1;rdata_q<=read_cancel?0:mem_rdata_i;rid_q<=ri;rep<=ar_epoch;
    rresp_q<=read_cancel?2:0;rlast_q<=rc==9'(rl) && !(hang_i==1 && reset_count_o==0 && ri==NPU_ID && !read_cancel);
   end
  end
 end
`ifndef SYNTHESIS
 DDR_no_retired_write:assert property(@(posedge clk_i)disable iff(!rst_ni)mem_valid_o && mem_id_o==NPU_ID |-> mem_epoch_o==generation && !target_reset_i);
 DDR_reset_authority:assert property(@(posedge clk_i)disable iff(!rst_ni)target_reset_i |-> iso_i);
 DDR_response_epoch_R:assert property(@(posedge clk_i)disable iff(!rst_ni)rvalid_o && rid_o==NPU_ID && !iso_i |-> (pass_r?inject_epoch:rep)==generation);
 DDR_response_epoch_B:assert property(@(posedge clk_i)disable iff(!rst_ni)bvalid_o && bid_o==NPU_ID && !iso_i |-> (pass_b?inject_epoch:bep)==generation);
 DDR_capacity:assert property(@(posedge clk_i)disable iff(!rst_ni)used<=4 && wc<=16);
 DDR_retirement_cover:cover property(@(posedge clk_i)rst_ni && reset_count_o!=0 && mem_valid_o && mem_id_o==NPU_ID && mem_epoch_o==generation);
`endif
endmodule
