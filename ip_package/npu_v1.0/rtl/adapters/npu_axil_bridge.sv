// npu_axil_bridge: AXI4-Lite 32-bit slave to npu regbus bridge. AWREADY/WREADY wait for both AWVALID and WVALID (permitted by AXI A3.3.1).
module npu_axil_bridge #(
 parameter logic [63:0] BASE_ADDR = 64'h03010000
) (
 input  wire        clk_i,
 input  wire        rst_ni,
 // AXI4-Lite Slave Write Address
 input  wire [15:0] s_axil_awaddr_i,
 input  wire        s_axil_awvalid_i,
 output wire        s_axil_awready_o,
 // AXI4-Lite Slave Write Data
 input  wire [31:0] s_axil_wdata_i,
 input  wire [3:0]  s_axil_wstrb_i,
 input  wire        s_axil_wvalid_i,
 output wire        s_axil_wready_o,
 // AXI4-Lite Slave Write Response
 output logic [1:0] s_axil_bresp_o,
 output logic       s_axil_bvalid_o,
 input  wire        s_axil_bready_i,
 // AXI4-Lite Slave Read Address
 input  wire [15:0] s_axil_araddr_i,
 input  wire        s_axil_arvalid_i,
 output wire        s_axil_arready_o,
 // AXI4-Lite Slave Read Data
 output logic [31:0] s_axil_rdata_o,
 output logic [1:0]  s_axil_rresp_o,
 output logic        s_axil_rvalid_o,
 input  wire         s_axil_rready_i,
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
 wire wr_fire = s_axil_awvalid_i && s_axil_wvalid_i && !s_axil_bvalid_o && csr_ready_i;
 wire rd_fire = s_axil_arvalid_i && !wr_fire && !s_axil_rvalid_o && csr_ready_i;

 assign s_axil_awready_o = wr_fire;
 assign s_axil_wready_o  = wr_fire;
 assign s_axil_arready_o = rd_fire;

 assign csr_valid_o = wr_fire || rd_fire;
 assign csr_write_o = wr_fire;
 assign csr_addr_o  = BASE_ADDR + {48'b0, wr_fire ? s_axil_awaddr_i : s_axil_araddr_i};
 assign csr_wdata_o = s_axil_wdata_i;
 assign csr_wstrb_o = wr_fire ? s_axil_wstrb_i : 4'hf;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   s_axil_bvalid_o <= 1'b0;
   s_axil_bresp_o  <= 2'b00;
   s_axil_rvalid_o <= 1'b0;
   s_axil_rdata_o  <= 32'h0;
   s_axil_rresp_o  <= 2'b00;
  end else begin
   if (s_axil_bvalid_o && s_axil_bready_i) s_axil_bvalid_o <= 1'b0;
   if (s_axil_rvalid_o && s_axil_rready_i) s_axil_rvalid_o <= 1'b0;
   if (wr_fire) begin
    s_axil_bvalid_o <= 1'b1;
    s_axil_bresp_o  <= csr_error_i ? 2'b10 : 2'b00;
   end
   if (rd_fire) begin
    s_axil_rvalid_o <= 1'b1;
    s_axil_rdata_o  <= csr_rdata_i;
    s_axil_rresp_o  <= csr_error_i ? 2'b10 : 2'b00;
   end
  end
 end
endmodule
