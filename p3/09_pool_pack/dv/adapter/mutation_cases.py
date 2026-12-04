"""Generate each targeted Part 2 mutant from a clean pinned source set."""
import re

POOL="npu_pool_pack.sv"
TOP="npu_top.sv"
DMA="npu_axi_dma.sv"
CSR="npu_csr.sv"
EXT="m_zed_ctrl_csr.sv"
WRAP="zedboard_npu_subsys.sv"
POST="m_cnn_postproc.sv"
CTRL="npu_controller.sv"

# Each scored variant makes one independent architectural change. Named
# diagnostics must detect the injected fault and match as complete tokens.
CASES={
 "M01": (("PK-O-02","PK-T-02"), ("CHK_C_DATA","CHK_BUF_DATA"),
         [(POOL, "$signed(a[8*i+:8]) > $signed(b[8*i+:8])", "a[8*i+:8] > b[8*i+:8]")]),
 "M02": (("PK-B-02","PK-T-03"), ("P_SLOT_NO_OVERWRITE","CHK_PEAK_SLOTS_2_NOT_OBSERVED","CHK_BUF_ADDR","CHK_C_DATA"),
         [(POOL,"{oh_q[1],word_addr_w}","{1'b0,word_addr_w}")]),
 "M03": (("PK-B-04","PK-F-02"), ("P_EMIT_LAST_NT","CHK_EMIT_TILE","CHK_EMIT_COUNT","CHK_C_WRITE_ONCE"),
         [(POOL,"complete_q<=oh_q[0] && row_end_w && last_nt_w;", "complete_q<=oh_q[0] && row_end_w;")]),
 "M04": (("PK-L-01","PK-F-01","PK-S-03"),("P_AW_PK_CONTIGUOUS","CHK_CMD_ADDR","CHK_GUARD"),
         [(POOL,"assign dma_cmd_addr_o   = addr_q;","assign dma_cmd_addr_o   = addr_q + 64'd8;")]),
 "M05": (("PK-R-02","PK-R-01"),("P_POOL_CLEAR","CHK_C_DATA","P_SLOT_NO_OVERWRITE","P_HOLD_EMPTY_END","CHK_BUF_EXTRA","CHK_CMD_ADDR"),
         [(POOL,"end else if(clear_w) begin\n   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;hold_q<=0;hmax_q<=0;wr_data_q<=0;\n   s1_q<=0;s2_q<=0;s3_q<=0;odd_q<=0;complete_q<=0;pair_addr_q<=0;pend_q<=0;pend_slot_q<=0;live_q<=0;",
                "end else if(clear_w) begin\n   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;hmax_q<=0;wr_data_q<=0;\n   s1_q<=0;s2_q<=0;s3_q<=0;odd_q<=0;complete_q<=0;pair_addr_q<=0;")]),
 "M06": (("PK-F-03",), ("P_DONE_AFTER_B","CHK_FINAL_B_CAUSAL","CHK_WR_B_BALANCE"),
         [(DMA," input logic pipe_i,", " input logic pipe_i, mut_final_c_i,"),
          (TOP," npu_axi_dma dma (", """ wire last_pk_cmd = pk_write_c_sel && mon_last_tile_o &&
     pk_dma_cmd_addr == c + ((64'(m) * 64'(n)) >> 2);
 npu_axi_dma dma (
  .mut_final_c_i(last_pk_cmd),"""),
          (DMA,"end else if(bvalid_i && bready_o) begin\n     if(bid_i!=0)",
               "end else if((bvalid_i && bready_o) || (mut_final_c_i && aw_sent_q && w_count_q==beats_q && left_q<=({2'b0,beats_q,3'b0}))) begin\n     if(bvalid_i && bid_i!=0)")]),
 "M07": (("PK-T-02","PK-B-01"), ("CHK_C_DATA","CHK_BUF_DATA"),
         [(POOL,"hmax_q<=max8(hold_q,row_data_i);","hmax_q<=oh_q[0] ? max8(hold_q,row_data_i) : row_data_i;")]),
 "M08": (("PK-O-01","PK-T-01"), ("CHK_COL_DATA","CHK_C_DATA"),
         [(POST,"9'(reg_s3_q) + 9'(reg_s3_rbit)", "9'(reg_s3_q)")]),
 "M09": (("PK-T-01",), ("CHK_COL_DATA","CHK_COL_COORD","CHK_C_DATA"),
         [(POST,": i_vgu_bias[w_ch]);",": i_vgu_bias[5'(w_ch+1)]);")]),
 "M10": (("PK-B-02","PK-T-03"), ("CHK_C_DATA","CHK_BUF_ADDR"),
         [(POOL,"wire [1:0] oh_next_w = oh_q + {1'b0,row_end_w};",
                "wire [1:0] oh_next_w = oh_q + {1'b0,(row_end_w && row_i==3'd7)};")]),
 "M11": (("PK-B-03",), ("P_HOLD_EMPTY_END","CHK_BUF_EXTRA","CHK_C_DATA","CHK_BUF_ADDR","CHK_BUF_DATA"),
         [(POOL,"word_w && ({1'b0,row_i} < rows_i)","word_w")]),
 "M12": (("PK-B-02","PK-T-03"), ("CHK_BUF_ADDR","CHK_EMIT_RD_SEQ","CHK_C_DATA"),
         [(POOL,"{oh_q[1],word_addr_w}", "{oh_q[1],1'b0,word_addr_w[6:0]}")]),
 "M13": (("PK-F-01",), ("P_CMD_MAX512","CHK_CMD_BYTES","CHK_CMD_SIZE","CHK_AW_CMD_BOUNDARY","P_AW_4K"),
         [(POOL,"(left_q >= 9'd64) ? 7'd64","(left_q >= 9'd65) ? 7'd65")]),
 "M14": (("PK-F-01","PK-L-01"), ("P_W_FULL_STRB","CHK_C_BYTES","CHK_C_DATA"),
         [(DMA,"assign wstrb_o=8'hff;","assign wstrb_o=wlast_o ? 8'h7f : 8'hff;")]),
 "M15": (("PK-F-02",), ("P_ACTION_MONOTONIC","CHK_ACTIONS","CHK_ACTION_COUNT","CHK_ACTION_SEQ"),
         [(CTRL,"assign stage_advance_o = fg_advance || bg_advance_o;",
                "assign stage_advance_o = (fg_advance && !(kind_o==3'd4 && last_tile_o)) || bg_advance_o;")]),
 "M16": (("PK-F-03",), ("CHK_BRESP_ERR_STATUS","CHK_BRESP_ERR_IRQ"),
         [(DMA,"done_ok_o<=bresp_i==0;done_quiesced_o<=1;", "done_ok_o<=1'b1;done_quiesced_o<=1;")]),
 "M17": (("PK-V-02",), ("CHK_DONE_STATUS",),
         [(CSR,"pk_en_o  ? {8'd0, pk_c_last_q}","pk_en_o  ? {2'b00, c_tiles_m1_v1_w, 6'h3f}")]),
 "M18": (("PK-V-01","PK-V-02"), ("CHK_PK_REASON",),
         [(CSR,"else if(pk_bad_mode_q)                        pk_reason_w = 3'd1;\n  else if(pk_bad_op_q)                          pk_reason_w = 3'd2;",
              "else if(pk_bad_op_q)                          pk_reason_w = 3'd2;\n  else if(pk_bad_mode_q)                        pk_reason_w = 3'd1;")]),
 "M19": (("PK-T-04","PK-V-01"), ("CHK_REJECT_STATUS","CHK_ERROR_CODE","CHK_PK_REASON"),
         [(CSR," || pk_wout_o < 8'd8","")]),
 "M20": (("PK-I-01","PK-S-01"), ("P_CSR_READBACK","CHK_CSR_PARTIAL_PK_GEOM","CHK_CSR_PARTIAL_PK_GEOM_NOEFF"),
         [(EXT,"(PARA_WRITE_STROBE_MODE == 32'd1) & ~(&w_issue_wstrb)",
               "(PARA_WRITE_STROBE_MODE == 32'd1) & (w_issue_addr != 12'h700) & ~(&w_issue_wstrb)")]),
 "M21": (("PK-I-02",), ("CHK_BUSY_START_REJECT",),
         [(CSR,"reject_d=reject_q|32'd1;", "reject_d=reject_q;")]),
 "M22": (("PK-L-03","PK-S-01"), ("CHK_C_DATA","CHK_C_BYTES","CHK_DIFF_C","CHK_DONE_STATUS"),
         [(CSR,"(wg_en_i || pk_en_i) ? VAL_WG1","(wg_en_i || pk_en_i || pk_op_i!=0) ? VAL_WG1"),
          (CSR,"pk_en_o<=pk_en_i;","pk_en_o<=pk_en_i || pk_op_i!=0;")]),
 "M23": (("PK-L-02","PK-L-01","PK-S-02"), ("CHK_C_DATA","CHK_EMIT_RD_DATA","CHK_BUF_ADDR"),
         [(POOL,".raddr_i(s1_q ? pair_addr_q : {pend_slot_q,rd_q})",
                ".raddr_i(s1_q ? pair_addr_q : {pend_slot_q,8'((32'(rd_q) % 32'(wp_i))*32'(nt_i) + (32'(rd_q) / 32'(wp_i)))})")]),
 "M24": (("PK-P-01","PK-L-01"), ("CHK_C_BYTES","CHK_C_WRITE_ONCE","CHK_CMD_COUNT"),
         [(POOL,"logic        ok_q,quiesced_q;", "logic        ok_q,quiesced_q;\n logic repeated_q;"),
          (POOL,"ok_q<=1'b1;quiesced_q<=1'b1;rd_q<=8'd0;left_q<=row_words_i;", "ok_q<=1'b1;quiesced_q<=1'b1;rd_q<=8'd0;left_q<=row_words_i;repeated_q<=0;"),
          (POOL,"if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;end",
                """if(emit_last_w && !repeated_q && dma_done_ok_i && !abort_i) begin
      addr_q<=addr_q - (64'(row_words_i) << 3);left_q<=row_words_i;rd_q<=0;
      state_q<=E_CMD;repeated_q<=1;
     end else if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;end""")]),
 "M25": (("PK-F-02",), ("CHK_DIRECT_OVERLAP_MISSING",),
         [(TOP,"parameter bit ENABLE_PINGPONG=1'b1", "parameter bit ENABLE_PINGPONG=1'b0")]),
 "M26": (("PK-R-01",), ("CHK_ABORT_NEW_EMISSION",),
         [(POOL,"(state_q==E_CMD) && !abort_i","(state_q==E_CMD)"),
          (POOL,"end else if(abort_i) state_q<=E_DONE;","end"),
          (POOL," || abort_i || emit_last_w"," || emit_last_w")]),
 "M27": (("PK-I-02",), ("CHK_PK_STS_CLEAR_ON_START",),
         [(CSR,"    pk_sts_reason_o<=3'd0;\n    pk_reason_q<=3'd0;",
               "    pk_reason_q<=3'd0;")]),
}

