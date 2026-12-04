`timescale 1ns/1ps
// PK-R-01/R-02. Isolate after HP0 WLAST, before the responder offers B.
// A legal OKAY response drains the fabric while isolation blocks old responses.
// Observe each pool field on the independent controller recovery handshake.
module pk_recovery_addendum;
  logic clk = 0, rstn = 0;
  always #5 clk = !clk;

  localparam logic [15:0] CONTROL = 16'h0004, IRQ_EN = 16'h000c,
    A_LO = 16'h0020, B_LO = 16'h0028, C_LO = 16'h0030,
    DIM_M = 16'h0038, DIM_N = 16'h003c, DIM_K = 16'h0040,
    ISO_CTRL = 16'h1000, ISO_STAT = 16'h1004, EXT_CTRL = 16'h2000,
    COEFF_M = 16'h2480, COEFF_S = 16'h2500, PK_GEOM = 16'h2700;
  localparam logic [31:0] A_BASE = 32'h10010000, B_BASE = 32'h10400000,
    C_BASE = 32'h10800000;
  logic [15:0] s_awaddr = 0, s_araddr = 0;
  logic [31:0] s_wdata = 0, s_rdata;
  logic s_awvalid = 0, s_wvalid = 0, s_arvalid = 0, s_awready, s_wready, s_arready;
  logic s_bvalid, s_rvalid;
  logic [1:0] s_bresp, s_rresp, arid, awid, rid = 0;
  logic [31:0] awaddr;
  logic [7:0] arlen, awlen, wstrb, read_left = 0;
  logic awvalid, wvalid, wlast, bvalid = 0, bready, arvalid, rready;
  logic rvalid = 0, rlast;
  logic [63:0] wdata;
  logic irq, recovery_ack, protocol_fault;
  logic response_allowed = 0, recovery_sample = 0;
  logic [2:0] dirty_credit = 0, clear_errors = 0;
  int aw_count = 0, w_count = 0, b_count = 0, recovery_count = 0;
  logic saw_wlast = 0, saw_isolated_b = 0;

  pk_dut dut (
    .aclk(clk), .aresetn(rstn),
    .s_axil_awaddr(s_awaddr), .s_axil_awvalid(s_awvalid), .s_axil_awready(s_awready),
    .s_axil_wdata(s_wdata), .s_axil_wstrb(4'hf), .s_axil_wvalid(s_wvalid),
    .s_axil_wready(s_wready), .s_axil_bresp(s_bresp), .s_axil_bvalid(s_bvalid),
    .s_axil_bready(1'b1), .s_axil_araddr(s_araddr), .s_axil_arvalid(s_arvalid),
    .s_axil_arready(s_arready), .s_axil_rdata(s_rdata), .s_axil_rresp(s_rresp),
    .s_axil_rvalid(s_rvalid), .s_axil_rready(1'b1),
    .m_awid(awid), .m_awaddr(awaddr), .m_awlen(awlen), .m_awvalid(awvalid), .m_awready(1'b1),
    .m_wdata(wdata), .m_wstrb(wstrb), .m_wlast(wlast), .m_wvalid(wvalid), .m_wready(1'b1),
    .m_bid(2'd0), .m_bresp(2'd0), .m_bvalid(bvalid), .m_bready(bready),
    .m_arid(arid), .m_arlen(arlen), .m_arvalid(arvalid), .m_arready(!rvalid),
    .m_rid(rid), .m_rdata(64'd0), .m_rresp(2'd0), .m_rlast(rlast),
    .m_rvalid(rvalid), .m_rready(rready), .irq_o(irq),
    .obs_recovery_ack(recovery_ack), .obs_protocol_fault(protocol_fault)
  );

  wire isolate = dut.subsystem.iso_req_w;
  wire pool_pending = dut.subsystem.u_npu_wrapper.core.u_pool_pack.pend_q;
  wire [1:0] pool_live = dut.subsystem.u_npu_wrapper.core.u_pool_pack.live_q;
  // E_IDLE is the inactive encoding. Read physical state, not a ready proxy.
  wire [1:0] pool_fsm = dut.subsystem.u_npu_wrapper.core.u_pool_pack.state_q;
  assign rlast = rvalid && read_left == 0;

  always @(posedge clk) begin
    if (rstn) begin
      if (arvalid && !rvalid) begin
        rid <= arid;
        read_left <= arlen;
        rvalid <= 1;
      end else if (rvalid && rready) begin
        if (rlast) rvalid <= 0;
        else read_left <= read_left - 1'b1;
      end
      if (awvalid) begin
        if (aw_count != 0 || awid !== 0 || awaddr !== C_BASE || awlen !== 3)
          $fatal(1, "CHK_REC_ADD_AW");
        aw_count <= aw_count + 1;
      end
      if (wvalid) begin
        if (w_count >= 4 || wdata !== 0 || wstrb !== 8'hff ||
            wlast !== (w_count == 3))
          $fatal(1, "CHK_REC_ADD_W");
        w_count <= w_count + 1;
        if (wlast) saw_wlast <= 1;
      end
      if (saw_wlast && response_allowed && b_count == 0 && !bvalid)
        bvalid <= 1;
      if (bvalid && bready) begin
        if (!isolate) $fatal(1, "CHK_REC_ADD_B_BEFORE_ISOLATE");
        b_count <= b_count + 1;
        saw_isolated_b <= 1;
        bvalid <= 0;
      end
      if ({protocol_fault, irq} !== 2'b00) $fatal(1, "CHK_REC_ADD_UNEXPECTED_FAULT_OR_IRQ");

      // Capture pre-NBA state at recovery acknowledgement. As for P77, the
      // consequent samples at the next rising edge before any new update.
      if (recovery_ack) begin
        recovery_count <= recovery_count + 1;
        if (!isolate || !saw_isolated_b || b_count != 1)
          $fatal(1, "CHK_REC_ADD_RECOVERY_BEFORE_DRAIN");
        dirty_credit <= {pool_fsm != 0, pool_live != 0, pool_pending === 1'b1};
        $display("C3_RECOVERY_PRE pending=%0d live=%0d fsm=%0d", pool_pending, pool_live, pool_fsm);
      end
      recovery_sample <= recovery_ack;
      if (recovery_sample) begin
        $display("C3_RECOVERY_POST pending=%0d live=%0d fsm=%0d", pool_pending, pool_live, pool_fsm);
        if (pool_pending !== 0) begin
          clear_errors[0] <= 1;
          $display("C3_RECOVERY_ERROR CHK_REC_ADD_PENDING_CLEAR");
        end
        if (pool_live !== 0) begin
          clear_errors[1] <= 1;
          $display("C3_RECOVERY_ERROR CHK_REC_ADD_LIVE_CLEAR");
        end
        if (pool_fsm !== 0) begin
          clear_errors[2] <= 1;
          $display("C3_RECOVERY_ERROR CHK_REC_ADD_FSM_CLEAR");
        end
      end
    end
  end

  task automatic write_csr(input logic [15:0] addr, input logic [31:0] data);
    bit aw_seen, w_seen;
    @(negedge clk);
    s_awaddr = addr;
    s_wdata = data;
    s_awvalid = 1;
    s_wvalid = 1;
    do begin
      @(posedge clk);
      aw_seen = aw_seen || (s_awvalid && s_awready);
      w_seen = w_seen || (s_wvalid && s_wready);
      @(negedge clk);
      if (aw_seen) s_awvalid = 0;
      if (w_seen) s_wvalid = 0;
    end while (!aw_seen || !w_seen);
    do @(posedge clk); while (!s_bvalid);
    if (s_bresp !== 0) $fatal(1, "CHK_REC_ADD_CSR_WRITE addr=%h resp=%h", addr, s_bresp);
  endtask

  task automatic read_csr(input logic [15:0] addr, output logic [31:0] data);
    @(negedge clk);
    s_araddr = addr;
    s_arvalid = 1;
    do @(posedge clk); while (!s_arready);
    @(negedge clk);
    s_arvalid = 0;
    do @(posedge clk); while (!s_rvalid);
    if (s_rresp !== 0) $fatal(1, "CHK_REC_ADD_CSR_READ addr=%h resp=%h", addr, s_rresp);
    data = s_rdata;
  endtask

  initial begin
    logic [31:0] status;
    repeat (20) @(negedge clk);
    rstn = 1;
    repeat (20) @(negedge clk);
`ifdef C3_SINGLE_BANK
    if (dut.subsystem.u_npu_wrapper.core.ENABLE_PINGPONG !== 0) $fatal(1, "CHK_REC_ADD_BANK");
