// Integration fixture: actual platform wrapper + actual pinned PLIC + RTL
// DDR commit fence. Host supplies memory cells/read responses, never proof pins.
module npu_hal_soc (
 input wire clk_i,rst_ni,csr_valid_i,csr_write_i,input wire [47:0] csr_addr_i,
 input wire [31:0] csr_wdata_i,input wire [3:0] csr_wstrb_i,
 output wire csr_ready_o,csr_error_o,output wire [31:0] csr_rdata_o,
 output wire cpu_irq_o,npu_irq_o,
 output wire [47:0] araddr_o,output wire [7:0] arlen_o,output wire arvalid_o,rready_o,
 input wire arready_i,rvalid_i,rlast_i,input wire [63:0] rdata_i,input wire [1:0] rresp_i,rid_i,
 output wire commit_valid_o,input wire commit_ready_i,output wire [47:0] commit_addr_o,
 output wire [63:0] commit_data_o,output wire [7:0] commit_strb_o,output wire [31:0] commit_epoch_o,
 input wire early_b_i,late_b_i,input wire [1:0] corrupt_bid_i,
 output wire isolate_req_o,isolation_ack_o,recovery_ack_o,output wire [31:0] epoch_o,
 output wire [31:0] status_o,error_o,suppressed_r_o,suppressed_b_o,
 output wire owner_o,fault_o,output wire [4:0] pending_writes_o,
 input wire macro_we_i,macro_ce_i,macro_re_i,input wire [5:0] macro_wa_i,macro_ra_i,
 input wire [63:0] macro_data_i,input wire [7:0] macro_mask_i,output wire [63:0] macro_data_o
);
 typedef struct packed {logic [31:0] addr;logic write;logic [31:0] wdata;logic [3:0] wstrb;logic valid;} reg_req_t;
 typedef struct packed {logic [31:0] rdata;logic error;logic ready;} reg_rsp_t;
 reg_req_t plic_request;reg_rsp_t plic_response;
 wire plic_select=csr_addr_i>=48'h04000000 && csr_addr_i<48'h08000000;
 wire [1:0] plic_irq;wire [5:0] plic_id[2];wire [1:0] msip;
 wire npu_ready,npu_error;wire [31:0] npu_rdata;
 assign plic_request='{addr:32'(csr_addr_i-48'h04000000),write:csr_write_i,wdata:csr_wdata_i,wstrb:csr_wstrb_i,valid:csr_valid_i && plic_select};
 assign csr_ready_o=plic_select?plic_response.ready:npu_ready;
 assign csr_error_o=plic_select?plic_response.error:npu_error;
 assign csr_rdata_o=plic_select?plic_response.rdata:npu_rdata;
 assign cpu_irq_o=plic_irq[0];
 rv_plic #(.reg_req_t(reg_req_t),.reg_rsp_t(reg_rsp_t)) plic(.clk_i,.rst_ni,.reg_req_i(plic_request),.reg_rsp_o(plic_response),
  .intr_src_i({5'b0,npu_irq_o,58'b0}),.irq_o(plic_irq),.irq_id_o(plic_id),.msip_o(msip));
 wire [47:0] awaddr;wire [7:0] awlen;wire awvalid,awready,wvalid,wready,wlast,bvalid,bready;
 wire [63:0] wdata;wire [7:0] wstrb;wire [1:0] bid,bresp;
 wire fence_ack,fence_idle;
 npu_platform_wrapper dut(.clk_i,.rst_ni,.external_fault_i(1'b0),.csr_valid_i(csr_valid_i && !plic_select),.csr_write_i,.csr_addr_i,.csr_wdata_i,.csr_wstrb_i,
  .csr_ready_o(npu_ready),.csr_error_o(npu_error),.csr_rdata_o(npu_rdata),.irq_o(npu_irq_o),
  .araddr_o,.arlen_o,.arvalid_o,.arready_i,.rready_o,.rvalid_i,.rlast_i,.rdata_i,.rresp_i,.rid_i,
  .awaddr_o(awaddr),.awlen_o(awlen),.awvalid_o(awvalid),.awready_i(awready),.wvalid_o(wvalid),.wready_i(wready),.wlast_o(wlast),.wdata_o(wdata),.wstrb_o(wstrb),
  .bvalid_i(bvalid || late_b_i),.bready_o(bready),.bresp_i(bresp),.bid_i(corrupt_bid_i!=0?corrupt_bid_i:bid),
  .arsize_o(),.awsize_o(),.arburst_o(),.awburst_o(),.arid_o(),.awid_o(),
  .ddr_fence_ack_i(fence_ack),.ddr_idle_i(fence_idle),.ddr_commit_i(commit_valid_o && commit_ready_i),.ddr_commit_addr_i(commit_addr_o),.ddr_commit_epoch_i(commit_epoch_o),
  .isolate_req_o,.isolation_ack_o,.recovery_ack_o,.epoch_o,.suppressed_r_o,.suppressed_b_o,.status_o,.error_o,.owner_o,.fault_o,.action_index_o(),.action_count_o());
 npu_ddr_commit_fence fence(.clk_i,.rst_ni,.isolate_req_i(isolate_req_o),.epoch_i(epoch_o),
  .awaddr_i(awaddr),.awlen_i(awlen),.awvalid_i(awvalid),.awready_o(awready),.wdata_i(wdata),.wstrb_i(wstrb),.wvalid_i(wvalid),.wlast_i(wlast),.wready_o(wready),
  .bvalid_o(bvalid),.bready_i(bready && !late_b_i),.bresp_o(bresp),.bid_o(bid),
  .commit_valid_o,.commit_ready_i,.commit_addr_o,.commit_data_o,.commit_strb_o,.commit_epoch_o,.early_b_i,
  .fence_ack_o(fence_ack),.idle_o(fence_idle),.pending_o(pending_writes_o));
 npu_sram_macro #(.WORDS(64),.TECH(1)) macro_contract(.clk_i,.we_i(macro_we_i),.waddr_i(macro_wa_i),.wdata_i(macro_data_i),.wmask_i(macro_mask_i),
  .rce_i(macro_ce_i),.re_i(macro_re_i),.raddr_i(macro_ra_i),.rdata_o(macro_data_o));
 // UNISIM global startup signals; functional storage validity is reset by RTL.
 glbl glbl();
endmodule
module glbl; wire GSR=1'b0;wire GTS=1'b0;endmodule
