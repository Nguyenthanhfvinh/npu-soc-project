module proof(input wire [31:0] m,n,k);
 wire [31:0] cfg_q[0:8];assign cfg_q[6]=m;assign cfg_q[7]=n;assign cfg_q[8]=k;
 reg [7:0] m_tiles;reg [5:0] n_tiles;reg [6:0] chunks;
 always @* begin
   m_tiles=cfg_q[6][10:3]+8'(|cfg_q[6][2:0]);
  n_tiles=cfg_q[7][8:3]+6'(|cfg_q[7][2:0]);
  chunks=cfg_q[8][12:6]+7'(|cfg_q[8][5:0]);
 if(m>=1 && m<=1024) assert(64'(m_tiles)==((64'(m)+7)>>3));
 if(n>=1 && n<=256) assert(64'(n_tiles)==((64'(n)+7)>>3));
 if(k>=1 && k<=4096) assert(64'(chunks)==((64'(k)+63)>>6));
 end
 endmodule
