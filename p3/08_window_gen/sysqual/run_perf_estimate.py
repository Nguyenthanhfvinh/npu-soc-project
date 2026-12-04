"""Phase B system qualification: simulated PL cycles, HP0 bytes (B-D11), and modeled conv-prep.

Profiles full-shape CIFAR-10 (conv1..conv4 + fc10, frozen diagnostic image 0) and MNIST CNN
(mnconv + mnfc, built-in image 0) on zedboard_npu_subsys_v under both ideal (RD_LAT=1) and
stalled (RD_LAT=16, qualification LFSR, b_delay=6) AXI memory models across all 4 matched cells
(D2 off/on x WG off/on) in both raw and VGU/fused paths.

Computes exact B-D11 matched-pair HP0 traffic reductions (D2-off >= 900 KiB, D2-on >= 743 KiB)
and modeled ARM conv-prep and end-to-end changes using the calibrated A1 work model
(p3/06_upgrade_profile/estimate.py). All cycle figures are simulated PL cycles; board latency,
P95, and conv-prep wall-clock remain NOT_RUN for final bring-up.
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
TRAINED = ROOT / "p3" / "04_trained_workloads"
A1 = ROOT / "p3" / "06_upgrade_profile"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CIFAR / "qual"))
sys.path.insert(0, str(CIFAR))
sys.path.insert(0, str(A1))

from layer_cosim import conv_weights, im2col, load_reference, pack_abi10, raw_logical, tables, vgu_tiles
import reference
import estimate as a1_est
from run_cifar_chain import compile_sim, pack_b_only, pack_wg_geom, run_sim_jobs, sim_path
from run_mnist_reg import pack_a_m1_broadcast

CONVS = ("conv1", "conv2", "conv3", "conv4")
LAYER_INPUT = {"conv1": "input", "conv2": "conv1.out", "conv3": "pool1.out", "conv4": "conv3.out"}
LAYER_GEOM = {
    "conv1": (32, 32, 3, 1),
    "conv2": (32, 32, 16, 1),
    "conv3": (16, 16, 16, 1),
    "conv4": (16, 16, 32, 1),
}


def build_profile_jobs(ref, out, sim):
    _, gold = load_reference(ref)
    with np.load(CIFAR / "artifacts" / "int8.npz") as archive:
        model = dict(archive)

    art = TRAINED / "artifacts"
    cnn = json.loads((art / "cnn.json").read_text(encoding="utf-8"))
    mn_img = np.fromfile(art / "validation_i8.bin", dtype=np.int8, count=784).reshape(28, 28, 1)
    mn_conv_w = np.array(cnn["conv_weights"]["data"], dtype=np.int8).reshape(8, 3, 3, 1)
    mn_conv_b = np.array(cnn["conv_bias"]["data"], dtype=np.int32)
    mn_fc_w = np.array(cnn["fc_weights"]["data"], dtype=np.int8).reshape(1352, 10)
    mn_m0 = int(cnn["requant_conv"]["M0"])
    mn_shift = int(cnn["requant_conv"]["S"])
    mn_acc = reference.convolution(mn_img[None, ...], mn_conv_w)[0, 1:-1, 1:-1]
    mn_out = reference.requant(mn_acc, mn_conv_b, np.full(8, mn_m0, np.uint32), np.full(8, mn_shift, np.uint8), True)
    mn_pool = mn_out.reshape(13, 2, 13, 2, 8).max(axis=(1, 3)).reshape(-1)
    mn_fc_acc = (mn_pool.reshape(1, -1).astype(np.int32) @ mn_fc_w.astype(np.int32))

    jdir = out / "jobs"
    jdir.mkdir(parents=True)
    zero_tab = jdir / "zero.tab"
    zero_tab.write_text("00000000\n" * 96, encoding="utf-8")

    lines = []
    expected = {}

    def add_job(tag, m, n, k, ext, wg_geom, ab, bb, tab_path, exp_bytes):
        data = jdir / f"{tag}.bin"
        data.write_bytes(ab + bb)
        out_hex = jdir / f"{tag}.out"
        lines.append(
            f"{tag} {m} {n} {k} {ext:x} {wg_geom:x} {len(ab)} {len(bb)} "
            f"{sim_path(data, sim)} {sim_path(tab_path, sim)} {sim_path(out_hex, sim)}\n"
        )
        expected[tag] = exp_bytes

    # CIFAR-10 conv1..conv4 across {raw, vgu} x {d2off, d2on} x {wgoff, wgon}
    for lname in CONVS:
        h, w, cin, pad = LAYER_GEOM[lname]
        x = gold[LAYER_INPUT[lname]][0]
        b = conv_weights(model[lname + ".w"])
        m, k, n = h * w, 9 * cin, b.shape[1]
        a_im2col = im2col(x)
        ab_abi, bb = pack_abi10(a_im2col, b)
        ab_wg = np.ascontiguousarray(x, dtype=np.int8).tobytes()
        tab = jdir / f"{lname}.tab"
        tab.write_text(tables(model, lname, n), encoding="utf-8")

        exp_vgu = vgu_tiles(gold[lname + ".out"][0], m, n)
        g_raw = np.zeros(((m + 7) // 8 * 8, (n + 7) // 8 * 8), dtype="<i4")
        g_raw[:m, :n] = gold[lname + ".acc"][0].reshape(m, n)
        exp_raw = g_raw.reshape(-1, 8, g_raw.shape[1] // 8, 8).transpose(0, 2, 1, 3).tobytes()

        for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
            for wg_name, wg in (("wgoff", False), ("wgon", True)):
                geom = pack_wg_geom(w, h, cin, pad) if wg else 0
                ab = ab_wg if wg else ab_abi
                for mode in ("raw", "vgu"):
                    ext = dma | (0x60 if mode == "vgu" else 0) | (0x80 if wg else 0)
                    tag = f"cifar_{lname}_{mode}_{d2_name}_{wg_name}"
                    add_job(tag, m, n, k, ext, geom, ab, bb, tab, exp_vgu if mode == "vgu" else exp_raw)

    # CIFAR-10 fc10 (raw, WG always off, D2 off and D2 on)
    flat = gold["flatten"][0].reshape(1, -1)
    ab_fc, bb_fc = pack_abi10(flat, model["fc10.w"])
    g_fc = np.zeros((8, 16), dtype="<i4")
    g_fc[:1, :10] = gold["fc10.acc"][0].reshape(1, 10)
    exp_fc = g_fc.reshape(1, 8, 2, 8).transpose(0, 2, 1, 3).tobytes()
    for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
        add_job(f"cifar_fc10_raw_{d2_name}", 1, 10, flat.shape[1], dma, 0, ab_fc, bb_fc, zero_tab, exp_fc)

    # MNIST mnconv (28x28x1 VALID -> 676x8x9) across {raw, fused} x {d2off, d2on} x {wgoff, wgon}
    b_mnc = conv_weights(mn_conv_w)
    cols = [mn_img[dy:dy + 26, dx:dx + 26, :] for dy in range(3) for dx in range(3)]
    a_mnc = np.concatenate(cols, axis=2).reshape(676, 9)
    ab_mnc_abi, bb_mnc = pack_abi10(a_mnc, b_mnc)
    ab_mnc_wg = np.ascontiguousarray(mn_img, dtype=np.int8).tobytes()
    exp_mnc_fused = vgu_tiles(mn_out, 676, 8)
    g_mnc = np.zeros((680, 8), dtype="<i4")
    g_mnc[:676, :8] = mn_acc.reshape(676, 8)
    exp_mnc_raw = g_mnc.reshape(85, 8, 1, 8).transpose(0, 2, 1, 3).tobytes()
    for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
        for wg_name, wg in (("wgoff", False), ("wgon", True)):
            geom = pack_wg_geom(28, 28, 1, 0) if wg else 0
            ab = ab_mnc_wg if wg else ab_mnc_abi
            for mode in ("raw", "fused"):
                ext = 0x01 | dma | (0x10 if mode == "fused" else 0) | (0x80 if wg else 0)
                tag = f"mnist_conv_{mode}_{d2_name}_{wg_name}"
                add_job(tag, 676, 8, 9, ext, geom, ab, bb_mnc, zero_tab,
                        exp_mnc_fused if mode == "fused" else exp_mnc_raw)

    # MNIST mnfc (1x10x1352, A-broadcast on, WG off, D2 off and D2 on)
    ab_mnf = pack_a_m1_broadcast(mn_pool)
    bb_mnf = pack_b_only(mn_fc_w, 1)
    g_mnf = np.zeros((8, 16), dtype="<i4")
    g_mnf[:1, :10] = mn_fc_acc
    exp_mnf = g_mnf.reshape(1, 8, 2, 8).transpose(0, 2, 1, 3).tobytes()
    for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
        add_job(f"mnist_fc_raw_{d2_name}", 1, 10, 1352, 0x01 | dma, 0, ab_mnf, bb_mnf, zero_tab, exp_mnf)

    jobs_txt = out / "jobs.txt"
    jobs_txt.write_text("".join(lines), encoding="utf-8")
    return jobs_txt, expected


def summarize_cifar_cells(metrics):
    cells = {}
    for mode in ("raw", "vgu"):
        for d2 in ("d2off", "d2on"):
            for wg in ("wgoff", "wgon"):
                cid = f"{mode}_{d2}_{wg}"
                layers = {}
                tot_cyc = tot_a = tot_b = tot_c = tot_rd_a = tot_rd_b = tot_comp = tot_ol = tot_row = 0
                for lname in CONVS:
                    m = metrics[f"cifar_{lname}_{mode}_{d2}_{wg}"]
                    layers[lname] = m
                    tot_cyc += m["total"]
                    tot_a += m["bytes_a"]
                    tot_b += m["bytes_b"]
                    tot_c += m["bytes_c"]
                    tot_rd_a += m["rd_a"]
                    tot_rd_b += m["rd_b"]
                    tot_comp += m["comp"]
                    tot_ol += m["ol_a"] + m["ol_b"]
                    tot_row += m["wg_row_dma"]
                fc = metrics[f"cifar_fc10_raw_{d2}"]
                layers["fc10"] = fc
                tot_cyc += fc["total"]
                tot_a += fc["bytes_a"]
                tot_b += fc["bytes_b"]
                tot_c += fc["bytes_c"]
                tot_rd_a += fc["rd_a"]
                tot_rd_b += fc["rd_b"]
                tot_comp += fc["comp"]
                tot_ol += fc["ol_a"] + fc["ol_b"]
                cells[cid] = {
                    "layers": layers,
                    "per_image": {
                        "pl_cycles": tot_cyc,
                        "pl_us_at_100mhz": round(tot_cyc * 0.01, 2),
                        "rd_a_cyc": tot_rd_a,
                        "rd_b_cyc": tot_rd_b,
                        "comp_cyc": tot_comp,
                        "overlap_cyc": tot_ol,
                        "wg_row_dma_cyc": tot_row,
                        "bytes_a": tot_a,
                        "bytes_b": tot_b,
                        "bytes_c": tot_c,
                        "total_hp0_bytes": tot_a + tot_b + tot_c,
                    },
                }
    return cells


def compute_bd11(cells):
    bd11 = {}
    for mode in ("vgu", "raw"):
        for d2, min_kib in (("d2off", 900.0), ("d2on", 743.0)):
            ctrl = cells[f"{mode}_{d2}_wgoff"]["per_image"]
            cand = cells[f"{mode}_{d2}_wgon"]["per_image"]
            saved_bytes = ctrl["total_hp0_bytes"] - cand["total_hp0_bytes"]
            saved_a_bytes = ctrl["bytes_a"] - cand["bytes_a"]
            if saved_bytes != saved_a_bytes:
                raise ValueError(f"Unexpected B/C byte delta in {mode}_{d2}: {saved_bytes} vs {saved_a_bytes}")
            saved_kib = saved_bytes / 1024.0
            passed = saved_kib >= min_kib
            if not passed:
                raise ValueError(f"B-D11 traffic criterion failed for {mode}_{d2}: {saved_kib:.3f} < {min_kib}")
            bd11[f"{mode}_{d2}"] = {
                "control_hp0_bytes": ctrl["total_hp0_bytes"],
                "candidate_hp0_bytes": cand["total_hp0_bytes"],
                "control_a_bytes": ctrl["bytes_a"],
                "candidate_a_bytes": cand["bytes_a"],
                "saved_bytes": saved_bytes,
                "saved_kib": round(saved_kib, 3),
                "pct_total_hp0_saved": round(100.0 * saved_bytes / ctrl["total_hp0_bytes"], 2),
                "criterion_min_kib": min_kib,
                "pass": passed,
            }
    return bd11


def compute_modeled_arm(sim_results):
    """Calibrated A1 ARM work model (p3/06_upgrade_profile/estimate.py equations)."""
    cal = a1_est.calibration()
    rows = a1_est.source_counts()
    half_job = cal["mlp"][2] / 4.0
    compact_src_bytes = sum(rows[c]["source_bytes"] for c in CONVS)  # 31,744 B

    def eval_arm(mode, u, q, fixed):
        base_units = a1_est.units(rows, "mnist_raw", u, q)
        scale = (cal["cnn"][2] - 2.0 * fixed) / sum(sum(t.values()) for t in base_units.values())
        arm_mode = "cifar_vgu" if mode == "vgu" else "cifar_raw"
        cpu = {k: {s: v * scale for s, v in t.items()} for k, t in a1_est.units(rows, arm_mode, u, q).items()}
        for t in cpu.values():
            t["launch_drain_misc"] = fixed
        conv_prep_ctrl = sum(cpu[c]["pack"] for c in CONVS)
        # B-D8 compact staging: memcpy 31,744 B (3,968 8-byte words) cached->uncached.
        conv_prep_wg = (1.0 + u) * (compact_src_bytes / 8.0) * scale
        # Extra config: 4 layers x (write + readback wg_geom) = 8 MMIO accesses (each 2*u units in A1 model).
        wg_extra_cfg = 4 * 2 * (2 * u) * scale
        non_prep_arm = sum(sum(t.values()) for t in cpu.values()) - conv_prep_ctrl
        arm_ctrl_total = non_prep_arm + conv_prep_ctrl
        arm_wg_total = non_prep_arm + conv_prep_wg + wg_extra_cfg
        return {
            "scale_us_per_unit": round(scale, 6),
            "conv_prep_ctrl_us": round(conv_prep_ctrl, 2),
            "conv_prep_wg_us": round(conv_prep_wg, 2),
            "conv_prep_reduction_pct": round(100.0 * (conv_prep_ctrl - conv_prep_wg) / conv_prep_ctrl, 2),
            "wg_extra_cfg_us": round(wg_extra_cfg, 2),
            "arm_ctrl_total_us": round(arm_ctrl_total, 2),
            "arm_wg_total_us": round(arm_wg_total, 2),
            "per_layer_prep_ctrl_us": {c: round(cpu[c]["pack"], 2) for c in CONVS},
            "per_layer_prep_wg_us": {c: round((1.0 + u) * (rows[c]["source_bytes"] / 8.0) * scale, 2) for c in CONVS},
        }

    out = {"note": "Modeled ARM work from A1 calibration (NOT board wall-clock); board latency/P95/prep wall-clock are NOT_RUN."}
    for mode in ("vgu", "raw"):
        central = eval_arm(mode, 4, 8, half_job)
        sweep = [
            eval_arm(mode, u, q, fixed)
            for u, q, fixed in itertools.product((2, 8), (4, 16), (0.0, 2.0 * half_job))
        ]
        # Combine with simulated PL cycles @ 100 MHz for both ideal and stalled AXI models.
        combined = {}
        for mem in ("ideal", "stalled"):
            combined[mem] = {}
            for d2 in ("d2off", "d2on"):
                pl_ctrl = sim_results[mem]["cifar"][f"{mode}_{d2}_wgoff"]["per_image"]["pl_us_at_100mhz"]
                pl_wg = sim_results[mem]["cifar"][f"{mode}_{d2}_wgon"]["per_image"]["pl_us_at_100mhz"]
                e2e_ctrl = central["arm_ctrl_total_us"] + pl_ctrl
                e2e_wg = central["arm_wg_total_us"] + pl_wg
                combined[mem][d2] = {
                    "sim_pl_ctrl_us": round(pl_ctrl, 2),
                    "sim_pl_wg_us": round(pl_wg, 2),
                    "sim_pl_delta_us": round(pl_wg - pl_ctrl, 2),
                    "modeled_e2e_ctrl_us": round(e2e_ctrl, 2),
                    "modeled_e2e_wg_us": round(e2e_wg, 2),
                    "modeled_e2e_reduction_pct": round(100.0 * (e2e_ctrl - e2e_wg) / e2e_ctrl, 2),
                    "modeled_speedup": round(e2e_ctrl / e2e_wg, 3),
                }
        out[mode] = {
            "central": central,
            "conv_prep_reduction_pct_range": [
                min(s["conv_prep_reduction_pct"] for s in sweep),
                max(s["conv_prep_reduction_pct"] for s in sweep),
            ],
            "conv_prep_wg_us_range": [
                min(s["conv_prep_wg_us"] for s in sweep),
                max(s["conv_prep_wg_us"] for s in sweep),
            ],
            "combined_modeled_e2e_central": combined,
        }
    return out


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
    for label, stall in (("ideal", False), ("stalled", True)):
        log = out / f"sim_{label}.log"
        secs, metrics = run_sim_jobs(sim_info, jobs_txt, log, stall=stall)
        if set(metrics.keys()) != set(expected.keys()):
            raise RuntimeError(f"{label}: incomplete metrics ({len(metrics)} vs {len(expected)})")
        for tag, exp in expected.items():
            got = bytes.fromhex((out / "jobs" / f"{tag}.out").read_text(encoding="utf-8").strip())
            if got != exp:
                raise ValueError(f"{label}/{tag}: output span mismatch")
        cifar_cells = summarize_cifar_cells(metrics)
        mnist_cells = {
            f"{mode}_{d2}_{wg}": {
                "conv": metrics[f"mnist_conv_{mode}_{d2}_{wg}"],
                "fc": metrics[f"mnist_fc_raw_{d2}"],
                "per_image_pl_cycles": metrics[f"mnist_conv_{mode}_{d2}_{wg}"]["total"] + metrics[f"mnist_fc_raw_{d2}"]["total"],
                "per_image_hp0_bytes": (
                    metrics[f"mnist_conv_{mode}_{d2}_{wg}"]["bytes_a"]
                    + metrics[f"mnist_conv_{mode}_{d2}_{wg}"]["bytes_b"]
                    + metrics[f"mnist_conv_{mode}_{d2}_{wg}"]["bytes_c"]
                    + metrics[f"mnist_fc_raw_{d2}"]["bytes_a"]
                    + metrics[f"mnist_fc_raw_{d2}"]["bytes_b"]
                    + metrics[f"mnist_fc_raw_{d2}"]["bytes_c"]
                ),
            }
            for mode in ("raw", "fused")
            for d2 in ("d2off", "d2on")
            for wg in ("wgoff", "wgon")
        }
        bd11 = compute_bd11(cifar_cells)
        sim_results[label] = {
            "wall_seconds": round(secs, 2),
            "cifar": cifar_cells,
            "mnist": mnist_cells,
            "bd11_traffic": bd11,
        }
        print(
            f"PASS perf {label:7s}: {len(expected)} jobs exact ({secs:.1f}s) | "
            f"VGU D2-off saved={bd11['vgu_d2off']['saved_kib']:.1f} KiB, "
            f"VGU D2-on saved={bd11['vgu_d2on']['saved_kib']:.1f} KiB",
            flush=True,
        )

    modeled = compute_modeled_arm(sim_results)
    summary = {
        "status": "PASS",
        "simulator": args.sim,
        "simulator_version": sim_info["version"],
        "simulation_only_disclaimer": (
            "All PL cycle counts are simulated at 100 MHz under ideal (RD_LAT=1) and stalled "
            "(RD_LAT=16, qualification LFSR) AXI models. Conv-prep and e2e latency figures are "
            "modeled from the A1 calibration. Physical board latency, P95, and conv-prep "
            "wall-clock are NOT_RUN (deferred to final bring-up)."
        ),
        "not_run": [
            "Board mean end-to-end latency (-15% gate on D2-on pair)",
            "Board P95 latency (P95 <= control gate)",
            "Board measured conv-prep wall-clock (-70% gate)",
            "Physical 78/0 ARM self-test execution on ZedBoard",
        ],
        "simulated": sim_results,
        "modeled_arm": modeled,
    }
    (out / "perf_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("PERF ESTIMATE COMPLETE")


if __name__ == "__main__":
    main()
