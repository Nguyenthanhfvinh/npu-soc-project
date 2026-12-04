// Simulation-only observer for the ZedBoard npu_top build in run_regression.py.
// Each row in pe_edges.txt is one rising edge, written after its registers settle.
module systolic_trace_probe (
  input wire clk,
  input wire start,
  input wire active,
  input wire done,
  input wire job_done
);
  integer stream;
  integer cycle = 0;
  logic sampled_start;
  wire [67:0] sample [0:63];

  initial begin
    stream = $fopen("pe_edges.txt", "w");
    if (!stream) $fatal(1, "Cannot open PE capture file");
  end

  always @(posedge clk) begin
    cycle <= cycle + 1;
    sampled_start <= start;
  end

  for (genvar row = 0; row < 8; row++) begin : rows
    for (genvar col = 0; col < 8; col++) begin : cols
      `define SYSTOLIC_VIEW_PE npu_top.compute.array.rows[row].cols[col].pe
      logic [7:0] a, b;
      logic av, bv, commit;
      always @(posedge clk) begin
        a <= `SYSTOLIC_VIEW_PE.a_i;
        b <= `SYSTOLIC_VIEW_PE.b_i;
        av <= `SYSTOLIC_VIEW_PE.av_i;
        bv <= `SYSTOLIC_VIEW_PE.bv_i;
        commit <= `SYSTOLIC_VIEW_PE.rst_ni && `SYSTOLIC_VIEW_PE.ce_i &&
                  !`SYSTOLIC_VIEW_PE.flush_i && !`SYSTOLIC_VIEW_PE.clear_acc_i &&
                  `SYSTOLIC_VIEW_PE.mul_v_q;
      end
      assign sample[8*row+col] = {a, b, av, bv, `SYSTOLIC_VIEW_PE.prod_q,
                                  `SYSTOLIC_VIEW_PE.mul_v_q, `SYSTOLIC_VIEW_PE.acc_o, commit};
      `undef SYSTOLIC_VIEW_PE
    end
  end

  always @(negedge clk) begin
    if (cycle > 0) begin
      $fwrite(stream, "%0d %b%b%b%b", cycle, sampled_start, active, done, job_done);
      for (int pe = 0; pe < 64; pe++) $fwrite(stream, " %b", sample[pe]);
      $fwrite(stream, "\n");
    end
  end
  final $fclose(stream);
endmodule

bind npu_top systolic_trace_probe viewer_probe(
  .clk(clk_i), .start(comp_start), .active(comp_active), .done(comp_done),
  .job_done(mon_job_done_o)
);
