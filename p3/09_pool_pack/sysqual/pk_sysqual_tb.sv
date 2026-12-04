// System qualification testbench for Phase C (inline 2x2 max-pool and compact NHWC pack)
// on zedboard_npu_subsys_v.
//
// Runs file-driven GEMM / VGU / WG / PK jobs over AXI4-Lite + S_AXI_HP0, checks live VGU and PK
// HP0 write-channel SVA properties, action counts (PK-F-02 / WG-C-03), exact C span bytes and
// accepted R beat bytes, 4 KiB output guard bands, EXT_CTRL / WG_GEOM / PK_GEOM / PK_STS readback,
// and emits per-job PL cycle and HP0 byte telemetry.
//
// Compile-time macro:
//   +define+PK_SINGLE_BANK  overrides dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG = 1'b0
//                           (supported in QuestaSim without modifying RTL).
//
// Runtime plusargs:
//   +JOBS=<jobs.txt>  one job per line (12 fields):
//                     name M N K ext_hex wg_geom_hex pk_geom_hex a_bytes b_bytes data.bin tables.hex out.hex
//   +STALL            pseudo-random AR/R/AW/W/B stalls with RD_LAT=16 (default: ideal, RD_LAT=1)
//   +NEG_FATAL        negative control: exit nonzero via $fatal
//   +NEG_NO_MARKER    negative control: exit 0 cleanly without printing PASS marker
//   +NEG_ASSERT       negative control: trigger an SVA assertion failure while still exiting 0

