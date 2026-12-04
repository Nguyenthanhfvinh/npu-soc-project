"""Phase B system qualification: chained RTL replay of frozen CIFAR-10 diagnostic images.

Replays the frozen diagnostic set (default: all 100 images) through conv1..conv4 + fc10 on
zedboard_npu_subsys_v for all four matched cells (D2 off/on x WG off/on), in both raw and VGU
paths. Evaluates shipping bypass cells (WG off) before WG-on comparisons, checks all 15 raw
boundaries, 11 VGU logical boundaries and 4 physical packed C spans byte-for-byte against the
frozen manifest (logits and argmax included), and records per-layer PL cycles and HP0 bytes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PKG = ROOT / "p3" / "05_cifar10_vgu"
ZB = ROOT / "fpga" / "zedboard"

sys.path.insert(0, str(PKG / "qual"))
sys.path.insert(0, str(PKG))
from layer_cosim import (conv_weights, file_sha, im2col, load_reference, pack_abi10,
                         parse_range, raw_logical, sha, tables, to_wsl, vgu_tiles)
from reference import requant

SYSQUAL_COLS = (
    "total rd_a rd_b comp ol_a ol_b collect wr wg_row_dma "
    "bytes_a bytes_b bytes_c win_a win_b win_c actions"
).split()

CELLS = (
    ("d2off_wgoff", 0x00, False),
    ("d2off_wgon",  0x00, True),
    ("d2on_wgoff",  0x0c, False),
    ("d2on_wgon",   0x0c, True),
)


def rtl_sources():
    rtl = sorted((ZB / "rtl").glob("*.sv")) + [ZB / "rtl" / "zedboard_npu_subsys_v.v"]
    return rtl + [
        ROOT / "p4" / "assertions" / "npu_assertions.sv",
        ZB / "sim" / "cnn_postproc_properties.sv",
        HERE / "wg_sysqual_tb.sv",
    ]


def pack_b_only(b, m):
    """ABI 1.0 tile layout for B replicated across MT spatial row tiles."""
    k, n = b.shape
    mt, nt, q = -(-m // 8), -(-n // 8), -(-k // 64)
    bp = np.zeros((q * 64, nt * 8), np.int8)
    bp[:k, :n] = b
    bt = bp.reshape(q, 64, nt, 8).transpose(2, 0, 1, 3)  # (nt, q, 64, 8)
    bt = np.broadcast_to(bt[None], (mt, nt, q, 64, 8))
    return np.ascontiguousarray(bt).tobytes()


def pack_wg_geom(w, h, cin, pad):
    return (w & 0xFF) | ((h & 0xFF) << 8) | ((cin & 0xFF) << 16) | ((pad & 1) << 24)


def run_cmd(cmd, cwd, log):
    t0 = time.time()
    with log.open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, text=True)
    return r.returncode, time.time() - t0


def sim_path(path, sim):
    p = Path(path).resolve()
    if sim == "verilator" and os.name == "nt":
        return to_wsl(p)
    return p.as_posix()


def compile_sim(sim, out):
    srcs = rtl_sources()
    if sim == "questa":
        rc, _ = run_cmd(["vlib", "work"], out, out / "vlib.log")
        if rc:
            raise SystemExit(f"vlib failed, see {out / 'vlib.log'}")
        rc, secs = run_cmd(["vlog", "-sv", "-timescale", "1ns/1ps", *srcs], out, out / "compile.log")
        if rc:
            raise SystemExit(f"vlog failed, see {out / 'compile.log'}")
        ver = subprocess.check_output(["vsim", "-version"], text=True).strip()
        return {"sim": "questa", "work": out, "version": ver, "compile_s": round(secs, 2)}

    obj = out / "obj"
    obj.mkdir(parents=True, exist_ok=True)
    wsrcs = [sim_path(s, "verilator") for s in srcs]
    mdir = sim_path(obj, "verilator")
    build = [
        "verilator", "--binary", "--timing", "--timescale", "1ns/1ps", "--assert",
        "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "wg_sysqual_tb",
        "--Mdir", mdir, "-o", "wg_sysqual_tb", "-j", "4", *wsrcs,
    ]
    cmd = (["wsl", "-e", *build] if os.name == "nt" else build)
    rc, secs = run_cmd(cmd, out, out / "compile.log")
    if rc:
        raise SystemExit(f"verilator compile failed, see {out / 'compile.log'}")
    ver_cmd = (["wsl", "-e", "verilator", "--version"] if os.name == "nt" else ["verilator", "--version"])
    ver = subprocess.check_output(ver_cmd, text=True).strip()
    return {"sim": "verilator", "exe": obj / "wg_sysqual_tb", "version": ver, "compile_s": round(secs, 2)}


def run_sim_jobs(sim_info, jobs_file, log_file, stall=False):
    sim = sim_info["sim"]
    plus = ["+JOBS=" + sim_path(jobs_file, sim)] + (["+STALL"] if stall else [])
    if sim == "questa":
        cmd = ["vsim", "-c", "work.wg_sysqual_tb", *plus, "-do", "run -all; quit -f"]
        rc, secs = run_cmd(cmd, sim_info["work"], log_file)
    else:
        exe = sim_path(sim_info["exe"], "verilator")
        run = [exe, *plus]
        cmd = (["wsl", "-e", *run] if os.name == "nt" else run)
        rc, secs = run_cmd(cmd, jobs_file.parent, log_file)
    text = log_file.read_text(encoding="utf-8", errors="replace")
    if rc or "PASS wg_sysqual_tb:" not in text:
        raise RuntimeError(f"simulation failed (rc={rc}), see {log_file}")
    if sim == "questa":
        # Check for assertion failures in Questa transcript.
        if re.search(r"Errors:\s*[1-9]", text) or "Fatal:" in text:
            raise RuntimeError(f"Questa reported errors/fatals, see {log_file}")
    metrics = {}
    for line in text.splitlines():
        s = line[2:].strip() if line.startswith("# ") else line.strip()
        if s.startswith("SYSQUAL "):
            parts = s.split()
            tag = parts[1]
            vals = [int(x) for x in parts[2:]]
            metrics[tag] = dict(zip(SYSQUAL_COLS, vals, strict=True))
    return secs, metrics


def run_sim_jobs_parallel(sim_info, lines, folder, stall=False, workers=1):
    jobs = folder / "jobs.txt"
    jobs.write_text("".join(lines), encoding="utf-8")
    n_workers = max(1, min(workers, len(lines))) if sim_info["sim"] == "verilator" else 1
    if n_workers == 1:
        return run_sim_jobs(sim_info, jobs, folder / "sim.log", stall=stall)
    chunks = [lines[i::n_workers] for i in range(n_workers)]
    chunk_jobs = []
    for k, ch in enumerate(chunks):
        jf = folder / f"jobs_w{k}.txt"
        jf.write_text("".join(ch), encoding="utf-8")
        chunk_jobs.append((jf, folder / f"sim_w{k}.log"))
    t0 = time.time()
    merged = {}
    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        futs = [pool.submit(run_sim_jobs, sim_info, jf, lf, stall) for jf, lf in chunk_jobs]
        for fut in futs:
            _, m = fut.result()
            merged.update(m)
    return time.time() - t0, merged


def simulate_layer(layer, values, model, out, sim_info, dma, wg, stall, sim, workers=1):
    name = layer["id"]
    conv = layer["op"] == "conv2d"
    weights = model[name + ".w"]
    b = conv_weights(weights) if conv else weights
    k, n = b.shape
    count = len(values["raw"])
    folder = out / name
    folder.mkdir(parents=True)
    table = folder / "params.tab"
    table.write_text(tables(model, name, n) if conv else "00000000\n" * 96, encoding="utf-8")

    use_wg = conv and wg
    h = layer.get("in_hw", 1)
    cin = layer.get("cin", 1)
    m = h * h if conv else 1
    bb = pack_b_only(b, m)
    wg_geom = pack_wg_geom(h, h, cin, 1) if use_wg else 0

    lines = []
    for mode, batch in values.items():
        ext = dma | (0x60 if conv and mode == "vgu" else 0) | (0x80 if use_wg else 0)
        for idx, x in enumerate(batch):
            if use_wg:
                ab = np.ascontiguousarray(x, dtype=np.int8).tobytes()
            else:
                a = im2col(x) if conv else x.reshape(1, -1)
                ab, _ = pack_abi10(a, b)
            tag = f"{mode}_{idx:03d}"
            data = folder / f"{tag}.bin"
            data.write_bytes(ab + bb)
            out_hex = folder / f"{tag}.out"
            lines.append(
                f"{tag} {m} {n} {k} {ext:x} {wg_geom:x} {len(ab)} {len(bb)} "
                f"{sim_path(data, sim)} {sim_path(table, sim)} {sim_path(out_hex, sim)}\n"
            )

    secs, metrics = run_sim_jobs_parallel(sim_info, lines, folder, stall=stall, workers=workers)
    if len(metrics) != len(lines):
        raise RuntimeError(f"{name}: parsed {len(metrics)} SYSQUAL lines, expected {len(lines)}")

    outputs = {}
    packed_spans = {}
    layer_stats = {}
    for mode in values:
        rows = []
        raw_spans = []
        mode_metrics = []
        for idx in range(count):
            tag = f"{mode}_{idx:03d}"
            mode_metrics.append(metrics[tag])
            span = bytes.fromhex((folder / f"{tag}.out").read_text(encoding="utf-8").strip())
            if conv and mode == "vgu":
                raw_spans.append(span)
                tiles = np.frombuffer(span, np.int8).reshape(m // 8, n // 8, 8, 8)
                mat = tiles.transpose(0, 2, 1, 3).reshape(m, n)
            else:
                mat, pad = raw_logical(span, m, n)
                if np.any(pad):
                    raise ValueError(f"{name}/{mode}/{idx}: nonzero padded raw lane")
            rows.append(mat)
        shape = (count, h, h, n) if conv else (count, n)
        outputs[mode] = np.stack(rows).reshape(shape)
        if conv and mode == "vgu":
            packed_spans[mode] = b"".join(raw_spans)
        # Summarize deterministic per-layer PL cycles and HP0 bytes across the batch.
        totals = [r["total"] for r in mode_metrics]
        first = mode_metrics[0]
        layer_stats[mode] = {
            "jobs": count,
            "ext": hex(dma | (0x60 if conv and mode == "vgu" else 0) | (0x80 if use_wg else 0)),
            "wg_geom": hex(wg_geom),
            "total_cyc_min": min(totals),
            "total_cyc_max": max(totals),
            "total_cyc_first": first["total"],
            "comp_cyc": first["comp"],
            "rd_a_cyc": first["rd_a"],
            "rd_b_cyc": first["rd_b"],
            "ol_a_cyc": first["ol_a"],
            "ol_b_cyc": first["ol_b"],
            "collect_cyc": first["collect"],
            "wr_cyc": first["wr"],
            "wg_row_dma_cyc": first["wg_row_dma"],
            "bytes_a": first["bytes_a"],
            "bytes_b": first["bytes_b"],
            "bytes_c": first["bytes_c"],
            "actions": first["actions"],
        }
    return outputs, packed_spans, layer_stats, round(secs, 2)


def run_cell(cell_name, dma, wg, gold, images, model, layers, out, sim_info, stall, sim, workers=1):
    cell_dir = out / cell_name
    cell_dir.mkdir(parents=True)
    idx_arr = np.array(images, dtype=np.int64)
    values = {mode: gold["input"][idx_arr].copy() for mode in ("raw", "vgu")}
    checks = {mode: {} for mode in values}
    packed_checks = {}
    layer_telemetry = {}
    wall_s = 0.0

    def check(mode, boundary, tensor):
        expected = gold[boundary][idx_arr]
        if tensor.dtype != expected.dtype or not np.array_equal(tensor, expected):
            raise ValueError(f"{cell_name}/{mode}/{boundary}: tensor differs from frozen reference")
        checks[mode][boundary] = {"bytes": int(tensor.nbytes), "sha256": sha(tensor.tobytes())}

    for mode in ("raw", "vgu"):
        check(mode, "input", values[mode])

    for layer in layers:
        name, op = layer["id"], layer["op"]
        if op == "maxpool2d":
            for mode, x in values.items():
                batch, h, w, c = x.shape
                values[mode] = x.reshape(batch, h // 2, 2, w // 2, 2, c).max(axis=(2, 4))
                check(mode, name + ".out", values[mode])
            continue
        if op == "fc":
            for mode, x in values.items():
                values[mode] = x.reshape(len(x), -1)
                check(mode, "flatten", values[mode])

        outputs, packed_spans, lstats, secs = simulate_layer(
            layer, values, model, cell_dir, sim_info, dma, wg, stall, sim, workers=workers
        )
        wall_s += secs
        layer_telemetry[name] = lstats

        for mode, x in outputs.items():
            if mode == "raw" or op == "fc":
                check(mode, name + ".acc", x)
            if op == "fc":
                logits = x + model[name + ".bias"]
                check(mode, "logits", logits)
                check(mode, "argmax", logits.argmax(axis=1).astype(np.uint8).reshape(-1, 1))
            else:
                if mode == "vgu":
                    m_dim = layer["in_hw"] * layer["in_hw"]
                    n_dim = layer["cout"]
                    exp_packed = b"".join(
                        vgu_tiles(gold[name + ".out"][img], m_dim, n_dim) for img in images
                    )
                    got_packed = packed_spans["vgu"]
                    if got_packed != exp_packed:
                        raise ValueError(f"{cell_name}/vgu/{name}.packed_c8 differs from frozen tiles")
                    packed_checks[f"diagnostic.{name}.packed_c8"] = {
                        "bytes": len(got_packed),
                        "sha256": sha(got_packed),
                    }
                if mode == "raw":
                    x = requant(
                        x, model[name + ".bias"], model[name + ".m0"], model[name + ".shift"], relu=True
                    )
                check(mode, name + ".out", x)
                values[mode] = x

    print(
        f"PASS cell {cell_name}: {len(images)} chained images x 2 modes (raw, vgu), "
        f"15 raw + 11 vgu logical + 4 packed spans exact ({wall_s:.1f}s)",
        flush=True,
    )
    return {
        "status": "PASS",
        "dma_options": "on" if dma else "off",
        "wg": "on" if wg else "off",
        "images": len(images),
        "jobs_total": len(images) * 5 * 2,
        "wall_seconds": round(wall_s, 2),
        "boundaries": checks,
        "packed_spans": packed_checks,
        "layers": layer_telemetry,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--images", default="0-99")
    ap.add_argument("--sim", choices=("verilator", "questa"), default="verilator")
    ap.add_argument("--stall", action="store_true")
    ap.add_argument("--cells", default="d2off_wgoff,d2off_wgon,d2on_wgoff,d2on_wgon")
    ap.add_argument("--workers", type=int, default=1, help="parallel Verilator processes per layer")
    args = ap.parse_args()

    ref = args.reference.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    if file_sha(ref / "manifest.json") != file_sha(PKG / "reports" / "goldens.json"):
        raise ValueError("reference manifest differs from frozen p3/05_cifar10_vgu/reports/goldens.json")

    _, gold = load_reference(ref)
    with np.load(PKG / "artifacts" / "int8.npz") as archive:
        model = dict(archive)
    layers = json.loads((PKG / "graph.json").read_text(encoding="utf-8"))["layers"]
    images = parse_range(args.images)

    selected = [c.strip() for c in args.cells.split(",") if c.strip()]
    cell_map = {name: (dma, wg) for name, dma, wg in CELLS}
    for c in selected:
        if c not in cell_map:
            raise ValueError(f"unknown cell {c}")

    sim_info = compile_sim(args.sim, out)
    cell_results = {}
    for cname in selected:
        dma, wg = cell_map[cname]
        cell_results[cname] = run_cell(
            cname, dma, wg, gold, images, model, layers, out, sim_info, args.stall, args.sim, workers=args.workers
        )

    # Verify cross-cell digest identity (all cells must match the shipping bypass digests).
    ref_cell = selected[0]
    ref_b = cell_results[ref_cell]["boundaries"]
    ref_p = cell_results[ref_cell]["packed_spans"]
    for cname in selected[1:]:
        if cell_results[cname]["boundaries"] != ref_b:
            raise ValueError(f"logical boundary digests differ between {ref_cell} and {cname}")
        if cell_results[cname]["packed_spans"] != ref_p:
            raise ValueError(f"packed C span digests differ between {ref_cell} and {cname}")

    summary = {
        "status": "PASS",
        "simulator": args.sim,
        "simulator_version": sim_info["version"],
        "stall": args.stall,
        "images": len(images),
        "image_range": args.images,
        "manifest_sha256": file_sha(ref / "manifest.json"),
        "model_sha256": file_sha(PKG / "artifacts" / "int8.npz"),
        "cross_cell_digest_identity": True,
        "cells": cell_results,
    }
    (out / "chain_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"ALL {len(selected)} CELLS PASS ({len(images)} images/mode, cross-cell digests identical)")


if __name__ == "__main__":
    main()
