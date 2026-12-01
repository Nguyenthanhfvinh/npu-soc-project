// 8-bank byte-enabled distributed-RAM (LUTRAM) line buffer for the direct 3x3 window generator.
// Geometry (B-D2): 8 banks (x mod 8) x 4 row slots (y mod 4) x 16 words/slot x 64 bits = 4 KiB.
// Write side targets one bank per cycle (shared 6-bit address, 8-bit byte mask, 64-bit data) to
// eliminate an 8x8 write crossbar; read side provides 8 independent 6-bit read addresses (one per
// bank) with a shared 3-bit channel-byte offset (c mod 8), returning 8 adjacent-pixel bytes/cycle.
module npu_window_linebuf (
 input  logic             clk_i,
 input  logic [2:0]       wbank_i,
 input  logic [5:0]       waddr_i,
 input  logic [7:0]       wbe_i,
 input  logic [63:0]      wdata_i,
 input  logic [7:0][5:0]  raddr_i,
 input  logic [2:0]       rbyte_sel_i,
 output logic [7:0][7:0]  rdata_byte_o
);
 for (genvar b = 0; b < 8; b++) begin : gen_bank
  logic [7:0][7:0] bank_bytes;
  wire             bank_sel = (wbank_i == b[2:0]);
  for (genvar k = 0; k < 8; k++) begin : gen_lane
   (* ram_style = "distributed" *) logic [7:0] mem [0:63];
   always_ff @(posedge clk_i) begin
    if (bank_sel && wbe_i[k]) begin
     mem[waddr_i] <= wdata_i[8*k +: 8];
    end
   end
   assign bank_bytes[k] = mem[raddr_i[b]];
  end
  assign rdata_byte_o[b] = bank_bytes[rbyte_sel_i];
 end
endmodule