// Independent HP0 write-channel SVA checker for PK jobs (PK-F-01, PK-F-02, PK-F-03, AXI4 stability).
module pk_bus_properties(
 input logic        clk,
 input logic        rst_n,
 input logic        job_active,
 input logic        awvalid,
 input logic        awready,
 input logic [31:0] awaddr,
 input logic [7:0]  awlen,
 input logic [2:0]  awsize,
 input logic [1:0]  awburst,
 input logic        wvalid,
 input logic        wready,
 input logic [63:0] wdata,
 input logic [7:0]  wstrb,
 input logic        wlast,
 input logic        bvalid,
 input logic        bready,
 input logic        irq,
 input logic [31:0] c_base,
 input int unsigned exp_bytes
);
 wire aw_hs = awvalid && awready;
 wire w_hs  = wvalid  && wready;
 wire b_hs  = bvalid  && bready;

 int unsigned aw_count, b_count, aw_bytes, w_bytes;
 logic [31:0] next_awaddr;
 logic [7:0]  len_fifo [0:15];
 logic [3:0]  fifo_wr, fifo_rd;
 logic [4:0]  fifo_cnt;
 int unsigned w_in_burst;

 wire [7:0]  cur_wlen  = (fifo_cnt > 0) ? len_fifo[fifo_rd] : awlen;
 wire [31:0] burst_len = 32'd8 * (32'(awlen) + 32'd1);
 wire [31:0] page_end  = {20'd0, awaddr[11:0]} + burst_len;

 always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n) begin
   aw_count    <= 0;
   b_count     <= 0;
   aw_bytes    <= 0;
   w_bytes     <= 0;
   next_awaddr <= 32'd0;
   fifo_wr     <= 4'd0;
   fifo_rd     <= 4'd0;
   fifo_cnt    <= 5'd0;
   w_in_burst  <= 0;
  end else if (!job_active) begin
   aw_count    <= 0;
   b_count     <= 0;
   aw_bytes    <= 0;
   w_bytes     <= 0;
   next_awaddr <= c_base;
   fifo_wr     <= 4'd0;
   fifo_rd     <= 4'd0;
   fifo_cnt    <= 5'd0;
   w_in_burst  <= 0;
  end else begin
   logic push_w, pop_w;
   push_w = aw_hs;
   pop_w  = w_hs && wlast;
   if (push_w) begin
    aw_count          <= aw_count + 1;
    aw_bytes          <= aw_bytes + burst_len;
    next_awaddr       <= awaddr + burst_len;
    len_fifo[fifo_wr] <= awlen;
    fifo_wr           <= fifo_wr + 4'd1;
   end
   if (w_hs) begin
    w_bytes <= w_bytes + 32'd8;
    if (wlast) begin
     w_in_burst <= 0;
     fifo_rd    <= fifo_rd + 4'd1;
    end else begin
     w_in_burst <= w_in_burst + 1;
    end
   end
   if (push_w && !pop_w)      fifo_cnt <= fifo_cnt + 5'd1;
   else if (!push_w && pop_w) fifo_cnt <= fifo_cnt - 5'd1;
   if (b_hs) b_count <= b_count + 1;
  end
 end

 // PK-F-01: 8-byte aligned, INCR, 64-bit beats, <= 16 beats/burst, no 4 KiB crossing,
 // ascending contiguous writes strictly within [c_base, c_base + exp_bytes).
 a_pk_aw_geom: assert property (@(posedge clk) disable iff (!rst_n)
  job_active && aw_hs |->
   (awaddr[2:0] == 3'd0) &&
   (awsize == 3'd3) &&
   (awburst == 2'd1) &&
   (awlen <= 8'd15) &&
   (page_end <= 32'd4096) &&
   (awaddr == next_awaddr) &&
   (awaddr >= c_base) &&
   ((awaddr + burst_len) <= (c_base + exp_bytes)))
  else $error("PK-F-01 AW violation: addr=0x%08x exp=0x%08x len=%0d size=%0d burst=%0d page_end=%0d",
              awaddr, next_awaddr, awlen, awsize, awburst, page_end);

 // PK-F-01: all byte strobes 0xFF, exact WLAST position, never exceed expected span.
 a_pk_w_beats: assert property (@(posedge clk) disable iff (!rst_n)
  job_active && w_hs |->
   (wstrb == 8'hff) &&
   (w_bytes < exp_bytes) &&
   (wlast == (w_in_burst == int'(cur_wlen))))
  else $error("PK-F-01 W violation: w_bytes=%0d/%0d w_in_burst=%0d cur_wlen=%0d wlast=%0b wstrb=0x%02x",
              w_bytes, exp_bytes, w_in_burst, cur_wlen, wlast, wstrb);

 // PK-F-03: DONE/IRQ only after all pooled bytes written and all B responses retired.
 a_pk_done_after_b: assert property (@(posedge clk) disable iff (!rst_n)
  job_active && irq |->
   (aw_bytes == exp_bytes) && (w_bytes == exp_bytes) && (b_count == aw_count) && (aw_count > 0))
  else $error("PK-F-03 DONE before write retirement: aw_bytes=%0d w_bytes=%0d exp=%0d aw=%0d b=%0d",
              aw_bytes, w_bytes, exp_bytes, aw_count, b_count);

 // AXI4 write channel stability under backpressure.
 a_pk_aw_hold: assert property (@(posedge clk) disable iff (!rst_n)
  job_active && awvalid && !awready |=> awvalid && $stable({awaddr, awlen, awsize, awburst}))
  else $error("PK AXI4 AW unstable under backpressure");

 a_pk_w_hold: assert property (@(posedge clk) disable iff (!rst_n)
  job_active && wvalid && !wready |=> wvalid && $stable({wdata, wstrb, wlast}))
  else $error("PK AXI4 W unstable under backpressure");
endmodule

module pk_sysqual_tb;
 logic aclk = 1'b0;
 logic aresetn = 1'b0;
 always #5 aclk = ~aclk;

 logic [15:0] awaddr = 0, araddr = 0;
 logic        awvalid = 0, awready, wvalid = 0, wready, bvalid, bready = 0;
 logic [31:0] wdata = 0, rdata;
 logic [3:0]  wstrb = 0;
 logic [1:0]  bresp, rresp;
 logic        arvalid = 0, arready, rvalid, rready = 0;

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
  .aclk(aclk), .aresetn(aresetn),
  .s_axil_awaddr(awaddr), .s_axil_awprot(3'b000), .s_axil_awvalid(awvalid), .s_axil_awready(awready),
  .s_axil_wdata(wdata), .s_axil_wstrb(wstrb), .s_axil_wvalid(wvalid), .s_axil_wready(wready),
  .s_axil_bresp(bresp), .s_axil_bvalid(bvalid), .s_axil_bready(bready),
  .s_axil_araddr(araddr), .s_axil_arprot(3'b000), .s_axil_arvalid(arvalid), .s_axil_arready(arready),
  .s_axil_rdata(rdata), .s_axil_rresp(rresp), .s_axil_rvalid(rvalid), .s_axil_rready(rready),
  .m_axi_dma_awid(m_awid), .m_axi_dma_awaddr(m_awaddr), .m_axi_dma_awlen(m_awlen), .m_axi_dma_awsize(m_awsize),
  .m_axi_dma_awburst(m_awburst), .m_axi_dma_awlock(m_awlock), .m_axi_dma_awcache(m_awcache),
  .m_axi_dma_awprot(m_awprot), .m_axi_dma_awqos(m_awqos), .m_axi_dma_awvalid(m_awvalid),
  .m_axi_dma_awready(m_awready), .m_axi_dma_wdata(m_wdata), .m_axi_dma_wstrb(m_wstrb),
  .m_axi_dma_wlast(m_wlast), .m_axi_dma_wvalid(m_wvalid), .m_axi_dma_wready(m_wready),
  .m_axi_dma_bid(m_bid), .m_axi_dma_bresp(m_bresp), .m_axi_dma_bvalid(m_bvalid), .m_axi_dma_bready(m_bready),
  .m_axi_dma_arid(m_arid), .m_axi_dma_araddr(m_araddr), .m_axi_dma_arlen(m_arlen), .m_axi_dma_arsize(m_arsize),
  .m_axi_dma_arburst(m_arburst), .m_axi_dma_arlock(m_arlock), .m_axi_dma_arcache(m_arcache),
  .m_axi_dma_arprot(m_arprot), .m_axi_dma_arqos(m_arqos), .m_axi_dma_arvalid(m_arvalid),
  .m_axi_dma_arready(m_arready), .m_axi_dma_rid(m_rid), .m_axi_dma_rdata(m_rdata), .m_axi_dma_rresp(m_rresp),
  .m_axi_dma_rlast(m_rlast), .m_axi_dma_rvalid(m_rvalid), .m_axi_dma_rready(m_rready),
  .irq_o(irq), .leds_o(leds)
 );

`ifdef PK_SINGLE_BANK
 defparam dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG = 1'b0;
 localparam bit EXPECT_PINGPONG = 1'b0;
`else
 localparam bit EXPECT_PINGPONG = 1'b1;
`endif

 // Optional assertion negative-control trigger (inactive unless +NEG_ASSERT is passed).
 logic neg_assert_trig = 1'b0;
 a_neg_ctrl_assert: assert property (@(posedge aclk) disable iff (!aresetn) !neg_assert_trig)
  else $error("NEG_CTRL_ASSERT: intentional SVA assertion failure");

 // 2 MiB DDR window at 0x1000_0000: A at +0, B at +0x8_0000, C at +0x18_0000.
 localparam logic [31:0] DDR_BASE = 32'h1000_0000;
 localparam int unsigned DDR_BYTES = 2097152;
 localparam logic [31:0] A_BASE = 32'h1000_0000, B_BASE = 32'h1008_0000, C_BASE = 32'h1018_0000;
 logic [7:0] ddr [0:DDR_BYTES-1];

 int          RD_LAT = 1;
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
   m_rlast  = (rd_beat == rq[0].beats - 1);
   idx = int'(rq[0].addr - DDR_BASE) + rd_beat * 8;
   for (int b = 0; b < 8; b++) m_rdata[8*b +: 8] = ddr[idx + b];
  end
 end

 always @(posedge aclk or negedge aresetn) begin
  if (!aresetn) begin
   rq.delete(); rd_beat <= 0; wr_busy <= 0; m_bvalid <= 0; b_delay <= 0;
  end else begin
   if (m_rvalid && m_rready) begin
    if (m_rlast) begin void'(rq.pop_front()); rd_beat <= 0; end
    else rd_beat <= rd_beat + 1;
   end
   if (m_arvalid && m_arready) begin
    rd_burst_t nb;
    if (m_araddr < DDR_BASE || m_araddr - DDR_BASE >= DDR_BYTES)
     $fatal(1, "AR outside DDR model: 0x%08x", m_araddr);
    nb.addr = m_araddr; nb.beats = int'(m_arlen) + 1; nb.ready_at = cyc + RD_LAT;
    rq.push_back(nb);
   end
   if (m_awvalid && m_awready) begin
    if (m_awaddr < DDR_BASE || m_awaddr - DDR_BASE >= DDR_BYTES)
     $fatal(1, "AW outside DDR model: 0x%08x", m_awaddr);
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

 // Live HP0 write-channel properties: VGU/raw checker when pk_en=0, PK checker when pk_en=1.
 bit          vb_active = 0, vb_mode = 0, pb_active = 0;
 logic [31:0] vb_cbase = C_BASE;
 int unsigned vb_tiles = 1;
 int unsigned cur_span = 0;

 vgu_bus_properties u_vgu_bus_props(
  .clk(aclk), .rst_n(aresetn), .job_active(vb_active), .vgu_mode(vb_mode), .rejected(1'b0),
  .awvalid(m_awvalid), .awready(m_awready), .awaddr(m_awaddr), .awlen(m_awlen), .awsize(m_awsize),
  .awburst(m_awburst), .wvalid(m_wvalid), .wready(m_wready), .wstrb(m_wstrb), .wlast(m_wlast),
  .bvalid(m_bvalid), .bready(m_bready), .irq(irq), .c_base(vb_cbase), .exp_tiles(vb_tiles));

 pk_bus_properties u_pk_bus_props(
  .clk(aclk), .rst_n(aresetn), .job_active(pb_active),
  .awvalid(m_awvalid), .awready(m_awready), .awaddr(m_awaddr), .awlen(m_awlen), .awsize(m_awsize),
  .awburst(m_awburst), .wvalid(m_wvalid), .wready(m_wready), .wdata(m_wdata), .wstrb(m_wstrb),
  .wlast(m_wlast), .bvalid(m_bvalid), .bready(m_bready), .irq(irq),
  .c_base(vb_cbase), .exp_bytes(cur_span));

 // Cycle-accurate HP0 traffic and PL stage attribution.
 wire        measure = dut.u_impl.hw_measuring_q;
 wire        ar_a    = (m_araddr < B_BASE);
 bit         previous_a;
 wire        read_a  = (m_arvalid && m_arready) ? ar_a : previous_a;
 wire [2:0]  action  = dut.u_impl.u_npu_wrapper.core.mon_kind_o;
 wire        wg_row  = dut.u_impl.u_npu_wrapper.core.mon_wg_row_dma_o;
 int unsigned rd_a, rd_b, ol_a, ol_b, bytes_a, bytes_b, r_beat_bytes, bytes_c, aw_bytes;
 int unsigned aw_bursts, collect_cyc, wg_row_cyc, win_a, win_b, win_c;
 bit          bad_aw_range;

 always @(posedge aclk) begin
  if (dut.u_impl.job_start_w) begin
   rd_a <= 0; rd_b <= 0; ol_a <= 0; ol_b <= 0;
   bytes_a <= 0; bytes_b <= 0; r_beat_bytes <= 0; bytes_c <= 0; aw_bytes <= 0; aw_bursts <= 0;
   collect_cyc <= 0; wg_row_cyc <= 0; win_a <= 0; win_b <= 0; win_c <= 0;
   bad_aw_range <= 0;
  end else if (measure) begin
   case (action)
    3'd0: win_a <= win_a + 1;
    3'd1: win_b <= win_b + 1;
    3'd4: win_c <= win_c + 1;
    default: ;
   endcase
   if (wg_row) wg_row_cyc <= wg_row_cyc + 1;
   if (m_arvalid && m_arready) begin
    previous_a <= ar_a;
    if (ar_a) bytes_a <= bytes_a + 8 * (int'(m_arlen) + 1);
    else      bytes_b <= bytes_b + 8 * (int'(m_arlen) + 1);
   end
   if (m_rvalid && m_rready) begin
    r_beat_bytes <= r_beat_bytes + 8;
   end
   if (dut.u_impl.rd_pend_w) begin
    if (read_a) begin
     rd_a <= rd_a + 1;
     if (dut.u_impl.comp_active_w) ol_a <= ol_a + 1;
    end else begin
     rd_b <= rd_b + 1;
     if (dut.u_impl.comp_active_w) ol_b <= ol_b + 1;
    end
   end
   if (m_awvalid && m_awready) begin
    int unsigned blen;
    blen = 8 * (int'(m_awlen) + 1);
    aw_bytes  <= aw_bytes + blen;
    aw_bursts <= aw_bursts + 1;
    if (m_awaddr < C_BASE || (m_awaddr + blen) > (C_BASE + cur_span)) bad_aw_range <= 1'b1;
   end
   if (m_wvalid && m_wready) begin
    bytes_c <= bytes_c + int'($countones(m_wstrb));
   end
   if (dut.u_impl.u_npu_wrapper.core.collector.active_q ||
       dut.u_impl.u_npu_wrapper.core.collector.draining_q) begin
    collect_cyc <= collect_cyc + 1;
   end
  end
 end

 task automatic axil_write(input logic [15:0] addr, input logic [31:0] data);
  logic aw_done, w_done;
  aw_done = 0; w_done = 0;
  @(posedge aclk); #1;
  awaddr = addr; awvalid = 1; wdata = data; wstrb = 4'hf; wvalid = 1; bready = 1;
  while (!(aw_done && w_done)) begin
   #3;
   if (awvalid && awready) aw_done = 1;
   if (wvalid && wready) w_done = 1;
   @(posedge aclk); #1;
   if (aw_done) awvalid = 0;
   if (w_done) wvalid = 0;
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
   if (arvalid && arready) begin @(posedge aclk); #1; arvalid = 0; break; end
   @(posedge aclk); #1;
  end
  while (!rvalid) begin #3; if (rvalid) break; @(posedge aclk); #1; end
  if (rresp != 2'b00) $fatal(1, "AXI-Lite read error at 0x%04x", addr);
  data = rdata;
  @(posedge aclk); #1;
  rready = 0;
 endtask

 initial begin
  repeat (400_000_000) @(posedge aclk);
  $fatal(1, "TIMEOUT in pk_sysqual_tb");
 end

 initial begin
  string jobs_path, name, data_path, tab_path, out_path;
  int fj, fd, fo, n, jobs;
  int unsigned M, N, K, ext, wg_geom, pk_geom, a_bytes, b_bytes, MT, NT, Q, span, exp_actions;
  logic [31:0] val, st, tot, wr, act_idx, act_cnt, wg_sts, pk_sts;
  logic [31:0] tab [0:95];
  longint total_cycles;
  bit neg_fatal, neg_no_marker, neg_assert;

  neg_fatal     = $test$plusargs("NEG_FATAL");
  neg_no_marker = $test$plusargs("NEG_NO_MARKER");
  neg_assert    = $test$plusargs("NEG_ASSERT");
  if ($test$plusargs("STALL")) begin stall_en = 1; RD_LAT = 16; end

  repeat (8) @(posedge aclk);
  aresetn = 1'b1;
  repeat (8) @(posedge aclk);

  if (neg_fatal) begin
   $fatal(1, "NEG_CTRL_FATAL: intentional nonzero simulator exit");
  end else if (neg_no_marker) begin
   $display("NEG_CTRL_NO_MARKER: exiting cleanly without PASS marker");
   $finish;
  end else if (neg_assert) begin
   @(negedge aclk); neg_assert_trig = 1'b1;
   @(posedge aclk); #1;
   @(negedge aclk); neg_assert_trig = 1'b0;
   repeat (2) @(posedge aclk);
   $display("PASS pk_sysqual_tb: 0 jobs, 0 PL cycles, stall=%0d", stall_en);
   $finish;
  end else begin

  if (!$value$plusargs("JOBS=%s", jobs_path)) $fatal(1, "+JOBS=<jobs.txt> is required");

  // Confirm ping-pong parameter matches build expectation.
  $display("PINGPONG_CFG ENABLE_PINGPONG=%0d AB_WORDS=%0d",
           dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG,
           dut.u_impl.u_npu_wrapper.core.AB_WORDS);
  if (dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG !== EXPECT_PINGPONG)
   $fatal(1, "ENABLE_PINGPONG=%0d expected %0d",
          dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG, EXPECT_PINGPONG);
  if (dut.u_impl.u_npu_wrapper.core.AB_WORDS !== (EXPECT_PINGPONG ? 128 : 64))
   $fatal(1, "AB_WORDS=%0d inconsistent with ENABLE_PINGPONG=%0d",
          dut.u_impl.u_npu_wrapper.core.AB_WORDS, EXPECT_PINGPONG);

  // Identity, idle WG probe (B-D9) and idle PK probe (PK-I-01).
  axil_read(16'h0000, val);
  if (val != 32'h4e50_5530) $fatal(1, "Bad NPU ID: 0x%08x", val);
  axil_read(16'h001C, val);
  if (val != 32'h0001_0000) $fatal(1, "Bad ABI: 0x%08x", val);
  axil_read(16'h2004, val);
  if (val != 32'h5A45_4431) $fatal(1, "Bad EXT_ID: 0x%08x", val);

  // WG probe
  axil_write(16'h2000, 32'h0000_0080);
  axil_read(16'h2000, val);
  if (val != 32'h0000_0080) $fatal(1, "WG enable probe failed: 0x%08x", val);
  axil_write(16'h2000, 32'h0000_0000);
  axil_read(16'h2604, val);
  if ((val & 32'hFF) != 32'h01) $fatal(1, "Bad WG_CAP: 0x%08x", val);
  axil_read(16'h2608, val);
  if ((val & 32'h3) != 32'h00) $fatal(1, "Nonzero idle WG_STS: 0x%08x", val);

  // PK probe (PK-I-01): preserve existing options (0x0c) while probing bit 8, then restore.
  axil_write(16'h2000, 32'h0000_000c);
  axil_write(16'h2000, 32'h0000_010c);
  axil_read(16'h2000, val);
  if (val != 32'h0000_010c) $fatal(1, "PK enable probe failed: 0x%08x", val);
  axil_write(16'h2000, 32'h0000_000c);
  axil_read(16'h2000, val);
  if (val != 32'h0000_000c) $fatal(1, "PK probe restore failed: 0x%08x", val);
  axil_write(16'h2000, 32'h0000_0000);
  axil_read(16'h2704, val);
  if (val != 32'h0020_8001) $fatal(1, "Bad PK_CAP: 0x%08x exp 0x00208001", val);
  axil_read(16'h2708, val);
  if ((val & 32'h7) != 32'h00) $fatal(1, "Nonzero idle PK_STS: 0x%08x", val);

  fj = $fopen(jobs_path, "r");
  if (fj == 0) $fatal(1, "cannot open %s", jobs_path);
  jobs = 0; total_cycles = 0;
  forever begin
   n = $fscanf(fj, "%s %d %d %d %h %h %h %d %d %s %s %s\n",
               name, M, N, K, ext, wg_geom, pk_geom, a_bytes, b_bytes, data_path, tab_path, out_path);
   if (n != 12) break;
   MT = (M + 7) / 8;
   NT = (N + 7) / 8;
   Q  = (K + 63) / 64;
   span = ext[8] ? ((M * N) / 4) : (MT * NT * ((ext[5] || ext[4]) ? 64 : 256));
   cur_span = span;
   exp_actions = MT * NT * (3 * Q + 2);

   fd = $fopen(data_path, "rb");
   if (fd == 0) $fatal(1, "cannot open %s", data_path);
   n = $fread(ddr, fd, A_BASE - DDR_BASE, a_bytes);
   if (n != a_bytes) $fatal(1, "%s: read %0d of %0d A bytes", name, n, a_bytes);
   if ((a_bytes & 7) != 0) begin
    for (int unsigned i = a_bytes; i < ((a_bytes + 7) & ~32'd7); i++)
     ddr[(A_BASE - DDR_BASE) + i] = 8'h00;
   end
   n = $fread(ddr, fd, B_BASE - DDR_BASE, b_bytes);
   if (n != b_bytes) $fatal(1, "%s: read %0d of %0d B bytes", name, n, b_bytes);
   $fclose(fd);

   $readmemh(tab_path, tab);
   for (int unsigned i = 0; i < span; i++) ddr[(C_BASE - DDR_BASE) + i] = 8'h5a;
   for (int unsigned i = span; i < span + 4096; i++) ddr[(C_BASE - DDR_BASE) + i] = 8'ha5;

   if (ext[5]) begin
    for (int c = 0; c < 32; c++) begin
     axil_write(16'h2400 + 16'(4 * c), tab[c]);
     axil_write(16'h2480 + 16'(4 * c), tab[32 + c]);
     axil_write(16'h2500 + 16'(4 * c), tab[64 + c]);
    end
   end
   if (ext[7]) begin
    axil_write(16'h2600, wg_geom);
    axil_read(16'h2600, val);
    if (val != wg_geom) $fatal(1, "%s: WG_GEOM readback 0x%08x exp 0x%08x", name, val, wg_geom);
   end
   if (ext[8] || pk_geom != 32'd0) begin
    // Also allows arbitrary staged PK_GEOM on pk_en=0 jobs (PK-L-03 invariance check).
    axil_write(16'h2700, pk_geom);
    axil_read(16'h2700, val);
    if (val != (pk_geom & 32'h0003_FFFF))
     $fatal(1, "%s: PK_GEOM readback 0x%08x exp 0x%08x", name, val, pk_geom & 32'h0003_FFFF);
   end
   axil_write(16'h2000, ext | 32'h2);
   axil_read(16'h2000, val);
   if (val != ext) $fatal(1, "%s: EXT_CTRL readback 0x%08x exp 0x%08x", name, val, ext);
   axil_write(16'h000C, 32'd3);
   axil_write(16'h0020, A_BASE); axil_write(16'h0024, 32'd0);
   axil_write(16'h0028, B_BASE); axil_write(16'h002C, 32'd0);
   axil_write(16'h0030, C_BASE); axil_write(16'h0034, 32'd0);
   axil_write(16'h0038, M); axil_write(16'h003C, N); axil_write(16'h0040, K);

   @(negedge aclk);
   vb_cbase  = C_BASE;
   vb_tiles  = MT * NT;
   vb_mode   = (ext[5] || ext[4]);
   vb_active = !ext[8];
   pb_active = ext[8];
   axil_write(16'h0004, 32'd1);
   while (!irq) @(posedge aclk);
   @(negedge aclk);
   vb_active = 0;
   pb_active = 0;

   axil_read(16'h0008, st);
   if (st != 32'd2) $fatal(1, "%s: STATUS=%0d, expected DONE(2)", name, st);
   axil_read(16'h2608, wg_sts);
   if ((wg_sts & 32'h3) != 32'd0) $fatal(1, "%s: WG_STS=%0d after DONE", name, wg_sts);
   axil_read(16'h2708, pk_sts);
   if ((pk_sts & 32'h7) != 32'd0) $fatal(1, "%s: PK_STS=%0d after DONE", name, pk_sts);
   axil_read(16'h2704, val);
   if (val != 32'h0020_8001) $fatal(1, "%s: PK_CAP changed to 0x%08x", name, val);
   axil_read(16'h2000, val);
   if (val != ext) $fatal(1, "%s: post-job EXT_CTRL 0x%08x exp 0x%08x", name, val, ext);
   axil_read(16'h0044, act_idx);
   axil_read(16'h0048, act_cnt);
   if (act_idx != exp_actions || act_cnt != exp_actions)
    $fatal(1, "%s: actions idx=%0d cnt=%0d exp=%0d", name, act_idx, act_cnt, exp_actions);
   axil_write(16'h0010, 32'd1);
   axil_read(16'h2008, tot);
   axil_read(16'h2014, wr);
   total_cycles += tot;

   if (bad_aw_range) $fatal(1, "%s: HP0 AW outside C span (expansion/stray write)", name);
   if (bytes_c != span || aw_bytes != span)
    $fatal(1, "%s: C write bytes=%0d aw=%0d exp=%0d", name, bytes_c, aw_bytes, span);
   if (r_beat_bytes != (bytes_a + bytes_b))
    $fatal(1, "%s: accepted R beat bytes=%0d != AR bytes (%0d + %0d)", name, r_beat_bytes, bytes_a, bytes_b);
   if ((rd_a + rd_b) != dut.u_impl.last_rd_q || (ol_a + ol_b) != dut.u_impl.last_ovl_q)
    $fatal(1, "%s: read counter split disagrees (%0d+%0d vs %0d, ovl %0d+%0d vs %0d)",
           name, rd_a, rd_b, dut.u_impl.last_rd_q, ol_a, ol_b, dut.u_impl.last_ovl_q);
   if (!EXPECT_PINGPONG && (ol_a != 0 || ol_b != 0 || dut.u_impl.last_ovl_q != 0))
    $fatal(1, "%s: nonzero overlap in single-bank mode (ol_a=%0d ol_b=%0d last_ovl=%0d)",
           name, ol_a, ol_b, dut.u_impl.last_ovl_q);

   for (int unsigned i = span; i < span + 4096; i++)
    if (ddr[(C_BASE - DDR_BASE) + i] !== 8'ha5)
     $fatal(1, "%s: write past the C span at +%0d (got 0x%02x)", name, i, ddr[(C_BASE - DDR_BASE) + i]);

   fo = $fopen(out_path, "w");
   if (fo == 0) $fatal(1, "cannot open %s", out_path);
   for (int unsigned i = 0; i < span; i++) $fwrite(fo, "%02x", ddr[(C_BASE - DDR_BASE) + i]);
   $fwrite(fo, "\n");
   $fclose(fo);

   $display("SYSQUAL %s %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
            name, dut.u_impl.last_tot_q, rd_a, rd_b, dut.u_impl.last_comp_q,
            ol_a, ol_b, collect_cyc, wr, wg_row_cyc,
            bytes_a, bytes_b, bytes_c, win_a, win_b, win_c, act_idx, aw_bursts);
   jobs++;
  end
  $fclose(fj);
  if (jobs == 0) $fatal(1, "no jobs read from %s", jobs_path);
  $display("PASS pk_sysqual_tb: %0d jobs, %0d PL cycles, stall=%0d, pp=%0d",
           jobs, total_cycles, stall_en, EXPECT_PINGPONG);
  $finish;
  end
 end
endmodule
