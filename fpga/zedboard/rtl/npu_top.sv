// ZedBoard-optimized NPU Top (Ping-Pong R2 + synchronous recovery clear + optional A-broadcast):
module npu_top #(parameter logic [63:0] CSR_BASE=0,parameter logic [63:0] ISO_BASE=64'h1000,parameter integer SRAM_TECH=0,
                 parameter bit ENABLE_PINGPONG=1'b1) (
 input logic clk_i,rst_ni,external_fault_i,
 input logic csr_valid_i,csr_write_i,input logic [63:0] csr_addr_i,input logic [31:0] csr_wdata_i,input logic [3:0] csr_wstrb_i,
 output logic csr_ready_o,csr_error_o,output logic [31:0] csr_rdata_o,output logic irq_o,
 input logic [6:0] dma_addr_bits_i,input logic [191:0] ram_first_i,ram_last_i,input logic [2:0] ram_region_valid_i,
 input logic stage_ready_i,compute_ce_i,
 output wire [63:0] araddr_o,awaddr_o,output wire [7:0] arlen_o,awlen_o,
 output wire [2:0] arsize_o,awsize_o,output wire [1:0] arburst_o,awburst_o,arid_o,awid_o,
 output wire arvalid_o,awvalid_o,wvalid_o,wlast_o,rready_o,bready_o,
 input logic arready_i,awready_i,wready_i,rvalid_i,bvalid_i,rlast_i,
 input logic [63:0] rdata_i,input logic [1:0] rresp_i,bresp_i,rid_i,bid_i,
 output wire [63:0] wdata_o,output wire [7:0] wstrb_o,
 input logic fabric_isolated_i,domain_reset_done_i,old_responses_blocked_i,
 output wire isolate_req_o,isolation_ack_o,recovery_ack_o,
 output wire mon_stage_valid_o,mon_stage_accept_o,mon_owner_o,mon_fault_hold_o,
 output wire [2:0] mon_kind_o,output wire [31:0] mon_tile_o,mon_chunk_o,mon_index_o,mon_job_id_o,
 output wire [63:0] mon_addr_o,output wire [9:0] mon_bytes_o,
 output wire [3:0] mon_rows_o,mon_cols_o,output wire [6:0] mon_valid_k_o,
 output wire mon_clear_o,mon_last_k_o,mon_last_tile_o,mon_protocol_fault_o,mon_job_done_o,
 output wire [31:0] mon_status_o,mon_error_o,mon_irqstatus_o,mon_irqmask_o,mon_actioncount_o,mon_csrindex_o,mon_reject_o,
 input logic cnn_int8_i = 1'b0,
 input logic vgu_en_i = 1'b0,
 input logic vgu_relu_i = 1'b0,
 input logic [31:0][31:0] vgu_bias_i = '0,
 input logic [31:0][31:0] vgu_m0_i = '0,
 input logic [31:0][7:0]  vgu_shift_i = '0,
 input logic a_broadcast_i = 1'b0,
 input logic [1:0] dma_opt_i = 2'b00,   // ZED1 {OPT_DMA_PIPE, OPT_TRIM_K}, sampled at job start
 input logic wg_en_i = 1'b0,
 input logic [7:0] wg_w_i = 8'd0,
 input logic [7:0] wg_h_i = 8'd0,
 input logic [7:0] wg_cin_i = 8'd0,
 input logic wg_pad_i = 1'b0,
 output wire [1:0] mon_wg_sts_reason_o,
 output wire mon_wg_en_o,mon_wg_row_dma_o,
 input logic pk_en_i = 1'b0,
 input logic [7:0] pk_wout_i = 8'd0,
 input logic [7:0] pk_hout_i = 8'd0,
 input logic [1:0] pk_op_i = 2'd0,
 output wire [2:0] mon_pk_sts_reason_o,
 output wire mon_dma_pipe_o,
 output wire mon_comp_active_o,mon_job_start_o
);
 wire csr_start,soft_reset,csr_idle,csr_busy,csr_quiesce,csr_a_bcast,csr_cnn_int8,csr_vgu_en,csr_vgu_relu;
 wire [31:0][31:0] csr_vgu_bias;
 wire [31:0][30:0] csr_vgu_m0;
 wire [31:0][5:0]  csr_vgu_shift;
 wire csr_wg_en, csr_wg_pad;
 wire [7:0] csr_wg_w, csr_wg_h, csr_wg_cin, csr_wg_wout;
 wire [10:0] csr_wg_row_bytes;
 wire [1:0] ctrl_n_tile;
 wire [7:0] ctrl_m_tile;
 wire wg_stage_ready, wg_done_valid, wg_done_ok, wg_done_quiesced;
 wire wg_dma_cmd_valid, wg_dma_done_ready;
 wire [63:0] wg_dma_cmd_addr;
 wire [9:0]  wg_dma_cmd_bytes;
 wire wg_a_we;
 wire [5:0]  wg_a_word;
 wire [63:0] wg_a_data;
 wire csr_pk_en;
 wire [7:0] csr_pk_wout;
 wire [8:0] csr_pk_row_words;
 wire pk_stage_ready, pk_done_valid, pk_done_ok, pk_done_quiesced;
 wire pk_dma_cmd_valid, pk_dma_done_ready, pk_c_valid;
 wire [63:0] pk_dma_cmd_addr, pk_c_data;
 wire [9:0]  pk_dma_cmd_bytes;
 logic [1:0] dma_dest_q; // 0=legacy_A, 1=B, 2=WG_row, 3=C_write
 wire [31:0] m,n,k,action_count,csr_index;wire [63:0] a,b,c;
 wire [31:0] error_code;wire stage_advance,job_done,job_error,ctrl_fault,reset_ack;
 wire dma_cmd,dma_write,dma_ready,dma_done,dma_ok,dma_quiesced,done_ready,abort_req;
 wire comp_start,comp_ready,comp_done,comp_active,col_start,col_ready,col_done;
 wire buffer_we;wire [5:0] buffer_word;wire [63:0] buffer_data;
 wire c_re,c_valid_ram;wire [4:0] c_raddr;wire [63:0] c_rdata;
 wire ram_ce,ram_re;wire [5:0] ram_addr;wire [63:0] a_data,b_data;wire a_response,b_response;
 wire [2047:0] accumulators;wire col_we;wire [4:0] col_addr;wire [63:0] col_data;wire [5:0] col_words;
 wire ar_owned,aw_owned,wlast_seen,final_b,burst_complete;
 wire wr_bank,rd_bank,bg_busy,bg_advance;
 localparam integer AB_WORDS=ENABLE_PINGPONG?128:64;
 localparam integer AB_AW=$clog2(AB_WORDS);
 wire iso_error,iso_recover;wire [31:0] iso_rdata,iso_epoch,iso_reads,iso_writes;
 wire npu_error;wire [31:0] npu_rdata;
 wire iso_select = (csr_addr_i[63:12] == ISO_BASE[63:12]) && (csr_addr_i[11:8] == 4'h0);
 logic [1:0] a_valid_q,b_valid_q;logic c_valid_q;logic [31:0] computed_q;
 wire start_bank=ENABLE_PINGPONG && mon_chunk_o[0];
 logic [1:0] dma_opt_q;
 assign mon_dma_pipe_o=dma_opt_q[1];

 assign csr_ready_o=1'b1;
 assign csr_error_o=iso_select?iso_error:npu_error;
 assign csr_rdata_o=iso_select?iso_rdata:npu_rdata;
 assign mon_actioncount_o=action_count;assign mon_csrindex_o=csr_index;
 assign mon_job_done_o=job_done;
 assign mon_comp_active_o=comp_active;
 assign mon_job_start_o=csr_start;
 assign mon_wg_en_o=csr_wg_en;
 assign mon_wg_row_dma_o=(dma_dest_q==2'd2) && (arvalid_o || ar_owned);

 wire wg_read_a_sel     = csr_wg_en && (mon_kind_o == 3'd0);
 wire pk_write_c_sel    = csr_pk_en && (mon_kind_o == 3'd4);   // PK jobs: npu_pool_pack owns WRITE_C
 wire ctrl_dma_ready    = wg_read_a_sel ? wg_stage_ready    : pk_write_c_sel ? pk_stage_ready   : dma_ready;
 wire ctrl_dma_done     = wg_read_a_sel ? wg_done_valid     : pk_write_c_sel ? pk_done_valid    : dma_done;
 wire ctrl_dma_ok       = wg_read_a_sel ? wg_done_ok        : pk_write_c_sel ? pk_done_ok       : dma_ok;
 wire ctrl_dma_quiesced = wg_read_a_sel ? wg_done_quiesced  : pk_write_c_sel ? pk_done_quiesced : dma_quiesced;
 wire wg_stage_valid    = wg_read_a_sel && dma_cmd;
 wire dma_cmd_valid_in  = wg_read_a_sel ? wg_dma_cmd_valid  : pk_write_c_sel ? pk_dma_cmd_valid : dma_cmd;
 wire dma_cmd_write_in  = wg_read_a_sel ? 1'b0              : dma_write;
 wire [63:0] dma_cmd_addr_in  = wg_read_a_sel ? wg_dma_cmd_addr  : pk_write_c_sel ? pk_dma_cmd_addr  : mon_addr_o;
 wire [9:0]  dma_cmd_bytes_in = wg_read_a_sel ? wg_dma_cmd_bytes : pk_write_c_sel ? pk_dma_cmd_bytes : mon_bytes_o;
 wire dma_done_ready_in = wg_read_a_sel ? wg_dma_done_ready : pk_write_c_sel ? pk_dma_done_ready : done_ready;
 wire a_ram_we          = csr_wg_en ? wg_a_we : (buffer_we && (dma_dest_q == 2'd0));
 wire [AB_AW-1:0] a_ram_waddr = csr_wg_en ? AB_AW'({wr_bank, wg_a_word}) : AB_AW'({wr_bank, buffer_word});
 wire [63:0] a_ram_wdata = csr_wg_en ? wg_a_data : buffer_data;
 wire b_ram_we          = buffer_we && (dma_dest_q == 2'd1);
 wire wg_dma_beat_valid = buffer_we && (dma_dest_q == 2'd2);

 npu_csr #(.BASE(CSR_BASE)) csr (
  .clk_i,.rst_ni,.isolate_i(isolate_req_o),.valid_i(csr_valid_i && !iso_select),.write_i(csr_write_i),.addr_i(csr_addr_i),
  .wdata_i(csr_wdata_i),.wstrb_i(csr_wstrb_i),.ready_o(),.error_o(npu_error),.rdata_o(npu_rdata),
  .dma_addr_bits_i,.ram_first_i,.ram_last_i,.ram_region_valid_i,
  .start_o(csr_start),.soft_reset_o(soft_reset),.idle_o(csr_idle),.busy_o(csr_busy),.quiesce_o(csr_quiesce),.fault_hold_o(mon_fault_hold_o),.irq_o,
  .m_o(m),.n_o(n),.k_o(k),.job_id_o(mon_job_id_o),.action_count_o(action_count),.action_index_o(csr_index),.a_o(a),.b_o(b),.c_o(c),
  .stage_advance_i(stage_advance),.job_done_i(job_done),.job_error_i(job_error),.fault_i(ctrl_fault || mon_protocol_fault_o),
  .reset_ack_i(reset_ack),.recovery_ack_i(recovery_ack_o),.engine_error_i(error_code),
  .monitor_status_o(mon_status_o),.monitor_error_o(mon_error_o),.monitor_pending_o(mon_irqstatus_o),
  .monitor_mask_o(mon_irqmask_o),.monitor_reject_o(mon_reject_o),
  .a_broadcast_i(a_broadcast_i),.a_broadcast_o(csr_a_bcast),.cnn_int8_i,.cnn_int8_o(csr_cnn_int8),
  .vgu_en_i,.vgu_relu_i,.vgu_bias_i,.vgu_m0_i,.vgu_shift_i,
  .vgu_en_o(csr_vgu_en),.vgu_relu_o(csr_vgu_relu),.vgu_bias_o(csr_vgu_bias),.vgu_m0_o(csr_vgu_m0),.vgu_shift_o(csr_vgu_shift),
  .wg_en_i,.wg_w_i,.wg_h_i,.wg_cin_i,.wg_pad_i,
  .wg_en_o(csr_wg_en),.wg_w_o(csr_wg_w),.wg_h_o(csr_wg_h),.wg_cin_o(csr_wg_cin),.wg_wout_o(csr_wg_wout),
  .wg_pad_o(csr_wg_pad),.wg_row_bytes_o(csr_wg_row_bytes),.wg_sts_reason_o(mon_wg_sts_reason_o),
  .pk_en_i,.pk_wout_i,.pk_hout_i,.pk_op_i,
  .pk_en_o(csr_pk_en),.pk_wout_o(csr_pk_wout),.pk_row_words_o(csr_pk_row_words),.pk_sts_reason_o(mon_pk_sts_reason_o));

 npu_controller #(.ENABLE_PINGPONG(ENABLE_PINGPONG)) controller (
  .clk_i,.rst_ni,.external_fault_i,.start_i(csr_start),.soft_reset_i(soft_reset || isolate_req_o),.stage_ready_i,
  .isolation_ack_i(isolation_ack_o),.recover_i(iso_recover),.a_broadcast_i(csr_a_bcast),.trim_k_i(dma_opt_q[0]),.cnn_int8_i(csr_cnn_int8 || csr_vgu_en),
  .m_i(m),.n_i(n),.k_i(k),.a_i(a),.b_i(b),.c_i(c),
  .dma_ready_i(ctrl_dma_ready),.compute_ready_i(comp_ready),.collect_ready_i(col_ready),
  .dma_done_i(ctrl_dma_done),.dma_ok_i(ctrl_dma_ok),.dma_quiesced_i(ctrl_dma_quiesced),.compute_done_i(comp_done),.collect_done_i(col_done),
  .dma_cmd_valid_o(dma_cmd),.dma_write_o(dma_write),.compute_start_o(comp_start),.collect_start_o(col_start),
  .done_ready_o(done_ready),.abort_o(abort_req),.stage_valid_o(mon_stage_valid_o),.stage_accept_o(mon_stage_accept_o),
  .owner_o(mon_owner_o),.hold_o(),.stage_advance_o(stage_advance),.job_done_o(job_done),.job_error_o(job_error),
  .fault_o(ctrl_fault),.reset_ack_o(reset_ack),.recovery_ack_o,.error_code_o(error_code),.index_o(mon_index_o),
  .tile_o(mon_tile_o),.chunk_o(mon_chunk_o),.kind_o(mon_kind_o),.address_o(mon_addr_o),.bytes_o(mon_bytes_o),
  .rows_o(mon_rows_o),.cols_o(mon_cols_o),.valid_k_o(mon_valid_k_o),.clear_o(mon_clear_o),.last_k_o(mon_last_k_o),.last_tile_o(mon_last_tile_o),
  .n_tile_o(ctrl_n_tile),.m_tile_o(ctrl_m_tile),.wr_bank_o(wr_bank),.rd_bank_o(rd_bank),.bg_busy_o(bg_busy),.bg_advance_o(bg_advance));

 npu_window_gen u_window_gen (
  .clk_i,.rst_ni,.job_start_i(csr_start),.sync_clear_i(recovery_ack_o || reset_ack),.abort_i(abort_req),
  .wg_en_i(csr_wg_en),.wg_w_i(csr_wg_w),.wg_h_i(csr_wg_h),.wg_cin_i(csr_wg_cin),.wg_pad_i(csr_wg_pad),
  .wg_wout_i(csr_wg_wout),.wg_row_bytes_i(csr_wg_row_bytes),.a_base_i(a),
  .stage_valid_i(wg_stage_valid),.mt_i(ctrl_m_tile),.q_i(mon_chunk_o[5:0]),.rows_i(mon_rows_o),.valid_k_i(mon_valid_k_o),
  .stage_ready_o(wg_stage_ready),.done_valid_o(wg_done_valid),.done_ok_o(wg_done_ok),.done_quiesced_o(wg_done_quiesced),
  .done_ready_i(done_ready),
  .dma_cmd_valid_o(wg_dma_cmd_valid),.dma_cmd_addr_o(wg_dma_cmd_addr),.dma_cmd_bytes_o(wg_dma_cmd_bytes),
  .dma_cmd_ready_i(dma_ready),.dma_done_valid_i(dma_done),.dma_done_ok_i(dma_ok),.dma_done_quiesced_i(dma_quiesced),
  .dma_done_ready_o(wg_dma_done_ready),.dma_beat_valid_i(wg_dma_beat_valid),.dma_beat_data_i(buffer_data),
  .a_we_o(wg_a_we),.a_word_o(wg_a_word),.a_data_o(wg_a_data));

 npu_axi_dma dma (
  .clk_i,.rst_ni,.abort_i(abort_req),.isolation_ack_i(isolation_ack_o),.recover_i(iso_recover),.pipe_i(dma_opt_q[1]),
  .cmd_valid_i(dma_cmd_valid_in),.cmd_write_i(dma_cmd_write_in),.cmd_addr_i(dma_cmd_addr_in),.cmd_bytes_i(dma_cmd_bytes_in),
  .cmd_ready_o(dma_ready),.done_valid_o(dma_done),.done_ok_o(dma_ok),.done_quiesced_o(dma_quiesced),.done_ready_i(dma_done_ready_in),
  .buffer_we_o(buffer_we),.buffer_word_o(buffer_word),.buffer_data_o(buffer_data),
  .c_re_o(c_re),.c_addr_o(c_raddr),.c_data_i(csr_pk_en ? pk_c_data : c_rdata),.c_valid_i(csr_pk_en ? pk_c_valid : c_valid_ram),
  .araddr_o,.awaddr_o,.arlen_o,.awlen_o,.arsize_o,.awsize_o,.arburst_o,.awburst_o,.arid_o,.awid_o,
  .arvalid_o,.awvalid_o,.wvalid_o,.wlast_o,.rready_o,.bready_o,
  .arready_i,.awready_i,.wready_i,.rvalid_i,.bvalid_i,.rlast_i,.rdata_i,.rresp_i,.bresp_i,.rid_i,.bid_i,
  .wdata_o,.wstrb_o,.protocol_fault_o(mon_protocol_fault_o),.mon_ar_owned_o(ar_owned),.mon_aw_owned_o(aw_owned),
  .mon_wlast_o(wlast_seen),.mon_final_b_o(final_b),.burst_complete_o(burst_complete));

 npu_scratchpad #(.WORDS(AB_WORDS),.TECH(SRAM_TECH)) a_ram(.clk_i,.rst_ni,.sync_clear_i(recovery_ack_o),.we_i(a_ram_we),
   .waddr_i(a_ram_waddr),.wdata_i(a_ram_wdata),
   .ce_i(ram_ce),.re_i(ram_re),.raddr_i(AB_AW'({rd_bank,ram_addr})),.rdata_o(a_data),.rvalid_o(a_response));

 npu_scratchpad #(.WORDS(AB_WORDS),.TECH(SRAM_TECH)) b_ram(.clk_i,.rst_ni,.sync_clear_i(recovery_ack_o),.we_i(b_ram_we),
   .waddr_i(AB_AW'({wr_bank,buffer_word})),.wdata_i(buffer_data),
   .ce_i(ram_ce),.re_i(ram_re),.raddr_i(AB_AW'({rd_bank,ram_addr})),.rdata_o(b_data),.rvalid_o(b_response));

 npu_scratchpad #(.WORDS(32),.TECH(SRAM_TECH)) c_ram(.clk_i,.rst_ni,.sync_clear_i(recovery_ack_o),.we_i(col_we && !csr_pk_en),.waddr_i(col_addr),.wdata_i(col_data),
   .ce_i(1'b1),.re_i(c_re),.raddr_i(c_raddr),.rdata_o(c_rdata),.rvalid_o(c_valid_ram));

 npu_pool_pack #(.SRAM_TECH(SRAM_TECH)) u_pool_pack (
  .clk_i,.rst_ni,.job_start_i(csr_start),.sync_clear_i(recovery_ack_o || reset_ack),.abort_i(abort_req),
  .pk_en_i(csr_pk_en),.wp_i(csr_pk_wout[7:1]),.nt_i(n[5:3]),.row_words_i(csr_pk_row_words),.c_base_i(c),
  .row_we_i(col_we),.row_i(col_addr[2:0]),.rows_i(mon_rows_o),.n_tile_i(ctrl_n_tile),.row_data_i(col_data),
  .stage_valid_i(pk_write_c_sel && dma_cmd),.stage_ready_o(pk_stage_ready),
  .done_valid_o(pk_done_valid),.done_ok_o(pk_done_ok),.done_quiesced_o(pk_done_quiesced),
  .done_ready_i(pk_write_c_sel && done_ready),
  .dma_cmd_valid_o(pk_dma_cmd_valid),.dma_cmd_addr_o(pk_dma_cmd_addr),.dma_cmd_bytes_o(pk_dma_cmd_bytes),
  .dma_cmd_ready_i(dma_ready),.dma_done_valid_i(dma_done),.dma_done_ok_i(dma_ok),.dma_done_quiesced_i(dma_quiesced),
  .dma_done_ready_o(pk_dma_done_ready),.c_re_i(c_re),.c_data_o(pk_c_data),.c_valid_o(pk_c_valid));

 npu_compute compute(.clk_i,.rst_ni,.sync_clear_i(recovery_ack_o),.ce_i(compute_ce_i),.start_i(comp_start),.clear_acc_i(mon_chunk_o==0),
   .rows_i(mon_rows_o),.cols_i(mon_cols_o),.k_valid_i(mon_valid_k_o),.a_data_i(a_data),.b_data_i(b_data),
   .a_valid_i(a_response),.b_valid_i(b_response),.ready_o(comp_ready),.done_o(comp_done),.done_ready_i(done_ready),
   .ram_re_o(ram_re),.ram_addr_o(ram_addr),.ram_ce_o(ram_ce),.accumulators_o(accumulators),.active_o(comp_active));

 npu_collector collector(.clk_i,.rst_ni,.sync_clear_i(recovery_ack_o || reset_ack),.start_i(col_start),
   .cnn_int8_i(csr_cnn_int8),.vgu_en_i(csr_vgu_en),.vgu_relu_i(csr_vgu_relu),
   .rows_i(mon_rows_o),.cols_i(mon_cols_o),.n_tile_i(ctrl_n_tile),
   .vgu_bias_i(csr_vgu_bias),.vgu_m0_i(csr_vgu_m0),.vgu_shift_i(csr_vgu_shift),
   .accumulators_i(accumulators),.ready_o(col_ready),.done_o(col_done),
   .done_ready_i(done_ready),.we_o(col_we),.addr_o(col_addr),.data_o(col_data),.words_o(col_words));

 npu_isolation_guard #(.BASE(ISO_BASE)) isolation (
   .clk_i,.rst_ni,.fault_i(ctrl_fault || mon_protocol_fault_o),.protocol_fault_i(mon_protocol_fault_o || external_fault_i),.recovery_ack_i(recovery_ack_o),
   .valid_i(csr_valid_i && iso_select),.write_i(csr_write_i),.addr_i(csr_addr_i),.wdata_i(csr_wdata_i),.wstrb_i(csr_wstrb_i),
   .error_o(iso_error),.rdata_o(iso_rdata),.ar_fire_i(arvalid_o && arready_i),.rlast_fire_i(rvalid_i && rready_o && rlast_i),
   .aw_fire_i(awvalid_o && awready_i),.b_fire_i(bvalid_i && bready_o),.fabric_isolated_i,.domain_reset_done_i,.old_responses_blocked_i,
   .isolate_req_o,.isolation_ack_o,.recover_req_o(iso_recover),.epoch_o(iso_epoch),.reads_o(iso_reads),.writes_o(iso_writes));

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin a_valid_q<=0;b_valid_q<=0;c_valid_q<=0;computed_q<=0;dma_opt_q<=2'b00;dma_dest_q<=2'd0;end
  else begin
   if(csr_start) dma_opt_q<=dma_opt_i;
   else if(recovery_ack_o) dma_opt_q<=2'b00;
   if(dma_cmd_valid_in && dma_ready) begin
    dma_dest_q <= wg_read_a_sel ? 2'd2 :
                  (mon_kind_o==3'd0) ? 2'd0 :
                  (mon_kind_o==3'd1) ? 2'd1 : 2'd3;
   end
   if(mon_stage_accept_o && mon_kind_o==0) begin a_valid_q[wr_bank]<=0;b_valid_q[wr_bank]<=0;if(mon_chunk_o==0) begin c_valid_q<=0;computed_q<=0;end end
   if(done_ready && ctrl_dma_done && ctrl_dma_ok && ctrl_dma_quiesced && !abort_req) begin
    if(mon_kind_o==0) a_valid_q[wr_bank]<=1;if(mon_kind_o==1) b_valid_q[wr_bank]<=1;
   end
   if(done_ready && comp_done) begin a_valid_q[rd_bank]<=0;b_valid_q[rd_bank]<=0;computed_q<=computed_q+1;end
   if(done_ready && col_done && !abort_req) c_valid_q<=1;
   if(csr_start || reset_ack || recovery_ack_o) begin a_valid_q<=0;b_valid_q<=0;c_valid_q<=0;computed_q<=0;dma_dest_q<=2'd0;end
  end
 end
`ifndef SYNTHESIS
 npu_assertions assertions (
  .clk_i,.rst_ni,.stage_valid_i(mon_stage_valid_o),.stage_ready_i(mon_stage_accept_o),.owner_i(mon_owner_o),
  .payload_i({mon_kind_o,mon_tile_o,mon_chunk_o,mon_addr_o,mon_bytes_o,mon_rows_o,mon_cols_o,mon_valid_k_o,mon_clear_o,mon_last_k_o}),
  .completion_i((stage_advance && !bg_advance) || job_error || ctrl_fault || reset_ack),.abort_i(abort_req),.isolation_ack_i(isolation_ack_o),
  .recover_i(iso_recover),.recovery_ack_i(recovery_ack_o),.isolate_req_i(isolate_req_o),
  .arvalid_i(arvalid_o),.arready_i(arready_i),.ar_payload_i({araddr_o,arlen_o,arsize_o,arburst_o,arid_o}),
  .awvalid_i(awvalid_o),.awready_i(awready_i),.aw_payload_i({awaddr_o,awlen_o,awsize_o,awburst_o,awid_o}),
  .wvalid_i(wvalid_o),.wready_i(wready_i),.w_payload_i({wdata_o,wstrb_o,wlast_o}),
  .dma_done_i(dma_done),.dma_ok_i(dma_ok),.dma_quiesced_i(dma_quiesced),.protocol_fault_i(mon_protocol_fault_o),
  .job_start_i(csr_start),.job_done_i(job_done),.final_b_i(final_b && mon_last_tile_o),
  .compute_active_i(comp_active),.ce_i(compute_ce_i),.acc_i(accumulators),.comp_start_i(comp_start),
  .a_valid_i(a_valid_q[start_bank]),.b_valid_i(b_valid_q[start_bank]),.col_start_i(col_start),.chunks_done_i(computed_q),.chunks_i((k+63)>>6),
  .store_start_i(mon_stage_accept_o && mon_kind_o==4),.c_valid_i(c_valid_q),.col_words_i(col_words),
  .fault_hold_i(mon_fault_hold_o),.snapshot_i({m,n,k,a,b,c}),.count_i(action_count),.index_i(csr_index),
  .irq_i(irq_o),.pending_irq_i(mon_irqstatus_o),.irq_mask_i(mon_irqmask_o),
  .status_read_i(csr_valid_i && !csr_write_i && csr_addr_i==CSR_BASE+8 && !csr_error_o),
  .status_word_i(mon_status_o),.mmio_rdata_i(csr_rdata_o),.reset_ack_i(reset_ack),
  .fabric_isolated_i,.old_responses_blocked_i,.domain_reset_done_i);
 SVA_13_bank_exclusive: assert property (@(posedge clk_i) disable iff(!rst_ni)
  (a_ram_we || b_ram_we) && comp_active |-> ENABLE_PINGPONG && wr_bank!=rd_bank);
 SVA_13_background_owner: assert property (@(posedge clk_i) disable iff(!rst_ni) bg_busy |-> mon_owner_o && (comp_active || comp_done));
 cover property (@(posedge clk_i) rst_ni && (a_ram_we || b_ram_we) && comp_active);
`endif
endmodule
