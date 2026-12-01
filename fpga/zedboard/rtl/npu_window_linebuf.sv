// 8-bank byte-enabled distributed-RAM (LUTRAM) line buffer for the direct 3x3 window generator.
// Geometry (B-D2): 8 banks (x mod 8) x 4 row slots (y mod 4) x 16 words/slot x 64 bits = 4 KiB.
// Each bank/byte-lane is a 64x8 simple-dual-port distributed RAM so every bank accepts an
// independent 6-bit write address, 8-bit byte write mask, and 6-bit read address per cycle.
// On read, all 8 banks share the 3-bit channel-byte offset (c mod 8), returning one byte per bank.
module npu_window_linebuf (
 input  logic              clk_i,
 input  logic [7:0][5:0]   waddr_i,
 input  logic [7:0][7:0]   wbe_i,
 input  logic [7:0][63:0]  wdata_i,
 input  logic [7:0][5:0]   raddr_i,
 input  logic [2:0]        rbyte_sel_i,
 output logic [7:0][7:0]   rdata_byte_o
);
 for (genvar b = 0; b < 8; b++) begin : gen_bank
  logic [7:0][7:0] bank_bytes;
  for (genvar k = 0; k < 8; k++) begin : gen_lane
   (* ram_style = "distributed" *) logic [7:0] mem [0:63];
   always_ff @(posedge clk_i) begin
    if (wbe_i[b][k]) begin
     mem[waddr_i[b]] <= wdata_i[b][8*k +: 8];
    end
   end
   assign bank_bytes[k] = mem[raddr_i[b]];
  end
  assign rdata_byte_o[b] = bank_bytes[rbyte_sel_i];
 end
endmodule
