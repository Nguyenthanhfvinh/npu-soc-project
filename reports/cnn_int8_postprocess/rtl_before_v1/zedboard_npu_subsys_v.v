// Verilog-2001 wrapper with Xilinx IP Integrator interface attributes for Vivado Block Design.
module zedboard_npu_subsys_v #(
 parameter integer      CLK_FREQ_HZ   = 100000000,
 parameter [6:0]        DMA_ADDR_BITS = 7'd32,
 parameter [63:0]       DMA_FIRST     = 64'h0000000010000000,
 parameter [63:0]       DMA_LAST      = 64'h0000000010FFFFFF
) (
 (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
 (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axil:m_axi_dma, ASSOCIATED_RESET aresetn" *)
 input  wire        aclk,

 (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
 (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
 input  wire        aresetn,

 // AXI4-Lite Slave (M_AXI_GP0)
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil AWADDR" *)
 (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4LITE, DATA_WIDTH 32, ADDR_WIDTH 16" *)
 input  wire [15:0] s_axil_awaddr,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil AWPROT" *)
 input  wire [2:0]  s_axil_awprot,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil AWVALID" *)
 input  wire        s_axil_awvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil AWREADY" *)
 output wire        s_axil_awready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil WDATA" *)
 input  wire [31:0] s_axil_wdata,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil WSTRB" *)
 input  wire [3:0]  s_axil_wstrb,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil WVALID" *)
 input  wire        s_axil_wvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil WREADY" *)
 output wire        s_axil_wready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil BRESP" *)
 output wire [1:0]  s_axil_bresp,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil BVALID" *)
 output wire        s_axil_bvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil BREADY" *)
 input  wire        s_axil_bready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil ARADDR" *)
 input  wire [15:0] s_axil_araddr,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil ARPROT" *)
 input  wire [2:0]  s_axil_arprot,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil ARVALID" *)
 input  wire        s_axil_arvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil ARREADY" *)
 output wire        s_axil_arready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil RDATA" *)
 output wire [31:0] s_axil_rdata,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil RRESP" *)
 output wire [1:0]  s_axil_rresp,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil RVALID" *)
 output wire        s_axil_rvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 s_axil RREADY" *)
 input  wire        s_axil_rready,

 // AXI4 64-bit Master (S_AXI_HP0)
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWID" *)
 (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4, DATA_WIDTH 64, ADDR_WIDTH 32, ID_WIDTH 2, MAX_BURST_LENGTH 16, SUPPORTS_NARROW_BURST 0" *)
 output wire [1:0]  m_axi_dma_awid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWADDR" *)
 output wire [31:0] m_axi_dma_awaddr,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWLEN" *)
 output wire [7:0]  m_axi_dma_awlen,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWSIZE" *)
 output wire [2:0]  m_axi_dma_awsize,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWBURST" *)
 output wire [1:0]  m_axi_dma_awburst,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWLOCK" *)
 output wire        m_axi_dma_awlock,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWCACHE" *)
 output wire [3:0]  m_axi_dma_awcache,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWPROT" *)
 output wire [2:0]  m_axi_dma_awprot,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWQOS" *)
 output wire [3:0]  m_axi_dma_awqos,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWVALID" *)
 output wire        m_axi_dma_awvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma AWREADY" *)
 input  wire        m_axi_dma_awready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma WDATA" *)
 output wire [63:0] m_axi_dma_wdata,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma WSTRB" *)
 output wire [7:0]  m_axi_dma_wstrb,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma WLAST" *)
 output wire        m_axi_dma_wlast,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma WVALID" *)
 output wire        m_axi_dma_wvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma WREADY" *)
 input  wire        m_axi_dma_wready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma BID" *)
 input  wire [1:0]  m_axi_dma_bid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma BRESP" *)
 input  wire [1:0]  m_axi_dma_bresp,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma BVALID" *)
 input  wire        m_axi_dma_bvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma BREADY" *)
 output wire        m_axi_dma_bready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARID" *)
 output wire [1:0]  m_axi_dma_arid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARADDR" *)
 output wire [31:0] m_axi_dma_araddr,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARLEN" *)
 output wire [7:0]  m_axi_dma_arlen,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARSIZE" *)
 output wire [2:0]  m_axi_dma_arsize,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARBURST" *)
 output wire [1:0]  m_axi_dma_arburst,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARLOCK" *)
 output wire        m_axi_dma_arlock,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARCACHE" *)
 output wire [3:0]  m_axi_dma_arcache,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARPROT" *)
 output wire [2:0]  m_axi_dma_arprot,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARQOS" *)
 output wire [3:0]  m_axi_dma_arqos,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARVALID" *)
 output wire        m_axi_dma_arvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma ARREADY" *)
 input  wire        m_axi_dma_arready,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RID" *)
 input  wire [1:0]  m_axi_dma_rid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RDATA" *)
 input  wire [63:0] m_axi_dma_rdata,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RRESP" *)
 input  wire [1:0]  m_axi_dma_rresp,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RLAST" *)
 input  wire        m_axi_dma_rlast,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RVALID" *)
 input  wire        m_axi_dma_rvalid,
 (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 m_axi_dma RREADY" *)
 output wire        m_axi_dma_rready,

 (* X_INTERFACE_INFO = "xilinx.com:signal:interrupt:1.0 irq_o INTERRUPT" *)
 (* X_INTERFACE_PARAMETER = "SENSITIVITY LEVEL_HIGH" *)
 output wire        irq_o,

 output wire [7:0]  leds_o
);
 zedboard_npu_subsys #(
  .CLK_FREQ_HZ   (CLK_FREQ_HZ),
  .DMA_ADDR_BITS (DMA_ADDR_BITS),
  .DMA_FIRST     (DMA_FIRST),
  .DMA_LAST      (DMA_LAST)
 ) u_impl (
  .aclk            (aclk),
  .aresetn         (aresetn),
  .s_axil_awaddr   (s_axil_awaddr),
  .s_axil_awprot   (s_axil_awprot),
  .s_axil_awvalid  (s_axil_awvalid),
  .s_axil_awready  (s_axil_awready),
  .s_axil_wdata    (s_axil_wdata),
  .s_axil_wstrb    (s_axil_wstrb),
  .s_axil_wvalid   (s_axil_wvalid),
  .s_axil_wready   (s_axil_wready),
  .s_axil_bresp    (s_axil_bresp),
  .s_axil_bvalid   (s_axil_bvalid),
  .s_axil_bready   (s_axil_bready),
  .s_axil_araddr   (s_axil_araddr),
  .s_axil_arprot   (s_axil_arprot),
  .s_axil_arvalid  (s_axil_arvalid),
  .s_axil_arready  (s_axil_arready),
  .s_axil_rdata    (s_axil_rdata),
  .s_axil_rresp    (s_axil_rresp),
  .s_axil_rvalid   (s_axil_rvalid),
  .s_axil_rready   (s_axil_rready),
  .m_axi_dma_awid  (m_axi_dma_awid),
  .m_axi_dma_awaddr(m_axi_dma_awaddr),
  .m_axi_dma_awlen (m_axi_dma_awlen),
  .m_axi_dma_awsize(m_axi_dma_awsize),
  .m_axi_dma_awburst(m_axi_dma_awburst),
  .m_axi_dma_awlock(m_axi_dma_awlock),
  .m_axi_dma_awcache(m_axi_dma_awcache),
  .m_axi_dma_awprot(m_axi_dma_awprot),
  .m_axi_dma_awqos (m_axi_dma_awqos),
  .m_axi_dma_awvalid(m_axi_dma_awvalid),
  .m_axi_dma_awready(m_axi_dma_awready),
  .m_axi_dma_wdata (m_axi_dma_wdata),
  .m_axi_dma_wstrb (m_axi_dma_wstrb),
  .m_axi_dma_wlast (m_axi_dma_wlast),
  .m_axi_dma_wvalid(m_axi_dma_wvalid),
  .m_axi_dma_wready(m_axi_dma_wready),
  .m_axi_dma_bid   (m_axi_dma_bid),
  .m_axi_dma_bresp (m_axi_dma_bresp),
  .m_axi_dma_bvalid(m_axi_dma_bvalid),
  .m_axi_dma_bready(m_axi_dma_bready),
  .m_axi_dma_arid  (m_axi_dma_arid),
  .m_axi_dma_araddr(m_axi_dma_araddr),
  .m_axi_dma_arlen (m_axi_dma_arlen),
  .m_axi_dma_arsize(m_axi_dma_arsize),
  .m_axi_dma_arburst(m_axi_dma_arburst),
  .m_axi_dma_arlock(m_axi_dma_arlock),
  .m_axi_dma_arcache(m_axi_dma_arcache),
  .m_axi_dma_arprot(m_axi_dma_arprot),
  .m_axi_dma_arqos (m_axi_dma_arqos),
  .m_axi_dma_arvalid(m_axi_dma_arvalid),
  .m_axi_dma_arready(m_axi_dma_arready),
  .m_axi_dma_rid   (m_axi_dma_rid),
  .m_axi_dma_rdata (m_axi_dma_rdata),
  .m_axi_dma_rresp (m_axi_dma_rresp),
  .m_axi_dma_rlast (m_axi_dma_rlast),
  .m_axi_dma_rvalid(m_axi_dma_rvalid),
  .m_axi_dma_rready(m_axi_dma_rready),
  .irq_o           (irq_o),
  .leds_o          (leds_o)
 );
endmodule
