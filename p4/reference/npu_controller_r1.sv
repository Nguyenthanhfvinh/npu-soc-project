// Frozen R1 stage controller (serialized READ_A -> READ_B -> COMPUTE schedule), kept only as the
// reference of the lockstep check in p4/tb/npu_controller_tb.sv. It is not part of the design:
// p4/rtl/npu_controller.sv with ENABLE_PINGPONG=0 must match it on every cycle.
module npu_controller_r1 (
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
 output logic clear_o,last_k_o,last_tile_o
);
 localparam logic [1:0] IDLE=0,OFFER=1,OWNED=2,HOLD=3;
 logic [1:0] state_q;logic abort_q;logic [31:0] m_tile_q,n_tile_q;
 logic engine_ready,completion,ok,quiesced;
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
 assign engine_ready=(kind_o<2 || kind_o==4)?dma_ready_i:kind_o==2?compute_ready_i:collect_ready_i;
 assign stage_valid_o=state_q==OFFER;assign stage_accept_o=stage_valid_o && stage_ready_i && engine_ready;
 assign dma_cmd_valid_o=stage_valid_o && stage_ready_i && (kind_o<2 || kind_o==4);
 assign dma_write_o=kind_o==4;assign compute_start_o=stage_accept_o && kind_o==2;
 assign collect_start_o=stage_accept_o && kind_o==3;
 assign owner_o=state_q==OWNED || state_q==HOLD;assign hold_o=state_q==HOLD;
 assign completion=state_q==OWNED && !external_fault_i && ((kind_o<2 || kind_o==4)?dma_done_i:kind_o==2?compute_done_i:collect_done_i);
 assign ok=(kind_o<2 || kind_o==4)?dma_ok_i:1'b1;
 assign quiesced=(kind_o<2 || kind_o==4)?dma_quiesced_i:1'b1;
 assign done_ready_o=state_q==OWNED;
 assign abort_o=abort_q || soft_reset_i;
 assign fault_o=external_fault_i || (completion && !quiesced);
 assign reset_ack_o=completion && quiesced && abort_o;
 assign job_error_o=completion && quiesced && !abort_o && !ok;
 assign stage_advance_o=completion && quiesced && !abort_o && ok;
 assign job_done_o=stage_advance_o && kind_o==4 && last_tile_o;
 assign recovery_ack_o=isolation_ack_i && recover_i;
 assign error_code_o=kind_o<2?5:kind_o==2?7:kind_o==3?8:6;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin state_q<=IDLE;abort_q<=0;index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;end
  else begin
   if(soft_reset_i) abort_q<=1;
   if(start_i && state_q==IDLE) begin
    state_q<=OFFER;abort_q<=soft_reset_i;index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;
   end
   if(stage_accept_o) state_q<=OWNED;
   if(completion) begin
    if(!quiesced) state_q<=HOLD;
    else if(abort_o || !ok) begin state_q<=IDLE;abort_q<=0;end
    else begin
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
   if(external_fault_i && state_q!=IDLE)state_q<=HOLD;
   if(recovery_ack_o) begin state_q<=IDLE;abort_q<=0;index_o<=0;tile_o<=0;chunk_o<=0;kind_o<=0;m_tile_q<=0;n_tile_q<=0;end
  end
 end
endmodule
