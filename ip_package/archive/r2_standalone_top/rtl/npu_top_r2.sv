// R2 Top-Level NPU Integration:
// Combines the core R1 NPU datapath, CSR, AXI4 DMA, and Fail-Closed Isolation Guard
// with Direction 2 (Ping-Pong Double-Buffered Scratchpads + Overlapped Controller)
// and Direction 3 (In-Pipeline Hardware Post-Processing: Bias + Requant + ReLU + INT8 Sat).
module npu_top_r2 #(
 parameter logic [63:0] CSR_BASE  = 64'h0,
 parameter logic [63:0] ISO_BASE  = 64'h1000,
 parameter integer      SRAM_TECH = 0,
 parameter bit          ENABLE_PINGPONG = 1'b1
) (
 input  logic               clk_i,
 input  logic               rst_ni,
 input  logic               external_fault_i,
 // CSR / MMIO interface
 input  logic               csr_valid_i,
 input  logic               csr_write_i,
 input  logic [63:0]        csr_addr_i,
 input  logic [31:0]        csr_wdata_i,
 input  logic [3:0]         csr_wstrb_i,
 output logic               csr_ready_o,
 output logic               csr_error_o,
 output logic [31:0]        csr_rdata_o,
 output logic               irq_o,
 // DMA region & control
 input  logic [6:0]         dma_addr_bits_i,
 input  logic [191:0]       ram_first_i,
 input  logic [191:0]       ram_last_i,
 input  logic [2:0]         ram_region_valid_i,
 input  logic               stage_ready_i,
 input  logic               compute_ce_i,
 // R2 Post-Processing configuration
 input  logic               r2_post_en_i,
 input  logic               r2_relu_en_i,
 input  logic signed [31:0] r2_mult_i,
 input  logic [5:0]         r2_shift_i,
 input  logic [255:0]       r2_tile_bias_i,
 // AXI4 Master DMA
 output wire  [63:0]        araddr_o,
 output wire  [63:0]        awaddr_o,
 output wire  [7:0]         arlen_o,
 output wire  [7:0]         awlen_o,
 output wire  [2:0]         arsize_o,
 output wire  [2:0]         awsize_o,
 output wire  [1:0]         arburst_o,
 output wire  [1:0]         awburst_o,
 output wire  [1:0]         arid_o,
 output wire  [1:0]         awid_o,
 output wire                arvalid_o,
 output wire                awvalid_o,
 output wire                wvalid_o,
 output wire                wlast_o,
 output wire                rready_o,
 output wire                bready_o,
 input  logic               arready_i,
 input  logic               awready_i,
 input  logic               wready_i,
 input  logic               rvalid_i,
 input  logic               bvalid_i,
 input  logic               rlast_i,
 input  logic [63:0]        rdata_i,
 input  logic [1:0]         rresp_i,
 input  logic [1:0]         bresp_i,
 input  logic [1:0]         rid_i,
 input  logic [1:0]         bid_i,
 output wire  [63:0]        wdata_o,
 output wire  [7:0]         wstrb_o,
 // Isolation & recovery handshake
 input  logic               fabric_isolated_i,
 input  logic               domain_reset_done_i,
 input  logic               old_responses_blocked_i,
 output wire                isolate_req_o,
 output wire                isolation_ack_o,
 output wire                recovery_ack_o,
 // Monitor outputs
 output wire                mon_stage_valid_o,
 output wire                mon_stage_accept_o,
 output wire                mon_owner_o,
 output wire                mon_fault_hold_o,
 output wire  [2:0]         mon_kind_o,
 output wire  [31:0]        mon_tile_o,
 output wire  [31:0]        mon_chunk_o,
 output wire  [31:0]        mon_index_o,
 output wire  [31:0]        mon_job_id_o,
 output wire  [63:0]        mon_addr_o,
 output wire  [9:0]         mon_bytes_o,
 output wire  [3:0]         mon_rows_o,
 output wire  [3:0]         mon_cols_o,
 output wire  [6:0]         mon_valid_k_o,
 output wire                mon_clear_o,
 output wire                mon_last_k_o,
 output wire                mon_last_tile_o,
 output wire                mon_protocol_fault_o,
 output wire                mon_job_done_o,
 output wire  [31:0]        mon_status_o,
 output wire  [31:0]        mon_error_o,
 output wire  [31:0]        mon_irqstatus_o,
 output wire  [31:0]        mon_irqmask_o,
 output wire  [31:0]        mon_actioncount_o,
 output wire  [31:0]        mon_csrindex_o,
 output wire  [31:0]        mon_reject_o
);
 wire csr_start, soft_reset, csr_idle, csr_busy, csr_quiesce;
 wire [31:0] m, n, k, action_count, csr_index;
 wire [63:0] a, b, c;
 wire [31:0] error_code;
 wire stage_advance, job_done, job_error, ctrl_fault, reset_ack;
 wire dma_cmd, dma_write, dma_ready, dma_done, dma_ok, dma_quiesced, done_ready, abort_req;
 wire comp_start, comp_ready, comp_done, comp_active, col_start, col_ready, col_done;
 wire wr_bank_sel, rd_bank_sel;
 wire buffer_we;
 wire [5:0] buffer_word;
 wire [63:0] buffer_data;
 wire c_re, c_valid_ram;
 wire [4:0] c_raddr;
 wire [63:0] c_rdata;
 wire ram_ce, ram_re;
 wire [5:0] ram_addr;
 wire [63:0] a_data, b_data;
 wire a_response, b_response;
 wire [2047:0] accumulators;
 wire col_we;
 wire [4:0] col_addr;
 wire [63:0] col_data;
 wire [5:0] col_words;
 wire post_valid;
 wire [4:0] post_addr;
 wire [63:0] post_data_int32;
 wire [15:0] post_data_int8;
 wire ar_owned, aw_owned, wlast_seen, final_b, burst_complete;
 wire iso_error, iso_recover;
 wire [31:0] iso_rdata, iso_epoch, iso_reads, iso_writes;
 wire npu_error;
 wire [31:0] npu_rdata;
 wire iso_select = (csr_addr_i >= ISO_BASE) && (csr_addr_i - ISO_BASE < 64'd256);
 wire engine_reset_n = rst_ni && !recovery_ack_o;

 assign csr_ready_o = 1'b1;
 assign csr_error_o = iso_select ? iso_error : npu_error;
 assign csr_rdata_o = iso_select ? iso_rdata : npu_rdata;
 assign mon_actioncount_o = action_count;
 assign mon_csrindex_o = csr_index;
 assign mon_job_done_o = job_done;

 npu_csr #(.BASE(CSR_BASE)) csr (
  .clk_i, .rst_ni, .isolate_i(isolate_req_o),
  .valid_i(csr_valid_i && !iso_select), .write_i(csr_write_i), .addr_i(csr_addr_i),
  .wdata_i(csr_wdata_i), .wstrb_i(csr_wstrb_i), .ready_o(), .error_o(npu_error), .rdata_o(npu_rdata),
  .dma_addr_bits_i, .ram_first_i, .ram_last_i, .ram_region_valid_i,
  .start_o(csr_start), .soft_reset_o(soft_reset), .idle_o(csr_idle), .busy_o(csr_busy), .quiesce_o(csr_quiesce),
  .fault_hold_o(mon_fault_hold_o), .irq_o,
  .m_o(m), .n_o(n), .k_o(k), .job_id_o(mon_job_id_o), .action_count_o(action_count), .action_index_o(csr_index),
  .a_o(a), .b_o(b), .c_o(c),
  .stage_advance_i(stage_advance), .job_done_i(job_done), .job_error_i(job_error),
  .fault_i(ctrl_fault || mon_protocol_fault_o),
  .reset_ack_i(reset_ack), .recovery_ack_i(recovery_ack_o), .engine_error_i(error_code),
  .monitor_status_o(mon_status_o), .monitor_error_o(mon_error_o), .monitor_pending_o(mon_irqstatus_o),
  .monitor_mask_o(mon_irqmask_o), .monitor_reject_o(mon_reject_o)
 );

 npu_controller_pingpong #(.ENABLE_PINGPONG(ENABLE_PINGPONG)) controller (
  .clk_i, .rst_ni, .external_fault_i, .start_i(csr_start), .soft_reset_i(soft_reset || isolate_req_o), .stage_ready_i,
  .isolation_ack_i(isolation_ack_o), .recover_i(iso_recover), .m_i(m), .n_i(n), .k_i(k), .a_i(a), .b_i(b), .c_i(c),
  .dma_ready_i(dma_ready), .compute_ready_i(comp_ready), .collect_ready_i(col_ready),
  .dma_done_i(dma_done), .dma_ok_i(dma_ok), .dma_quiesced_i(dma_quiesced), .compute_done_i(comp_done), .collect_done_i(col_done),
  .dma_cmd_valid_o(dma_cmd), .dma_write_o(dma_write), .compute_start_o(comp_start), .collect_start_o(col_start),
  .wr_bank_sel_o(wr_bank_sel), .rd_bank_sel_o(rd_bank_sel),
  .done_ready_o(done_ready), .abort_o(abort_req), .stage_valid_o(mon_stage_valid_o), .stage_accept_o(mon_stage_accept_o),
  .owner_o(mon_owner_o), .hold_o(), .stage_advance_o(stage_advance), .job_done_o(job_done), .job_error_o(job_error),
  .fault_o(ctrl_fault), .reset_ack_o(reset_ack), .recovery_ack_o, .error_code_o(error_code), .index_o(mon_index_o),
  .tile_o(mon_tile_o), .chunk_o(mon_chunk_o), .kind_o(mon_kind_o), .address_o(mon_addr_o), .bytes_o(mon_bytes_o),
  .rows_o(mon_rows_o), .cols_o(mon_cols_o), .valid_k_o(mon_valid_k_o), .clear_o(mon_clear_o),
  .last_k_o(mon_last_k_o), .last_tile_o(mon_last_tile_o)
 );

 npu_axi_dma dma (
  .clk_i, .rst_ni, .abort_i(abort_req), .isolation_ack_i(isolation_ack_o), .recover_i(iso_recover),
  .cmd_valid_i(dma_cmd), .cmd_write_i(dma_write), .cmd_addr_i(mon_addr_o), .cmd_bytes_i(mon_bytes_o),
  .cmd_ready_o(dma_ready), .done_valid_o(dma_done), .done_ok_o(dma_ok), .done_quiesced_o(dma_quiesced), .done_ready_i(done_ready),
  .buffer_we_o(buffer_we), .buffer_word_o(buffer_word), .buffer_data_o(buffer_data),
  .c_re_o(c_re), .c_addr_o(c_raddr), .c_data_i(c_rdata), .c_valid_i(c_valid_ram),
  .araddr_o, .awaddr_o, .arlen_o, .awlen_o, .arsize_o, .awsize_o, .arburst_o, .awburst_o, .arid_o, .awid_o,
  .arvalid_o, .awvalid_o, .wvalid_o, .wlast_o, .rready_o, .bready_o,
  .arready_i, .awready_i, .wready_i, .rvalid_i, .bvalid_i, .rlast_i, .rdata_i, .rresp_i, .bresp_i, .rid_i, .bid_i,
  .wdata_o, .wstrb_o, .protocol_fault_o(mon_protocol_fault_o), .mon_ar_owned_o(ar_owned), .mon_aw_owned_o(aw_owned),
  .mon_wlast_o(wlast_seen), .mon_final_b_o(final_b), .burst_complete_o(burst_complete)
 );

 npu_scratchpad_pingpong #(.WORDS(64), .TECH(SRAM_TECH)) a_ram (
  .clk_i, .rst_ni(engine_reset_n),
  .wr_bank_i(wr_bank_sel), .we_i(buffer_we && (mon_kind_o == 3'd0)), .waddr_i(buffer_word), .wdata_i(buffer_data),
  .rd_bank_i(rd_bank_sel), .ce_i(ram_ce), .re_i(ram_re), .raddr_i(ram_addr), .rdata_o(a_data), .rvalid_o(a_response)
 );

 npu_scratchpad_pingpong #(.WORDS(64), .TECH(SRAM_TECH)) b_ram (
  .clk_i, .rst_ni(engine_reset_n),
  .wr_bank_i(wr_bank_sel), .we_i(buffer_we && (mon_kind_o == 3'd1)), .waddr_i(buffer_word), .wdata_i(buffer_data),
  .rd_bank_i(rd_bank_sel), .ce_i(ram_ce), .re_i(ram_re), .raddr_i(ram_addr), .rdata_o(b_data), .rvalid_o(b_response)
 );

 npu_compute compute (
  .clk_i, .rst_ni(engine_reset_n), .ce_i(compute_ce_i), .start_i(comp_start), .clear_acc_i(mon_chunk_o == 32'd0),
  .rows_i(mon_rows_o), .cols_i(mon_cols_o), .k_valid_i(mon_valid_k_o), .a_data_i(a_data), .b_data_i(b_data),
  .a_valid_i(a_response), .b_valid_i(b_response), .ready_o(comp_ready), .done_o(comp_done), .done_ready_i(done_ready),
  .ram_re_o(ram_re), .ram_addr_o(ram_addr), .ram_ce_o(ram_ce), .accumulators_o(accumulators), .active_o(comp_active)
 );

 npu_collector collector (
  .clk_i, .rst_ni(engine_reset_n), .start_i(col_start), .accumulators_i(accumulators),
  .ready_o(col_ready), .done_o(col_done), .done_ready_i(done_ready),
  .we_o(col_we), .addr_o(col_addr), .data_o(col_data), .words_o(col_words)
 );

 npu_postproc postproc (
  .clk_i, .rst_ni(engine_reset_n),
  .post_en_i(r2_post_en_i), .relu_en_i(r2_relu_en_i), .mult_i(r2_mult_i), .shift_i(r2_shift_i), .tile_bias_i(r2_tile_bias_i),
  .in_valid_i(col_we), .in_addr_i(col_addr), .in_data_i(col_data),
  .out_valid_o(post_valid), .out_addr_o(post_addr), .out_data_int32_o(post_data_int32), .out_data_int8_o(post_data_int8)
 );

 npu_scratchpad #(.WORDS(32), .TECH(SRAM_TECH)) c_ram (
  .clk_i, .rst_ni(engine_reset_n),
  .we_i(post_valid), .waddr_i(post_addr), .wdata_i(post_data_int32),
  .ce_i(1'b1), .re_i(c_re), .raddr_i(c_raddr), .rdata_o(c_rdata), .rvalid_o(c_valid_ram)
 );

 npu_isolation_guard #(.BASE(ISO_BASE)) isolation (
  .clk_i, .rst_ni, .fault_i(ctrl_fault || mon_protocol_fault_o), .protocol_fault_i(mon_protocol_fault_o || external_fault_i),
  .recovery_ack_i(recovery_ack_o), .valid_i(csr_valid_i && iso_select), .write_i(csr_write_i), .addr_i(csr_addr_i),
  .wdata_i(csr_wdata_i), .wstrb_i(csr_wstrb_i), .error_o(iso_error), .rdata_o(iso_rdata),
  .ar_fire_i(arvalid_o && arready_i), .rlast_fire_i(rvalid_i && rready_o && rlast_i),
  .aw_fire_i(awvalid_o && awready_i), .b_fire_i(bvalid_i && bready_o),
  .fabric_isolated_i, .domain_reset_done_i, .old_responses_blocked_i,
  .isolate_req_o, .isolation_ack_o, .recover_req_o(iso_recover), .epoch_o(iso_epoch), .reads_o(iso_reads), .writes_o(iso_writes)
 );
endmodule
