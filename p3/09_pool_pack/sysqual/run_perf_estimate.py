"""Phase C system qualification: simulated PL cycles, HP0 bytes (-18,432 B/image), and modeled ARM.

Profiles full-shape CIFAR-10 (conv1..conv4 + fc10, frozen diagnostic image 0) on
zedboard_npu_subsys_v under both ideal (RD_LAT=1) and stalled (RD_LAT=16, qualification LFSR,
b_delay=6) AXI memory models, comparing C off (pk_en=0) vs C on (pk_en=1) across:
  - Shipping cell: VGU, WG on, D2 on  (primary Gate C-D10 pair)
  - D2-off cell:   VGU, WG on, D2 off (informational per C-D10)
  - WG-off cell:   VGU, WG off, D2 on (informational)

Checks:
  - Exact -18,432 B/image HP0 reduction (conv2: 16,384 -> 4,096 B; conv4: 8,192 -> 2,048 B)
  - Explicit check and report of ANY layer whose simulated PL cycles increase with C on
  - Byte-exact output spans against frozen diagnostic image 0
  - Modeled ARM time and modeled end-to-end latency using the A1/C1 calibrated work model
    (explicitly labeled as a MODEL, NOT board measurement). Board latency, P95 and ARM wall-clock
    remain NOT_RUN.
"""
import argparse
import itertools
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CIFAR = ROOT / "p3" / "05_cifar10_vgu"
A1 = ROOT / "p3" / "06_upgrade_profile"
B_SYSQUAL = ROOT / "p3" / "08_window_gen" / "sysqual"

sys.path.insert(0, str(A1))
sys.path.insert(0, str(CIFAR))
sys.path.insert(0, str(CIFAR / "qual"))
sys.path.insert(0, str(HERE))

import estimate as a1_est  # noqa: E402
from layer_cosim import conv_weights, im2col, load_reference, pack_abi10, tables, vgu_tiles  # noqa: E402
from sim_common import compile_sim, pack_b_only, pack_pk_geom, pack_wg_geom, run_sim_jobs, sim_path  # noqa: E402

CONVS = ("conv1", "conv2", "conv3", "conv4")
POOLED = {"conv2": "pool1.out", "conv4": "pool2.out"}
LAYER_INPUT = {"conv1": "input", "conv2": "conv1.out", "conv3": "pool1.out", "conv4": "conv3.out"}
LAYER_GEOM = {
    "conv1": (32, 32, 3, 1),
    "conv2": (32, 32, 16, 1),
    "conv3": (16, 16, 16, 1),
    "conv4": (16, 16, 32, 1),
}

CELL_PAIRS = (
    ("d2on_wgon",  0x0c, True),   # shipping cell (primary Gate C-D10)
    ("d2off_wgon", 0x00, True),   # D2-off (informational per C-D10)
    ("d2on_wgoff", 0x0c, False),  # WG-off (informational)
)


