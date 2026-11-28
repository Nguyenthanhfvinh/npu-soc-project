// Direction 2: Ping-Pong Double-Buffered Scratchpad SRAM (2 x 64x64b = 1024 B).
// Allows DMA write (we_i on wr_bank_i) to execute simultaneously with Compute read (re_i on rd_bank_i)
// with zero port contention.
module npu_scratchpad_pingpong #(
 parameter integer WORDS = 64,
 parameter integer AW = $clog2(WORDS),
 parameter integer TECH = 0
) (
 input  logic          clk_i,
 input  logic          rst_ni,
 input  logic          wr_bank_i,
 input  logic          we_i,
 input  logic [AW-1:0] waddr_i,
 input  logic [63:0]   wdata_i,
 input  logic          rd_bank_i,
 input  logic          ce_i,
 input  logic          re_i,
 input  logic [AW-1:0] raddr_i,
 output logic [63:0]   rdata_o,
 output logic          rvalid_o
);
 wire [63:0] rdata_b0, rdata_b1;
 wire        rvalid_b0, rvalid_b1;
 logic       rd_bank_q;

 npu_scratchpad #(.WORDS(WORDS), .AW(AW), .TECH(TECH)) bank0 (
  .clk_i,
  .rst_ni,
  .we_i(we_i && !wr_bank_i),
  .waddr_i,
  .wdata_i,
  .ce_i(ce_i && !rd_bank_i),
  .re_i(re_i && !rd_bank_i),
  .raddr_i,
  .rdata_o(rdata_b0),
  .rvalid_o(rvalid_b0)
 );

 npu_scratchpad #(.WORDS(WORDS), .AW(AW), .TECH(TECH)) bank1 (
  .clk_i,
  .rst_ni,
  .we_i(we_i && wr_bank_i),
  .waddr_i,
  .wdata_i,
  .ce_i(ce_i && rd_bank_i),
  .re_i(re_i && rd_bank_i),
  .raddr_i,
  .rdata_o(rdata_b1),
  .rvalid_o(rvalid_b1)
 );

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) rd_bank_q <= 1'b0;
  else if (ce_i && re_i) rd_bank_q <= rd_bank_i;
 end

 assign rdata_o  = rd_bank_q ? rdata_b1 : rdata_b0;
 assign rvalid_o = rd_bank_q ? rvalid_b1 : rvalid_b0;
endmodule