# Allow DUT assertions to report without aborting a scratch mutant before an
# independent C3 diagnostic. Leave DV assertions untouched.
DEFAULT_ASSERT=re.compile(
    r'(\b([A-Za-z_]\w*):\s*assert\s+property\s*\(.*?\))\s*;', re.S)
def soften(text):
    return DEFAULT_ASSERT.sub(lambda m: m[1] + f' else $warning("DUT_ASSERT {m[2]}");', text)

def apply(sources, key, cases=None):
    modified=dict(sources)
    for filename,old,new in (CASES if cases is None else cases)[key][2]:
        text=modified[filename]
        if text.count(old)!=1:
            raise ValueError(f'{key} {filename}: expected one match for {old!r}, got {text.count(old)}')
        modified[filename]=text.replace(old,new,1)
    return modified

# Split independent alternatives. Keep duplicate compound fault probes out of
# the scoring denominator, and keep equivalence candidates until approved.
POOL_CLEAR_PORT = ".sync_clear_i(recovery_ack_o || reset_ack),.abort_i(abort_req),\n  .pk_en_i(csr_pk_en)"
BUSY_LOCK = "((status_w == 32'd1) || (status_w == 32'd9))"
REASON = ("CHK_PK_REASON", "CHK_REJECT_STATUS", "CHK_ERROR_CODE")
POOL_DATA = ("CHK_C_DATA", "CHK_BUF_DATA")
ACTIONS = ("CHK_ACTION_SEQ", "CHK_ACTION_COUNT", "P_ACTION_MONOTONIC")
COL_DATA = ("CHK_COL_DATA", "CHK_C_DATA")
CSR_EVIDENCE = ("P_CSR_READBACK", "CHK_STAGE_READBACK_PK_GEOM", "CHK_C_DATA", "CHK_BUSY_START_REJECT")
B_ERROR = ("CHK_BRESP_ERR_STATUS", "CHK_BRESP_ERR_IRQ")