def build_profile_jobs(ref, out, sim):
    _, gold = load_reference(ref)
    with np.load(CIFAR / "artifacts" / "int8.npz") as archive:
        model = dict(archive)

    jdir = out / "jobs"
    jdir.mkdir(parents=True)
    zero_tab = jdir / "zero.tab"
    zero_tab.write_text("00000000\n" * 96, encoding="utf-8")

    lines = []
    expected = {}

    def add_job(tag, m, n, k, ext, wg_geom, pk_geom, ab, bb, tab_path, exp_bytes):
        data = jdir / f"{tag}.bin"
        data.write_bytes(ab + bb)
        out_hex = jdir / f"{tag}.out"
        lines.append(
            f"{tag} {m} {n} {k} {ext:x} {wg_geom:x} {pk_geom:x} {len(ab)} {len(bb)} "
            f"{sim_path(data, sim)} {sim_path(tab_path, sim)} {sim_path(out_hex, sim)}\n"
        )
        expected[tag] = exp_bytes

    for lname in CONVS:
        h, w, cin, pad = LAYER_GEOM[lname]
        x = gold[LAYER_INPUT[lname]][0]
        b = conv_weights(model[lname + ".w"])
        m, k, n = h * w, 9 * cin, b.shape[1]
        ab_abi, bb = pack_abi10(im2col(x), b)
        ab_wg = np.ascontiguousarray(x, dtype=np.int8).tobytes()
        tab = jdir / f"{lname}.tab"
        tab.write_text(tables(model, lname, n), encoding="utf-8")

        exp_vgu = vgu_tiles(gold[lname + ".out"][0], m, n)
        exp_pk = np.ascontiguousarray(gold[POOLED[lname]][0], dtype=np.int8).tobytes() if lname in POOLED else None

        for cname, dma, wg in CELL_PAIRS:
            geom = pack_wg_geom(w, h, cin, pad) if wg else 0
            ab = ab_wg if wg else ab_abi
            # PK off
            ext_off = dma | 0x60 | (0x80 if wg else 0)
            add_job(f"{lname}_{cname}_pkoff", m, n, k, ext_off, geom, 0, ab, bb, tab, exp_vgu)
            # PK on (only pooled layers have pk_en=1; non-pooled layers run with pk_en=0)
            if lname in POOLED:
                ext_on = ext_off | 0x100
                pgeom = pack_pk_geom(w, h, 0)
                add_job(f"{lname}_{cname}_pkon", m, n, k, ext_on, geom, pgeom, ab, bb, tab, exp_pk)

    # fc10 (raw, WG off, PK off, D2 off and D2 on)
    flat = gold["flatten"][0].reshape(1, -1)
    ab_fc, bb_fc = pack_abi10(flat, model["fc10.w"])
    g_fc = np.zeros((8, 16), dtype="<i4")
    g_fc[:1, :10] = gold["fc10.acc"][0].reshape(1, 10)
    exp_fc = g_fc.reshape(1, 8, 2, 8).transpose(0, 2, 1, 3).tobytes()
    for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
        add_job(f"fc10_{d2_name}", 1, 10, flat.shape[1], dma, 0, 0, ab_fc, bb_fc, zero_tab, exp_fc)

    jobs_txt = out / "jobs.txt"
    jobs_txt.write_text("".join(lines), encoding="utf-8")
    return jobs_txt, expected


def summarize_pairs(metrics):
    out = {}
    slowdowns = []
    for cname, dma, _wg in CELL_PAIRS:
        d2_key = "d2on" if dma else "d2off"
        pair = {}
        for pk_tag in ("pkoff", "pkon"):
            layers = {}
            tot_cyc = tot_a = tot_b = tot_c = tot_wr = 0
            for lname in CONVS:
                jtag = f"{lname}_{cname}_pkon" if (pk_tag == "pkon" and lname in POOLED) else f"{lname}_{cname}_pkoff"
                m = metrics[jtag]
                layers[lname] = m
                tot_cyc += m["total"]
                tot_a += m["bytes_a"]
                tot_b += m["bytes_b"]
                tot_c += m["bytes_c"]
                tot_wr += m["wr"]
            fc = metrics[f"fc10_{d2_key}"]
            layers["fc10"] = fc
            tot_cyc += fc["total"]
            tot_a += fc["bytes_a"]
            tot_b += fc["bytes_b"]
            tot_c += fc["bytes_c"]
            tot_wr += fc["wr"]
            pair[pk_tag] = {
                "layers": layers,
                "per_image": {
                    "pl_cycles": tot_cyc,
                    "pl_us_at_100mhz": round(tot_cyc * 0.01, 2),
                    "wr_cyc": tot_wr,
                    "bytes_a": tot_a,
                    "bytes_b": tot_b,
                    "bytes_c": tot_c,
                    "total_hp0_bytes": tot_a + tot_b + tot_c,
                },
            }

        # Check exact -18,432 B/image and detect any slower layer.
        ctrl = pair["pkoff"]["per_image"]
        cand = pair["pkon"]["per_image"]
        saved_total = ctrl["total_hp0_bytes"] - cand["total_hp0_bytes"]
        saved_c = ctrl["bytes_c"] - cand["bytes_c"]
        if saved_total != 18432 or saved_c != 18432:
            raise ValueError(f"{cname}: HP0 byte delta mismatch (total={saved_total}, c={saved_c}, exp=18432)")

        layer_deltas = {}
        for lname in (*CONVS, "fc10"):
            c_off = pair["pkoff"]["layers"][lname]
            c_on = pair["pkon"]["layers"][lname]
            d_cyc = c_on["total"] - c_off["total"]
            d_wr = c_on["wr"] - c_off["wr"]
            d_bytes_c = c_on["bytes_c"] - c_off["bytes_c"]
            slower = d_cyc > 0
            if slower:
                slowdowns.append({"cell": cname, "layer": lname, "delta_cycles": d_cyc})
            layer_deltas[lname] = {
                "cyc_off": c_off["total"],
                "cyc_on": c_on["total"],
                "delta_cyc": d_cyc,
                "slower": slower,
                "wr_cyc_off": c_off["wr"],
                "wr_cyc_on": c_on["wr"],
                "delta_wr_cyc": d_wr,
                "bytes_c_off": c_off["bytes_c"],
                "bytes_c_on": c_on["bytes_c"],
                "delta_bytes_c": d_bytes_c,
            }

        pair["comparison"] = {
            "hp0_bytes_saved": saved_total,
            "hp0_c_bytes_saved": saved_c,
            "exact_18432_target_met": (saved_total == 18432),
            "pl_cycles_delta": cand["pl_cycles"] - ctrl["pl_cycles"],
            "pl_us_delta": round((cand["pl_cycles"] - ctrl["pl_cycles"]) * 0.01, 2),
            "per_layer_deltas": layer_deltas,
        }
        out[cname] = pair
    return out, slowdowns


