module csr_width_miter (
input wire clk_i,
input wire rst_ni,
input wire isolate_i,
input wire valid_i,
input wire write_i,
input wire [63:0] addr_i,
input wire [31:0] wdata_i,
input wire [3:0] wstrb_i,
input wire [6:0] dma_addr_bits_i,
input wire [191:0] ram_first_i,
input wire [191:0] ram_last_i,
input wire [2:0] ram_region_valid_i,
input wire stage_advance_i,
input wire job_done_i,
input wire job_error_i,
input wire fault_i,
input wire reset_ack_i,
input wire recovery_ack_i,
input wire [31:0] engine_error_i,
output wire ready_o,
output wire error_o,
output wire [31:0] rdata_o,
output wire start_o,
output wire soft_reset_o,
output wire idle_o,
output wire busy_o,
output wire quiesce_o,
output wire fault_hold_o,
output wire irq_o,
output wire [31:0] m_o,
output wire [31:0] n_o,
output wire [31:0] k_o,
output wire [31:0] job_id_o,
output wire [31:0] action_count_o,
output wire [31:0] action_index_o,
output wire [63:0] a_o,
output wire [63:0] b_o,
output wire [63:0] c_o,
output wire [31:0] monitor_status_o,
output wire [31:0] monitor_error_o,
output wire [31:0] monitor_pending_o,
output wire [31:0] monitor_mask_o,
output wire [31:0] monitor_reject_o,
output wire mismatch_o,
output wire math_mismatch_o
);
wire old_ready_o;
wire old_error_o;
wire [31:0] old_rdata_o;
wire old_start_o;
wire old_soft_reset_o;
wire old_idle_o;
wire old_busy_o;
wire old_quiesce_o;
wire old_fault_hold_o;
wire old_irq_o;
wire [31:0] old_m_o;
wire [31:0] old_n_o;
wire [31:0] old_k_o;
wire [31:0] old_job_id_o;
wire [31:0] old_action_count_o;
wire [31:0] old_action_index_o;
wire [63:0] old_a_o;
wire [63:0] old_b_o;
wire [63:0] old_c_o;
wire [31:0] old_monitor_status_o;
wire [31:0] old_monitor_error_o;
wire [31:0] old_monitor_pending_o;
wire [31:0] old_monitor_mask_o;
wire [31:0] old_monitor_reject_o;
npu_csr_before gold (.clk_i(clk_i),.rst_ni(rst_ni),.isolate_i(isolate_i),.valid_i(valid_i),.write_i(write_i),.addr_i(addr_i),.wdata_i(wdata_i),.wstrb_i(wstrb_i),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i),.stage_advance_i(stage_advance_i),.job_done_i(job_done_i),.job_error_i(job_error_i),.fault_i(fault_i),.reset_ack_i(reset_ack_i),.recovery_ack_i(recovery_ack_i),.engine_error_i(engine_error_i),.ready_o(old_ready_o),.error_o(old_error_o),.rdata_o(old_rdata_o),.start_o(old_start_o),.soft_reset_o(old_soft_reset_o),.idle_o(old_idle_o),.busy_o(old_busy_o),.quiesce_o(old_quiesce_o),.fault_hold_o(old_fault_hold_o),.irq_o(old_irq_o),.m_o(old_m_o),.n_o(old_n_o),.k_o(old_k_o),.job_id_o(old_job_id_o),.action_count_o(old_action_count_o),.action_index_o(old_action_index_o),.a_o(old_a_o),.b_o(old_b_o),.c_o(old_c_o),.monitor_status_o(old_monitor_status_o),.monitor_error_o(old_monitor_error_o),.monitor_pending_o(old_monitor_pending_o),.monitor_mask_o(old_monitor_mask_o),.monitor_reject_o(old_monitor_reject_o));
npu_csr narrow (.clk_i(clk_i),.rst_ni(rst_ni),.isolate_i(isolate_i),.valid_i(valid_i),.write_i(write_i),.addr_i(addr_i),.wdata_i(wdata_i),.wstrb_i(wstrb_i),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i),.stage_advance_i(stage_advance_i),.job_done_i(job_done_i),.job_error_i(job_error_i),.fault_i(fault_i),.reset_ack_i(reset_ack_i),.recovery_ack_i(recovery_ack_i),.engine_error_i(engine_error_i),.ready_o(ready_o),.error_o(error_o),.rdata_o(rdata_o),.start_o(start_o),.soft_reset_o(soft_reset_o),.idle_o(idle_o),.busy_o(busy_o),.quiesce_o(quiesce_o),.fault_hold_o(fault_hold_o),.irq_o(irq_o),.m_o(m_o),.n_o(n_o),.k_o(k_o),.job_id_o(job_id_o),.action_count_o(action_count_o),.action_index_o(action_index_o),.a_o(a_o),.b_o(b_o),.c_o(c_o),.monitor_status_o(monitor_status_o),.monitor_error_o(monitor_error_o),.monitor_pending_o(monitor_pending_o),.monitor_mask_o(monitor_mask_o),.monitor_reject_o(monitor_reject_o));
assign mismatch_o={old_ready_o,old_error_o,old_rdata_o,old_start_o,old_soft_reset_o,old_idle_o,old_busy_o,old_quiesce_o,old_fault_hold_o,old_irq_o,old_m_o,old_n_o,old_k_o,old_job_id_o,old_action_count_o,old_action_index_o,old_a_o,old_b_o,old_c_o,old_monitor_status_o,old_monitor_error_o,old_monitor_pending_o,old_monitor_mask_o,old_monitor_reject_o}!={ready_o,error_o,rdata_o,start_o,soft_reset_o,idle_o,busy_o,quiesce_o,fault_hold_o,irq_o,m_o,n_o,k_o,job_id_o,action_count_o,action_index_o,a_o,b_o,c_o,monitor_status_o,monitor_error_o,monitor_pending_o,monitor_mask_o,monitor_reject_o};
assign math_mismatch_o=(gold.tiles!=64'(narrow.tiles)) || (gold.chunks!=64'(narrow.chunks)) || (gold.alen!=64'(narrow.ab_bytes)) || (gold.blen!=64'(narrow.ab_bytes)) || (gold.clen!=64'(narrow.c_bytes)) || ((gold.tiles*(3*gold.chunks+2))!=64'(narrow.action_total));
CSR_exact_edge: assert property (@(posedge clk_i) disable iff(!rst_ni) !mismatch_o);
CSR_validation_function: assert property (@(posedge clk_i) disable iff(!rst_ni) gold.validation_error == narrow.validation_error);
endmodule