def add(case, requirements, names, *edits):
    if case in CASES:
        raise ValueError(f"duplicate mutation {case}")
    CASES[case] = (tuple(requirements.split()), tuple(names), edits)

def one(case, requirements, names, path, before, after):
    add(case, requirements, names, (path, before, after))

# M01 tests the shared comparator, with separate horizontal and vertical sites.
CASES.pop("M01")
unsigned = """
 function automatic logic [63:0] maxu8(input logic [63:0] a,input logic [63:0] b);
  for(int i=0;i<8;i++) maxu8[8*i+:8] = (a[8*i+:8] > b[8*i+:8]) ? a[8*i+:8] : b[8*i+:8];
 endfunction
"""
for tag, expression in (("h", "max8(hold_q,row_data_i)"), ("v", "max8(ram_rdata,hmax_q)")):
    add("M01_" + tag, "PK-O-02 PK-T-02", POOL_DATA,
        (POOL, " // ------------------------------------------------------------------ pool pipeline",
         unsigned + " // ------------------------------------------------------------------ pool pipeline"),
        (POOL, expression, expression.replace("max8", "maxu8")))

for case, expression, named in (
        ("M05a", "recovery_ack_o", ("P_POOL_RESET_CLEAR",)),
        ("M05b", "reset_ack", ("P_POOL_RECOVERY_CLEAR",)),
        ("M05c", "1'b0", ("P_POOL_RESET_CLEAR", "P_POOL_RECOVERY_CLEAR"))):
    one(case, "PK-R-02 PK-R-01", named, TOP, POOL_CLEAR_PORT,
        POOL_CLEAR_PORT.replace("recovery_ack_o || reset_ack", expression))
