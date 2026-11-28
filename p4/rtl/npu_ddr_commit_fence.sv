// Place at the NPU DDR write ingress, after any fabric queues. The physical
// memory write acceptance below is the commit point for this contract.
// A board memory controller must supply that same completion guarantee.
module npu_ddr_commit_fence (
 input wire clk_i,rst_ni,isolate_req_i,input wire [31:0] epoch_i,
 input wire [47:0] awaddr_i,input wire [7:0] awlen_i,input wire awvalid_i,
 output wire awready_o,input wire [63:0] wdata_i,input wire [7:0] wstrb_i,input wire wvalid_i,wlast_i,
 output wire wready_o,output logic bvalid_o,input wire bready_i,
 output wire [1:0] bresp_o,bid_o,
 output wire commit_valid_o,input wire commit_ready_i,output wire [47:0] commit_addr_o,
 output wire [63:0] commit_data_o,output wire [7:0] commit_strb_o,output wire [31:0] commit_epoch_o,
 input wire early_b_i,output wire fence_ack_o,idle_o,output wire [4:0] pending_o
);
 logic have_aw,active,b_reported;logic [47:0] addr;logic [7:0] len;logic [4:0] count,index_q;
 logic [63:0] data[0:15];logic [7:0] mask[0:15];logic [31:0] owner_epoch;
 assign awready_o=!have_aw && !active && !bvalid_o;
 assign wready_o=count<16 && !active && !bvalid_o;
 assign bresp_o=0;assign bid_o=0;
 assign commit_valid_o=active && index_q<count;
 assign commit_addr_o=addr+48'(index_q)*8;assign commit_data_o=data[index_q[3:0]];
 assign commit_strb_o=mask[index_q[3:0]];assign commit_epoch_o=owner_epoch;
 assign pending_o=active?count-index_q:count;
 assign idle_o=!have_aw && !active && count==0 && !bvalid_o;
 assign fence_ack_o=isolate_req_i && idle_o;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin have_aw<=0;active<=0;b_reported<=0;addr<=0;len<=0;count<=0;index_q<=0;owner_epoch<=0;bvalid_o<=0;end
  else begin
   if(awvalid_i && awready_o) begin have_aw<=1;addr<=awaddr_i;len<=awlen_i;owner_epoch<=epoch_i;end
   if(wvalid_i && wready_o) begin data[count[3:0]]<=wdata_i;mask[count[3:0]]<=wstrb_i;count<=count+1;end
   if(have_aw && !active && 9'(count)==9'(len)+1) begin
    active<=1;index_q<=0;if(early_b_i) begin bvalid_o<=1;b_reported<=1;end
   end
   if(bvalid_o && bready_i) bvalid_o<=0;
   if(commit_valid_o && commit_ready_i) begin
    index_q<=index_q+1;
    if(index_q+1==count) begin
     active<=0;have_aw<=0;count<=0;index_q<=0;
     if(!b_reported) bvalid_o<=1;
     b_reported<=0;
    end
   end
  end
 end
`ifndef SYNTHESIS
 COMMIT_bounds: assert property (@(posedge clk_i) disable iff(!rst_ni)
  commit_valid_o |-> commit_addr_o>=48'h80400000 && commit_addr_o<48'h80800000);
 COMMIT_no_late_write: assert property (@(posedge clk_i) disable iff(!rst_ni)
  fence_ack_o |-> !commit_valid_o && pending_o==0);
 COMMIT_wlast: assert property (@(posedge clk_i) disable iff(!rst_ni)
  wvalid_i && wready_o && have_aw |-> wlast_i==(9'(count)==9'(len)));
 COMMIT_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  commit_valid_o && !commit_ready_i |=> commit_valid_o && $stable({commit_addr_o,commit_data_o,commit_strb_o,commit_epoch_o}));
`endif
endmodule
