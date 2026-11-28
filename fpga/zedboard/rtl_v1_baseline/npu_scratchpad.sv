module npu_scratchpad #(parameter integer WORDS=64,parameter integer AW=$clog2(WORDS),parameter integer TECH=0) (
 input logic clk_i,rst_ni,sync_clear_i,we_i,input logic [AW-1:0] waddr_i,input logic [63:0] wdata_i,
 input logic ce_i,re_i,input logic [AW-1:0] raddr_i,
 output logic [63:0] rdata_o,output logic rvalid_o
);
 wire [63:0] macro_data;logic visible_q;
 npu_sram_macro #(.WORDS(WORDS),.TECH(TECH)) macro_ram(.clk_i,.we_i(we_i && rst_ni && !sync_clear_i),.waddr_i,.wdata_i,.wmask_i(8'hff),
  .rce_i(ce_i && rst_ni),.re_i,.raddr_i,.rdata_o(macro_data));
 assign rdata_o=visible_q?macro_data:64'b0;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin rvalid_o<=0;visible_q<=0;end
  else if(sync_clear_i) begin rvalid_o<=0;visible_q<=0;end
  else if(ce_i) begin rvalid_o<=re_i;if(re_i) visible_q<=1;end
 end
`ifndef SYNTHESIS
 SVA_07_RAM_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !ce_i && !sync_clear_i |=> $stable({rdata_o,rvalid_o}));
`endif
endmodule
