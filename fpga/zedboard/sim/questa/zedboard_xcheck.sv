// 4-state X/Z monitor for zedboard_subsys_tb (QuestaSim only; Verilator is 2-state and cannot see X).
// Elaborated as a second top-level next to zedboard_subsys_tb, so the self-checking testbench is untouched.
// After reset release, every DUT output and every payload qualified by its VALID must be 0/1.
module zedboard_xcheck;
 `define TB $root.zedboard_subsys_tb
 int unsigned x_errors = 0;
 int unsigned checked_cycles = 0;
 int unsigned settle = 0;

 task automatic chk(input bit bad, input string what);
  if (bad) begin
   x_errors++;
   if (x_errors <= 20) $error("XCHECK: X/Z on %s at %0t", what, $time);
  end
 endtask

 always @(posedge `TB.aclk) begin
  if (`TB.aresetn !== 1'b1) settle <= 0;
  else if (settle < 4) settle <= settle + 1;
  else begin
   checked_cycles <= checked_cycles + 1;
   // Control outputs: must always be known
   chk($isunknown({`TB.awready, `TB.wready, `TB.bvalid, `TB.arready, `TB.rvalid}), "AXI4-Lite handshake outputs");
   chk($isunknown({`TB.m_awvalid, `TB.m_arvalid, `TB.m_wvalid, `TB.m_bready, `TB.m_rready}), "HP0 DMA handshake outputs");
   chk($isunknown(`TB.irq), "irq_o");
   chk($isunknown(`TB.leds), "leds_o");
   chk($isunknown({`TB.m_awcache, `TB.m_arcache}), "HP0 cache attributes");
   chk($isunknown(`TB.dut.u_impl.u_npu_wrapper.core.csr.status_word), "CSR STATUS word");
   chk($isunknown(`TB.dut.u_impl.u_npu_wrapper.core.controller.state_q), "controller state_q");
   // Payloads: must be known whenever qualified by VALID
   if (`TB.bvalid === 1'b1) chk($isunknown(`TB.bresp), "s_axil_bresp");
   if (`TB.rvalid === 1'b1) chk($isunknown({`TB.rresp, `TB.rdata}), "s_axil_rresp/rdata");
   if (`TB.m_awvalid === 1'b1) chk($isunknown({`TB.m_awaddr, `TB.m_awlen, `TB.m_awsize, `TB.m_awburst}), "HP0 AW payload");
   if (`TB.m_arvalid === 1'b1) chk($isunknown({`TB.m_araddr, `TB.m_arlen, `TB.m_arsize, `TB.m_arburst}), "HP0 AR payload");
   if (`TB.m_wvalid === 1'b1) chk($isunknown({`TB.m_wdata, `TB.m_wstrb, `TB.m_wlast}), "HP0 W payload");
  end
 end

 final begin
  if (x_errors == 0 && checked_cycles > 0)
   $display("XCHECK PASS: 0 X/Z events over %0d checked cycles", checked_cycles);
  else
   $display("XCHECK FAIL: %0d X/Z events over %0d checked cycles", x_errors, checked_cycles);
 end
 `undef TB
endmodule
