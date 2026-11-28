// ZedBoard-optimized Isolation Guard:
// - 4-KiB page tag compare replaces 64-bit subtractor on addr_i.
// - Registered recover_req_o severs the MMIO address -> recovery_ack_o combinational cone.
module npu_isolation_guard #(parameter logic [63:0] BASE=64'h1000) (
 input logic clk_i,rst_ni,fault_i,protocol_fault_i,recovery_ack_i,
 input logic valid_i,write_i,input logic [63:0] addr_i,input logic [31:0] wdata_i,input logic [3:0] wstrb_i,
 output logic error_o,output logic [31:0] rdata_o,
 input logic ar_fire_i,rlast_fire_i,aw_fire_i,b_fire_i,
 input logic fabric_isolated_i,domain_reset_done_i,old_responses_blocked_i,
 output logic isolate_req_o,isolation_ack_o,recover_req_o,
 output logic [31:0] epoch_o,reads_o,writes_o
);
 logic fault_q,qualified_q,recovered_q;
 wire page_hit = (addr_i[63:12] == BASE[63:12]);
 wire [11:0] offset = addr_i[11:0];
 wire decoded = page_hit && (offset <= 12'd16) && (offset[1:0] == 2'b00);
 wire control_ok = (offset == 12'd0) && (wstrb_i == 4'hf) && (wdata_i==32'd1 || wdata_i==32'd2 || wdata_i==32'd4);
 wire safe = isolate_req_o && fabric_isolated_i && old_responses_blocked_i &&
             (domain_reset_done_i || (!fault_q && reads_o==0 && writes_o==0));
 assign error_o = valid_i && (!decoded || (write_i && (!control_ok ||
                  (wdata_i==32'd2 && (!isolation_ack_o || !safe)) ||
                  (wdata_i==32'd4 && !recovered_q))));
 always_comb begin
  rdata_o=0;
  if(page_hit) case(offset)
   12'd4:rdata_o={29'b0,recovered_q,isolation_ack_o,isolate_req_o};
   12'd8:rdata_o=epoch_o;12'd12:rdata_o=reads_o;12'd16:rdata_o=writes_o;
   default:rdata_o=0;
  endcase
 end
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) begin
   isolate_req_o<=0;isolation_ack_o<=0;recover_req_o<=0;
   qualified_q<=0;recovered_q<=0;epoch_o<=0;reads_o<=0;writes_o<=0;fault_q<=0;
  end else begin
   recover_req_o <= valid_i && write_i && !error_o && (offset==12'd0) && (wdata_i==32'd2) && isolation_ack_o;
   case({ar_fire_i,rlast_fire_i})
    2'b10:reads_o<=reads_o+1;
    2'b01:if(reads_o!=0) reads_o<=reads_o-1;else fault_q<=1;
    default:begin end
   endcase
   case({aw_fire_i,b_fire_i})
    2'b10:writes_o<=writes_o+1;
    2'b01:if(writes_o!=0) writes_o<=writes_o-1;else fault_q<=1;
    default:begin end
   endcase
   if(protocol_fault_i) fault_q<=1;
   if((fault_i || (valid_i && write_i && !error_o && wdata_i==32'd1)) && !isolate_req_o) begin
    isolate_req_o<=1;epoch_o<=epoch_o+1;recovered_q<=0;qualified_q<=0;isolation_ack_o<=0;
   end
   if(safe) begin
    qualified_q<=1;
    if(qualified_q) isolation_ack_o<=1;
   end else if(!isolation_ack_o) qualified_q<=0;
   if(recovery_ack_i && isolation_ack_o) begin recovered_q<=1;reads_o<=0;writes_o<=0;fault_q<=0;end
   if(valid_i && write_i && !error_o && wdata_i==32'd4 && recovered_q) begin
    isolate_req_o<=0;isolation_ack_o<=0;qualified_q<=0;recovered_q<=0;
   end
  end
 end
endmodule
