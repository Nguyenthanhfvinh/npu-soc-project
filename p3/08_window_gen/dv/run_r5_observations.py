"""Observe independent RAM consumption, logical advances and isolated START in focused replays."""

import argparse
import json
from pathlib import Path
import re
import shutil

import run_dv
import run_r5
import run_subsystem as subsystem

CONSUME = r"""
  bit r5_consume_enable;
  string r5_observe_fault;
  int unsigned r5_launches, r5_q, r5_tiles, r5_next_u, r5_vk;
  int unsigned r5_cur_launch, r5_sent, r5_received, r5_prev_action, r5_advances;
  bit r5_live_consume, r5_bank;
  wire r5_ram_req = CORE.ram_ce && CORE.ram_re;
  wire r5_a_valid = CORE.a_response;
  wire r5_b_valid = CORE.b_response;
  wire r5_clear = CORE.compute.clear_acc_i;
  wire [5:0] r5_ram_addr = CORE.ram_addr;
  wire r5_ram_bank = CORE.rd_bank;
  wire [63:0] r5_a_word = CORE.a_data;
  wire [63:0] r5_b_word = CORE.b_data;
  logic [63:0] r5_expect_a [$];
  logic [63:0] r5_expect_b [$];

  initial begin
    r5_consume_enable = $test$plusargs("R5_CONSUME");
    void'($value$plusargs("R5_OBSERVE_FAULT=%s", r5_observe_fault));
  end
  always @(posedge clk) begin : p_r5_consume
    int unsigned a_offset;
    longint unsigned b_offset;
    logic [63:0] expected_a_word, expected_b_word;
    if (!rstn || !ctx_active) begin
      r5_live_consume = 0;
      r5_expect_a.delete();
      r5_expect_b.delete();
    end else if (r5_consume_enable && job_wg && !ctx_reject) begin
      if (obs_job_start) begin
        r5_live_consume = 1;
        r5_launches = 0; r5_sent = 0; r5_received = 0;
        r5_advances = 0; r5_prev_action = 0;
        r5_q = (expected_k + 63) / 64;
        r5_tiles = ((kv["m"] + 7) / 8) * ((kv["n"] + 7) / 8);
        r5_next_u = 0; r5_vk = 0;
      end else if (r5_live_consume) begin
        if (obs_action_index != r5_prev_action) begin
          if (obs_action_index != r5_prev_action + (r5_observe_fault == "advance" ? 2 : 1))
            sb_error("CHK_R5_LOGICAL_ADVANCE");
          r5_advances++;
          r5_prev_action = obs_action_index;
        end
        if (comp_start) begin
          if (r5_next_u != r5_vk || r5_expect_a.size() != 0)
            sb_error("CHK_R5_CONSUME_STAGE_END");
          r5_cur_launch = r5_launches;
          r5_next_u = 0;
          r5_vk = expected_k - (r5_cur_launch % r5_q) * 64;
          if (r5_vk > 64) r5_vk = 64;
          r5_bank = PP && ((r5_cur_launch % r5_q) % 2 != 0);
          if ((r5_clear ^ (r5_observe_fault == "clear")) != (r5_cur_launch % r5_q == 0))
            sb_error("CHK_R5_ACC_CLEAR");
          r5_launches++;
        end
        // The A/B payload is consumed only after the RAM has returned both words.
        if (r5_a_valid || r5_b_valid) begin
          if (!r5_a_valid || !r5_b_valid || r5_expect_a.size() == 0)
            sb_error("CHK_R5_READ_RESPONSE");
          else begin
            expected_a_word=r5_expect_a.pop_front();
            expected_b_word=r5_expect_b.pop_front();
            if ((r5_a_word ^ (r5_observe_fault == "a_data" ? 64'd1 : 0)) !== expected_a_word)
              sb_error("CHK_R5_CONSUMED_A");
            if ((r5_b_word ^ (r5_observe_fault == "b_data" ? 64'd1 : 0)) !== expected_b_word)
              sb_error("CHK_R5_CONSUMED_B");
            r5_received++;
          end
        end
        if (r5_ram_req) begin
          if (r5_next_u >= r5_vk || (r5_ram_bank ^ (r5_observe_fault == "bank")) != r5_bank ||
              int'(r5_ram_addr) + (r5_observe_fault == "hole" ? 64 : 0) != r5_next_u)
            sb_error("CHK_R5_CONSUME_TAG_OR_HOLE");
          a_offset=(r5_cur_launch / r5_q) * expected_k + (r5_cur_launch % r5_q) * 64 + r5_next_u;
          b_offset=longint'(r5_cur_launch) * 512 + longint'(r5_next_u) * 8;
          if (a_offset < exp_word.size()) begin
            r5_expect_a.push_back(exp_word[a_offset]);
            r5_expect_b.push_back(rd_mem(j_b_base+b_offset));
          end
          r5_next_u++;
          r5_sent++;
        end
        if (obs_job_done) begin
          if (r5_launches != r5_tiles*r5_q || r5_sent != r5_tiles*expected_k ||
              r5_received != r5_sent || r5_expect_a.size() != 0 ||
              r5_advances + 1 != kv["exp_actions"])
            sb_error("CHK_R5_CONSUME_CLOSURE");
          $display("R5_CONSUME launch=%0d sent=%0d received=%0d advances=%0d",
                   r5_launches,r5_sent,r5_received,r5_advances);
          r5_live_consume = 0;
        end
      end
    end
  end
"""

