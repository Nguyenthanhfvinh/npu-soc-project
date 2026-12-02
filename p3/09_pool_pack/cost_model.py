"""C1 traffic, cycle and saving model for the shipping configuration (VGU, D2 on, WG on).

  python -B p3/09_pool_pack/cost_model.py [--json]

Reuses the A1 calibration (p3/06_upgrade_profile/estimate.py: board anchors, work units, fitted
scale) without changing it, and the measured PL cycles of the shipping control:
  * conv1..conv4 VGU+WG with TRIM_K and DMA_PIPE (EXT_CTRL 0xEC): B2 subsystem totals, ideal and
    stalled HP0 (p3/08_window_gen/reports/B2_RESULTS.md);
  * fc10 raw with both DMA options (0x0C): p3/07_gemm_trace/hp0_{nominal,stalled}.csv.
Store service follows the D2-on trace: a 64-byte VGU tile store costs 24 nominal / 32 stalled
cycles (store_next / 255 tiles), i.e. g + b*beats with (g, b) = (16, 1) and (16, 2). The pooled
datapath is charged g + b*beats per emitted command, SILENT clocks per non-emitting WRITE_C stage
and DRAIN clocks per tile for the row-buffer read-modify-write tail. Everything here is a model;
board time replaces it at the final gate.
"""
import argparse
import csv
import importlib.util
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import golden as G  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A1 = load("a1_estimate", ROOT / "p3/06_upgrade_profile/estimate.py")

# Measured shipping-control PL cycles (ideal, stalled).
PL_SHIPPING = {"conv1": (46592, 53273), "conv2": (119776, 134259), "conv3": (59376, 66622),
               "conv4": (97776, 112850)}
STORE = {"ideal": (16, 1), "stalled": (16, 2)}   # (g, b) for one write command
SILENT, DRAIN = 2, 3
POOLED = {"conv2": G.CIFAR_POOLS["pool1"][0], "conv4": G.CIFAR_POOLS["pool2"][0]}
TARGETS = dict(e2e_fraction=0.02, arm_fraction=0.75, hp0_bytes=18432)


def fc_cycles():
    out = []
    for f in ("hp0_nominal", "hp0_stalled"):
        rows = csv.DictReader(open(ROOT / f"p3/07_gemm_trace/{f}.csv", encoding="utf-8"))
        out.append(next(int(r["cycles"]) for r in rows if r["job"] == "cifar_fc10_raw_dma"))
    return tuple(out)


def unit_scale(cal, rows, u, q, fixed):
    base = A1.units(rows, "mnist_raw", u, q)
    return (cal["cnn"][2] - 2*fixed) / sum(sum(t.values()) for t in base.values())


def store_cycles(tiles, ddr):
    g, b = STORE[ddr]
    return tiles * (g + 8*b)


