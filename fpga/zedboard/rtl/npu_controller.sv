// ZedBoard-optimized Stage Controller (Ping-Pong R2 + Multiplier-Free Incremental Addressing):
// - Eliminates all 7 cascaded 64x32 DSP48E1 multipliers and 32-bit combinational subtractors:
//   stage addresses (a_cur_q, b_cur_q, c_cur_q) and valid tile/chunk dimensions (rows_q, cols_q,
//   valid_k_q, last_k_q, last_tile_q) are maintained incrementally in registers.
// - Optional trim_k_i (ZED1 OPT_TRIM_K): A/B stage reads carry only the valid_k words the compute
//   engine consumes (issued_q < k_q), e.g. 72 B instead of 512 B for a K=9 convolution chunk.
// - Supports optional a_broadcast_i (0 = strict ABI 1.0 layout; 1 = reuse packed row-strip A across
//   N-tiles without CPU memory duplication).
module npu_controller #(parameter bit ENABLE_PINGPONG=1'b1) (
 input logic clk_i,rst_ni,start_i,soft_reset_i,stage_ready_i,isolation_ack_i,recover_i,external_fault_i,
 input logic a_broadcast_i, cnn_int8_i,
 input logic trim_k_i,  // ZED1 OPT_TRIM_K: READ_A/READ_B fetch valid_k*8 bytes instead of 512
 input logic [31:0] m_i,n_i,k_i,input logic [63:0] a_i,b_i,c_i,
 input logic dma_ready_i,compute_ready_i,collect_ready_i,
 input logic dma_done_i,dma_ok_i,dma_quiesced_i,compute_done_i,collect_done_i,
 output logic dma_cmd_valid_o,dma_write_o,compute_start_o,collect_start_o,
 output logic done_ready_o,abort_o,stage_valid_o,stage_accept_o,owner_o,hold_o,
 output logic stage_advance_o,job_done_o,job_error_o,fault_o,reset_ack_o,recovery_ack_o,
 output logic [31:0] error_code_o,index_o,tile_o,chunk_o,
 output logic [2:0] kind_o,output logic [63:0] address_o,output logic [9:0] bytes_o,
 output logic [3:0] rows_o,cols_o,output logic [6:0] valid_k_o,
 output logic clear_o,last_k_o,last_tile_o,
 output logic [1:0] n_tile_o,
 output logic [7:0] m_tile_o,
 output logic wr_bank_o,rd_bank_o,bg_busy_o,bg_advance_o
);
 localparam logic [2:0] IDLE=3'd0,OFFER=3'd1,OWNED=3'd2,HOLD=3'd3,DRAIN=3'd4;
 logic [2:0] state_q;
 logic abort_q,drain_abort_q,rd_bank_q,bg_busy_q,bg_pending_q,started_q;
 logic [12:0] m_tile_q,n_tile_q,mt_q,nt_q,q_q;
 logic [12:0] m_rem_q,n_rem_q,n_full_q,k_rem_q,k_full_q;
 logic [3:0]  rows_q,cols_q,first_cols_q;
 logic [6:0]  valid_k_q,first_vk_q;
 logic        last_k_q,last_tile_q;
 logic [63:0] a_cur_q,b_cur_q,c_cur_q,a_row_base_q;

 logic engine_ready,completion,ok,quiesced,fg_advance,retire_now,drain_retire,can_overlap,bg_launch,bg_event;

 wire [12:0] mt_init_w = 13'((m_i + 32'd7) >> 3);
 wire [12:0] nt_init_w = 13'((n_i + 32'd7) >> 3);
 wire [12:0] q_init_w  = 13'((k_i + 32'd63) >> 6);
 wire [3:0]  r0_init_w = (m_i < 32'd8)  ? 4'(m_i) : 4'd8;
 wire [3:0]  c0_init_w = (n_i < 32'd8)  ? 4'(n_i) : 4'd8;
 wire [6:0]  k0_init_w = (k_i < 32'd64) ? 7'(k_i) : 7'd64;

 wire [12:0] k_rem_next_w = k_rem_q - 13'd64;
 wire [12:0] n_rem_next_w = n_rem_q - 13'd8;
 wire [12:0] m_rem_next_w = m_rem_q - 13'd8;

 assign address_o = !started_q ? (kind_o==3'd0 ? a_i : 64'd0) :
                    (kind_o==3'd0 ? a_cur_q : kind_o==3'd1 ? b_cur_q : kind_o==3'd4 ? c_cur_q : 64'd0);
 assign bytes_o   = kind_o<3'd2 ? (trim_k_i ? {valid_k_q,3'b000} : 10'd512) : kind_o==3'd2 ? 10'd0 : (cnn_int8_i ? 10'd64 : 10'd256);
 assign rows_o    = rows_q;
 assign cols_o    = cols_q;
 assign valid_k_o = (kind_o < 3'd3) ? valid_k_q : 7'd0;
 assign clear_o   = (kind_o==3'd0) && (chunk_o==32'd0);
 assign last_k_o  = (kind_o < 3'd3) && last_k_q;
 assign last_tile_o = last_tile_q;
 assign n_tile_o  = n_tile_q[1:0];
 assign m_tile_o  = m_tile_q[7:0];

 assign wr_bank_o = ENABLE_PINGPONG && chunk_o[0];
 assign rd_bank_o = ENABLE_PINGPONG && rd_bank_q;
 assign bg_busy_o = bg_busy_q;
 assign can_overlap = ENABLE_PINGPONG && !last_k_q && !abort_o;
 assign engine_ready = (kind_o<3'd2 || kind_o==3'd4) ? dma_ready_i :
                       (kind_o==3'd2) ? (compute_ready_i && !bg_busy_q) : (collect_ready_i && !bg_busy_q);
 assign stage_valid_o  = (state_q==OFFER);
 assign stage_accept_o = stage_valid_o && stage_ready_i && engine_ready;
 assign dma_cmd_valid_o = stage_valid_o && stage_ready_i && (kind_o<3'd2 || kind_o==3'd4);
 assign dma_write_o     = (kind_o==3'd4);
 assign compute_start_o = stage_accept_o && (kind_o==3'd2);
 assign collect_start_o = stage_accept_o && (kind_o==3'd3);
 assign owner_o = (state_q==OWNED) || (state_q==HOLD) || (state_q==DRAIN) || bg_busy_q || bg_pending_q;
 assign hold_o  = (state_q==HOLD);
 assign bg_launch = compute_start_o && can_overlap;
 assign completion = (state_q==OWNED) && !external_fault_i &&
                     ((kind_o<3'd2 || kind_o==3'd4) ? dma_done_i : (kind_o==3'd2) ? compute_done_i : collect_done_i);
 assign ok       = (kind_o<3'd2 || kind_o==3'd4) ? dma_ok_i : 1'b1;
 assign quiesced = (kind_o<3'd2 || kind_o==3'd4) ? dma_quiesced_i : 1'b1;
 assign done_ready_o = (state_q==OWNED) || bg_busy_q;
 assign abort_o  = abort_q || soft_reset_i;
 assign fault_o  = external_fault_i || (completion && !quiesced);
 assign fg_advance = completion && quiesced && !abort_o && ok;
 assign bg_event = ((bg_busy_q && compute_done_i) || bg_pending_q) && !abort_o && !external_fault_i &&
                   (state_q!=DRAIN) && (state_q!=HOLD);
 assign bg_advance_o = bg_event && !fg_advance;
 assign stage_advance_o = fg_advance || bg_advance_o;
 assign job_done_o = fg_advance && (kind_o==3'd4) && last_tile_q;
 assign retire_now = completion && quiesced && (abort_o || !ok) && !bg_busy_q;
 assign drain_retire = (state_q==DRAIN) && !bg_busy_q && !external_fault_i;
 assign reset_ack_o = (retire_now && abort_o) || (drain_retire && (drain_abort_q || abort_o));
 assign job_error_o = (retire_now && !abort_o) || (drain_retire && !(drain_abort_q || abort_o));
 assign recovery_ack_o = isolation_ack_i && recover_i;
 assign error_code_o = (kind_o<3'd2) ? 32'd5 : (kind_o==3'd2) ? 32'd7 : (kind_o==3'd3) ? 32'd8 : 32'd6;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   state_q<=IDLE;abort_q<=0;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;started_q<=0;
   index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
   mt_q<=0;nt_q<=0;q_q<=0;m_rem_q<=0;n_rem_q<=0;n_full_q<=0;k_rem_q<=0;k_full_q<=0;
   rows_q<=0;cols_q<=0;first_cols_q<=0;valid_k_q<=0;first_vk_q<=0;last_k_q<=0;last_tile_q<=0;
   a_cur_q<=0;b_cur_q<=0;c_cur_q<=0;a_row_base_q<=0;
  end else begin
   if(soft_reset_i) abort_q<=1;
   bg_pending_q <= bg_event && fg_advance;

   if(start_i && state_q==IDLE) begin
    state_q<=OFFER;abort_q<=soft_reset_i;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;started_q<=1;
    index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
    mt_q<=mt_init_w;nt_q<=nt_init_w;q_q<=q_init_w;
    m_rem_q<=13'(m_i);n_rem_q<=13'(n_i);n_full_q<=13'(n_i);
    k_rem_q<=13'(k_i);k_full_q<=13'(k_i);
    rows_q<=r0_init_w;cols_q<=c0_init_w;first_cols_q<=c0_init_w;
    valid_k_q<=k0_init_w;first_vk_q<=k0_init_w;
    last_k_q <= (q_init_w == 13'd1);
    last_tile_q <= (mt_init_w == 13'd1) && (nt_init_w == 13'd1);
    a_cur_q<=a_i;b_cur_q<=b_i;c_cur_q<=c_i;a_row_base_q<=a_i;
   end

   if(bg_busy_q && compute_done_i) bg_busy_q<=0;
   if(compute_start_o) rd_bank_q<=chunk_o[0];

   if(bg_launch) begin
    // Background COMPUTE(chunk) runs while foreground advances to READ_A(chunk+1).
    bg_busy_q<=1;index_o<=index_o+32'd1;chunk_o<=chunk_o+32'd1;kind_o<=3'd0;state_q<=OFFER;
    a_cur_q<=a_cur_q+64'd512;b_cur_q<=b_cur_q+64'd512;
    k_rem_q<=k_rem_next_w;
    valid_k_q <= (k_rem_next_w < 13'd64) ? 7'(k_rem_next_w) : 7'd64;
    last_k_q  <= (13'(chunk_o[12:0]) + 13'd2 == q_q);
   end else if(stage_accept_o) state_q<=OWNED;

   if(completion) begin
    if(!quiesced) state_q<=HOLD;
    else if(abort_o || !ok) begin
     if(bg_busy_q) begin state_q<=DRAIN;drain_abort_q<=abort_o;end
     else begin state_q<=IDLE;abort_q<=0;end
    end else begin
     index_o<=index_o+32'd1;
     if(kind_o==3'd0) begin kind_o<=3'd1;state_q<=OFFER;end
     else if(kind_o==3'd1) begin kind_o<=3'd2;state_q<=OFFER;end
     else if(kind_o==3'd2) begin
      if(!last_k_q) begin
       chunk_o<=chunk_o+32'd1;kind_o<=3'd0;
       a_cur_q<=a_cur_q+64'd512;b_cur_q<=b_cur_q+64'd512;
       k_rem_q<=k_rem_next_w;
       valid_k_q <= (k_rem_next_w < 13'd64) ? 7'(k_rem_next_w) : 7'd64;
       last_k_q  <= (13'(chunk_o[12:0]) + 13'd2 == q_q);
      end else begin
       kind_o<=3'd3;chunk_o<=32'd0;
      end
      state_q<=OFFER;
     end else if(kind_o==3'd3) begin
      kind_o<=3'd4;chunk_o<=32'd0;state_q<=OFFER;
     end else if(last_tile_q) begin
      state_q<=IDLE;
     end else begin
      tile_o<=tile_o+32'd1;chunk_o<=32'd0;kind_o<=3'd0;state_q<=OFFER;
      b_cur_q<=b_cur_q+64'd512;
      c_cur_q<=c_cur_q+(cnn_int8_i ? 64'd64 : 64'd256);
      k_rem_q<=k_full_q;
      valid_k_q<=first_vk_q;
      last_k_q<=(q_q == 13'd1);
      if(n_tile_q + 13'd1 < nt_q) begin
       n_tile_q<=n_tile_q+13'd1;
       n_rem_q<=n_rem_next_w;
       cols_q <= (n_rem_next_w < 13'd8) ? 4'(n_rem_next_w) : 4'd8;
       a_cur_q <= a_broadcast_i ? a_row_base_q : (a_cur_q + 64'd512);
       last_tile_q <= (m_tile_q + 13'd1 == mt_q) && (n_tile_q + 13'd2 == nt_q);
      end else begin
       n_tile_q<=13'd0;
       m_tile_q<=m_tile_q+13'd1;
       n_rem_q<=n_full_q;
       cols_q<=first_cols_q;
       m_rem_q<=m_rem_next_w;
       rows_q <= (m_rem_next_w < 13'd8) ? 4'(m_rem_next_w) : 4'd8;
       a_cur_q <= a_cur_q + 64'd512;
       a_row_base_q <= a_cur_q + 64'd512;
       last_tile_q <= (m_tile_q + 13'd2 == mt_q) && (nt_q == 13'd1);
      end
     end
    end
   end

   if(drain_retire) begin state_q<=IDLE;abort_q<=0;drain_abort_q<=0;end
   if(external_fault_i && state_q!=IDLE) state_q<=HOLD;
   if(recovery_ack_o) begin
    state_q<=IDLE;abort_q<=0;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;started_q<=0;
    index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
    mt_q<=0;nt_q<=0;q_q<=0;m_rem_q<=0;n_rem_q<=0;n_full_q<=0;k_rem_q<=0;k_full_q<=0;
    rows_q<=0;cols_q<=0;first_cols_q<=0;valid_k_q<=0;first_vk_q<=0;last_k_q<=0;last_tile_q<=0;
    a_cur_q<=0;b_cur_q<=0;c_cur_q<=0;a_row_base_q<=0;
   end
  end
 end
`ifndef SYNTHESIS
 PP_bank_hazard: assert property (@(posedge clk_i) disable iff(!rst_ni)
  bg_busy_q && dma_cmd_valid_o && !dma_write_o |-> wr_bank_o!=rd_bank_o);
 PP_rd_bank_stable: assert property (@(posedge clk_i) disable iff(!rst_ni)
  bg_busy_q && !compute_done_i && !recovery_ack_o |=> $stable(rd_bank_o));
 PP_done_clean: assert property (@(posedge clk_i) disable iff(!rst_ni)
  job_done_o |-> !bg_busy_q && !bg_pending_q);
 PP_bg_owner: assert property (@(posedge clk_i) disable iff(!rst_ni) bg_advance_o |-> owner_o);
 PP_disabled: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !ENABLE_PINGPONG |-> !bg_busy_q && !bg_pending_q && !wr_bank_o && !rd_bank_o && state_q!=DRAIN);
`endif
endmodule