one("M05d", "PK-R-02", ("P_POOL_START_CLEAR",), POOL,
    "wire clear_w = sync_clear_i || job_start_i;", "wire clear_w = sync_clear_i;")
add("M05e", "PK-R-02 PK-R-01", ("P_POOL_RESET_CLEAR",),
    (TOP, " npu_pool_pack #", """logic mutant_reset_q;
 always_ff @(posedge clk_i or negedge rst_ni)
  if (!rst_ni) mutant_reset_q<=0; else mutant_reset_q<=reset_ack;
 npu_pool_pack #"""),
    (TOP, POOL_CLEAR_PORT, POOL_CLEAR_PORT.replace("|| reset_ack", "|| mutant_reset_q")))
one("M05f", "PK-R-02", ("CHK_RESET_CAPTURED_GEOMETRY", "CHK_RECOVERY_CAPTURED_GEOMETRY"), CSR,
    "    pk_en_o<=1'b0;pk_wout_o<=8'd0;pk_hout_q<=8'd0;pk_op_q<=2'd0;pk_row_words_o<=9'd0;", "")
one("M05g", "PK-R-02", ("P_POOL_RESET_CLEAR", "P_POOL_RECOVERY_CLEAR"), POOL,
    "state_q<=E_IDLE;addr_q<=c_base_i;",
    "state_q<=sync_clear_i ? E_WAIT : E_IDLE;addr_q<=c_base_i;")
one("M05_state", "PK-R-02", ("P_POOL_RESET_CLEAR", "P_POOL_START_CLEAR"), POOL,
    "state_q<=E_IDLE;addr_q<=c_base_i;", "addr_q<=c_base_i;")
one("M05_pipe", "PK-R-02", ("P_POOL_RESET_CLEAR",), POOL,
    "s1_q<=0;s2_q<=0;s3_q<=0;odd_q<=0;complete_q<=0;pair_addr_q<=0;pend_q<=0;pend_slot_q<=0;live_q<=0;\n   state_q<=E_IDLE;addr_q<=c_base_i;",
    "odd_q<=0;complete_q<=0;pair_addr_q<=0;pend_q<=0;pend_slot_q<=0;live_q<=0;\n   state_q<=E_IDLE;addr_q<=c_base_i;")
one("M05_hold", "PK-R-02", ("P_POOL_START_CLEAR", "P_POOL_RESET_CLEAR"), POOL,
    "end else if(clear_w) begin\n   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;hold_q<=0;",
    "end else if(clear_w) begin\n   ow_q<=0;oh_q<=0;org_ow_q<=0;org_oh_q<=0;")

CASES.pop("M07")
for row in range(2):
    for col in range(2):
        alternate = ("row_data_i", "hold_q")[col]
        one(f"M07_{row}{col}", "PK-T-02 PK-B-01", POOL_DATA, POOL,
            "hmax_q<=max8(hold_q,row_data_i);",
            f"hmax_q<=oh_q[0] == 1'd{row} ? {alternate} : max8(hold_q,row_data_i);")

