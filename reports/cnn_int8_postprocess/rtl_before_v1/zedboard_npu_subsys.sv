// ZedBoard Zynq-7020 NPU Subsystem (PS M_AXI_GP0 + S_AXI_HP0 + GIC IRQ_F2P + 8x User LEDs):
// Memory map (relative to M_AXI_GP0 peripheral base, e.g., 0x43C0_0000):
//   0x0000 .. 0x0FFF : NPU CSR ABI 1.0 (25 registers)
//   0x1000 .. 0x1FFF : NPU Isolation Supervisor
//   0x2000 .. 0x2FFF : ZedBoard Extension & Cycle-Accurate Hardware Performance Counters
//     EXT_CTRL (0x2000): bit0 OPT_A_BROADCAST, bit1 PERF_CLEAR (pulse), bit2 OPT_TRIM_K, bit3 OPT_DMA_PIPE
//     (bits 2/3 read back as written; a v1 bitstream reads them as 0 -> firmware feature detect)
module zedboard_npu_subsys #(
 parameter integer        CLK_FREQ_HZ   = 100_000_000,
 parameter logic [6:0]    DMA_ADDR_BITS = 7'd32,
 parameter logic [63:0]   DMA_FIRST     = 64'h0000_0000_1000_0000,
 parameter logic [63:0]   DMA_LAST      = 64'h0000_0000_10FF_FFFF
) (
 input  logic        aclk,
 input  logic        aresetn,

 // AXI4-Lite Slave (from Zynq PS M_AXI_GP0 via AXI Interconnect)
 input  logic [15:0] s_axil_awaddr,
 input  logic [2:0]  s_axil_awprot,
 input  logic        s_axil_awvalid,
 output logic        s_axil_awready,
 input  logic [31:0] s_axil_wdata,
 input  logic [3:0]  s_axil_wstrb,
 input  logic        s_axil_wvalid,
 output logic        s_axil_wready,
 output logic [1:0]  s_axil_bresp,
 output logic        s_axil_bvalid,
 input  logic        s_axil_bready,
 input  logic [15:0] s_axil_araddr,
 input  logic [2:0]  s_axil_arprot,
 input  logic        s_axil_arvalid,
 output logic        s_axil_arready,
 output logic [31:0] s_axil_rdata,
 output logic [1:0]  s_axil_rresp,
 output logic        s_axil_rvalid,
 input  logic        s_axil_rready,

 // AXI4 64-bit Master (to Zynq PS S_AXI_HP0 64-bit DDR3 slave)
 output logic [1:0]  m_axi_dma_awid,
 output logic [31:0] m_axi_dma_awaddr,
 output logic [7:0]  m_axi_dma_awlen,
 output logic [2:0]  m_axi_dma_awsize,
 output logic [1:0]  m_axi_dma_awburst,
 output logic        m_axi_dma_awlock,
 output logic [3:0]  m_axi_dma_awcache,
 output logic [2:0]  m_axi_dma_awprot,
 output logic [3:0]  m_axi_dma_awqos,
 output logic        m_axi_dma_awvalid,
 input  logic        m_axi_dma_awready,
 output logic [63:0] m_axi_dma_wdata,
 output logic [7:0]  m_axi_dma_wstrb,
 output logic        m_axi_dma_wlast,
 output logic        m_axi_dma_wvalid,
 input  logic        m_axi_dma_wready,
 input  logic [1:0]  m_axi_dma_bid,
 input  logic [1:0]  m_axi_dma_bresp,
 input  logic        m_axi_dma_bvalid,
 output logic        m_axi_dma_bready,
 output logic [1:0]  m_axi_dma_arid,
 output logic [31:0] m_axi_dma_araddr,
 output logic [7:0]  m_axi_dma_arlen,
 output logic [2:0]  m_axi_dma_arsize,
 output logic [1:0]  m_axi_dma_arburst,
 output logic        m_axi_dma_arlock,
 output logic [3:0]  m_axi_dma_arcache,
 output logic [2:0]  m_axi_dma_arprot,
 output logic [3:0]  m_axi_dma_arqos,
 output logic        m_axi_dma_arvalid,
 input  logic        m_axi_dma_arready,
 input  logic [1:0]  m_axi_dma_rid,
 input  logic [63:0] m_axi_dma_rdata,
 input  logic [1:0]  m_axi_dma_rresp,
 input  logic        m_axi_dma_rlast,
 input  logic        m_axi_dma_rvalid,
 output logic        m_axi_dma_rready,

 // Interrupt & ZedBoard LEDs
 output logic        irq_o,
 output logic [7:0]  leds_o
);
 wire unused_prot = |{s_axil_awprot, s_axil_arprot};

 logic        csr_valid, csr_write, csr_ready, csr_error;
 logic [63:0] csr_addr;
 logic [31:0] csr_wdata, csr_rdata;
 logic [3:0]  csr_wstrb;

 wire ext_sel       = (csr_addr[15:12] == 4'h2);
 wire npu_csr_valid = csr_valid && !ext_sel;
 wire ext_csr_valid = csr_valid &&  ext_sel;

 wire        npu_csr_ready, npu_csr_error;
 wire [31:0] npu_csr_rdata;

 logic        opt_a_bcast_q;
 logic [1:0]  opt_dma_q;     // {OPT_DMA_PIPE (bit3), OPT_TRIM_K (bit2)}
 logic        ext_ready_q, ext_err_q;
 logic [31:0] ext_rdata_q;

 logic        hw_measuring_q;
 logic [31:0] cur_tot_q, cur_comp_q, cur_rd_q, cur_wr_q, cur_ovl_q;
 logic [31:0] last_tot_q, last_comp_q, last_rd_q, last_wr_q, last_ovl_q;
 logic [63:0] sum_tot_q;
 logic [31:0] sum_comp_q, sum_rd_q, sum_ovl_q;

 wire [47:0] wrap_araddr, wrap_awaddr;
 wire [31:0] status_w, error_w, epoch_w, sup_r_w, sup_b_w, act_idx_w, act_cnt_w;
 wire        iso_req_w, iso_ack_w, rec_ack_w, owner_w, fault_w, bnd_idle_w;
 wire        comp_active_w, job_start_w, job_done_w, rd_pend_w, wr_pend_w;

 assign m_axi_dma_araddr = wrap_araddr[31:0];
 assign m_axi_dma_awaddr = wrap_awaddr[31:0];

 assign csr_ready = ext_sel ? ext_ready_q : npu_csr_ready;
 assign csr_error = ext_sel ? ext_err_q   : npu_csr_error;
 assign csr_rdata = ext_sel ? ext_rdata_q : npu_csr_rdata;

 zedboard_axil_bridge #(.BASE_ADDR(64'h0301_0000)) u_axil_bridge (
  .clk_i           (aclk),
  .rst_ni          (aresetn),
  .s_axil_awaddr_i (s_axil_awaddr),
  .s_axil_awvalid_i(s_axil_awvalid),
  .s_axil_awready_o(s_axil_awready),
  .s_axil_wdata_i  (s_axil_wdata),
  .s_axil_wstrb_i  (s_axil_wstrb),
  .s_axil_wvalid_i (s_axil_wvalid),
  .s_axil_wready_o (s_axil_wready),
  .s_axil_bresp_o  (s_axil_bresp),
  .s_axil_bvalid_o (s_axil_bvalid),
  .s_axil_bready_i (s_axil_bready),
  .s_axil_araddr_i (s_axil_araddr),
  .s_axil_arvalid_i(s_axil_arvalid),
  .s_axil_arready_o(s_axil_arready),
  .s_axil_rdata_o  (s_axil_rdata),
  .s_axil_rresp_o  (s_axil_rresp),
  .s_axil_rvalid_o (s_axil_rvalid),
  .s_axil_rready_i (s_axil_rready),
  .csr_valid_o     (csr_valid),
  .csr_write_o     (csr_write),
  .csr_addr_o      (csr_addr),
  .csr_wdata_o     (csr_wdata),
  .csr_wstrb_o     (csr_wstrb),
  .csr_ready_i     (csr_ready),
  .csr_error_i     (csr_error),
  .csr_rdata_i     (csr_rdata)
 );

 npu_platform_wrapper #(
  .SRAM_TECH     (0),
  .CSR_BASE      (64'h0301_0000),
  .ISO_BASE      (64'h0301_1000),
  .DMA_ADDR_BITS (DMA_ADDR_BITS),
  .DMA_FIRST     (DMA_FIRST),
  .DMA_LAST      (DMA_LAST)
 ) u_npu_wrapper (
  .clk_i            (aclk),
  .rst_ni           (aresetn),
  .external_fault_i (1'b0),
  .csr_valid_i      (npu_csr_valid),
  .csr_write_i      (csr_write),
  .csr_addr_i       (csr_addr[47:0]),
  .csr_wdata_i      (csr_wdata),
  .csr_wstrb_i      (csr_wstrb),
  .csr_ready_o      (npu_csr_ready),
  .csr_error_o      (npu_csr_error),
  .csr_rdata_o      (npu_csr_rdata),
  .irq_o            (irq_o),
  .araddr_o         (wrap_araddr),
  .awaddr_o         (wrap_awaddr),
  .arlen_o          (m_axi_dma_arlen),
  .awlen_o          (m_axi_dma_awlen),
  .arsize_o         (m_axi_dma_arsize),
  .awsize_o         (m_axi_dma_awsize),
  .arburst_o        (m_axi_dma_arburst),
  .awburst_o        (m_axi_dma_awburst),
  .arid_o           (m_axi_dma_arid),
  .awid_o           (m_axi_dma_awid),
  .arlock_o         (m_axi_dma_arlock),
  .awlock_o         (m_axi_dma_awlock),
  .arcache_o        (m_axi_dma_arcache),
  .awcache_o        (m_axi_dma_awcache),
  .arqos_o          (m_axi_dma_arqos),
  .awqos_o          (m_axi_dma_awqos),
  .arregion_o       (),
  .awregion_o       (),
  .arprot_o         (m_axi_dma_arprot),
  .awprot_o         (m_axi_dma_awprot),
  .aruser_o         (),
  .awuser_o         (),
  .wuser_o          (),
  .arvalid_o        (m_axi_dma_arvalid),
  .awvalid_o        (m_axi_dma_awvalid),
  .wvalid_o         (m_axi_dma_wvalid),
  .wlast_o          (m_axi_dma_wlast),
  .rready_o         (m_axi_dma_rready),
  .bready_o         (m_axi_dma_bready),
  .wdata_o          (m_axi_dma_wdata),
  .wstrb_o          (m_axi_dma_wstrb),
  .arready_i        (m_axi_dma_arready),
  .awready_i        (m_axi_dma_awready),
  .wready_i         (m_axi_dma_wready),
  .rvalid_i         (m_axi_dma_rvalid),
  .bvalid_i         (m_axi_dma_bvalid),
  .rlast_i          (m_axi_dma_rlast),
  .rdata_i          (m_axi_dma_rdata),
  .rresp_i          (m_axi_dma_rresp),
  .bresp_i          (m_axi_dma_bresp),
  .rid_i            (m_axi_dma_rid),
  .bid_i            (m_axi_dma_bid),
  .ddr_fence_ack_i  (bnd_idle_w),
  .ddr_idle_i       (1'b1),
  .ddr_commit_i     (1'b0),
  .ddr_commit_addr_i(48'd0),
  .ddr_commit_epoch_i(32'd0),
  .isolate_req_o    (iso_req_w),
  .isolation_ack_o  (iso_ack_w),
  .recovery_ack_o   (rec_ack_w),
  .epoch_o          (epoch_w),
  .suppressed_r_o   (sup_r_w),
  .suppressed_b_o   (sup_b_w),
  .status_o         (status_w),
  .error_o          (error_w),
  .owner_o          (owner_w),
  .fault_o          (fault_w),
  .action_index_o   (act_idx_w),
  .action_count_o   (act_cnt_w),
  .boundary_idle_o  (bnd_idle_w),
  .a_broadcast_i    (opt_a_bcast_q),
  .dma_opt_i        (opt_dma_q),
  .comp_active_o    (comp_active_w),
  .job_start_o      (job_start_w),
  .job_done_o       (job_done_w),
  .read_pending_o   (rd_pend_w),
  .write_pending_o  (wr_pend_w)
 );

 wire ext_fire_first = ext_csr_valid && !ext_ready_q;
 wire perf_clear_pulse = ext_fire_first && csr_write && (csr_addr[11:0] == 12'h000) && (csr_wstrb == 4'hf) && csr_wdata[1];

 always_ff @(posedge aclk or negedge aresetn) begin
  if (!aresetn) begin
   opt_a_bcast_q  <= 1'b0;
   opt_dma_q      <= 2'b00;
   ext_ready_q    <= 1'b0;
   ext_err_q      <= 1'b0;
   ext_rdata_q    <= 32'd0;
   hw_measuring_q <= 1'b0;
   cur_tot_q      <= 32'd0; cur_comp_q <= 32'd0; cur_rd_q <= 32'd0; cur_wr_q <= 32'd0; cur_ovl_q <= 32'd0;
   last_tot_q     <= 32'd0; last_comp_q <= 32'd0; last_rd_q <= 32'd0; last_wr_q <= 32'd0; last_ovl_q <= 32'd0;
   sum_tot_q      <= 64'd0; sum_comp_q <= 32'd0; sum_rd_q <= 32'd0; sum_ovl_q <= 32'd0;
  end else begin
   if (ext_ready_q) ext_ready_q <= 1'b0;

   if (perf_clear_pulse) begin
    last_tot_q <= 32'd0; last_comp_q <= 32'd0; last_rd_q <= 32'd0; last_wr_q <= 32'd0; last_ovl_q <= 32'd0;
    sum_tot_q  <= 64'd0; sum_comp_q  <= 32'd0; sum_rd_q  <= 32'd0; sum_ovl_q  <= 32'd0;
   end

   if (job_start_w) begin
    hw_measuring_q <= 1'b1;
    cur_tot_q  <= 32'd1;
    cur_comp_q <= 32'd0;
    cur_rd_q   <= 32'd0;
    cur_wr_q   <= 32'd0;
    cur_ovl_q  <= 32'd0;
   end else if (hw_measuring_q) begin
    if (job_done_w || (status_w == 32'd4) || (status_w == 32'd16) || fault_w || rec_ack_w) begin
     hw_measuring_q <= 1'b0;
     last_tot_q     <= cur_tot_q;
     last_comp_q    <= cur_comp_q + {31'd0, comp_active_w};
     last_rd_q      <= cur_rd_q   + {31'd0, rd_pend_w};
     last_wr_q      <= cur_wr_q   + {31'd0, wr_pend_w};
     last_ovl_q     <= cur_ovl_q  + {31'd0, (comp_active_w && rd_pend_w)};
     sum_tot_q      <= sum_tot_q  + {32'd0, cur_tot_q};
     sum_comp_q     <= sum_comp_q + cur_comp_q + {31'd0, comp_active_w};
     sum_rd_q       <= sum_rd_q   + cur_rd_q   + {31'd0, rd_pend_w};
     sum_ovl_q      <= sum_ovl_q  + cur_ovl_q  + {31'd0, (comp_active_w && rd_pend_w)};
    end else begin
     cur_tot_q  <= cur_tot_q  + 32'd1;
     cur_comp_q <= cur_comp_q + {31'd0, comp_active_w};
     cur_rd_q   <= cur_rd_q   + {31'd0, rd_pend_w};
     cur_wr_q   <= cur_wr_q   + {31'd0, wr_pend_w};
     cur_ovl_q  <= cur_ovl_q  + {31'd0, (comp_active_w && rd_pend_w)};
    end
   end

   if (ext_fire_first) begin
    ext_ready_q <= 1'b1;
    ext_err_q   <= 1'b0;
    ext_rdata_q <= 32'd0;
    if (csr_write) begin
     if (csr_addr[11:0] == 12'h000 && csr_wstrb == 4'hf) begin
      opt_a_bcast_q <= csr_wdata[0];
      opt_dma_q     <= csr_wdata[3:2];
     end else begin
      ext_err_q <= 1'b1;
     end
    end else begin
     case (csr_addr[11:0])
      12'h000: ext_rdata_q <= {28'd0, opt_dma_q, 1'b0, opt_a_bcast_q};
      12'h004: ext_rdata_q <= 32'h5A45_4431; // "ZED1"
      12'h008: ext_rdata_q <= last_tot_q;
      12'h00C: ext_rdata_q <= last_comp_q;
      12'h010: ext_rdata_q <= last_rd_q;
      12'h014: ext_rdata_q <= last_wr_q;
      12'h018: ext_rdata_q <= last_ovl_q;
      12'h01C: ext_rdata_q <= sum_tot_q[31:0];
      12'h020: ext_rdata_q <= sum_tot_q[63:32];
      12'h024: ext_rdata_q <= sum_comp_q;
      12'h028: ext_rdata_q <= sum_rd_q;
      12'h02C: ext_rdata_q <= sum_ovl_q;
      12'h030: ext_rdata_q <= CLK_FREQ_HZ;
      12'h034: ext_rdata_q <= DMA_FIRST[31:0];
      12'h038: ext_rdata_q <= DMA_LAST[31:0];
      default: ext_err_q   <= 1'b1;
     endcase
    end
   end
  end
 end

 // Human-visible (~50 ms @ 100 MHz) pulse stretchers on LD1..LD7 so NPU microsecond bursts
 // are clearly visible on physical ZedBoard LEDs alongside the LD0 ~0.75 Hz heartbeat.
 localparam logic [22:0] LED_HOLD_TICKS = 23'd5_000_000;
 logic [26:0] hb_cnt_q;
 logic [22:0] led_hold_q [1:7];
 logic [7:0]  leds_q;
 wire  [7:1]  led_trig_w = {
  irq_o,
  comp_active_w && rd_pend_w,
  rd_pend_w || wr_pend_w,
  comp_active_w,
  (status_w == 32'd4) || fault_w,
  (status_w == 32'd2) || job_done_w,
  (status_w == 32'd1) || (status_w == 32'd9)
 };

 always_ff @(posedge aclk or negedge aresetn) begin
  if (!aresetn) begin
   hb_cnt_q <= 27'd0;
   leds_q   <= 8'd0;
   for (int k = 1; k <= 7; k++) led_hold_q[k] <= 23'd0;
  end else begin
   hb_cnt_q  <= hb_cnt_q + 27'd1;
   leds_q[0] <= hb_cnt_q[26];
   for (int k = 1; k <= 7; k++) begin
    if (led_trig_w[k]) begin
     led_hold_q[k] <= LED_HOLD_TICKS;
     leds_q[k]     <= 1'b1;
    end else if (led_hold_q[k] != 23'd0) begin
     led_hold_q[k] <= led_hold_q[k] - 23'd1;
     leds_q[k]     <= 1'b1;
    end else begin
     leds_q[k]     <= 1'b0;
    end
   end
  end
 end
 assign leds_o = leds_q;
endmodule
