// npu_mig_retire_bridge: status qualification between a Xilinx DDR4 MIG (UI clock domain:
// init_calib_complete, app_rdy, app_wdf_rdy) and the npu write path (clk_i domain).
//
// Scope and limits:
//  * Every MIG status bit has its own 2-FF synchronizer; bits are combined only after
//    synchronization (no logic in front of a synchronizer).
//  * inflight_writes_o counts NPU AW handshakes minus B handshakes at the MIG AXI boundary.
//    A B response from the MIG AXI shim means the write was accepted by the controller, NOT
//    that it has retired to the DRAM array. ddr_idle_qualified_o is therefore a boundary-idle
//    indication only; it must not be used as a physical isolation ACK. Physical ACK stays tied
//    off until the memory controller exposes a real retirement/commit signal.
//  * Counter overflow (more than MAX_INFLIGHT_BURSTS outstanding) or underflow (B without a
//    matching AW) sets the sticky fault_o and blocks ddr_idle_qualified_o until reset; a
//    saturating counter would otherwise reach zero early and report a false idle.
module npu_mig_retire_bridge #(
 parameter integer MAX_INFLIGHT_BURSTS = 16
) (
 // SoC / NPU clock domain (clk_i)
 input  wire        clk_i,
 input  wire        rst_ni,
 input  wire        npu_aw_fire_i,
 input  wire        npu_b_fire_i,
 input  wire        fence_idle_i,
 input  wire        fence_commit_valid_i,
 // MIG status signals (asynchronous to clk_i)
 input  wire        mig_init_calib_complete_i,
 input  wire        mig_app_rdy_i,
 input  wire        mig_app_wdf_rdy_i,
 // Qualified outputs (clk_i domain)
 output wire        mig_calibrated_sync_o,
 output wire        ddr_commit_ready_o,
 output wire        ddr_idle_qualified_o,
 output logic [5:0] inflight_writes_o,
 output logic       fault_o
);
 initial begin
  if (MAX_INFLIGHT_BURSTS < 1 || MAX_INFLIGHT_BURSTS > 63)
   $fatal(1, "npu_mig_retire_bridge: MAX_INFLIGHT_BURSTS must be in 1..63");
 end

 (* async_reg = "true" *) logic [1:0] calib_sync_q;
 (* async_reg = "true" *) logic [1:0] app_rdy_sync_q;
 (* async_reg = "true" *) logic [1:0] wdf_rdy_sync_q;

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   calib_sync_q      <= 2'b00;
   app_rdy_sync_q    <= 2'b00;
   wdf_rdy_sync_q    <= 2'b00;
   inflight_writes_o <= 6'd0;
   fault_o           <= 1'b0;
  end else begin
   calib_sync_q   <= {calib_sync_q[0],   mig_init_calib_complete_i};
   app_rdy_sync_q <= {app_rdy_sync_q[0], mig_app_rdy_i};
   wdf_rdy_sync_q <= {wdf_rdy_sync_q[0], mig_app_wdf_rdy_i};
   case ({npu_aw_fire_i, npu_b_fire_i})
    2'b10: begin
     if (inflight_writes_o < 6'(MAX_INFLIGHT_BURSTS)) inflight_writes_o <= inflight_writes_o + 6'd1;
     else fault_o <= 1'b1;
    end
    2'b01: begin
     if (inflight_writes_o != 6'd0) inflight_writes_o <= inflight_writes_o - 6'd1;
     else fault_o <= 1'b1;
    end
    default: ;
   endcase
  end
 end

 assign mig_calibrated_sync_o = calib_sync_q[1];
 assign ddr_commit_ready_o    = calib_sync_q[1] && app_rdy_sync_q[1] && wdf_rdy_sync_q[1];
 assign ddr_idle_qualified_o  = calib_sync_q[1] && !fault_o && fence_idle_i && !fence_commit_valid_i &&
                                (inflight_writes_o == 6'd0);
endmodule
