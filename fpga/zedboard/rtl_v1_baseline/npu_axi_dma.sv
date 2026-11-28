module npu_axi_dma (
 input logic clk_i,rst_ni,abort_i,isolation_ack_i,recover_i,
 input logic cmd_valid_i,cmd_write_i,input logic [63:0] cmd_addr_i,input logic [9:0] cmd_bytes_i,
 output logic cmd_ready_o,done_valid_o,done_ok_o,done_quiesced_o,input logic done_ready_i,
 output logic buffer_we_o,output logic [5:0] buffer_word_o,output logic [63:0] buffer_data_o,
 output logic c_re_o,output logic [4:0] c_addr_o,input logic [63:0] c_data_i,input logic c_valid_i,
 output logic [63:0] araddr_o,awaddr_o,output logic [7:0] arlen_o,awlen_o,
 output logic [2:0] arsize_o,awsize_o,output logic [1:0] arburst_o,awburst_o,arid_o,awid_o,
 output logic arvalid_o,awvalid_o,wvalid_o,wlast_o,rready_o,bready_o,
 input logic arready_i,awready_i,wready_i,rvalid_i,bvalid_i,rlast_i,
 input logic [63:0] rdata_i,input logic [1:0] rresp_i,bresp_i,rid_i,bid_i,
 output logic [63:0] wdata_o,output logic [7:0] wstrb_o,
 output logic protocol_fault_o,mon_ar_owned_o,mon_aw_owned_o,mon_wlast_o,mon_final_b_o,
 output logic burst_complete_o
);
 localparam logic [2:0] IDLE=0,AR=1,R=2,W=3,FINISH=4,FAULT=5;
 logic [2:0] state_q;
 logic [63:0] addr_q;logic [9:0] left_q;
 logic [4:0] beats_q,r_count_q,w_count_q;
 logic [6:0] word_base_q;
 logic aw_sent_q,read_pending_q,wvalid_q,wlast_q,error_q,abort_q;
 logic [63:0] wdata_q;
 logic held_ar_q,held_aw_q;
 function automatic [4:0] burst_beats(input logic [63:0] addr,input logic [9:0] bytes);
  logic [7:0] size_b;
  logic [9:0] page_b;
  begin
   size_b = {1'b0, bytes[9:3]};
   page_b = 10'd512 - {1'b0, addr[11:3]};
   if(size_b > 8'd16) size_b = 8'd16;
   if({2'b0, size_b} > page_b) size_b = page_b[7:0];
   burst_beats = size_b[4:0];
  end
 endfunction
 assign cmd_ready_o=state_q==IDLE;
 assign araddr_o=addr_q;assign awaddr_o=addr_q;
 assign arlen_o={3'b0,beats_q}-1'b1;assign awlen_o=arlen_o;
 assign arsize_o=3;assign awsize_o=3;assign arburst_o=1;assign awburst_o=1;assign arid_o=0;assign awid_o=0;
 assign arvalid_o=(state_q==AR || (state_q==FAULT && held_ar_q)) && !isolation_ack_i;
 assign awvalid_o=((state_q==W && !aw_sent_q) || (state_q==FAULT && held_aw_q)) && !isolation_ack_i;
 assign wvalid_o=(state_q==W || state_q==FAULT) && wvalid_q && !isolation_ack_i;
 assign wdata_o=wdata_q;assign wlast_o=wlast_q;assign wstrb_o=8'hff;
 assign rready_o=state_q==R && !isolation_ack_i;
 assign bready_o=state_q==W && aw_sent_q && w_count_q==beats_q && !wvalid_q && !read_pending_q && !isolation_ack_i;
 assign c_re_o=state_q==W && !wvalid_q && !read_pending_q && w_count_q<beats_q && !isolation_ack_i;
 assign c_addr_o=5'(word_base_q+w_count_q);
 assign buffer_we_o=state_q==R && rvalid_i && rready_o && rresp_i==0 && !error_q &&
                    (rlast_i==(r_count_q+1'b1==beats_q)) && !abort_q && !abort_i;
 assign buffer_word_o=6'(word_base_q+r_count_q);assign buffer_data_o=rdata_i;
 assign mon_ar_owned_o=state_q==R || (state_q==FAULT && !done_quiesced_o);
 assign mon_aw_owned_o=aw_sent_q;assign mon_wlast_o=w_count_q==beats_q;
 assign mon_final_b_o=bvalid_i && bready_o && bresp_i==0 && bid_i==0 && left_q<=({5'b0,beats_q}<<3);
 assign burst_complete_o=(rvalid_i && rready_o && rlast_i && r_count_q+1'b1==beats_q) || (bvalid_i && bready_o);

 wire [63:0] next_addr_w = addr_q + ({56'b0, beats_q, 3'b0});
 wire [9:0]  next_left_w = left_q - ({2'b0, beats_q, 3'b0});

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   state_q<=IDLE;addr_q<=0;left_q<=0;beats_q<=0;r_count_q<=0;w_count_q<=0;word_base_q<=0;
   aw_sent_q<=0;read_pending_q<=0;wvalid_q<=0;wlast_q<=0;wdata_q<=0;error_q<=0;abort_q<=0;
   done_valid_o<=0;done_ok_o<=0;done_quiesced_o<=1;protocol_fault_o<=0;
   held_ar_q<=0;held_aw_q<=0;
  end else begin
   if(abort_i) abort_q<=1;
   if(done_valid_o && done_ready_i) begin
    done_valid_o<=0;
    if(state_q==FINISH) state_q<=IDLE;
   end
   if(cmd_valid_i && cmd_ready_o) begin
    addr_q<=cmd_addr_i;left_q<=cmd_bytes_i;beats_q<=burst_beats(cmd_addr_i,cmd_bytes_i);
    r_count_q<=0;w_count_q<=0;word_base_q<=0;aw_sent_q<=0;read_pending_q<=0;wvalid_q<=0;
    abort_q<=abort_i;error_q<=0;protocol_fault_o<=0;done_ok_o<=0;done_quiesced_o<=1;
    held_ar_q<=0;held_aw_q<=0;
    if(cmd_addr_i[2:0]!=0 || cmd_bytes_i==0 || cmd_bytes_i>512 || cmd_bytes_i[2:0]!=0 ||
       (&cmd_addr_i[63:9] && (10'(cmd_bytes_i-10'd1) > {1'b0, ~cmd_addr_i[8:0]}))) begin
     state_q<=FINISH;done_valid_o<=1;done_ok_o<=0;
    end else state_q<=cmd_write_i?W:AR;
   end
   if(state_q==AR && arvalid_o && arready_i) begin state_q<=R;r_count_q<=0;end
   if(state_q==AR && rvalid_i) begin
    state_q<=FAULT;protocol_fault_o<=1;done_valid_o<=1;done_ok_o<=0;done_quiesced_o<=0;
    held_ar_q<=!(arvalid_o && arready_i);
   end
   if(state_q==R && rvalid_i && rready_o) begin
    if(rresp_i!=0) error_q<=1;
    if(rid_i!=0 || rlast_i!=(r_count_q+1'b1==beats_q)) begin
     state_q<=FAULT;protocol_fault_o<=1;done_valid_o<=1;done_ok_o<=0;done_quiesced_o<=0;
    end else if(rlast_i) begin
     if(error_q || rresp_i!=0 || abort_q || abort_i || left_q<=({2'b0,beats_q,3'b0})) begin
      state_q<=FINISH;done_valid_o<=1;done_ok_o<=!(error_q || rresp_i!=0);done_quiesced_o<=1;
     end else begin
      addr_q<=next_addr_w;left_q<=next_left_w;
      word_base_q<=word_base_q+{2'b0,beats_q};
      beats_q<=burst_beats(next_addr_w,next_left_w);state_q<=AR;
     end
    end else r_count_q<=r_count_q+1'b1;
   end
   if(state_q==W) begin
    if(awvalid_o && awready_i) aw_sent_q<=1;
    if(c_re_o) read_pending_q<=1;
    if(c_valid_i && read_pending_q) begin
     wdata_q<=c_data_i;wvalid_q<=1;wlast_q<=w_count_q+1'b1==beats_q;read_pending_q<=0;
    end
    if(wvalid_o && wready_i) begin wvalid_q<=0;w_count_q<=w_count_q+1'b1;end
    if(bvalid_i && (!aw_sent_q || w_count_q!=beats_q)) begin
     state_q<=FAULT;protocol_fault_o<=1;done_valid_o<=1;done_ok_o<=0;done_quiesced_o<=0;
     held_aw_q<=!aw_sent_q && !(awvalid_o && awready_i);
    end else if(bvalid_i && bready_o) begin
     if(bid_i!=0) begin state_q<=FAULT;protocol_fault_o<=1;done_valid_o<=1;done_ok_o<=0;done_quiesced_o<=0;end
     else if(bresp_i!=0 || abort_q || abort_i || left_q<=({2'b0,beats_q,3'b0})) begin
      state_q<=FINISH;done_valid_o<=1;done_ok_o<=bresp_i==0;done_quiesced_o<=1;
     end else begin
      addr_q<=next_addr_w;left_q<=next_left_w;
      word_base_q<=word_base_q+{2'b0,beats_q};beats_q<=burst_beats(next_addr_w,next_left_w);
      w_count_q<=0;aw_sent_q<=0;read_pending_q<=0;wvalid_q<=0;
     end
    end
   end
   if(state_q==FAULT) begin
    if(arvalid_o && arready_i) held_ar_q<=0;
    if(awvalid_o && awready_i) held_aw_q<=0;
    if(wvalid_o && wready_i) wvalid_q<=0;
   end
   if((rvalid_i && state_q!=R && state_q!=AR && state_q!=FAULT) ||
      (bvalid_i && state_q!=W && state_q!=FAULT)) begin
    state_q<=FAULT;protocol_fault_o<=1;done_valid_o<=1;done_ok_o<=0;done_quiesced_o<=0;
    held_ar_q<=arvalid_o && !arready_i;held_aw_q<=awvalid_o && !awready_i;
   end
   if(isolation_ack_i && recover_i) begin
    state_q<=IDLE;done_valid_o<=0;protocol_fault_o<=0;aw_sent_q<=0;wvalid_q<=0;read_pending_q<=0;abort_q<=0;
    held_ar_q<=0;held_aw_q<=0;
   end
  end
 end
`ifndef SYNTHESIS
 SVA_05_B_retire: assert property (@(posedge clk_i) disable iff(!rst_ni)
  bvalid_i && bready_o |-> aw_sent_q && w_count_q==beats_q && !wvalid_q);
 SVA_05_bad_RLAST: assert property (@(posedge clk_i) disable iff(!rst_ni)
  rvalid_i && rready_o && (rid_i!=0 || rlast_i!=(r_count_q+1'b1==beats_q))
  |=> protocol_fault_o && !done_ok_o);
 SVA_03_abort_no_next_burst: assert property (@(posedge clk_i) disable iff(!rst_ni)
  abort_i && burst_complete_o |=> state_q==FINISH || state_q==FAULT);
`endif
endmodule
