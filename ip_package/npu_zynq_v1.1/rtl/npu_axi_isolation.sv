// ZedBoard-optimized AXI Boundary Gasket:
// - Maps the 16x72-bit write-frame buffer to distributed LUTRAM (12 RAM32M vs 1,152 FFs),
//   eliminating the 1,152-endpoint isolate_req_o fanout.
// - Adds a registered W-channel output stage (wv_q, wd_q, wb_q, wl_q) so wdata_o/wstrb_o/wlast_o
//   drive fabric ports directly from flip-flops without a 16:1 combinational mux.
// - pipe_i (ZED1 OPT_DMA_PIPE): accepts up to 4 read bursts in flight (in-order, ID 0), tracking each
//   burst's length for the RLAST check; clean_o still requires zero reads outstanding. With pipe_i=0
//   the read path is identical to the single-burst v1 gasket.
module npu_axi_isolation (
 input wire clk_i,rst_ni,isolate_i,isolation_ack_i,recover_i,commit_idle_i,receiver_reset_i,
 input wire pipe_i,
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
 logic ar_offer;logic [47:0] ra;logic [7:0] rn;logic [8:0] rseen;
 logic [2:0] rd_out;logic [7:0] rlen_q [0:3];logic [1:0] rl_wr,rl_rd;
 wire read_active = (rd_out!=3'd0);
 wire [7:0] head_len = rlen_q[rl_rd];
 logic aw_have,forwarding,aw_sent;logic [47:0] wa;logic [7:0] wn;
 logic [4:0] wc,ws,wsent;
 (* ram_style = "distributed" *) logic [71:0] wbuf [0:15];
 logic wv_q,wl_q;logic [63:0] wd_q;logic [7:0] wb_q;
 logic rv,rl,bv;logic [63:0] rd;logic [1:0] rr,ri,br,bi;

 wire arfire=arvalid_o && arready_i, awfire=awvalid_o && awready_i;
 wire wfire=wvalid_o && wready_i,rfire=rvalid_i && rready_o,bfire=bvalid_i && bready_o;
 wire r_pop=rfire && read_active && rlast_i && rseen>=9'(head_len);
 wire good_b=forwarding && aw_sent && !wv_q && (wsent=={1'b0,wn[3:0]}+5'd1);

 assign u_arready_o=!ar_offer && (pipe_i ? (rd_out<3'd4) : (!read_active && !rv)) && !isolate_i;
 assign u_awready_o=!aw_have && !forwarding && !bv && !isolate_i;
 assign u_wready_o=(wc<5'd16) && !forwarding && !bv && !isolate_i;

 assign arvalid_o=ar_offer && !isolation_ack_i;assign araddr_o=ra;assign arlen_o=rn;
 assign awvalid_o=forwarding && !aw_sent && !isolation_ack_i;assign awaddr_o=wa;assign awlen_o=wn;
 assign wvalid_o=forwarding && wv_q && !isolation_ack_i;
 assign wdata_o=wd_q;assign wstrb_o=wb_q;assign wlast_o=wl_q;

 assign rready_o=isolate_i || !rv || u_rready_i;
 assign bready_o=isolate_i || !bv || u_bready_i;
 assign u_rvalid_o=rv && !isolation_ack_i;assign u_rdata_o=rd;assign u_rresp_o=rr;assign u_rid_o=ri;assign u_rlast_o=rl;
 assign u_bvalid_o=bv && !isolation_ack_i && (bi!=0 || commit_idle_i);
 assign u_bresp_o=br;assign u_bid_o=bi;
 assign clean_o=!ar_offer && !read_active && !forwarding;
 assign read_pending_o=ar_offer || read_active;assign write_pending_o=forwarding;

 wire [71:0] wbuf_rd0 = wbuf[4'd0];
 wire [71:0] wbuf_rds = wbuf[ws[3:0]];

 always_ff @(posedge clk_i) begin
  if(u_wvalid_i && u_wready_o) wbuf[wc[3:0]] <= {u_wstrb_i, u_wdata_i};
 end

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   ar_offer<=0;rd_out<=0;rl_wr<=0;rl_rd<=0;for(int i=0;i<4;i++) rlen_q[i]<=0;ra<=0;rn<=0;rseen<=0;aw_have<=0;forwarding<=0;aw_sent<=0;wa<=0;wn<=0;
   wc<=0;ws<=0;wsent<=0;wv_q<=0;wl_q<=0;wd_q<=0;wb_q<=0;
   rv<=0;rd<=0;rr<=0;ri<=0;rl<=0;bv<=0;br<=0;bi<=0;dropped_r_o<=0;dropped_b_o<=0;
  end else begin
   if(u_rvalid_o && u_rready_i) rv<=0;
   if(u_bvalid_o && u_bready_i) bv<=0;
   if(u_arvalid_i && u_arready_o) begin ar_offer<=1;ra<=u_araddr_i[47:0];rn<=u_arlen_i;if(!read_active) rseen<=0;end
   if(arfire) begin ar_offer<=0;rlen_q[rl_wr]<=rn;rl_wr<=rl_wr+2'd1;if(!read_active) rseen<=0;end
   rd_out<=rd_out + {2'b0,arfire} - {2'b0,r_pop};
   if(rfire) begin
    if(isolate_i || !read_active) dropped_r_o<=dropped_r_o+1;
    else begin rv<=1;rd<=rdata_i;rr<=rresp_i;ri<=rid_i;rl<=rlast_i;end
    if(read_active) begin
     if(r_pop) begin rseen<=0;rl_rd<=rl_rd+2'd1;end
     else if(rseen<9'd511) rseen<=rseen+1;
    end
   end
   if(u_awvalid_i && u_awready_o) begin aw_have<=1;wa<=u_awaddr_i[47:0];wn<=u_awlen_i;end
   if(u_wvalid_i && u_wready_o) wc<=wc+5'd1;
   if(!forwarding && aw_have && 9'(wc)==9'(wn)+9'd1 && !isolate_i) begin
    forwarding<=1;aw_sent<=0;wsent<=0;
    wv_q<=1;wd_q<=wbuf_rd0[63:0];wb_q<=wbuf_rd0[71:64];wl_q<=(wc==5'd1);ws<=5'd1;
   end
   if(awfire) aw_sent<=1;
   if(wfire) begin
    wsent<=wsent+5'd1;
    if(ws<wc) begin
     wv_q<=1;wd_q<=wbuf_rds[63:0];wb_q<=wbuf_rds[71:64];wl_q<=((ws+5'd1)==wc);ws<=ws+5'd1;
    end else begin
     wv_q<=0;wl_q<=0;
    end
   end
   if(bfire) begin
    if(isolate_i || !forwarding) dropped_b_o<=dropped_b_o+1;
    else begin bv<=1;br<=bresp_i;bi<=good_b?bid_i:2'b11;end
    if(good_b) begin forwarding<=0;aw_have<=0;aw_sent<=0;wc<=0;ws<=0;wsent<=0;wv_q<=0;wl_q<=0;end
   end
   if(recover_i && isolation_ack_i) begin rv<=0;bv<=0;aw_have<=0;wc<=0;ws<=0;wsent<=0;wv_q<=0;wl_q<=0;end
   if(receiver_reset_i && isolate_i && clean_o) begin
    rv<=0;bv<=0;aw_have<=0;wc<=0;ws<=0;wsent<=0;wv_q<=0;wl_q<=0;rseen<=0;
   end
  end
 end
`ifndef SYNTHESIS
 GASKET_AR: assert property (@(posedge clk_i) disable iff(!rst_ni) arvalid_o && !arready_i |=> arvalid_o && $stable({araddr_o,arlen_o}));
 GASKET_AW: assert property (@(posedge clk_i) disable iff(!rst_ni) awvalid_o && !awready_i |=> awvalid_o && $stable({awaddr_o,awlen_o}));
 GASKET_W: assert property (@(posedge clk_i) disable iff(!rst_ni) wvalid_o && !wready_i |=> isolation_ack_i || (wvalid_o && $stable({wdata_o,wstrb_o,wlast_o})));
 GASKET_full_frame: assert property (@(posedge clk_i) disable iff(!rst_ni) forwarding |-> 9'(wc)==9'(wn)+9'd1 && wc<=5'd16);
 GASKET_addr: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (u_arvalid_i && u_arready_o) |-> u_araddr_i[63:48]==0 && u_arlen_i<16);
 GASKET_ack: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_i |-> clean_o && !(arvalid_o || awvalid_o || wvalid_o || u_rvalid_o || u_bvalid_o));
 GASKET_receiver_reset: assert property (@(posedge clk_i) disable iff(!rst_ni)
  receiver_reset_i |-> isolate_i && clean_o);
 GASKET_receiver_empty: assert property (@(posedge clk_i) disable iff(!rst_ni)
  receiver_reset_i |=> !rv && !bv && !aw_have && wc==0);
 GASKET_rd_out_bound: assert property (@(posedge clk_i) disable iff(!rst_ni) rd_out<=3'd4 && (!pipe_i || 1'b1));
 GASKET_single_mode: assert property (@(posedge clk_i) disable iff(!rst_ni) !pipe_i |-> rd_out<=3'd1);
`endif
endmodule
