module miter (
  input  [  0:0] \__pi_clk ,
  input  [  0:0] \__pi_d ,
  input  [  0:0] \__pi_rst_n ,
`ifdef DIRECT_CROSS_POINTS
`else
`endif
  output [  0:0] \__po_o__gold ,
  output [  0:0] \__po_q0__gold ,
  output [  0:0] \__po_q1__gold ,
  output [  0:0] \__po_o__gate ,
  output [  0:0] \__po_q0__gate ,
  output [  0:0] \__po_q1__gate
);
  \gold.tiny.o gold (
    .\__pi_clk (\__pi_clk ),
    .\__pi_d (\__pi_d ),
    .\__pi_rst_n (\__pi_rst_n ),
`ifdef DIRECT_CROSS_POINTS
`else
`endif
    .\__po_o (\__po_o__gold ),
    .\__po_q0 (\__po_q0__gold ),
    .\__po_q1 (\__po_q1__gold )
  );
  \gate.tiny.o gate (
    .\__pi_clk (\__pi_clk ),
    .\__pi_d (\__pi_d ),
    .\__pi_rst_n (\__pi_rst_n ),
`ifdef DIRECT_CROSS_POINTS
`else
`endif
    .\__po_o (\__po_o__gate ),
    .\__po_q0 (\__po_q0__gate ),
    .\__po_q1 (\__po_q1__gate )
  );
`ifdef ASSUME_DEFINED_INPUTS
  miter_def_prop #(1, "assume") \__pi_clk__assume (\__pi_clk );
  miter_def_prop #(1, "assume") \__pi_d__assume (\__pi_d );
  miter_def_prop #(1, "assume") \__pi_rst_n__assume (\__pi_rst_n );
`endif
`ifndef DIRECT_CROSS_POINTS
`endif
`ifdef CHECK_MATCH_POINTS
`endif
`ifdef CHECK_OUTPUTS
  miter_cmp_prop #(1, "assert") \__po_o__assert (\__po_o__gold , \__po_o__gate );
  miter_cmp_prop #(1, "assert") \__po_q0__assert (\__po_q0__gold , \__po_q0__gate );
  miter_cmp_prop #(1, "assert") \__po_q1__assert (\__po_q1__gold , \__po_q1__gate );
`endif
`ifdef COVER_DEF_CROSS_POINTS
  `ifdef DIRECT_CROSS_POINTS
  `else
  `endif
`endif
`ifdef COVER_DEF_GOLD_MATCH_POINTS
`endif
`ifdef COVER_DEF_GATE_MATCH_POINTS
`endif
`ifdef COVER_DEF_GOLD_OUTPUTS
  miter_def_prop #(1, "cover") \__po_o__gold_cover (\__po_o__gold );
  miter_def_prop #(1, "cover") \__po_q0__gold_cover (\__po_q0__gold );
  miter_def_prop #(1, "cover") \__po_q1__gold_cover (\__po_q1__gold );
`endif
`ifdef COVER_DEF_GATE_OUTPUTS
  miter_def_prop #(1, "cover") \__po_o__gate_cover (\__po_o__gate );
  miter_def_prop #(1, "cover") \__po_q0__gate_cover (\__po_q0__gate );
  miter_def_prop #(1, "cover") \__po_q1__gate_cover (\__po_q1__gate );
`endif
endmodule
module miter_cmp_prop #(parameter WIDTH=1, parameter TYPE="assert") (input [WIDTH-1:0] in_gold, in_gate);
  reg okay;
  integer i;
  always @* begin
    okay = 1;
    for (i = 0; i < WIDTH; i = i+1)
      okay = okay && (in_gold[i] === 1'bx || in_gold[i] === in_gate[i]);
  end
  generate
    if (TYPE == "assert") always @* assert(okay);
    if (TYPE == "assume") always @* assume(okay);
    if (TYPE == "cover")  always @* cover(okay);
  endgenerate
endmodule
module miter_def_prop #(parameter WIDTH=1, parameter TYPE="assert") (input [WIDTH-1:0] in);
  wire okay = ^in !== 1'bx;
  generate
    if (TYPE == "assert") always @* assert(okay);
    if (TYPE == "assume") always @* assume(okay);
    if (TYPE == "cover")  always @* cover(okay);
  endgenerate
endmodule
module \gold.tiny.o (
  input  [  0:0] \__pi_clk ,
  input  [  0:0] \__pi_d ,
  input  [  0:0] \__pi_rst_n ,
  output [  0:0] \__po_o ,
  output [  0:0] \__po_q0 ,
  output [  0:0] \__po_q1
);
endmodule
module \gate.tiny.o (
  input  [  0:0] \__pi_clk ,
  input  [  0:0] \__pi_d ,
  input  [  0:0] \__pi_rst_n ,
  output [  0:0] \__po_o ,
  output [  0:0] \__po_q0 ,
  output [  0:0] \__po_q1
);
endmodule
