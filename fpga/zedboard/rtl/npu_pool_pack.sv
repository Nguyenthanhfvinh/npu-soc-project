// Inline 2x2/s2 max-pool and compact NHWC output packer for VGU jobs (PK-T/O/B/L/F/R).
// - Taps the packed row words of the collector (one 8 x INT8 word per tile row, every fourth clock).
// - Pairs adjacent rows of a tile horizontally, keeps half-pooled rows in a two-slot row buffer
//   (slot = pooled row mod 2, word = px*NT + nt, i.e. dense NHWC byte order) and completes them
//   on odd output rows with a read-modify-write.
// - Owns the WRITE_C stage of PK jobs: the tile that completed a pooled row emits it as <=512-byte
//   commands at consecutive addresses; every other tile retires without a transaction.
module npu_pool_pack #(parameter integer SRAM_TECH=0) (
 input  logic        clk_i,rst_ni,
 input  logic        job_start_i,sync_clear_i,abort_i,
 // Captured geometry (stable for the whole job). wp_i = Wout/2, nt_i = N/8 (1..4), row_words_i = Wp*NT (4..256).
 input  logic        pk_en_i,
 input  logic [6:0]  wp_i,
 input  logic [2:0]  nt_i,
 input  logic [8:0]  row_words_i,
 input  logic [63:0] c_base_i,
 // Collector row words
 input  logic        row_we_i,
 input  logic [2:0]  row_i,
 input  logic [3:0]  rows_i,
 input  logic [1:0]  n_tile_i,
 input  logic [63:0] row_data_i,
 // WRITE_C stage handshake with npu_controller
 input  logic        stage_valid_i,
 output logic        stage_ready_o,
 output logic        done_valid_o,done_ok_o,done_quiesced_o,
 input  logic        done_ready_i,
 // Write commands on the shared npu_axi_dma and its write-data port
 output logic        dma_cmd_valid_o,
 output logic [63:0] dma_cmd_addr_o,
 output logic [9:0]  dma_cmd_bytes_o,
 input  logic        dma_cmd_ready_i,
 input  logic        dma_done_valid_i,dma_done_ok_i,dma_done_quiesced_i,
 output logic        dma_done_ready_o,
 input  logic        c_re_i,
 output logic [63:0] c_data_o,
 output logic        c_valid_o
);
 wire clear_w = sync_clear_i || job_start_i;

 // ------------------------------------------------------------------ lane coordinates
 // ow/oh locate the next row word; org_* is lane 0 of the current M tile (reloaded per N tile).
 // Only oh[1:0] is needed: bit 0 selects the vertical half, bit 1 the slot.
 logic [6:0] ow_q,org_ow_q;
 logic [1:0] oh_q,org_oh_q;
 wire       word_w    = row_we_i && pk_en_i;
 wire       used_w    = word_w && ({1'b0,row_i} < rows_i);       // PK-B-03: ignore padded GEMM rows
 wire [5:0] px_w      = ow_q[6:1];
 wire [5:0] px_last_w = 6'(wp_i - 7'd1);
 wire       row_end_w = (px_w == px_last_w) && ow_q[0];
 wire [6:0] ow_next_w = row_end_w ? 7'd0 : ow_q + 7'd1;
 wire [1:0] oh_next_w = oh_q + {1'b0,row_end_w};
 wire       last_nt_w = ({1'b0,n_tile_i} + 3'd1 == nt_i);
 logic [7:0] px_word_w;
 always_comb begin
  case(nt_i)
   3'd1:    px_word_w = {2'b0,px_w};
   3'd2:    px_word_w = {1'b0,px_w,1'b0};
   3'd3:    px_word_w = {1'b0,px_w,1'b0} + {2'b0,px_w};
   default: px_word_w = {px_w,2'b0};
  endcase
 end
 wire [7:0] word_addr_w = px_word_w + {6'b0,n_tile_i};

 function automatic logic [63:0] max8(input logic [63:0] a,input logic [63:0] b);
  for(int i=0;i<8;i++) max8[8*i+:8] = ($signed(a[8*i+:8]) > $signed(b[8*i+:8])) ? a[8*i+:8] : b[8*i+:8];
 endfunction

 // ------------------------------------------------------------------ pool pipeline
 // S1 hmax registered, S2 row-buffer read in flight, S3 write data registered. A pair arrives every
 // eighth clock, so one set of payload registers serves all stages.
 logic [63:0] hold_q,hmax_q,wr_data_q;
 logic        s1_q,s2_q,s3_q,odd_q,complete_q;
 logic [8:0]  pair_addr_q;
 logic        pend_q,pend_slot_q;       // a completed row waits for the WRITE_C of this tile
 logic [1:0]  live_q;                   // slot holds a pooled row that has not been emitted
 wire         pair_w = used_w && ow_q[0];
 wire [63:0]  ram_rdata;
 wire         pipe_busy_w = s1_q || s2_q || s3_q;

 // ------------------------------------------------------------------ WRITE_C emission
 localparam logic [1:0] E_IDLE=2'd0,E_CMD=2'd1,E_WAIT=2'd2,E_DONE=2'd3;
 logic [1:0]  state_q;
 logic [63:0] addr_q;                   // next C address; advances command by command
 logic [8:0]  left_q;                   // words of the current pooled row still to command
 logic [7:0]  rd_q;                     // next row-buffer word for the DMA write channel
 logic        ok_q,quiesced_q;
 wire [6:0]   cmd_words_w = (left_q >= 9'd64) ? 7'd64 : left_q[6:0];
 wire         emit_w      = (state_q==E_CMD) || (state_q==E_WAIT);
 wire         emit_last_w = (left_q == 9'd0);

 assign stage_ready_o    = (state_q==E_IDLE) && !pipe_busy_w;
 assign done_valid_o     = (state_q==E_DONE);
 assign done_ok_o        = ok_q;
 assign done_quiesced_o  = quiesced_q;
 assign dma_cmd_valid_o  = (state_q==E_CMD) && !abort_i;
 assign dma_cmd_addr_o   = addr_q;
 assign dma_cmd_bytes_o  = {cmd_words_w,3'b0};
 assign dma_done_ready_o = emit_w;

 npu_scratchpad #(.WORDS(512),.TECH(SRAM_TECH)) row_ram(.clk_i,.rst_ni,.sync_clear_i(clear_w),
  .we_i(s3_q),.waddr_i(pair_addr_q),.wdata_i(wr_data_q),
  .ce_i(1'b1),.re_i((s1_q && odd_q) || (c_re_i && emit_w)),
  .raddr_i(s1_q ? pair_addr_q : {pend_slot_q,rd_q}),.rdata_o(ram_rdata),.rvalid_o(c_valid_o));
 assign c_data_o = ram_rdata;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;hold_q<=0;hmax_q<=0;wr_data_q<=0;
   s1_q<=0;s2_q<=0;s3_q<=0;odd_q<=0;complete_q<=0;pair_addr_q<=0;pend_q<=0;pend_slot_q<=0;live_q<=0;
   state_q<=E_IDLE;addr_q<=0;left_q<=0;rd_q<=0;ok_q<=0;quiesced_q<=1;
  end else if(clear_w) begin
   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;hold_q<=0;hmax_q<=0;wr_data_q<=0;
   s1_q<=0;s2_q<=0;s3_q<=0;odd_q<=0;complete_q<=0;pair_addr_q<=0;pend_q<=0;pend_slot_q<=0;live_q<=0;
   state_q<=E_IDLE;addr_q<=c_base_i;left_q<=0;rd_q<=0;ok_q<=0;quiesced_q<=1;
  end else begin
   if(word_w) begin
    if(row_i!=3'd7) begin
     ow_q<=ow_next_w;oh_q<=oh_next_w;
    end else if(last_nt_w) begin
     ow_q<=ow_next_w;oh_q<=oh_next_w;org_ow_q<=ow_next_w;org_oh_q<=oh_next_w;
    end else begin
     ow_q<=org_ow_q;oh_q<=org_oh_q;
    end
   end
   if(used_w && !ow_q[0]) hold_q<=row_data_i;

   s1_q<=pair_w;s2_q<=s1_q;s3_q<=s2_q;
   if(pair_w) begin
    hmax_q<=max8(hold_q,row_data_i);
    pair_addr_q<={oh_q[1],word_addr_w};
    odd_q<=oh_q[0];
    complete_q<=oh_q[0] && row_end_w && last_nt_w;
   end
   if(s2_q) wr_data_q<=odd_q ? max8(ram_rdata,hmax_q) : hmax_q;
   if(s3_q && !odd_q) live_q[pair_addr_q[8]]<=1'b1;
   if(s3_q && complete_q) begin pend_q<=1'b1;pend_slot_q<=pair_addr_q[8];end

   if(c_re_i && emit_w) rd_q<=rd_q+8'd1;
   case(state_q)
    E_IDLE: if(stage_valid_i && stage_ready_o) begin
     ok_q<=1'b1;quiesced_q<=1'b1;rd_q<=8'd0;left_q<=row_words_i;
     state_q<=(pend_q && live_q[pend_slot_q] && !abort_i) ? E_CMD : E_DONE;
    end
    E_CMD: if(dma_done_valid_i) begin                    // DMA fault raised between commands
     ok_q<=dma_done_ok_i;quiesced_q<=dma_done_quiesced_i;state_q<=E_DONE;
    end else if(abort_i) state_q<=E_DONE;
    else if(dma_cmd_ready_i) begin
     addr_q<=addr_q+{54'b0,dma_cmd_bytes_o};left_q<=left_q-{2'b0,cmd_words_w};state_q<=E_WAIT;
    end
    E_WAIT: if(dma_done_valid_i) begin
     ok_q<=dma_done_ok_i;quiesced_q<=dma_done_quiesced_i;
     if(!dma_done_ok_i || !dma_done_quiesced_i || abort_i || emit_last_w) state_q<=E_DONE;
     else state_q<=E_CMD;
     if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;end
    end
    default: if(done_ready_i) state_q<=E_IDLE;
   endcase
  end
 end
`ifndef SYNTHESIS
 PK_B01_pair_in_tile: assert property (@(posedge clk_i) disable iff(!rst_ni)
  used_w && !clear_w |-> ow_q[0]==row_i[0]);
 PK_B02_rmw_slot_live: assert property (@(posedge clk_i) disable iff(!rst_ni)
  s1_q && odd_q && !clear_w |-> live_q[pair_addr_q[8]]);
 PK_B02_slot_free: assert property (@(posedge clk_i) disable iff(!rst_ni)
  s3_q && !odd_q && !clear_w |-> !(pend_q && pend_slot_q==pair_addr_q[8]));
 PK_B02_rmw_spacing: assert property (@(posedge clk_i) disable iff(!rst_ni) pair_w |-> !pipe_busy_w);
 PK_B04_one_row_per_tile: assert property (@(posedge clk_i) disable iff(!rst_ni)
  s3_q && complete_q && !clear_w |-> !pend_q);
 PK_F02_no_overlap: assert property (@(posedge clk_i) disable iff(!rst_ni) emit_w |-> !pipe_busy_w && !word_w);
 PK_F01_cmd: assert property (@(posedge clk_i) disable iff(!rst_ni)
  dma_cmd_valid_o |-> dma_cmd_bytes_o!=0 && dma_cmd_bytes_o<=10'd512 && pk_en_i);
 PK_F02_silent: assert property (@(posedge clk_i) disable iff(!rst_ni)
  stage_valid_i && stage_ready_o && !pend_q && !clear_w |=> done_valid_o);
 cover property (@(posedge clk_i) rst_ni && emit_w && dma_done_valid_i && !emit_last_w);
 cover property (@(posedge clk_i) rst_ni && live_q==2'b11);
 cover property (@(posedge clk_i) rst_ni && word_w && !used_w);
`endif
endmodule