ISOLATED = r"""
      if ($test$plusargs("R5_ISO_START")) begin
        logic [31:0] reject_status;
        logic [1:0] start_resp;
        int unsigned before_ar, before_aw, before_comp;
        before_ar = ar_cnt; before_aw = aw_cnt; before_comp = comp_cnt;
        csr_wr_s(R_CONTROL, 32'd1, 4'hf, start_resp);
        csr_rd(R_REJECT, reject_status);
        if ((reject_status == 0) != $test$plusargs("R5_ISO_NEGATIVE") ||
            ar_cnt != before_ar || aw_cnt != before_aw || comp_cnt != before_comp)
          sb_error("CHK_R5_ISOLATED_START");
        $display("R5_ISO_START reject=%0d response=%0d", reject_status, start_resp);
      end
"""

STAGED = r"""
    if ($test$plusargs("R5_STAGED_START") && restaged) begin
      logic [31:0] staged_status, staged_code, staged_reason, staged_irqs;
      int unsigned before_ar, before_aw, before_comp;
      before_ar = ar_cnt; before_aw = aw_cnt; before_comp = comp_cnt;
      ctx_active = 1; ctx_reject = 1;
      check_a_end = 0;  // An invalid geometry has no accepted A span.
      csr_wr(R_CONTROL, 32'd1);
      for (int poll = 0; poll < 32; poll++) begin
        csr_rd(R_STATUS, staged_status);
        if (staged_status == ST_ERROR) break;
      end
      csr_rd(R_ERR, staged_code);
      csr_rd(X_STS, staged_reason);
      csr_rd(R_IRQ_ST, staged_irqs);
      if (staged_status != ST_ERROR || staged_code != 1 ||
          staged_reason != ($test$plusargs("R5_STAGE_NEGATIVE") ? 0 : 1) ||
          staged_irqs[1:0] != 2'b10 || ar_cnt != before_ar ||
          aw_cnt != before_aw || comp_cnt != before_comp)
        sb_error("CHK_R5_STAGED_START");
      $display("R5_STAGED_START status=%0d code=%0d reason=%0d",
               staged_status, staged_code, staged_reason);
      ctx_active = 0;
    end
"""

CONTROLS = (("clear","CHK_R5_ACC_CLEAR"),("a_data","CHK_R5_CONSUMED_A"),
            ("b_data","CHK_R5_CONSUMED_B"),("bank","CHK_R5_CONSUME_TAG_OR_HOLE"),
            ("hole","CHK_R5_CONSUME_TAG_OR_HOLE"),("advance","CHK_R5_LOGICAL_ADVANCE"))


def run(matrix, out):
    out.mkdir(parents=True, exist_ok=True)
    for campaign in ("full","ready_aux"):
        shutil.copytree(matrix/campaign, out/campaign, dirs_exist_ok=True)
    original = run_dv.TB
    test = original[-1].read_text(encoding="utf-8")
    top = out/"wg_tb_top.sv"
    anchor='      if (!rd[1]) sb_error("CHK_ISOLATE_READ_NOT_DRAINED");'
    if test.count(anchor) != 1:
        raise ValueError("unexpected isolation probe source")
    body=CONSUME.replace("CORE", "dut.u_subsys.u_npu_wrapper.core")
    staged='    if (discarded_response) begin'
    if test.count(staged) != 1:
        raise ValueError("unexpected stage probe source")
    modified = test.rsplit("endmodule",1)[0].replace(anchor,anchor+ISOLATED).replace(staged,STAGED+staged)
    top.write_text(modified+body+"endmodule\n",
                   encoding="utf-8")
    rows=[]
    def record(**row):
        rows.append(row)
        (out/"results.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")
    sources=subsystem.pinned_sources()
    try:
        run_dv.TB=[*original[:-1],top]
        for pp in (0,1):
            files=subsystem.simulator_files("questa",pp,sources,out)
            if not run_dv.compile_questa(pp,files,[],out):
                record(pp=pp,result="COMPILE_FAIL")
                continue
            for name in ("g02_t1p1","cin057","g19_t1p1"):
                row,log=run_r5.result(out,"questa",pp,"full",name,extra=("+R5_CONSUME",),
                                      tag="consume",trace=True)
                hit=re.findall(r"R5_CONSUME launch=(\d+) sent=(\d+) received=(\d+) advances=(\d+)",log)
                record(**row,detected=row["passed"] and bool(hit),witness=hit)
            for fault, diagnostic in CONTROLS:
                row,log=run_r5.result(out,"questa",pp,"full","g02_t1p1",
                                      extra=("+R5_CONSUME",f"+R5_OBSERVE_FAULT={fault}"),tag=fault)
                record(**row,detected=not row["passed"] and diagnostic in log)
            for neg in (False,True):
                extra=("+R5_ISO_START","+R5_ISO_NEGATIVE") if neg else ("+R5_ISO_START",)
                row,log=run_r5.result(out,"questa",pp,"ready_aux","ready_isolate",extra=extra,
                                      tag="isolate_negative" if neg else "isolate",trace=True)
                ok=(not row["passed"] and "CHK_R5_ISOLATED_START" in log) if neg else (
                    row["passed"] and "R5_ISO_START" in log)
                record(**row,detected=ok)
            for neg in (False,True):
                extra=("+R5_STAGED_START","+R5_STAGE_NEGATIVE") if neg else ("+R5_STAGED_START",)
                row,log=run_r5.result(out,"questa",pp,"full","restage_busy",extra=extra,
                                      tag="stage_negative" if neg else "stage",trace=True)
                ok=(not row["passed"] and "CHK_R5_STAGED_START" in log) if neg else (
                    row["passed"] and "R5_STAGED_START" in log)
                record(**row,detected=ok)
    finally:
        run_dv.TB=original
    return int(any(not row.get("detected") for row in rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    raise SystemExit(run(args.matrix.resolve(),args.out.resolve()))
