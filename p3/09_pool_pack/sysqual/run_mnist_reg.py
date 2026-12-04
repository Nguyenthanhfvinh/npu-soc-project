"""Phase C system qualification: MNIST raw and fused regressions unchanged with pk_en=0.

Verifies:
  1. Legacy p3/04_trained_workloads/verify_trained.py --check
  2. Untouched fpga/zedboard/sw/zedboard_mnist_app.c (host emulation, MLP 99/100, CNN 97/100)
  3. fpga/zedboard/sw/demo/zedboard_demo.py --host on 100 built-in images, raw and fused (pk off)
  4. Phase B host driver harness (mnist_wg_host_test.c): 8 modes x 100 images, pk off
  5. Chained MNIST RTL on pk_sysqual_tb (Verilator, 100 images x 8 modes = 1,600 jobs) with
     pk_en=0 AND nonzero staged PK_GEOM (0x00001a1a = 26x26 op=0) on conv jobs to verify PK-L-03
     invariance, checking 100/100 byte-exact conv spans, 97/100 CNN accuracy, and exact logits.
  6. Optional QuestaSim 4-state + SVA + X-check subset on raw and fused shipping MNIST modes.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ZB = ROOT / "fpga" / "zedboard"
SW = ZB / "sw"
TRAINED = ROOT / "p3" / "04_trained_workloads"
CIFAR = ROOT / "p3" / "05_cifar10_vgu"
B_SYSQUAL = ROOT / "p3" / "08_window_gen" / "sysqual"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(B_SYSQUAL))
sys.path.insert(0, str(CIFAR / "qual"))
sys.path.insert(0, str(CIFAR))

from layer_cosim import conv_weights, pack_abi10, raw_logical, sha, vgu_tiles  # noqa: E402
import reference  # noqa: E402
from run_cifar_chain import pack_b_only, pack_wg_geom  # noqa: E402
from run_mnist_reg import pack_a_m1_broadcast  # noqa: E402
from sim_common import compile_sim, make_tool_env, run_sim_jobs, sim_path  # noqa: E402


def run_checked(cmd, cwd, log_path, env=None):
    with Path(log_path).open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"command failed (rc={r.returncode}): {cmd}\n{text[-1200:]}")
    return text


def run_mnist_rtl(out, sim="verilator", count=100, stall=False, modes_subset=None):
    art = TRAINED / "artifacts"
    cnn = json.loads((art / "cnn.json").read_text(encoding="utf-8"))
    imgs = np.fromfile(art / "validation_i8.bin", dtype=np.int8).reshape(100, 28, 28, 1)[:count]
    labels = np.fromfile(art / "labels_u8.bin", dtype=np.uint8)[:count]
    conv_w = np.array(cnn["conv_weights"]["data"], dtype=np.int8).reshape(8, 3, 3, 1)
    conv_b = np.array(cnn["conv_bias"]["data"], dtype=np.int32)
    fc_w = np.array(cnn["fc_weights"]["data"], dtype=np.int8).reshape(1352, 10)
    fc_b = np.array(cnn["fc_bias"]["data"], dtype=np.int32)
    m0 = int(cnn["requant_conv"]["M0"])
    shift = int(cnn["requant_conv"]["S"])

    gold_acc = reference.convolution(imgs, conv_w)[:, 1:-1, 1:-1, :]
    gold_out = reference.requant(gold_acc, conv_b, np.full(8, m0, np.uint32), np.full(8, shift, np.uint8), True)
    gold_pool = gold_out.reshape(count, 13, 2, 13, 2, 8).max(axis=(2, 4)).reshape(count, 1352)
    gold_fc_acc = gold_pool.astype(np.int32) @ fc_w.astype(np.int32)
    gold_logits = gold_fc_acc + fc_b[None, :]
    gold_pred = gold_logits.argmax(axis=1).astype(np.uint8)
    gold_correct = int(np.sum(gold_pred == labels))
    if count == 100 and gold_correct != 97:
        raise ValueError(f"unexpected MNIST CNN golden accuracy: {gold_correct}")

    rtl_dir = out / f"rtl_{sim}"
    rtl_dir.mkdir(parents=True)
    sim_info = compile_sim(sim, rtl_dir)
    tab = rtl_dir / "zero.tab"
    tab.write_text("00000000\n" * 96, encoding="utf-8")

    b_conv = conv_weights(conv_w)
    bb_conv = pack_b_only(b_conv, 676)
    bb_fc = pack_b_only(fc_w, 1)

    all_cells = [
        (f"{mode}_{d2_name}_{wg_name}", dma, wg, mode)
        for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c))
        for wg_name, wg in (("wgoff", False), ("wgon", True))
        for mode in ("raw", "fused")
    ]
    if modes_subset is not None:
        all_cells = [c for c in all_cells if c[0] in modes_subset]

    results = {}
    for cell, dma, wg, mode in all_cells:
        cdir = rtl_dir / cell
        cdir.mkdir()
        ext_conv = 0x01 | dma | (0x10 if mode == "fused" else 0) | (0x80 if wg else 0)  # pk_en = 0
        wg_geom = pack_wg_geom(28, 28, 1, 0) if wg else 0
        # Stage nonzero PK_GEOM (26x26, op=0) with pk_en=0 to verify PK-L-03 bypass invariance.
        staged_pk_geom = (26 & 0xFF) | ((26 & 0xFF) << 8)
        lines = []
        for i in range(count):
            if wg:
                ab = np.ascontiguousarray(imgs[i], dtype=np.int8).tobytes()
            else:
                x = imgs[i]
                cols = [x[dy:dy + 26, dx:dx + 26, :] for dy in range(3) for dx in range(3)]
                a = np.concatenate(cols, axis=2).reshape(676, 9)
                ab, _ = pack_abi10(a, b_conv)
            tag = f"conv_{i:03d}"
            data = cdir / f"{tag}.bin"
            data.write_bytes(ab + bb_conv)
            oh = cdir / f"{tag}.out"
            lines.append(
                f"{tag} 676 8 9 {ext_conv:x} {wg_geom:x} {staged_pk_geom:x} {len(ab)} {len(bb_conv)} "
                f"{sim_path(data, sim)} {sim_path(tab, sim)} {sim_path(oh, sim)}\n"
            )
        j_conv = cdir / "conv_jobs.txt"
        j_conv.write_text("".join(lines), encoding="utf-8")
        secs_c, m_conv, meta_c = run_sim_jobs(sim_info, j_conv, cdir / "conv_sim.log", stall=stall)

        fc_lines = []
        ext_fc = 0x01 | dma
        conv_spans = []
        for i in range(count):
            span = bytes.fromhex((cdir / f"conv_{i:03d}.out").read_text(encoding="utf-8").strip())
            conv_spans.append(span)
            if mode == "fused":
                exp = vgu_tiles(gold_out[i], 676, 8)
                if span != exp:
                    raise ValueError(f"{cell}/conv_{i:03d}: fused span mismatch")
                act = np.frombuffer(span, dtype=np.int8)[:676 * 8].reshape(26, 26, 8)
            else:
                acc, pad = raw_logical(span, 676, 8)
                if np.any(pad):
                    raise ValueError(f"{cell}/conv_{i:03d}: nonzero padded raw lane")
                if not np.array_equal(acc, gold_acc[i].reshape(676, 8)):
                    raise ValueError(f"{cell}/conv_{i:03d}: raw acc mismatch")
                act = reference.requant(
                    acc.reshape(26, 26, 8), conv_b,
                    np.full(8, m0, np.uint32), np.full(8, shift, np.uint8), True,
                )
            pooled = act.reshape(13, 2, 13, 2, 8).max(axis=(1, 3)).reshape(-1)
            if not np.array_equal(pooled, gold_pool[i]):
                raise ValueError(f"{cell}/pool_{i:03d}: pooled tensor mismatch")
            ab_fc = pack_a_m1_broadcast(pooled)
            tag = f"fc_{i:03d}"
            data = cdir / f"{tag}.bin"
            data.write_bytes(ab_fc + bb_fc)
            oh = cdir / f"{tag}.out"
            fc_lines.append(
                f"{tag} 1 10 1352 {ext_fc:x} 0 {staged_pk_geom:x} {len(ab_fc)} {len(bb_fc)} "
                f"{sim_path(data, sim)} {sim_path(tab, sim)} {sim_path(oh, sim)}\n"
            )
        j_fc = cdir / "fc_jobs.txt"
        j_fc.write_text("".join(fc_lines), encoding="utf-8")
        secs_f, m_fc, meta_f = run_sim_jobs(sim_info, j_fc, cdir / "fc_sim.log", stall=stall)

        rtl_logits = []
        for i in range(count):
            span = bytes.fromhex((cdir / f"fc_{i:03d}.out").read_text(encoding="utf-8").strip())
            acc, pad = raw_logical(span, 1, 10)
            if np.any(pad):
                raise ValueError(f"{cell}/fc_{i:03d}: nonzero padded lane")
            logits = acc[0].astype(np.int32) + fc_b
            if not np.array_equal(logits, gold_logits[i]):
                raise ValueError(f"{cell}/fc_{i:03d}: logits mismatch")
            rtl_logits.append(logits)
        rtl_logits = np.stack(rtl_logits)
        rtl_pred = rtl_logits.argmax(axis=1).astype(np.uint8)
        correct = int(np.sum(rtl_pred == labels))
        if correct != gold_correct:
            raise ValueError(f"{cell}: expected {gold_correct}/{count}, got {correct}")

        c0 = m_conv["conv_000"]
        f0 = m_fc["fc_000"]
        rec = {
            "status": "PASS",
            "images": count,
            "correct": correct,
            "conv_ext": hex(ext_conv),
            "fc_ext": hex(ext_fc),
            "staged_pk_geom": hex(staged_pk_geom),
            "conv_span_sha256": sha(b"".join(conv_spans)),
            "logits_sha256": sha(rtl_logits.tobytes()),
            "argmax_sha256": sha(rtl_pred.tobytes()),
            "conv_first": c0,
            "fc_first": f0,
            "wall_seconds": round(secs_c + secs_f, 2),
        }
        if sim == "questa":
            rec["sva_total"] = meta_c.get("sva_total")
            rec["xcheck_cycles"] = (meta_c.get("xcheck_cycles") or 0) + (meta_f.get("xcheck_cycles") or 0)
        results[cell] = rec
        print(
            f"PASS MNIST RTL ({sim}) {cell:18s}: {count}/{count} exact, {correct}/{count} CNN, "
            f"conv={c0['total']} cyc, fc={f0['total']} cyc",
            flush=True,
        )

    lset = {v["logits_sha256"] for v in results.values()}
    if len(lset) != 1:
        raise ValueError(f"MNIST RTL logits differ across cells: {lset}")
    return {"simulator": sim, "version": sim_info["version"], "stall": stall, "images": count, "cells": results}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--questa-subset", type=int, default=2,
                    help="also run QuestaSim SVA+X-check on N images for raw/fused d2on_wgon (0 to skip)")
    args = ap.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()
    env = make_tool_env(out)

    # 1. Legacy trained workload check.
    vt = run_checked([sys.executable, "-B", TRAINED / "verify_trained.py", "--check"],
                     ROOT, logs / "verify_trained.log", env=env)
    if "TRAINED PASS" not in vt:
        raise RuntimeError(f"verify_trained failed:\n{vt}")
    print("PASS verify_trained.py --check", flush=True)

    # 2. Untouched zedboard_mnist_app.c host build & run.
    cc = shutil.which("gcc")
    if not cc:
        raise RuntimeError("gcc not found on PATH")
    mnist_exe = out / "zb_mnist_host.exe"
    run_checked(
        [cc, "-O2", "-Wall", "-Wextra", "-DZEDBOARD_HOST_EMULATION",
         SW / "zedboard_npu_driver.c", SW / "zedboard_mnist_app.c", "-o", mnist_exe],
        ROOT, logs / "build_mnist_app.log", env=env,
    )
    ma = run_checked([mnist_exe], ROOT, logs / "run_mnist_app.log", env=env)
    if "OVERALL STATUS: PASS" not in ma or "99 / 100" not in ma or "97 / 100" not in ma:
        raise RuntimeError(f"zedboard_mnist_app host failed:\n{ma}")
    print("PASS zedboard_mnist_app host (emulation): MLP 99/100, CNN 97/100, 0 mismatches", flush=True)

    # 3. zedboard_demo.py --host on 100 built-in images, raw and fused.
    dev_root = out / "mnist_dev"
    dev_root.mkdir()
    demo_env = dict(env, ZB_DEV_ROOT=str(dev_root))
    run_checked([sys.executable, "-B", SW / "build_demo_firmware.py", "--host"],
                ROOT, logs / "build_demo_host.log", env=demo_env)
    demo_res = {}
    for mode in ("raw", "fused"):
        d_out = out / f"demo_{mode}"
        run_checked(
            [sys.executable, "-B", SW / "demo" / "zedboard_demo.py", "--host",
             "--nets", "mlp,cnn", "--cnn-output", mode, "--out", d_out, "builtin", "--count", "100"],
            ROOT, logs / f"demo_{mode}.log", env=demo_env,
        )
        s = json.loads((d_out / "summary.json").read_text(encoding="utf-8"))
        if (s["mlp"]["correct"] != 99 or s["cnn"]["correct"] != 97 or
                s["mlp"]["bit_exact_vs_cpu"] != 100 or s["cnn"]["bit_exact_vs_cpu"] != 100 or
                s["cnn_output"] != mode):
            raise RuntimeError(f"zedboard_demo {mode} mismatch: {s}")
        demo_res[mode] = {
            "mlp_correct": s["mlp"]["correct"],
            "cnn_correct": s["cnn"]["correct"],
            "mlp_bit_exact_vs_cpu": s["mlp"]["bit_exact_vs_cpu"],
            "cnn_bit_exact_vs_cpu": s["cnn"]["bit_exact_vs_cpu"],
        }
        print(f"PASS zedboard_demo --host ({mode}): MLP 99/100, CNN 97/100, 100/100 bit-exact", flush=True)

    # 4. Phase B host driver harness across {raw, fused} x {D2 off, on} x {WG off, on} (pk off).
    wg_host_exe = out / "mnist_wg_host_test.exe"
    run_checked(
        [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-DZEDBOARD_HOST_EMULATION",
         f"-I{SW}", SW / "zedboard_npu_driver.c", B_SYSQUAL / "mnist_wg_host_test.c", "-o", wg_host_exe],
        ROOT, logs / "build_mnist_wg_host.log", env=env,
    )
    mw = run_checked([wg_host_exe], ROOT, logs / "run_mnist_wg_host.log", env=env)
    if "PASS mnist_wg_host_test:" not in mw:
        raise RuntimeError(f"mnist_wg_host_test failed:\n{mw}")
    print("PASS mnist_wg_host_test: 8 modes x 100 images, 97/100 CNN, pk_en=0", flush=True)

    # 5. Chained MNIST RTL (Verilator, 100 images x 8 modes = 1,600 jobs, pk_en=0 + staged PK_GEOM).
    rtl_vl = run_mnist_rtl(out, sim="verilator", count=100, stall=False)

    # 6. Optional QuestaSim 4-state + SVA + X-check subset.
    rtl_qs = None
    if args.questa_subset > 0:
        rtl_qs = run_mnist_rtl(
            out, sim="questa", count=args.questa_subset, stall=False,
            modes_subset={"raw_d2on_wgon", "fused_d2on_wgon", "raw_d2on_wgoff", "fused_d2on_wgoff"},
        )

    summary = {
        "status": "PASS",
        "verify_trained_check": "PASS",
        "zedboard_mnist_app_host": {"mlp_correct": 99, "cnn_correct": 97, "mismatches": 0},
        "zedboard_demo_host": demo_res,
        "mnist_wg_host_test": {"modes": 8, "images_per_mode": 100, "cnn_correct": 97, "mismatches": 0},
        "mnist_rtl_verilator": rtl_vl,
        "mnist_rtl_questa": rtl_qs,
    }
    (out / "mnist_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("ALL PHASE C MNIST REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    main()
