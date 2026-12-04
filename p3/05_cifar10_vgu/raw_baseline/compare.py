"""Pair raw/VGU runs at one DMA setting, or off/on runs of one dispatch mode."""
import argparse
import csv
from pathlib import Path

import numpy as np

from build import WORKLOAD, read, write
from run import TIMER_HZ, stats


def samples(run_dir):
    with (run_dir/"samples.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([int(r[k]) for r in rows], dtype=np.float64) for k in rows[0]}


def compare(g_dir, v_dir, out, dma_ab=False):
    g, v = read(g_dir/"summary.json"), read(v_dir/"summary.json")
    same = {k: g.get(k) == v.get(k) for k in ("backend", "executable_sha256", "firmware_sha256",
            "model_sha256", "inputs", "gemm_options", "bitstream_sha256", "xsa_sha256",
            "warmup_images", "timer_hz", "completion")}
    if dma_ab:
        same["gemm_options"] = (g["gemm_options"] == dict(a_broadcast=False, trim_k=False, dma_pipe=False)
                                and v["gemm_options"] == dict(a_broadcast=False, trim_k=True, dma_pipe=True))
        same["modes"] = g["mode"] == v["mode"]
    else:
        same["modes"] = (g.get("mode"), v.get("mode")) == ("raw", "vgu")
    same["logits_argmax"] = all(
        g["passes"]["board"]["parity"][f"board.{key}.bin"] == v["passes"]["board"]["parity"][f"board.{key}.bin"]
        for key in ("logits", "argmax"))
    same["both_pass"] = g.get("result") == v.get("result") == "PASS"
    g_diag = g["passes"]["diagnostic"]["parity"]
    v_diag = v["passes"]["diagnostic"]["parity"]
    common = sorted(g_diag.keys() & v_diag.keys())
    # VGU substitutes packed spans for four conv accumulators. The remaining
    # 11 boundaries are common, including pooled inputs, flatten and fc10.
    required = {"diagnostic." + t["boundary"] + ".bin"
                for t in read(WORKLOAD/"reports/derived.json")["tensors"]}
    if not dma_ab:
        required -= {f"diagnostic.conv{n}.acc.bin" for n in range(1, 5)}
    elif g["mode"] == "vgu":
        for n in range(1, 5):
            required.remove(f"diagnostic.conv{n}.acc.bin")
            required.add(f"diagnostic.conv{n}.packed_c8")
    same["diagnostic_tensors"] = set(common) == required and all(g_diag[k] == v_diag[k] for k in common)
    gs, vs = samples(g_dir), samples(v_dir)
    same["image_order"] = bool(np.array_equal(gs["test_index"], vs["test_index"]))
    same["labels"] = bool(np.array_equal(gs["label"], vs["label"]))
    same["predictions"] = bool(np.array_equal(gs["prediction"], vs["prediction"]))
    bad = [k for k, ok in same.items() if not ok]
    if bad:
        raise ValueError(f"run pairing failed: {', '.join(bad)}")
    us = 1e6 / TIMER_HZ
    if dma_ab:
        fields = [k for k in gs if k not in ("test_index", "label", "prediction")]
        timing = {k: dict(off=stats(gs[k]*us), on=stats(vs[k]*us),
                          paired_saved_us=stats((gs[k]-vs[k])*us)) for k in fields}
        write(out, dict(backend=g["backend"], mode=g["mode"], off_run=str(g_dir), on_run=str(v_dir),
                        units="microseconds on recorded backend", pairing_checks=same,
                        diagnostic_tensors=common, stages=timing))
        print(f"{g['backend']} {g['mode']}: matched off/on pair")
        return
    # P: mean raw post time of the layers the VGU takes over (A-05).
    convs = [a["layer"] for a in read(g_dir/"build.json")["allocation"] if a["post"] != "raw_int32"]
    p = float(sum(gs[c+".post"].mean() for c in convs) * us)
    cpu_g, cpu_v = float(gs["cpu"].mean()*us), float(vs["cpu"].mean()*us)
    e2e_g, e2e_v = float(gs["e2e"].mean()*us), float(vs["e2e"].mean()*us)
    p95_g = float(np.percentile(gs["e2e"], 95)*us)
    p95_v = float(np.percentile(vs["e2e"], 95)*us)
    targets = {
        "cpu_reduction_ge_0.50P": dict(value_us=round(cpu_g - cpu_v, 3), limit_us=round(0.5*p, 3),
                                       pass_=bool(cpu_g - cpu_v >= 0.5*p)),
        "e2e_reduction_ge_0.25P": dict(value_us=round(e2e_g - e2e_v, 3), limit_us=round(0.25*p, 3),
                                       pass_=bool(e2e_g - e2e_v >= 0.25*p)),
        "p95_v_le_p95_g": dict(g_us=round(p95_g, 3), v_us=round(p95_v, 3), pass_=bool(p95_v <= p95_g)),
    }
    stages = [k for k in gs if k not in ("test_index", "label", "prediction")]
    table = {}
    for k in stages:
        gm, vm = gs[k].mean(), vs[k].mean()
        table[k] = dict(g=stats(gs[k]*us), v=stats(vs[k]*us),
                        v_over_g=round(float(vm/gm), 4) if gm else None)
    report = dict(backend=g["backend"], note=("host emulation: timings are not ZedBoard figures"
                                              if g["backend"] == "host" else "ZedBoard"),
                  g_run=str(g_dir), v_run=str(v_dir), pairing_checks=same, diagnostic_tensors=common,
                  P_us=round(p, 3), targets=targets, microseconds=table,
                  correct=dict(g=g["passes"]["board"]["correct"], v=v["passes"]["board"]["correct"]))
    write(out, report)
    for name, t in targets.items():
        print(f"{name}: {'PASS' if t['pass_'] else 'FAIL'} {t}")
    print(f"P = {p:.3f} us; V/G e2e = {table['e2e']['v_over_g']}, cpu = {table['cpu']['v_over_g']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_run", type=Path)
    parser.add_argument("vgu_run", type=Path)
    parser.add_argument("out", type=Path, help="comparison JSON to write")
    parser.add_argument("--dma-ab", action="store_true", help="compare the same mode, options off then on")
    args = parser.parse_args()
    compare(args.raw_run.resolve(), args.vgu_run.resolve(), args.out.resolve(), args.dma_ab)
