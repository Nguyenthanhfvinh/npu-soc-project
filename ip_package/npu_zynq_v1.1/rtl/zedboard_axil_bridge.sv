// Registered AXI4-Lite 32-bit slave to standard PULP regbus master bridge.
// Holds req_valid_o until req_ready_i=1, then captures req_rdata_i / req_error_i into AXI response FFs.
module zedboard_axil_bridge #(
 parameter logic [63:0] BASE_ADDR = 64'h0301_0000
) (
 input  logic        clk_i,
 input  logic        rst_ni,
 // AXI4-Lite Slave Write Address
 input  logic [15:0] s_axil_awaddr_i,
 input  logic        s_axil_awvalid_i,
 output logic        s_axil_awready_o,
 // AXI4-Lite Slave Write Data
 input  logic [31:0] s_axil_wdata_i,
 input  logic [3:0]  s_axil_wstrb_i,
 input  logic        s_axil_wvalid_i,
 output logic        s_axil_wready_o,
 // AXI4-Lite Slave Write Response
 output logic [1:0]  s_axil_bresp_o,
 output logic        s_axil_bvalid_o,
 input  logic        s_axil_bready_i,
 // AXI4-Lite Slave Read Address
 input  logic [15:0] s_axil_araddr_i,
 input  logic        s_axil_arvalid_i,
 output logic        s_axil_arready_o,
 // AXI4-Lite Slave Read Data
 output logic [31:0] s_axil_rdata_o,
 output logic [1:0]  s_axil_rresp_o,
 output logic        s_axil_rvalid_o,
 input  logic        s_axil_rready_i,
 // Standard PULP regbus master interface
 output logic        csr_valid_o,
 output logic        csr_write_o,
 output logic [63:0] csr_addr_o,
 output logic [31:0] csr_wdata_o,
 output logic [3:0]  csr_wstrb_o,
 input  logic        csr_ready_i,
 input  logic        csr_error_i,
 input  logic [31:0] csr_rdata_i
);
 localparam logic [1:0] ST_IDLE = 2'd0, ST_REQ = 2'd1, ST_RESP = 2'd2;
 logic [1:0]  state_q;
 logic        is_wr_q, aw_have_q, w_have_q;
 logic [15:0] addr_q;

 assign s_axil_awready_o = (state_q == ST_IDLE) && !aw_have_q;
 assign s_axil_wready_o  = (state_q == ST_IDLE) && !w_have_q;
 assign s_axil_arready_o = (state_q == ST_IDLE) && !aw_have_q && !w_have_q && !s_axil_awvalid_i && !s_axil_wvalid_i;

 assign csr_valid_o = (state_q == ST_REQ);
 assign csr_write_o = is_wr_q;
 assign csr_addr_o  = {BASE_ADDR[63:16], addr_q};

 always_ff @(posedge clk_i or negedge rst_ni) begin
  if (!rst_ni) begin
   state_q         <= ST_IDLE;
   is_wr_q         <= 1'b0;
   aw_have_q       <= 1'b0;
   w_have_q        <= 1'b0;
   addr_q          <= 16'd0;
   csr_wdata_o     <= 32'd0;
   csr_wstrb_o     <= 4'd0;
   s_axil_bvalid_o <= 1'b0;
   s_axil_bresp_o  <= 2'b00;
   s_axil_rvalid_o <= 1'b0;
   s_axil_rdata_o  <= 32'd0;
   s_axil_rresp_o  <= 2'b00;
  end else begin
   case (state_q)
    ST_IDLE: begin
     logic aw_now, w_now;
     aw_now = aw_have_q || (s_axil_awvalid_i && s_axil_awready_o);
     w_now  = w_have_q  || (s_axil_wvalid_i  && s_axil_wready_o);
     if (s_axil_awvalid_i && s_axil_awready_o) begin
      addr_q    <= s_axil_awaddr_i;
      aw_have_q <= 1'b1;
     end
     if (s_axil_wvalid_i && s_axil_wready_o) begin
      csr_wdata_o <= s_axil_wdata_i;
      csr_wstrb_o <= s_axil_wstrb_i;
      w_have_q    <= 1'b1;
     end
     if (aw_now && w_now) begin
      aw_have_q <= 1'b0;
      w_have_q  <= 1'b0;
      is_wr_q   <= 1'b1;
      state_q   <= ST_REQ;
     end else if (s_axil_arvalid_i && s_axil_arready_o) begin
      addr_q      <= s_axil_araddr_i;
      csr_wstrb_o <= 4'hf;
      is_wr_q     <= 1'b0;
      state_q     <= ST_REQ;
     end
    end

    ST_REQ: begin
     if (csr_ready_i) begin
      if (is_wr_q) begin
       s_axil_bvalid_o <= 1'b1;
       s_axil_bresp_o  <= csr_error_i ? 2'b10 : 2'b00;
      end else begin
       s_axil_rvalid_o <= 1'b1;
       s_axil_rdata_o  <= csr_rdata_i;
       s_axil_rresp_o  <= csr_error_i ? 2'b10 : 2'b00;
      end
      state_q <= ST_RESP;
     end
    end

    default: begin // ST_RESP
     if (is_wr_q && s_axil_bvalid_o && s_axil_bready_i) begin
      s_axil_bvalid_o <= 1'b0;
      state_q         <= ST_IDLE;
     end else if (!is_wr_q && s_axil_rvalid_o && s_axil_rready_i) begin
      s_axil_rvalid_o <= 1'b0;
      state_q         <= ST_IDLE;
     end
    end
   endcase
  end
 end
endmodule
