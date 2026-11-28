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
 output wire [31:0] monitor_status_o,monitor_error_o,monitor_pending_o,monitor_mask_o,monitor_reject_o
);
 localparam logic [2:0] IDLE=0,BUSY=1,DONE=2,ERROR=3,QUIESCE=4,HOLD=5;
 logic [2:0] phase_q,phase_d;
 logic [31:0] cfg_q[0:8],cfg_d[0:8];
 logic [31:0] irq_en_q,irq_en_d,irq_q,irq_d,err_q,err_d,reject_q,reject_d;
 logic [31:0] jobs_q,jobs_d,count_q,count_d,index_q,index_d;
 logic [63:0] abase,bbase,cbase,a_last,b_last,c_last;
 // Shape arithmetic is meaningful only after the full 32-bit dimension
 // checks below. Invalid high bits must never alias into an accepted job.
 // Legal maxima: ceil(M/8)=128, ceil(N/8)=32, ceil(K/64)=64.
 logic [7:0] m_tiles;
 logic [5:0] n_tiles;
 logic [12:0] tiles;
 logic [6:0] chunks;
 logic [7:0] actions_per_tile;
 logic [19:0] action_total;
 logic [18:0] tile_chunks;
 logic [27:0] ab_bytes,ab_last_offset;
 logic [20:0] c_bytes,c_last_offset;
 logic [64:0] a_sum,b_sum,c_sum;
 logic [31:0] validation_error,status_word;
 logic [63:0] offset;logic decoded,legal_write,fire;
 logic allow_a,allow_b,allow_c;
 logic [63:0] dma_last;

 function automatic logic span_overflow(input logic [63:0] base,
                                         input logic [27:0] bytes);
  span_overflow=65'(bytes)>({1'b1,64'b0}-{1'b0,base});
 endfunction
 function automatic logic span_fits(input logic [63:0] base,last,
                                     input logic [27:0] bytes);
  span_fits=base<=last && 65'(bytes)<=({1'b0,last}-{1'b0,base}+65'd1);
 endfunction
 function automatic logic spans_overlap(input logic [63:0] x,y,
                                         input logic [27:0] xbytes,ybytes);
  spans_overlap=x<=y ? ({1'b0,y}-{1'b0,x}<65'(xbytes)) :
                      ({1'b0,x}-{1'b0,y}<65'(ybytes));
 endfunction

 assign offset=addr_i-BASE;
 assign decoded=offset<=96 && offset[1:0]==0;
 assign ready_o=1;
 assign monitor_status_o=status_word;assign monitor_error_o=err_q;assign monitor_pending_o=irq_q;
 assign monitor_mask_o=irq_en_q;assign monitor_reject_o=reject_q;
 assign idle_o=phase_q==IDLE;
 assign busy_o=phase_q==BUSY || phase_q==QUIESCE || phase_q==HOLD;
 assign quiesce_o=phase_q==QUIESCE || phase_q==HOLD;
 assign fault_hold_o=phase_q==HOLD;
 assign irq_o=|(irq_en_q & irq_q);
 assign job_id_o=jobs_q;assign action_count_o=count_q;assign action_index_o=index_q;
 assign fire=valid_i && !error_o;
 assign soft_reset_o=fire && write_i && offset==4 && wdata_i==2;
 always_comb begin
  case(phase_q)
   IDLE:status_word=16;BUSY:status_word=1;DONE:status_word=2;ERROR:status_word=4;
   default:status_word=9;
  endcase
  legal_write=0;
  if(decoded && wstrb_i==15) begin
   if(offset>=32 && offset<=64) legal_write=phase_q==IDLE;
   else case(offset)
    4:legal_write=wdata_i<=2;
    12,16:legal_write=wdata_i<=3;
    24:legal_write=wdata_i<=1;
    default:legal_write=0;
   endcase
  end
  error_o=valid_i && (!decoded || (write_i && !legal_write));
  rdata_o=0;
  if(decoded) case(offset)
   0:rdata_o=32'h4e505530;4:rdata_o=0;8:rdata_o=status_word;
   12:rdata_o=irq_en_q;16:rdata_o=irq_q;20:rdata_o=err_q;24:rdata_o=reject_q;
   28:rdata_o=32'h00010000;
   68:rdata_o=index_q;72:rdata_o=count_q;76:rdata_o=jobs_q;
   80:rdata_o=15;84:rdata_o=1024;88:rdata_o=256;92:rdata_o=4096;96:rdata_o=65536;
   default:if(offset>=32 && offset<=64) rdata_o=cfg_q[4'((offset-32)>>2)];
  endcase
 end
 always_comb begin
  abase={cfg_q[1],cfg_q[0]};bbase={cfg_q[3],cfg_q[2]};cbase={cfg_q[5],cfg_q[4]};
  // Quotient plus a tail bit avoids wide add-before-shift carry chains.
  m_tiles=cfg_q[6][10:3]+8'(|cfg_q[6][2:0]);
  n_tiles=cfg_q[7][8:3]+6'(|cfg_q[7][2:0]);
  chunks=cfg_q[8][12:6]+7'(|cfg_q[8][5:0]);
  tiles=13'(m_tiles)*13'(n_tiles);
  actions_per_tile=(8'(chunks)<<1)+8'(chunks)+8'd2;
  action_total=20'(tiles)*20'(actions_per_tile);
  tile_chunks=19'(tiles)*19'(chunks);
  // These bounds include all in-range dimensions, even jobs over the action
  // cap: A/B <= 2^27 bytes, C <= 2^20 bytes. No accepted-job-only shortcut.
  ab_bytes={tile_chunks,9'b0};c_bytes={tiles,8'b0};
  ab_last_offset=ab_bytes-28'd1;c_last_offset=c_bytes-21'd1;
  // Keep uint64 address semantics. Carry-out detects overflow; reuse the
  // same inclusive ends for overlap, address width and RAM allowlist checks.
  a_sum={1'b0,abase}+65'(ab_last_offset);
  b_sum={1'b0,bbase}+65'(ab_last_offset);
  c_sum={1'b0,cbase}+65'(c_last_offset);
  a_last=a_sum[63:0];b_last=b_sum[63:0];c_last=c_sum[63:0];
  dma_last=64'((65'd1<<dma_addr_bits_i)-65'd1);
  validation_error=0;
  allow_a=0;allow_b=0;allow_c=0;
  for(integer i=0;i<3;i++) if(ram_region_valid_i[i]) begin
   if(abase>=ram_first_i[64*i+:64] && span_fits(abase,ram_last_i[64*i+:64],ab_bytes)) allow_a=1;
   if(bbase>=ram_first_i[64*i+:64] && span_fits(bbase,ram_last_i[64*i+:64],ab_bytes)) allow_b=1;
   if(cbase>=ram_first_i[64*i+:64] && span_fits(cbase,ram_last_i[64*i+:64],28'(c_bytes))) allow_c=1;
  end
  if(cfg_q[6]==0 || cfg_q[6]>1024 || cfg_q[7]==0 || cfg_q[7]>256 || cfg_q[8]==0 || cfg_q[8]>4096 || action_total>20'd65536) validation_error=1;
  else if(abase[2:0]!=0) validation_error=2;
  else if(span_overflow(abase,ab_bytes)) validation_error=3;
  else if(bbase[2:0]!=0) validation_error=2;
  else if(span_overflow(bbase,ab_bytes)) validation_error=3;
  else if(cbase[2:0]!=0) validation_error=2;
  else if(span_overflow(cbase,28'(c_bytes))) validation_error=3;
  else if(spans_overlap(abase,bbase,ab_bytes,ab_bytes) ||
          spans_overlap(abase,cbase,ab_bytes,28'(c_bytes)) || spans_overlap(bbase,cbase,ab_bytes,28'(c_bytes))) validation_error=4;
  else if(dma_addr_bits_i==0 || dma_addr_bits_i>64 ||
      (dma_addr_bits_i<64 && !span_fits(abase,dma_last,ab_bytes)) ||
      (dma_addr_bits_i<64 && !span_fits(bbase,dma_last,ab_bytes)) ||
      (dma_addr_bits_i<64 && !span_fits(cbase,dma_last,28'(c_bytes))) ||
      !allow_a || !allow_b || !allow_c) validation_error=9;
 end
 always_comb begin
  phase_d=phase_q;irq_en_d=irq_en_q;irq_d=irq_q;err_d=err_q;reject_d=reject_q;
  jobs_d=jobs_q;count_d=count_q;index_d=index_q;
  for(integer i=0;i<9;i++) cfg_d[i]=cfg_q[i];
  if(fire && write_i) begin
   if(offset>=32 && offset<=64) cfg_d[4'((offset-32)>>2)]=wdata_i;
   case(offset)
    4:begin
     if(wdata_i==1) begin
      if(phase_q!=IDLE || isolate_i) reject_d=reject_q|1;
      else begin
       index_d=0;count_d=0;
       if(validation_error!=0) begin phase_d=ERROR;err_d=validation_error;irq_d=irq_d|2;end
       else begin phase_d=BUSY;jobs_d=jobs_q+1;count_d=32'(action_total);end
      end
     end
     if(wdata_i==2 && phase_q!=HOLD) begin
      if(busy_o) phase_d=QUIESCE;
      else begin
       phase_d=IDLE;irq_en_d=0;irq_d=0;err_d=0;reject_d=0;jobs_d=0;count_d=0;index_d=0;
       for(integer i=0;i<9;i++) cfg_d[i]=0;
      end
     end
    end
    12:irq_en_d=wdata_i;
    16:begin
     irq_d=irq_d & ~wdata_i;
     if((phase_q==DONE && (irq_d&1)==0) || (phase_q==ERROR && (irq_d&2)==0)) begin phase_d=IDLE;count_d=0;index_d=0;err_d=0;end
    end
    24:reject_d=reject_q & ~wdata_i;
    default:begin end
   endcase
  end
  if(stage_advance_i) index_d=index_q+1;
  if(isolate_i && phase_q==BUSY) phase_d=QUIESCE;
  if(job_done_i) begin phase_d=DONE;irq_d=irq_d|1;end
  if(job_error_i) begin phase_d=ERROR;err_d=engine_error_i;irq_d=irq_d|2;end
  if(fault_i || phase_q==HOLD) begin phase_d=HOLD;err_d=fault_i?engine_error_i:err_q;irq_d=irq_d|2;end
  if(reset_ack_i || recovery_ack_i) begin
   phase_d=IDLE;irq_en_d=0;irq_d=0;err_d=0;reject_d=0;jobs_d=0;count_d=0;index_d=0;
   for(integer i=0;i<9;i++) cfg_d[i]=0;
  end
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   phase_q<=IDLE;irq_en_q<=0;irq_q<=0;err_q<=0;reject_q<=0;jobs_q<=0;count_q<=0;index_q<=0;
   start_o<=0;m_o<=0;n_o<=0;k_o<=0;a_o<=0;b_o<=0;c_o<=0;
   for(integer i=0;i<9;i++) cfg_q[i]<=0;
  end else begin
   phase_q<=phase_d;irq_en_q<=irq_en_d;irq_q<=irq_d;err_q<=err_d;reject_q<=reject_d;
   jobs_q<=jobs_d;count_q<=count_d;index_q<=index_d;
   for(integer i=0;i<9;i++) cfg_q[i]<=cfg_d[i];
   start_o<=fire && write_i && offset==4 && wdata_i==1 && phase_q==IDLE && !isolate_i && validation_error==0;
   if(fire && write_i && offset==4 && wdata_i==1 && phase_q==IDLE && !isolate_i && validation_error==0) begin
    m_o<=cfg_q[6];n_o<=cfg_q[7];k_o<=cfg_q[8];a_o<=abase;b_o<=bbase;c_o<=cbase;
   end
  end
 end
endmodule
