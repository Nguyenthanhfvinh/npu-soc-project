"""Phase B system qualification: MNIST 100 built-in images regression (host + chained RTL).

Verifies:
  1. Legacy p3/04_trained_workloads/verify_trained.py --check
  2. Untouched fpga/zedboard/sw/zedboard_mnist_app.c (host emulation, MLP 99/100, CNN 97/100)
  3. fpga/zedboard/sw/demo/zedboard_demo.py --host on 100 built-in images, raw and fused (WG off)
  4. Host driver mnist_wg_host_test.c on 100 built-in images across {raw, fused} x {D2 off, on} x {WG off, on}
  5. Chained RTL (Verilator wg_sysqual_tb) on all 100 built-in MNIST CNN images (mnconv -> pool2 -> mnfc)
     across {raw, fused} x {D2 off, on} x {WG off, on}, checking 100/100 byte-exact conv spans
     (including 0 padded rows 676..679), 100/100 exact logits/argmax, and 97/100 accuracy.
"""
import argparse
import hashlib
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

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CIFAR / "qual"))
sys.path.insert(0, str(CIFAR))
from layer_cosim import conv_weights, pack_abi10, raw_logical, sha, vgu_tiles
import reference
from run_cifar_chain import compile_sim, pack_b_only, pack_wg_geom, run_sim_jobs, sim_path


def run_checked(cmd, cwd, log_path, env=None):
    with log_path.open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
    text = log_path.read_text(encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"command failed (rc={r.returncode}): {cmd}\n{text[-1200:]}")
    return text