one("M08_trunc_acc", "PK-O-01 PK-T-01", COL_DATA, POST,
    "assign w_acc = i_data[32*gen_idx+:32];", "assign w_acc = {{24{i_data[32*gen_idx+7]}},i_data[32*gen_idx+:8]};")
one("M08_wide_sum", "PK-O-01", COL_DATA, POST,
    "assign w_sum = 33'({w_acc[31], w_acc} + {w_bias[31], w_bias});",
    "assign w_sum = 33'($signed(32'(w_acc + w_bias)));")
one("M09_raw", "PK-T-01", COL_DATA, POST,
    "assign o_data[8*gen_idx+:8] = reg_s4_out;", "assign o_data[8*gen_idx+:8] = w_acc[7:0];")
one("M09_no_bias", "PK-T-01 PK-O-01", COL_DATA, POST, ": i_vgu_bias[w_ch]);", ": 32'd0);")
one("M13_page", "PK-F-01", ("P_AW_4K", "P_AR_4K"), DMA,
    "if({2'b0, size_b} > page_b) size_b = page_b[7:0];", "")
one("M14_zero", "PK-F-01 PK-L-01", ("P_W_FULL_STRB", "CHK_C_BYTES"), DMA,
    "assign wstrb_o=8'hff;", "assign wstrb_o=8'h00;")
one("M15_silent", "PK-F-02", ACTIONS, CTRL,
    "assign stage_advance_o = fg_advance || bg_advance_o;",
    "assign stage_advance_o = (fg_advance && !(kind_o == 3'd4 && !last_tile_o)) || bg_advance_o;")
one("M16_nonfinal", "PK-F-03", B_ERROR, POOL,
    "E_WAIT: if(dma_done_valid_i) begin\n     ok_q<=dma_done_ok_i;quiesced_q<=dma_done_quiesced_i;\n     if(!dma_done_ok_i ||",
    "E_WAIT: if(dma_done_valid_i) begin\n     ok_q<=dma_done_ok_i || !emit_last_w;quiesced_q<=dma_done_quiesced_i;\n     if((!dma_done_ok_i && emit_last_w) ||")
one("M18_bad_k", "PK-V-01", ("CHK_PK_REASON",), CSR,
    "pk_sts_reason_o<=pk_reason_q;", "pk_sts_reason_o<=(k_o == 0 || k_o > 4096) ? 3'd0 : pk_reason_q;")
one("M18_scratch", "PK-V-01 PK-V-02", ("P_REJECT_NO_SCRATCH", "CHK_REJECT_QUIET"), TOP,
    "csr_wg_en ? wg_a_we : (buffer_we && (dma_dest_q == 2'd0));",
    "csr_wg_en ? wg_a_we : ((buffer_we && (dma_dest_q == 2'd0)) || (mon_status_o == 32'd4));")
for tag, before, after in (
    ("hout_odd", "pk_hout_q[0] || ", ""),
    ("wout_odd", "pk_wout_o[0] || ", ""),
    ("hout_zero", "pk_hout_q < 8'd2", "pk_hout_q == 8'd1"),
    ("wout_high", " || pk_wout_o > 8'd128", ""),
    ("op1", "pk_bad_op_q<=(pk_op_q != 2'd0);", "pk_bad_op_q<=pk_op_q[1];"),
    ("op2", "pk_bad_op_q<=(pk_op_q != 2'd0);", "pk_bad_op_q<=(pk_op_q != 2'd0 && pk_op_q != 2'd2);"),
    ("op3", "pk_bad_op_q<=(pk_op_q != 2'd0);", "pk_bad_op_q<=(pk_op_q != 2'd0 && pk_op_q != 2'd3);"),
    ("n10", "n_o[2:0] != 3'd0", "(n_o[2:0] != 3'd0 && n_o != 10)"),
    ("n12", "n_o[2:0] != 3'd0", "n_o[1:0] != 2'd0"),
    ("n40", "n_o > 32'd32", "n_o > 32'd40"),
    ("fixed", "pk_bad_mode_q<=!vgu_en_o || cnn_int8_o;", "pk_bad_mode_q<=!vgu_en_o;"),
    ("raw", "pk_bad_mode_q<=!vgu_en_o || cnn_int8_o;", "pk_bad_mode_q<=cnn_int8_o;"),
):
    one("M19_" + tag, "PK-T-04 PK-V-01", REASON, CSR, before, after)
