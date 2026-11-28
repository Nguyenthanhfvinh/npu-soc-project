// 1R1W: TECH=1 explicitly maps to UltraScale+ RAMB36E2 SDP, DO_REG=0.
// Storage is not reset; caller resets validity/ownership, not SRAM contents.
module npu_sram_macro #(parameter integer WORDS=64, AW=$clog2(WORDS), TECH=0) (
 input wire clk_i,we_i,input wire [AW-1:0] waddr_i,input wire [63:0] wdata_i,input wire [7:0] wmask_i,
 input wire rce_i,re_i,input wire [AW-1:0] raddr_i,output wire [63:0] rdata_o
);
 generate if(TECH==1) begin:mapped
  wire [31:0] low,high;
  RAMB36E2 #(.READ_WIDTH_A(72),.READ_WIDTH_B(0),.WRITE_WIDTH_A(0),.WRITE_WIDTH_B(72),
    .DOA_REG(0),.DOB_REG(0),.CLOCK_DOMAINS("COMMON"),.WRITE_MODE_A("NO_CHANGE"),.WRITE_MODE_B("NO_CHANGE")) macro_cell (
    .CLKARDCLK(clk_i),.CLKBWRCLK(clk_i),.ADDRARDADDR({{(9-AW){1'b0}},raddr_i,6'b0}),
    .ADDRBWRADDR({{(9-AW){1'b0}},waddr_i,6'b0}),.ENARDEN(rce_i && re_i),.ENBWREN(we_i),
    .DINADIN(wdata_i[31:0]),.DINBDIN(wdata_i[63:32]),.DINPADINP(4'b0),.DINPBDINP(4'b0),
    .DOUTADOUT(low),.DOUTBDOUT(high),.WEA(4'b0),.WEBWE(wmask_i),
    .REGCEAREGCE(1'b1),.REGCEB(1'b1),.RSTRAMARSTRAM(1'b0),.RSTRAMB(1'b0),.RSTREGARSTREG(1'b0),.RSTREGB(1'b0),
    .SLEEP(1'b0),.INJECTDBITERR(1'b0),.INJECTSBITERR(1'b0),.ECCPIPECE(1'b0),.ADDRENA(1'b1),.ADDRENB(1'b1),
    .CASDIMUXA(1'b0),.CASDIMUXB(1'b0),.CASDINA(32'b0),.CASDINB(32'b0),.CASDINPA(4'b0),.CASDINPB(4'b0),
    .CASDOMUXA(1'b0),.CASDOMUXB(1'b0),.CASDOMUXEN_A(1'b0),.CASDOMUXEN_B(1'b0),.CASINDBITERR(1'b0),.CASINSBITERR(1'b0),
    .CASOREGIMUXA(1'b0),.CASOREGIMUXB(1'b0),.CASOREGIMUXEN_A(1'b0),.CASOREGIMUXEN_B(1'b0),
    .CASDOUTA(),.CASDOUTB(),.CASDOUTPA(),.CASDOUTPB(),.CASOUTDBITERR(),.CASOUTSBITERR(),
    .DBITERR(),.SBITERR(),.DOUTPADOUTP(),.DOUTPBDOUTP(),.ECCPARITY(),.RDADDRECC());
  assign rdata_o={high,low};
 end else begin:portable
  (* ram_style="block" *) logic [63:0] memory[0:WORDS-1];logic [63:0] read_q;
  always_ff @(posedge clk_i) begin
   if(we_i) for(integer b=0;b<8;b++) if(wmask_i[b]) memory[waddr_i][8*b+:8]<=wdata_i[8*b+:8];
   if(rce_i && re_i) read_q<=memory[raddr_i];
  end
  assign rdata_o=read_q;
 end endgenerate
`ifndef SYNTHESIS
 SVA_SRAM_collision: assert property (@(posedge clk_i) !(we_i && rce_i && re_i && waddr_i==raddr_i));
 SVA_SRAM_CE: assert property (@(posedge clk_i) !rce_i |=> $stable(rdata_o));
`endif
endmodule
