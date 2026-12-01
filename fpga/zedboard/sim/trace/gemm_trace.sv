// Passive probes on the file-driven subsystem testbench. Compile only for trace runs.
module gemm_trace;
  `define CORE vgu_layer_tb.dut.u_impl.u_npu_wrapper.core
  `define HP vgu_layer_tb
  wire [63:0] mac_fire;
  for (genvar row = 0; row < 8; row++) begin : gen_row
    for (genvar col = 0; col < 8; col++) begin : gen_col
      `define PE `CORE.compute.array.rows[row].cols[col].pe
      assign mac_fire[row*8+col] = `PE.ce_i && !`PE.flush_i && `PE.av_i && `PE.bv_i;
      `undef PE
    end
  end

  typedef struct packed {
    longint unsigned cycles, active, macs, a_wait, b_wait, collect, store_next, store_last;
    longint unsigned repeat_b, repeat_bytes, repeat_wait, r_wait, r_wait_exposed;
    longint unsigned ar_bytes, aw_bytes, r_bytes, w_bytes, ar_bursts, aw_bursts, peak_reads;
    longint unsigned feed_a_miss, feed_b_miss;
  } counters_t;
  counters_t t;
  bit measuring, expect_response;
  int pending, read_sizes[int], write_sizes[int];
  wire [2:0] kind = `CORE.mon_kind_o;
  wire active = `CORE.mon_comp_active_o;
  wire repeated = `CORE.mon_tile_o >= ((`CORE.n + 7) >> 3);
  wire ar = `HP.m_arvalid && `HP.m_arready;
  wire aw = `HP.m_awvalid && `HP.m_awready;
  wire r = `HP.m_rvalid && `HP.m_rready;
  wire w = `HP.m_wvalid && `HP.m_wready;

  always @(posedge `HP.aclk) begin
    int size_bytes;
    if (`CORE.mon_job_start_o) begin
      t = '0;
      pending = 0;
      expect_response = 0;
      read_sizes.delete();
      write_sizes.delete();
      measuring = 1;
    end else if (measuring) begin
      t.cycles++;
      t.macs += $countones(mac_fire);
      if (active) t.active++;
      if (!active && kind == 0) t.a_wait++;
      if (!active && kind == 1) begin
        t.b_wait++;
        if (repeated) t.repeat_wait++;
      end
      if (kind == 3) t.collect++;
      if (kind == 4 && `CORE.mon_last_tile_o) t.store_last++;
      if (kind == 4 && !`CORE.mon_last_tile_o) t.store_next++;
      if (kind == 1 && repeated && `CORE.mon_stage_accept_o) t.repeat_b++;
      if (expect_response && !`CORE.a_response) t.feed_a_miss++;
      if (expect_response && !`CORE.b_response) t.feed_b_miss++;
      expect_response = `CORE.ram_ce && `CORE.ram_re;

      if (pending > 0 && `HP.m_rready && !`HP.m_rvalid) begin
        t.r_wait++;
        if (!active) t.r_wait_exposed++;
      end
      if (ar) begin
        size_bytes = (int'(`HP.m_arlen) + 1) << `HP.m_arsize;
        t.ar_bytes += size_bytes;
        t.ar_bursts++;
        if (!read_sizes.exists(size_bytes)) read_sizes[size_bytes] = 0;
        read_sizes[size_bytes]++;
        if (kind == 1 && repeated) t.repeat_bytes += size_bytes;
        pending++;
      end
      if (r) begin
        t.r_bytes += $bits(`HP.m_rdata) / 8;
        if (`HP.m_rlast) pending--;
      end
      if (pending < 0) $fatal(1, "unexpected RLAST");
      if (pending > t.peak_reads) t.peak_reads = pending;
      if (aw) begin
        size_bytes = (int'(`HP.m_awlen) + 1) << `HP.m_awsize;
        t.aw_bytes += size_bytes;
        t.aw_bursts++;
        if (!write_sizes.exists(size_bytes)) write_sizes[size_bytes] = 0;
        write_sizes[size_bytes]++;
      end
      if (w) t.w_bytes += $countones(`HP.m_wstrb);
      if (`CORE.mon_job_done_o) begin
        if (pending != 0) $fatal(1, "outstanding reads at completion");
        `define SHOW(field) $display("GEMM_COUNT %s %0d", `"field`", t.field);
        `SHOW(cycles)
        `SHOW(active)
        `SHOW(macs)
        `SHOW(a_wait)
        `SHOW(b_wait)
        `SHOW(collect)
        `SHOW(store_next)
        `SHOW(store_last)
        `SHOW(repeat_b)
        `SHOW(repeat_bytes)
        `SHOW(repeat_wait)
        `SHOW(r_wait)
        `SHOW(r_wait_exposed)
        `SHOW(ar_bytes)
        `SHOW(aw_bytes)
        `SHOW(r_bytes)
        `SHOW(w_bytes)
        `SHOW(ar_bursts)
        `SHOW(aw_bursts)
        `SHOW(peak_reads)
        `SHOW(feed_a_miss)
        `SHOW(feed_b_miss)
        `undef SHOW
        foreach (read_sizes[b]) $display("GEMM_AR %0d %0d", b, read_sizes[b]);
        foreach (write_sizes[b]) $display("GEMM_AW %0d %0d", b, write_sizes[b]);
        measuring = 0;
      end
    end
  end
  `undef HP
  `undef CORE
endmodule
