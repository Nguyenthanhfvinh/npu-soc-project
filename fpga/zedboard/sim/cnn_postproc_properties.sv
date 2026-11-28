// Reference arithmetic for PP-02 from the trained convolution in cnn.json.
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