for width in (12,16):
    one(f"M18_m{width}", "PK-V-01", REASON, CSR, "m_o != {16'd0,pk_prod_q}",
        f"m_o[{width-1}:0] != pk_prod_q[{width-1}:0]")
one("M20_unmapped", "PK-I-01", ("P_CSR_READBACK", "CHK_CSR_UNMAPPED"), EXT,
    "~w_addr_mapped ? LPARA_AXI_RESP_DECERR", "(~w_addr_mapped && w_issue_addr != 12'h70c) ? LPARA_AXI_RESP_DECERR")
one("M20_busy", "PK-I-01", ("CHK_BUSY_COEFF_PROTECT",), WRAP, BUSY_LOCK, "(status_w == 32'd9)")
one("M20_quiesce", "PK-I-01", ("CHK_QUIESCE_COEFF_PROTECT",), WRAP, BUSY_LOCK, "(status_w == 32'd1)")
one("M21_live_wout", "PK-I-02", ("CHK_BUF_ADDR", "CHK_C_DATA", "CHK_CMD_ADDR"), TOP,
    ".wp_i(csr_pk_wout[7:1])", ".wp_i(pk_wout_i[7:1])")
one("M21_live_pk", "PK-I-02", ("CHK_C_DATA", "CHK_CMD_COUNT", "CHK_BUF_COUNT", "CHK_C_BYTES"), TOP,
    ".pk_en_i(csr_pk_en),.wp_i", ".pk_en_i(pk_en_i),.wp_i")
one("M21_live_relu", "PK-I-02", ("CHK_COL_DATA", "CHK_C_DATA"), TOP,
    ".vgu_relu_i(csr_vgu_relu)", ".vgu_relu_i(vgu_relu_i)")
one("M21_drop_stage", "PK-I-02", CSR_EVIDENCE + ("CHK_STAGE_READBACK_PK_GEOM_HELD",), WRAP,
    "wire ctrl_busy_lock = ctrl_coeff_sel &&",
    "wire ctrl_busy_lock = (ctrl_coeff_sel || (ctrl_sel && csr_addr[11:0] == 12'h700)) &&")
one("M22_range", "PK-L-03 PK-V-02", ("CHK_REJECT_STATUS", "CHK_ERROR_CODE", "CHK_AW_ON_REJECT"), CSR,
    "pk_en_o  ? {8'd0, pk_c_last_q}",
    "pk_en_o  ? {8'd0, pk_c_last_q} : (vgu_en_o && pk_wout_o != 0) ? ((21'(m_o) * 21'(n_o) >> 2) - 1)")
one("M28_a", "PK-F-02 PK-P-01", ("CHK_A_READ_BYTES",), CTRL,
    "kind_o<3'd2 ? (trim_k_i ?", "kind_o<3'd2 ? ((trim_k_i && kind_o != 3'd0) ?")
one("M28_b", "PK-F-02 PK-P-01", ("CHK_B_READ_BYTES",), CTRL,
    "kind_o<3'd2 ? (trim_k_i ?", "kind_o<3'd2 ? ((trim_k_i && kind_o != 3'd1) ?")

one("M04_stride", "PK-L-01 PK-F-01 PK-S-03", ("CHK_CMD_ADDR", "CHK_GUARD"), POOL,
    "if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;end",
    "if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;addr_q<=addr_q+64'd8;end")
one("M08_half_up", "PK-O-01 PK-T-01", COL_DATA, POST,
    "assign w_round_bit = w_shifted[0];",
    "assign w_round_bit = w_shifted[0] && (!reg_s2_neg || ((w_shifted << w_shift_m1) != reg_s2_prod));")
one("M08_neg127", "PK-O-01 PK-O-02", COL_DATA, POST, "w_out = 8'h80;", "w_out = 8'h81;")
one("M09_lane", "PK-T-01", COL_DATA, POST,
    "assign w_acc = i_data[32*gen_idx+:32];", "assign w_acc = i_data[32*(1-gen_idx)+:32];")
one("M11_nt3", "PK-B-03", ("CHK_BUF_EXTRA", "CHK_BUF_ADDR", "CHK_C_DATA"), POOL,
    "word_w && ({1'b0,row_i} < rows_i)", "word_w && (({1'b0,row_i} < rows_i) || n_tile_i == 3)")
