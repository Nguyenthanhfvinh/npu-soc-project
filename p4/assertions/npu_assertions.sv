// Runtime safety assertions. No finite liveness bound is assumed for an unready target.
// Only whole-platform reset disables checks; soft reset is explicitly exercised.
module npu_assertions (
 input logic clk_i,rst_ni,stage_valid_i,stage_ready_i,owner_i,input logic [157:0] payload_i,
 input logic completion_i,abort_i,isolation_ack_i,recover_i,recovery_ack_i,isolate_req_i,
 input logic arvalid_i,arready_i,input logic [78:0] ar_payload_i,
 input logic awvalid_i,awready_i,input logic [78:0] aw_payload_i,
 input logic wvalid_i,wready_i,input logic [72:0] w_payload_i,
 input logic dma_done_i,dma_ok_i,dma_quiesced_i,protocol_fault_i,
 input logic job_start_i,job_done_i,final_b_i,compute_active_i,ce_i,input logic [2047:0] acc_i,
 input logic comp_start_i,a_valid_i,b_valid_i,col_start_i,input logic [31:0] chunks_done_i,chunks_i,
 input logic store_start_i,c_valid_i,input logic [5:0] col_words_i,
 input logic fault_hold_i,input logic [287:0] snapshot_i,input logic [31:0] count_i,index_i,
 input logic irq_i,input logic [31:0] pending_irq_i,irq_mask_i,
 input logic status_read_i,input logic [31:0] status_word_i,mmio_rdata_i,input logic reset_ack_i,
 input logic fabric_isolated_i,old_responses_blocked_i,domain_reset_done_i
);
 logic final_b_seen;
 always_ff @(posedge clk_i or negedge rst_ni) begin
  if(!rst_ni) final_b_seen<=0;
  else begin if(job_start_i || recovery_ack_i) final_b_seen<=0;if(final_b_i) final_b_seen<=1;end
 end
 SVA_01_offer: assert property (@(posedge clk_i) disable iff(!rst_ni)
  stage_valid_i && !stage_ready_i |=> isolation_ack_i || (stage_valid_i && $stable(payload_i)));
 SVA_02_owner: assert property (@(posedge clk_i) disable iff(!rst_ni) completion_i |-> owner_i);
 SVA_02_accept: assert property (@(posedge clk_i) disable iff(!rst_ni)
  stage_valid_i && stage_ready_i |=> owner_i || recovery_ack_i);
 SVA_02_no_same_edge: assert property (@(posedge clk_i) disable iff(!rst_ni)
  !(stage_valid_i && stage_ready_i && completion_i));
 SVA_03_abort: assert property (@(posedge clk_i) disable iff(!rst_ni)
  abort_i && completion_i |=> !stage_valid_i);
 SVA_04_ar: assert property (@(posedge clk_i) disable iff(!rst_ni)
  arvalid_i && !arready_i |=> isolation_ack_i || (arvalid_i && $stable(ar_payload_i)));
 SVA_04_aw: assert property (@(posedge clk_i) disable iff(!rst_ni)
  awvalid_i && !awready_i |=> isolation_ack_i || (awvalid_i && $stable(aw_payload_i)));
 SVA_04_w: assert property (@(posedge clk_i) disable iff(!rst_ni)
  wvalid_i && !wready_i |=> isolation_ack_i || (wvalid_i && $stable(w_payload_i)));
 SVA_04_geometry: assert property (@(posedge clk_i) disable iff(!rst_ni)
  arvalid_i |-> ar_payload_i[78:15]%8==0 && ar_payload_i[14:7]<16 &&
   32'(ar_payload_i[26:15])+8*(32'(ar_payload_i[14:7])+1)<=4096);
 SVA_04_write_geometry: assert property (@(posedge clk_i) disable iff(!rst_ni)
  awvalid_i |-> aw_payload_i[78:15]%8==0 && aw_payload_i[14:7]<16 &&
   32'(aw_payload_i[26:15])+8*(32'(aw_payload_i[14:7])+1)<=4096);
 SVA_05_trusted_completion: assert property (@(posedge clk_i) disable iff(!rst_ni)
  dma_done_i && dma_ok_i |-> dma_quiesced_i && !protocol_fault_i);
 SVA_06_last_b: assert property (@(posedge clk_i) disable iff(!rst_ni)
  job_done_i |-> final_b_seen && index_i+1==count_i);
 SVA_07_ce: assert property (@(posedge clk_i) disable iff(!rst_ni)
  compute_active_i && !ce_i && !recovery_ack_i |=> recovery_ack_i || $stable(acc_i));
 SVA_08_operands: assert property (@(posedge clk_i) disable iff(!rst_ni)
  comp_start_i |-> a_valid_i && b_valid_i);
 SVA_08_all_chunks: assert property (@(posedge clk_i) disable iff(!rst_ni)
  col_start_i |-> chunks_done_i==chunks_i);
 SVA_08_all_words: assert property (@(posedge clk_i) disable iff(!rst_ni)
  store_start_i |-> c_valid_i && col_words_i==32);
 SVA_09_preedge: assert property (@(posedge clk_i) disable iff(!rst_ni)
  status_read_i |-> mmio_rdata_i==status_word_i);
 SVA_09_set_dominant: assert property (@(posedge clk_i) disable iff(!rst_ni)
  job_done_i && !reset_ack_i && !recovery_ack_i |=> pending_irq_i[0]);
 SVA_09_mask: assert property (@(posedge clk_i) disable iff(!rst_ni)
  irq_i==(|(pending_irq_i & irq_mask_i)));
 SVA_10_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
  fault_hold_i && !recovery_ack_i |=> fault_hold_i);
 SVA_11_cap: assert property (@(posedge clk_i) disable iff(!rst_ni) count_i<=65536 && index_i<=count_i);
 SVA_11_snapshot: assert property (@(posedge clk_i) disable iff(!rst_ni)
  owner_i && $past(owner_i) && !recovery_ack_i |-> $stable(snapshot_i));
 SVA_12_authority: assert property (@(posedge clk_i) disable iff(!rst_ni)
  recovery_ack_i |-> isolation_ack_i && isolate_req_i && fabric_isolated_i && old_responses_blocked_i);
 SVA_12_clamp: assert property (@(posedge clk_i) disable iff(!rst_ni)
  isolation_ack_i |-> !(arvalid_i || awvalid_i || wvalid_i));
 // Reachability covers do not turn environmental assumptions into guarantees.
 cover property (@(posedge clk_i) rst_ni && stage_valid_i && !stage_ready_i);
 cover property (@(posedge clk_i) rst_ni && fault_hold_i && isolation_ack_i && recover_i);
 cover property (@(posedge clk_i) rst_ni && compute_active_i && !ce_i);
 cover property (@(posedge clk_i) rst_ni && job_done_i);
endmodule
