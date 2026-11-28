// 8x8 systolic PE array with per-row distributed control enables to bound CE/flush fanout.
module npu_array (
 input logic clk_i,rst_ni,
 input logic [7:0] ce_row_i,flush_row_i,clear_acc_row_i,
 input logic [63:0] a_i,b_i,input logic [7:0] av_i,bv_i,
 output wire [2047:0] accumulators_o
);
 wire [511:0] ap,bp;wire [63:0] av,bv;
 for(genvar r=0;r<8;r++) begin:rows
  for(genvar c=0;c<8;c++) begin:cols
   wire [7:0] ax,bx;wire avx,bvx;
   if(c==0) begin assign ax=a_i[r*8+:8];assign avx=av_i[r];end
   else begin assign ax=ap[(r*8+c-1)*8+:8];assign avx=av[r*8+c-1];end
   if(r==0) begin assign bx=b_i[c*8+:8];assign bvx=bv_i[c];end
   else begin assign bx=bp[((r-1)*8+c)*8+:8];assign bvx=bv[(r-1)*8+c];end
   npu_pe pe(.clk_i,.rst_ni,.ce_i(ce_row_i[r]),.flush_i(flush_row_i[r]),.clear_acc_i(clear_acc_row_i[r]),
    .a_i(ax),.b_i(bx),.av_i(avx),.bv_i(bvx),
    .a_o(ap[(r*8+c)*8+:8]),.b_o(bp[(r*8+c)*8+:8]),.av_o(av[r*8+c]),.bv_o(bv[r*8+c]),
    .acc_o(accumulators_o[(r*8+c)*32+:32]));
  end
 end
endmodule
