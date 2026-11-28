"""Compare a raw (G) and a VGU (V) run of the same build against the Gate 2 (A-05) targets."""
import argparse
import csv
from pathlib import Path

import numpy as np

from build import read, write
from run import TIMER_HZ, stats


def samples(run_dir):
    with (run_dir/"samples.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([int(r[k]) for r in rows], dtype=np.float64) for k in rows[0]}


def compare(g_dir, v_dir, out):
    g, v = read(g_dir/"summary.json"), read(v_dir/"summary.json")
    same = {k: g.get(k) == v.get(k) for k in ("backend", "executable_sha256", "firmware_sha256",
            "model_sha256", "inputs", "gemm_options", "bitstream_sha256", "warmup_images")}
    same["modes"] = (g.get("mode"), v.get("mode")) == ("raw", "vgu")
    same["both_pass"] = g.get("result") == v.get("result") == "PASS"
    gs, vs = samples(g_dir), samples(v_dir)
    same["image_order"] = bool(np.array_equal(gs["test_index"], vs["test_index"]))
    same["predictions"] = bool(np.array_equal(gs["prediction"], vs["prediction"]))
    bad = [k for k, ok in same.items() if not ok]
    if bad:
        raise ValueError(f"runs are not a same-build G/V pair: {', '.join(bad)}")
    us = 1e6 / TIMER_HZ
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
                  g_run=str(g_dir), v_run=str(v_dir), pairing_checks=same,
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
    args = parser.parse_args()
    compare(args.raw_run.resolve(), args.vgu_run.resolve(), args.out.resolve())
