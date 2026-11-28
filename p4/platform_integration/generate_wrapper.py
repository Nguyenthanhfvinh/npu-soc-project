"""Generate explicit port wiring (not FSM behavior) for the physical wrapper."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
text='''// Cheshire external-master/regbus boundary. All proof inputs are generated
// by the companion DDR commit fence, never writable by firmware.
module npu_platform_wrapper #(parameter integer SRAM_TECH=1) (
 input wire clk_i,rst_ni,external_fault_i,input wire csr_valid_i,csr_write_i,
 input wire [47:0] csr_addr_i,input wire [31:0] csr_wdata_i,input wire [3:0] csr_wstrb_i,
 output wire csr_ready_o,csr_error_o,output wire [31:0] csr_rdata_o,output wire irq_o,
 output wire [47:0] araddr_o,awaddr_o,output wire [7:0] arlen_o,awlen_o,
 output wire [2:0] arsize_o,awsize_o,output wire [1:0] arburst_o,awburst_o,arid_o,awid_o,
 output wire arlock_o,awlock_o,output wire [3:0] arcache_o,awcache_o,arqos_o,awqos_o,arregion_o,awregion_o,
 output wire [2:0] arprot_o,awprot_o,output wire [1:0] aruser_o,awuser_o,wuser_o,
 output wire arvalid_o,awvalid_o,wvalid_o,wlast_o,rready_o,bready_o,
 output wire [63:0] wdata_o,output wire [7:0] wstrb_o,
 input wire arready_i,awready_i,wready_i,rvalid_i,bvalid_i,rlast_i,
 input wire [63:0] rdata_i,input wire [1:0] rresp_i,bresp_i,rid_i,bid_i,
 input wire ddr_fence_ack_i,ddr_idle_i,ddr_commit_i,
 input wire [47:0] ddr_commit_addr_i,input wire [31:0] ddr_commit_epoch_i,
 output wire isolate_req_o,isolation_ack_o,recovery_ack_o,
 output logic [31:0] epoch_o,output wire [31:0] suppressed_r_o,suppressed_b_o,
 output wire [31:0] status_o,error_o,output wire owner_o,fault_o,
 output wire [31:0] action_index_o,action_count_o,output wire boundary_idle_o
);
 (* async_reg="true" *) logic [1:0] reset_release;
 always_ff @(posedge clk_i or negedge rst_ni)
  if(!rst_ni) reset_release<=0;else reset_release<={reset_release[0],1'b1};
 wire core_reset_n=reset_release[1];
 wire [63:0] u_araddr,u_awaddr,u_wdata,u_rdata;wire [7:0] u_arlen,u_awlen,u_wstrb;
 wire u_arvalid,u_awvalid,u_wvalid,u_wlast,u_rready,u_bready,u_arready,u_awready,u_wready,u_rvalid,u_bvalid,u_rlast;
 wire [1:0] u_rresp,u_bresp,u_rid,u_bid;
 wire boundary_clean,read_pending,write_pending;
 assign boundary_idle_o=boundary_clean;
 logic clean_sample,epoch_reset_done,ack_previous;
 wire safe=isolate_req_o && boundary_clean && ddr_fence_ack_i && !ddr_commit_i;
 always_ff @(posedge clk_i or negedge core_reset_n) begin
  if(!core_reset_n) begin clean_sample<=0;epoch_reset_done<=0;epoch_o<=0;ack_previous<=0;end
  else begin
   clean_sample<=safe;epoch_reset_done<=safe && clean_sample;
   ack_previous<=isolation_ack_o;
   if(isolation_ack_o && !ack_previous) epoch_o<=epoch_o+1;
  end
 end
 assign arsize_o=3;assign awsize_o=3;assign arburst_o=1;assign awburst_o=1;assign arid_o=0;assign awid_o=0;
 assign arlock_o=0;assign awlock_o=0;assign arcache_o=0;assign awcache_o=0;
 assign arqos_o=0;assign awqos_o=0;assign arregion_o=0;assign awregion_o=0;
 assign arprot_o=0;assign awprot_o=0;assign aruser_o=0;assign awuser_o=0;assign wuser_o=0;
 npu_top #(.CSR_BASE(64'h03010000),.ISO_BASE(64'h03011000),.SRAM_TECH(SRAM_TECH)) core (
 .clk_i,.rst_ni(core_reset_n),.external_fault_i,.csr_valid_i,.csr_write_i,.csr_addr_i({16'b0,csr_addr_i}),.csr_wdata_i,.csr_wstrb_i,
 .csr_ready_o,.csr_error_o,.csr_rdata_o,.irq_o,
 .dma_addr_bits_i(7'd48),.ram_first_i({128'b0,64'h80400000}),.ram_last_i({128'b0,64'h807fffff}),.ram_region_valid_i(3'b001),
 .stage_ready_i(1'b1),.compute_ce_i(1'b1),
 .fabric_isolated_i(safe),.domain_reset_done_i(epoch_reset_done),.old_responses_blocked_i(isolate_req_o),
 .isolate_req_o,.isolation_ack_o,.recovery_ack_o,
 .mon_status_o(status_o),.mon_error_o(error_o),.mon_owner_o(owner_o),.mon_fault_hold_o(fault_o),
 .mon_csrindex_o(action_index_o),.mon_actioncount_o(action_count_o),
'''
signals=['araddr','awaddr','arlen','awlen','arvalid','awvalid','wvalid','wlast','rready','bready','wdata','wstrb']
signals_in=['arready','awready','wready','rvalid','bvalid','rlast','rdata','rresp','bresp','rid','bid']
connections=[f'.{n}_o(u_{n})' for n in signals]+[f'.{n}_i(u_{n})' for n in signals_in]
connections+=['.'+n+'_o()' for n in ['arsize','awsize','arburst','awburst','arid','awid','mon_stage_valid','mon_stage_accept','mon_kind','mon_tile','mon_chunk','mon_index','mon_job_id','mon_addr','mon_bytes','mon_rows','mon_cols','mon_valid_k','mon_clear','mon_last_k','mon_last_tile','mon_protocol_fault','mon_job_done','mon_irqstatus','mon_irqmask','mon_reject']]
text+=',\n '.join(connections)+');\n'
text+=' npu_axi_isolation boundary(.clk_i,.rst_ni(core_reset_n),.isolate_i(isolate_req_o),.isolation_ack_i(isolation_ack_o),.recover_i(recovery_ack_o),.commit_idle_i(ddr_idle_i),.receiver_reset_i(safe && clean_sample),\n'
text+=',\n '.join([f'.u_{n}_i(u_{n})' for n in ['araddr','awaddr','arlen','awlen','arvalid','awvalid','wvalid','wlast','rready','bready','wdata','wstrb']]+[f'.u_{n}_o(u_{n})' for n in ['arready','awready','wready','rvalid','bvalid','rlast','rdata','rresp','bresp','rid','bid']]+[f'.{n}_o' for n in signals]+[f'.{n}_i' for n in signals_in])+',\n'
text+='''.clean_o(boundary_clean),.dropped_r_o(suppressed_r_o),.dropped_b_o(suppressed_b_o),.read_pending_o(read_pending),.write_pending_o(write_pending));
`ifndef SYNTHESIS
 PLATFORM_ACK: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_o |-> boundary_clean && ddr_fence_ack_i && !ddr_commit_i);
 PLATFORM_NO_PHYSICAL_LATE_WRITE: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_o |-> !(ddr_commit_i && ddr_commit_addr_i>=48'h80400000 && ddr_commit_addr_i<48'h80800000));
 PLATFORM_NO_RETIRED_EPOCH_COMMIT: assert property (@(posedge clk_i) disable iff(!rst_ni)
  ddr_commit_i |-> ddr_commit_epoch_i==epoch_o);
 PLATFORM_QUALIFIED: assert property (@(posedge clk_i) disable iff(!rst_ni)
  recovery_ack_o |-> epoch_reset_done && boundary_clean && ddr_fence_ack_i);
 cover property (@(posedge clk_i) rst_ni && isolate_req_o && !ddr_fence_ack_i);
 cover property (@(posedge clk_i) rst_ni && recovery_ack_o);
`endif
endmodule
'''
(ROOT/'p4/rtl/npu_platform_wrapper.sv').write_text(text)
