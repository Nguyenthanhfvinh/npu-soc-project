// Reference arithmetic for PP-02 (MNIST fixed post-processor) and VGU v1 (SPEC.md v1.0 VGU-L/Q/T/P).
// Derived independently from the frozen numerical contract (SPEC.md v1.0, GATE2_DECISIONS.md A-01..A-05,
// and p3/05_cifar10_vgu/artifacts/directed.json) without importing RTL or firmware implementation logic.
package cnn_reference;
  function automatic int bias(input int c);
    const int values[8] = '{-1863,2573,-51,-324,1492,-1080,-195,-12};
    return values[c];
  endfunction
  function automatic byte unsigned activation(input int acc, input int c);
    longint p, rounded;
    p = (longint'(acc) + bias(c)) * 64'sd1697394386;
    rounded = p < 0 ? -((-p + (64'sd1 << 38)) >>> 39) : (p + (64'sd1 << 38)) >>> 39;
    return rounded < 0 ? 0 : rounded > 127 ? 127 : byte'(rounded);
  endfunction
endpackage

package vgu_reference;
  localparam int unsigned VGU_M0_MIN = 32'h4000_0000; // 2^30 (1073741824)
  localparam int unsigned VGU_M0_MAX = 32'h7fff_ffff; // 2^31 - 1 (2147483647)
  localparam int unsigned VGU_S_MIN  = 31;
  localparam int unsigned VGU_S_MAX  = 62;
  localparam int unsigned VGU_MAX_N  = 32;

  // VGU-Q-07 / VGU-Q-13: Parameter legality oracle for a single channel slot.
  function automatic bit param_ok(input int unsigned m0, input int unsigned shift);
    return (m0 >= VGU_M0_MIN) && (m0 <= VGU_M0_MAX) &&
           (shift >= VGU_S_MIN) && (shift <= VGU_S_MAX);
  endfunction

  // VGU-Q-13 / A-04: Job-level VGU configuration legality oracle before DMA launch.
  function automatic bit job_cfg_ok(
    input bit          cnn_int8,
    input bit          vgu_en,
    input int unsigned m,
    input int unsigned n,
    input int unsigned k,
    input int unsigned m0_tbl[32],
    input int unsigned shift_tbl[32]
  );
    int unsigned mt, nt, q, actions;
    if (m == 0 || m > 1024 || n == 0 || n > 256 || k == 0 || k > 4096) return 1'b0;
    mt = (m + 7) / 8;
    nt = (n + 7) / 8;
    q  = (k + 63) / 64;
    actions = mt * nt * (3 * q + 2);
    if (actions > 65536) return 1'b0;
    if (cnn_int8 && vgu_en) return 1'b0;
    if (cnn_int8 && (m != 676 || n != 8 || k != 9)) return 1'b0;
    if (vgu_en) begin
      if (n > VGU_MAX_N) return 1'b0;
      for (int unsigned c = 0; c < n; c++) begin
        if (!param_ok(m0_tbl[c], shift_tbl[c])) return 1'b0;
      end
    end
    return 1'b1;
  endfunction

  // VGU-Q-05..10: Independent quotient/remainder reference arithmetic for one element.
  // Forms exact 64-bit signed sum and product, divides magnitude by 2^S with remainder
  // compared against half = 2^(S-1) (round half away from zero), and saturates once to
  // [0, 127] (RELU) or [-128, 127] (NONE).
  function automatic byte signed requant_elem(
    input int signed   acc,
    input int signed   bias_c,
    input int unsigned m0_c,
    input int unsigned shift_c,
    input bit          relu
  );
    typedef longint unsigned u64_t;
    longint signed wide_sum;
    longint signed prod;
    u64_t          abs_prod, divisor, half_ulp, quot, rem, mag_rounded;
    longint signed signed_rounded;
    int signed     lo_clamp;
    wide_sum = longint'(acc) + longint'(bias_c);
    prod     = wide_sum * longint'(u64_t'(m0_c));
    abs_prod = (prod < 0) ? u64_t'(-prod) : u64_t'(prod);
    divisor  = 64'd1 << shift_c;
    half_ulp = 64'd1 << (shift_c - 1);
    quot     = abs_prod >> shift_c;
    rem      = abs_prod & (divisor - 64'd1);
    mag_rounded = quot + ((rem >= half_ulp) ? 64'd1 : 64'd0);
    if (prod < 0) begin
      signed_rounded = (mag_rounded > 64'd128) ? -64'sd128 : -longint'(mag_rounded);
    end else begin
      signed_rounded = (mag_rounded > 64'd127) ? 64'sd127 : longint'(mag_rounded);
    end
    lo_clamp = relu ? 0 : -128;
    if (signed_rounded < lo_clamp) return byte'(lo_clamp);
    if (signed_rounded > 127)      return 8'sd127;
    return byte'(signed_rounded);
  endfunction

  // VGU-L-07 / VGU-T-03: Tile-packed 64-byte row word oracle (8 adjacent channels in row r of tile (mt, nt)).
  // Padded rows (8*mt + r >= M) and padded columns (8*nt + j >= N) must be exact 8'h00, not ReLU(requant(bias)),
  // and padded columns never index parameter slots outside [0, N).
  function automatic logic [63:0] pack_tile_row(
    input int signed   tile_acc[8][8],
    input int unsigned r,
    input int unsigned mt,
    input int unsigned nt,
    input int unsigned m_dim,
    input int unsigned n_dim,
    input int signed   bias_tbl[32],
    input int unsigned m0_tbl[32],
    input int unsigned shift_tbl[32],
    input bit          relu
  );
    logic [63:0] word;
    int unsigned g_row, g_col;
    byte signed  elem;
    word  = 64'd0;
    g_row = 8 * mt + r;
    for (int unsigned j = 0; j < 8; j++) begin
      g_col = 8 * nt + j;
      if (g_row >= m_dim || g_col >= n_dim) begin
        elem = 8'sd0;
      end else begin
        elem = requant_elem(tile_acc[r][j], bias_tbl[g_col], m0_tbl[g_col], shift_tbl[g_col], relu);
      end
      word[8*j +: 8] = elem;
    end
    return word;
  endfunction

  // VGU-L-06: Raw INT32 64-bit pair word oracle (2 adjacent INT32 accumulators for pair_idx in 0..31).
  // Padded rows (8*mt + r >= M) and padded columns (8*nt + col >= N) must be 32'd0.
  function automatic logic [63:0] pack_raw_pair(
    input int signed   tile_acc[8][8],
    input int unsigned pair_idx,
    input int unsigned mt,
    input int unsigned nt,
    input int unsigned m_dim,
    input int unsigned n_dim
  );
    logic [63:0] word;
    int unsigned r, c0, c1, g_row, g_col0, g_col1;
    int signed   v0, v1;
    r      = (pair_idx >> 2) & 7;
    c0     = (pair_idx & 3) * 2;
    c1     = c0 + 1;
    g_row  = 8 * mt + r;
    g_col0 = 8 * nt + c0;
    g_col1 = 8 * nt + c1;
    v0     = (g_row < m_dim && g_col0 < n_dim) ? tile_acc[r][c0] : 32'sd0;
    v1     = (g_row < m_dim && g_col1 < n_dim) ? tile_acc[r][c1] : 32'sd0;
    word   = {v1, v0};
    return word;
  endfunction
endpackage

module cnn_bus_properties(input logic clk, rst_n, fused, rejected, raw_fc, aw, w, b, irq,
                          input logic [31:0] addr, base, input logic [7:0] len, strb);
  int tiles, beats, responses;
  int aw_hits, w_hits, irq_hits, reject_hits, raw_hits;
  always @(posedge clk) begin
    if (!rst_n || !fused) begin tiles <= 0; beats <= 0; responses <= 0; end
    else begin
      if (aw) begin tiles <= tiles + 1; aw_hits <= aw_hits + 1; end
      if (w) begin beats <= beats + 1; w_hits <= w_hits + 1; end
      if (b) responses <= responses + 1;
      if (irq) irq_hits <= irq_hits + 1;
    end
    if (rejected) reject_hits <= reject_hits + 1;
    if (raw_fc && aw) raw_hits <= raw_hits + 1;
  end
  // NL: PP-01. A rejected fused command issues no output transfer.
  a_reject: assert property (@(posedge clk) rejected |-> !aw && !w) else $fatal(1,"PP-01");
  cover property (@(posedge clk) rejected);
  // NL: PP-03. Each aligned tile starts an eight-beat burst at the next packed row group.
  a_addr: assert property (@(posedge clk) fused && aw |-> tiles < 85 &&
    addr == base + 64*tiles && len == 7) else $fatal(1,"PP-03: AW");
  cover property (@(posedge clk) fused && aw);
  // NL: PP-03. Every transferred word writes all eight channels.
  a_strb: assert property (@(posedge clk) fused && w |-> strb == 8'hff && beats < 680)
    else $fatal(1,"PP-03: W");
  cover property (@(posedge clk) fused && w);
  // NL: PP-04. Completion follows all successful writes in the no-error memory model.
  a_done: assert property (@(posedge clk) fused && irq |-> beats == 680 && responses == 85)
    else $fatal(1,"PP-04");
  cover property (@(posedge clk) fused && irq);
  // NL: PP-05. A raw FC output tile uses two 16-beat bursts at the aligned test address.
  a_fc: assert property (@(posedge clk) raw_fc && aw |-> len == 15) else $fatal(1,"PP-05");
  cover property (@(posedge clk) raw_fc && aw);
  task automatic check_hits();
    if (!aw_hits || !w_hits || !irq_hits || !reject_hits || !raw_hits)
      $fatal(1,"Missing PP-01/03/04/05 antecedent");
  endtask
endmodule

// Independent VGU v1 collector-level & datapath property checker and scoreboard.
// Verifies VGU-L-07, VGU-L-09, VGU-Q-05..10, VGU-T-02/03, VGU-P-03/05, and mid-collect abort/reset recovery.
module vgu_collector_properties(
  input logic        clk,
  input logic        rst_n,
  input logic        sync_clear,
  input logic        start,
  input logic        ready,
  input logic        done,
  input logic        done_ready,
  input logic        vgu_mode,
  input logic        relu_mode,
  input logic [3:0]  rows_valid,
  input logic [3:0]  cols_valid,
  input logic [1:0]  n_tile,
  input logic        we,
  input logic [4:0]  addr,
  input logic [63:0] data,
  input logic [5:0]  words,
  input wire  [63:0] exp_vgu_row [0:7],
  input wire  [63:0] exp_raw_word[0:31]
);
  int vgu_tile_starts, raw_tile_starts;
  int vgu_row_writes, raw_word_writes;
  int vgu_relu_writes, vgu_none_writes;
  int vgu_ntile_hits[4];
  int vgu_row_tail_writes, vgu_col_tail_writes;
  int vgu_clear_hits, vgu_post_clear_writes;
  int vgu_done_hits, raw_done_hits;
  int cur_writes;
  bit cleared_since_start;

  always @(posedge clk) begin
    if (!rst_n) begin
      vgu_tile_starts     <= 0;
      raw_tile_starts     <= 0;
      vgu_row_writes      <= 0;
      raw_word_writes     <= 0;
      vgu_relu_writes     <= 0;
      vgu_none_writes     <= 0;
      for (int t = 0; t < 4; t++) vgu_ntile_hits[t] <= 0;
      vgu_row_tail_writes <= 0;
      vgu_col_tail_writes <= 0;
      vgu_clear_hits      <= 0;
      vgu_post_clear_writes <= 0;
      vgu_done_hits       <= 0;
      raw_done_hits       <= 0;
      cur_writes          <= 0;
      cleared_since_start <= 1'b0;
    end else begin
      if (sync_clear) begin
        vgu_clear_hits      <= vgu_clear_hits + 1;
        cur_writes          <= 0;
        cleared_since_start <= 1'b1;
      end else begin
        if (start && ready) begin
          cur_writes <= 0;
          if (vgu_mode) vgu_tile_starts <= vgu_tile_starts + 1;
          else          raw_tile_starts <= raw_tile_starts + 1;
        end
        if (we) begin
          cur_writes <= cur_writes + 1;
          if (cleared_since_start && vgu_mode)
            vgu_post_clear_writes <= vgu_post_clear_writes + 1;
          if (vgu_mode) begin
            vgu_row_writes <= vgu_row_writes + 1;
            if (relu_mode) vgu_relu_writes <= vgu_relu_writes + 1;
            else           vgu_none_writes <= vgu_none_writes + 1;
            vgu_ntile_hits[n_tile] <= vgu_ntile_hits[n_tile] + 1;
            if ({1'b0, addr[2:0]} >= rows_valid) vgu_row_tail_writes <= vgu_row_tail_writes + 1;
            if (cols_valid < 4'd8)               vgu_col_tail_writes <= vgu_col_tail_writes + 1;
          end else begin
            raw_word_writes <= raw_word_writes + 1;
          end
        end
        if (done && done_ready) begin
          cleared_since_start <= 1'b0;
          if (vgu_mode) vgu_done_hits <= vgu_done_hits + 1;
          else          raw_done_hits <= raw_done_hits + 1;
        end
      end
    end
  end

  // NL: VGU-Q-05..10 / VGU-L-07. Every VGU packed C-SRAM write addresses row 0..7 and matches the independent 64-bit signed reference.
  a_vgu_math: assert property (@(posedge clk) disable iff (!rst_n)
    vgu_mode && we && !sync_clear |-> addr < 5'd8 && data === exp_vgu_row[addr[2:0]])
    else $fatal(1, "VGU-Q-05..10/VGU-L-07: addr=%0d got=0x%016x exp=0x%016x", addr, data, exp_vgu_row[addr[2:0]]);
  cover property (@(posedge clk) rst_n && vgu_mode && we && relu_mode);
  cover property (@(posedge clk) rst_n && vgu_mode && we && !relu_mode);

  // NL: VGU-L-09. VGU channel selection indexes all four N-tiles (channels 0..7, 8..15, 16..23, 24..31).
  cover property (@(posedge clk) rst_n && vgu_mode && we && n_tile == 2'd0);
  cover property (@(posedge clk) rst_n && vgu_mode && we && n_tile == 2'd1);
  cover property (@(posedge clk) rst_n && vgu_mode && we && n_tile == 2'd2);
  cover property (@(posedge clk) rst_n && vgu_mode && we && n_tile == 2'd3);

  // NL: VGU-T-03. Padded M-tail rows write exact zero across all eight byte lanes, never ReLU(requant(bias)).
  a_vgu_row_pad: assert property (@(posedge clk) disable iff (!rst_n)
    vgu_mode && we && !sync_clear && ({1'b0, addr[2:0]} >= rows_valid) |-> data === 64'd0)
    else $fatal(1, "VGU-T-03 row pad: addr=%0d rows=%0d data=0x%016x", addr, rows_valid, data);
  cover property (@(posedge clk) rst_n && vgu_mode && we && ({1'b0, addr[2:0]} >= rows_valid));

  // NL: VGU-T-03. Padded N-tail columns write exact zero in every padded byte lane (j >= cols_valid).
  a_vgu_col_pad: assert property (@(posedge clk) disable iff (!rst_n)
    vgu_mode && we && !sync_clear && (cols_valid < 4'd8) |->
      ((data >> (8 * cols_valid)) === 64'd0))
    else $fatal(1, "VGU-T-03 col pad: cols=%0d data=0x%016x", cols_valid, data);
  cover property (@(posedge clk) rst_n && vgu_mode && we && (cols_valid < 4'd8));

  // NL: VGU-L-06 / VGU-W-04. Raw mode bypasses VGU and writes all 32 INT32 accumulator pairs unchanged.
  a_raw_math: assert property (@(posedge clk) disable iff (!rst_n)
    !vgu_mode && we && !sync_clear |-> (6'(addr) < 6'd32) && (data === exp_raw_word[addr]))
    else $fatal(1, "VGU-L-06 raw bypass: addr=%0d got=0x%016x exp=0x%016x", addr, data, exp_raw_word[addr]);
  cover property (@(posedge clk) rst_n && !vgu_mode && we);

  // NL: SVA-08 / VGU-L-07. Collector completion in VGU mode occurs only after 32 scanned pairs and 8 packed row writes.
  a_vgu_done_count: assert property (@(posedge clk) disable iff (!rst_n)
    vgu_mode && done && !sync_clear |-> words == 6'd32 && cur_writes == 8)
    else $fatal(1, "VGU-L-07 done count: words=%0d cur_writes=%0d", words, cur_writes);
  cover property (@(posedge clk) rst_n && vgu_mode && done);

  // NL: SVA-08 / VGU-L-06. Collector completion in raw mode occurs after 32 scanned pairs and 32 raw word writes.
  a_raw_done_count: assert property (@(posedge clk) disable iff (!rst_n)
    !vgu_mode && done && !sync_clear |-> words == 6'd32 && cur_writes == 32)
    else $fatal(1, "VGU-L-06 raw done count: words=%0d cur_writes=%0d", words, cur_writes);
  cover property (@(posedge clk) rst_n && !vgu_mode && done);

  // NL: VGU-P-05 / PP-04. Synchronous clear immediately quenches active/draining VGU state and prevents stale writes.
  a_vgu_sync_clear: assert property (@(posedge clk) disable iff (!rst_n)
    sync_clear |=> !we && !done && ready && words == 6'd0)
    else $fatal(1, "VGU sync_clear did not quench collector state");
  cover property (@(posedge clk) rst_n && sync_clear);

  task automatic check_hits();
    if (vgu_tile_starts == 0 || raw_tile_starts == 0 ||
        vgu_row_writes == 0 || raw_word_writes == 0 ||
        vgu_relu_writes == 0 || vgu_none_writes == 0 ||
        vgu_ntile_hits[0] == 0 || vgu_ntile_hits[1] == 0 ||
        vgu_ntile_hits[2] == 0 || vgu_ntile_hits[3] == 0 ||
        vgu_row_tail_writes == 0 || vgu_col_tail_writes == 0 ||
        vgu_clear_hits == 0 || vgu_post_clear_writes == 0 ||
        vgu_done_hits == 0 || raw_done_hits == 0) begin
      $fatal(1, "Missing VGU collector antecedent coverage: starts=(%0d,%0d) writes=(%0d,%0d) relu/none=(%0d,%0d) ntiles=(%0d,%0d,%0d,%0d) tails=(%0d,%0d) clear=(%0d,%0d)",
             vgu_tile_starts, raw_tile_starts, vgu_row_writes, raw_word_writes,
             vgu_relu_writes, vgu_none_writes,
             vgu_ntile_hits[0], vgu_ntile_hits[1], vgu_ntile_hits[2], vgu_ntile_hits[3],
             vgu_row_tail_writes, vgu_col_tail_writes, vgu_clear_hits, vgu_post_clear_writes);
    end
  endtask
endmodule

// Independent VGU v1 AXI4 DMA bus, protocol, C-span boundary and job transition property monitor.
// Verifies VGU-W-03/04, VGU-L-06/07, VGU-Q-13, VGU-P-03/05, SVA-04, and SVA-06 across arbitrary shapes (e.g. 10x17,
// 16-ch conv1/conv2, 32-ch conv3/conv4, raw fc10), stalls, and RAW -> VGU -> RAW transitions.
module vgu_bus_properties(
  input logic        clk,
  input logic        rst_n,
  input logic        job_active,
  input logic        vgu_mode,
  input logic        rejected,
  input logic        awvalid,
  input logic        awready,
  input logic [31:0] awaddr,
  input logic [7:0]  awlen,
  input logic [2:0]  awsize,
  input logic [1:0]  awburst,
  input logic        wvalid,
  input logic        wready,
  input logic [7:0]  wstrb,
  input logic        wlast,
  input logic        bvalid,
  input logic        bready,
  input logic        irq,
  input logic [31:0] c_base,
  input int unsigned exp_tiles
);
  wire aw_hs = awvalid && awready;
  wire w_hs  = wvalid  && wready;
  wire b_hs  = bvalid  && bready;

  int unsigned aw_count, w_count, b_count, w_in_burst;
  int unsigned exp_bursts, exp_beats, c_span_bytes;
  assign exp_bursts   = vgu_mode ? exp_tiles : (2 * exp_tiles);
  assign exp_beats    = vgu_mode ? (8 * exp_tiles) : (32 * exp_tiles);
  assign c_span_bytes = vgu_mode ? (64 * exp_tiles) : (256 * exp_tiles);

  int vgu_aw_hits, vgu_w_hits, vgu_b_hits, vgu_irq_hits;
  int raw_aw_hits, raw_w_hits, raw_b_hits, raw_irq_hits;
  int reject_hits, stall_aw_hits, stall_w_hits, stall_b_hits;
  int raw_to_vgu_hits, vgu_to_raw_hits;
  int last_completed_mode; // 0 = none, 1 = raw, 2 = vgu

  always @(posedge clk) begin
    if (!rst_n) begin
      aw_count            <= 0;
      w_count             <= 0;
      b_count             <= 0;
      w_in_burst          <= 0;
      vgu_aw_hits         <= 0;
      vgu_w_hits          <= 0;
      vgu_b_hits          <= 0;
      vgu_irq_hits        <= 0;
      raw_aw_hits         <= 0;
      raw_w_hits          <= 0;
      raw_b_hits          <= 0;
      raw_irq_hits        <= 0;
      reject_hits         <= 0;
      stall_aw_hits       <= 0;
      stall_w_hits        <= 0;
      stall_b_hits        <= 0;
      raw_to_vgu_hits     <= 0;
      vgu_to_raw_hits     <= 0;
      last_completed_mode <= 0;
    end else begin
      if (rejected) reject_hits <= reject_hits + 1;
      if (!job_active) begin
        aw_count   <= 0;
        w_count    <= 0;
        b_count    <= 0;
        w_in_burst <= 0;
      end else begin
        if (awvalid && !awready) stall_aw_hits <= stall_aw_hits + 1;
        if (wvalid  && !wready)  stall_w_hits  <= stall_w_hits  + 1;
        if (bvalid  && !bready)  stall_b_hits  <= stall_b_hits  + 1;
        if (aw_hs) begin
          aw_count <= aw_count + 1;
          if (vgu_mode) vgu_aw_hits <= vgu_aw_hits + 1;
          else          raw_aw_hits <= raw_aw_hits + 1;
        end
        if (w_hs) begin
          w_count    <= w_count + 1;
          w_in_burst <= wlast ? 0 : (w_in_burst + 1);
          if (vgu_mode) vgu_w_hits <= vgu_w_hits + 1;
          else          raw_w_hits <= raw_w_hits + 1;
        end
        if (b_hs) begin
          b_count <= b_count + 1;
          if (vgu_mode) vgu_b_hits <= vgu_b_hits + 1;
          else          raw_b_hits <= raw_b_hits + 1;
        end
        if (irq) begin
          if (vgu_mode) begin
            vgu_irq_hits <= vgu_irq_hits + 1;
            if (last_completed_mode == 1) raw_to_vgu_hits <= raw_to_vgu_hits + 1;
            last_completed_mode <= 2;
          end else begin
            raw_irq_hits <= raw_irq_hits + 1;
            if (last_completed_mode == 2) vgu_to_raw_hits <= vgu_to_raw_hits + 1;
            last_completed_mode <= 1;
          end
        end
      end
    end
  end

  // NL: VGU-Q-13. A rejected VGU or conflicting-mode command issues zero AXI DMA write transfers.
  a_vgu_reject_no_dma: assert property (@(posedge clk) disable iff (!rst_n)
    rejected |-> !awvalid && !wvalid)
    else $fatal(1, "VGU-Q-13: DMA write issued during rejected job");
  cover property (@(posedge clk) rst_n && rejected);

  // NL: VGU-L-07 / VGU-P-03 / A-01. Each VGU output tile issues one 8-beat (64-byte) INCR burst within [c_base, c_base + T*64).
  a_vgu_aw_geometry: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && vgu_mode && aw_hs |->
      aw_count < exp_tiles &&
      awaddr == c_base + 64 * aw_count &&
      awlen == 8'd7 && awsize == 3'd3 && awburst == 2'd1 &&
      (awaddr >= c_base) && ((awaddr + 32'd64) <= (c_base + c_span_bytes)))
    else $fatal(1, "VGU-L-07/VGU-P-03 AW: count=%0d/%0d addr=0x%08x base=0x%08x len=%0d",
                aw_count, exp_tiles, awaddr, c_base, awlen);
  cover property (@(posedge clk) rst_n && job_active && vgu_mode && aw_hs);

  // NL: VGU-L-06 / VGU-W-04. Each raw INT32 output tile issues two 16-beat (128-byte) INCR bursts within [c_base, c_base + T*256).
  a_raw_aw_geometry: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && !vgu_mode && aw_hs |->
      aw_count < (2 * exp_tiles) &&
      awaddr == c_base + 128 * aw_count &&
      awlen == 8'd15 && awsize == 3'd3 && awburst == 2'd1 &&
      (awaddr >= c_base) && ((awaddr + 32'd128) <= (c_base + c_span_bytes)))
    else $fatal(1, "VGU-L-06 raw AW: count=%0d/%0d addr=0x%08x base=0x%08x len=%0d",
                aw_count, 2 * exp_tiles, awaddr, c_base, awlen);
  cover property (@(posedge clk) rst_n && job_active && !vgu_mode && aw_hs);

  // NL: VGU-L-07 / VGU-P-03. Every VGU write beat enables all 8 byte lanes (wstrb == 8'hff) and asserts WLAST on beat 7.
  a_vgu_w_beats: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && vgu_mode && w_hs |->
      wstrb == 8'hff && w_count < exp_beats && (wlast == (w_in_burst == 7)))
    else $fatal(1, "VGU-L-07 W: w_count=%0d/%0d w_in_burst=%0d wlast=%0b wstrb=0x%02x",
                w_count, exp_beats, w_in_burst, wlast, wstrb);
  cover property (@(posedge clk) rst_n && job_active && vgu_mode && w_hs && wlast);

  // NL: SVA-06 / VGU-P-03. Job completion IRQ asserts only after all expected W beats and B responses have retired.
  a_vgu_done_after_b: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && irq |->
      aw_count == exp_bursts && w_count == exp_beats && b_count == exp_bursts)
    else $fatal(1, "SVA-06/VGU-P-03 IRQ before write retirement: vgu=%0b aw=%0d/%0d w=%0d/%0d b=%0d/%0d",
                vgu_mode, aw_count, exp_bursts, w_count, exp_beats, b_count, exp_bursts);
  cover property (@(posedge clk) rst_n && job_active && vgu_mode && irq);
  cover property (@(posedge clk) rst_n && job_active && !vgu_mode && irq);

  // NL: SVA-04. AXI write address and write data channels hold payload stable across backpressure stalls.
  a_vgu_aw_hold: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && awvalid && !awready |=> awvalid && $stable({awaddr, awlen, awsize, awburst}))
    else $fatal(1, "SVA-04: AW channel unstable under stall");
  cover property (@(posedge clk) rst_n && job_active && awvalid && !awready);

  a_vgu_w_hold: assert property (@(posedge clk) disable iff (!rst_n)
    job_active && wvalid && !wready |=> wvalid && $stable({wstrb, wlast}))
    else $fatal(1, "SVA-04: W channel unstable under stall");
  cover property (@(posedge clk) rst_n && job_active && wvalid && !wready);

  // NL: VGU-P-05. Consecutive RAW -> VGU -> RAW jobs transition cleanly on the same subsystem instance.
  cover property (@(posedge clk) rst_n && job_active && vgu_mode && irq && (last_completed_mode == 1));
  cover property (@(posedge clk) rst_n && job_active && !vgu_mode && irq && (last_completed_mode == 2));

  task automatic check_hits();
    if (vgu_aw_hits == 0 || vgu_w_hits == 0 || vgu_b_hits == 0 || vgu_irq_hits == 0 ||
        raw_aw_hits == 0 || raw_w_hits == 0 || raw_b_hits == 0 || raw_irq_hits == 0 ||
        reject_hits == 0 || stall_aw_hits == 0 || stall_w_hits == 0 ||
        raw_to_vgu_hits == 0 || vgu_to_raw_hits == 0) begin
      $fatal(1, "Missing VGU bus antecedent coverage: vgu(aw=%0d,w=%0d,b=%0d,irq=%0d) raw(aw=%0d,w=%0d,b=%0d,irq=%0d) rej=%0d stalls(aw=%0d,w=%0d) trans(r2v=%0d,v2r=%0d)",
             vgu_aw_hits, vgu_w_hits, vgu_b_hits, vgu_irq_hits,
             raw_aw_hits, raw_w_hits, raw_b_hits, raw_irq_hits,
             reject_hits, stall_aw_hits, stall_w_hits,
             raw_to_vgu_hits, vgu_to_raw_hits);
    end
  endtask
endmodule
