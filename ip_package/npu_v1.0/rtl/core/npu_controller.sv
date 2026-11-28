// Stage controller.
// ENABLE_PINGPONG=0: serialized schedule, cycle-equivalent to the R1 controller kept in
// p4/reference/npu_controller_r1.sv (checked by p4/tb/npu_controller_tb.sv).
// ENABLE_PINGPONG=1: COMPUTE of a non-final chunk runs in the background while READ_A/READ_B of
// the next chunk load the other scratchpad bank. COMPUTE of the next chunk is offered only after
// the background compute has retired, so the bank being read is never overwritten.
//  * wr_bank_o: bank loaded by READ_A/READ_B = parity of chunk_o.
//  * rd_bank_o: bank read by the compute engine; registered at COMPUTE acceptance and held.
//  * index_o is the ordinal of the foreground stage (trace/monitor). stage_advance_o pulses once
//    per stage that really completed; a background completion that collides with a foreground
//    completion is delivered one cycle later (bg_advance_o marks those pulses).
//  * An aborted or failed DMA stage that completes while a background compute is still running
//    waits in DRAIN; reset_ack_o / job_error_o are issued only after that compute has retired.
module npu_controller #(parameter bit ENABLE_PINGPONG=1'b1) (
 input logic clk_i,rst_ni,start_i,soft_reset_i,stage_ready_i,isolation_ack_i,recover_i,external_fault_i,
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
 output logic wr_bank_o,rd_bank_o,bg_busy_o,bg_advance_o
);
 localparam logic [2:0] IDLE=3'd0,OFFER=3'd1,OWNED=3'd2,HOLD=3'd3,DRAIN=3'd4;
 logic [2:0] state_q;logic abort_q,drain_abort_q,rd_bank_q,bg_busy_q,bg_pending_q;
 logic [31:0] m_tile_q,n_tile_q;
 logic engine_ready,completion,ok,quiesced,fg_advance,retire_now,drain_retire,can_overlap,bg_launch,bg_event;
 logic [31:0] nt,q,tiles;logic [63:0] offset;
 assign nt=(n_i+7)>>3;assign q=(k_i+63)>>6;assign tiles=((m_i+7)>>3)*nt;
 assign offset=(64'(tile_o)*q+64'(chunk_o))*512;
 assign address_o=kind_o==0?a_i+offset:kind_o==1?b_i+offset:kind_o==4?c_i+64'(tile_o)*256:0;
 assign bytes_o=kind_o<2?512:kind_o==2?0:256;
 assign rows_o=4'((m_i-m_tile_q*8)<8?(m_i-m_tile_q*8):8);
 assign cols_o=4'((n_i-n_tile_q*8)<8?(n_i-n_tile_q*8):8);
 assign valid_k_o=kind_o<3?7'((k_i-chunk_o*64)<64?(k_i-chunk_o*64):64):0;
 assign clear_o=kind_o==0 && chunk_o==0;
 assign last_k_o=kind_o<3 && chunk_o+1==q;assign last_tile_o=tile_o+1==tiles;
 assign wr_bank_o=ENABLE_PINGPONG && chunk_o[0];
 assign rd_bank_o=ENABLE_PINGPONG && rd_bank_q;
 assign bg_busy_o=bg_busy_q;
 // No overlap once an abort is pending: the retained COMPUTE offer then runs in the foreground
 // and no further stage is offered.
 assign can_overlap=ENABLE_PINGPONG && chunk_o+1<q && !abort_o;
 assign engine_ready=(kind_o<2 || kind_o==4)?dma_ready_i:
                     kind_o==2?(compute_ready_i && !bg_busy_q):(collect_ready_i && !bg_busy_q);
 assign stage_valid_o=state_q==OFFER;assign stage_accept_o=stage_valid_o && stage_ready_i && engine_ready;
 assign dma_cmd_valid_o=stage_valid_o && stage_ready_i && (kind_o<2 || kind_o==4);
 assign dma_write_o=kind_o==4;assign compute_start_o=stage_accept_o && kind_o==2;
 assign collect_start_o=stage_accept_o && kind_o==3;
 assign owner_o=state_q==OWNED || state_q==HOLD || state_q==DRAIN || bg_busy_q || bg_pending_q;
 assign hold_o=state_q==HOLD;
 assign bg_launch=compute_start_o && can_overlap;
 assign completion=state_q==OWNED && !external_fault_i && ((kind_o<2 || kind_o==4)?dma_done_i:kind_o==2?compute_done_i:collect_done_i);
 assign ok=(kind_o<2 || kind_o==4)?dma_ok_i:1'b1;
 assign quiesced=(kind_o<2 || kind_o==4)?dma_quiesced_i:1'b1;
 // The compute engine and the DMA share the completion acknowledge, as in R1.
 assign done_ready_o=state_q==OWNED || bg_busy_q;
 assign abort_o=abort_q || soft_reset_i;
 assign fault_o=external_fault_i || (completion && !quiesced);
 assign fg_advance=completion && quiesced && !abort_o && ok;
 // A background compute counts as completed only on a healthy, non-aborted job.
 assign bg_event=((bg_busy_q && compute_done_i) || bg_pending_q) && !abort_o && !external_fault_i &&
                 state_q!=DRAIN && state_q!=HOLD;
 assign bg_advance_o=bg_event && !fg_advance;
 assign stage_advance_o=fg_advance || bg_advance_o;
 assign job_done_o=fg_advance && kind_o==4 && last_tile_o;
 assign retire_now=completion && quiesced && (abort_o || !ok) && !bg_busy_q;
 assign drain_retire=state_q==DRAIN && !bg_busy_q && !external_fault_i;
 assign reset_ack_o=(retire_now && abort_o) || (drain_retire && (drain_abort_q || abort_o));
 assign job_error_o=(retire_now && !abort_o) || (drain_retire && !(drain_abort_q || abort_o));
 assign recovery_ack_o=isolation_ack_i && recover_i;
 assign error_code_o=kind_o<2?5:kind_o==2?7:kind_o==3?8:6;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   state_q<=IDLE;abort_q<=0;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;
   index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
  end else begin
   if(soft_reset_i) abort_q<=1;
   bg_pending_q<=bg_event && fg_advance;
   if(start_i && state_q==IDLE) begin
    state_q<=OFFER;abort_q<=soft_reset_i;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;
    index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
   end
   if(bg_busy_q && compute_done_i) bg_busy_q<=0;
   if(compute_start_o) rd_bank_q<=chunk_o[0];
   if(bg_launch) begin
    // COMPUTE(chunk) continues in the background; the foreground moves to READ_A(chunk+1).
    bg_busy_q<=1;index_o<=index_o+1;chunk_o<=chunk_o+1;kind_o<=0;state_q<=OFFER;
   end else if(stage_accept_o) state_q<=OWNED;
   if(completion) begin
    if(!quiesced) state_q<=HOLD;
    else if(abort_o || !ok) begin
     if(bg_busy_q) begin state_q<=DRAIN;drain_abort_q<=abort_o;end
     else begin state_q<=IDLE;abort_q<=0;end
    end else begin
     index_o<=index_o+1;
     if(kind_o==0) begin kind_o<=1;state_q<=OFFER;end
     else if(kind_o==1) begin kind_o<=2;state_q<=OFFER;end
     else if(kind_o==2) begin
      if(chunk_o+1<q) begin chunk_o<=chunk_o+1;kind_o<=0;end
      else begin kind_o<=3;chunk_o<=0;end
      state_q<=OFFER;
     end else if(kind_o==3) begin kind_o<=4;chunk_o<=0;state_q<=OFFER;end
     else if(last_tile_o) state_q<=IDLE;
     else begin
      tile_o<=tile_o+1;chunk_o<=0;kind_o<=0;state_q<=OFFER;
      if(n_tile_q+1<nt) n_tile_q<=n_tile_q+1;else begin n_tile_q<=0;m_tile_q<=m_tile_q+1;end
     end
    end
   end
   if(drain_retire) begin state_q<=IDLE;abort_q<=0;drain_abort_q<=0;end
   if(external_fault_i && state_q!=IDLE)state_q<=HOLD;
   if(recovery_ack_o) begin
    state_q<=IDLE;abort_q<=0;drain_abort_q<=0;rd_bank_q<=0;bg_busy_q<=0;bg_pending_q<=0;
    index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
   end
  end
 end
`ifndef SYNTHESIS
 // The bank being read by a background compute is never the bank being loaded.
 PP_bank_hazard: assert property (@(posedge clk_i) disable iff(!rst_ni)
  bg_busy_q && dma_cmd_valid_o && !dma_write_o |-> wr_bank_o!=rd_bank_o);
 PP_rd_bank_stable: assert property (@(posedge clk_i) disable iff(!rst_ni)
  bg_busy_q && !compute_done_i && !recovery_ack_o |=> $stable(rd_bank_o));
 // Every background compute has been counted before the job can finish.
 PP_done_clean: assert property (@(posedge clk_i) disable iff(!rst_ni)
  job_done_o |-> !bg_busy_q && !bg_pending_q);
 PP_bg_owner: assert property (@(posedge clk_i) disable iff(!rst_ni) bg_advance_o |-> owner_o);
 PP_disabled: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !ENABLE_PINGPONG |-> !bg_busy_q && !bg_pending_q && !wr_bank_o && !rd_bank_o && state_q!=DRAIN);
`endif
endmodule
