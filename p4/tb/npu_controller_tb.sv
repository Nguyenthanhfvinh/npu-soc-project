// Self-checking testbench for p4/rtl/npu_controller.sv against the frozen R1 controller
// (p4/reference/npu_controller_r1.sv).
//
// Each harness = one stage controller + behavioural DMA / compute / collector engines.
// The engines tag every scratchpad bank with the (tile, chunk) that the DMA loaded into it, so a
// compute that reads the wrong bank, or a DMA that overwrites the bank being read, is detected.
//
// Checks:
//  1. ENABLE_PINGPONG=0 is cycle-equivalent to the R1 controller (all common outputs compared
//     every cycle, with and without compute stalls).
//  2. ENABLE_PINGPONG=1 accepts stages in the R1 order, reads the correct bank for every chunk,
//     never writes the bank being computed, and finishes with ordinal == advances == T*(3Q+2).
//  3. Soft reset and DMA error while a background compute is running retire only after that
//     compute has finished (no deadlock, no early buffer release); after a soft reset at most the
//     one retained offer is accepted.
//  4. Ping-pong is never slower than R1 and is faster when Q > 1.
// Run by p4/run_verification.py (Verilator --binary --timing --assert).

module ctrl_harness #(
 parameter bit USE_REF   = 1'b0,  // 1: frozen R1 controller, 0: npu_controller
 parameter bit PP        = 1'b0,  // ENABLE_PINGPONG
 parameter int DMA_LAT   = 40,    // cycles from DMA acceptance to completion
 parameter int STALL_MOD = 0      // 0: no stall; N: compute makes no progress every N-th cycle
) (
 input  logic        clk_i,
 input  logic        rst_ni,
 input  logic        start_i,
 input  logic        soft_reset_i,
 input  logic [31:0] m_i,
 input  logic [31:0] n_i,
 input  logic [31:0] k_i,
 input  int          err_accept_i,     // DMA acceptance index that returns an error (-1: none)
 output logic [255:0] obs_o,           // common controller outputs, for lockstep comparison
 output logic        owner_o,
 output logic        job_done_o,
 output logic        job_error_o,
 output logic        reset_ack_o,
 output logic [31:0] index_o,
 output logic [31:0] error_code_o,
 output logic        overlap_o,        // DMA load and compute active in the same cycle
 output logic        waiting_o,        // COMPUTE offered but held behind a background compute
 output int          errors_o,
 output int          advances_o,
 output int          accepts_o
);
 // ---------------------------------------------------------------- controller
 logic dma_cmd_valid, dma_write, compute_start, collect_start, done_ready, abort, stage_valid;
 logic stage_accept, hold, stage_advance, fault, recovery_ack, clear, last_k, last_tile;
 logic wr_bank, rd_bank, bg_busy, bg_advance;
 logic [31:0] tile, chunk;
 logic [2:0]  kind;
 logic [63:0] address;
 logic [9:0]  bytes;
 logic [3:0]  rows, cols;
 logic [6:0]  valid_k;
 logic dma_ready, dma_done, dma_ok, compute_ready, compute_done, collect_ready, collect_done;

 if (USE_REF) begin : g_ref
  npu_controller_r1 u_ctrl (
   .clk_i, .rst_ni, .start_i, .soft_reset_i, .stage_ready_i(1'b1), .isolation_ack_i(1'b0),
   .recover_i(1'b0), .external_fault_i(1'b0), .m_i, .n_i, .k_i,
   .a_i(64'h8040_0000), .b_i(64'h8060_0000), .c_i(64'h807c_0000),
   .dma_ready_i(dma_ready), .compute_ready_i(compute_ready), .collect_ready_i(collect_ready),
   .dma_done_i(dma_done), .dma_ok_i(dma_ok), .dma_quiesced_i(1'b1),
   .compute_done_i(compute_done), .collect_done_i(collect_done),
   .dma_cmd_valid_o(dma_cmd_valid), .dma_write_o(dma_write), .compute_start_o(compute_start),
   .collect_start_o(collect_start), .done_ready_o(done_ready), .abort_o(abort),
   .stage_valid_o(stage_valid), .stage_accept_o(stage_accept), .owner_o, .hold_o(hold),
   .stage_advance_o(stage_advance), .job_done_o, .job_error_o, .fault_o(fault), .reset_ack_o,
   .recovery_ack_o(recovery_ack), .error_code_o, .index_o, .tile_o(tile), .chunk_o(chunk),
   .kind_o(kind), .address_o(address), .bytes_o(bytes), .rows_o(rows), .cols_o(cols),
   .valid_k_o(valid_k), .clear_o(clear), .last_k_o(last_k), .last_tile_o(last_tile));
  assign wr_bank = 1'b0;
  assign rd_bank = 1'b0;
  assign bg_busy = 1'b0;
  assign bg_advance = 1'b0;
 end else begin : g_dut
  npu_controller #(.ENABLE_PINGPONG(PP)) u_ctrl (
   .clk_i, .rst_ni, .start_i, .soft_reset_i, .stage_ready_i(1'b1), .isolation_ack_i(1'b0),
   .recover_i(1'b0), .external_fault_i(1'b0), .m_i, .n_i, .k_i,
   .a_i(64'h8040_0000), .b_i(64'h8060_0000), .c_i(64'h807c_0000),
   .dma_ready_i(dma_ready), .compute_ready_i(compute_ready), .collect_ready_i(collect_ready),
   .dma_done_i(dma_done), .dma_ok_i(dma_ok), .dma_quiesced_i(1'b1),
   .compute_done_i(compute_done), .collect_done_i(collect_done),
   .dma_cmd_valid_o(dma_cmd_valid), .dma_write_o(dma_write), .compute_start_o(compute_start),
   .collect_start_o(collect_start), .done_ready_o(done_ready), .abort_o(abort),
   .stage_valid_o(stage_valid), .stage_accept_o(stage_accept), .owner_o, .hold_o(hold),
   .stage_advance_o(stage_advance), .job_done_o, .job_error_o, .fault_o(fault), .reset_ack_o,
   .recovery_ack_o(recovery_ack), .error_code_o, .index_o, .tile_o(tile), .chunk_o(chunk),
   .kind_o(kind), .address_o(address), .bytes_o(bytes), .rows_o(rows), .cols_o(cols),
   .valid_k_o(valid_k), .clear_o(clear), .last_k_o(last_k), .last_tile_o(last_tile),
   .wr_bank_o(wr_bank), .rd_bank_o(rd_bank), .bg_busy_o(bg_busy), .bg_advance_o(bg_advance));
 end

 assign obs_o = {17'b0, dma_cmd_valid, dma_write, compute_start, collect_start, done_ready, abort,
                 stage_valid, stage_accept, owner_o, hold, stage_advance, job_done_o, job_error_o,
                 fault, reset_ack_o, recovery_ack, error_code_o, index_o, tile, chunk, kind, address,
                 bytes, rows, cols, valid_k, clear, last_k, last_tile};
 assign waiting_o = stage_valid && kind == 3'd2 && bg_busy;

 // ---------------------------------------------------------------- engines and checks
 wire [31:0] q_chunks = (k_i + 63) >> 6;
 logic [63:0] a_tag [2], b_tag [2];
 logic        dma_busy, dma_err_q, dma_bank;
 logic [2:0]  dma_kind;
 logic [31:0] dma_tile, dma_chunk;
 int          dma_cnt, dma_accepts;
 logic        comp_active, comp_first, comp_bank;
 logic [63:0] comp_tag;
 int          comp_cnt, cycle, chunks_done;
 logic        col_active;
 int          col_cnt;
 int          exp_kind;
 logic [31:0] exp_tile, exp_chunk;
 // The compute engine issues its first read in the cycle after acceptance; the bank is sampled
 // there and must then stay unchanged.
 wire         active_bank = comp_first ? rd_bank : comp_bank;

 assign dma_ready     = !dma_busy && !dma_done;
 assign compute_ready = !comp_active && !compute_done;
 assign collect_ready = !col_active && !collect_done;
 assign overlap_o     = dma_busy && dma_kind < 2 && comp_active;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   dma_busy <= 0; dma_done <= 0; dma_ok <= 0; dma_err_q <= 0; dma_bank <= 0; dma_kind <= 0;
   dma_tile <= 0; dma_chunk <= 0; dma_cnt <= 0; dma_accepts <= 0;
   comp_active <= 0; comp_first <= 0; compute_done <= 0; comp_bank <= 0; comp_tag <= '0;
   comp_cnt <= 0; cycle <= 0; chunks_done <= 0;
   col_active <= 0; collect_done <= 0; col_cnt <= 0;
   a_tag[0] <= '1; a_tag[1] <= '1; b_tag[0] <= '1; b_tag[1] <= '1;
   exp_kind <= 0; exp_tile <= 0; exp_chunk <= 0;
   errors_o <= 0; advances_o <= 0; accepts_o <= 0;
  end else begin
   cycle <= cycle + 1;
   if (start_i) begin
    dma_accepts <= 0; exp_kind <= 0; exp_tile <= 0; exp_chunk <= 0; advances_o <= 0; chunks_done <= 0;
    accepts_o <= 0;
   end
   if (stage_advance) advances_o <= advances_o + 1;
   if (stage_accept) accepts_o <= accepts_o + 1;
   // Completed stages never run ahead of the foreground ordinal.
   if (advances_o > int'(index_o)) begin
    $error("[%m] %0d completions reported for ordinal %0d", advances_o, index_o);
    errors_o <= errors_o + 1;
   end
   if (bg_advance && !stage_advance) begin
    $error("[%m] bg_advance without stage_advance");
    errors_o <= errors_o + 1;
   end

   // Stage order is the R1 order in every mode.
   if (stage_accept) begin
    if (int'(kind) != exp_kind || tile != exp_tile || chunk != exp_chunk) begin
     $error("[%m] stage order: got kind%0d t%0d c%0d, expected kind%0d t%0d c%0d",
            kind, tile, chunk, exp_kind, exp_tile, exp_chunk);
     errors_o <= errors_o + 1;
    end
    case (kind)
     3'd0: exp_kind <= 1;
     3'd1: exp_kind <= 2;
     3'd2: if (chunk + 1 < q_chunks) begin exp_kind <= 0; exp_chunk <= chunk + 1; end
           else begin exp_kind <= 3; exp_chunk <= 0; end
     3'd3: exp_kind <= 4;
     default: begin exp_kind <= 0; exp_chunk <= 0; exp_tile <= tile + 1; end
    endcase
   end

   // DMA engine.
   if (dma_done && done_ready) dma_done <= 0;
   if (dma_cmd_valid && dma_ready) begin
    dma_busy <= 1; dma_cnt <= DMA_LAT; dma_bank <= wr_bank; dma_kind <= kind;
    dma_tile <= tile; dma_chunk <= chunk; dma_err_q <= (dma_accepts == err_accept_i);
    dma_accepts <= dma_accepts + 1;
   end else if (dma_busy) begin
    if (dma_cnt > 1) dma_cnt <= dma_cnt - 1;
    else begin
     dma_busy <= 0; dma_done <= 1; dma_ok <= !dma_err_q;
     if (dma_kind == 0) a_tag[dma_bank] <= {dma_tile, dma_chunk};
     if (dma_kind == 1) b_tag[dma_bank] <= {dma_tile, dma_chunk};
    end
   end
   if (dma_busy && dma_kind < 2 && comp_active && dma_bank == active_bank) begin
    $error("[%m] DMA writes bank %0d while compute reads it", dma_bank);
    errors_o <= errors_o + 1;
   end

   // Compute engine.
   if (compute_done && done_ready) compute_done <= 0;
   if (compute_start && compute_ready) begin
    comp_active <= 1; comp_first <= 1; comp_cnt <= int'(valid_k) + 15; comp_tag <= {tile, chunk};
    if (chunk == 0) chunks_done <= 0;
   end else if (comp_active) begin
    if (comp_first) begin
     comp_first <= 0; comp_bank <= rd_bank;
     if (a_tag[rd_bank] != comp_tag || b_tag[rd_bank] != comp_tag) begin
      $error("[%m] compute %h reads bank %0d holding A=%h B=%h", comp_tag, rd_bank,
             a_tag[rd_bank], b_tag[rd_bank]);
      errors_o <= errors_o + 1;
     end
    end else if (rd_bank != comp_bank) begin
     $error("[%m] read bank changed during compute");
     errors_o <= errors_o + 1;
    end
    if (STALL_MOD == 0 || (cycle % STALL_MOD) != 0) begin
     if (comp_cnt > 1) comp_cnt <= comp_cnt - 1;
     else begin comp_active <= 0; compute_done <= 1; chunks_done <= chunks_done + 1; end
    end
   end

   // Collector engine.
   if (collect_done && done_ready) collect_done <= 0;
   if (collect_start && collect_ready) begin
    col_active <= 1; col_cnt <= 32;
    if (comp_active || chunks_done != int'(q_chunks)) begin
     $error("[%m] collect before all %0d chunks computed (%0d done, active=%0d)",
            q_chunks, chunks_done, comp_active);
     errors_o <= errors_o + 1;
    end
   end else if (col_active) begin
    if (col_cnt > 1) col_cnt <= col_cnt - 1;
    else begin col_active <= 0; collect_done <= 1; end
   end

   // Ownership may return to software only when no engine still uses the banks.
   if ((reset_ack_o || job_error_o) && comp_active) begin
    $error("[%m] retire (reset_ack=%0d job_error=%0d) while compute still active", reset_ack_o, job_error_o);
    errors_o <= errors_o + 1;
   end
  end
 end
endmodule


module npu_controller_tb;
 localparam int N   = 7;
 localparam int LAT = 60;   // DMA latency > compute latency for small K, so overlap is visible
 logic clk = 1'b0, rst_n = 1'b0, start = 1'b0, soft_reset = 1'b0;
 logic [31:0] m, n, k;
 int err_accept = -1;
 int failures = 0;
 always #5 clk = ~clk;

 // 0..2: no stall (R1, PP=0, PP=1); 3..5: compute stalls every 3rd cycle;
 // 6: PP=1 with a fast DMA, so COMPUTE of the next chunk waits behind the background compute.
 logic [255:0] obs [N];
 logic owner [N], done [N], jerr [N], rack [N], ovl [N], waiting [N];
 logic [31:0] idx [N], ecode [N];
 int errs [N], adv [N], acc [N];

 `define HARNESS(I, REF, PPV, DLAT, STALL) \
  ctrl_harness #(.USE_REF(REF), .PP(PPV), .DMA_LAT(DLAT), .STALL_MOD(STALL)) h``I ( \
   .clk_i(clk), .rst_ni(rst_n), .start_i(start), .soft_reset_i(soft_reset), .m_i(m), .n_i(n), .k_i(k), \
   .err_accept_i(err_accept), .obs_o(obs[I]), .owner_o(owner[I]), .job_done_o(done[I]), \
   .job_error_o(jerr[I]), .reset_ack_o(rack[I]), .index_o(idx[I]), .error_code_o(ecode[I]), \
   .overlap_o(ovl[I]), .waiting_o(waiting[I]), .errors_o(errs[I]), .advances_o(adv[I]), .accepts_o(acc[I]));
 `HARNESS(0, 1'b1, 1'b0, LAT, 0)
 `HARNESS(1, 1'b0, 1'b0, LAT, 0)
 `HARNESS(2, 1'b0, 1'b1, LAT, 0)
 `HARNESS(3, 1'b1, 1'b0, LAT, 3)
 `HARNESS(4, 1'b0, 1'b0, LAT, 3)
 `HARNESS(5, 1'b0, 1'b1, LAT, 3)
 `HARNESS(6, 1'b0, 1'b1, 10, 0)

 // Lockstep: ENABLE_PINGPONG=0 must match R1 on every cycle.
 int lock_fail = 0;
 always @(posedge clk) if (rst_n) begin
  if (obs[0] !== obs[1]) begin $error("lockstep R1 vs PP=0 (no stall) differs: %h / %h", obs[0], obs[1]); lock_fail++; end
  if (obs[3] !== obs[4]) begin $error("lockstep R1 vs PP=0 (stall) differs"); lock_fail++; end
 end

 // Sticky per-job flags, cleared by the start pulse.
 logic [N-1:0] seen_done = '0, seen_err = '0, seen_rack = '0, seen_ovl = '0, seen_wait = '0;
 int finish_cycle [N];
 int cyc = 0, start_cycle = 0;
 always @(posedge clk) begin
  cyc <= cyc + 1;
  if (start) begin
   seen_done <= '0; seen_err <= '0; seen_rack <= '0; seen_ovl <= '0; seen_wait <= '0; start_cycle <= cyc;
  end else begin
   for (int i = 0; i < N; i++) begin
    if (done[i] && !seen_done[i]) begin seen_done[i] <= 1'b1; finish_cycle[i] <= cyc; end
    if (jerr[i]) seen_err[i] <= 1'b1;
    if (rack[i]) seen_rack[i] <= 1'b1;
    if (ovl[i]) seen_ovl[i] <= 1'b1;
    if (waiting[i]) seen_wait[i] <= 1'b1;
   end
  end
 end

 task automatic pulse_start(input int mm, input int nn, input int kk);
  m = mm; n = nn; k = kk;
  @(negedge clk); start = 1'b1;
  @(negedge clk); start = 1'b0;
 endtask

 // what_kind: 0 = job done, 1 = job error, 2 = reset ack; every harness must report it.
 task automatic wait_all(input int what_kind, input string what, input int limit);
  int t = 0;
  while (t < limit) begin
   @(posedge clk); t++;
   if (what_kind == 0 && &seen_done) break;
   if (what_kind == 1 && &seen_err) break;
   if (what_kind == 2 && &seen_rack) break;
  end
  if (t >= limit) begin $error("timeout waiting for %s (done=%b err=%b rack=%b)", what, seen_done, seen_err, seen_rack); failures++; end
  repeat (3) @(posedge clk);
  for (int i = 0; i < N; i++) if (owner[i]) begin $error("%s: harness %0d still owns buffers", what, i); failures++; end
 endtask

 task automatic run_job(input int mm, input int nn, input int kk);
  int t_tiles = ((mm + 7) / 8) * ((nn + 7) / 8);
  int q = (kk + 63) / 64;
  int s = t_tiles * (3 * q + 2);
  pulse_start(mm, nn, kk);
  wait_all(0, $sformatf("job %0dx%0dx%0d", mm, nn, kk), 200 * s + 2000);
  for (int i = 0; i < N; i++) begin
   if (idx[i] != 32'(s) || adv[i] != s || acc[i] != s) begin
    $error("job %0dx%0dx%0d harness %0d: ordinal %0d advances %0d accepts %0d, expected %0d",
           mm, nn, kk, i, idx[i], adv[i], acc[i], s);
    failures++;
   end
  end
  for (int g = 0; g < 2; g++) begin
   int r1 = finish_cycle[3 * g + 0] - start_cycle, p0 = finish_cycle[3 * g + 1] - start_cycle,
       p1 = finish_cycle[3 * g + 2] - start_cycle;
   if (p0 != r1) begin $error("PP=0 latency %0d != R1 %0d", p0, r1); failures++; end
   if (p1 > r1) begin $error("ping-pong slower than R1: %0d > %0d", p1, r1); failures++; end
   if (q > 1 && !(p1 < r1)) begin $error("no ping-pong gain for Q=%0d", q); failures++; end
   if (q > 1 && !seen_ovl[3 * g + 2]) begin $error("no DMA/compute overlap observed for Q=%0d", q); failures++; end
   $display("job %4dx%4dx%4d stall=%0d: S=%0d  R1=%0d cycles  ping-pong=%0d cycles (-%.1f%%)",
            mm, nn, kk, g, s, r1, p1, 100.0 * (r1 - p1) / r1);
  end
  if (q > 2 && !seen_wait[6]) begin $error("fast-DMA harness never waited behind a background compute"); failures++; end
 endtask

 // Soft reset issued when `trigger` holds; afterwards every harness accepts at most the one
 // offer that was already retained, and acknowledges the reset only when no engine is active.
 task automatic abort_when(input int which, input string what);
  int acc_before [N];
  pulse_start(1, 8, 512);
  if (which == 0) while (!ovl[2]) @(posedge clk);
  else while (!waiting[6]) @(posedge clk);
  @(negedge clk); soft_reset = 1'b1;
  for (int i = 0; i < N; i++) acc_before[i] = acc[i];
  @(negedge clk); soft_reset = 1'b0;
  wait_all(2, what, 20000);
  if (|seen_err) begin $error("%s produced job_error", what); failures++; end
  for (int i = 0; i < N; i++) if (acc[i] - acc_before[i] > 1) begin
   $error("%s: harness %0d accepted %0d stages after the abort", what, i, acc[i] - acc_before[i]); failures++;
  end
 endtask

 initial begin
  m = 0; n = 0; k = 0;
  repeat (4) @(posedge clk);
  rst_n = 1'b1;
  repeat (2) @(posedge clk);

  // 1-2, 4: functional order, banks, lockstep and latency on several shapes.
  run_job(8, 8, 64);
  run_job(17, 19, 65);
  run_job(1, 100, 784);
  run_job(16, 16, 256);
  run_job(9, 3, 300);

  // 3a: soft reset while a DMA load overlaps a background compute.
  abort_when(0, "soft reset during overlap");
  // 3b: soft reset while COMPUTE of the next chunk is offered behind the background compute.
  abort_when(1, "soft reset while COMPUTE waits");

  // 3c: DMA error on READ_A of chunk 1 (acceptance #2), issued while chunk 0 computes in background.
  err_accept = 2;
  pulse_start(1, 8, 512);
  wait_all(1, "DMA error during overlap", 20000);
  for (int i = 0; i < N; i++) if (ecode[i] != 32'd5) begin $error("harness %0d error code %0d", i, ecode[i]); failures++; end
  if (|seen_rack) begin $error("DMA error produced reset_ack"); failures++; end
  err_accept = -1;

  // Controllers must accept a clean job after every retirement.
  run_job(8, 16, 128);

  for (int i = 0; i < N; i++) failures += errs[i];
  failures += lock_fail;
  if (failures != 0) $fatal(1, "FAIL npu_controller_tb: %0d failures", failures);
  $display("PASS npu_controller_tb: lockstep R1==PP0, bank tags, retire-after-drain, abort offers, latency");
  $finish;
 end
endmodule