`else
    if (dut.subsystem.u_npu_wrapper.core.ENABLE_PINGPONG !== 1) $fatal(1, "CHK_REC_ADD_BANK");
`endif
    // PK-T-03: Hout=2, Wout=8, M=16, N=8, K=32 and zero Packed-A/B.
    // VGU-Q-06: zero bias and legal identity coefficients give zero INT8.
    write_csr(IRQ_EN, 3);
    for (int channel = 0; channel < 8; channel++) begin
      write_csr(COEFF_M + 16'(4*channel), 32'h40000000);
      write_csr(COEFF_S + 16'(4*channel), 31);
    end
    write_csr(PK_GEOM, 32'h0208);
    write_csr(EXT_CTRL, 32'h0160);
    write_csr(A_LO, A_BASE);
    write_csr(B_LO, B_BASE);
    write_csr(C_LO, C_BASE);
    write_csr(DIM_M, 16);
    write_csr(DIM_N, 8);
    write_csr(DIM_K, 32);
    write_csr(CONTROL, 1);
    wait (saw_wlast);
    write_csr(ISO_CTRL, 1);
    if (!isolate || b_count != 0) $fatal(1, "CHK_REC_ADD_B_NOT_PENDING");
    @(negedge clk);
    response_allowed = 1;
    do read_csr(ISO_STAT, status); while (!status[1]);
    if (status[2]) $fatal(1, "CHK_REC_ADD_UNREQUESTED_RECOVERY");
    write_csr(ISO_CTRL, 2);
    do read_csr(ISO_STAT, status); while (!status[2]);
    if (recovery_count != 1 || dirty_credit !== 3'b111 ||
        aw_count != 1 || w_count != 4 || b_count != 1)
      $fatal(1, "CHK_REC_ADD_WITNESS dirty=%b recovery=%0d", dirty_credit, recovery_count);
    write_csr(ISO_CTRL, 4);
    $display("C3_RECOVERY_RESULT %s dirty=%b clear_errors=%b aw=%0d w=%0d b=%0d recover=%0d",
             clear_errors == 0 ? "PASS" : "FAIL", dirty_credit, clear_errors,
             aw_count, w_count, b_count, recovery_count);
    $finish;
  end

  initial begin
    repeat (30000) @(posedge clk);
    $fatal(1, "CHK_REC_ADD_TIMEOUT");
  end
endmodule
