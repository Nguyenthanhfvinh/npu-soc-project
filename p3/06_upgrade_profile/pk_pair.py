"""Pair a pool/pack control (PK off) with its candidate (PK on) at one DMA and WG setting.

Both runs come from run.py with the same build, bitstream, VGU mode, --dma-options and --wg; only
--pk differs. Gate C C-D10 gates one pair: D2 on, WG on. Every other pair is reported only.
Lead decision of 6 December 2026 on C2 note O5: the pooled-layer ARM time criterion is gated on the
with_consumer_prep accounting, which also charges the candidate for the change in the next
convolution's prep timer (pool1 staging). The as_charged figure is reported for information only.
HP0 bytes are not observable through the PL counters; the lead accepted the RTL trace of the
bitstream's design commit as their evidence, so the expected saving is reported with that source.
A pairing failure raises. A gated board pair that misses any decided gate exits nonzero (FAIL);
a gated board pair that meets every decided gate is PASS.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"05_cifar10_vgu/raw_baseline"))
from build import WORKLOAD, read, write  # noqa: E402
from run import DMA_PAIR, PK_EN_BIT, TIMER_HZ, WG_EN_BIT, pk_layers, stats  # noqa: E402
from wg_pair import CORRECT, D2, samples  # noqa: E402

# Sources at b60ff17, recorded in p3/09_pool_pack/reports/C_SYSQUAL.md section 2.
FIRMWARE_SHA256 = "21c16cd83ee79ebf5f2b6392cafe370a0b2fb7da331b7ab45f1accd56d214a8c"
MODEL_SHA256 = "ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2"
GATED = ("on", "on")                            # C-D10: D2 on, WG on
PASSES = ("diagnostic", "board")


def expected_ext(alloc, pooled, policy, wg, pk):
    """EXT_CTRL word of every job: DMA pair | VGU+RELU | WG on convolutions | PK on pooled layers."""
    return [(DMA_PAIR if policy == "on" else 0) | int(a["vgu_mode_bits"], 16) |
            (WG_EN_BIT if wg == "on" and a["post"].startswith("vgu") else 0) |
            (PK_EN_BIT if pk and a["layer"] in pooled else 0) for a in alloc]


def ext_words(run, pas):
    return [int(v, 16) for v in run["passes"][pas]["job_ext_ctrl"]]


def pair(c_dir, p_dir, out, policy, wg):
    c, p = read(c_dir/"summary.json"), read(p_dir/"summary.json")
    alloc = read(c_dir/"build.json")["allocation"]
    contract = read(WORKLOAD/"reports/derived.json")
    gold = read(WORKLOAD/"reports/goldens.json")
    pooled = pk_layers(contract, "on")           # {"conv2": "pool1.out", "conv4": "pool2.out"}
    convs = [a["layer"] for a in alloc if a["post"].startswith("vgu")]
    same = {k: c.get(k) is not None and c.get(k) == p.get(k) for k in (
        "backend", "mode", "executable_sha256", "firmware_sha256", "model_sha256", "inputs",
        "gemm_options", "dma_policy", "warmup_images", "timer_hz", "completion")}
    for key in ("bitstream_sha256", "xsa_sha256"):
        same[key] = c.get(key) == p.get(key) and (c.get("backend") == "host" or bool(c.get(key)))
    same["known_backend"] = c.get("backend") in ("host", "board")
    same["both_pass"] = c.get("result") == p.get("result") == "PASS"
    same["vgu_mode"] = c.get("mode") == p.get("mode") == "vgu"
    same["dma_policy_fixed"] = c.get("dma_policy") == p.get("dma_policy") == policy
    same["d2_readback"] = c.get("gemm_options") == p.get("gemm_options") == D2[policy]
    same["pinned_firmware"] = c.get("firmware_sha256") == FIRMWARE_SHA256
    same["pinned_model"] = c.get("model_sha256") == MODEL_SHA256 == gold["int8_sha256"]
    same["allocation"] = alloc == read(p_dir/"build.json")["allocation"]
    for run, name, pk in ((c, "control_pk_off", False), (p, "candidate_pk_on", True)):
        want = expected_ext(alloc, pooled, policy, wg, pk)
        # Exact words: a wrong PK bit and any other changed bit both fail here.
        same[name] = all(ext_words(run, pas) == want for pas in PASSES)
    same["ext_except_pk"] = all([v & ~PK_EN_BIT for v in ext_words(c, pas)] ==
                                [v & ~PK_EN_BIT for v in ext_words(p, pas)] for pas in PASSES)
    for pas in PASSES:
        count = len(gold["test_indices"][pas])
        same[f"{pas}_samples"] = all(r["passes"][pas]["samples"] == count for r in (c, p))
    for k in ("logits", "argmax"):
        name = f"board.{k}.bin"
        a, b = (r["passes"]["board"]["parity"].get(name) for r in (c, p))
        same[f"{k}_identical"] = a is not None and a == b
        same[f"{k}_frozen"] = a is not None and a["sha256"] == gold["files"][name]["sha256"]
    # C2 note O6: the pooled layers' packed span and unpooled tensor never reach DDR with PK on.
    c_diag, p_diag = (r["passes"]["diagnostic"]["parity"] for r in (c, p))
    full = {f"diagnostic.{t['boundary']}.bin" for t in contract["tensors"]
            if t["boundary"] not in {l+".acc" for l in convs}}
    full |= {f"diagnostic.{l}.packed_c8" for l in convs}
    absent = {f"diagnostic.{l}.{s}" for l in pooled for s in ("packed_c8", "out.bin")}
    same["control_diagnostic_set"] = set(c_diag) == full
    same["candidate_diagnostic_set"] = set(p_diag) == full - absent
    same["diagnostic_tensors"] = bool(p_diag) and all(c_diag.get(k) == v for k, v in p_diag.items())
    cs, ps = samples(c_dir), samples(p_dir)
    same["image_count"] = len(cs["test_index"]) == len(ps["test_index"]) == 1000
    same["columns"] = list(cs) == list(ps)
    same["frozen_image_order"] = cs["test_index"].tolist() == gold["test_indices"]["board"]
    for k in ("test_index", "label", "prediction"):
        same[k] = bool(np.array_equal(cs[k], ps[k]))
    same["correct_771"] = all(
        r["passes"]["board"]["correct"] == CORRECT == int((s["label"] == s["prediction"]).sum())
        for r, s in ((c, cs), (p, ps)))
    bad = [k for k, ok in same.items() if not ok]
    if bad:
        raise ValueError(f"PK pairing failed: {', '.join(bad)}")

    us = 1e6 / TIMER_HZ
    e2e_c, e2e_p = float(cs["e2e"].mean()*us), float(ps["e2e"].mean()*us)
    p95_c, p95_p = (float(np.percentile(s["e2e"], 95)*us) for s in (cs, ps))
    pooled_c, pooled_p = (float(sum(s[f"{l}.{k}"] for l in pooled for k in ("post", "pool")).mean()*us)
                          for s in (cs, ps))
    # O5: the pool1 staging copy is charged to the next convolution's prep timer, which the
    # post+pool sum misses. The second figure charges that prep change to the candidate.
    layers = [a["layer"] for a in alloc]
    consumers = [layers[layers.index(l)+1] for l in pooled]
    prep_delta = float(sum(ps[f"{l}.prep"] - cs[f"{l}.prep"] for l in consumers if l in convs).mean()*us)
    gated = (policy, wg) == GATED

    def target(control, candidate, limit, gate):
        return dict(control_us=round(control, 3), candidate_us=round(candidate, 3),
                    reduction=round(1 - candidate/control, 4) if control else None,
                    met=bool(control > 0 and candidate <= limit*control), gate=gate)

    targets = {
        "mean_e2e_reduction_ge_2pct": target(e2e_c, e2e_p, 0.98, "DECIDED"),
        "p95_candidate_le_control": target(p95_c, p95_p, 1.0, "DECIDED"),
        "pooled_arm_reduction_ge_75pct_as_charged": target(pooled_c, pooled_p, 0.25, "INFORMATION"),
        "pooled_arm_reduction_ge_75pct_with_consumer_prep":
            target(pooled_c, pooled_p + prep_delta, 0.25, "DECIDED")}
    jobs = {j["layer"]: j for j in contract["gemm"]}
    saved = sum(jobs[l]["c_bytes_vgu"] - jobs[l]["M"]*jobs[l]["N"]//4 for l in pooled)
    if c["backend"] != "board" or not gated:
        verdict = "NOT_GATED"
    elif not all(t["met"] for t in targets.values() if t["gate"] == "DECIDED"):
        verdict = "FAIL"
    else:
        verdict = "PASS"
    stages = [k for k in cs if k not in ("test_index", "label", "prediction")]
    report = dict(
        backend=c["backend"], policy=policy, wg=wg, gated=gated, verdict=verdict,
        note=("host emulation: timings are not ZedBoard figures" if c["backend"] == "host" else "ZedBoard"),
        control_run=c_dir.name, candidate_run=p_dir.name, pairing_checks=same, targets=targets,
        decisions=dict(o5="with_consumer_prep gated, as_charged information (lead, 2026-12-06)",
                       hp0="RTL trace accepted as byte evidence (lead, 2026-12-06)"),
        hp0_write_saving=dict(expected_bytes_per_image=saved, status="RTL_TRACE_ACCEPTED",
                              source="RTL trace of the bitstream's design commit (not a board counter)"),
        correct=dict(control=c["passes"]["board"]["correct"], candidate=p["passes"]["board"]["correct"]),
        job_ext_ctrl=dict(control=c["passes"]["board"]["job_ext_ctrl"],
                          candidate=p["passes"]["board"]["job_ext_ctrl"]),
        omitted_diagnostics=sorted(absent),
        microseconds={k: dict(control=stats(cs[k]*us), candidate=stats(ps[k]*us),
                              paired_saved_us=stats((cs[k]-ps[k])*us)) for k in stages})
    write(out, report)
    for name, t in targets.items():
        print(f"D2 {policy} WG {wg} {name}: {'met' if t['met'] else 'missed'} "
              f"[{t['gate'] if gated else 'not gated'}] {t}")
    print(f"verdict: {verdict}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control_run", type=Path, help="run.py output with --pk off")
    parser.add_argument("candidate_run", type=Path, help="run.py output with --pk on")
    parser.add_argument("out", type=Path, help="pair report JSON to write")
    parser.add_argument("--policy", choices=sorted(D2), required=True, help="D2 policy of both runs")
    parser.add_argument("--wg", choices=("off", "on"), required=True, help="WG setting of both runs")
    args = parser.parse_args()
    result = pair(args.control_run.resolve(), args.candidate_run.resolve(), args.out.resolve(),
                  args.policy, args.wg)
    sys.exit(result["verdict"] == "FAIL")
