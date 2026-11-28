module gold (
 input wire [31:0] m,input wire [31:0] n,input wire [31:0] k,
 input wire [27:0] ab_bytes_cut,input wire [20:0] c_bytes_cut,input wire [19:0] action_cut,input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i,
 output wire [31:0] code,actions);
  localparam logic [2:0] IDLE=0,BUSY=1,DONE=2,ERROR=3,QUIESCE=4,HOLD=5;
 logic [2:0] phase_q,phase_d;
 wire [31:0] cfg_q[0:8];
 logic [31:0] irq_en_q,irq_en_d,irq_q,irq_d,err_q,err_d,reject_q,reject_d;
 logic [31:0] jobs_q,jobs_d,count_q,count_d,index_q,index_d;
 logic [63:0] abase,bbase,cbase,alen,blen,clen,tiles,chunks;
 logic [31:0] validation_error,status_word;
 logic [63:0] offset;logic decoded,legal_write,fire;
 logic allow_a,allow_b,allow_c;

 assign cfg_q[0]=a[31:0];assign cfg_q[1]=a[63:32];
 assign cfg_q[2]=b[31:0];assign cfg_q[3]=b[63:32];
 assign cfg_q[4]=c[31:0];assign cfg_q[5]=c[63:32];
 assign cfg_q[6]=32'(m);assign cfg_q[7]=32'(n);assign cfg_q[8]=32'(k);
  always_comb begin
  abase={cfg_q[1],cfg_q[0]};bbase={cfg_q[3],cfg_q[2]};cbase={cfg_q[5],cfg_q[4]};
  alen=64'(ab_bytes_cut);blen=alen;clen=64'(c_bytes_cut);validation_error=0;
  allow_a=0;allow_b=0;allow_c=0;
  for(integer i=0;i<3;i++) if(ram_region_valid_i[i]) begin
   if(abase>=ram_first_i[64*i+:64] && abase+alen-1<=ram_last_i[64*i+:64]) allow_a=1;
   if(bbase>=ram_first_i[64*i+:64] && bbase+blen-1<=ram_last_i[64*i+:64]) allow_b=1;
   if(cbase>=ram_first_i[64*i+:64] && cbase+clen-1<=ram_last_i[64*i+:64]) allow_c=1;
  end
  if(cfg_q[6]==0 || cfg_q[6]>1024 || cfg_q[7]==0 || cfg_q[7]>256 || cfg_q[8]==0 || cfg_q[8]>4096 || action_cut>20'd65536) validation_error=1;
  else if(abase[2:0]!=0) validation_error=2;
  else if(alen-1>~abase) validation_error=3;
  else if(bbase[2:0]!=0) validation_error=2;
  else if(blen-1>~bbase) validation_error=3;
  else if(cbase[2:0]!=0) validation_error=2;
  else if(clen-1>~cbase) validation_error=3;
  else if((abase<=bbase+blen-1 && bbase<=abase+alen-1) ||
          (abase<=cbase+clen-1 && cbase<=abase+alen-1) || (bbase<=cbase+clen-1 && cbase<=bbase+blen-1)) validation_error=4;
  else if(dma_addr_bits_i==0 || dma_addr_bits_i>64 ||
      (dma_addr_bits_i<64 && ((abase+alen-1)>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && ((bbase+blen-1)>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && ((cbase+clen-1)>>dma_addr_bits_i)!=0) ||
      !allow_a || !allow_b || !allow_c) validation_error=9;
 end

 assign code=validation_error;
 assign actions=validation_error==0?32'(action_cut):32'b0;
 endmodule

module narrow (
 input wire [31:0] m,input wire [31:0] n,input wire [31:0] k,
 input wire [27:0] ab_bytes_cut,input wire [20:0] c_bytes_cut,input wire [19:0] action_cut,input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i,
 output wire [31:0] code,actions);
  localparam logic [2:0] IDLE=0,BUSY=1,DONE=2,ERROR=3,QUIESCE=4,HOLD=5;
 logic [2:0] phase_q,phase_d;
 wire [31:0] cfg_q[0:8];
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

 assign cfg_q[0]=a[31:0];assign cfg_q[1]=a[63:32];
 assign cfg_q[2]=b[31:0];assign cfg_q[3]=b[63:32];
 assign cfg_q[4]=c[31:0];assign cfg_q[5]=c[63:32];
 assign cfg_q[6]=32'(m);assign cfg_q[7]=32'(n);assign cfg_q[8]=32'(k);
  always_comb begin
  abase={cfg_q[1],cfg_q[0]};bbase={cfg_q[3],cfg_q[2]};cbase={cfg_q[5],cfg_q[4]};
  // Quotient plus a tail bit avoids wide add-before-shift carry chains.
  ab_bytes=ab_bytes_cut;c_bytes=c_bytes_cut;
  ab_last_offset=ab_bytes-28'd1;c_last_offset=c_bytes-21'd1;
  // Keep uint64 address semantics. Carry-out detects overflow; reuse the
  // same inclusive ends for overlap, address width and RAM allowlist checks.
  a_sum={1'b0,abase}+65'(ab_last_offset);
  b_sum={1'b0,bbase}+65'(ab_last_offset);
  c_sum={1'b0,cbase}+65'(c_last_offset);
  a_last=a_sum[63:0];b_last=b_sum[63:0];c_last=c_sum[63:0];
  validation_error=0;
  allow_a=0;allow_b=0;allow_c=0;
  for(integer i=0;i<3;i++) if(ram_region_valid_i[i]) begin
   if(abase>=ram_first_i[64*i+:64] && a_last<=ram_last_i[64*i+:64]) allow_a=1;
   if(bbase>=ram_first_i[64*i+:64] && b_last<=ram_last_i[64*i+:64]) allow_b=1;
   if(cbase>=ram_first_i[64*i+:64] && c_last<=ram_last_i[64*i+:64]) allow_c=1;
  end
  if(cfg_q[6]==0 || cfg_q[6]>1024 || cfg_q[7]==0 || cfg_q[7]>256 || cfg_q[8]==0 || cfg_q[8]>4096 || action_cut>20'd65536) validation_error=1;
  else if(abase[2:0]!=0) validation_error=2;
  else if(a_sum[64]) validation_error=3;
  else if(bbase[2:0]!=0) validation_error=2;
  else if(b_sum[64]) validation_error=3;
  else if(cbase[2:0]!=0) validation_error=2;
  else if(c_sum[64]) validation_error=3;
  else if((abase<=b_last && bbase<=a_last) ||
          (abase<=c_last && cbase<=a_last) || (bbase<=c_last && cbase<=b_last)) validation_error=4;
  else if(dma_addr_bits_i==0 || dma_addr_bits_i>64 ||
      (dma_addr_bits_i<64 && (a_last>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && (b_last>>dma_addr_bits_i)!=0) ||
      (dma_addr_bits_i<64 && (c_last>>dma_addr_bits_i)!=0) ||
      !allow_a || !allow_b || !allow_c) validation_error=9;
 end

 assign code=validation_error;
 assign actions=validation_error==0?32'(action_cut):32'b0;
 endmodule
module proof(input wire [27:0] ab_bytes_cut,input wire [20:0] c_bytes_cut,input wire [19:0] action_cut,
 input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i);
 wire [31:0] g_code,g_actions,n_code,n_actions;
gold g(.m(32'd8),.n(32'd8),.k(32'd64),.ab_bytes_cut(ab_bytes_cut),.c_bytes_cut(c_bytes_cut),.action_cut(action_cut),.a(a),.b(b),.c(c),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i),.code(g_code),.actions(g_actions));
narrow n1(.m(32'd8),.n(32'd8),.k(32'd64),.ab_bytes_cut(ab_bytes_cut),.c_bytes_cut(c_bytes_cut),.action_cut(action_cut),.a(a),.b(b),.c(c),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i),.code(n_code),.actions(n_actions));
always @* begin
 assume(ab_bytes_cut>0 && ab_bytes_cut<=28'd134217728 && ab_bytes_cut[8:0]==0);
 assume(c_bytes_cut>0 && c_bytes_cut<=21'd1048576 && c_bytes_cut[7:0]==0);
 assert(g_code==n_code);assert(g_actions==n_actions);
 end
 endmodule