def compute_modeled_arm_and_e2e(sim_results):
    """Calibrated A1/C1 Cortex-A9 work model (MODELED ARM TIME — NOT measured board time)."""
    cal = a1_est.calibration()
    rows = a1_est.source_counts()
    half_job = cal["mlp"][2] / 4.0

    def eval_arm(u, q, fixed):
        base_units = a1_est.units(rows, "mnist_raw", u, q)
        scale = (cal["cnn"][2] - 2.0 * fixed) / sum(sum(t.values()) for t in base_units.values())
        units = a1_est.units(rows, "cifar_vgu", u, q)
        mmio = 2 * u
        arm = {}
        for k in CONVS:
            t = units[k]
            src = rows[k]["source_bytes"]
            arm[k] = {
                "stage": (1 + u) * src / 8.0 * scale,
                "wg_cfg": 2 * mmio * scale,
                "unpack": t["unpack"] * scale,
                "pool": t["pool"] * scale,
                "vgu_cfg": t["extra_cfg"] * scale,
                "launch": fixed,
            }
        arm["fc10"] = {
            "fc_pack": units["fc10"]["fc_pack"] * scale,
            "head": units["fc10"]["head"] * scale,
            "launch": fixed,
        }
        arm_ctrl_total = sum(sum(v.values()) for v in arm.values())
        pooled_removed = sum(arm[k]["unpack"] + arm[k]["pool"] for k in ("conv2", "conv4"))
        # C-D8/C-D9: 2 x PK_GEOM write+readback + bulk 64-bit copy of 2,048 B pool2 before FC pack.
        # Note: conv2 -> conv3 WG copy (4,096 B) is already charged to conv3.stage in WG-S-02 (unchanged).
        pk_added = 2 * 2 * mmio * scale + (1 + u) * (2048.0 / 8.0) * scale
        arm_cand_total = arm_ctrl_total - pooled_removed + pk_added
        return {
            "scale_us_per_unit": round(scale, 6),
            "arm_ctrl_total_us": round(arm_ctrl_total, 2),
            "arm_cand_total_us": round(arm_cand_total, 2),
            "pooled_layer_arm_removed_us": round(pooled_removed, 2),
            "pk_arm_added_us": round(pk_added, 2),
            "pooled_layer_arm_net_reduction_pct": round(100.0 * (pooled_removed - pk_added) / pooled_removed, 2),
        }

    central = eval_arm(4, 8, half_job)
    sweep = [eval_arm(u, q, f) for u, q, f in itertools.product((2, 8), (4, 16), (0.0, 2.0 * half_job))]

    combined = {}
    for mem in ("ideal", "stalled"):
        combined[mem] = {}
        for cname, _, _ in CELL_PAIRS:
            pl_ctrl = sim_results[mem]["cells"][cname]["pkoff"]["per_image"]["pl_us_at_100mhz"]
            pl_cand = sim_results[mem]["cells"][cname]["pkon"]["per_image"]["pl_us_at_100mhz"]
            if cname == "d2on_wgoff":
                # Only report PL comparison for WG-off (A1/C1 shipping ARM model is WG-on).
                combined[mem][cname] = {
                    "sim_pl_ctrl_us": pl_ctrl,
                    "sim_pl_cand_us": pl_cand,
                    "sim_pl_delta_us": round(pl_cand - pl_ctrl, 2),
                    "modeled_e2e_note": "ARM model below is calibrated for WG-on shipping configuration (C-D10)",
                }
                continue
            e2e_ctrl = central["arm_ctrl_total_us"] + pl_ctrl
            e2e_cand = central["arm_cand_total_us"] + pl_cand
            combined[mem][cname] = {
                "sim_pl_ctrl_us": pl_ctrl,
                "sim_pl_cand_us": pl_cand,
                "sim_pl_delta_us": round(pl_cand - pl_ctrl, 2),
                "modeled_arm_ctrl_us": central["arm_ctrl_total_us"],
                "modeled_arm_cand_us": central["arm_cand_total_us"],
                "modeled_e2e_ctrl_us": round(e2e_ctrl, 2),
                "modeled_e2e_cand_us": round(e2e_cand, 2),
                "modeled_e2e_saved_us": round(e2e_ctrl - e2e_cand, 2),
                "modeled_e2e_reduction_pct": round(100.0 * (e2e_ctrl - e2e_cand) / e2e_ctrl, 2),
                "modeled_speedup": round(e2e_ctrl / e2e_cand, 3),
            }

    return {
        "disclaimer": (
            "ARM time is a MODEL (A1 calibrated Cortex-A9 work model from p3/06_upgrade_profile/estimate.py "
            "and p3/09_pool_pack/cost_model.py), NOT measured board wall-clock time. Board mean latency, "
            "board P95 latency, and board ARM unpack+pool wall-clock remain NOT_RUN."
        ),
        "central_shipping_wg_on": central,
        "pooled_layer_arm_net_reduction_pct_range": [
            min(s["pooled_layer_arm_net_reduction_pct"] for s in sweep),
            max(s["pooled_layer_arm_net_reduction_pct"] for s in sweep),
        ],
        "combined_modeled_e2e_central": combined,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sim", choices=("verilator", "questa"), default="verilator")
    args = ap.parse_args()

    ref = args.reference.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    sim_info = compile_sim(args.sim, out)
    jobs_txt, expected = build_profile_jobs(ref, out, args.sim)

    sim_results = {}
    all_slowdowns = {}
    for label, stall in (("ideal", False), ("stalled", True)):
        log = out / f"sim_{label}.log"
        secs, metrics, _ = run_sim_jobs(sim_info, jobs_txt, log, stall=stall)
        if set(metrics.keys()) != set(expected.keys()):
            raise RuntimeError(f"{label}: incomplete metrics ({len(metrics)} vs {len(expected)})")
        for tag, exp in expected.items():
            got = bytes.fromhex((out / "jobs" / f"{tag}.out").read_text(encoding="utf-8").strip())
            if got != exp:
                raise ValueError(f"{label}/{tag}: output span mismatch")
        cells, slowdowns = summarize_pairs(metrics)
        all_slowdowns[label] = slowdowns
        sim_results[label] = {
            "wall_seconds": round(secs, 2),
            "jobs": len(expected),
            "cells": cells,
            "slower_layers": slowdowns,
        }
        ship = cells["d2on_wgon"]["comparison"]
        print(
            f"PASS perf {label:7s}: {len(expected)} jobs exact ({secs:.1f}s) | "
            f"shipping PL delta={ship['pl_cycles_delta']} cyc ({ship['pl_us_delta']} us), "
            f"HP0 saved={ship['hp0_bytes_saved']} B, slower_layers={slowdowns}",
            flush=True,
        )

    modeled = compute_modeled_arm_and_e2e(sim_results)
    summary = {
        "status": "PASS",
        "simulator": args.sim,
        "simulator_version": sim_info["version"],
        "simulation_and_model_disclaimer": (
            "All PL cycle counts are simulated at 100 MHz under ideal (RD_LAT=1) and stalled "
            "(RD_LAT=16, qualification LFSR, b_delay=6) AXI models. All ARM times and end-to-end "
            "latencies are MODELED from the A1 calibrated work equations. Board latency, P95, "
            "and board ARM time remain NOT_RUN."
        ),
        "not_run": [
            "Board mean end-to-end latency (>= 2% reduction gate, PK-P-01 / C-D10)",
            "Board P95 latency (P95(candidate) <= P95(control), PK-P-01 / C-D10)",
            "Board measured pooled-layer ARM unpack + pool wall-clock (>= 75% reduction gate)",
            "Physical 78/0 ARM VGU self-test on ZedBoard",
        ],
        "slower_layers_detected": all_slowdowns,
        "simulated": sim_results,
        "modeled_arm": modeled,
    }
    (out / "perf_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("PHASE C PERF ESTIMATE COMPLETE")


if __name__ == "__main__":
    main()
