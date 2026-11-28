// Harness for the bus adapters and the stand-alone R2 blocks (driven by tb/sim_r2_main.cpp):
// APB and AXI4-Lite CSR bridges (each in front of its own npu_csr), post-processing unit and
// MIG status bridge.
module npu_r2_tb (
 input  wire         clk_i,
 input  wire         rst_ni,
 // APB bridge
 input  wire [15:0]  paddr_i,
 input  wire         psel_i,
 input  wire         penable_i,
 input  wire         pwrite_i,
 input  wire [31:0]  pwdata_i,
 input  wire [3:0]   pstrb_i,
 output wire         pready_o,
 output wire [31:0]  prdata_o,
 output wire         pslverr_o,
 // AXI4-Lite bridge
 input  wire [15:0]  s_axil_awaddr_i,
 input  wire         s_axil_awvalid_i,
 output wire         s_axil_awready_o,
 input  wire [31:0]  s_axil_wdata_i,
 input  wire [3:0]   s_axil_wstrb_i,
 input  wire         s_axil_wvalid_i,
 output wire         s_axil_wready_o,
 output wire [1:0]   s_axil_bresp_o,
 output wire         s_axil_bvalid_o,
 input  wire         s_axil_bready_i,
 input  wire [15:0]  s_axil_araddr_i,
 input  wire         s_axil_arvalid_i,
 output wire         s_axil_arready_o,
 output wire [31:0]  s_axil_rdata_o,
 output wire [1:0]   s_axil_rresp_o,
 output wire         s_axil_rvalid_o,
 input  wire         s_axil_rready_i,
 // Post-processing unit
 input  wire         post_en_i,
 input  wire         relu_en_i,
 input  wire signed [31:0] mult_i,
 input  wire [5:0]   shift_i,
 input  wire [255:0] tile_bias_i,
 input  wire         in_valid_i,
 input  wire [4:0]   in_addr_i,
 input  wire [63:0]  in_data_i,
 output wire         out_valid_o,
 output wire [4:0]   out_addr_o,
 output wire [63:0]  out_data_int32_o,
 output wire [15:0]  out_data_int8_o,
 // MIG status bridge
 input  wire         npu_aw_fire_i,
 input  wire         npu_b_fire_i,
 input  wire         fence_idle_i,
 input  wire         fence_commit_valid_i,
 input  wire         mig_init_calib_complete_i,
 input  wire         mig_app_rdy_i,
 input  wire         mig_app_wdf_rdy_i,
 output wire         mig_calibrated_sync_o,
 output wire         ddr_commit_ready_o,
 output wire         ddr_idle_qualified_o,
 output wire [5:0]   inflight_writes_o,
 output wire         mig_fault_o
);
 localparam logic [63:0] CSR_BASE = 64'h0301_0000;

 // APB bridge -> CSR instance 0
 wire        a_valid, a_write, a_ready, a_error;
 wire [63:0] a_addr;
 wire [31:0] a_wdata, a_rdata;
 wire [3:0]  a_wstrb;
 npu_apb_bridge #(.BASE_ADDR(CSR_BASE)) u_apb (
  .pclk_i(clk_i), .preset_ni(rst_ni),
  .paddr_i, .psel_i, .penable_i, .pwrite_i, .pwdata_i, .pstrb_i,
  .pready_o, .prdata_o, .pslverr_o,
  .csr_valid_o(a_valid), .csr_write_o(a_write), .csr_addr_o(a_addr),
  .csr_wdata_o(a_wdata), .csr_wstrb_o(a_wstrb),
  .csr_ready_i(a_ready), .csr_error_i(a_error), .csr_rdata_i(a_rdata)
 );

 // AXI4-Lite bridge -> CSR instance 1
 wire        x_valid, x_write, x_ready, x_error;
 wire [63:0] x_addr;
 wire [31:0] x_wdata, x_rdata;
 wire [3:0]  x_wstrb;
 npu_axil_bridge #(.BASE_ADDR(CSR_BASE)) u_axil (
  .clk_i, .rst_ni,
  .s_axil_awaddr_i, .s_axil_awvalid_i, .s_axil_awready_o,
  .s_axil_wdata_i, .s_axil_wstrb_i, .s_axil_wvalid_i, .s_axil_wready_o,
  .s_axil_bresp_o, .s_axil_bvalid_o, .s_axil_bready_i,
  .s_axil_araddr_i, .s_axil_arvalid_i, .s_axil_arready_o,
  .s_axil_rdata_o, .s_axil_rresp_o, .s_axil_rvalid_o, .s_axil_rready_i,
  .csr_valid_o(x_valid), .csr_write_o(x_write), .csr_addr_o(x_addr),
  .csr_wdata_o(x_wdata), .csr_wstrb_o(x_wstrb),
  .csr_ready_i(x_ready), .csr_error_i(x_error), .csr_rdata_i(x_rdata)
 );

 npu_csr #(.BASE(CSR_BASE)) u_csr_apb (
  .clk_i, .rst_ni, .isolate_i(1'b0),
  .valid_i(a_valid), .write_i(a_write), .addr_i(a_addr), .wdata_i(a_wdata), .wstrb_i(a_wstrb),
  .ready_o(a_ready), .error_o(a_error), .rdata_o(a_rdata),
  .dma_addr_bits_i(7'd48),
  .ram_first_i({128'b0, 64'h80400000}), .ram_last_i({128'b0, 64'h807fffff}),
  .ram_region_valid_i(3'b001),
  .start_o(), .soft_reset_o(), .idle_o(), .busy_o(), .quiesce_o(), .fault_hold_o(), .irq_o(),
  .m_o(), .n_o(), .k_o(), .job_id_o(), .action_count_o(), .action_index_o(),
  .a_o(), .b_o(), .c_o(),
  .stage_advance_i(1'b0), .job_done_i(1'b0), .job_error_i(1'b0), .fault_i(1'b0),
  .reset_ack_i(1'b0), .recovery_ack_i(1'b0), .engine_error_i(32'd0),
  .monitor_status_o(), .monitor_error_o(), .monitor_pending_o(), .monitor_mask_o(), .monitor_reject_o()
 );

 npu_csr #(.BASE(CSR_BASE)) u_csr_axil (
  .clk_i, .rst_ni, .isolate_i(1'b0),
  .valid_i(x_valid), .write_i(x_write), .addr_i(x_addr), .wdata_i(x_wdata), .wstrb_i(x_wstrb),
  .ready_o(x_ready), .error_o(x_error), .rdata_o(x_rdata),
  .dma_addr_bits_i(7'd48),
  .ram_first_i({128'b0, 64'h80400000}), .ram_last_i({128'b0, 64'h807fffff}),
  .ram_region_valid_i(3'b001),
  .start_o(), .soft_reset_o(), .idle_o(), .busy_o(), .quiesce_o(), .fault_hold_o(), .irq_o(),
  .m_o(), .n_o(), .k_o(), .job_id_o(), .action_count_o(), .action_index_o(),
  .a_o(), .b_o(), .c_o(),
  .stage_advance_i(1'b0), .job_done_i(1'b0), .job_error_i(1'b0), .fault_i(1'b0),
  .reset_ack_i(1'b0), .recovery_ack_i(1'b0), .engine_error_i(32'd0),
  .monitor_status_o(), .monitor_error_o(), .monitor_pending_o(), .monitor_mask_o(), .monitor_reject_o()
 );

 npu_postproc u_postproc (
  .clk_i, .rst_ni,
  .post_en_i, .relu_en_i, .mult_i, .shift_i, .tile_bias_i,
  .in_valid_i, .in_addr_i, .in_data_i,
  .out_valid_o, .out_addr_o, .out_data_int32_o, .out_data_int8_o
 );

 npu_mig_retire_bridge u_mig_bridge (
  .clk_i, .rst_ni,
  .npu_aw_fire_i, .npu_b_fire_i, .fence_idle_i, .fence_commit_valid_i,
  .mig_init_calib_complete_i, .mig_app_rdy_i, .mig_app_wdf_rdy_i,
  .mig_calibrated_sync_o, .ddr_commit_ready_o, .ddr_idle_qualified_o, .inflight_writes_o,
  .fault_o(mig_fault_o)
 );
endmodule
