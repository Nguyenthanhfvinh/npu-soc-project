"""Phase C system qualification: chained RTL replay of frozen CIFAR-10 diagnostic images.

Replays frozen CIFAR-10 diagnostic images through conv1 -> conv2 -> pool1 -> conv3 -> conv4 ->
pool2 -> flatten -> fc10 -> logits -> argmax on zedboard_npu_subsys_v in VGU mode, comparing
C off (pk_en=0) vs C on (pk_en=1) across:
  - shipping cell: VGU, WG on, D2 on  (d2on_wgon_pkoff, d2on_wgon_pkon)
  - D2-off cell:   VGU, WG on, D2 off (d2off_wgon_pkoff, d2off_wgon_pkon)
  - WG-off cell:   VGU, WG off, D2 on (d2on_wgoff_pkoff, d2on_wgoff_pkon)

Also supports --single-bank (ENABLE_PINGPONG=0 via QuestaSim defparam) with PK on/off.

Expected values come strictly from the frozen CIFAR-10 diagnostic manifest (not golden.py),
with an independent 2x2 signed max-pool check against frozen conv2.out and conv4.out.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PKG = ROOT / "p3" / "05_cifar10_vgu"
B_SYSQUAL = ROOT / "p3" / "08_window_gen" / "sysqual"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(B_SYSQUAL))
sys.path.insert(0, str(PKG / "qual"))
sys.path.insert(0, str(PKG))

from layer_cosim import (conv_weights, file_sha, im2col, load_reference, pack_abi10,  # noqa: E402
                         parse_range, raw_logical, sha, tables, vgu_tiles)
from run_cifar_chain import pack_b_only, pack_wg_geom  # noqa: E402
from sim_common import (MAX_SIM_JOBS, compile_sim, run_sim_jobs_parallel, sim_path)  # noqa: E402

CELLS = (
    # name, dma_bits, wg, pk
    ("d2on_wgon_pkoff",  0x0c, True,  False),
    ("d2on_wgon_pkon",   0x0c, True,  True),
    ("d2off_wgon_pkoff", 0x00, True,  False),
    ("d2off_wgon_pkon",  0x00, True,  True),
    ("d2on_wgoff_pkoff", 0x0c, False, False),
    ("d2on_wgoff_pkon",  0x0c, False, True),
)

POOLED_CONVS = {"conv2": "pool1", "conv4": "pool2"}


def pack_pk_geom(wout, hout, op=0):
    return (wout & 0xFF) | ((hout & 0xFF) << 8) | ((op & 0x3) << 16)


def simulate_layer(layer, batch, model, out, sim_info, dma, wg, pk, stall, sim, workers=1):
    name = layer["id"]
    conv = layer["op"] == "conv2d"
    weights = model[name + ".w"]
    b = conv_weights(weights) if conv else weights
    k, n = b.shape
    count = len(batch)
    folder = out / name
    folder.mkdir(parents=True)
    table = folder / "params.tab"
    table.write_text(tables(model, name, n) if conv else "00000000\n" * 96, encoding="utf-8")

    use_wg = conv and wg
    use_pk = conv and pk and (name in POOLED_CONVS)
    h = layer.get("in_hw", 1)
    cin = layer.get("cin", 1)
    m = h * h if conv else 1
    bb = pack_b_only(b, m)
    wg_geom = pack_wg_geom(h, h, cin, 1) if use_wg else 0
    pk_geom = pack_pk_geom(h, h, 0) if use_pk else 0
    ext = dma | (0x60 if conv else 0) | (0x80 if use_wg else 0) | (0x100 if use_pk else 0)

    lines = []
    for idx, x in enumerate(batch):
        if use_wg:
            ab = np.ascontiguousarray(x, dtype=np.int8).tobytes()
        else:
            a = im2col(x) if conv else x.reshape(1, -1)
            ab, _ = pack_abi10(a, b)
        tag = f"img_{idx:03d}"
        data = folder / f"{tag}.bin"
        data.write_bytes(ab + bb)
        out_hex = folder / f"{tag}.out"
        lines.append(
            f"{tag} {m} {n} {k} {ext:x} {wg_geom:x} {pk_geom:x} {len(ab)} {len(bb)} "
            f"{sim_path(data, sim)} {sim_path(table, sim)} {sim_path(out_hex, sim)}\n"
        )

    secs, metrics, sim_meta = run_sim_jobs_parallel(sim_info, lines, folder, stall=stall, workers=workers)
    if len(metrics) != len(lines):
        raise RuntimeError(f"{name}: parsed {len(metrics)} SYSQUAL lines, expected {len(lines)}")

    rows = []
    raw_spans = []
    ordered_metrics = []
    for idx in range(count):
        tag = f"img_{idx:03d}"
        ordered_metrics.append(metrics[tag])
        span = bytes.fromhex((folder / f"{tag}.out").read_text(encoding="utf-8").strip())
        if use_pk:
            raw_spans.append(span)
            mat = np.frombuffer(span, np.int8).reshape(h // 2, h // 2, n)
        elif conv:
            raw_spans.append(span)
            tiles = np.frombuffer(span, np.int8).reshape(m // 8, n // 8, 8, 8)
            mat = tiles.transpose(0, 2, 1, 3).reshape(h, h, n)
        else:
            mat, pad = raw_logical(span, m, n)
            if np.any(pad):
                raise ValueError(f"{name}/{idx}: nonzero padded raw lane")
            mat = mat.reshape(n)
        rows.append(mat)

    out_tensor = np.stack(rows)
    totals = [r["total"] for r in ordered_metrics]
    first = ordered_metrics[0]
    stats = {
        "jobs": count,
        "ext": hex(ext),
        "wg_geom": hex(wg_geom),
        "pk_geom": hex(pk_geom),
        "pk_en": use_pk,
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
        "aw_bursts": first["aw_bursts"],
    }
    if sim_meta.get("sva_total") is not None:
        stats["sva_total"] = sim_meta["sva_total"]
    if sim_meta.get("xcheck_cycles") is not None:
        stats["xcheck_cycles"] = sim_meta["xcheck_cycles"]
    return out_tensor, b"".join(raw_spans), stats, round(secs, 2)


def run_cell(cell_name, dma, wg, pk, gold, images, model, layers, out, sim_info, stall, sim, workers=1):
    cell_dir = out / cell_name
    cell_dir.mkdir(parents=True)
    idx_arr = np.array(images, dtype=np.int64)
    cur = gold["input"][idx_arr].copy()
    checks = {}
    packed_checks = {}
    layer_telemetry = {}
    wall_s = 0.0
    total_xcheck_cyc = 0

    def check(boundary, tensor):
        expected = gold[boundary][idx_arr]
        if tensor.dtype != expected.dtype or not np.array_equal(tensor, expected):
            raise ValueError(f"{cell_name}/{boundary}: tensor differs from frozen reference")
        checks[boundary] = {"bytes": int(tensor.nbytes), "sha256": sha(tensor.tobytes())}

    check("input", cur)

    for layer in layers:
        name, op = layer["id"], layer["op"]
        if op == "maxpool2d":
            if pk:
                # Already pooled inline by the preceding PK conv job; cur IS poolN.out.
                continue
            batch, h, w, c = cur.shape
            cur = cur.reshape(batch, h // 2, 2, w // 2, 2, c).max(axis=(2, 4))
            check(name + ".out", cur)
            continue
        if op == "fc":
            cur = cur.reshape(len(cur), -1)
            check("flatten", cur)

        out_tensor, raw_spans, lstats, secs = simulate_layer(
            layer, cur, model, cell_dir, sim_info, dma, wg, pk, stall, sim, workers=workers
        )
        wall_s += secs
        layer_telemetry[name] = lstats
        total_xcheck_cyc += lstats.get("xcheck_cycles", 0)

        if op == "fc":
            check(name + ".acc", out_tensor)
            logits = out_tensor + model[name + ".bias"]
            check("logits", logits)
            check("argmax", logits.argmax(axis=1).astype(np.uint8).reshape(-1, 1))
            cur = logits
        elif lstats["pk_en"]:
            pool_name = POOLED_CONVS[name]
            # Independent check against both frozen poolN.out and direct 2x2 max of frozen convN.out.
            conv_gold = gold[name + ".out"][idx_arr]
            b_sz, h_dim, w_dim, c_dim = conv_gold.shape
            def_pool = conv_gold.reshape(b_sz, h_dim // 2, 2, w_dim // 2, 2, c_dim).max(axis=(2, 4))
            if not np.array_equal(out_tensor, def_pool):
                raise ValueError(f"{cell_name}/{pool_name}: disagrees with 2x2 signed max of frozen {name}.out")
            check(pool_name + ".out", out_tensor)
            # Raw DDR span must equal compact NHWC poolN.out byte-for-byte.
            if raw_spans != out_tensor.tobytes():
                raise ValueError(f"{cell_name}/{pool_name}: DDR span bytes differ from compact NHWC")
            cur = out_tensor
        else:
            m_dim = layer["in_hw"] * layer["in_hw"]
            n_dim = layer["cout"]
            exp_packed = b"".join(vgu_tiles(gold[name + ".out"][img], m_dim, n_dim) for img in images)
            if raw_spans != exp_packed:
                raise ValueError(f"{cell_name}/{name}.packed_c8 differs from frozen tiles")
            packed_checks[f"diagnostic.{name}.packed_c8"] = {
                "bytes": len(raw_spans),
                "sha256": sha(raw_spans),
            }
            check(name + ".out", out_tensor)
            cur = out_tensor

    ext_seq = [layer_telemetry[l["id"]]["ext"] for l in layers if l["op"] != "maxpool2d"]
    print(
        f"PASS cell {cell_name:18s}: {len(images):3d} chained imgs, ext={ext_seq}, "
        f"boundaries={len(checks)}, packed={len(packed_checks)} ({wall_s:.1f}s)",
        flush=True,
    )
    res = {
        "status": "PASS",
        "dma_options": "on" if dma else "off",
        "wg": "on" if wg else "off",
        "pk": "on" if pk else "off",
        "images": len(images),
        "jobs_total": len(images) * 5,
        "ext_ctrl_seq": ext_seq,
        "wall_seconds": round(wall_s, 2),
        "boundaries": checks,
        "packed_spans": packed_checks,
        "layers": layer_telemetry,
    }
    if sim == "questa":
        res["xcheck_total_cycles"] = total_xcheck_cyc
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--images", default="0-99")
    ap.add_argument("--sim", choices=("verilator", "questa"), default="verilator")
    ap.add_argument("--stall", action="store_true")
    ap.add_argument("--single-bank", action="store_true", help="ENABLE_PINGPONG=0 (QuestaSim only)")
    ap.add_argument("--cells", default="d2on_wgon_pkoff,d2on_wgon_pkon")
    ap.add_argument("--workers", type=int, default=2, help="parallel Verilator processes (max 2)")
    args = ap.parse_args()

    if args.workers > MAX_SIM_JOBS:
        args.workers = MAX_SIM_JOBS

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
    cell_map = {name: (dma, wg, pk) for name, dma, wg, pk in CELLS}
    for c in selected:
        if c not in cell_map:
            raise ValueError(f"unknown cell {c}")

    sim_info = compile_sim(args.sim, out, single_bank=args.single_bank)
    cell_results = {}
    for cname in selected:
        dma, wg, pk = cell_map[cname]
        cell_results[cname] = run_cell(
            cname, dma, wg, pk, gold, images, model, layers, out, sim_info,
            args.stall, args.sim, workers=args.workers,
        )

    # Cross-cell identity on all common boundaries (input, conv1.out, pool1.out, conv3.out,
    # pool2.out, flatten, fc10.acc, logits, argmax) and common packed spans (conv1, conv3).
    common_bounds = ("input", "conv1.out", "pool1.out", "conv3.out", "pool2.out",
                     "flatten", "fc10.acc", "logits", "argmax")
    common_packed = ("diagnostic.conv1.packed_c8", "diagnostic.conv3.packed_c8")
    ref_cell = selected[0]
    for cname in selected[1:]:
        for b in common_bounds:
            if cell_results[cname]["boundaries"][b] != cell_results[ref_cell]["boundaries"][b]:
                raise ValueError(f"boundary {b} differs between {ref_cell} and {cname}")
        for p in common_packed:
            if cell_results[cname]["packed_spans"][p] != cell_results[ref_cell]["packed_spans"][p]:
                raise ValueError(f"packed span {p} differs between {ref_cell} and {cname}")

    summary = {
        "status": "PASS",
        "simulator": args.sim,
        "simulator_version": sim_info["version"],
        "stall": args.stall,
        "enable_pingpong": 0 if args.single_bank else 1,
        "images": len(images),
        "image_range": args.images,
        "manifest_sha256": file_sha(ref / "manifest.json"),
        "model_sha256": file_sha(PKG / "artifacts" / "int8.npz"),
        "cross_cell_common_digest_identity": True,
        "cells": cell_results,
    }
    (out / "chain_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"ALL {len(selected)} CELLS PASS ({len(images)} imgs, pp={0 if args.single_bank else 1}, stall={args.stall})")


if __name__ == "__main__":
    main()
