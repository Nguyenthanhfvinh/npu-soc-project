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
 logic        m_bvalid = 0, m_bready, m_rlast, m_rvalid, m_rready;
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

 // AXI4 64-bit slave model for S_AXI_HP0 with DDR-like behaviour:
 //  - accepts up to 8 read bursts (in-order, ID 0), first beat RD_LAT cycles after AR acceptance
 //  - pseudo-random ARREADY / RVALID / AWREADY / WREADY / BVALID stalls when stall_en = 1
 //  - records the maximum number of read bursts in flight and the total read beats
 int          RD_LAT = 1;
 bit          inj_rlast = 0;   // one-shot: end the next multi-beat read burst after its first beat
 bit          stall_en = 0;
 logic [31:0] lfsr = 32'hACE1_2026;
 always @(posedge aclk) lfsr <= {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
 wire stall_ar = stall_en && (lfsr[3:0] == 4'h5);
 wire stall_r  = stall_en && (lfsr[6:4] == 3'h2);
 wire stall_aw = stall_en && (lfsr[9:8] == 2'h1);
 wire stall_w  = stall_en && (lfsr[12:10] == 3'h3);

 typedef struct { logic [31:0] addr; int beats; longint ready_at; } rd_burst_t;
 rd_burst_t   rq[$];
 longint      cyc = 0;
 int          rd_beat = 0;
 int          max_rd_out = 0, rd_beats_total = 0, ar_total = 0;
 logic        wr_busy = 0;
 logic [31:0] wr_addr = 0;
 int          b_delay = 0;

 always @(posedge aclk) cyc <= cyc + 1;

 assign m_arready = aresetn && (rq.size() < 8) && !stall_ar;
 assign m_awready = aresetn && !wr_busy && !m_bvalid && (b_delay == 0) && !stall_aw;
 assign m_wready  = wr_busy && !stall_w;

 always_comb begin
  m_rvalid = 1'b0; m_rlast = 1'b0; m_rdata = 64'd0;
  if (rq.size() > 0 && cyc >= rq[0].ready_at && !stall_r) begin
   int idx;
   m_rvalid = 1'b1;
   m_rlast  = (rd_beat == rq[0].beats - 1) || (inj_rlast && rq[0].beats > 1);
   idx = int'(rq[0].addr - DDR_BASE) + rd_beat * 8;
   for (int b = 0; b < 8; b++) m_rdata[8*b +: 8] = ddr[idx + b];
  end
 end

 always @(posedge aclk or negedge aresetn) begin
  if (!aresetn) begin
   rq.delete(); rd_beat <= 0; wr_busy <= 0; m_bvalid <= 0; b_delay <= 0;
  end else begin
   if (m_rvalid && m_rready) begin
    if (!dut.u_impl.tm_owner_q) rd_beats_total <= rd_beats_total + 1;
    if (m_rlast) begin
     if (rd_beat != rq[0].beats - 1) inj_rlast = 0;
     void'(rq.pop_front()); rd_beat <= 0;
    end
    else rd_beat <= rd_beat + 1;
   end
   if (m_arvalid && m_arready) begin
    rd_burst_t nb;
    if (m_arid != 0 || m_arsize != 3'd3 || m_arburst != 2'd1)
     $fatal(1, "Bad AR attributes id=%0d size=%0d burst=%0d", m_arid, m_arsize, m_arburst);
    if ((m_araddr & 32'hFFF) + (int'(m_arlen) + 1) * 8 > 4096)
     $fatal(1, "AR burst crosses a 4 KB boundary: addr=0x%08x len=%0d", m_araddr, m_arlen);
    nb.addr = m_araddr; nb.beats = int'(m_arlen) + 1; nb.ready_at = cyc + RD_LAT;
    rq.push_back(nb);
    if (!dut.u_impl.tm_owner_q) ar_total <= ar_total + 1;
   end
   if (rq.size() > max_rd_out && !dut.u_impl.tm_owner_q) max_rd_out <= rq.size();

   if (m_awvalid && m_awready) begin
    if ((m_awaddr & 32'hFFF) + (int'(m_awlen) + 1) * 8 > 4096)
     $fatal(1, "AW burst crosses a 4 KB boundary: addr=0x%08x len=%0d", m_awaddr, m_awlen);
    wr_busy <= 1; wr_addr <= m_awaddr;
   end
   if (m_wvalid && m_wready) begin
    int widx;
    widx = int'(wr_addr - DDR_BASE);
    for (int b = 0; b < 8; b++) if (m_wstrb[b]) ddr[widx + b] <= m_wdata[8*b +: 8];
    wr_addr <= wr_addr + 32'd8;
    if (m_wlast) begin
     wr_busy <= 0;
     if (stall_en) b_delay <= 6; else m_bvalid <= 1;
    end
   end
   if (b_delay > 0) begin
    b_delay <= b_delay - 1;
    if (b_delay == 1) m_bvalid <= 1;
   end
   if (m_bvalid && m_bready) m_bvalid <= 0;
  end
 end

 // Watchdog timer so simulation never hangs
 initial begin
  #200_000_000;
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

 // Generic GEMM job through AXI4-Lite + HP0. ext_opts = EXT_CTRL bits:
 //   bit0 OPT_A_BROADCAST, bit2 OPT_TRIM_K, bit3 OPT_DMA_PIPE (bit1 PERF_CLEAR is always set here)
 bit fused_watch, reject_watch, fc_watch;
 logic [31:0] fused_base;
 cnn_bus_properties pp_bus(aclk,aresetn,fused_watch,reject_watch,fc_watch,
   m_awvalid && m_awready,m_wvalid && m_wready,m_bvalid && m_bready,irq,
   m_awaddr,fused_base,m_awlen,m_wstrb);

 logic pp_start = 0, pp_clear = 0;
 logic [2047:0] pp_acc;
 logic pp_ready, pp_done, pp_we;
 logic [4:0] pp_addr;
 logic [5:0] pp_words;
 logic [63:0] pp_data, expected_row[8];
 int pp_hits;
 npu_collector pp_col(.clk_i(aclk),.rst_ni(aresetn),.sync_clear_i(pp_clear),.start_i(pp_start),
   .cnn_int8_i(1'b1),.rows_i(4'd8),.accumulators_i(pp_acc),.ready_o(pp_ready),
   .done_o(pp_done),.done_ready_i(1'b1),.we_o(pp_we),.addr_o(pp_addr),.data_o(pp_data),
   .words_o(pp_words));
 // NL: PP-02. Each packed row equals the independent signed reference for all channels.
 a_pp_math: assert property (@(posedge aclk) disable iff(!aresetn)
   pp_we |-> pp_addr < 8 && pp_data == expected_row[pp_addr[2:0]]) else $fatal(1,"PP-02");
 cover property (@(posedge aclk) pp_we);
 always @(posedge aclk) if (pp_we) pp_hits <= pp_hits+1;

 task automatic run_math();
  int start_hits, acc;
  longint threshold;
  // Clear in flight before the first packed write. A later job must replace every partial pair.
  @(negedge aclk); pp_start = 1;
  @(negedge aclk); pp_start = 0;
  repeat (4) @(negedge aclk);
  pp_clear = 1; @(negedge aclk); pp_clear = 0;
  repeat (5) @(negedge aclk);
  if (pp_we || pp_done || !pp_ready || pp_hits != 0) $fatal(1,"PP clear");
  for (int q=0; q<=127; q++) begin
   threshold = (((2*q+1)*(64'sd1<<38))+1697394385)/1697394386;
   for (int r=0; r<8; r++)
    for (int c=0; c<8; c++) begin
     case(r)
      0: acc = 32'sh80000000;
      1: acc = 32'sh7fffffff;
      2: acc = -cnn_reference::bias(c);
      default: acc = int'(threshold) - cnn_reference::bias(c) + r - 5;
     endcase
     pp_acc[(r*8+c)*32+:32] = acc;
     expected_row[r][c*8+:8] = cnn_reference::activation(acc,c);
    end
   start_hits = pp_hits;
   pp_start=1; @(negedge aclk); pp_start=0;
   while (!pp_done) @(negedge aclk);
   if (pp_words!=32 || pp_hits-start_hits!=8) $fatal(1,"PP packed count");
   @(negedge aclk);
  end
  $display("PP-02 PASS: 8192 INT32/channel samples, 1024 packed rows");
 endtask
 int last_tot_cyc;
 bit tme_hook = 0;   // run_gemm_test starts a TME job right after the NPU START (see tme_kick)
 task automatic run_gemm_test(input int M, input int N, input int K, input logic [3:0] ext_opts,
                              input logic [31:0] b_base, input string tag, input bit fused=0);
  logic [31:0] st, tot_cyc, comp_cyc, rd_cyc, wr_cyc, ovl_cyc, ctl;
  int a_base, c_base, MT, NT, Q, beats0;
  bit bcast_mode;
  byte signed A_mat[][];
  byte signed B_mat[][];
  int  signed C_gold[][];
  a_base = 32'h1000_0000;
  c_base = fused ? b_base - 5440 : 32'h1003_0000;
  MT = (M + 7) / 8; NT = (N + 7) / 8; Q = (K + 63) / 64;
  bcast_mode = ext_opts[0];

  A_mat = new[M]; foreach (A_mat[i]) A_mat[i] = new[K];
  B_mat = new[K]; foreach (B_mat[i]) B_mat[i] = new[N];
  C_gold = new[M]; foreach (C_gold[i]) C_gold[i] = new[N];
  for (int i = 0; i < M; i++) for (int k = 0; k < K; k++) A_mat[i][k] = byte'(((i * 37 + k * 13 + M) % 251) - 125);
  for (int k = 0; k < K; k++) for (int j = 0; j < N; j++) B_mat[k][j] = byte'(((k * 19 + j * 29 + K) % 251) - 125);
  for (int i = 0; i < M; i++) for (int j = 0; j < N; j++) begin
   int acc; acc = 0;
   for (int k = 0; k < K; k++) acc += int'(A_mat[i][k]) * int'(B_mat[k][j]);
   C_gold[i][j] = acc;
  end

  if (m_awcache !== 4'b0010 || m_arcache !== 4'b0011)
   $fatal(1, "Unexpected AXI cache attributes: awcache=%b arcache=%b", m_awcache, m_arcache);

  // Poison everything with 0x7f: with OPT_TRIM_K the K words beyond K are never written, so the
  // engine must not depend on them; in broadcast mode A slots for nj > 0 are never written.
  for (int i = 0; i < 262144; i++) ddr[i] = 8'h7f;
  for (int mi = 0; mi < MT; mi++)
   for (int nj = 0; nj < (bcast_mode ? 1 : NT); nj++)
    for (int c = 0; c < Q; c++)
     for (int kk = 0; kk < 64; kk++) begin
      int gk, off, tile;
      gk = c * 64 + kk;
      if (gk >= K && ext_opts[2]) continue;
      tile = bcast_mode ? mi : (mi * NT + nj);
      off = (a_base - DDR_BASE) + (tile * Q + c) * 512 + kk * 8;
      for (int lane = 0; lane < 8; lane++)
       ddr[off + lane] = (mi * 8 + lane < M && gk < K) ? byte'(A_mat[mi * 8 + lane][gk]) : 8'd0;
     end
  // ABI 1.0: B is laid out per output tile (mi, nj) -> B strip repeated for every M tile
  for (int mi = 0; mi < MT; mi++)
  for (int nj = 0; nj < NT; nj++)
   for (int c = 0; c < Q; c++)
    for (int kk = 0; kk < 64; kk++) begin
     int gk, off;
     gk = c * 64 + kk;
     if (gk >= K && ext_opts[2]) continue;
     off = (b_base - DDR_BASE) + ((mi * NT + nj) * Q + c) * 512 + kk * 8;
     for (int lane = 0; lane < 8; lane++)
      ddr[off + lane] = (nj * 8 + lane < N && gk < K) ? byte'(B_mat[gk][nj * 8 + lane]) : 8'd0;
    end
  for (int i = 0; i < MT * NT * (fused ? 64 : 256); i++) ddr[(c_base - DDR_BASE) + i] = 8'haa;

  axil_write(16'h2000, {27'd0, fused, ext_opts[3:2], 1'b1, ext_opts[0]});
  axil_read(16'h2000, ctl);
  if (ctl != {27'd0, fused, ext_opts[3:2], 1'b0, ext_opts[0]}) $fatal(1, "EXT_CTRL readback 0x%0x", ctl);

  max_rd_out = 0; rd_beats_total = 0; ar_total = 0;
  axil_write(16'h000C, 32'd3);
  axil_write(16'h0020, a_base); axil_write(16'h0024, 32'd0);
  axil_write(16'h0028, b_base); axil_write(16'h002C, 32'd0);
  axil_write(16'h0030, c_base); axil_write(16'h0034, 32'd0);
  axil_write(16'h0038, M);
  axil_write(16'h003C, N);
  axil_write(16'h0040, K);
  axil_write(16'h0004, 32'd1);
  if (tme_hook) tme_kick();

  if (fused) begin
   fused_base = c_base; fused_watch = 1;
   axil_write(16'h2000, {28'd0,ext_opts[3:2],1'b0,ext_opts[0]});
  end
  while (!irq) @(posedge aclk);
  @(negedge aclk);
  fused_watch = 0;
  axil_read(16'h0008, st);
  if (st != 32'd2) $fatal(1, "[%s] Expected STATUS=DONE(2), got %0d", tag, st);
  axil_write(16'h0010, 32'd1);
  repeat (4) @(posedge aclk);
  if (irq) $fatal(1, "IRQ did not deassert after W1C");

  axil_read(16'h2008, tot_cyc);
  axil_read(16'h200C, comp_cyc);
  axil_read(16'h2010, rd_cyc);
  axil_read(16'h2014, wr_cyc);
  axil_read(16'h2018, ovl_cyc);
  last_tot_cyc = tot_cyc;
  $display("[SUBSYS %-20s] PASS GEMM %0dx%0dx%0d opts=0x%0x lat=%0d stall=%0d: total=%0d cyc, comp=%0d, dma_rd=%0d, dma_wr=%0d, ovl=%0d | AR=%0d rd_beats=%0d max_rd_in_flight=%0d",
           tag, M, N, K, ext_opts, RD_LAT, stall_en, tot_cyc, comp_cyc, rd_cyc, wr_cyc, ovl_cyc, ar_total, rd_beats_total, max_rd_out);
  if (tot_cyc == 0 || comp_cyc == 0)
   $fatal(1, "Performance counters failed to record activity");
  if (Q > 1 && ovl_cyc == 0)
   $fatal(1, "No ping-pong overlap recorded for a multi-chunk job");
  if (!ext_opts[3] && max_rd_out > 1) $fatal(1, "[%s] >1 read burst in flight without OPT_DMA_PIPE", tag);
  if (ext_opts[3] && RD_LAT > 4 && rd_beats_total > 64 && max_rd_out < 2)
   $fatal(1, "[%s] OPT_DMA_PIPE never had more than one read burst in flight", tag);
  beats0 = MT * NT * Q * 128;  // untrimmed beat count (A + B, 64 beats each per chunk)
  if (!ext_opts[2] && rd_beats_total != beats0)
   $fatal(1, "[%s] read beats %0d, expected %0d", tag, rd_beats_total, beats0);
  if (ext_opts[2] && rd_beats_total != MT * NT * 2 * K)
   $fatal(1, "[%s] trimmed read beats %0d, expected %0d", tag, rd_beats_total, MT * NT * 2 * K);

  if (fused) begin
   for (int i=0; i<680; i++)
    for (int j=0; j<8; j++) begin
     byte unsigned expected;
     expected = i<M ? cnn_reference::activation(C_gold[i][j],j) : 0;
     if (ddr[c_base-DDR_BASE+i*8+j] !== expected)
      $fatal(1,"PP activation mismatch pixel=%0d channel=%0d",i,j);
    end
   $display("PP-03 PASS: 5440 bytes, 85 contiguous tiles, four zero padding rows");
  end else begin
  for (int i = 0; i < M; i++)
   for (int j = 0; j < N; j++) begin
    int tile_idx, elem_off, got;
    tile_idx = (i / 8) * NT + (j / 8);
    elem_off = (c_base - DDR_BASE) + tile_idx * 256 + ((i % 8) * 8 + (j % 8)) * 4;
    got = {ddr[elem_off+3], ddr[elem_off+2], ddr[elem_off+1], ddr[elem_off+0]};
    if (got !== C_gold[i][j])
     $fatal(1, "[%s] Mismatch at C[%0d][%0d]: got %0d, expected %0d", tag, i, j, got, C_gold[i][j]);
   end
  end
 endtask

 // Direct cycle-exact unit instance for npu_csr VAL1 / VAL2 isolation & validation-priority verification
 logic        u_iso = 0, u_val = 0, u_wr = 0, u_rec_ack = 0, u_rst_ack = 0;
 logic [63:0] u_addr = 0;
 logic [31:0] u_wdata = 0, u_rdata;
 logic        u_ready, u_err, u_start, u_srst, u_idle, u_busy, u_quiesce, u_hold, u_irq;
 logic [31:0] u_mon_st, u_mon_err, u_mon_pend, u_mon_mask, u_mon_rej;
 logic u_fused = 0, u_snap;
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
  .cnn_int8_i        (u_fused), .cnn_int8_o(u_snap),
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

 // PP-01/04 and HAS section 6: test the exact packed span with a mode change in VAL1.
 task automatic check_fused_c(input logic [63:0] c_addr, input int error_code);
  int starts;
  starts=u_start_pulses;
  u_csr_wr(12'h020,32'h1000_0000); u_csr_wr(12'h028,32'h1001_0000);
  u_csr_wr(12'h030,c_addr[31:0]); u_csr_wr(12'h034,c_addr[63:32]);
  u_csr_wr(12'h038,676); u_csr_wr(12'h03c,8); u_csr_wr(12'h040,9);
  u_fused=1; u_csr_wr(12'h004,1); u_fused=0;
  repeat(4) @(negedge aclk);
  if (u_snap!==1 || u_mon_err!==error_code ||
      u_start_pulses != starts+(error_code==0) || u_mon_st !== (error_code==0 ? 1 : 4))
   $fatal(1,"PP validation c=%h code=%0d observed=%0d status=%0d",c_addr,error_code,u_mon_err,u_mon_st);
  u_rec_ack=1; @(posedge aclk); #1; u_rec_ack=0;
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

 // ===================================================================== Tensor Move Engine (TME, +0x2100)
 // Reference model: expand both walks into byte-address lists; byte k of the source stream lands on
 // destination byte k. Every test compares the whole 256 KiB DDR image (no stray or missing writes).
 typedef struct packed {
  logic [31:0]      addr;
  logic [31:0]      run;
  logic [3:0][31:0] cnt;
  logic [3:0][31:0] str;
 } tme_walk_t;
 logic [7:0]  tme_exp [0:262143];
 int unsigned tme_tmp[$], tme_sq[$], tme_dq[$];
 int          tme_overlap_cyc = 0;
 always @(posedge aclk) if (dut.u_impl.tm_owner_q && dut.u_impl.hw_measuring_q) tme_overlap_cyc <= tme_overlap_cyc + 1;

 function automatic tme_walk_t tw(input int unsigned addr, input int run,
                                  input int c1 = 1, input int s1 = 0, input int c2 = 1, input int s2 = 0,
                                  input int c3 = 1, input int s3 = 0, input int c4 = 1, input int s4 = 0);
  tme_walk_t w;
  w.addr = addr; w.run = run;
  w.cnt[0] = c1; w.cnt[1] = c2; w.cnt[2] = c3; w.cnt[3] = c4;
  w.str[0] = s1; w.str[1] = s2; w.str[2] = s3; w.str[3] = s4;
  return w;
 endfunction

 function automatic void tme_expand(input tme_walk_t w);
  tme_tmp.delete();
  for (int i4 = 0; i4 < int'(w.cnt[3]); i4++)
   for (int i3 = 0; i3 < int'(w.cnt[2]); i3++)
    for (int i2 = 0; i2 < int'(w.cnt[1]); i2++)
     for (int i1 = 0; i1 < int'(w.cnt[0]); i1++) begin
      int unsigned b;
      b = w.addr + i1 * int'(w.str[0]) + i2 * int'(w.str[1]) + i3 * int'(w.str[2]) + i4 * int'(w.str[3]);
      for (int k = 0; k < int'(w.run); k++) tme_tmp.push_back(b + k);
     end
 endfunction

 task automatic tme_program(input tme_walk_t s, input tme_walk_t d);
  axil_write(16'h2120, s.addr); axil_write(16'h2124, s.run);
  axil_write(16'h2150, d.addr); axil_write(16'h2154, d.run);
  for (int k = 0; k < 4; k++) begin
   axil_write(16'(16'h2128 + 8 * k), s.cnt[k]); axil_write(16'(16'h212C + 8 * k), s.str[k]);
   axil_write(16'(16'h2158 + 8 * k), d.cnt[k]); axil_write(16'(16'h215C + 8 * k), d.str[k]);
  end
 endtask

 // Expected image = current DDR with the destination bytes replaced.
 task automatic tme_prepare(input tme_walk_t s, input tme_walk_t d, input bit expect_ok);
  for (int i = 0; i < 262144; i++) tme_exp[i] = ddr[i];
  tme_sq.delete(); tme_dq.delete();
  if (!expect_ok) return;
  tme_expand(s); tme_sq = tme_tmp;
  tme_expand(d); tme_dq = tme_tmp;
  if (tme_sq.size() != tme_dq.size()) $fatal(1, "TME test bug: %0d src vs %0d dst bytes", tme_sq.size(), tme_dq.size());
  foreach (tme_dq[k]) begin
   if (tme_sq[k] - DDR_BASE >= 262144 || tme_dq[k] - DDR_BASE >= 262144)
    $fatal(1, "TME test bug: byte %0d outside the simulated DDR (src 0x%08x dst 0x%08x)", k, tme_sq[k], tme_dq[k]);
   tme_exp[tme_dq[k] - DDR_BASE] = ddr[tme_sq[k] - DDR_BASE];
  end
 endtask

 task automatic tme_wait(output logic [31:0] st);
  int n;
  n = 0;
  do begin
   axil_read(16'h2108, st);
   n++;
   if (n > 100000) $fatal(1, "TME did not finish, STATUS=0x%08x", st);
  end while (st[0]);
 endtask

 task automatic tme_finish(input string tag, input int exp_code, input int nbytes);
  logic [31:0] st, cyc;
  tme_wait(st);
  axil_read(16'h210C, cyc);
  if (exp_code == 0 && (st[2:1] != 2'b01 || st[15:8] != 0))
   $fatal(1, "[TME %s] expected DONE, STATUS=0x%08x", tag, st);
  if (exp_code != 0 && (st[2:1] != 2'b10 || st[15:8] != exp_code))
   $fatal(1, "[TME %s] expected ERROR code %0d, STATUS=0x%08x", tag, exp_code, st);
  for (int i = 0; i < 262144; i++)
   if (ddr[i] !== tme_exp[i])
    $fatal(1, "[TME %s] DDR mismatch at 0x%08x: got 0x%02x expected 0x%02x", tag, DDR_BASE + i, ddr[i], tme_exp[i]);
  axil_write(16'h2108, 32'h6);
  axil_read(16'h2108, st);
  if (st != 32'd0) $fatal(1, "[TME %s] STATUS not cleared by W1C: 0x%08x", tag, st);
  if (dut.u_impl.tm_owner_q) $fatal(1, "[TME %s] HP0 bus not released", tag);
  if (exp_code == 0)
   $display("[TME %-26s] PASS %6d bytes in %6d cyc (%0.2f B/cyc) lat=%0d stall=%0d", tag, nbytes, cyc,
            real'(nbytes) / real'(cyc), RD_LAT, stall_en);
  else
   $display("[TME %-26s] PASS error code %0d reported, DDR untouched", tag, exp_code);
 endtask

 task automatic tme_test(input string tag, input tme_walk_t s, input tme_walk_t d, input int exp_code = 0,
                         input bit fill = 1);
  if (fill) for (int i = 0; i < 262144; i++) ddr[i] = 8'($urandom);
  tme_prepare(s, d, exp_code == 0);
  tme_program(s, d);
  axil_write(16'h2104, 32'd1);
  tme_finish(tag, exp_code, tme_dq.size());
 endtask

 // Started from inside run_gemm_test right after the NPU START: 64x96 INT8 transpose in 0x1002_xxxx,
 // a region the GEMM jobs never touch. The DDR image is compared only after the GEMM has been checked.
 task automatic tme_kick();
  tme_walk_t s, d;
  for (int i = 'h20000; i < 'h30000; i++) ddr[i] = 8'($urandom);
  s = tw(32'h1002_0000, 1, 64, 96, 96, 1);
  d = tw(32'h1002_8000, 6144);
  tme_prepare(s, d, 1'b1);
  tme_program(s, d);
  axil_write(16'h2104, 32'd1);
 endtask

 task automatic axil_write_resp(input logic [15:0] addr, input logic [31:0] data, output logic [1:0] resp);
  logic aw_done, w_done;
  aw_done = 0; w_done = 0;
  @(posedge aclk); #1;
  awaddr = addr; awvalid = 1; wdata = data; wstrb = 4'hf; wvalid = 1; bready = 1;
  while (!(aw_done && w_done)) begin
   #3;
   if (awvalid && awready) aw_done = 1;
   if (wvalid  && wready)  w_done  = 1;
   @(posedge aclk); #1;
   if (aw_done) awvalid = 0;
   if (w_done)  wvalid  = 0;
  end
  while (!bvalid) begin #3; if (bvalid) break; @(posedge aclk); #1; end
  resp = bresp;
  @(posedge aclk); #1;
  bready = 0;
 endtask

 // Random descriptors: random 5-level source walk (negative / zero strides, any alignment) inside
 // 0x1000_0000..0x1001_FFFF, destination = random factorisation of the same byte count with gaps
 // (never writes a byte twice) inside 0x1002_0000..0x1003_FFFF.
 task automatic tme_random(input int iters);
  for (int it = 0; it < iters; it++) begin
   tme_walk_t s, d;
   int c[4], st[4], lim[4];
   int run, T, omin, omax, dr, q, e, g1;
   int dv[$];
   run = $urandom_range(1, 40);
   c[0] = $urandom_range(1, 6); c[1] = $urandom_range(1, 4); c[2] = $urandom_range(1, 3); c[3] = $urandom_range(1, 2);
   lim[0] = 96; lim[1] = 400; lim[2] = 1500; lim[3] = 4000;
   omin = 0; omax = run - 1;
   for (int k = 0; k < 4; k++) begin
    st[k] = ($urandom_range(0, 5) == 0) ? 0 : int'($urandom_range(0, 2 * lim[k])) - lim[k];
    if (st[k] < 0) omin += (c[k] - 1) * st[k]; else omax += (c[k] - 1) * st[k];
   end
   s = tw(32'h1000_0000 - omin + $urandom_range(0, 'h1_0000 - (omax - omin) - 1), run,
          c[0], st[0], c[1], st[1], c[2], st[2], c[3], st[3]);
   T = run * c[0] * c[1] * c[2] * c[3];
   dv.delete();
   for (int x = 1; x <= T && x <= 1024; x++) if (T % x == 0) dv.push_back(x);
   dr = dv[$urandom_range(0, dv.size() - 1)];
   q = T / dr;
   dv.delete();
   for (int x = 1; x <= q; x++) if (q % x == 0) dv.push_back(x);
   e = dv[$urandom_range(0, dv.size() - 1)];
   g1 = $urandom_range(0, 9);
   d = tw(32'h1002_0000 + $urandom_range(0, 'h1000), dr, e, dr + g1, q / e, e * (dr + g1) + $urandom_range(0, 20));
   stall_en = $urandom_range(0, 1);
   RD_LAT = $urandom_range(1, 24);
   tme_test($sformatf("random %0d", it), s, d);
  end
 endtask

 task automatic run_tme_tests();
  logic [31:0] val;
  logic [1:0]  resp;
  axil_read(16'h2100, val);
  if (val != 32'h544D_4531) $fatal(1, "Bad TME ID 0x%08x", val);
  axil_read(16'h2114, val);
  if (val[15:0] != 16'd512) $fatal(1, "Bad TME CAPS 0x%08x", val);
  axil_write_resp(16'h2118, 32'd0, resp);
  if (resp != 2'b10) $fatal(1, "TME unmapped write must SLVERR, got %0d", resp);

  RD_LAT = 1; stall_en = 0;
  // Reshape / Flatten: plain copy, unaligned source and destination
  tme_test("reshape copy unaligned", tw(32'h1000_0003, 1000), tw(32'h1002_0005, 1000));
  // Concat along C (HWC, 5x7 pixels): A (C=3) then B (C=5) into an 8-channel output
  tme_test("concat C part A", tw(32'h1000_0000, 105), tw(32'h1002_0000, 3, 35, 8));
  tme_test("concat C part B", tw(32'h1000_1000, 175), tw(32'h1002_0003, 5, 35, 8), 0, 0);
  // Slice x[2:8, 3:10, 4:12] of a 10x12x16 HWC tensor
  tme_test("slice HWC", tw(32'h1000_0000 + (2 * 12 + 3) * 16 + 4, 8, 7, 16, 6, 192), tw(32'h1002_0000, 336));
  // Nearest-neighbour upsample x2 of a 6x5x3 HWC tensor (stride-0 repeats)
  tme_test("upsample2x 6x5x3", tw(32'h1000_0000, 3, 2, 0, 5, 3, 2, 0, 6, 15), tw(32'h1002_0000, 360));
  // Transposes
  tme_test("transpose int8 13x21", tw(32'h1000_0000, 1, 13, 21, 21, 1), tw(32'h1002_0000, 273));
  tme_test("transpose int32 9x11", tw(32'h1000_0000, 4, 9, 44, 11, 4), tw(32'h1002_0001, 396));
  tme_test("NCHW->NHWC int16", tw(32'h1000_0000, 2, 3, 40, 5, 2, 4, 10), tw(32'h1002_0000, 120));
  // Reverse row order (negative stride) and a long copy straddling 4 KiB pages into a gapped layout
  tme_test("flip rows (stride<0)", tw(32'h1000_0000 + 19 * 16, 16, 20, -16), tw(32'h1002_0000, 320));
  tme_test("9000B 4K-crossing scatter", tw(32'h1000_0F81, 9000), tw(32'h1002_0FF3, 100, 90, 128));
  // MNIST-CNN sized feature map 13x13x8 -> 26x26x8, then the same under DDR latency + stalls
  tme_test("upsample2x 13x13x8", tw(32'h1000_0000, 8, 2, 0, 13, 8, 2, 0, 13, 104), tw(32'h1002_0000, 5408));
  RD_LAT = 20; stall_en = 1;
  tme_test("upsample2x 13x13x8 stall", tw(32'h1000_0000, 8, 2, 0, 13, 8, 2, 0, 13, 104), tw(32'h1002_0000, 5408));
  tme_test("transpose int8 64x96 stall", tw(32'h1000_0000, 1, 64, 96, 96, 1), tw(32'h1002_0000, 6144));
  tme_test("copy 32KiB stall", tw(32'h1000_0000, 32768), tw(32'h1002_0000, 32768));
  RD_LAT = 1; stall_en = 0;
  tme_test("copy 32KiB", tw(32'h1000_0000, 32768), tw(32'h1002_0000, 32768));

  // Validation and range errors: nothing may reach DDR
  tme_test("err size mismatch", tw(32'h1000_0000, 10), tw(32'h1002_0000, 12), 2);
  tme_test("err zero count", tw(32'h1000_0000, 10, 0, 4), tw(32'h1002_0000, 10), 1);
  tme_test("err > 16 MiB", tw(32'h1000_0000, 65535, 65535, 1), tw(32'h1002_0000, 65535, 65535, 1), 3);
  tme_test("err dst outside window", tw(32'h1000_0000, 64), tw(32'h0FFF_FF00, 64), 4);
  tme_test("err src crosses window", tw(32'h10FF_FFF8, 64), tw(32'h1002_0000, 64), 4);

  // Descriptor lock while busy + ABORT, then recovery
  for (int i = 0; i < 262144; i++) ddr[i] = 8'($urandom);
  RD_LAT = 20; stall_en = 1;
  tme_program(tw(32'h1000_0000, 1, 200, 300, 300, 1), tw(32'h1002_0000, 60000));
  axil_write(16'h2104, 32'd1);
  repeat (300) @(posedge aclk);
  axil_write_resp(16'h2120, 32'h1000_0000, resp);
  if (resp != 2'b10) $fatal(1, "TME descriptor write while busy must SLVERR");
  axil_write_resp(16'h2104, 32'd1, resp);
  if (resp != 2'b10) $fatal(1, "TME START while busy must SLVERR");
  axil_write(16'h2104, 32'd2);
  tme_wait(val);
  if (val[2:1] != 2'b10 || val[15:8] != 8) $fatal(1, "TME abort: STATUS=0x%08x", val);
  if (dut.u_impl.tm_owner_q) $fatal(1, "TME abort: bus not released");
  axil_write(16'h2108, 32'h6);
  $display("[TME abort                     ] PASS ABORT mid-job -> code 8, bus released, descriptor lock SLVERR");
  tme_test("after abort", tw(32'h1000_0000, 1, 13, 21, 21, 1), tw(32'h1002_0000, 273));

  // Protocol error: a read burst ends early (RLAST on beat 0). The engine must report code 7, drain and
  // release the bus; the bytes reserved for the broken burst must not leak into the next job
  // (TME_clean_start asserts an empty reservation when the next job takes the bus).
  for (int r = 0; r < 4; r++) begin
   tme_program(tw(32'h1000_0000, 4096), tw(32'h1002_0000, 4096));
   inj_rlast = 1;
   axil_write(16'h2104, 32'd1);
   tme_wait(val);
   if (inj_rlast) $fatal(1, "TME RLAST injection never hit a multi-beat burst");
   if (val[2:1] != 2'b10 || val[15:8] != 7) $fatal(1, "TME early RLAST: STATUS=0x%08x", val);
   if (dut.u_impl.tm_owner_q) $fatal(1, "TME early RLAST: bus not released");
   axil_write(16'h2108, 32'h6);
  end
  $display("[TME early RLAST x4            ] PASS protocol error code 7, bus released");

  // IRQ mode + error while bursts are still draining. An ISR reads STATUS and W1Cs it as soon as the
  // IRQ rises: the IRQ must only come once the job has retired, must carry the error, and no DONE may
  // appear afterwards (the error must not be turned into a successful completion).
  begin
   int n;
   logic [31:0] st2;
   tme_program(tw(32'h1000_0000, 4096), tw(32'h1002_0000, 4096));
   inj_rlast = 1;
   axil_write(16'h2104, 32'h5);               // START + IRQ_EN
   n = 0;
   while (!irq) begin
    @(posedge aclk);
    n = n + 1;
    if (n > 200000) $fatal(1, "TME error IRQ never asserted");
   end
   axil_read(16'h2108, val);                  // what the ISR sees
   axil_write(16'h2108, 32'h6);               // ISR acknowledges
   if (val[0] || val[2:1] != 2'b10 || val[15:8] != 7)
    $fatal(1, "TME IRQ before retirement or wrong outcome: STATUS=0x%08x", val);
   tme_wait(st2);
   repeat (20) @(posedge aclk);
   axil_read(16'h2108, st2);
   if (st2 != 0 || irq) $fatal(1, "TME reported a second outcome after the error IRQ: STATUS=0x%08x", st2);
   axil_write(16'h2104, 32'h0);
   $display("[TME IRQ + error while draining] PASS IRQ only after retirement, error kept, no late DONE");
  end
  tme_test("copy after RLAST errors", tw(32'h1000_0000, 32768), tw(32'h1002_0000, 32768));

  // IRQ: enabled completion raises irq_o, W1C drops it
  for (int i = 0; i < 262144; i++) ddr[i] = 8'($urandom);
  tme_prepare(tw(32'h1000_0000, 64), tw(32'h1002_0000, 64), 1'b1);
  tme_program(tw(32'h1000_0000, 64), tw(32'h1002_0000, 64));
  axil_write(16'h2104, 32'h5);
  for (int i = 0; i < 5000 && !irq; i++) @(posedge aclk);
  if (!irq) $fatal(1, "TME IRQ did not assert");
  tme_finish("irq completion", 0, 64);
  if (irq) $fatal(1, "TME IRQ did not deassert after W1C");
  axil_write(16'h2104, 32'h0);

  tme_random(40);
  RD_LAT = 1; stall_en = 0;
 endtask

  // NPU GEMM and TME transpose launched back to back: both must be bit-exact, and the TME must
  // actually have owned the bus while the NPU job was in flight.
  task automatic run_tme_concurrent();
   RD_LAT = 20; stall_en = 1;
   tme_overlap_cyc = 0;
   tme_hook = 1;
   run_gemm_test(9, 17, 300, 4'b1101, 32'h1001_0000, "gemm || tme");
   tme_hook = 0;
   // The GEMM (already checked) wrote its own buffers after tme_kick took the reference image:
   // take those over, so the compare covers exactly the TME's 0x1002_xxxx region.
   for (int i = 0; i < 262144; i++) if (i < 'h20000 || i >= 'h30000) tme_exp[i] = ddr[i];
   tme_finish("transpose || gemm", 0, 6144);
   if (tme_overlap_cyc == 0) $fatal(1, "TME never owned the bus during the NPU job");
   $display("[TME concurrent                ] PASS TME owned HP0 for %0d cycles inside the NPU job", tme_overlap_cyc);
   RD_LAT = 1; stall_en = 0;
  endtask

  // ===================================================================== VGU v1 properties bound to the live RTL (Gate 3b)
  // The issue #6 property modules (vgu_collector_properties, vgu_bus_properties) are bound to the real
  // design: u_vgu_col_props observes the npu_collector inside the subsystem, u_vgu_bus_props observes the
  // S_AXI_HP0 write channel and IRQ, and u_vgu_unit_props observes a second, directly driven npu_collector
  // instance (real m_cnn_postproc) for INT32 extrema that an INT8 GEMM cannot produce.
  // Expected values come only from the testbench: the INT8 GEMM golden computed here, the coefficient
  // values the testbench wrote over AXI4-Lite, and package vgu_reference. No DUT output feeds an expectation.
  localparam int VJ_MAX_M = 64, VJ_MAX_N = 32, VJ_MAX_K = 320;
  localparam logic [31:0] VJ_A_BASE = 32'h1000_0000, VJ_B_BASE = 32'h1001_0000, VJ_C_BASE = 32'h1003_0000;
  bit          vgu_watch = 0;                    // a VGU qualification job is in flight
  int unsigned vj_m = 1, vj_n = 1, vj_nt = 1, vj_tile = 0;
  bit          vj_relu = 0;
  byte signed  vj_a [VJ_MAX_M][VJ_MAX_K];
  byte signed  vj_b [VJ_MAX_K][VJ_MAX_N];
  int signed   vj_c [VJ_MAX_M][VJ_MAX_N];
  int signed   vj_bias [32];
  int unsigned vj_m0 [32];
  int unsigned vj_shift [32];
  logic [63:0] vgu_exp_row [0:7];
  logic [63:0] vgu_exp_raw [0:31];

  // Expected tile rows for the tile the live collector is starting (C layout order: tile = mt * NT + nt).
  always @(posedge aclk) begin : p_vgu_expect
   int signed   ta[8][8];
   int unsigned mt, nt, gr, gc;
   if (vgu_watch && dut.u_impl.u_npu_wrapper.core.collector.start_i &&
       dut.u_impl.u_npu_wrapper.core.collector.ready_o) begin
    mt = vj_tile / vj_nt;
    nt = vj_tile % vj_nt;
    for (int r = 0; r < 8; r++)
     for (int c = 0; c < 8; c++) begin
      gr = 8 * mt + r; gc = 8 * nt + c;
      ta[r][c] = (gr < vj_m && gc < vj_n) ? vj_c[gr][gc] : 32'sd0;
     end
    for (int r = 0; r < 8; r++)
     vgu_exp_row[r] = vgu_reference::pack_tile_row(ta, r, mt, nt, vj_m, vj_n, vj_bias, vj_m0, vj_shift, vj_relu);
    for (int p = 0; p < 32; p++)
     vgu_exp_raw[p] = vgu_reference::pack_raw_pair(ta, p, mt, nt, vj_m, vj_n);
    vj_tile = vj_tile + 1;
   end
  end

  vgu_collector_properties u_vgu_col_props(
   .clk        (aclk),
   .rst_n      (aresetn),
   .sync_clear (vgu_watch && dut.u_impl.u_npu_wrapper.core.collector.sync_clear_i),
   .start      (vgu_watch && dut.u_impl.u_npu_wrapper.core.collector.start_i),
   .ready      (dut.u_impl.u_npu_wrapper.core.collector.ready_o),
   .done       (vgu_watch && dut.u_impl.u_npu_wrapper.core.collector.done_o),
   .done_ready (dut.u_impl.u_npu_wrapper.core.collector.done_ready_i),
   .vgu_mode   (dut.u_impl.u_npu_wrapper.core.collector.vgu_en_i),
   .relu_mode  (dut.u_impl.u_npu_wrapper.core.collector.vgu_relu_i),
   .rows_valid (dut.u_impl.u_npu_wrapper.core.collector.rows_i),
   .cols_valid (dut.u_impl.u_npu_wrapper.core.collector.cols_i),
   .n_tile     (dut.u_impl.u_npu_wrapper.core.collector.n_tile_i),
   .we         (vgu_watch && dut.u_impl.u_npu_wrapper.core.collector.we_o),
   .addr       (dut.u_impl.u_npu_wrapper.core.collector.addr_o),
   .data       (dut.u_impl.u_npu_wrapper.core.collector.data_o),
   .words      (dut.u_impl.u_npu_wrapper.core.collector.words_o),
   .exp_vgu_row(vgu_exp_row),
   .exp_raw_word(vgu_exp_raw)
  );

  bit          vb_active = 0, vb_mode = 0, vb_rejected = 0;
  logic [31:0] vb_cbase = VJ_C_BASE;
  int unsigned vb_tiles = 1;

  vgu_bus_properties u_vgu_bus_props(
   .clk       (aclk),
   .rst_n     (aresetn),
   .job_active(vb_active),
   .vgu_mode  (vb_mode),
   .rejected  (vb_rejected),
   .awvalid   (m_awvalid),
   .awready   (m_awready),
   .awaddr    (m_awaddr),
   .awlen     (m_awlen),
   .awsize    (m_awsize),
   .awburst   (m_awburst),
   .wvalid    (m_wvalid),
   .wready    (m_wready),
   .wstrb     (m_wstrb),
   .wlast     (m_wlast),
   .bvalid    (m_bvalid),
   .bready    (m_bready),
   .irq       (irq),
   .c_base    (vb_cbase),
   .exp_tiles (vb_tiles)
  );

  // Directly driven npu_collector (same RTL as the subsystem instance) for arbitrary INT32 accumulators.
  logic          uc_clear = 0, uc_start = 0, uc_mode = 1, uc_relu = 0, uc_done_ready = 1;
  logic [3:0]    uc_rows = 4'd8, uc_cols = 4'd8;
  logic [1:0]    uc_nt = 2'd0;
  logic [2047:0] uc_acc = '0;
  logic [31:0][31:0] uc_bias = '0;
  logic [31:0][30:0] uc_m0 = '0;
  logic [31:0][5:0]  uc_shift = '0;
  wire           uc_ready, uc_done, uc_we;
  wire [4:0]     uc_addr;
  wire [63:0]    uc_data;
  wire [5:0]     uc_words;
  logic [63:0]   uc_exp_row [0:7];
  logic [63:0]   uc_exp_raw [0:31];
  logic [63:0]   uc_got_row [0:7];
  int            uc_writes = 0;

  npu_collector u_vgu_unit_col(
   .clk_i(aclk), .rst_ni(aresetn), .sync_clear_i(uc_clear), .start_i(uc_start),
   .cnn_int8_i(1'b0), .vgu_en_i(uc_mode), .vgu_relu_i(uc_relu),
   .rows_i(uc_rows), .cols_i(uc_cols), .n_tile_i(uc_nt),
   .vgu_bias_i(uc_bias), .vgu_m0_i(uc_m0), .vgu_shift_i(uc_shift),
   .accumulators_i(uc_acc), .ready_o(uc_ready), .done_o(uc_done), .done_ready_i(uc_done_ready),
   .we_o(uc_we), .addr_o(uc_addr), .data_o(uc_data), .words_o(uc_words));

  always @(posedge aclk) if (uc_we) begin
   if (uc_addr < 8) uc_got_row[uc_addr[2:0]] <= uc_data;
   uc_writes <= uc_writes + 1;
  end

  vgu_collector_properties u_vgu_unit_props(
   .clk(aclk), .rst_n(aresetn), .sync_clear(uc_clear), .start(uc_start), .ready(uc_ready),
   .done(uc_done), .done_ready(uc_done_ready), .vgu_mode(uc_mode), .relu_mode(uc_relu),
   .rows_valid(uc_rows), .cols_valid(uc_cols), .n_tile(uc_nt), .we(uc_we), .addr(uc_addr),
   .data(uc_data), .words(uc_words), .exp_vgu_row(uc_exp_row), .exp_raw_word(uc_exp_raw));

  // VGU-P-05 scalar cases, copied from p3/05_cifar10_vgu/artifacts/directed.json ("scalar").
  int signed   sc_acc  [17] = '{1, -1, 3, 4, 5, -3, -4, -5, -2147483648, 2147483647, -2147483648, 2147483647,
                               -257, -255, 255, 253, -4};
  int signed   sc_bias [17] = '{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5};
  int unsigned sc_m0   [17] = '{1073741824, 1073741824, 1073741824, 1073741824, 1073741824, 1073741824,
                               1073741824, 1073741824, 1073741824, 1073741824, 2147483647, 2147483647,
                               1073741824, 1073741824, 1073741824, 1073741824, 1073741824};
  int unsigned sc_shift[17] = '{31, 31, 33, 33, 33, 33, 33, 33, 62, 62, 31, 31, 31, 31, 31, 31, 31};
  int signed   sc_none [17] = '{1, -1, 0, 1, 1, 0, -1, -1, -1, 0, -128, 127, -128, -128, 127, 127, 1};
  int signed   sc_relu [17] = '{1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 127, 0, 0, 127, 127, 1};

  // Expected bytes of the directed 10x17 sequence (artifacts/directed.json, sequence.jobs[*].packed_hex).
  string vj_raw_hex = {
   "bcffffffbdffffffbeffffffbfffffffc0ffffffc1ffffffc2ffffffc3ffffff",
   "cdffffffceffffffcfffffffd0ffffffd1ffffffd2ffffffd3ffffffd4ffffff",
   "deffffffdfffffffe0ffffffe1ffffffe2ffffffe3ffffffe4ffffffe5ffffff",
   "effffffff0fffffff1fffffff2fffffff3fffffff4fffffff5fffffff6ffffff",
   "0000000001000000020000000300000004000000050000000600000007000000",
   "1100000012000000130000001400000015000000160000001700000018000000",
   "2200000023000000240000002500000026000000270000002800000029000000",
   "330000003400000035000000360000003700000038000000390000003a000000",
   "c4ffffffc5ffffffc6ffffffc7ffffffc8ffffffc9ffffffcaffffffcbffffff",
   "d5ffffffd6ffffffd7ffffffd8ffffffd9ffffffdaffffffdbffffffdcffffff",
   "e6ffffffe7ffffffe8ffffffe9ffffffeaffffffebffffffecffffffedffffff",
   "f7fffffff8fffffff9fffffffafffffffbfffffffcfffffffdfffffffeffffff",
   "08000000090000000a0000000b0000000c0000000d0000000e0000000f000000",
   "190000001a0000001b0000001c0000001d0000001e0000001f00000020000000",
   "2a0000002b0000002c0000002d0000002e0000002f0000003000000031000000",
   "3b0000003c0000003d0000003e0000003f000000400000004100000042000000",
   "ccffffff00000000000000000000000000000000000000000000000000000000",
   "ddffffff00000000000000000000000000000000000000000000000000000000",
   "eeffffff00000000000000000000000000000000000000000000000000000000",
   "ffffffff00000000000000000000000000000000000000000000000000000000",
   "1000000000000000000000000000000000000000000000000000000000000000",
   "2100000000000000000000000000000000000000000000000000000000000000",
   "3200000000000000000000000000000000000000000000000000000000000000",
   "4300000000000000000000000000000000000000000000000000000000000000",
   "4400000045000000460000004700000048000000490000004a0000004b000000",
   "55000000560000005700000058000000590000005a0000005b0000005c000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "4c0000004d0000004e0000004f00000050000000510000005200000053000000",
   "5d0000005e0000005f0000006000000061000000620000006300000064000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "5400000000000000000000000000000000000000000000000000000000000000",
   "6500000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000"
  };
  string vj_vgu_hex = {
   "0000000000000000000000000000000000000000000000000000000000010403",
   "0101010704030d070906030f0905150c120a05180d071e101a0e082011092614",
   "00000000000000000000000000010105000202010805030e020a060410090516",
   "04130a06190d071f061b0f08211209280824130a2a160c300b2c170c331a0e39",
   "0000000000000000040000000000000008000000000000000c00000000000000",
   "1100000000000000150000000000000019000000000000001e00000000000000",
   "23120a29150b2f182b170c311a0d371d00000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "0d351c0e3b1f10420f3e20104423124a00000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000",
   "2200000000000000260000000000000000000000000000000000000000000000",
   "0000000000000000000000000000000000000000000000000000000000000000"
  };

  int unsigned vj_rng = 32'h9B3A_2026;
  int unsigned vj_jobs = 0, vj_vgu_jobs = 0, vj_raw_jobs = 0, vj_rejects = 0, vj_bytes = 0;
  function automatic int unsigned vj_next();
   // LCG state; the low bits of a power-of-two LCG have short periods, so return it rotated by 16.
   vj_rng = vj_rng * 32'd1664525 + 32'd1013904223;
   return {vj_rng[15:0], vj_rng[31:16]};
  endfunction

  function automatic byte unsigned hex_byte(input string s, input int unsigned i);
   byte unsigned v;
   v = 0;
   for (int h = 0; h < 2; h++) begin
    byte unsigned ch, nib;
    ch = s.getc(2 * i + h);
    nib = (ch >= 8'h61) ? (ch - 8'h57) : (ch - 8'h30);
    v = (v << 4) | nib;
   end
   return v;
  endfunction

  task automatic vj_program_tables();
   logic [31:0] rb;
   for (int c = 0; c < 32; c++) begin
    axil_write(16'h2400 + 16'(4 * c), vj_bias[c]);
    axil_write(16'h2480 + 16'(4 * c), vj_m0[c]);
    axil_write(16'h2500 + 16'(4 * c), vj_shift[c]);
   end
   for (int c = 0; c < 32; c++) begin
    axil_read(16'h2400 + 16'(4 * c), rb);
    if (rb !== 32'(vj_bias[c])) $fatal(1, "VGU bias[%0d] readback 0x%08x exp 0x%08x", c, rb, vj_bias[c]);
    axil_read(16'h2480 + 16'(4 * c), rb);
    if (rb !== vj_m0[c]) $fatal(1, "VGU m0[%0d] readback 0x%08x exp 0x%08x", c, rb, vj_m0[c]);
    axil_read(16'h2500 + 16'(4 * c), rb);
    if (rb[7:0] !== vj_shift[c][7:0]) $fatal(1, "VGU shift[%0d] readback 0x%08x exp 0x%02x", c, rb, vj_shift[c][7:0]);
   end
  endtask

  // Lays out vj_a / vj_b in DDR with the ABI 1.0 tile layout, programs a job and returns after START.
  task automatic vj_launch(input int unsigned M, input int unsigned N, input int unsigned K,
                           input logic [3:0] opts, input bit is_vgu, input bit is_relu, input bit cnn_int8);
   int unsigned MT, NT, Q;
   logic [31:0] ctl, exp_ctl;
   MT = (M + 7) / 8; NT = (N + 7) / 8; Q = (K + 63) / 64;
   for (int mi = 0; mi < MT; mi++)
    for (int nj = 0; nj < (opts[0] ? 1 : NT); nj++)
     for (int c = 0; c < Q; c++)
      for (int kk = 0; kk < 64; kk++) begin
       int gk, off, tile;
       gk = c * 64 + kk;
       if (gk >= K && opts[2]) continue;
       tile = opts[0] ? mi : (mi * NT + nj);
       off = (VJ_A_BASE - DDR_BASE) + (tile * Q + c) * 512 + kk * 8;
       for (int lane = 0; lane < 8; lane++)
        ddr[off + lane] = (mi * 8 + lane < M && gk < K) ? byte'(vj_a[mi * 8 + lane][gk]) : 8'd0;
      end
   for (int mi = 0; mi < MT; mi++)
    for (int nj = 0; nj < NT; nj++)
     for (int c = 0; c < Q; c++)
      for (int kk = 0; kk < 64; kk++) begin
       int gk, off;
       gk = c * 64 + kk;
       if (gk >= K && opts[2]) continue;
       off = (VJ_B_BASE - DDR_BASE) + ((mi * NT + nj) * Q + c) * 512 + kk * 8;
       for (int lane = 0; lane < 8; lane++)
        ddr[off + lane] = (nj * 8 + lane < N && gk < K) ? byte'(vj_b[gk][nj * 8 + lane]) : 8'd0;
      end
   exp_ctl = {25'd0, is_relu, is_vgu, cnn_int8, opts[3:2], 1'b0, opts[0]};
   axil_write(16'h2000, exp_ctl | 32'h2);
   axil_read(16'h2000, ctl);
   if (ctl !== exp_ctl) $fatal(1, "VGU EXT_CTRL readback 0x%08x exp 0x%08x", ctl, exp_ctl);
   axil_write(16'h000C, 32'd3);
   axil_write(16'h0020, VJ_A_BASE); axil_write(16'h0024, 32'd0);
   axil_write(16'h0028, VJ_B_BASE); axil_write(16'h002C, 32'd0);
   axil_write(16'h0030, VJ_C_BASE); axil_write(16'h0034, 32'd0);
   axil_write(16'h0038, M);
   axil_write(16'h003C, N);
   axil_write(16'h0040, K);
   axil_write(16'h0004, 32'd1);
  endtask

  function automatic int unsigned vj_span(input int unsigned M, input int unsigned N, input bit is_vgu);
   return ((M + 7) / 8) * ((N + 7) / 8) * (is_vgu ? 64 : 256);
  endfunction

  task automatic vj_poison(input int unsigned span);
   int unsigned base_off;
   base_off = VJ_C_BASE - DDR_BASE;
   for (int unsigned i = 0; i < 64; i++) begin
    ddr[base_off - 64 + i]   = 8'ha5;
    ddr[base_off + span + i] = 8'ha5;
   end
   for (int unsigned i = 0; i < span; i++) ddr[base_off + i] = 8'h5a;
  endtask

  task automatic vj_check_guards(input string tag, input int unsigned span);
   int unsigned base_off;
   base_off = VJ_C_BASE - DDR_BASE;
   for (int unsigned i = 0; i < 64; i++) begin
    if (ddr[base_off - 64 + i] !== 8'ha5)
     $fatal(1, "[VGU %s] write below C span at offset -%0d", tag, 64 - i);
    if (ddr[base_off + span + i] !== 8'ha5)
     $fatal(1, "[VGU %s] write past C span at offset +%0d", tag, span + i);
   end
  endtask

  // One accepted VGU or raw job through AXI4-Lite + HP0; checks every byte of the C span against the
  // testbench reference (padded lanes included) and the guard bands on both sides of the span.
  task automatic vgu_mmio_job(input string tag, input bit is_vgu, input bit is_relu,
                              input int unsigned M, input int unsigned N, input int unsigned K,
                              input logic [3:0] opts, input bit poke_lock, output int unsigned tot_cyc,
                              output int unsigned wr_cyc);
   int unsigned MT, NT, span, base_off, t_exp;
   logic [31:0] st, rb, perf;
   if (M > VJ_MAX_M || N > VJ_MAX_N || K > VJ_MAX_K) $fatal(1, "[VGU %s] shape exceeds TB limits", tag);
   if (!vgu_reference::job_cfg_ok(1'b0, is_vgu, M, N, K, vj_m0, vj_shift))
    $fatal(1, "[VGU %s] testbench built an illegal job for an accepted-job test", tag);
   MT = (M + 7) / 8; NT = (N + 7) / 8;
   span = vj_span(M, N, is_vgu);
   base_off = VJ_C_BASE - DDR_BASE;
   for (int i = 0; i < M; i++)
    for (int j = 0; j < N; j++) begin
     int acc; acc = 0;
     for (int k = 0; k < K; k++) acc += int'(vj_a[i][k]) * int'(vj_b[k][j]);
     vj_c[i][j] = acc;
    end
   vj_poison(span);
   vj_program_tables();
   @(negedge aclk);
   vj_m = M; vj_n = N; vj_nt = NT; vj_relu = is_relu; vj_tile = 0;
   vb_cbase = VJ_C_BASE; vb_tiles = MT * NT; vb_mode = is_vgu;
   vgu_watch = 1; vb_active = 1;
   vj_launch(M, N, K, opts, is_vgu, is_relu, 1'b0);
   if (poke_lock) begin
    // A-03: coefficient writes while BUSY must not reach the tables.
    axil_read(16'h0008, st);
    if (st != 32'd1) $fatal(1, "[VGU %s] lock probe not issued while BUSY (STATUS=%0d)", tag, st);
    axil_write(16'h2400, 32'h0bad_0bad);
    axil_write(16'h2480, 32'h0000_0000);
    axil_write(16'h2500 + 16'(4 * 31), 32'h0000_00ff);
   end
   while (!irq) @(posedge aclk);
   @(negedge aclk);
   vb_active = 0; vgu_watch = 0;
   axil_read(16'h0008, st);
   if (st != 32'd2) $fatal(1, "[VGU %s] expected STATUS=DONE(2), got %0d", tag, st);
   axil_write(16'h0010, 32'd1);
   axil_read(16'h2008, perf); tot_cyc = perf;
   axil_read(16'h2014, perf); wr_cyc = perf;
   if (poke_lock) begin
    axil_read(16'h2400, rb);
    if (rb !== 32'(vj_bias[0])) $fatal(1, "[VGU %s] bias[0] changed while BUSY: 0x%08x", tag, rb);
    axil_read(16'h2480, rb);
    if (rb !== vj_m0[0]) $fatal(1, "[VGU %s] m0[0] changed while BUSY: 0x%08x", tag, rb);
    axil_read(16'h2500 + 16'(4 * 31), rb);
    if (rb[7:0] !== vj_shift[31][7:0]) $fatal(1, "[VGU %s] shift[31] changed while BUSY: 0x%08x", tag, rb);
   end
   t_exp = MT * NT;
   if (vj_tile != t_exp) $fatal(1, "[VGU %s] collector started %0d tiles, expected %0d", tag, vj_tile, t_exp);
   for (int unsigned mt = 0; mt < MT; mt++)
    for (int unsigned nt = 0; nt < NT; nt++) begin
     int signed   ta[8][8];
     int unsigned t;
     t = mt * NT + nt;
     for (int r = 0; r < 8; r++)
      for (int c = 0; c < 8; c++)
       ta[r][c] = (8 * mt + r < M && 8 * nt + c < N) ? vj_c[8 * mt + r][8 * nt + c] : 32'sd0;
     if (is_vgu) begin
      for (int r = 0; r < 8; r++) begin
       logic [63:0] row;
       row = vgu_reference::pack_tile_row(ta, r, mt, nt, M, N, vj_bias, vj_m0, vj_shift, is_relu);
       for (int j = 0; j < 8; j++)
        if (ddr[base_off + 64 * t + 8 * r + j] !== row[8 * j +: 8])
         $fatal(1, "[VGU %s] C mismatch tile %0d row %0d byte %0d: got 0x%02x exp 0x%02x",
                tag, t, r, j, ddr[base_off + 64 * t + 8 * r + j], row[8 * j +: 8]);
      end
     end else begin
      for (int r = 0; r < 8; r++)
       for (int c = 0; c < 8; c++)
        for (int b = 0; b < 4; b++)
         if (ddr[base_off + 256 * t + (8 * r + c) * 4 + b] !== ta[r][c][8 * b +: 8])
          $fatal(1, "[VGU %s] raw C mismatch tile %0d [%0d][%0d] byte %0d", tag, t, r, c, b);
     end
    end
   vj_check_guards(tag, span);
   vj_jobs++; vj_bytes += span;
   if (is_vgu) vj_vgu_jobs++; else vj_raw_jobs++;
  endtask

  // A job the NPU must reject at VAL1 (STATUS=ERROR(4), ERROR_CODE=BAD_DIM(1)) with no C write.
  task automatic vgu_reject_job(input string tag, input int unsigned N, input bit cnn_int8);
   logic [31:0] st, ec;
   int unsigned span;
   if (vgu_reference::job_cfg_ok(cnn_int8, 1'b1, 16, N, 64, vj_m0, vj_shift))
    $fatal(1, "[VGU %s] reference accepts a configuration the test expects to be rejected", tag);
   span = vj_span(16, 32, 1'b1) + 256;
   vj_poison(span);
   vj_program_tables();
   for (int i = 0; i < 16; i++) for (int k = 0; k < 64; k++) vj_a[i][k] = 8'sd1;
   for (int k = 0; k < 64; k++) for (int j = 0; j < 32; j++) vj_b[k][j] = 8'sd1;
   @(negedge aclk);
   vb_rejected = 1;
   vj_launch(16, N, 64, 4'b0000, 1'b1, 1'b1, cnn_int8);
   axil_read(16'h0008, st);
   axil_read(16'h0014, ec);
   repeat (200) @(posedge aclk);
   @(negedge aclk);
   vb_rejected = 0;
   if (st != 32'd4 || ec != 32'd1)
    $fatal(1, "[VGU %s] expected ERROR(4)/BAD_DIM(1), got STATUS=%0d ERROR_CODE=%0d", tag, st, ec);
   axil_write(16'h0010, 32'd2);
   for (int unsigned i = 0; i < span; i++)
    if (ddr[(VJ_C_BASE - DDR_BASE) + i] !== 8'h5a) $fatal(1, "[VGU %s] rejected job wrote C byte %0d", tag, i);
   vj_check_guards(tag, span);
   vj_rejects++;
  endtask

  task automatic vj_legal_tables(input bit poison_tail, input int unsigned n_active);
   for (int c = 0; c < 32; c++) begin
    vj_bias[c]  = int'(vj_next()) >>> 12;
    vj_m0[c]    = 32'h4000_0000 | (vj_next() & 32'h3fff_ffff);
    vj_shift[c] = (vj_next() & 1) ? 31 + (vj_next() % 12) : 31 + (vj_next() % 32);
    if (poison_tail && c >= n_active) begin
     vj_bias[c] = 32'sh3fff_ffff; vj_m0[c] = 32'd0; vj_shift[c] = 0;
    end
   end
  endtask

  task automatic vj_random_ab(input int unsigned M, input int unsigned N, input int unsigned K);
   for (int i = 0; i < M; i++) for (int k = 0; k < K; k++) vj_a[i][k] = byte'(vj_next() >> 9);
   for (int k = 0; k < K; k++) for (int j = 0; j < N; j++) vj_b[k][j] = byte'(vj_next() >> 13);
  endtask

  // Unit-level collector: one tile with the given INT32 accumulators, checked by u_vgu_unit_props.
  task automatic uc_tile(input bit is_vgu, input bit is_relu, input int unsigned rows, input int unsigned cols,
                         input int unsigned nt, input int signed acc[8][8], input int bp_cycles);
   int signed   bt[32];
   int unsigned mt[32], st[32];
   for (int c = 0; c < 32; c++) begin bt[c] = uc_bias[c]; mt[c] = {1'b0, uc_m0[c]}; st[c] = uc_shift[c]; end
   for (int r = 0; r < 8; r++) begin
    uc_exp_row[r] = vgu_reference::pack_tile_row(acc, r, 0, nt, rows, 8 * nt + cols, bt, mt, st, is_relu);
    for (int c = 0; c < 8; c++) uc_acc[(r * 8 + c) * 32 +: 32] = acc[r][c];
   end
   for (int p = 0; p < 32; p++) uc_exp_raw[p] = vgu_reference::pack_raw_pair(acc, p, 0, nt, rows, 8 * nt + cols);
   @(negedge aclk);
   uc_mode = is_vgu; uc_relu = is_relu; uc_rows = 4'(rows); uc_cols = 4'(cols); uc_nt = 2'(nt);
   uc_done_ready = (bp_cycles == 0);
   if (!uc_ready) $fatal(1, "unit collector not ready");
   uc_start = 1; @(negedge aclk); uc_start = 0;
   while (!uc_done) @(negedge aclk);
   if (bp_cycles > 0) begin
    for (int i = 0; i < bp_cycles; i++) begin
     if (!uc_done || uc_ready) $fatal(1, "unit collector dropped done under done_ready backpressure");
     @(negedge aclk);
    end
    uc_done_ready = 1;
   end
   @(negedge aclk);
   uc_done_ready = 1;
  endtask

  task automatic run_vgu_unit_collector();
   int signed acc[8][8];
   // Oracle sanity: the reference reproduces the frozen expected values of every scalar case.
   for (int s = 0; s < 17; s++)
    if (vgu_reference::requant_elem(sc_acc[s], sc_bias[s], sc_m0[s], sc_shift[s], 1'b0) != sc_none[s] ||
        vgu_reference::requant_elem(sc_acc[s], sc_bias[s], sc_m0[s], sc_shift[s], 1'b1) != sc_relu[s])
     $fatal(1, "vgu_reference disagrees with directed.json scalar %0d", s);
   // 17 scalar cases on all 32 slots (four N tiles), both activation modes, INT32 extrema included.
   for (int c = 0; c < 32; c++) begin
    uc_bias[c] = sc_bias[c % 17]; uc_m0[c] = sc_m0[c % 17][30:0]; uc_shift[c] = sc_shift[c % 17][5:0];
   end
   for (int nt = 0; nt < 4; nt++)
    for (int relu = 0; relu < 2; relu++) begin
     for (int r = 0; r < 8; r++) for (int j = 0; j < 8; j++) acc[r][j] = sc_acc[(nt * 8 + j) % 17];
     uc_tile(1'b1, relu[0], 8, 8, nt, acc, (nt == 1) ? 7 : 0);
     for (int r = 0; r < 8; r++)
      for (int j = 0; j < 8; j++) begin
       int signed want;
       want = relu ? sc_relu[(nt * 8 + j) % 17] : sc_none[(nt * 8 + j) % 17];
       if ($signed(uc_got_row[r][8 * j +: 8]) != want)
        $fatal(1, "unit collector scalar slot %0d relu=%0d row %0d: got %0d exp %0d",
               nt * 8 + j, relu, r, $signed(uc_got_row[r][8 * j +: 8]), want);
      end
    end
   // M and N tails with poisoned slots beyond N (VGU-T-03) and random INT32 accumulators.
   for (int c = 0; c < 32; c++) begin
    uc_bias[c] = 32'(int'(vj_next()) >>> 4); uc_m0[c] = 31'h4000_0000 | 31'(vj_next() & 32'h3fff_ffff);
    uc_shift[c] = 6'(31 + vj_next() % 32);
   end
   for (int c = 19; c < 32; c++) begin uc_bias[c] = 32'h3fff_ffff; uc_m0[c] = '0; uc_shift[c] = '0; end
   for (int it = 0; it < 24; it++) begin
    for (int r = 0; r < 8; r++) for (int j = 0; j < 8; j++) acc[r][j] = int'(vj_next());
    uc_tile(1'b1, it[0], 1 + it % 8, (it % 3 == 0) ? 3 : 8, (it % 3 == 0) ? 2 : it % 2, acc, 0);
   end
   // Raw bypass on the same instance.
   for (int r = 0; r < 8; r++) for (int j = 0; j < 8; j++) acc[r][j] = int'(vj_next());
   uc_tile(1'b0, 1'b0, 8, 8, 0, acc, 3);
   // sync_clear mid-scan, then a clean tile (no stale partial pair may leak).
   for (int r = 0; r < 8; r++) for (int j = 0; j < 8; j++) acc[r][j] = 32'sh7fff_0000 + r * 8 + j;
   @(negedge aclk);
   uc_mode = 1; uc_relu = 0; uc_rows = 8; uc_cols = 8; uc_nt = 0;
   uc_start = 1; @(negedge aclk); uc_start = 0;
   while (uc_words != 6'd3) @(negedge aclk);
   uc_clear = 1; @(negedge aclk); uc_clear = 0;
   repeat (8) @(negedge aclk);
   if (!uc_ready || uc_done) $fatal(1, "unit collector not idle after sync_clear");
   for (int r = 0; r < 8; r++) for (int j = 0; j < 8; j++) acc[r][j] = -(r * 8 + j) * 977;
   uc_tile(1'b1, 1'b0, 8, 8, 0, acc, 0);
   u_vgu_unit_props.check_hits();
   $display("[VGU unit collector           ] PASS 17 scalars x 32 slots x NONE/RELU, 24 random INT32 tail tiles, raw bypass, done_ready backpressure, sync_clear (%0d row writes)",
            u_vgu_unit_props.vgu_row_writes);
  endtask

  task automatic run_vgu_verification_suite();
   int unsigned tc, wc, t_raw, t_vgu, w_raw, w_vgu;
   logic [31:0] st;
   if ($value$plusargs("VGU_SEED=%h", vj_rng)) $display("[VGU suite] +VGU_SEED=%08x", vj_rng);
   run_vgu_unit_collector();

   // 1. Directed 10x17 RAW -> VGU_RELU -> RAW from directed.json: identity A (K=10), B = accumulators.
   for (int i = 0; i < 10; i++) for (int k = 0; k < 10; k++) vj_a[i][k] = (i == k) ? 8'sd1 : 8'sd0;
   for (int k = 0; k < 10; k++) for (int c = 0; c < 17; c++) vj_b[k][c] = byte'(k * 17 + c - 68);
   for (int c = 0; c < 32; c++) begin
    if (c < 17) begin
     vj_bias[c] = 3 * c + 1; vj_m0[c] = 32'd1073741824 + 32'd1234567 * c; vj_shift[c] = 31 + (c % 3);
    end else begin
     vj_bias[c] = 32'sh3fff_ffff; vj_m0[c] = 32'd0; vj_shift[c] = 0;
    end
   end
   RD_LAT = 1; stall_en = 0;
   vgu_mmio_job("directed raw0", 1'b0, 1'b0, 10, 17, 10, 4'b0000, 1'b0, tc, wc);
   for (int b = 0; b < 1536; b++)
    if (ddr[(VJ_C_BASE - DDR_BASE) + b] !== hex_byte(vj_raw_hex, b))
     $fatal(1, "directed raw0 byte %0d: got 0x%02x exp 0x%02x", b, ddr[(VJ_C_BASE - DDR_BASE) + b], hex_byte(vj_raw_hex, b));
   RD_LAT = 20; stall_en = 1;
   vgu_mmio_job("directed vgu1", 1'b1, 1'b1, 10, 17, 10, 4'b1101, 1'b1, tc, wc);
   for (int b = 0; b < 384; b++)
    if (ddr[(VJ_C_BASE - DDR_BASE) + b] !== hex_byte(vj_vgu_hex, b))
     $fatal(1, "directed vgu1 byte %0d: got 0x%02x exp 0x%02x", b, ddr[(VJ_C_BASE - DDR_BASE) + b], hex_byte(vj_vgu_hex, b));
   RD_LAT = 1; stall_en = 0;
   vgu_mmio_job("directed raw2", 1'b0, 1'b0, 10, 17, 10, 4'b0101, 1'b0, tc, wc);
   for (int b = 0; b < 1536; b++)
    if (ddr[(VJ_C_BASE - DDR_BASE) + b] !== hex_byte(vj_raw_hex, b))
     $fatal(1, "directed raw2 byte %0d mismatch", b);
   $display("[VGU directed 10x17 (MMIO)    ] PASS RAW 1536 B -> VGU_RELU 384 B (stalls, lock probe) -> RAW 1536 B byte-exact to directed.json");

   // 2. Channel order over 32 slots / four N tiles with an M tail of 13: acc = 2r, M0/2^S = 1/2.
   for (int i = 0; i < 13; i++) begin vj_a[i][0] = 8'(2 * i); for (int k = 1; k < 64; k++) vj_a[i][k] = 0; end
   for (int k = 0; k < 64; k++) for (int c = 0; c < 32; c++) vj_b[k][c] = (k == 0) ? 8'sd1 : 8'sd0;
   for (int relu = 1; relu >= 0; relu--) begin
    for (int c = 0; c < 32; c++) begin
     vj_bias[c] = relu ? 2 * c : 2 * (c - 16); vj_m0[c] = 32'h4000_0000; vj_shift[c] = 31;
    end
    vgu_mmio_job(relu ? "channels relu" : "channels none", 1'b1, relu[0], 13, 32, 64, 4'b0101, 1'b0, tc, wc);
    for (int t = 0; t < 8; t++)
     for (int r = 0; r < 8; r++)
      for (int j = 0; j < 8; j++) begin
       int gr, gc, want;
       gr = 8 * (t / 4) + r; gc = 8 * (t % 4) + j;
       want = (gr >= 13) ? 0 : (relu ? gr + gc : gr + gc - 16);
       if ($signed(ddr[(VJ_C_BASE - DDR_BASE) + 64 * t + 8 * r + j]) != want)
        $fatal(1, "channel order: tile %0d row %0d ch %0d got %0d exp %0d", t, r, gc,
               $signed(ddr[(VJ_C_BASE - DDR_BASE) + 64 * t + 8 * r + j]), want);
      end
   end
   $display("[VGU channel order (MMIO)     ] PASS y = r + c (RELU) / r + c - 16 (NONE) on all 32 slots, M tail 13");

   // 3. 17 scalar cases as one M=1, N=17 job: GEMM part over 64 K lanes plus an INT32 bias.
   for (int k = 0; k < 64; k++) vj_a[0][k] = 8'sd1;
   for (int c = 0; c < 32; c++) begin
    if (c < 17) begin
     longint target, part, v;
     target = longint'(sc_acc[c]) + sc_bias[c];
     v = target / 64; if (v > 127) v = 127; if (v < -127) v = -127;
     part = 64 * v;
     for (int k = 0; k < 64; k++) vj_b[k][c] = byte'(v);
     vj_bias[c] = int'(target - part); vj_m0[c] = sc_m0[c]; vj_shift[c] = sc_shift[c];
    end else begin
     for (int k = 0; k < 64; k++) vj_b[k][c] = 8'sd0;
     vj_bias[c] = 0; vj_m0[c] = 32'd0; vj_shift[c] = 0;
    end
   end
   for (int relu = 0; relu < 2; relu++) begin
    vgu_mmio_job(relu ? "scalars relu" : "scalars none", 1'b1, relu[0], 1, 17, 64, 4'b0000, 1'b0, tc, wc);
    for (int c = 0; c < 17; c++) begin
     int want;
     want = relu ? sc_relu[c] : sc_none[c];
     if ($signed(ddr[(VJ_C_BASE - DDR_BASE) + 64 * (c / 8) + (c % 8)]) != want)
      $fatal(1, "scalar %0d relu=%0d: got %0d exp %0d", c, relu, $signed(ddr[(VJ_C_BASE - DDR_BASE) + 64 * (c / 8) + (c % 8)]), want);
    end
   end
   $display("[VGU scalars (MMIO)           ] PASS 17 directed.json cases (INT32 extrema via bias split) in NONE and RELU");

   // 4. VGU-Q-13 / A-04 rejection with zero C writes, then a legal job.
   for (int c = 0; c < 32; c++) begin vj_bias[c] = 0; vj_m0[c] = 32'h4000_0000; vj_shift[c] = 31; end
   vj_m0[5] = 32'h3fff_ffff; vgu_reject_job("M0=2^30-1", 8, 1'b0);
   vj_m0[5] = 32'h8000_0000; vgu_reject_job("M0=2^31", 8, 1'b0);
   vj_m0[5] = 32'h0000_0000; vgu_reject_job("M0=0", 8, 1'b0);
   vj_m0[5] = 32'h4000_0000;
   vj_shift[3] = 30; vgu_reject_job("S=30", 8, 1'b0);
   vj_shift[3] = 63; vgu_reject_job("S=63", 8, 1'b0);
   vj_shift[3] = 31;
   vgu_reject_job("N=33", 33, 1'b0);
   vgu_reject_job("CNN_INT8+VGU_EN", 8, 1'b1);
   vj_m0[20] = 32'd0; vgu_reject_job("bad slot 20 active", 21, 1'b0);
   vj_random_ab(16, 4, 64);
   vgu_mmio_job("bad slot 20 inactive (N=4)", 1'b1, 1'b1, 16, 4, 64, 4'b0000, 1'b0, tc, wc);
   $display("[VGU-Q-13 rejection (MMIO)    ] PASS %0d rejected configurations: ERROR(4)/BAD_DIM(1), zero C writes; inactive slots ignored", vj_rejects);

   // 4b. Board-driver MMIO contract (zedboard_npu_driver.c, non-emulated path) replayed on the RTL:
   //     zb_npu_init feature probe, zb_npu_set_ext mode readback and the init recovery sequence
   //     (IRQ_STATUS=3, REJECT_STATUS=1, CONTROL=SOFT_RESET, poll IDLE) from both ERROR and DONE.
   axil_write(16'h2000, 32'h7c);
   axil_read(16'h2000, st);
   if (st !== 32'h7c) $fatal(1, "driver probe: EXT_CTRL 0x7c read back 0x%08x (VGU/CNN_INT8/TRIM/PIPE capability)", st);
   axil_write(16'h2000, 32'h60); axil_read(16'h2000, st);
   if (st !== 32'h60) $fatal(1, "driver set_ext(VGU_EN|VGU_RELU) read back 0x%08x", st);
   axil_write(16'h2000, 32'h20); axil_read(16'h2000, st);
   if (st !== 32'h20) $fatal(1, "driver set_ext(VGU_EN) read back 0x%08x", st);
   axil_write(16'h2000, 32'h0); axil_read(16'h2000, st);
   if (st !== 32'h0) $fatal(1, "driver set_ext(0) read back 0x%08x", st);
   for (int pass = 0; pass < 2; pass++) begin
    if (pass == 0) begin
     vj_m0[7] = 32'd0; vgu_reject_job("driver recovery from ERROR", 8, 1'b0); vj_m0[7] = 32'h4000_0000;
     // vgu_reject_job cleared IRQ_STATUS; force the STATUS != IDLE branch with a second reject.
     vj_m0[7] = 32'd0;
     vj_poison(256);
     vb_rejected = 1;
     vj_launch(16, 8, 64, 4'b0000, 1'b1, 1'b1, 1'b0);
     repeat (50) @(posedge aclk);
     @(negedge aclk); vb_rejected = 0;
     vj_m0[7] = 32'h4000_0000;
    end else begin
     // A completed job left in DONE (IRQ not acknowledged), as a prior run would leave it.
     vj_random_ab(8, 8, 64);
     vj_program_tables();
     vj_launch(8, 8, 64, 4'b0000, 1'b1, 1'b1, 1'b0);
     while (!irq) @(posedge aclk);
    end
    axil_read(16'h0008, st);
    if (st != (pass == 0 ? 32'd4 : 32'd2)) $fatal(1, "driver recovery: unexpected start state %0d", st);
    axil_write(16'h0010, 32'd3);
    axil_write(16'h0018, 32'd1);
    axil_write(16'h0004, 32'd2);
    for (int spin = 0; spin < 10000; spin++) begin
     axil_read(16'h0008, st);
     if (st == 32'd16) break;
    end
    if (st != 32'd16) $fatal(1, "driver recovery from %s: STATUS=%0d, expected IDLE(16)", pass ? "DONE" : "ERROR", st);
   end
   vj_random_ab(16, 8, 64);
   vgu_mmio_job("after driver recovery", 1'b1, 1'b0, 16, 8, 64, 4'b0000, 1'b0, tc, wc);
   $display("[VGU driver MMIO contract     ] PASS probe 0x7c, set_ext readbacks 0x60/0x20/0x0, init recovery ERROR->IDLE and DONE->IDLE, next job byte-exact");

   // 5. Last-K application on multi-chunk jobs across the GEMM option matrix under DDR latency + stalls.
   RD_LAT = 20; stall_en = 1;
   begin
    logic [3:0] optset[5] = '{4'b0000, 4'b0001, 4'b0101, 4'b1000, 4'b1101};
    for (int o = 0; o < 5; o++) begin
     vj_legal_tables(1'b0, 32);
     vj_random_ab(16, 32, 288);
     vgu_mmio_job($sformatf("16x32x288 opts=%0x", optset[o]), 1'b1, o[0], 16, 32, 288, optset[o], 1'b0, tc, wc);
    end
    vj_legal_tables(1'b1, 17);
    vj_random_ab(9, 17, 300);
    vgu_mmio_job("9x17x300 relu", 1'b1, 1'b1, 9, 17, 300, 4'b1101, 1'b0, tc, wc);
   end
   $display("[VGU multi-K option matrix    ] PASS 16x32x288 (Q=5) x 5 option sets + 9x17x300, RD_LAT=20 with random stalls");

   // 6. Abort: SOFT_RESET while the collector is scanning a VGU tile, then a clean job.
   vj_legal_tables(1'b0, 32);
   vj_random_ab(32, 32, 64);
   for (int i = 0; i < 32; i++)
    for (int j = 0; j < 32; j++) begin
     int acc; acc = 0;
     for (int k = 0; k < 64; k++) acc += int'(vj_a[i][k]) * int'(vj_b[k][j]);
     vj_c[i][j] = acc;
    end
   vj_program_tables();
   RD_LAT = 1; stall_en = 0;
   @(negedge aclk);
   vj_m = 32; vj_n = 32; vj_nt = 4; vj_relu = 1; vj_tile = 0; vgu_watch = 1;
   vj_launch(32, 32, 64, 4'b0000, 1'b1, 1'b1, 1'b0);
   while (!(vj_tile == 3 && dut.u_impl.u_npu_wrapper.core.collector.words_o == 6'd2)) @(posedge aclk);
   axil_write(16'h0004, 32'd2);
   for (int i = 0; i < 2000; i++) begin
    axil_read(16'h0008, st);
    if (st == 32'd16) break;
   end
   if (st != 32'd16) $fatal(1, "VGU abort: STATUS=%0d after SOFT_RESET, expected IDLE(16)", st);
   if (u_vgu_col_props.vgu_clear_hits == 0) $fatal(1, "VGU abort: SOFT_RESET did not clear the live collector");
   repeat (20) @(posedge aclk);
   vgu_watch = 0;
   axil_write(16'h0010, 32'd3);
   vj_random_ab(32, 32, 64);
   vgu_mmio_job("after abort", 1'b1, 1'b1, 32, 32, 64, 4'b0000, 1'b0, tc, wc);
   $display("[VGU abort / recovery (MMIO)  ] PASS SOFT_RESET mid-collect -> IDLE(16), collector cleared, next job byte-exact");

   // 7. Reproducible randomized RAW/VGU stream: shapes, modes, options, latency and stalls.
   begin
    logic [3:0] optset[5] = '{4'b0000, 4'b0001, 4'b0101, 4'b1000, 4'b1101};
    for (int it = 0; it < 32; it++) begin
     int unsigned rm, rn, rk;
     bit r_vgu, r_relu;
     rm = 1 + vj_next() % 40; rn = 1 + vj_next() % 32; rk = 1 + vj_next() % 300;
     r_vgu = (vj_next() % 4) != 0; r_relu = vj_next() & 1;
     RD_LAT = 1 + vj_next() % 24; stall_en = vj_next() & 1;
     vj_legal_tables(vj_next() & 1, rn);
     vj_random_ab(rm, rn, rk);
     vgu_mmio_job($sformatf("rand%0d %0dx%0dx%0d", it, rm, rn, rk), r_vgu, r_relu, rm, rn, rk,
                  optset[vj_next() % 5], (it % 8) == 5, tc, wc);
    end
   end
   RD_LAT = 1; stall_en = 0;
   $display("[VGU randomized stream (MMIO) ] PASS 32 jobs (M 1..40, N 1..32, K 1..300, RAW/VGU, RELU/NONE, 5 option sets, RD_LAT 1..24, stalls)");

   // 8. Paired raw vs VGU PL cycles on identical shapes (RD_LAT=1, no stalls).
   begin
    int unsigned shp[3][3] = '{'{8, 16, 64}, '{64, 16, 27}, '{16, 32, 288}};
    // Also measure D2 firmware dispatch: TRIM_K + DMA_PIPE with full ABI 1.0 A spacing.
    logic [3:0] popt[3] = '{4'b0101, 4'b1101, 4'b1100};
    for (int s = 0; s < 3; s++)
     foreach (popt[o]) begin
      int unsigned T;
      vj_legal_tables(1'b0, 32);
      vj_random_ab(shp[s][0], shp[s][1], shp[s][2]);
      vgu_mmio_job("perf raw", 1'b0, 1'b0, shp[s][0], shp[s][1], shp[s][2], popt[o], 1'b0, t_raw, w_raw);
      vgu_mmio_job("perf vgu", 1'b1, 1'b1, shp[s][0], shp[s][1], shp[s][2], popt[o], 1'b0, t_vgu, w_vgu);
      T = ((shp[s][0] + 7) / 8) * ((shp[s][1] + 7) / 8);
      $display("[VGU-PERF] %0dx%0dx%0d opts=0x%0x tiles=%0d raw total=%0d wr=%0d | vgu total=%0d wr=%0d | delta=%0d cyc (%0.1f cyc/tile)",
               shp[s][0], shp[s][1], shp[s][2], popt[o], T, t_raw, w_raw, t_vgu, w_vgu,
               int'(t_vgu) - int'(t_raw), real'(int'(t_vgu) - int'(t_raw)) / real'(T));
     end
   end

   u_vgu_col_props.check_hits();
   u_vgu_bus_props.check_hits();
   $display("[VGU Gate 3b coverage         ] PASS live collector: starts=%0d/%0d writes=%0d/%0d relu/none=%0d/%0d ntiles=%0d/%0d/%0d/%0d tails=%0d/%0d clear=%0d/%0d done=%0d/%0d | HP0: vgu_aw=%0d vgu_w=%0d vgu_b=%0d vgu_irq=%0d raw_aw=%0d raw_w=%0d raw_b=%0d raw_irq=%0d rej=%0d stalls=%0d/%0d trans=%0d/%0d",
            u_vgu_col_props.vgu_tile_starts, u_vgu_col_props.raw_tile_starts,
            u_vgu_col_props.vgu_row_writes, u_vgu_col_props.raw_word_writes,
            u_vgu_col_props.vgu_relu_writes, u_vgu_col_props.vgu_none_writes,
            u_vgu_col_props.vgu_ntile_hits[0], u_vgu_col_props.vgu_ntile_hits[1],
            u_vgu_col_props.vgu_ntile_hits[2], u_vgu_col_props.vgu_ntile_hits[3],
            u_vgu_col_props.vgu_row_tail_writes, u_vgu_col_props.vgu_col_tail_writes,
            u_vgu_col_props.vgu_clear_hits, u_vgu_col_props.vgu_post_clear_writes,
            u_vgu_col_props.vgu_done_hits, u_vgu_col_props.raw_done_hits,
            u_vgu_bus_props.vgu_aw_hits, u_vgu_bus_props.vgu_w_hits,
            u_vgu_bus_props.vgu_b_hits, u_vgu_bus_props.vgu_irq_hits,
            u_vgu_bus_props.raw_aw_hits, u_vgu_bus_props.raw_w_hits,
            u_vgu_bus_props.raw_b_hits, u_vgu_bus_props.raw_irq_hits,
            u_vgu_bus_props.reject_hits,
            u_vgu_bus_props.stall_aw_hits, u_vgu_bus_props.stall_w_hits,
            u_vgu_bus_props.raw_to_vgu_hits, u_vgu_bus_props.vgu_to_raw_hits);
   $display("[VGU Gate 3b summary          ] PASS %0d accepted jobs (%0d VGU, %0d RAW, %0d C bytes compared), %0d rejected",
            vj_jobs, vj_vgu_jobs, vj_raw_jobs, vj_bytes, vj_rejects);
   axil_write(16'h2000, 32'h2);
  endtask

 initial begin
  logic [31:0] val;
  int t_v1, t_pipe;
  repeat (8) @(posedge aclk);
  aresetn = 1'b1;
  repeat (8) @(posedge aclk);

  axil_read(16'h0000, val);
  if (val != 32'h4e50_5530) $fatal(1, "Bad NPU ID: 0x%08x", val);
  axil_read(16'h001C, val);
  if (val != 32'h0001_0000) $fatal(1, "Bad ABI version: 0x%08x", val);
  axil_read(16'h2004, val);
  if (val != 32'h5A45_4431) $fatal(1, "Bad ZED1 extension ID: 0x%08x", val);

  run_math();
  run_csr_val1_val2_isolation_tests();
  check_fused_c(64'h1100_0000-5440,0);
  check_fused_c(64'h1100_0000-5432,9);
  check_fused_c(64'h1001_0000-5432,4);
  check_fused_c(64'h1002_0001,2);
  check_fused_c(64'hffff_ffff_ffff_fff8,3);
  $display("PP-04 PASS: packed upper bound, range, overlap, alignment, overflow and VAL1 snapshot");
  run_subsys_isolation_test();
  // v1 behaviour (zero-latency, no stalls) exactly as before: ABI 1.0 and A-broadcast
  run_gemm_test(3, 20, 140, 4'b0000, 32'h1001_0000, "abi10");
  run_gemm_test(3, 20, 140, 4'b0001, 32'h1000_0600, "bcast");
  // Option matrix under DDR-like latency + random stalls on every AXI channel
  RD_LAT = 20; stall_en = 1;
  for (int sh = 0; sh < 3; sh++) begin
   int m, n, k; logic [31:0] bb;
   case (sh)
    0: begin m = 3;  n = 20; k = 140; bb = 32'h1001_0000; end      // tails in M, N, K
    1: begin m = 20; n = 8;  k = 9;   bb = 32'h1001_0000; end      // CNN-conv-like K=9
    default: begin m = 9; n = 17; k = 300; bb = 32'h1001_0F00; end // B bursts straddle 4 KB pages
   endcase
   run_gemm_test(m, n, k, 4'b0000, bb, $sformatf("s%0d abi10", sh));
   run_gemm_test(m, n, k, 4'b0001, bb, $sformatf("s%0d bcast", sh));
   run_gemm_test(m, n, k, 4'b0101, bb, $sformatf("s%0d bcast+trim", sh));
   run_gemm_test(m, n, k, 4'b1000, bb, $sformatf("s%0d pipe", sh));
   run_gemm_test(m, n, k, 4'b1100, bb, $sformatf("s%0d trim+pipe", sh));
   run_gemm_test(m, n, k, 4'b1101, bb, $sformatf("s%0d bcast+trim+pipe", sh));
  end
  // Speed-up check at fixed latency without stalls: v1 engine vs pipelined + trimmed
  stall_en = 0; RD_LAT = 24;
  run_gemm_test(9, 17, 300, 4'b0001, 32'h1001_0000, "perf v1");
  t_v1 = last_tot_cyc;
  run_gemm_test(9, 17, 300, 4'b1101, 32'h1001_0000, "perf pipe+trim");
  t_pipe = last_tot_cyc;
  $display("[SUBSYS perf] 9x17x300 @ RD_LAT=24: v1=%0d cyc, pipe+trim=%0d cyc (%0.2fx)", t_v1, t_pipe, real'(t_v1) / real'(t_pipe));
  if (t_pipe * 13 > t_v1 * 10) $fatal(1, "OPT_DMA_PIPE speed-up below 1.3x");
  run_gemm_test(20, 8, 9, 4'b0001, 32'h1001_0000, "perf conv v1");
  t_v1 = last_tot_cyc;
  run_gemm_test(20, 8, 9, 4'b1101, 32'h1001_0000, "perf conv pipe+trim");
  t_pipe = last_tot_cyc;
  $display("[SUBSYS perf] 20x8x9 (conv) @ RD_LAT=24: v1=%0d cyc, pipe+trim=%0d cyc (%0.2fx)", t_v1, t_pipe, real'(t_v1) / real'(t_pipe));
  // Back to v1 mode: the engine must still behave exactly like ABI 1.0
  RD_LAT = 1;
  run_gemm_test(3, 20, 140, 4'b0000, 32'h1001_0000, "abi10 again");

  if (leds[3] !== 1'b0 || leds[2:1] !== 2'b11 || leds[7:4] !== 4'b1111)
   $fatal(1, "Unexpected stretched LED state after clean overlap job: leds=0b%08b", leds);

  // PP-01: invalid shape, then a legal fused convolution with stalled AXI.
  axil_write(16'h2000, 32'h10);
  reject_watch=1;
  axil_write(16'h0004, 1);
  axil_read(16'h0008,val);
  if (val!==4) $fatal(1,"Invalid fused shape status %0d",val);
  axil_read(16'h0014,val);
  if (val!==1) $fatal(1,"Expected BAD_DIM");
  axil_write(16'h0010,2); reject_watch=0;
  RD_LAT=1; stall_en=1;
  run_gemm_test(676,8,9,4'b1101,32'h1001_0000,"fused",1);
  stall_en=0;
  run_gemm_test(676,8,9,4'b1101,32'h1001_0000,"paired conv raw");
  t_v1=last_tot_cyc;
  run_gemm_test(676,8,9,4'b1101,32'h1001_0000,"paired conv fused",1);
  $display("PP paired simulation RD_LAT=1 no stalls: raw=%0d fused=%0d convolution PL cycles",
           t_v1,last_tot_cyc);
  fc_watch=1;
  run_gemm_test(1,10,1352,4'b1101,32'h1001_0000,"raw FC");
  fc_watch=0;
  pp_bus.check_hits();
  run_tme_tests();
  run_tme_concurrent();
  run_vgu_verification_suite();
  run_gemm_test(3, 20, 140, 4'b0000, 32'h1001_0000, "abi10 after TME");
  $display("PASS zedboard_subsys_tb: AXI4-Lite + S_AXI_HP0 64b DMA + IRQ + PerfCounters + A-Broadcast + OPT_TRIM_K + OPT_DMA_PIPE + TME verified!");
  $finish;
 end
endmodule
