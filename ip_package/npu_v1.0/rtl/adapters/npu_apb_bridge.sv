// npu_apb_bridge: APB4 / APB3 to npu regbus bridge (32-bit data, 16-bit local offset).
module npu_apb_bridge #(
 parameter logic [63:0] BASE_ADDR = 64'h03010000
) (
 input  wire        pclk_i,
 input  wire        preset_ni,
 input  wire [15:0] paddr_i,
 input  wire        psel_i,
 input  wire        penable_i,
 input  wire        pwrite_i,
 input  wire [31:0] pwdata_i,
 input  wire [3:0]  pstrb_i,
 output wire        pready_o,
 output wire [31:0] prdata_o,
 output wire        pslverr_o,
 // npu regbus master interface
 output wire        csr_valid_o,
 output wire        csr_write_o,
 output wire [63:0] csr_addr_o,
 output wire [31:0] csr_wdata_o,
 output wire [3:0]  csr_wstrb_o,
 input  wire        csr_ready_i,
 input  wire        csr_error_i,
 input  wire [31:0] csr_rdata_i
);
 assign csr_valid_o = psel_i && penable_i;
 assign csr_write_o = pwrite_i;
 assign csr_addr_o  = BASE_ADDR + {48'b0, paddr_i};
 assign csr_wdata_o = pwdata_i;
 assign csr_wstrb_o = pwrite_i ? pstrb_i : 4'hf;
 assign pready_o    = csr_ready_i;
 assign prdata_o    = csr_rdata_i;
 assign pslverr_o   = csr_error_i;
endmodule
