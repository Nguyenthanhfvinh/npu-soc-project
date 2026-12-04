"""Compile one source-level mutant at a time against frozen B3 vectors."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import subprocess

from replay_subsystem import replay, supplemental
import run_dv
from run_subsystem import pinned_sources, simulator_files


@dataclass(frozen=True)
class Mutation:
    file: str
    before: str
    after: str
    case: str
    detect: str
    requirements: tuple
    replacements: int = 1


WG = "npu_window_gen.sv"
TOP = "npu_top.sv"
DMA = "npu_axi_dma.sv"
CSR = "npu_csr.sv"
CTRL = "npu_controller.sv"
MUTATIONS = {
    "M01": Mutation(WG, "assign a_data_o         = a_data_q;",
                    "for (genvar n=0; n<8; n++) assign a_data_o[8*n+:8] = a_data_q[8*(7-n)+:8];",
                    "g02_t0p0", "CHK_A_DATA", ("WG-T-01", "WG-A-01")),
    "M02": Mutation(WG, "oh_cur}) + $signed({8'd0, kh_q})",
                    "oh_cur}) + $signed({8'd0, 2'd2 - kh_q})",
                    "g20_t0p0", "CHK_A_DATA|CHK_C_DATA", ("WG-T-02",)),
    "M03": Mutation(WG, "cin_m1_q   <= wg_cin_i - 8'd1;",
                    "cin_m1_q   <= {init_cg_w, 3'b000} - 8'd1;",
                    "cin013", "CHK_A_DATA", ("WG-T-01", "WG-T-03")),
    "M04": Mutation(WG, "s1_pass1_q ? (partial_word_q | s2_masked_word) : s2_masked_word",
                    "s1_pass1_q ? partial_word_q : s2_masked_word",
                    "g02_t1p1", "CHK_A_DATA", ("WG-A-02",)),
    "M05": Mutation(WG, "s1_bank_bytes_q[b_sel] : 8'h00", "s1_bank_bytes_q[b_sel] : 8'hFF",
                    "tails2", "CHK_A_DATA", ("WG-A-02",)),
    "M06": Mutation(TOP, ".q_i(mon_chunk_o[5:0]),.rows_i(mon_rows_o)",
                    ".q_i(mon_chunk_o[5:0]),.rows_i(mon_cols_o)",
                    "tails1", "CHK_A_DATA", ("WG-A-02",)),
    "M07": Mutation(WG, "a_we_q   <= 1'b1;", "a_we_q   <= s1_u_q != vk_m1_q;",
                    "cin057", "CHK_A_ADDR|CHK_A_COUNT", ("WG-A-03",)),
    "M08": Mutation(CTRL, "wr_bank_o = ENABLE_PINGPONG && chunk_o[0];", "wr_bank_o = 1'b0;",
                    "cin031", "CHK_BANK_PARITY|P_A_NO_WRITE_ACTIVE_BANK|PP_bank_hazard",
                    ("WG-A-03", "WG-A-04")),
    "M09": Mutation(TOP, "if(mon_stage_accept_o && mon_kind_o==0) begin",
                    "if (a_ram_we) a_valid_q[wr_bank] <= 1'b1;\n"
                    "   if(mon_stage_accept_o && mon_kind_o==0) begin",
                    "cin025", "CHK_A_READY_VK|P_READY_HAS_WORDS|P_COMP_NEEDS_READY|P_A_NO_WRITE_ACTIVE_BANK|CHK_C_DATA",
                    ("WG-A-04",)),
    "M10": Mutation(WG, "next_fetch_y_q   <= 9'd0;\n   next_row_start_q <= 24'd0;\n"
                    "   slot_valid_q     <= 4'd0;\n   for (int s = 0; s < 4; s++) slot_tag_q[s] <= 8'd0;\n"
                    "   fast_beat_v_q",
                    "next_fetch_y_q   <= 9'd0;\n   next_row_start_q <= 24'd0;\n"
                    "   fast_beat_v_q",
                    "epoch", "CHK_EPOCH_CLEAR|CHK_A_DATA|CHK_SRC_BEATS|P_A_WE_IN_JOB", ("WG-R-01", "WG-R-02")),
    "M11": Mutation(WG, "lb_wdata_d = fast_beat_d_q;",
                    "lb_wdata_d = ((sc_ix_q == wg_w_i - 8'd1) && "
                    "(sc_ci_q[3:0] == wg_cg_m1_q)) ? '0 : fast_beat_d_q;",
                    "addr_pages", "CHK_A_DATA", ("WG-F-01", "WG-R-01")),
    "M12": Mutation(WG, "cur_dma_addr_q <= a_base_i + {40'd0, row_lo_off_w};",
                    "cur_dma_addr_q <= a_base_i + {40'd0, row_lo_off_w} + "
                    "((next_row_start_q[2:0] != 0) ? 64'd8 : 64'd0);",
                    "g03_t1p1", "CHK_SRC_BEATS", ("WG-F-01",)),
    "M13": Mutation(DMA, "if({2'b0, size_b} > page_b) size_b = page_b[7:0];",
                    "if({2'b0, size_b} > page_b) size_b = size_b;",
                    "addr_ff8", "P_AR_4K|P_AW_4K|SVA_04_(?:write_)?geometry", ("WG-F-02",)),
    "M14": Mutation(TOP, "wg_dma_cmd_addr  : mon_addr_o;",
                    "wg_dma_cmd_addr  : ((csr_wg_en && dma_write) ? a : mon_addr_o);",
                    "tails3", "P_AW_IN_C|CHK_C_DATA|AW.*outside", ("WG-F-02", "WG-P-01")),
    "M15": Mutation("m_zed_ctrl_csr.sv", "reg_zed_ctrl_wg_en <= 1'h0;", "reg_zed_ctrl_wg_en <= 1'h1;",
                    "legacy_raw", "CHK_CSR_RESET_CTRL|P_CSR", ("WG-C-01", "WG-I-01")),
    "M16": Mutation(TOP, ".wg_en_i(csr_wg_en),.wg_w_i(csr_wg_w),.wg_h_i(csr_wg_h),.wg_cin_i(csr_wg_cin)",
                    ".wg_en_i(csr_wg_en),.wg_w_i(wg_w_i),.wg_h_i(wg_h_i),.wg_cin_i(wg_cin_i)",
                    "restage_busy", "CHK_A_DATA|CHK_C_DATA", ("WG-I-02",)),
    "M17": Mutation(CSR, "{4'd0, wg_a_last_off_q} : a_last_off_w;",
                    "{4'd0, wg_a_last_off_q} - 28'd7 : a_last_off_w;",
                    "b_in_suffix", "CHK_ROUNDED_A_END|CHK_ERROR_CODE|CHK_REJECT_QUIET|P_REJECT_NO_AXI", ("WG-V-01", "WG-V-02")),
    "M18": Mutation(TOP, "wg_dma_cmd_bytes : mon_bytes_o;",
                    "wg_dma_cmd_bytes : ((csr_wg_en && mon_kind_o == 3'd1) ? 10'd512 : mon_bytes_o);",
                    "g04_t1p1", "CHK_B_BYTES", ("WG-C-02",)),
    "M19": Mutation(TOP, ".stage_advance_i(stage_advance),.job_done_i(job_done)",
                    ".stage_advance_i(stage_advance || (wg_dma_cmd_valid && dma_ready)),.job_done_i(job_done)",
                    "tails4", "CHK_ACTIONS|SVA_11_cap", ("WG-C-03",)),
    "M20": Mutation(CTRL, "job_done_o = fg_advance && (kind_o==3'd4) && last_tile_q;",
                    "job_done_o = stage_accept_o && (kind_o==3'd4) && last_tile_q;",
                    "tails5", "SVA_06_last_b", ("WG-A-04",)),
    "M09B": Mutation(TOP, "if(mon_stage_accept_o && mon_kind_o==0) begin",
                     "if (b_ram_we) b_valid_q[wr_bank] <= 1'b1;\n"
                     "   if(mon_stage_accept_o && mon_kind_o==0) begin",
                     "cin025", "CHK_B_READY_VK", ("WG-A-04",)),
    "M09L": Mutation(CTRL, "((kind_o<3'd2 || kind_o==3'd4) ? dma_done_i :",
                     "((kind_o<3'd2 || kind_o==3'd4) ? (dma_done_i || kind_o==3'd1) :",
                     "cin025", "CHK_B_READY_VK|CHK_LAUNCH_READY|SVA_08_operands|CHK_C_DATA",
                     ("WG-A-04",)),
    "M10P": Mutation(WG, "s1_valid_q       <= 1'b0;\n   partial_word_q   <= 64'd0;",
                     "s1_valid_q       <= 1'b0;\n   partial_word_q   <= partial_word_q;",
                     "epoch", "CHK_EPOCH_CLEAR|CHK_A_DATA", ("WG-R-01", "WG-R-02")),
    "M10F": Mutation(WG, "buf_rd_q         <= 7'd0;\n   kh_q",
                     "buf_rd_q         <= buf_rd_q;\n   kh_q",
                     "epoch", "CHK_EPOCH_CLEAR|CHK_A_DATA|WG_buf_bound", ("WG-R-02",)),
    "M17G": Mutation(CSR, "if (wg_bad_geom_q)\n   wg_reason_w = 2'd1;",
                     "if (wg_bad_geom_q && !wg_bad_cap_q)\n   wg_reason_w = 2'd1;",
                     "e_empty_and_rowcap", "CHK_WG_REASON", ("WG-V-02",)),
    "M17D": Mutation(CSR, "(phase_q==VAL2) && (validation_error==0) && !isolate_i",
                     "(phase_q==VAL1 || phase_q==VAL2) && !isolate_i",
                     "e_misalign_a", "CHK_VALIDATE_BEFORE_DMA|P_REJECT_NO_AXI",
                     ("WG-V-01", "WG-S-02")),
    "M21": Mutation(WG, "gen_rot   = gen_ix_base_s[2:0];",
                    "gen_rot   = 3'(gen_ix_base_s[2:0] + 1);",
                    "g03_t0p0", "CHK_A_DATA", ("WG-T-01", "WG-A-01")),
    "M22": Mutation(WG, "$signed({8'd0, kw_q})", "$signed({8'd0, 2'd2 - kw_q})",
                    "g28_t0p0", "CHK_A_DATA|CHK_C_DATA", ("WG-T-02",), replacements=2),
    "M23": Mutation(CSR, "wg_bad_cap_q<=(wg_row_words_w > 11'd16);",
                    "wg_bad_cap_q<=(wg_row_words_w >= 11'd16);",
                    "g06_t0p0", "CHK_DONE_STATUS|CHK_TIMEOUT", ("WG-T-03",)),
    "M24": Mutation(WG, "a_word_q <= s1_u_q;", "a_word_q <= s1_u_q + 6'd1;",
                    "cin009", "CHK_A_ADDR", ("WG-A-03",)),
    "M25": Mutation(TOP, "csr_wg_en ? wg_a_we : (buffer_we && (dma_dest_q == 2'd0))",
                    "(csr_wg_en || dma_dest_q == 2'd0) ? wg_a_we : buffer_we",
                    "legacy_raw_trim", "CHK_C_DATA", ("WG-C-01",)),
    "M26": Mutation(TOP, ".trim_k_i(dma_opt_q[0])", ".trim_k_i(1'b1)",
                    "g04_t0p0", "CHK_B_BYTES", ("WG-C-02",)),
    "M27": Mutation(CTRL, "assign stage_advance_o = fg_advance || bg_advance_o;",
                    "assign stage_advance_o = fg_advance;",
                    "cin013", "CHK_ACTIONS|SVA_06_last_b", ("WG-C-03",)),
    "M28": Mutation("m_zed_ctrl_csr.sv", "assign o_wg_geom_w = reg_wg_geom_w;",
                    "assign o_wg_geom_w = reg_wg_geom_w + 8'd1;",
                    "g02_t0p0", "CHK_DONE_STATUS|CHK_A_DATA", ("WG-I-01", "WG-S-01")),
    "M29": Mutation(CSR, "if(phase_q!=IDLE || isolate_i) reject_d=reject_q|32'd1;",
                    "if(isolate_i) reject_d=reject_q|32'd1;",
                    "restage_busy", "CHK_BUSY_START_REJECT|CHK_A_DATA", ("WG-I-02",)),
    "M30": Mutation(WG, "a_we_q && !abort_i && !sync_clear_i",
                    "a_we_q && !sync_clear_i",
                    "abort_sweep", "SVA_FAIL P_ABORT_NO_COMMIT",
                    ("WG-R-01",)),
    "M31": Mutation(CSR, "start_o <= val2_launch_w;",
                    "start_o <= val2_launch_w || (phase_q==VAL_WG1);",
                    "e_mismatch_k", "CHK_VALIDATE_BEFORE_DMA|P_REJECT_NO_AXI",
                    ("WG-S-02",)),
    "M32": Mutation(WG, "cur_dma_addr_q <= a_base_i + {40'd0, row_lo_off_w};",
                    "cur_dma_addr_q <= a_base_i;",
                    "g05_t1p1", "CHK_SRC_BEATS", ("WG-P-01",)),
    "M33": Mutation("m_zed_ctrl_csr.sv", "w_wg_cap_value[7:0] = i_wg_cap_version;",
                    "w_wg_cap_value[7:0] = 8'd0;",
                    "legacy_raw", "CHK_CSR_RESET_CAP", ("WG-I-01", "WG-S-01")),

}
ZB = "zedboard_npu_subsys.sv"
NEGATIVE_CONTROLS = {
    "READY_R": Mutation(
        ZB, "assign m_axi_dma_rready  = tm_owner_q ? tm_rready  : npu_rready;",
        "logic r_seen_q;\n always_ff @(posedge aclk or negedge aresetn) "
        "if (!aresetn) r_seen_q <= 0; else if (m_axi_dma_rvalid) r_seen_q <= 1;\n"
        " assign m_axi_dma_rready = (r_seen_q || !m_axi_dma_rvalid) && "
        "(tm_owner_q ? tm_rready : npu_rready);",
        "cin013", "SVA_FAIL P_LEGAL_R_READY", ()),
    "READY_B": Mutation(
        ZB, "assign m_axi_dma_bready  = tm_owner_q ? tm_bready  : npu_bready;",
        "logic b_seen_q;\n always_ff @(posedge aclk or negedge aresetn) "
        "if (!aresetn) b_seen_q <= 0; else if (m_axi_dma_bvalid) b_seen_q <= 1;\n"
        " assign m_axi_dma_bready = (b_seen_q || !m_axi_dma_bvalid) && "
        "(tm_owner_q ? tm_bready : npu_bready);",
        "cin013", "SVA_FAIL P_LEGAL_B_READY", ()),
}
EPOCH = ("pat_a", "pat_a_inv", "abort_mid", "after_abort")


def stage_vectors(root, build, case):
    """Copy frozen job files byte for byte while selecting the replay sequence."""
    names = EPOCH if case == "epoch" else (case,)
    vectors = build / "full"
    vectors.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copytree(root / "full" / name, vectors / name, dirs_exist_ok=True)
    (vectors / "campaign.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
    shutil.copyfile(root / "full/required_bins.txt", vectors / "required_bins.txt")


def compile_wsl(files, build, trace):
    # Compile generated C++ on the Linux filesystem. Preserve the log and executable.
    target = build / "vl_pp1"
    target.mkdir(parents=True, exist_ok=True)
    script = """
