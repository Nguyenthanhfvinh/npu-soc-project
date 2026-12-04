module hp0_ready_formal #(
  parameter PIPE = 0,
  parameter TME = 0,
  parameter RESET_INITIAL = 0,
  parameter ABORT_ON_ISOLATE = 1
) (
  input wire clk, rstn, isolate, abort, recover,
  input wire arready, awready, wready, rvalid, bvalid,
  input wire [1:0] rresp, bresp,
  input wire cmd_valid, cmd_write,
  input wire [63:0] cmd_addr,
  input wire [9:0] cmd_bytes,
  input wire reg_valid, reg_write,
  input wire [7:0] reg_addr,
  input wire [31:0] reg_wdata
);
  wire arvalid, awvalid, wvalid, wlast, rready, bready;
  wire [7:0] arlen;
  wire arfire = arvalid && arready;
  wire rfire = rvalid && rready;
  wire bfire = bvalid && bready;
  reg [2:0] reads, writes, finals;
  reg [1:0] rd_ptr, wr_ptr;
  reg [7:0] lengths [0:3];
  reg [7:0] beat;
  wire rlast = beat == lengths[rd_ptr];
  wire retire = rfire && rlast;

  generate if (RESET_INITIAL) begin : gen_reset
    reg started = 0;
    always @(posedge clk) started <= 1;
    always @* assume (rstn == started);
  end endgenerate

  always @(posedge clk) begin
    if (!rstn) begin
      reads <= 0; writes <= 0; finals <= 0; beat <= 0;
      rd_ptr <= 0; wr_ptr <= 0;
    end else begin
      reads <= reads + arfire - retire;
      writes <= writes + (awvalid && awready) - bfire;
      finals <= finals + (wvalid && wready && wlast) - bfire;
      if (arfire) begin lengths[wr_ptr] <= arlen; wr_ptr <= wr_ptr + 1'b1; end
      if (rfire) begin
        beat <= rlast ? 0 : beat + 1'b1;
        if (rlast) rd_ptr <= rd_ptr + 1'b1;
      end
    end
  end

  always @* if (rstn) begin
    // Compliant ordered ID 0 peer, with an arbitrary delay before each response.
    // The fabric allows at most four same-channel transactions in its FIFOs.
    assume (!arready || reads < 4);
    assume (!awready || writes < 4);
    assume (!wready || finals < 4);
    assume (!rvalid || (reads != 0 && rresp != 1));
    assume (!bvalid || (writes != 0 && finals != 0 && bresp != 1));
    assert (!rvalid || rready);
    assert (!bvalid || bready);
  end

  generate if (TME) begin : gen_tme
    wire req;
    // Ownership granted to this path through the whole requested interval.
    npu_tensor_mover mover (
      .clk_i(clk), .rst_ni(rstn), .reg_valid_i(reg_valid), .reg_write_i(reg_write),
      .reg_addr_i(reg_addr), .reg_wdata_i(reg_wdata), .reg_wstrb_i(4'hf),
      .bus_req_o(req), .bus_gnt_i(req),
      .arlen_o(arlen), .arvalid_o(arvalid), .arready_i(arready),
      .rvalid_i(rvalid), .rlast_i(rlast), .rdata_i(64'd0), .rresp_i(rresp), .rid_i(2'd0),
      .rready_o(rready), .awvalid_o(awvalid), .awready_i(awready), .wlast_o(wlast),
      .wvalid_o(wvalid), .wready_i(wready), .bvalid_i(bvalid), .bresp_i(bresp),
      .bid_i(2'd0), .bready_o(bready)
    );
  end else begin : gen_dma
    wire clean;
    wire iso_ack = isolate && clean;
    reg was_isolated, released_ok;
    always @(posedge clk) begin
      if (!rstn) begin
        was_isolated <= 0;
        released_ok <= 0;
      end else begin
        was_isolated <= isolate;
        if (!isolate) released_ok <= 0;
        else if (iso_ack && recover) released_ok <= 1;
      end
    end
    // ISO_CONTROL RELEASE is legal only after a completed recovery.
    always @* if (rstn) assume (!was_isolated || isolate || released_ok);
    wire [63:0] iar, iaw, wd, rd;
    wire [7:0] irl, iwl, strobe;
    wire iav, iwav, iwv, iwlst, irr, ibr, iar_r, iaw_r, iw_r, irv, ibv, irlast;
    wire [1:0] irresp, irid, ibresp, ibid;
    wire read_c;
    reg c_valid;
    always @(posedge clk) c_valid <= rstn && read_c;

    npu_axi_dma dma (
      .clk_i(clk), .rst_ni(rstn), .abort_i(abort || (ABORT_ON_ISOLATE && isolate)),
      .isolation_ack_i(iso_ack), .recover_i(recover && iso_ack), .pipe_i(PIPE != 0),
      .cmd_valid_i(cmd_valid && !isolate), .cmd_write_i(cmd_write),
      .cmd_addr_i(cmd_addr), .cmd_bytes_i(cmd_bytes), .done_ready_i(1'b1),
      .c_re_o(read_c), .c_data_i(64'd0), .c_valid_i(c_valid),
      .araddr_o(iar), .awaddr_o(iaw), .arlen_o(irl), .awlen_o(iwl),
      .arvalid_o(iav), .awvalid_o(iwav), .wvalid_o(iwv), .wlast_o(iwlst),
      .rready_o(irr), .bready_o(ibr), .arready_i(iar_r), .awready_i(iaw_r),
      .wready_i(iw_r), .rvalid_i(irv), .bvalid_i(ibv), .rlast_i(irlast),
      .rdata_i(rd), .rresp_i(irresp), .rid_i(irid), .bresp_i(ibresp), .bid_i(ibid),
      .wdata_o(wd), .wstrb_o(strobe)
    );
    npu_axi_isolation gasket (
      .clk_i(clk), .rst_ni(rstn), .isolate_i(isolate), .isolation_ack_i(iso_ack),
      .recover_i(recover && iso_ack), .commit_idle_i(1'b1), .receiver_reset_i(iso_ack),
      .pipe_i(PIPE != 0), .u_araddr_i(iar), .u_awaddr_i(iaw), .u_arlen_i(irl), .u_awlen_i(iwl),
      .u_arvalid_i(iav), .u_awvalid_i(iwav), .u_wvalid_i(iwv), .u_wlast_i(iwlst),
      .u_rready_i(irr), .u_bready_i(ibr), .u_wdata_i(wd), .u_wstrb_i(strobe),
      .u_arready_o(iar_r), .u_awready_o(iaw_r), .u_wready_o(iw_r),
      .u_rvalid_o(irv), .u_bvalid_o(ibv), .u_rlast_o(irlast), .u_rdata_o(rd),
      .u_rresp_o(irresp), .u_rid_o(irid), .u_bresp_o(ibresp), .u_bid_o(ibid),
      .arlen_o(arlen), .arvalid_o(arvalid), .awvalid_o(awvalid), .wvalid_o(wvalid),
      .wlast_o(wlast), .rready_o(rready), .bready_o(bready),
      .arready_i(arready), .awready_i(awready), .wready_i(wready), .rvalid_i(rvalid),
      .bvalid_i(bvalid), .rlast_i(rlast), .rdata_i(64'd0), .rresp_i(rresp),
      .bresp_i(bresp), .rid_i(2'd0), .bid_i(2'd0), .clean_o(clean)
    );
  end endgenerate
endmodule