def pack_a_m1_broadcast(vec):
    """M=1 vector packed for OPT_A_BROADCAST=1 (single N-tile strip, Q*64*8 bytes)."""
    k = len(vec)
    q = -(-k // 64)
    buf = np.zeros((q * 64, 8), dtype=np.int8)
    buf[:k, 0] = vec
    return buf.tobytes()


def run_mnist_rtl(out, sim="verilator", stall=False):
    art = TRAINED / "artifacts"
    cnn = json.loads((art / "cnn.json").read_text(encoding="utf-8"))
    imgs = np.fromfile(art / "validation_i8.bin", dtype=np.int8).reshape(100, 28, 28, 1)
    labels = np.fromfile(art / "labels_u8.bin", dtype=np.uint8)
    conv_w = np.array(cnn["conv_weights"]["data"], dtype=np.int8).reshape(8, 3, 3, 1)
    conv_b = np.array(cnn["conv_bias"]["data"], dtype=np.int32)
    fc_w = np.array(cnn["fc_weights"]["data"], dtype=np.int8).reshape(1352, 10)
    fc_b = np.array(cnn["fc_bias"]["data"], dtype=np.int32)
    m0 = int(cnn["requant_conv"]["M0"])
    shift = int(cnn["requant_conv"]["S"])

    # Independent CPU golden reference for all 100 images.
    gold_acc = reference.convolution(imgs, conv_w)[:, 1:-1, 1:-1, :]  # (100, 26, 26, 8)
    gold_out = reference.requant(gold_acc, conv_b, np.full(8, m0, np.uint32), np.full(8, shift, np.uint8), True)
    gold_pool = gold_out.reshape(100, 13, 2, 13, 2, 8).max(axis=(2, 4)).reshape(100, 1352)
    gold_fc_acc = gold_pool.astype(np.int32) @ fc_w.astype(np.int32)
    gold_logits = gold_fc_acc + fc_b[None, :]
    gold_pred = gold_logits.argmax(axis=1).astype(np.uint8)
    gold_correct = int(np.sum(gold_pred == labels))
    if gold_correct != 97:
        raise ValueError(f"unexpected MNIST CNN golden accuracy: {gold_correct}")

    rtl_dir = out / "rtl"
    rtl_dir.mkdir(parents=True)
    sim_info = compile_sim(sim, rtl_dir)
    tab = rtl_dir / "zero.tab"
    tab.write_text("00000000\n" * 96, encoding="utf-8")

    b_conv = conv_weights(conv_w)  # (9, 8)
    bb_conv = pack_b_only(b_conv, 676)
    bb_fc = pack_b_only(fc_w, 1)

    results = {}
    for d2_name, dma in (("d2off", 0x00), ("d2on", 0x0c)):
        for wg_name, wg in (("wgoff", False), ("wgon", True)):
            for mode in ("raw", "fused"):
                cell = f"{mode}_{d2_name}_{wg_name}"
                cdir = rtl_dir / cell
                cdir.mkdir()
                # Conv1 jobs (100 images): A_BROADCAST=1 matches shipping MNIST turbo.
                ext_conv = 0x01 | dma | (0x10 if mode == "fused" else 0) | (0x80 if wg else 0)
                wg_geom = pack_wg_geom(28, 28, 1, 0) if wg else 0
                lines = []
                for i in range(100):
                    if wg:
                        ab = np.ascontiguousarray(imgs[i], dtype=np.int8).tobytes()
                    else:
                        # 28x28x1 VALID -> 26x26x9 -> (676, 9)
                        x = imgs[i]
                        cols = [x[dy:dy + 26, dx:dx + 26, :] for dy in range(3) for dx in range(3)]
                        a = np.concatenate(cols, axis=2).reshape(676, 9)
                        ab, _ = pack_abi10(a, b_conv)
                    tag = f"conv_{i:03d}"
                    data = cdir / f"{tag}.bin"
                    data.write_bytes(ab + bb_conv)
                    oh = cdir / f"{tag}.out"
                    lines.append(
                        f"{tag} 676 8 9 {ext_conv:x} {wg_geom:x} {len(ab)} {len(bb_conv)} "
                        f"{sim_path(data, sim)} {sim_path(tab, sim)} {sim_path(oh, sim)}\n"
                    )
                j_conv = cdir / "conv_jobs.txt"
                j_conv.write_text("".join(lines), encoding="utf-8")
                secs_c, m_conv = run_sim_jobs(sim_info, j_conv, cdir / "conv_sim.log", stall=stall)

                # Verify all 100 conv outputs (including padded rows 676..679 == 0) and chain into pool2 -> FC.
                fc_lines = []
                ext_fc = 0x01 | dma  # WG off, raw INT32, A-broadcast on
                conv_spans = []
                for i in range(100):
                    span = bytes.fromhex((cdir / f"conv_{i:03d}.out").read_text(encoding="utf-8").strip())
                    conv_spans.append(span)
                    if mode == "fused":
                        exp = vgu_tiles(gold_out[i], 676, 8)
                        if span != exp:
                            raise ValueError(f"{cell}/conv_{i:03d}: fused span mismatch")
                        # Tile layout for N=8 (NT=1): rows 0..675 contiguous in 8-byte rows.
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
                        f"{tag} 1 10 1352 {ext_fc:x} 0 {len(ab_fc)} {len(bb_fc)} "
                        f"{sim_path(data, sim)} {sim_path(tab, sim)} {sim_path(oh, sim)}\n"
                    )
                j_fc = cdir / "fc_jobs.txt"
                j_fc.write_text("".join(fc_lines), encoding="utf-8")
                secs_f, m_fc = run_sim_jobs(sim_info, j_fc, cdir / "fc_sim.log", stall=stall)

                rtl_logits = []
                for i in range(100):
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
                if correct != 97:
                    raise ValueError(f"{cell}: expected 97/100 correct, got {correct}")

                c0 = m_conv["conv_000"]
                f0 = m_fc["fc_000"]
                results[cell] = {
                    "status": "PASS",
                    "images": 100,
                    "correct": correct,
                    "conv_ext": hex(ext_conv),
                    "fc_ext": hex(ext_fc),
                    "conv_span_sha256": sha(b"".join(conv_spans)),
                    "logits_sha256": sha(rtl_logits.tobytes()),
                    "argmax_sha256": sha(rtl_pred.tobytes()),
                    "conv_first": c0,
                    "fc_first": f0,
                    "wall_seconds": round(secs_c + secs_f, 2),
                }
                print(
                    f"PASS MNIST RTL {cell:18s}: 100/100 exact, {correct}/100 CNN, "
                    f"conv={c0['total']} cyc (A={c0['bytes_a']} B), fc={f0['total']} cyc",
                    flush=True,
                )

    # Cross-check identical logits across all 8 RTL cells.
    lset = {v["logits_sha256"] for v in results.values()}
    if len(lset) != 1:
        raise ValueError(f"MNIST RTL logits differ across cells: {lset}")
    return {"simulator": sim, "version": sim_info["version"], "stall": stall, "cells": results}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sim", choices=("verilator", "questa"), default="verilator")
    ap.add_argument("--stall", action="store_true")
    args = ap.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()

    # 1. Legacy trained workload check.
    vt = run_checked([sys.executable, "-B", TRAINED / "verify_trained.py", "--check"], ROOT, logs / "verify_trained.log")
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
        ROOT, logs / "build_mnist_app.log",
    )
    ma = run_checked([mnist_exe], ROOT, logs / "run_mnist_app.log")
    if "OVERALL STATUS: PASS" not in ma or "99 / 100" not in ma or "97 / 100" not in ma:
        raise RuntimeError(f"zedboard_mnist_app host failed:\n{ma}")
    print("PASS zedboard_mnist_app host: MLP 99/100, CNN 97/100, 0 mismatches", flush=True)

    # 3. zedboard_demo.py --host on 100 built-in images, raw and fused (WG off), using out-of-repo ZB_DEV_ROOT.
    dev_root = out / "mnist_dev"
    dev_root.mkdir()
    demo_env = dict(os.environ, ZB_DEV_ROOT=str(dev_root))
    run_checked([sys.executable, "-B", SW / "build_demo_firmware.py", "--host"], ROOT, logs / "build_demo_host.log", env=demo_env)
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
            "cnn_output": s["cnn_output"],
        }
        print(f"PASS zedboard_demo --host ({mode}): MLP 99/100, CNN 97/100, 100/100 bit-exact", flush=True)

    # 4. Host driver mnist_wg_host_test.c across {raw, fused} x {D2 off, on} x {WG off, on}.
    wg_host_exe = out / "mnist_wg_host_test.exe"
    run_checked(
        [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-DZEDBOARD_HOST_EMULATION",
         f"-I{SW}", SW / "zedboard_npu_driver.c", HERE / "mnist_wg_host_test.c", "-o", wg_host_exe],
        ROOT, logs / "build_mnist_wg_host.log",
    )
    mw = run_checked([wg_host_exe], ROOT, logs / "run_mnist_wg_host.log")
    if "PASS mnist_wg_host_test:" not in mw:
        raise RuntimeError(f"mnist_wg_host_test failed:\n{mw}")
    print("PASS mnist_wg_host_test: 8 modes (raw/fused x D2 off/on x WG off/on) x 100 images, 97/100 CNN", flush=True)

    # 5. Chained RTL 100 built-in MNIST CNN images across all 8 modes.
    rtl_res = run_mnist_rtl(out, sim=args.sim, stall=args.stall)

    summary = {
        "status": "PASS",
        "verify_trained_check": "PASS",
        "zedboard_mnist_app_host": {"mlp_correct": 99, "cnn_correct": 97, "mismatches": 0},
        "zedboard_demo_host": demo_res,
        "mnist_wg_host_test": {"modes": 8, "images_per_mode": 100, "cnn_correct": 97, "mismatches": 0},
        "mnist_rtl_chained": rtl_res,
    }
    (out / "mnist_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("ALL MNIST REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    main()