one("M15_report", "PK-F-02", ACTIONS, CTRL,
    "assign bg_advance_o = bg_event && !fg_advance;", "assign bg_advance_o = bg_event;")
one("M15_outside_store", "PK-F-02", ("P_WR_IN_WRITE_C", "CHK_AW_RANGE"), TOP,
    "wg_read_a_sel ? 1'b0              : dma_write;",
    "wg_read_a_sel ? 1'b0 : (dma_write || (csr_pk_en && mon_kind_o == 3'd1));")
one("M22_vgu", "PK-L-03", ("CHK_C_DATA", "CHK_C_BYTES", "CHK_DONE_STATUS"), CSR,
    "pk_en_o<=pk_en_i;", "pk_en_o<=pk_en_i || (vgu_en_i && pk_op_i!=0);")
one("M22_raw", "PK-L-03", ("CHK_C_DATA", "CHK_C_BYTES", "CHK_DONE_STATUS"), CSR,
    "pk_en_o<=pk_en_i;", "pk_en_o<=pk_en_i || (!vgu_en_i && !cnn_int8_i && pk_op_i!=0);")
one("M23_tile", "PK-L-02 PK-L-01 PK-S-02", ("CHK_BUF_ADDR", "CHK_C_DATA"), POOL,
    "wire [7:0] word_addr_w = px_word_w + {6'b0,n_tile_i};",
    "wire [7:0] word_addr_w = 8'(n_tile_i * wp_i) + {2'b0,px_w};")
one("M24_vgu_volume", "PK-P-01 PK-L-01", ("CHK_C_BYTES", "CHK_CMD_COUNT", "CHK_GUARD"), POOL,
    "rd_q<=8'd0;left_q<=row_words_i;", "rd_q<=8'd0;left_q<=row_words_i << 2;")
one("M02_pair_early", "PK-B-04", ("CHK_EMIT_TILE", "CHK_C_DATA"), POOL,
    "complete_q<=oh_q[0] && row_end_w && last_nt_w;",
    "complete_q<=oh_q[0] && ow_q[0] && (px_w + 6'd1 == px_last_w) && last_nt_w;")

STRESS_ONLY = {"M05c", "M05g"}

# Keep the original classification and scoring list for historical replay.
BASE_CASES = CASES.copy()
reqs, diagnostics, edits = CASES["M05"]
CASES["M05"] = (reqs, tuple(n for n in diagnostics if n != "P_POOL_CLEAR") +
                ("P_POOL_RESET_CLEAR", "P_POOL_RECOVERY_CLEAR", "P_POOL_START_CLEAR"), edits)