set -eu
dest=$1
shift
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
OBJCACHE=ccache verilator --binary --timing --assert -j 2 -Wno-fatal -Wno-lint -Wno-style \
    -MAKEFLAGS "OPT_FAST=-O0 OPT_SLOW=-O0" \
    --top-module wg_tb_top -Mdir model -o wg_tb "$@"
cp model/wg_tb "$dest/wg_tb"
"""
    options = ["--trace"] if trace else []
    files = [run_dv.wsl_path(p) for p in [*files, *run_dv.TB]]
    status, out = run_dv.sh(["wsl", "-e", "bash", "-c", script, "wg-build",
                              run_dv.wsl_path(target), *options, *files], build)
    (build / "vl_pp1.log").write_text(out, encoding="utf-8")
    return status == 0 and (target / "wg_tb").is_file()


def compile_mutation(sim, files, build, trace):
    if sim == "questa":
        return run_dv.compile_questa(1, files, [], build)
    return compile_wsl(files, build, trace)


def execute(sim, mutation_id, base, build, sources, timeout):
    m = (MUTATIONS | NEGATIVE_CONTROLS)[mutation_id]
    build = build / f"{sim}_{mutation_id}"
    build.mkdir(parents=True, exist_ok=True)
    campaign = "abort_sweep" if m.case == "abort_sweep" else "full"
    if campaign == "abort_sweep":
        supplemental(build, campaign)
        if not (base / campaign / "manifest.json").exists():
            supplemental(base, campaign)
    else:
        stage_vectors(base, build, m.case)
    result = dict(id=mutation_id, sim=sim, witness=m.case, req=m.requirements,
                  seed=1, bp=1, pp=1)
    case = None if m.case in ("epoch", "abort_sweep") else m.case
    if campaign == "abort_sweep":
        control = replay(base, sim, 1, campaign, 1, 1, timeout=timeout, tag=mutation_id)
    elif case:
        control = replay(base, sim, 1, "full", 1, 1, case=case, timeout=timeout, tag=mutation_id)
    else:
        # Preserve the full campaign. Use the same selected sequence in a separate run directory.
        control_build = build / "control"
        stage_vectors(base, control_build, m.case)
        files = simulator_files(sim, 1, sources, control_build)
        if not compile_mutation(sim, files, control_build, trace=False):
            return dict(result, outcome="BASELINE_COMPILE_FAIL")
        control = replay(control_build, sim, 1, "full", 1, 1, timeout=timeout)
    if control[0] or len(control[1]) != 1 or not control[1][0].startswith("B3_RESULT PASS "):
        return dict(result, outcome="BASELINE_FAIL", baseline_exit=control[0], baseline=control[1])

    source, = [p for p in sources if p.name == m.file]
    code = source.read_text(encoding="utf-8")
    if code.count(m.before) != m.replacements or m.before == m.after:
        return dict(result, outcome="ANCHOR_MISMATCH")
    scratch = build / m.file
    scratch.write_text(code.replace(m.before, m.after, m.replacements), encoding="utf-8")
    files = simulator_files(sim, 1, [scratch if p == source else p for p in sources], build)
    if not compile_mutation(sim, files, build, trace=True):
        return dict(result, outcome="COMPILE_FAIL")
    status, markers, log = replay(build, sim, 1, campaign, 1, 1, case=case, trace=campaign != "abort_sweep" and mutation_id not in NEGATIVE_CONTROLS, timeout=timeout)
    evidence = next((line.strip() for line in log.splitlines() if re.search(m.detect, line)
                     and "ante=" not in line and "Loading" not in line), "")
    if evidence and status != 124:
        outcome = "KILLED"
    elif status == 0 and len(markers) == 1 and markers[0].startswith("B3_RESULT PASS "):
        outcome = "SURVIVED"
    else:
        outcome = "UNRESOLVED"
    return dict(result, outcome=outcome, native_exit=status, markers=markers, evidence=evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--sim", choices=("questa", "verilator"), required=True)
    parser.add_argument("--mutants", nargs="+", choices=(MUTATIONS | NEGATIVE_CONTROLS).keys(), default=list(MUTATIONS))
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 2:
        parser.error("use one or two simulator jobs")
    sources = pinned_sources()
    base, build = args.baseline.resolve(), args.build_dir.resolve()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(execute, args.sim, id_, base, build, sources, args.timeout)
                   for id_ in args.mutants]
        results = []
        for item in pending:
            try:
                results.append(item.result())
            except subprocess.TimeoutExpired:
                results.append(dict(id=args.mutants[len(results)], sim=args.sim, outcome="TIMEOUT"))
            print(results[-1], flush=True)
            (build / f"mutations_{args.sim}.json").write_text(
                json.dumps(results, indent=2) + "\n", encoding="utf-8")
    pinned_sources()
    return int(any(r["outcome"] != "KILLED" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