def pooled_store_cycles(pg, ddr):
    g, b = STORE[ddr]
    _, st = G.pool_job(__import__("numpy").zeros((pg.hout, pg.wout, pg.n), "int8"), pg)
    emit = sum(g + b*(c[2] // 8) for c in st.commands)
    return emit + SILENT*st.silent_tiles + DRAIN*st.tiles, st


def scenario(ddr, u, q, fixed, zero_copy):
    cal, rows = A1.calibration(), A1.source_counts()
    scale = unit_scale(cal, rows, u, q, fixed)
    units = A1.units(rows, "cifar_vgu", u, q)
    mmio = 2*u                                   # one uncached CSR write or read, A1 convention
    arm = {}
    for k in ("conv1", "conv2", "conv3", "conv4"):
        t = units[k]
        src = rows[k]["source_bytes"]
        arm[k] = dict(stage=(1+u)*src/8*scale,    # WG-S-02 compact copy replaces the pack loops
                      wg_cfg=2*mmio*scale, unpack=t["unpack"]*scale, pool=t["pool"]*scale,
                      vgu_cfg=t["extra_cfg"]*scale, launch=fixed)
    arm["fc10"] = dict(fc_pack=units["fc10"]["fc_pack"]*scale, head=units["fc10"]["head"]*scale,
                       launch=fixed)
    col = 0 if ddr == "ideal" else 1
    pl_cyc = {k: v[col] for k, v in PL_SHIPPING.items()}
    pl_cyc["fc10"] = fc_cycles()[col]
    base_us = sum(sum(v.values()) for v in arm.values()) + 0.01*sum(pl_cyc.values())
    # C: remove unpack + pool on the pooled layers, add the pool geometry write/readback, copy
    # the 2,048-byte pool2 tensor from uncached C into the cached activation before FC pack.
    removed = sum(arm[k]["unpack"] + arm[k]["pool"] for k in POOLED)
    added = 2*2*mmio*scale + (1+u)*2048/8*scale
    handoff = arm["conv3"]["stage"] if zero_copy else 0.0
    pl_old, pl_new, detail = 0, 0, {}
    for k, pg in POOLED.items():
        old = store_cycles(pg.mt*pg.nt, ddr)
        new, st = pooled_store_cycles(pg, ddr)
        pl_old, pl_new = pl_old + old, pl_new + new
        detail[k] = dict(old_store_cycles=old, new_store_cycles=new, commands=len(st.commands),
                         silent_tiles=st.silent_tiles, old_c_bytes=pg.vgu_span_bytes,
                         new_c_bytes=pg.span_bytes)
    pl_saved_us = 0.01*(pl_old - pl_new)
    saved = removed - added + handoff + pl_saved_us
    pooled_arm = removed
    return dict(ddr=ddr, u=u, fixed_us=fixed, zero_copy=zero_copy, unit_scale_us=scale,
                baseline_us=base_us, pl_us=0.01*sum(pl_cyc.values()), arm_us=arm,
                c=dict(arm_removed_us=removed, arm_added_us=added, handoff_us=handoff,
                       pl_store_saved_us=pl_saved_us, saved_us=saved,
                       e2e_fraction=saved/base_us, speedup=base_us/(base_us - saved),
                       pooled_layer_arm_us=pooled_arm,
                       pooled_layer_arm_fraction_removed=(removed - added)/pooled_arm,
                       hp0_bytes_saved=sum(d["old_c_bytes"] - d["new_c_bytes"]
                                           for d in detail.values()),
                       layers=detail))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cal = A1.calibration()
    half = cal["mlp"][2] / 4
    central = {zc: scenario("stalled", 4, 8, half, zc) for zc in (False, True)}
    sweep = [scenario(d, u, 8, f, zc) for d, u, f, zc in
             itertools.product(("ideal", "stalled"), (2, 8), (0, 2*half), (False, True))]
    rng = {zc: [min(s["c"]["e2e_fraction"] for s in sweep if s["zero_copy"] == zc),
                max(s["c"]["e2e_fraction"] for s in sweep if s["zero_copy"] == zc)]
           for zc in (False, True)}
    base_rng = [min(s["baseline_us"] for s in sweep), max(s["baseline_us"] for s in sweep)]
    out = dict(targets=TARGETS, central=central, e2e_fraction_range=rng, baseline_range_us=base_rng)
    if a.json:
        print(json.dumps(out, indent=1, default=float))
        return
    for zc, r in central.items():
        c = r["c"]
        print(f"zero_copy={zc}: baseline {r['baseline_us']:.1f} us (PL {r['pl_us']:.1f}), "
              f"saved {c['saved_us']:.1f} us = {100*c['e2e_fraction']:.2f}% "
              f"(ARM -{c['arm_removed_us']:.1f} +{c['arm_added_us']:.1f}, handoff {c['handoff_us']:.1f}, "
              f"store {c['pl_store_saved_us']:.1f}), pooled-layer ARM removed "
              f"{100*c['pooled_layer_arm_fraction_removed']:.1f}%, HP0 -{c['hp0_bytes_saved']} B")
        for k, d in c["layers"].items():
            print("   ", k, d)
    print("e2e fraction range over A1 sweep:", {k: [round(100*x, 2) for x in v] for k, v in rng.items()})
    print("baseline range us:", [round(x, 1) for x in base_rng])


if __name__ == "__main__":
    main()
