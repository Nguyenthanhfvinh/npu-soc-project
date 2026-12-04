"""Pair a window-generator control (WG off) with its candidate (WG on) at one DMA policy.

Both runs come from run.py with the same build, bitstream, mode and --dma-options; only --wg
differs. Gate B B-D11: the D2 policy is fixed within the pair, so a trim-off control is never
compared with a trim-on candidate. Latency, prep, P95 and accuracy gates apply to the D2-on pair;
the D2-off pair is reported against the same figures without gating. HP0 byte savings are not
observable through the PL counters and are taken from the RTL trace evidence (see A2.md).
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"05_cifar10_vgu/raw_baseline"))
from build import read, write  # noqa: E402
from run import TIMER_HZ, stats  # noqa: E402

WG_EN = 0x80
D2 = {"off": dict(a_broadcast=False, trim_k=False, dma_pipe=False),
      "on": dict(a_broadcast=False, trim_k=True, dma_pipe=True)}
TRAFFIC_KIB = {"off": 900, "on": 743}          # B-D11 per-image HP0 saving criteria
CORRECT = 771
GATED_POLICY = "on"


def samples(run_dir):
    with (run_dir/"samples.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([int(r[k]) for r in rows], dtype=np.float64) for k in rows[0]}


def mode_readback(run, alloc, wg_on):
    """Every job of both passes reads back its EXT_CTRL; WG must be set on conv jobs only."""
    ok = True
    for pas in ("diagnostic", "board"):
        ext = [int(v, 16) for v in run["passes"][pas]["job_ext_ctrl"]]
        if len(ext) != len(alloc):
            return False
        for a, v in zip(alloc, ext):
            want = WG_EN if wg_on and a["post"].startswith("vgu") else 0
            ok &= (v & WG_EN) == want
    return ok


def pair(c_dir, w_dir, out, policy):
    c, w = read(c_dir/"summary.json"), read(w_dir/"summary.json")
    alloc = read(c_dir/"build.json")["allocation"]
    same = {k: c.get(k) == w.get(k) for k in (
        "backend", "mode", "executable_sha256", "firmware_sha256", "model_sha256", "inputs",
        "gemm_options", "dma_policy", "bitstream_sha256", "xsa_sha256", "warmup_images",
        "timer_hz", "completion")}
    same["both_pass"] = c.get("result") == w.get("result") == "PASS"
    same["vgu_mode"] = c.get("mode") == w.get("mode") == "vgu"
    same["dma_policy_fixed"] = c.get("dma_policy") == w.get("dma_policy") == policy
    same["d2_readback"] = c.get("gemm_options") == w.get("gemm_options") == D2[policy]
    same["control_wg_off"] = mode_readback(c, alloc, False)
    same["candidate_wg_on"] = mode_readback(w, alloc, True)
    same["ext_except_wg"] = all(
        [int(x, 16) & ~WG_EN for x in c["passes"][p]["job_ext_ctrl"]] ==
        [int(x, 16) & ~WG_EN for x in w["passes"][p]["job_ext_ctrl"]] for p in ("diagnostic", "board"))
    same["logits_argmax"] = all(
        c["passes"]["board"]["parity"][f"board.{k}.bin"] == w["passes"]["board"]["parity"][f"board.{k}.bin"]
        for k in ("logits", "argmax"))
    if c.get("backend") == "board":
        same["hardware_identity"] = bool(c.get("bitstream_sha256") and c.get("xsa_sha256"))
    c_diag, w_diag = c["passes"]["diagnostic"]["parity"], w["passes"]["diagnostic"]["parity"]
    same["diagnostic_tensors"] = bool(c_diag) and c_diag == w_diag
    cs, ws = samples(c_dir), samples(w_dir)
    same["image_count"] = len(cs["test_index"]) == len(ws["test_index"]) == 1000
    for k in ("test_index", "label", "prediction"):
        same[k] = bool(np.array_equal(cs[k], ws[k]))
    same["correct_771"] = c["passes"]["board"]["correct"] == w["passes"]["board"]["correct"] == CORRECT
    bad = [k for k, ok in same.items() if not ok]
    if bad:
        raise ValueError(f"WG pairing failed: {', '.join(bad)}")

    us = 1e6 / TIMER_HZ
    convs = [a["layer"] for a in alloc if a["post"].startswith("vgu")]
    prep_c = sum(cs[f"{l}.prep"] for l in convs)
    prep_w = sum(ws[f"{l}.prep"] for l in convs)
    e2e_c, e2e_w = float(cs["e2e"].mean()*us), float(ws["e2e"].mean()*us)
    p95_c, p95_w = float(np.percentile(cs["e2e"], 95)*us), float(np.percentile(ws["e2e"], 95)*us)
    pc, pw = float(prep_c.mean()*us), float(prep_w.mean()*us)
    gated = policy == GATED_POLICY
    targets = {
        "mean_e2e_reduction_ge_15pct": dict(control_us=round(e2e_c, 3), candidate_us=round(e2e_w, 3),
                                            reduction=round(1 - e2e_w/e2e_c, 4), pass_=bool(e2e_w <= 0.85*e2e_c)),
        "conv_prep_reduction_ge_70pct": dict(control_us=round(pc, 3), candidate_us=round(pw, 3),
                                             reduction=round(1 - pw/pc, 4) if pc else None,
                                             pass_=bool(pc and pw <= 0.30*pc)),
        "p95_candidate_le_control": dict(control_us=round(p95_c, 3), candidate_us=round(p95_w, 3),
                                         pass_=bool(p95_w <= p95_c)),
    }
    stages = [k for k in cs if k not in ("test_index", "label", "prediction")]
    table = {k: dict(control=stats(cs[k]*us), candidate=stats(ws[k]*us),
                     paired_saved_us=stats((cs[k]-ws[k])*us)) for k in stages}
    report = dict(backend=c["backend"], policy=policy, gated=gated,
                  note=("host emulation: timings are not ZedBoard figures" if c["backend"] == "host"
                        else "ZedBoard"),
                  control_run=c_dir.name, candidate_run=w_dir.name, pairing_checks=same,
                  traffic_criterion_kib_per_image=TRAFFIC_KIB[policy],
                  traffic_source="RTL trace evidence for the bitstream's design commit (not a board counter)",
                  targets=targets, correct=dict(control=c["passes"]["board"]["correct"],
                                                candidate=w["passes"]["board"]["correct"]),
                  job_ext_ctrl=dict(control=c["passes"]["board"]["job_ext_ctrl"],
                                    candidate=w["passes"]["board"]["job_ext_ctrl"]),
                  microseconds=table)
    write(out, report)
    for name, t in targets.items():
        print(f"{policy} {name}: {'PASS' if t['pass_'] else 'FAIL'}{'' if gated else ' (not gated)'} {t}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control_run", type=Path, help="run.py output with --wg off")
    parser.add_argument("candidate_run", type=Path, help="run.py output with --wg on")
    parser.add_argument("out", type=Path, help="pair report JSON to write")
    parser.add_argument("--policy", choices=sorted(D2), required=True, help="D2 policy of both runs")
    args = parser.parse_args()
    result = pair(args.control_run.resolve(), args.candidate_run.resolve(), args.out.resolve(), args.policy)
    if result["backend"] == "board" and result["gated"]:
        sys.exit(any(not t["pass_"] for t in result["targets"].values()))
