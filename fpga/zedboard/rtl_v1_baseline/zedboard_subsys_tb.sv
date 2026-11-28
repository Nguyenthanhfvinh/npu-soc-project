// Self-checking Verilator testbench for the full ZedBoard NPU Subsystem (zedboard_npu_subsys_v):
// Tests AXI4-Lite M_AXI_GP0 control, S_AXI_HP0 64-bit DDR3 DMA, IRQ_F2P, Hardware Performance Counters,
// Standard ABI 1.0 mode, and Turbo OPT_A_BROADCAST mode against an inline INT8->INT32 golden model.
module zedboard_subsys_tb;
 logic aclk = 1'b0;
 logic aresetn = 1'b0;
 always #5 aclk = ~aclk; // 100 MHz

 // AXI4-Lite signals
 logic [15:0] awaddr = 0, araddr = 0;
 logic        awvalid = 0, awready, wvalid = 0, wready, bvalid, bready = 0;
 logic [31:0] wdata = 0, rdata;
 logic [3:0]  wstrb = 0;
 logic [1:0]  bresp, rresp;
 logic        arvalid = 0, arready, rvalid, rready = 0;

 // AXI4 64-bit DMA signals (simulated S_AXI_HP0 DDR3 window at 0x1000_0000)
 logic [1:0]  m_awid, m_arid, m_awburst, m_arburst;
 logic [31:0] m_awaddr, m_araddr;
 logic [7:0]  m_awlen, m_arlen, m_wstrb;
 logic [2:0]  m_awsize, m_arsize, m_awprot, m_arprot;
 logic        m_awlock, m_arlock, m_awvalid, m_awready, m_wlast, m_wvalid, m_wready;
 logic [3:0]  m_awcache, m_arcache, m_awqos, m_arqos;
 logic [63:0] m_wdata, m_rdata;
 logic [1:0]  m_bid = 0, m_bresp = 0, m_rid = 0, m_rresp = 0;
 logic        m_bvalid = 0, m_bready, m_rlast = 0, m_rvalid = 0, m_rready;
 logic        m_arvalid, m_arready;
 logic        irq;
 logic [7:0]  leds;

 zedboard_npu_subsys_v #(
  .CLK_FREQ_HZ  (100_000_000),
  .DMA_ADDR_BITS(7'd32),
  .DMA_FIRST    (64'h0000_0000_1000_0000),
  .DMA_LAST     (64'h0000_0000_10FF_FFFF)
 ) dut (
  .aclk             (aclk),
  .aresetn          (aresetn),
  .s_axil_awaddr    (awaddr),
  .s_axil_awprot    (3'b000),
  .s_axil_awvalid   (awvalid),
  .s_axil_awready   (awready),
  .s_axil_wdata     (wdata),
  .s_axil_wstrb     (wstrb),
  .s_axil_wvalid    (wvalid),
  .s_axil_wready    (wready),
  .s_axil_bresp     (bresp),
  .s_axil_bvalid    (bvalid),
  .s_axil_bready    (bready),
  .s_axil_araddr    (araddr),
  .s_axil_arprot    (3'b000),
  .s_axil_arvalid   (arvalid),
  .s_axil_arready   (arready),
  .s_axil_rdata     (rdata),
  .s_axil_rresp     (rresp),
  .s_axil_rvalid    (rvalid),
  .s_axil_rready    (rready),
  .m_axi_dma_awid   (m_awid),
  .m_axi_dma_awaddr (m_awaddr),
  .m_axi_dma_awlen  (m_awlen),
  .m_axi_dma_awsize (m_awsize),
  .m_axi_dma_awburst(m_awburst),
  .m_axi_dma_awlock (m_awlock),
  .m_axi_dma_awcache(m_awcache),
  .m_axi_dma_awprot (m_awprot),
  .m_axi_dma_awqos  (m_awqos),
  .m_axi_dma_awvalid(m_awvalid),
  .m_axi_dma_awready(m_awready),
  .m_axi_dma_wdata  (m_wdata),
  .m_axi_dma_wstrb  (m_wstrb),
  .m_axi_dma_wlast  (m_wlast),
  .m_axi_dma_wvalid (m_wvalid),
  .m_axi_dma_wready (m_wready),
  .m_axi_dma_bid    (m_bid),
  .m_axi_dma_bresp  (m_bresp),
  .m_axi_dma_bvalid (m_bvalid),
  .m_axi_dma_bready (m_bready),
  .m_axi_dma_arid   (m_arid),
  .m_axi_dma_araddr (m_araddr),
  .m_axi_dma_arlen  (m_arlen),
  .m_axi_dma_arsize (m_arsize),
  .m_axi_dma_arburst(m_arburst),
  .m_axi_dma_arlock (m_arlock),
  .m_axi_dma_arcache(m_arcache),
  .m_axi_dma_arprot (m_arprot),
  .m_axi_dma_arqos  (m_arqos),
  .m_axi_dma_arvalid(m_arvalid),
  .m_axi_dma_arready(m_arready),
  .m_axi_dma_rid    (m_rid),
  .m_axi_dma_rdata  (m_rdata),
  .m_axi_dma_rresp  (m_rresp),
  .m_axi_dma_rlast  (m_rlast),
  .m_axi_dma_rvalid (m_rvalid),
  .m_axi_dma_rready (m_rready),
  .irq_o            (irq),
  .leds_o           (leds)
 );

 // 256 KiB simulated DDR3 carve-out at 0x1000_0000
 localparam logic [31:0] DDR_BASE = 32'h1000_0000;
 logic [7:0] ddr [0:262143];

 // Simple pipelined 64-bit AXI4 slave responder for S_AXI_HP0
 logic        rd_busy = 0, wr_busy = 0;
 logic [31:0] rd_addr = 0, wr_addr = 0;
 logic [7:0]  rd_rem  = 0;

 assign m_arready = !rd_busy;
 assign m_awready = !wr_busy && !m_bvalid;
 assign m_wready  = wr_busy;

 always_comb begin
  m_rdata = 64'd0;
  if (m_rvalid) begin
   int idx;
   idx = int'(rd_addr - DDR_BASE);
   for (int b = 0; b < 8; b++) m_rdata[8*b +: 8] = ddr[idx + b];
  end
 end

 always_ff @(posedge aclk or negedge aresetn) begin
  if (!aresetn) begin
   rd_busy <= 0; wr_busy <= 0; m_rvalid <= 0; m_rlast <= 0; m_bvalid <= 0;
  end else begin
   if (m_arvalid && m_arready) begin
    rd_busy  <= 1;
    rd_addr  <= m_araddr;
    rd_rem   <= m_arlen;
    m_rvalid <= 1;
    m_rlast  <= (m_arlen == 0);
   end else if (m_rvalid && m_rready) begin
    if (rd_rem == 0) begin
     m_rvalid <= 0;
     m_rlast  <= 0;
     rd_busy  <= 0;
    end else begin
     rd_addr <= rd_addr + 32'd8;
     rd_rem  <= rd_rem - 8'd1;
     m_rlast <= (rd_rem == 8'd1);
    end
   end

   if (m_awvalid && m_awready) begin
    wr_busy <= 1;
    wr_addr <= m_awaddr;
   end
   if (m_wvalid && m_wready) begin
    int widx;
    widx = int'(wr_addr - DDR_BASE);
    for (int b = 0; b < 8; b++) if (m_wstrb[b]) ddr[widx + b] <= m_wdata[8*b +: 8];
    wr_addr <= wr_addr + 32'd8;
    if (m_wlast) begin
     wr_busy  <= 0;
     m_bvalid <= 1;
    end
   end
   if (m_bvalid && m_bready) m_bvalid <= 0;
  end
 end

 // Watchdog timer so simulation never hangs
 initial begin
  #5_000_000;
  $fatal(1, "TIMEOUT in zedboard_subsys_tb");
 end

 task automatic axil_write(input logic [15:0] addr, input logic [31:0] data);
  logic aw_done, w_done;
  aw_done = 0; w_done = 0;
  @(posedge aclk); #1;
  awaddr = addr; awvalid = 1;
  wdata  = data; wstrb = 4'hf; wvalid = 1;
  bready = 1;
  while (!(aw_done && w_done)) begin
   #3;
   if (awvalid && awready) aw_done = 1;
   if (wvalid  && wready)  w_done  = 1;
   @(posedge aclk); #1;
   if (aw_done) awvalid = 0;
   if (w_done)  wvalid  = 0;
  end
  while (!bvalid) begin #3; if (bvalid) break; @(posedge aclk); #1; end
  if (bresp != 2'b00) $fatal(1, "AXI-Lite write error at 0x%04x", addr);
  @(posedge aclk); #1;
  bready = 0;
 endtask

 task automatic axil_read(input logic [15:0] addr, output logic [31:0] data);
  @(posedge aclk); #1;
  araddr = addr; arvalid = 1; rready = 1;
  forever begin
   #3;
   if (arvalid && arready) begin
    @(posedge aclk); #1;
    arvalid = 0;
    break;
   end
   @(posedge aclk); #1;
  end
  while (!rvalid) begin #3; if (rvalid) break; @(posedge aclk); #1; end
  if (rresp != 2'b00) $fatal(1, "AXI-Lite read error at 0x%04x", addr);
  data = rdata;
  @(posedge aclk); #1;
  rready = 0;
 endtask

 // Test M=3, N=20 (nt=3 tiles), K=140 (q=3 chunks) -> exercises multi-tile, multi-chunk, tail M/N/K, and Ping-Pong overlap!
 localparam int M = 3, N = 20, K = 140;
 localparam int MT = 1, NT = 3, Q = 3;
 byte signed A_mat [M][K];
 byte signed B_mat [K][N];
 int  signed C_gold [M][N];

 task automatic run_gemm_test(input bit bcast_mode);
  logic [31:0] st, tot_cyc, comp_cyc, rd_cyc, wr_cyc, ovl_cyc;
  int a_base, b_base, c_base;
  a_base = 32'h1000_0000;
  // In bcast_mode=1, place B immediately after MT*Q*512 bytes (0x1000_0600) to prove CSR validates
  // the true broadcast A span without false ADDRESS_OVERLAP, and exercises non-4KB-aligned burst splits!
  b_base = bcast_mode ? (a_base + MT * Q * 512) : 32'h1001_0000;
  c_base = 32'h1002_0000;

  if (m_awcache !== 4'b0010 || m_arcache !== 4'b0011)
   $fatal(1, "Unexpected AXI cache attributes: awcache=%b arcache=%b", m_awcache, m_arcache);

  // Clear DDR buffers (in bcast_mode, intentionally poison A slots for nj > 0 to prove hardware reuses slot 0!)
  for (int i = 0; i < 262144; i++) ddr[i] = 8'h7f;

  // Pack A: if bcast_mode=0, replicate across NT; if bcast_mode=1, ONLY write 1 copy (Q*512 bytes)!
  for (int nj = 0; nj < (bcast_mode ? 1 : NT); nj++) begin
   for (int c = 0; c < Q; c++) begin
    for (int kk = 0; kk < 64; kk++) begin
     int gk, off;
     gk  = c * 64 + kk;
     off = (a_base - DDR_BASE) + (nj * Q + c) * 512 + kk * 8;
     for (int lane = 0; lane < 8; lane++) begin
      ddr[off + lane] = (lane < M && gk < K) ? byte'(A_mat[lane][gk]) : 8'd0;
     end
    end
   end
  end

  // Pack B: NT * Q * 512
  for (int nj = 0; nj < NT; nj++) begin
   for (int c = 0; c < Q; c++) begin
    for (int kk = 0; kk < 64; kk++) begin
     int gk, off;
     gk  = c * 64 + kk;
     off = (b_base - DDR_BASE) + (nj * Q + c) * 512 + kk * 8;
     for (int lane = 0; lane < 8; lane++) begin
      int gn;
      gn = nj * 8 + lane;
      ddr[off + lane] = (gn < N && gk < K) ? byte'(B_mat[gk][gn]) : 8'd0;
     end
    end
   end
  end

  // Clear C
  for (int i = 0; i < NT * 256; i++) ddr[(c_base - DDR_BASE) + i] = 8'haa;

  // Configure EXT_CTRL (0x2000): bit 0 = bcast_mode, bit 1 = clear perf counters
  axil_write(16'h2000, {30'd0, 1'b1, bcast_mode});

  // Enable IRQ (DONE | ERROR)
  axil_write(16'h000C, 32'd3);
  // Program A, B, C, M, N, K
  axil_write(16'h0020, a_base); axil_write(16'h0024, 32'd0);
  axil_write(16'h0028, b_base); axil_write(16'h002C, 32'd0);
  axil_write(16'h0030, c_base); axil_write(16'h0034, 32'd0);
  axil_write(16'h0038, M);
  axil_write(16'h003C, N);
  axil_write(16'h0040, K);

  // Fire START
  axil_write(16'h0004, 32'd1);

  // Wait for hardware IRQ
  while (!irq) @(posedge aclk);
  axil_read(16'h0008, st);
  if (st != 32'd2) $fatal(1, "Expected STATUS=DONE(2), got %0d", st);

  // W1C IRQ_STATUS
  axil_write(16'h0010, 32'd1);
  repeat (4) @(posedge aclk);
  if (irq) $fatal(1, "IRQ did not deassert after W1C");

  // Read Hardware Performance Counters
  axil_read(16'h2008, tot_cyc);
  axil_read(16'h200C, comp_cyc);
  axil_read(16'h2010, rd_cyc);
  axil_read(16'h2014, wr_cyc);
  axil_read(16'h2018, ovl_cyc);
  $display("[SUBSYS mode=%0d] PASS GEMM %0dx%0dx%0d: total=%0d cyc, comp=%0d cyc, dma_rd=%0d cyc, dma_wr=%0d cyc, pingpong_ovl=%0d cyc",
           bcast_mode, M, N, K, tot_cyc, comp_cyc, rd_cyc, wr_cyc, ovl_cyc);
  if (tot_cyc == 0 || comp_cyc == 0 || ovl_cyc == 0)
   $fatal(1, "Performance counters failed to record activity/overlap");

  // Compare C bit-exact with golden
  for (int i = 0; i < M; i++) begin
   for (int j = 0; j < N; j++) begin
    int tile_idx, elem_off, got;
    tile_idx = (i / 8) * NT + (j / 8);
    elem_off = (c_base - DDR_BASE) + tile_idx * 256 + ((i % 8) * 8 + (j % 8)) * 4;
    got = {ddr[elem_off+3], ddr[elem_off+2], ddr[elem_off+1], ddr[elem_off+0]};
    if (got !== C_gold[i][j]) begin
     $fatal(1, "Mismatch at C[%0d][%0d] (mode=%0d): got %0d, expected %0d", i, j, bcast_mode, got, C_gold[i][j]);
    end
   end
  end
 endtask

 // Direct cycle-exact unit instance for npu_csr VAL1 / VAL2 isolation & validation-priority verification
 logic        u_iso = 0, u_val = 0, u_wr = 0, u_rec_ack = 0, u_rst_ack = 0;
 logic [63:0] u_addr = 0;
 logic [31:0] u_wdata = 0, u_rdata;
 logic        u_ready, u_err, u_start, u_srst, u_idle, u_busy, u_quiesce, u_hold, u_irq;
 logic [31:0] u_mon_st, u_mon_err, u_mon_pend, u_mon_mask, u_mon_rej;
 int          u_start_pulses = 0;

 npu_csr #(.BASE(64'h0)) u_csr_iso_unit (
  .clk_i             (aclk),
  .rst_ni            (aresetn),
  .isolate_i         (u_iso),
  .valid_i           (u_val),
  .write_i           (u_wr),
  .addr_i            (u_addr),
  .wdata_i           (u_wdata),
  .wstrb_i           (4'hf),
  .ready_o           (u_ready),
  .error_o           (u_err),
  .rdata_o           (u_rdata),
  .dma_addr_bits_i   (7'd32),
  .ram_first_i       ({128'd0, 64'h1000_0000}),
  .ram_last_i        ({128'd0, 64'h10FF_FFFF}),
  .ram_region_valid_i(3'b001),
  .start_o           (u_start),
  .soft_reset_o      (u_srst),
  .idle_o            (u_idle),
  .busy_o            (u_busy),
  .quiesce_o         (u_quiesce),
  .fault_hold_o      (u_hold),
  .irq_o             (u_irq),
  .m_o               (), .n_o(), .k_o(), .job_id_o(), .action_count_o(), .action_index_o(),
  .a_o               (), .b_o(), .c_o(),
  .stage_advance_i   (1'b0),
  .job_done_i        (1'b0),
  .job_error_i       (1'b0),
  .fault_i           (1'b0),
  .reset_ack_i       (u_rst_ack),
  .recovery_ack_i    (u_rec_ack),
  .engine_error_i    (32'd0),
  .monitor_status_o  (u_mon_st),
  .monitor_error_o   (u_mon_err),
  .monitor_pending_o (u_mon_pend),
  .monitor_mask_o    (u_mon_mask),
  .monitor_reject_o  (u_mon_rej),
  .a_broadcast_i     (1'b0),
  .a_broadcast_o     ()
 );

 always @(posedge aclk) if (aresetn && u_start) u_start_pulses <= u_start_pulses + 1;

 task automatic u_csr_wr(input logic [11:0] off, input logic [31:0] d);
  u_val = 1; u_wr = 1; u_addr = {52'd0, off}; u_wdata = d;
  @(posedge aclk); #1;
  u_val = 0; u_wr = 0;
 endtask

 task automatic run_csr_val1_val2_isolation_tests();
  int base_pulses;
  base_pulses = u_start_pulses;

  // Case 1: Valid job + isolate_i asserted on exact VAL1 cycle -> must enter QUIESCE(9), NEVER IDLE(16) or start_o!
  u_csr_wr(12'h020, 32'h1000_0000); u_csr_wr(12'h024, 32'd0);
  u_csr_wr(12'h028, 32'h1001_0000); u_csr_wr(12'h02C, 32'd0);
  u_csr_wr(12'h030, 32'h1002_0000); u_csr_wr(12'h034, 32'd0);
  u_csr_wr(12'h038, 32'd8); u_csr_wr(12'h03C, 32'd8); u_csr_wr(12'h040, 32'd64);
  u_csr_wr(12'h004, 32'd1); // Now in VAL1!
  if (u_mon_st != 32'd1) $fatal(1, "Expected VAL1 STATUS=1, got %0d", u_mon_st);
  u_iso = 1'b1; // Assert isolate_i during VAL1
  @(posedge aclk); #1; // Now in VAL2
  if (u_mon_st != 32'd1) $fatal(1, "Expected VAL2 STATUS=1, got %0d", u_mon_st);
  @(posedge aclk); #1; // Must transition VAL2 -> QUIESCE(9)!
  if (u_mon_st != 32'd9 || !u_quiesce)
   $fatal(1, "VAL1 isolate failed: expected STATUS=QUIESCE(9), got %0d", u_mon_st);
  if (u_start_pulses != base_pulses)
   $fatal(1, "VAL1 isolate illegally pulsed start_o!");
  // SOFT_RESET while isolate_i==1 must NOT bypass QUIESCE to IDLE!
  u_csr_wr(12'h004, 32'd2);
  if (u_mon_st != 32'd9)
   $fatal(1, "SOFT_RESET bypassed isolation in QUIESCE: got STATUS=%0d", u_mon_st);
  // RECOVER (recovery_ack_i) returns CSR cleanly to IDLE(16)
  u_rec_ack = 1'b1; @(posedge aclk); #1; u_rec_ack = 1'b0; u_iso = 1'b0;
  if (u_mon_st != 32'd16 || !u_idle)
   $fatal(1, "RECOVER from VAL1-QUIESCE failed: STATUS=%0d", u_mon_st);

  // Case 2: Valid job + isolate_i asserted on exact VAL2 cycle -> must enter QUIESCE(9), start_o==0!
  u_csr_wr(12'h020, 32'h1000_0000); u_csr_wr(12'h028, 32'h1001_0000); u_csr_wr(12'h030, 32'h1002_0000);
  u_csr_wr(12'h038, 32'd8); u_csr_wr(12'h03C, 32'd8); u_csr_wr(12'h040, 32'd64);
  u_csr_wr(12'h004, 32'd1); // VAL1 (u_iso == 0)
  @(posedge aclk); #1;      // VAL2 -> assert u_iso = 1 now!
  u_iso = 1'b1;
  @(posedge aclk); #1;      // Must enter QUIESCE(9)!
  if (u_mon_st != 32'd9 || u_start_pulses != base_pulses)
   $fatal(1, "VAL2 isolate failed: STATUS=%0d start_pulses=%0d", u_mon_st, u_start_pulses);
  u_rec_ack = 1'b1; @(posedge aclk); #1; u_rec_ack = 1'b0; u_iso = 1'b0;
  if (u_mon_st != 32'd16) $fatal(1, "RECOVER from VAL2-QUIESCE failed: STATUS=%0d", u_mon_st);

  // Case 3: Invalid job (M=0 -> BAD_DIM=1) + isolate_i during VAL1/VAL2 -> must report ERROR(4), NOT IDLE or QUIESCE!
  u_csr_wr(12'h020, 32'h1000_0000); u_csr_wr(12'h028, 32'h1001_0000); u_csr_wr(12'h030, 32'h1002_0000);
  u_csr_wr(12'h038, 32'd0); u_csr_wr(12'h03C, 32'd8); u_csr_wr(12'h040, 32'd64);
  u_csr_wr(12'h004, 32'd1); // VAL1
  u_iso = 1'b1;
  @(posedge aclk); #1;      // VAL2
  @(posedge aclk); #1;      // Must enter ERROR(4) with ERROR_CODE=1!
  if (u_mon_st != 32'd4 || u_mon_err != 32'd1)
   $fatal(1, "Invalid job + VAL1 isolate failed: expected STATUS=4 ERR=1, got STATUS=%0d ERR=%0d", u_mon_st, u_mon_err);
  u_iso = 1'b0;
  u_csr_wr(12'h010, 32'd2); // W1C error IRQ -> IDLE(16)
  if (u_mon_st != 32'd16) $fatal(1, "W1C after ERROR failed: STATUS=%0d", u_mon_st);

  $display("[CSR UNIT] PASS VAL1/VAL2 cycle-exact isolate_i (QUIESCE=9, ERROR priority, SOFT_RESET block, RECOVER=16)!");
 endtask

 task automatic run_subsys_isolation_test();
  logic [31:0] iso_st, npu_st;
  // Request isolation via AXI4-Lite ISO_CONTROL (0x1000 = 1)
  axil_write(16'h1000, 32'd1);
  // Poll ISO_STATUS (0x1004) until ISOLATED_ACK (bit 1) asserts (0x3)
  for (int i = 0; i < 32; i++) begin
   axil_read(16'h1004, iso_st);
   if (iso_st[1]) break;
  end
  if ((iso_st & 32'h3) != 32'h3)
   $fatal(1, "Subsystem isolation did not reach ISOLATED_ACK: iso_st=0x%08x", iso_st);
  // START while isolated must be rejected (REJECT_STATUS bit 0 = 1)
  axil_write(16'h0004, 32'd1);
  axil_read(16'h0018, npu_st);
  if (npu_st != 32'd1) $fatal(1, "Expected REJECT_STATUS=1 while isolated, got %0d", npu_st);
  // RECOVER (0x1000 = 2) -> RECOVER_ACK (0x7) -> RELEASE (0x1000 = 4) -> IDLE
  axil_write(16'h1000, 32'd2);
  axil_read(16'h1004, iso_st);
  if ((iso_st & 32'h7) != 32'h7)
   $fatal(1, "Expected RECOVER_ACK (0x7), got 0x%08x", iso_st);
  axil_write(16'h1000, 32'd4);
  axil_read(16'h1004, iso_st);
  axil_read(16'h0008, npu_st);
  if (iso_st != 32'd0 || npu_st != 32'd16)
   $fatal(1, "Subsystem did not cleanly release isolation: iso_st=0x%08x npu_st=%0d", iso_st, npu_st);
  $display("[SUBSYS ISO] PASS AXI4-Lite REQUEST -> ISOLATED_ACK -> RECOVER -> RELEASE!");
 endtask

 initial begin
  logic [31:0] val;
  for (int i = 0; i < M; i++)
   for (int k = 0; k < K; k++)
    A_mat[i][k] = byte'(((i * 37 + k * 13) % 251) - 125);
  for (int k = 0; k < K; k++)
   for (int j = 0; j < N; j++)
    B_mat[k][j] = byte'(((k * 19 + j * 29) % 251) - 125);
  for (int i = 0; i < M; i++) begin
   for (int j = 0; j < N; j++) begin
    int acc;
    acc = 0;
    for (int k = 0; k < K; k++) acc += int'(A_mat[i][k]) * int'(B_mat[k][j]);
    C_gold[i][j] = acc;
   end
  end

  repeat (8) @(posedge aclk);
  aresetn = 1'b1;
  repeat (8) @(posedge aclk);

  axil_read(16'h0000, val);
  if (val != 32'h4e50_5530) $fatal(1, "Bad NPU ID: 0x%08x", val);
  axil_read(16'h001C, val);
  if (val != 32'h0001_0000) $fatal(1, "Bad ABI version: 0x%08x", val);
  axil_read(16'h2004, val);
  if (val != 32'h5A45_4431) $fatal(1, "Bad ZED1 extension ID: 0x%08x", val);

  run_csr_val1_val2_isolation_tests();
  run_subsys_isolation_test();
  run_gemm_test(1'b0); // Standard ABI 1.0 layout
  run_gemm_test(1'b1); // Turbo A-Broadcast layout (zero redundant A copies!)

  if (leds[3] !== 1'b0 || leds[2:1] !== 2'b11 || leds[7:4] !== 4'b1111)
   $fatal(1, "Unexpected stretched LED state after clean overlap job: leds=0b%08b", leds);

  $display("PASS zedboard_subsys_tb: AXI4-Lite + S_AXI_HP0 64b DMA + IRQ + PerfCounters + A-Broadcast verified!");
  $finish;
 end
endmodule
