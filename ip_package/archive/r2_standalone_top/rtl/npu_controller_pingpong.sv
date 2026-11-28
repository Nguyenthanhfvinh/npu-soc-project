// Direction 2: Overlapped Stage Controller supporting Ping-Pong Double Buffering (ENABLE_PINGPONG=1).
// When ENABLE_PINGPONG=1 and chunks q > 1, after Bank 0 is loaded with chunk 0 (READ_A + READ_B),
// COMPUTE(chunk k_t) runs in parallel with DMA prefetch of READ_A(k_t+1) + READ_B(k_t+1) into Bank !(k_t[0]).
module npu_controller_pingpong #(
 parameter bit ENABLE_PINGPONG = 1'b1
) (
 input  logic        clk_i,
 input  logic        rst_ni,
 input  logic        start_i,
 input  logic        soft_reset_i,
 input  logic        stage_ready_i,
 input  logic        isolation_ack_i,
 input  logic        recover_i,
 input  logic        external_fault_i,
 input  logic [31:0] m_i,
 input  logic [31:0] n_i,
 input  logic [31:0] k_i,
 input  logic [63:0] a_i,
 input  logic [63:0] b_i,
 input  logic [63:0] c_i,
 input  logic        dma_ready_i,
 input  logic        compute_ready_i,
 input  logic        collect_ready_i,
 input  logic        dma_done_i,
 input  logic        dma_ok_i,
 input  logic        dma_quiesced_i,
 input  logic        compute_done_i,
 input  logic        collect_done_i,
 output logic        dma_cmd_valid_o,
 output logic        dma_write_o,
 output logic        compute_start_o,
 output logic        collect_start_o,
 output logic        wr_bank_sel_o,
 output logic        rd_bank_sel_o,
 output logic        done_ready_o,
 output logic        abort_o,
 output logic        stage_valid_o,
 output logic        stage_accept_o,
 output logic        owner_o,
 output logic        hold_o,
 output logic        stage_advance_o,
 output logic        job_done_o,
 output logic        job_error_o,
 output logic        fault_o,
 output logic        reset_ack_o,
 output logic        recovery_ack_o,
 output logic [31:0] error_code_o,
 output logic [31:0] index_o,
 output logic [31:0] tile_o,
 output logic [31:0] chunk_o,
 output logic [2:0]  kind_o,
 output logic [63:0] address_o,
 output logic [9:0]  bytes_o,
 output logic [3:0]  rows_o,
 output logic [3:0]  cols_o,
 output logic [6:0]  valid_k_o,
 output logic        clear_o,
 output logic        last_k_o,
 output logic        last_tile_o
);
 // Bank selection tracks chunk parity: chunk 0 uses bank 0, chunk 1 uses bank 1, etc.
 // During overlapped prefetch, DMA writes chunk_o while compute reads the active compute chunk.
 logic [31:0] comp_chunk_q;
 logic        overlap_comp_busy_q, overlap_comp_done_q;

 assign wr_bank_sel_o = ENABLE_PINGPONG ? chunk_o[0] : 1'b0;
 assign rd_bank_sel_o = ENABLE_PINGPONG ? comp_chunk_q[0] : 1'b0;

 localparam logic [1:0] IDLE = 0, OFFER = 1, OWNED = 2, HOLD = 3;
 logic [1:0]  state_q;
 logic        abort_q;
 logic [31:0] m_tile_q, n_tile_q;
 logic        engine_ready, completion, ok, quiesced;
 logic [31:0] nt, q, tiles;
 logic [63:0] offset;

 assign nt    = (n_i + 7) >> 3;
 assign q     = (k_i + 63) >> 6;
 assign tiles = ((m_i + 7) >> 3) * nt;
 assign offset = (64'(tile_o) * q + 64'(chunk_o)) * 512;
 assign address_o = kind_o == 0 ? a_i + offset : kind_o == 1 ? b_i + offset : kind_o == 4 ? c_i + 64'(tile_o) * 256 : 0;
 assign bytes_o   = kind_o < 2 ? 512 : kind_o == 2 ? 0 : 256;
 assign rows_o    = 4'((m_i - m_tile_q * 8) < 8 ? (m_i - m_tile_q * 8) : 8);
 assign cols_o    = 4'((n_i - n_tile_q * 8) < 8 ? (n_i - n_tile_q * 8) : 8);
 assign valid_k_o = kind_o < 3 ? 7'((k_i - comp_chunk_q * 64) < 64 ? (k_i - comp_chunk_q * 64) : 64) : 0;
 assign clear_o   = kind_o == 0 && chunk_o == 0;
 assign last_k_o  = kind_o < 3 && comp_chunk_q + 1 == q;
 assign last_tile_o = tile_o + 1 == tiles;

 // In ping-pong mode, when kind_o==2 is reached and chunk_o+1 < q, we fire compute_start_o AND
 // immediately allow DMA prefetch of chunk_o+1 into the alternate bank while compute runs!
 wire can_overlap = ENABLE_PINGPONG && (chunk_o + 1 < q);
 assign engine_ready = (kind_o < 2 || kind_o == 4) ? dma_ready_i :
                       (kind_o == 2) ? (compute_ready_i && !overlap_comp_busy_q) :
                       (collect_ready_i && !overlap_comp_busy_q);
 assign stage_valid_o   = state_q == OFFER;
 assign stage_accept_o  = stage_valid_o && stage_ready_i && engine_ready;
 assign dma_cmd_valid_o = stage_valid_o && stage_ready_i && (kind_o < 2 || kind_o == 4);
 assign dma_write_o     = kind_o == 4;
 assign compute_start_o = stage_accept_o && kind_o == 2;
 assign collect_start_o = stage_accept_o && kind_o == 3;
 assign owner_o         = state_q == OWNED || state_q == HOLD || overlap_comp_busy_q;
 assign hold_o          = state_q == HOLD;

 // When can_overlap is true on kind_o==2, compute launches into background (overlap_comp_busy_q)
 // and the controller immediately advances to prefetch chunk_o+1's READ_A!
 wire bg_comp_launch = stage_accept_o && kind_o == 2 && can_overlap;
 assign completion = !external_fault_i && (
  (state_q == OWNED && (kind_o < 2 || kind_o == 4) && dma_done_i) ||
  (state_q == OWNED && kind_o == 2 && (compute_done_i || overlap_comp_done_q)) ||
  (state_q == OWNED && kind_o == 3 && collect_done_i)
 );
 assign ok          = (kind_o < 2 || kind_o == 4) ? dma_ok_i : 1'b1;
 assign quiesced    = (kind_o < 2 || kind_o == 4) ? dma_quiesced_i : 1'b1;
 assign done_ready_o = state_q == OWNED || overlap_comp_busy_q;
 assign abort_o     = abort_q || soft_reset_i;
 assign fault_o     = external_fault_i || (completion && !quiesced);
 assign reset_ack_o = completion && quiesced && abort_o && !overlap_comp_busy_q;
 assign job_error_o = completion && quiesced && !abort_o && !ok;
 assign stage_advance_o = (completion && quiesced && !abort_o && ok) || bg_comp_launch;
 assign job_done_o  = completion && quiesced && !abort_o && ok && kind_o == 4 && last_tile_o;
 assign recovery_ack_o = isolation_ack_i && recover_i;
 assign error_code_o = kind_o < 2 ? 5 : kind_o == 2 ? 7 : kind_o == 3 ? 8 : 6;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   state_q <= IDLE; abort_q <= 0; index_o <= 0; tile_o <= 0; chunk_o <= 0;
   comp_chunk_q <= 0; kind_o <= 0; m_tile_q <= 0; n_tile_q <= 0;
   overlap_comp_busy_q <= 0; overlap_comp_done_q <= 0;
  end else begin
   if (soft_reset_i) abort_q <= 1;
   if (start_i && state_q == IDLE) begin
    state_q <= OFFER; abort_q <= soft_reset_i; index_o <= 0; tile_o <= 0;
    chunk_o <= 0; comp_chunk_q <= 0; kind_o <= 0; m_tile_q <= 0; n_tile_q <= 0;
    overlap_comp_busy_q <= 0; overlap_comp_done_q <= 0;
   end
   if (overlap_comp_busy_q && compute_done_i) begin
    overlap_comp_busy_q <= 0;
    overlap_comp_done_q <= 1;
   end
   if (bg_comp_launch) begin
    overlap_comp_busy_q <= 1;
    overlap_comp_done_q <= 0;
    index_o <= index_o + 1;
    chunk_o <= chunk_o + 1;
    kind_o  <= 0;
    state_q <= OFFER;
   end else if (stage_accept_o) begin
    state_q <= OWNED;
    if (kind_o == 2) overlap_comp_done_q <= 0;
   end
   if (completion) begin
    if (!quiesced) state_q <= HOLD;
    else if (abort_o || !ok) begin state_q <= IDLE; abort_q <= 0; overlap_comp_busy_q <= 0; end
    else begin
     index_o <= index_o + 1;
     if (kind_o == 0) begin kind_o <= 1; state_q <= OFFER; end
     else if (kind_o == 1) begin comp_chunk_q <= chunk_o; kind_o <= 2; state_q <= OFFER; end
     else if (kind_o == 2) begin
      if (chunk_o + 1 < q) begin chunk_o <= chunk_o + 1; kind_o <= 0; end
      else begin kind_o <= 3; chunk_o <= 0; comp_chunk_q <= 0; end
      state_q <= OFFER;
     end else if (kind_o == 3) begin kind_o <= 4; chunk_o <= 0; state_q <= OFFER; end
     else if (last_tile_o) state_q <= IDLE;
     else begin
      tile_o <= tile_o + 1; chunk_o <= 0; comp_chunk_q <= 0; kind_o <= 0; state_q <= OFFER;
      if (n_tile_q + 1 < nt) n_tile_q <= n_tile_q + 1;
      else begin n_tile_q <= 0; m_tile_q <= m_tile_q + 1; end
     end
    end
   end
   if (external_fault_i && state_q != IDLE) state_q <= HOLD;
   if (recovery_ack_o) begin
    state_q <= IDLE; abort_q <= 0; index_o <= 0; tile_o <= 0; chunk_o <= 0;
    comp_chunk_q <= 0; kind_o <= 0; m_tile_q <= 0; n_tile_q <= 0;
    overlap_comp_busy_q <= 0; overlap_comp_done_q <= 0;
   end
  end
 end
endmodule
