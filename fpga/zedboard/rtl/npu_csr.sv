// ZedBoard-optimized CSR & Job Validator (ABI 1.0 compatible):
// - Splits the 34-level combinational START validation cone (~25 ns on xc7z020-1) into a
//   3-step pipeline (IDLE -> VAL1 -> VAL2 -> BUSY/ERROR), keeping every stage < 5 ns at 100 MHz.
// - Algebraically folds (tile_chunks * 512 - 1) into {tile_chunks - 1, 9'h1ff}.
// - Captures snapshot outputs (m_o, n_o, k_o, a_o, b_o, c_o) at IDLE->VAL1 while owner_o==0,
//   eliminating the 289-FF CE fanout on validation_error.
// - Replaces 64-bit addr_i - BASE carry-chain subtraction with 4-KiB page tag compare + 12-bit offset.
module npu_csr #(parameter logic [63:0] BASE=0) (
 input logic clk_i,rst_ni,isolate_i,
 input logic valid_i,write_i,input logic [63:0] addr_i,input logic [31:0] wdata_i,input logic [3:0] wstrb_i,
 output logic ready_o,error_o,output logic [31:0] rdata_o,
 input logic [6:0] dma_addr_bits_i,input logic [191:0] ram_first_i,ram_last_i,input logic [2:0] ram_region_valid_i,
 output logic start_o,soft_reset_o,idle_o,busy_o,quiesce_o,fault_hold_o,irq_o,
 output logic [31:0] m_o,n_o,k_o,job_id_o,action_count_o,action_index_o,
 output logic [63:0] a_o,b_o,c_o,
 input logic stage_advance_i,job_done_i,job_error_i,fault_i,reset_ack_i,recovery_ack_i,
 input logic [31:0] engine_error_i,
 output wire [31:0] monitor_status_o,monitor_error_o,monitor_pending_o,monitor_mask_o,monitor_reject_o,
 input logic a_broadcast_i = 1'b0,
 input logic cnn_int8_i = 1'b0,
 input logic vgu_en_i = 1'b0,
 input logic vgu_relu_i = 1'b0,
 input logic [31:0][31:0] vgu_bias_i = '0,
 input logic [31:0][31:0] vgu_m0_i = '0,
 input logic [31:0][7:0]  vgu_shift_i = '0,
 output logic cnn_int8_o, a_broadcast_o, vgu_en_o, vgu_relu_o,
 output logic [31:0][31:0] vgu_bias_o,
 output logic [31:0][30:0] vgu_m0_o,
 output logic [31:0][5:0]  vgu_shift_o,
 input  logic       wg_en_i  = 1'b0,
 input  logic [7:0] wg_w_i   = 8'd0,
 input  logic [7:0] wg_h_i   = 8'd0,
 input  logic [7:0] wg_cin_i = 8'd0,
 input  logic       wg_pad_i = 1'b0,
 output logic       wg_en_o,
 output logic [7:0] wg_w_o, wg_h_o, wg_cin_o, wg_wout_o,
 output logic       wg_pad_o,
 output logic [10:0] wg_row_bytes_o,
 output logic [1:0] wg_sts_reason_o,
 input  logic       pk_en_i   = 1'b0,
 input  logic [7:0] pk_wout_i = 8'd0,
 input  logic [7:0] pk_hout_i = 8'd0,
 input  logic [1:0] pk_op_i   = 2'd0,
 output logic       pk_en_o,
 output logic [7:0] pk_wout_o,
 output logic [8:0] pk_row_words_o,
 output logic [2:0] pk_sts_reason_o
);
 wire unused_vgu_shift_hi = |{vgu_shift_i[0][7:6],  vgu_shift_i[1][7:6],  vgu_shift_i[2][7:6],  vgu_shift_i[3][7:6],
                              vgu_shift_i[4][7:6],  vgu_shift_i[5][7:6],  vgu_shift_i[6][7:6],  vgu_shift_i[7][7:6],
                              vgu_shift_i[8][7:6],  vgu_shift_i[9][7:6],  vgu_shift_i[10][7:6], vgu_shift_i[11][7:6],
                              vgu_shift_i[12][7:6], vgu_shift_i[13][7:6], vgu_shift_i[14][7:6], vgu_shift_i[15][7:6],
                              vgu_shift_i[16][7:6], vgu_shift_i[17][7:6], vgu_shift_i[18][7:6], vgu_shift_i[19][7:6],
                              vgu_shift_i[20][7:6], vgu_shift_i[21][7:6], vgu_shift_i[22][7:6], vgu_shift_i[23][7:6],
                              vgu_shift_i[24][7:6], vgu_shift_i[25][7:6], vgu_shift_i[26][7:6], vgu_shift_i[27][7:6],
                              vgu_shift_i[28][7:6], vgu_shift_i[29][7:6], vgu_shift_i[30][7:6], vgu_shift_i[31][7:6]};
 localparam logic [3:0] IDLE=4'd0,BUSY=4'd1,DONE=4'd2,ERROR=4'd3,QUIESCE=4'd4,HOLD=4'd5,VAL1=4'd6,VAL2=4'd7,
                        VAL_WG1=4'd8,VAL_WG2=4'd9;
 logic [3:0] phase_q,phase_d;
 logic [31:0] cfg_q[0:8],cfg_d[0:8];
 logic [31:0] irq_en_q,irq_en_d,irq_q,irq_d,err_q,err_d,reject_q,reject_d;
 logic [31:0] jobs_q,jobs_d,count_q,count_d,index_q,index_d;
 logic soft_reset_q,iso_seen_q,engine_started_q;

 // Validation pipeline registers
 logic [12:0] tiles_v1_q, a_tiles_v1_q;
 logic [6:0]  chunks_v1_q;
 logic [7:0]  apt_v1_q;
 logic        dim_bad_v1_q;

 logic        dim_bad_v2_q;
 logic [19:0] action_total_v2_q;
 logic [64:0] a_sum_v2_q,b_sum_v2_q,c_sum_v2_q;

 // WG-only registered validation pipeline (B-D10: keeps bypass cycle count and VAL2 path untouched)
 logic [15:0] wg_hw_prod_q;
 logic [7:0]  wg_hout_q;
 logic        wg_bad_geom_q, wg_bad_cap_q;
 logic [23:0] wg_a_last_off_q;
 logic [1:0]  wg_reason_v1_q, wg_reason_v2_q;

 // PK-only registered validation (shares VAL_WG1/VAL_WG2; the raw/VGU bypass path stays IDLE->VAL1->VAL2)
 logic [7:0]  pk_hout_q;
 logic [1:0]  pk_op_q;
 logic [15:0] pk_prod_q;
 logic        pk_bad_mode_q, pk_bad_op_q, pk_bad_geom_q;
 logic [12:0] pk_c_last_q;
 logic [2:0]  pk_reason_q;

 // Stage 0 combinational decode from cfg_q
 wire [63:0] abase_w = {cfg_q[1],cfg_q[0]};
 wire [63:0] bbase_w = {cfg_q[3],cfg_q[2]};
 wire [63:0] cbase_w = {cfg_q[5],cfg_q[4]};
 wire [7:0]  m_tiles_w = cfg_q[6][10:3] + 8'(|cfg_q[6][2:0]);
 wire [5:0]  n_tiles_w = cfg_q[7][8:3] + 6'(|cfg_q[7][2:0]);
 wire [6:0]  chunks_w  = cfg_q[8][12:6] + 7'(|cfg_q[8][5:0]);
 wire [12:0] tiles_w   = 13'(m_tiles_w) * 13'(n_tiles_w);
 wire [12:0] a_tiles_w = a_broadcast_i ? 13'(m_tiles_w) : tiles_w;
 wire [7:0]  apt_w     = (8'(chunks_w)<<1) + 8'(chunks_w) + 8'd2;
 wire        dim_bad_w = (cfg_q[6]==0 || cfg_q[6]>1024 || cfg_q[7]==0 || cfg_q[7]>256 || cfg_q[8]==0 || cfg_q[8]>4096);
 logic       vgu_param_bad_w;
 always_comb begin
  vgu_param_bad_w = 1'b0;
  for(int c=0;c<32;c++) begin
   if(32'(c) < cfg_q[7]) begin
    if(vgu_m0_i[c][31:30] != 2'b01 || vgu_shift_i[c] < 8'd31 || vgu_shift_i[c] > 8'd62) begin
     vgu_param_bad_w = 1'b1;
    end
   end
  end
 end
 assign vgu_bias_o = vgu_bias_i;
 for(genvar gc=0;gc<32;gc++) begin : gen_vgu_param_out
  assign vgu_m0_o[gc]    = vgu_m0_i[gc][30:0];
  assign vgu_shift_o[gc] = vgu_shift_i[gc][5:0];
 end

 // WG-only Stage 1 combinational geometry checks (VAL_WG1 -> VAL_WG2)
 wire        wg_hout_ok_w   = wg_pad_o ? (wg_h_o >= 8'd1) : (wg_h_o >= 8'd3);
 wire        wg_wout_ok_w   = wg_pad_o ? (wg_w_o >= 8'd8) : (wg_w_o >= 8'd10);
 wire [7:0]  wg_hout_w      = wg_pad_o ? wg_h_o : (wg_h_o - 8'd2);
 wire [7:0]  wg_wout_w      = wg_pad_o ? wg_w_o : (wg_w_o - 8'd2);
 wire [5:0]  wg_w_grp_w     = 6'(wg_w_o[7:3]) + 6'(|wg_w_o[2:0]);
 wire [5:0]  wg_cg_w        = 6'(wg_cin_o[7:3]) + 6'(|wg_cin_o[2:0]);
 wire [10:0] wg_row_words_w = 11'(wg_w_grp_w) * 11'(wg_cg_w);
 wire [15:0] wg_hw_prod_w   = 16'(wg_h_o) * 16'(wg_w_o);
 wire [10:0] wg_row_bytes_w = 11'(wg_w_o) * 11'(wg_cin_o);

 // WG-only Stage 2 combinational M/K match & compact source last offset (VAL_WG2 -> VAL1)
 wire [15:0] wg_m_exp_w     = 16'(wg_hout_q) * 16'(wg_wout_o);
 wire [11:0] wg_k_exp_w     = {1'b0, wg_cin_o, 3'b000} + {4'd0, wg_cin_o};
 logic [1:0] wg_reason_w;
 always_comb begin
  if (wg_bad_geom_q)
   wg_reason_w = 2'd1;
  else if (wg_bad_cap_q)
   wg_reason_w = 2'd2;
  else if ((m_o != {16'd0, wg_m_exp_w}) || (k_o != {20'd0, wg_k_exp_w}))
   wg_reason_w = 2'd3;
  else
   wg_reason_w = 2'd0;
 end
 wire [23:0] wg_a_last_w    = ((24'(wg_hw_prod_q) * 24'(wg_cin_o)) - 24'd1) | 24'd7;

 // PK stage 2: first failing reason, pooled C last offset (M*N/4 - 1) and row length (Wp*NT words).
 // The span is only meaningful for a legal job; any PK reason rejects with ERROR_CODE 1 first.
 logic [2:0] pk_reason_w;
 always_comb begin
  if(!pk_en_o)                                  pk_reason_w = 3'd0;
  else if(pk_bad_mode_q)                        pk_reason_w = 3'd1;
  else if(pk_bad_op_q)                          pk_reason_w = 3'd2;
  else if(pk_bad_geom_q)                        pk_reason_w = 3'd3;
  else if(m_o != {16'd0,pk_prod_q})             pk_reason_w = 3'd4;
  else if(n_o[2:0] != 3'd0 || n_o > 32'd32)     pk_reason_w = 3'd5;
  else                                          pk_reason_w = 3'd0;
 end
 wire [11:0] pk_m_nt_w      = 12'(12'(m_o[10:0]) * 12'(n_o[5:3]));   // 4096 wraps to 0: 0 - 1 gives 8191
 wire [8:0]  pk_row_words_w = 9'(pk_wout_o[7:1]) * 9'(n_o[5:3]);

 // Stage 1 combinational arithmetic (VAL1 -> VAL2)
 wire [19:0] action_total_v1_w   = 20'(tiles_v1_q) * 20'(apt_v1_q);
 wire [18:0] a_tile_chunks_m1_w  = (19'(a_tiles_v1_q) * 19'(chunks_v1_q)) - 19'd1;
 wire [18:0] b_tile_chunks_m1_w  = (19'(tiles_v1_q)   * 19'(chunks_v1_q)) - 19'd1;
 wire [27:0] a_last_off_w        = {a_tile_chunks_m1_w, 9'h1ff};
 wire [27:0] a_last_off_sel_w    = wg_en_o ? {4'd0, wg_a_last_off_q} : a_last_off_w;
 wire [27:0] b_last_off_w        = {b_tile_chunks_m1_w, 9'h1ff};
 wire [64:0] a_sum_v1_w          = {1'b0, a_o} + 65'(a_last_off_sel_w);
 wire [64:0] b_sum_v1_w          = {1'b0, b_o} + 65'(b_last_off_w);
 wire [12:0] c_tiles_m1_v1_w     = tiles_v1_q - 13'd1;
 wire [20:0] c_last_off_v1_w     = pk_en_o  ? {8'd0, pk_c_last_q} :
                                   vgu_en_o ? {2'b00, c_tiles_m1_v1_w, 6'h3f} :
                                   cnn_int8_o ? 21'd5439 : {c_tiles_m1_v1_w, 8'hff};
 wire [64:0] c_sum_v1_w          = {1'b0, c_o} + 65'(c_last_off_v1_w);

 // Stage 2 combinational range/overlap checks (VAL2 -> BUSY/ERROR)
 wire [63:0] a_last_v2 = a_sum_v2_q[63:0];
 wire [63:0] b_last_v2 = b_sum_v2_q[63:0];
 wire [63:0] c_last_v2 = c_sum_v2_q[63:0];
 logic allow_a,allow_b,allow_c;
 logic [31:0] validation_error,status_word;

 // Fast 4-KiB page compare (BASE is 4-KiB aligned in all supported configurations)
 wire page_hit = (addr_i[63:12] == BASE[63:12]);
 wire [11:0] offset = addr_i[11:0];
 wire decoded = page_hit && (offset <= 12'd96) && (offset[1:0] == 2'b00);
 logic legal_write;
 wire fire;

 assign ready_o=1'b1;
 assign monitor_status_o=status_word;assign monitor_error_o=err_q;assign monitor_pending_o=irq_q;
 assign monitor_mask_o=irq_en_q;assign monitor_reject_o=reject_q;
 assign idle_o=(phase_q==IDLE);
 assign busy_o=(phase_q==BUSY || phase_q==VAL_WG1 || phase_q==VAL_WG2 || phase_q==VAL1 || phase_q==VAL2 || phase_q==QUIESCE || phase_q==HOLD);
 assign quiesce_o=(phase_q==QUIESCE || phase_q==HOLD);
 assign fault_hold_o=(phase_q==HOLD);
 assign irq_o=|(irq_en_q & irq_q);
 assign job_id_o=jobs_q;assign action_count_o=count_q;assign action_index_o=index_q;
 assign fire=valid_i && !error_o;
 assign soft_reset_o=soft_reset_q;

 always_comb begin
  case(phase_q)
   IDLE:status_word=16;
   BUSY,VAL_WG1,VAL_WG2,VAL1,VAL2:status_word=1;
   DONE:status_word=2;
   ERROR:status_word=4;
   default:status_word=9;
  endcase
  legal_write=0;
  if(decoded && wstrb_i==4'hf) begin
   if(offset>=12'd32 && offset<=12'd64) legal_write=(phase_q==IDLE);
   else case(offset)
    12'd4:legal_write=(wdata_i<=32'd2);
    12'd12,12'd16:legal_write=(wdata_i<=32'd3);
    12'd24:legal_write=(wdata_i<=32'd1);
    default:legal_write=0;
   endcase
  end
  error_o=valid_i && (!decoded || (write_i && !legal_write));
  rdata_o=0;
  if(decoded) case(offset)
   12'd0:rdata_o=32'h4e505530;12'd4:rdata_o=0;12'd8:rdata_o=status_word;
   12'd12:rdata_o=irq_en_q;12'd16:rdata_o=irq_q;12'd20:rdata_o=err_q;12'd24:rdata_o=reject_q;
   12'd28:rdata_o=32'h00010000;
   12'd68:rdata_o=index_q;12'd72:rdata_o=count_q;12'd76:rdata_o=jobs_q;
   12'd80:rdata_o=15;12'd84:rdata_o=1024;12'd88:rdata_o=256;12'd92:rdata_o=4096;12'd96:rdata_o=65536;
   default:if(offset>=12'd32 && offset<=12'd64) rdata_o=cfg_q[4'((offset-12'd32)>>2)];
  endcase
 end

 always_comb begin
  validation_error=0;
  allow_a=0;allow_b=0;allow_c=0;
  for(integer i=0;i<3;i++) if(ram_region_valid_i[i]) begin
   if(a_o>=ram_first_i[64*i+:64] && a_last_v2<=ram_last_i[64*i+:64]) allow_a=1;
   if(b_o>=ram_first_i[64*i+:64] && b_last_v2<=ram_last_i[64*i+:64]) allow_b=1;
   if(c_o>=ram_first_i[64*i+:64] && c_last_v2<=ram_last_i[64*i+:64]) allow_c=1;
  end
  if(dim_bad_v2_q || action_total_v2_q>20'd65536) validation_error=1;
  else if(a_o[2:0]!=0) validation_error=2;
  else if(a_sum_v2_q[64]) validation_error=3;
  else if(b_o[2:0]!=0) validation_error=2;
  else if(b_sum_v2_q[64]) validation_error=3;
  else if(c_o[2:0]!=0) validation_error=2;
  else if(c_sum_v2_q[64]) validation_error=3;
  else if((a_o<=b_last_v2 && b_o<=a_last_v2) ||
          (a_o<=c_last_v2 && c_o<=a_last_v2) || (b_o<=c_last_v2 && c_o<=b_last_v2)) validation_error=4;
  else if(dma_addr_bits_i==0 || dma_addr_bits_i>64 ||
      (dma_addr_bits_i<64 && (a_last_v2>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && (b_last_v2>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && (c_last_v2>>dma_addr_bits_i)!=0) ||
      !allow_a || !allow_b || !allow_c) validation_error=9;
 end

 wire start_req_w = fire && write_i && offset==12'd4 && wdata_i==32'd1 && phase_q==IDLE && !isolate_i;
 wire srst_req_w  = fire && write_i && offset==12'd4 && wdata_i==32'd2 && phase_q!=HOLD;
 wire engine_busy_retiring_w = job_done_i || job_error_i || reset_ack_i;
 wire val2_launch_w = (phase_q==VAL2) && (validation_error==0) && !isolate_i && !iso_seen_q &&
                      !srst_req_w && !fault_i && !recovery_ack_i;

 always_comb begin
  phase_d=phase_q;irq_en_d=irq_en_q;irq_d=irq_q;err_d=err_q;reject_d=reject_q;
  jobs_d=jobs_q;count_d=count_q;index_d=index_q;
  for(integer i=0;i<9;i++) cfg_d[i]=cfg_q[i];

  // Pipeline progression for (VAL_WG1 -> VAL_WG2 ->) VAL1 -> VAL2 -> ERROR / QUIESCE / BUSY:
  // - Never silently drop an accepted job back to IDLE on isolate_i during validation.
  // - Invalid jobs still report ERROR (matching 1-cycle P4 CSR priority).
  // - Valid jobs isolated during validation enter QUIESCE (STATUS=9) without pulsing start_o,
  //   holding ownership until RECOVER (recovery_ack_i) or non-isolated SOFT_RESET.
  if(phase_q==VAL_WG1) begin
   phase_d=VAL_WG2;
  end else if(phase_q==VAL_WG2) begin
   phase_d=VAL1;
  end else if(phase_q==VAL1) begin
   phase_d=VAL2;
  end else if(phase_q==VAL2) begin
   if(validation_error!=0) begin
    phase_d=ERROR;err_d=validation_error;irq_d=irq_d|32'd2;
   end else if(isolate_i || iso_seen_q) begin
    phase_d=QUIESCE;jobs_d=jobs_q+32'd1;count_d=32'(action_total_v2_q);
   end else begin
    phase_d=BUSY;jobs_d=jobs_q+32'd1;count_d=32'(action_total_v2_q);
   end
  end

  if(fire && write_i) begin
   if(offset>=12'd32 && offset<=12'd64) cfg_d[4'((offset-12'd32)>>2)]=wdata_i;
   case(offset)
    12'd4:begin
     if(wdata_i==32'd1) begin
      if(phase_q!=IDLE || isolate_i) reject_d=reject_q|32'd1;
      else begin
       index_d=0;count_d=0;phase_d=(wg_en_i || pk_en_i) ? VAL_WG1 : VAL1;
      end
     end
     if(wdata_i==32'd2 && phase_q!=HOLD) begin
      if(((phase_q==BUSY || (phase_q==QUIESCE && (engine_started_q || isolate_i))) && !engine_busy_retiring_w) ||
         ((phase_q==VAL_WG1 || phase_q==VAL_WG2 || phase_q==VAL1 || (phase_q==VAL2 && validation_error==0)) && (isolate_i || iso_seen_q))) begin
       phase_d=QUIESCE;
      end else begin
       phase_d=IDLE;irq_en_d=0;irq_d=0;err_d=0;reject_d=0;jobs_d=0;count_d=0;index_d=0;
       for(integer i=0;i<9;i++) cfg_d[i]=0;
      end
     end
    end
    12'd12:irq_en_d=wdata_i;
    12'd16:begin
     irq_d=irq_d & ~wdata_i;
     if((phase_q==DONE && (irq_d&32'd1)==0) || (phase_q==ERROR && (irq_d&32'd2)==0)) begin
      phase_d=IDLE;count_d=0;index_d=0;err_d=0;
     end
    end
    12'd24:reject_d=reject_q & ~wdata_i;
    default:begin end
   endcase
  end

  if(stage_advance_i) index_d=index_q+32'd1;
  if(isolate_i && phase_q==BUSY) phase_d=QUIESCE;
  if(job_done_i && !(srst_req_w && (phase_q==BUSY || phase_q==QUIESCE))) begin phase_d=DONE;irq_d=irq_d|32'd1;end
  if(job_error_i && !(srst_req_w && (phase_q==BUSY || phase_q==QUIESCE))) begin phase_d=ERROR;err_d=engine_error_i;irq_d=irq_d|32'd2;end
  if(fault_i || phase_q==HOLD) begin phase_d=HOLD;err_d=fault_i?engine_error_i:err_q;irq_d=irq_d|32'd2;end
  if(reset_ack_i || recovery_ack_i) begin
   phase_d=IDLE;irq_en_d=0;irq_d=0;err_d=0;reject_d=0;jobs_d=0;count_d=0;index_d=0;
   for(integer i=0;i<9;i++) cfg_d[i]=0;
  end
 end

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   phase_q<=IDLE;irq_en_q<=0;irq_q<=0;err_q<=0;reject_q<=0;jobs_q<=0;count_q<=0;index_q<=0;
   start_o<=0;soft_reset_q<=0;iso_seen_q<=0;engine_started_q<=0;
   m_o<=0;n_o<=0;k_o<=0;a_o<=0;b_o<=0;c_o<=0;a_broadcast_o<=0;cnn_int8_o<=0;vgu_en_o<=0;vgu_relu_o<=0;
   wg_en_o<=0;wg_w_o<=0;wg_h_o<=0;wg_cin_o<=0;wg_wout_o<=0;wg_pad_o<=0;wg_row_bytes_o<=0;wg_sts_reason_o<=0;
   wg_hw_prod_q<=0;wg_hout_q<=0;wg_bad_geom_q<=0;wg_bad_cap_q<=0;
   wg_a_last_off_q<=0;wg_reason_v1_q<=0;wg_reason_v2_q<=0;
   pk_en_o<=0;pk_wout_o<=0;pk_row_words_o<=0;pk_sts_reason_o<=0;
   pk_hout_q<=0;pk_op_q<=0;pk_prod_q<=0;pk_bad_mode_q<=0;pk_bad_op_q<=0;pk_bad_geom_q<=0;
   pk_c_last_q<=0;pk_reason_q<=0;
   tiles_v1_q<=0;a_tiles_v1_q<=0;chunks_v1_q<=0;apt_v1_q<=0;dim_bad_v1_q<=0;
   dim_bad_v2_q<=0;action_total_v2_q<=0;a_sum_v2_q<=0;b_sum_v2_q<=0;c_sum_v2_q<=0;
   for(integer i=0;i<9;i++) cfg_q[i]<=0;
  end else begin
   phase_q<=phase_d;irq_en_q<=irq_en_d;irq_q<=irq_d;err_q<=err_d;reject_q<=reject_d;
   jobs_q<=jobs_d;count_q<=count_d;index_q<=index_d;
   for(integer i=0;i<9;i++) cfg_q[i]<=cfg_d[i];

   soft_reset_q <= srst_req_w && (phase_q==BUSY || (phase_q==QUIESCE && engine_started_q)) &&
                   !engine_busy_retiring_w && !fault_i;

   if(start_req_w) iso_seen_q <= 1'b0;
   else if((phase_q==VAL_WG1 || phase_q==VAL_WG2 || phase_q==VAL1) && isolate_i) iso_seen_q <= 1'b1;
   else if(phase_d!=VAL_WG1 && phase_d!=VAL_WG2 && phase_d!=VAL1 && phase_d!=VAL2) iso_seen_q <= 1'b0;

   if(val2_launch_w) engine_started_q <= 1'b1;
   else if(phase_d!=BUSY && phase_d!=QUIESCE && phase_d!=HOLD) engine_started_q <= 1'b0;

   // Drop captured PK geometry once the job is over (DONE/ERROR acknowledged, reset or recovery);
   // registered phase only, so the VAL2 comparators stay off these enables. A START below overrides.
   if(phase_q==IDLE) begin
    pk_en_o<=1'b0;pk_wout_o<=8'd0;pk_hout_q<=8'd0;pk_op_q<=2'd0;pk_row_words_o<=9'd0;
   end

   // Stage 0 -> VAL_WG1 / VAL1 capture (owner_o is guaranteed 0 while phase_q==IDLE)
   if(start_req_w) begin
    m_o<=cfg_q[6];n_o<=cfg_q[7];k_o<=cfg_q[8];
    a_o<=abase_w;b_o<=bbase_w;c_o<=cbase_w;
    a_broadcast_o<=a_broadcast_i;
    cnn_int8_o<=cnn_int8_i;
    vgu_en_o<=vgu_en_i;
    vgu_relu_o<=vgu_relu_i;
    wg_en_o<=wg_en_i;
    wg_w_o<=wg_w_i;
    wg_h_o<=wg_h_i;
    wg_cin_o<=wg_cin_i;
    wg_pad_o<=wg_pad_i;
    pk_en_o<=pk_en_i;
    pk_wout_o<=pk_wout_i;
    pk_hout_q<=pk_hout_i;
    pk_op_q<=pk_op_i;
    pk_sts_reason_o<=3'd0;
    pk_reason_q<=3'd0;
    wg_sts_reason_o<=2'd0;
    wg_reason_v1_q<=2'd0;
    wg_reason_v2_q<=2'd0;
    tiles_v1_q<=tiles_w;
    a_tiles_v1_q<=a_tiles_w;
    chunks_v1_q<=chunks_w;
    apt_v1_q<=apt_w;
    dim_bad_v1_q<=dim_bad_w || (cnn_int8_i && vgu_en_i) ||
                   (cnn_int8_i && (cfg_q[6]!=32'd676 || cfg_q[7]!=32'd8 || cfg_q[8]!=32'd9)) ||
                   (vgu_en_i && (cfg_q[7]>32'd32 || vgu_param_bad_w));
   end

   // WG-only validation stages (VAL_WG1 -> VAL_WG2 -> VAL1)
   if(phase_q==VAL_WG1) begin
    wg_hw_prod_q<=wg_hw_prod_w;
    wg_row_bytes_o<=wg_row_bytes_w;
    wg_wout_o<=wg_wout_w;
    wg_hout_q<=wg_hout_w;
    wg_bad_geom_q<=(wg_h_o == 8'd0 || wg_w_o == 8'd0 || wg_cin_o == 8'd0 || !wg_hout_ok_w || !wg_wout_ok_w);
    wg_bad_cap_q<=(wg_row_words_w > 11'd16);
    pk_prod_q<=16'(pk_hout_q) * 16'(pk_wout_o);
    pk_bad_mode_q<=!vgu_en_o || cnn_int8_o;
    pk_bad_op_q<=(pk_op_q != 2'd0);
    pk_bad_geom_q<=pk_hout_q[0] || pk_wout_o[0] || pk_hout_q < 8'd2 || pk_wout_o < 8'd8 || pk_wout_o > 8'd128;
   end
   if(phase_q==VAL_WG2) begin
    wg_a_last_off_q<=wg_a_last_w;
    wg_reason_v1_q<=wg_reason_w;
    pk_c_last_q<={pk_m_nt_w,1'b0} - 13'd1;
    pk_row_words_o<=pk_row_words_w;
    pk_reason_q<=pk_reason_w;
    dim_bad_v1_q<=dim_bad_v1_q || (wg_en_o && wg_reason_w != 2'd0) || (pk_reason_w != 3'd0);
   end

   // VAL1 -> VAL2 capture
   if(phase_q==VAL1) begin
    dim_bad_v2_q<=dim_bad_v1_q;
    action_total_v2_q<=action_total_v1_w;
    a_sum_v2_q<=a_sum_v1_w;
    b_sum_v2_q<=b_sum_v1_w;
    c_sum_v2_q<=c_sum_v1_w;
    wg_reason_v2_q<=wg_en_o ? wg_reason_v1_q : 2'd0;
   end

   // Record WG geometry reason on VAL2 rejection; clear on soft/hard recovery
   if(phase_q==VAL2 && validation_error!=0) begin
    wg_sts_reason_o<=wg_reason_v2_q;
    pk_sts_reason_o<=pk_reason_q;
   end
   if(reset_ack_i || recovery_ack_i || (srst_req_w && phase_d==IDLE)) begin
    wg_sts_reason_o<=2'd0;
    pk_sts_reason_o<=3'd0;
   end

   // VAL2 -> BUSY emits single-cycle start_o pulse (only when valid and neither isolated nor aborted)
   start_o <= val2_launch_w;
  end
 end
endmodule
