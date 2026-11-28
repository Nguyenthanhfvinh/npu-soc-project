// End-to-End Verilator Testbench for npu_top_r2 (Ping-Pong + Post-Proc + AXI4 DMA)
module npu_top_r2_tb (
 input logic clk_i,
 input logic rst_ni
);
 logic        csr_valid, csr_write;
 logic [63:0] csr_addr;
 logic [31:0] csr_wdata, csr_rdata;
 logic        csr_ready, csr_error, irq;

 wire  [63:0] araddr, awaddr, wdata;
 wire  [7:0]  arlen, awlen, wstrb;
 wire  [2:0]  arsize, awsize;
 wire  [1:0]  arburst, awburst, arid, awid;
 wire         arvalid, awvalid, wvalid, wlast, rready, bready;
 logic        arready, awready, wready, rvalid, bvalid, rlast;
 logic [63:0] rdata;
 wire         isolate_req, isolation_ack, recovery_ack;
 wire         mon_job_done;
 wire  [31:0] mon_status, mon_error;

 npu_top_r2 #(.ENABLE_PINGPONG(1'b1)) dut (
  .clk_i, .rst_ni, .external_fault_i(1'b0),
  .csr_valid_i(csr_valid), .csr_write_i(csr_write), .csr_addr_i(csr_addr),
  .csr_wdata_i(csr_wdata), .csr_wstrb_i(4'hF),
  .csr_ready_o(csr_ready), .csr_error_o(csr_error), .csr_rdata_o(csr_rdata), .irq_o(irq),
  .dma_addr_bits_i(7'd32),
  .ram_first_i({64'h0, 64'h0, 64'h80000000}),
  .ram_last_i ({64'h0, 64'h0, 64'h80FFFFFF}),
  .ram_region_valid_i(3'b001),
  .stage_ready_i(1'b1), .compute_ce_i(1'b1),
  .r2_post_en_i(1'b0), .r2_relu_en_i(1'b0), .r2_mult_i(32'sd1), .r2_shift_i(6'd0), .r2_tile_bias_i(256'd0),
  .araddr_o(araddr), .awaddr_o(awaddr), .arlen_o(arlen), .awlen_o(awlen),
  .arsize_o(arsize), .awsize_o(awsize), .arburst_o(arburst), .awburst_o(awburst),
  .arid_o(arid), .awid_o(awid),
  .arvalid_o(arvalid), .awvalid_o(awvalid), .wvalid_o(wvalid), .wlast_o(wlast),
  .rready_o(rready), .bready_o(bready),
  .arready_i(arready), .awready_i(awready), .wready_i(wready),
  .rvalid_i(rvalid), .bvalid_i(bvalid), .rlast_i(rlast),
  .rdata_i(rdata), .rresp_i(2'b00), .bresp_i(2'b00), .rid_i(2'd0), .bid_i(2'd0),
  .wdata_o(wdata), .wstrb_o(wstrb),
  .fabric_isolated_i(1'b0), .domain_reset_done_i(1'b0), .old_responses_blocked_i(1'b0),
  .isolate_req_o(isolate_req), .isolation_ack_o(isolation_ack), .recovery_ack_o(recovery_ack),
  .mon_stage_valid_o(), .mon_stage_accept_o(), .mon_owner_o(), .mon_fault_hold_o(),
  .mon_kind_o(), .mon_tile_o(), .mon_chunk_o(), .mon_index_o(), .mon_job_id_o(),
  .mon_addr_o(), .mon_bytes_o(), .mon_rows_o(), .mon_cols_o(), .mon_valid_k_o(),
  .mon_clear_o(), .mon_last_k_o(), .mon_last_tile_o(), .mon_protocol_fault_o(),
  .mon_job_done_o(mon_job_done), .mon_status_o(mon_status), .mon_error_o(mon_error),
  .mon_irqstatus_o(), .mon_irqmask_o(), .mon_actioncount_o(), .mon_csrindex_o(), .mon_reject_o()
 );

 // Simple AXI4 Memory Responder (returns constant 0x0101_0101_0101_0101 for A & B)
 logic [7:0] ar_beats_q;
 logic       r_active_q, w_done_q;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   arready <= 1'b1; rvalid <= 1'b0; rlast <= 1'b0; rdata <= 64'd0;
   ar_beats_q <= 8'd0; r_active_q <= 1'b0;
   awready <= 1'b1; wready <= 1'b1; bvalid <= 1'b0; w_done_q <= 1'b0;
  end else begin
   if (arvalid && arready && !r_active_q) begin
    r_active_q <= 1'b1;
    ar_beats_q <= arlen;
    rvalid <= 1'b1;
    rlast  <= (arlen == 8'd0);
    rdata  <= 64'h0101_0101_0101_0101; // all INT8 = +1
   end else if (r_active_q && rvalid && rready) begin
    if (ar_beats_q == 8'd0) begin
     r_active_q <= 1'b0;
     rvalid <= 1'b0;
     rlast  <= 1'b0;
    end else begin
     ar_beats_q <= ar_beats_q - 8'd1;
     rlast <= (ar_beats_q == 8'd1);
    end
   end

   if (wvalid && wready && wlast) begin
    bvalid <= 1'b1;
   end else if (bvalid && bready) begin
    bvalid <= 1'b0;
   end
  end
 end

 // CSR Sequencer: configure M=8, N=8, K=128 (2 chunks -> triggers Ping-Pong overlap)
 integer step_q, cyc_q;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   step_q <= 0; cyc_q <= 0;
   csr_valid <= 1'b0; csr_write <= 1'b0; csr_addr <= 64'd0; csr_wdata <= 32'd0;
  end else begin
   cyc_q <= cyc_q + 1;
   csr_valid <= 1'b0; csr_write <= 1'b0;
   case (step_q)
    0: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h020; csr_wdata<=32'h8040_0000; step_q<=1; end // A_LO
    1: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h028; csr_wdata<=32'h8050_0000; step_q<=2; end // B_LO
    2: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h030; csr_wdata<=32'h8060_0000; step_q<=3; end // C_LO
    3: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h038; csr_wdata<=32'd8;         step_q<=4; end // M=8
    4: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h03C; csr_wdata<=32'd8;         step_q<=5; end // N=8
    5: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h040; csr_wdata<=32'd128;       step_q<=6; end // K=128 (2 chunks)
    6: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h00C; csr_wdata<=32'h3;         step_q<=7; end // IRQ_EN
    7: begin csr_valid<=1; csr_write<=1; csr_addr<=64'h004; csr_wdata<=32'h1;         step_q<=8; end // START
    8: begin
     if (mon_job_done) begin
      $display("PASS: npu_top_r2 completed 8x8x128 (2 chunks, Ping-Pong) in %0d cycles, status=0x%08x, err=0x%08x", cyc_q, mon_status, mon_error);
      $finish;
     end else if (cyc_q > 5000) begin
      $display("FAIL: timeout at cycle %0d, status=0x%08x, err=0x%08x", cyc_q, mon_status, mon_error);
      $fatal(1);
     end
    end
    default: ;
   endcase
  end
 end
endmodule