ADDITIONS = {
    "M15_gap_release": (
        ("PK-F-02",),
        ("P_NO_TILE_OVERLAP", "CHK_RETIRE_BEFORE_ROW_B", "CHK_SILENT_RETIREMENT"),
        (
            (TOP, " wire ctrl_dma_done", " wire early_pk_retire = pk_write_c_sel && dma_done && dma_ok && dma_quiesced && !u_pool_pack.emit_last_w;\n wire ctrl_dma_done"),
            (TOP, "pk_write_c_sel ? pk_done_valid    : dma_done", "pk_write_c_sel ? (pk_done_valid || early_pk_retire) : dma_done"),
            (TOP, "pk_write_c_sel ? pk_done_ok       : dma_ok", "pk_write_c_sel ? (pk_done_ok || early_pk_retire) : dma_ok"),
            (TOP, "pk_write_c_sel ? pk_done_quiesced : dma_quiesced", "pk_write_c_sel ? (pk_done_quiesced || early_pk_retire) : dma_quiesced"),
        ),
    ),
    "M15_outside_store_with_payload": (
        ("PK-F-02",),
        ("P_WR_IN_WRITE_C", "CHK_AW_RANGE"),
        (
            (TOP, " wire dma_cmd_write_in  = wg_read_a_sel ? 1'b0              : dma_write;",
             " wire wrong_store = csr_pk_en && mon_kind_o == 3'd1;\n"
             " wire dma_cmd_write_in = wg_read_a_sel ? 1'b0 : (dma_write || wrong_store);"),
            (TOP, ".c_data_i(csr_pk_en ? pk_c_data : c_rdata),.c_valid_i(csr_pk_en ? pk_c_valid : c_valid_ram)",
             ".c_data_i(wrong_store ? 64'd0 : csr_pk_en ? pk_c_data : c_rdata),"
             ".c_valid_i(wrong_store || (csr_pk_en ? pk_c_valid : c_valid_ram))"),
        ),
    ),
    "M20_OKAY_270c": (
        ("PK-I-01",),
        ("CHK_CSR_SLVERR_WR", "CHK_CSR_SLVERR_RD"),
        (
            (WRAP, "    end else if (csr_write) begin\n     ext_err_q <= 1'b1;",
             "    end else if (csr_write) begin\n     ext_err_q <= csr_addr[11:0] != 12'h70C;"),
            (WRAP, "      default: ext_err_q   <= 1'b1;",
             "      default: ext_err_q   <= csr_addr[11:0] != 12'h70C;"),
        ),
    ),
    "M22_fixed_only": (
        ("PK-L-03",),
        ("CHK_C_DATA", "CHK_C_BYTES", "CHK_DIFF_C", "CHK_DONE_STATUS"),
        (
            (CSR, "(wg_en_i || pk_en_i) ? VAL_WG1",
             "(wg_en_i || pk_en_i || (cnn_int8_i && !vgu_en_i && pk_op_i != 0)) ? VAL_WG1"),
            (CSR, "pk_en_o<=pk_en_i;",
             "pk_en_o<=pk_en_i || (cnn_int8_i && !vgu_en_i && pk_op_i != 0);"),
        ),
    ),
    "Y2_live_select": (
        ("PK-B-02",),
        ("P_SLOT_NO_OVERWRITE", "CHK_PEAK_SLOTS_2_NOT_OBSERVED", "CHK_C_DATA"),
        (
            (POOL, "if(emit_last_w) begin pend_q<=1'b0;live_q[pend_slot_q]<=1'b0;end",
             "if(emit_last_w) pend_q<=1'b0;"),
            (POOL, "   endcase\n  end\n end",
             "   endcase\n"
             "   if (state_q==E_WAIT && !dma_done_valid_i && emit_last_w) live_q[pend_slot_q]<=1'b0;\n"
             "  end\n end"),
        ),
    ),
}

add("M21_busy_launch", "PK-I-02", ("CHK_BUSY_START_REJECT", "CHK_ACTION_SEQ", "CHK_ACTION_COUNT",
                                   "CHK_C_DATA", "CHK_BUSY_START_RESP"),
    (CSR, "   start_o <= val2_launch_w;",
     "   start_o <= val2_launch_w || (fire && write_i && offset==12'd4 && wdata_i==32'd1 && phase_q==BUSY);"),
    (CSR, "if(phase_q!=IDLE || isolate_i) reject_d=reject_q|32'd1;",
     "if(phase_q!=IDLE || isolate_i) reject_d=phase_q==BUSY ? reject_q : reject_q|32'd1;"))
one("M03_nt1_of3", "PK-B-04", ("CHK_EMIT_TILE", "P_EMIT_LAST_NT", "CHK_C_DATA", "CHK_BUF_EXTRA"), POOL,
    "complete_q<=oh_q[0] && row_end_w && last_nt_w;",
    "complete_q<=oh_q[0] && row_end_w && (nt_i==3 ? n_tile_i==1 : last_nt_w);")
add("M05_recovery_retention", "PK-R-02", ("P_POOL_RECOVERY_CLEAR", "P_POOL_START_CLEAR"),
    (TOP, POOL_CLEAR_PORT, POOL_CLEAR_PORT.replace(".abort_i(abort_req)", ".abort_i(abort_req),.recover_only_i(recovery_ack_o)")),
    (POOL, "job_start_i,sync_clear_i,abort_i,", "job_start_i,sync_clear_i,abort_i,recover_only_i,"),
    (POOL, "pend_q<=0;pend_slot_q<=0;live_q<=0;\n   state_q<=E_IDLE;addr_q<=c_base_i;",
     "pend_slot_q<=0;\n   if (!recover_only_i) begin pend_q<=0;live_q<=0;state_q<=E_IDLE;end\n   addr_q<=c_base_i;"))
one("M28_wg_row_extra", "PK-F-02 PK-P-01", ("CHK_A_READ_BYTES", "CHK_AR_RANGE"), "npu_window_gen.sv",
    "+ wg_row_bytes_i + 11'd7) & 11'h7F8;", "+ wg_row_bytes_i + 11'd15) & 11'h7F8;")
CASES.update(ADDITIONS)
ADDITIONS = {name: spec for name, spec in CASES.items() if name not in BASE_CASES}
