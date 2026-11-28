// ASIC block boundary, single functional clock, standard-cell memory baseline.
// Fence/commit inputs must be provided by the trusted SoC endpoint contract.
// This wrapper does not implement scan, pad cells, a PLL or a DDR PHY.
module npu_asic_top (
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
 output wire [31:0] epoch_o,output wire [31:0] suppressed_r_o,suppressed_b_o,
 output wire [31:0] status_o,error_o,output wire owner_o,fault_o,
 output wire [31:0] action_index_o,action_count_o,output wire boundary_idle_o
);
 npu_platform_wrapper #(.SRAM_TECH(0)) implementation (.*);
endmodule
