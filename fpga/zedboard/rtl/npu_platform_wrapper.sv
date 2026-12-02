// Parameterized Platform Wrapper:
// - 100% standard PULP regbus handshake (transaction completes when csr_valid_i && csr_ready_o == 1)
//   with registered request capture AND registered response output, severing all MMIO combinational cones.
module npu_platform_wrapper #(
 parameter integer SRAM_TECH      = 0,
 parameter logic [63:0] CSR_BASE  = 64'h03010000,
 parameter logic [63:0] ISO_BASE  = 64'h03011000,
 parameter logic [6:0]  DMA_ADDR_BITS = 7'd48,
 parameter logic [63:0] DMA_FIRST = 64'h80400000,
 parameter logic [63:0] DMA_LAST  = 64'h807fffff
) (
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
 output wire [31:0] action_index_o,action_count_o,output wire boundary_idle_o,
 input wire a_broadcast_i = 1'b0,
 input wire cnn_int8_i = 1'b0,
 input logic vgu_en_i = 1'b0,
 input logic vgu_relu_i = 1'b0,
 input logic [31:0][31:0] vgu_bias_i = '0,
 input logic [31:0][31:0] vgu_m0_i = '0,
 input logic [31:0][7:0]  vgu_shift_i = '0,
 input wire [1:0] dma_opt_i,
 input logic wg_en_i = 1'b0,
 input logic [7:0] wg_w_i = 8'd0,
 input logic [7:0] wg_h_i = 8'd0,
 input logic [7:0] wg_cin_i = 8'd0,
 input logic wg_pad_i = 1'b0,
 output wire [1:0] wg_sts_reason_o,
 input logic pk_en_i = 1'b0,
 input logic [7:0] pk_wout_i = 8'd0,
 input logic [7:0] pk_hout_i = 8'd0,
 input logic [1:0] pk_op_i = 2'd0,
 output wire [2:0] pk_sts_reason_o,
 output wire comp_active_o,job_start_o,job_done_o,read_pending_o,write_pending_o
);
 (* async_reg="true" *) logic [1:0] reset_release;
 always_ff @(posedge clk_i or negedge rst_ni)
  if(!rst_ni) reset_release<=0;else reset_release<={reset_release[0],1'b1};
 wire core_reset_n=reset_release[1];

 // Fully registered 2-stage PULP regbus slice:
 // Stage A (IDLE -> PEND): latches csr_addr_i / csr_wdata_i / csr_write_i / csr_wstrb_i
 // Stage B (PEND -> RESP): executes 1-cycle core CSR access, latches rdata / error, asserts csr_ready_o=1
 logic        mmio_pend_q, mmio_write_q, mmio_resp_q, mmio_err_q;
 logic [47:0] mmio_addr_q;
 logic [31:0] mmio_wdata_q, mmio_rdata_q;
 logic [3:0]  mmio_wstrb_q;
 wire         core_csr_ready, core_csr_error;
 wire [31:0]  core_csr_rdata;

 assign csr_ready_o = mmio_resp_q;
 assign csr_error_o = mmio_err_q;
 assign csr_rdata_o = mmio_rdata_q;

 always_ff @(posedge clk_i or negedge core_reset_n) begin
  if(!core_reset_n) begin
   mmio_pend_q<=0;mmio_write_q<=0;mmio_addr_q<=0;mmio_wdata_q<=0;mmio_wstrb_q<=0;
   mmio_resp_q<=0;mmio_err_q<=0;mmio_rdata_q<=0;
  end else begin
   if(mmio_resp_q) begin
    mmio_resp_q <= 1'b0;
   end else if(mmio_pend_q) begin
    if(core_csr_ready) begin
     mmio_pend_q  <= 1'b0;
     mmio_resp_q  <= 1'b1;
     mmio_err_q   <= core_csr_error;
     mmio_rdata_q <= core_csr_rdata;
    end
   end else if(csr_valid_i) begin
    mmio_pend_q  <= 1'b1;
    mmio_write_q <= csr_write_i;
    mmio_addr_q  <= csr_addr_i;
    mmio_wdata_q <= csr_wdata_i;
    mmio_wstrb_q <= csr_wstrb_i;
   end
  end
 end

 wire [63:0] u_araddr,u_awaddr,u_wdata,u_rdata;wire [7:0] u_arlen,u_awlen,u_wstrb;
 wire u_arvalid,u_awvalid,u_wvalid,u_wlast,u_rready,u_bready,u_arready,u_awready,u_wready,u_rvalid,u_bvalid,u_rlast;
 wire [1:0] u_rresp,u_bresp,u_rid,u_bid;
 wire boundary_clean;
 wire dma_pipe;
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
 // AWCACHE=4'b0010 (Normal Non-Cacheable Non-Bufferable): ensures Zynq S_AXI_HP0 holds BVALID
 // until write data drains out of the HP0 AFI FIFO into the DDR interconnect CAM!
 assign arlock_o=0;assign awlock_o=0;assign arcache_o=4'b0011;assign awcache_o=4'b0010;
 assign arqos_o=0;assign awqos_o=0;assign arregion_o=0;assign awregion_o=0;
 assign arprot_o=0;assign awprot_o=0;assign aruser_o=0;assign awuser_o=0;assign wuser_o=0;

 npu_top #(.CSR_BASE(CSR_BASE),.ISO_BASE(ISO_BASE),.SRAM_TECH(SRAM_TECH)) core (
  .clk_i,.rst_ni(core_reset_n),.external_fault_i,
  .csr_valid_i(mmio_pend_q),.csr_write_i(mmio_write_q),.csr_addr_i({16'b0,mmio_addr_q}),
  .csr_wdata_i(mmio_wdata_q),.csr_wstrb_i(mmio_wstrb_q),
  .csr_ready_o(core_csr_ready),.csr_error_o(core_csr_error),.csr_rdata_o(core_csr_rdata),.irq_o,
  .dma_addr_bits_i(DMA_ADDR_BITS),.ram_first_i({128'b0,DMA_FIRST}),.ram_last_i({128'b0,DMA_LAST}),.ram_region_valid_i(3'b001),
  .stage_ready_i(1'b1),.compute_ce_i(1'b1),
  .fabric_isolated_i(safe),.domain_reset_done_i(epoch_reset_done),.old_responses_blocked_i(isolate_req_o),
  .isolate_req_o,.isolation_ack_o,.recovery_ack_o,
  .mon_status_o(status_o),.mon_error_o(error_o),.mon_owner_o(owner_o),.mon_fault_hold_o(fault_o),
  .mon_csrindex_o(action_index_o),.mon_actioncount_o(action_count_o),
  .a_broadcast_i(a_broadcast_i),.dma_opt_i(dma_opt_i),.cnn_int8_i(cnn_int8_i),
  .vgu_en_i(vgu_en_i),.vgu_relu_i(vgu_relu_i),.vgu_bias_i(vgu_bias_i),.vgu_m0_i(vgu_m0_i),.vgu_shift_i(vgu_shift_i),
  .wg_en_i(wg_en_i),.wg_w_i(wg_w_i),.wg_h_i(wg_h_i),.wg_cin_i(wg_cin_i),.wg_pad_i(wg_pad_i),
  .mon_wg_sts_reason_o(wg_sts_reason_o),.mon_wg_en_o(),.mon_wg_row_dma_o(),
  .pk_en_i(pk_en_i),.pk_wout_i(pk_wout_i),.pk_hout_i(pk_hout_i),.pk_op_i(pk_op_i),.mon_pk_sts_reason_o(pk_sts_reason_o),
  .mon_dma_pipe_o(dma_pipe),
  .mon_comp_active_o(comp_active_o),.mon_job_start_o(job_start_o),.mon_job_done_o(job_done_o),
  .araddr_o(u_araddr),.awaddr_o(u_awaddr),.arlen_o(u_arlen),.awlen_o(u_awlen),
  .arvalid_o(u_arvalid),.awvalid_o(u_awvalid),.wvalid_o(u_wvalid),.wlast_o(u_wlast),
  .rready_o(u_rready),.bready_o(u_bready),.wdata_o(u_wdata),.wstrb_o(u_wstrb),
  .arready_i(u_arready),.awready_i(u_awready),.wready_i(u_wready),
  .rvalid_i(u_rvalid),.bvalid_i(u_bvalid),.rlast_i(u_rlast),
  .rdata_i(u_rdata),.rresp_i(u_rresp),.bresp_i(u_bresp),.rid_i(u_rid),.bid_i(u_bid),
  .arsize_o(),.awsize_o(),.arburst_o(),.awburst_o(),.arid_o(),.awid_o(),
  .mon_stage_valid_o(),.mon_stage_accept_o(),.mon_kind_o(),.mon_tile_o(),.mon_chunk_o(),
  .mon_index_o(),.mon_job_id_o(),.mon_addr_o(),.mon_bytes_o(),.mon_rows_o(),.mon_cols_o(),
  .mon_valid_k_o(),.mon_clear_o(),.mon_last_k_o(),.mon_last_tile_o(),.mon_protocol_fault_o(),
  .mon_irqstatus_o(),.mon_irqmask_o(),.mon_reject_o());

 npu_axi_isolation boundary(
  .clk_i,.rst_ni(core_reset_n),.isolate_i(isolate_req_o),.isolation_ack_i(isolation_ack_o),
  .recover_i(recovery_ack_o),.commit_idle_i(ddr_idle_i),.receiver_reset_i(safe && clean_sample),.pipe_i(dma_pipe),
  .u_araddr_i(u_araddr),.u_awaddr_i(u_awaddr),.u_arlen_i(u_arlen),.u_awlen_i(u_awlen),
  .u_arvalid_i(u_arvalid),.u_awvalid_i(u_awvalid),.u_wvalid_i(u_wvalid),.u_wlast_i(u_wlast),
  .u_rready_i(u_rready),.u_bready_i(u_bready),.u_wdata_i(u_wdata),.u_wstrb_i(u_wstrb),
  .u_arready_o(u_arready),.u_awready_o(u_awready),.u_wready_o(u_wready),
  .u_rvalid_o(u_rvalid),.u_bvalid_o(u_bvalid),.u_rlast_o(u_rlast),
  .u_rdata_o(u_rdata),.u_rresp_o(u_rresp),.u_bresp_o(u_bresp),.u_rid_o(u_rid),.u_bid_o(u_bid),
  .araddr_o,.awaddr_o,.arlen_o,.awlen_o,.arvalid_o,.awvalid_o,.wvalid_o,.wlast_o,.rready_o,.bready_o,
  .wdata_o,.wstrb_o,.arready_i,.awready_i,.wready_i,.rvalid_i,.bvalid_i,.rlast_i,
  .rdata_i,.rresp_i,.bresp_i,.rid_i,.bid_i,
  .clean_o(boundary_clean),.dropped_r_o(suppressed_r_o),.dropped_b_o(suppressed_b_o),
  .read_pending_o(read_pending_o),.write_pending_o(write_pending_o));

`ifndef SYNTHESIS
 wire unused_commit = |{ddr_commit_addr_i, ddr_commit_epoch_i};
 PLATFORM_ACK: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_o |-> boundary_clean && ddr_fence_ack_i && !ddr_commit_i);
 PLATFORM_QUALIFIED: assert property (@(posedge clk_i) disable iff(!rst_ni)
  recovery_ack_o |-> epoch_reset_done && boundary_clean && ddr_fence_ack_i);
`endif
endmodule
