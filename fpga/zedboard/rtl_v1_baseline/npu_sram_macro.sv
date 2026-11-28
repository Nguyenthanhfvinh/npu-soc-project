// 1R1W Block RAM wrapper for Zynq-7000 (TECH=0 behavioral block inference -> RAMB36E1).
module npu_sram_macro #(parameter integer WORDS=64, AW=$clog2(WORDS), TECH=0) (
 input wire clk_i,we_i,input wire [AW-1:0] waddr_i,input wire [63:0] wdata_i,input wire [7:0] wmask_i,
 input wire rce_i,re_i,input wire [AW-1:0] raddr_i,output wire [63:0] rdata_o
);
 (* ram_style="block" *) logic [63:0] memory[0:WORDS-1];
 logic [63:0] read_q;
 always_ff @(posedge clk_i) begin
  if(we_i) for(integer b=0;b<8;b++) if(wmask_i[b]) memory[waddr_i][8*b+:8]<=wdata_i[8*b+:8];
  if(rce_i && re_i) read_q<=memory[raddr_i];
 end
 assign rdata_o=read_q;
`ifndef SYNTHESIS
 SVA_SRAM_collision: assert property (@(posedge clk_i) !(we_i && rce_i && re_i && waddr_i==raddr_i));
 SVA_SRAM_CE: assert property (@(posedge clk_i) !rce_i |=> $stable(rdata_o));
`endif
endmodule
