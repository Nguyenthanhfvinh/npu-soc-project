"""Run the frozen CIFAR-10 layers through the ZedBoard RTL and compare every boundary byte for byte.

For each selected diagnostic image, conv1..conv4 use ABI 1.0 A/B layout, A-broadcast off,
per-layer VGU tables and selectable TRIM_K + DMA_PIPE (on by default). The input comes from the
frozen input of that layer (input, conv1.out, pool1.out, conv3.out). fc10 runs as a raw INT32 job
on the frozen flatten tensor. Optionally the convolutions are also run in raw mode.

Checks:
  VGU conv span  == frozen convN.out rearranged to VGU-L-07 tiles (padded lanes 0)
  raw conv span  == frozen convN.acc (INT32 tiles, VGU-L-06)
  fc10 span      == frozen fc10.acc; acc + bias == frozen logits; argmax == frozen argmax

Usage (fresh output directory):
  python -B layer_cosim.py <verify.py out dir> <out dir> [--images 0-99] [--raw-images 0-9]
                           [--sim questa|verilator] [--stall]
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ROOT = PKG.parents[1]
ZB = ROOT / "fpga" / "zedboard"
CONVS = ("conv1", "conv2", "conv3", "conv4")
LAYER_INPUT = {"conv1": "input", "conv2": "conv1.out", "conv3": "pool1.out", "conv4": "conv3.out"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(Path(path).read_bytes())


def parse_range(text):
    out = []
    for part in text.split(","):
        if "-" in part:
            lo, hi = part.split("-")
            out.extend(range(int(lo), int(hi) + 1))
        elif part:
            out.append(int(part))
    return out


def load_reference(ref):
    manifest = json.loads((ref / "manifest.json").read_text())
    tensors = {}
    for name, meta in manifest["files"].items():
        if not name.startswith("diagnostic."):
            continue
        key = name[len("diagnostic."):-len(".bin")]
        data = (ref / name).read_bytes()
        if sha(data) != meta["sha256"]:
            raise SystemExit(f"reference file {name} does not match its manifest digest")
        tensors[key] = np.frombuffer(data, dtype=np.dtype(meta["dtype"])).reshape(meta["shape"])
    return manifest, tensors


def im2col(x, k=3):
    """x: (H, W, C) int8 -> (H*W, k*k*C), K index = (i*k + j)*C + c."""
    h, w, c = x.shape
    pad = np.pad(x, ((k // 2, k // 2), (k // 2, k // 2), (0, 0)))
    cols = [pad[i:i + h, j:j + w, :] for i in range(k) for j in range(k)]
    return np.concatenate(cols, axis=2).reshape(h * w, k * k * c)


def conv_weights(w):
    """w: (Cout, kh, kw, Cin) -> (kh*kw*Cin, Cout) with the im2col K order."""
    cout = w.shape[0]
    return np.ascontiguousarray(w.reshape(cout, -1).T)


def pack_abi10(a, b):
    """ABI 1.0 tile layout without A-broadcast or TRIM_K: (A bytes, B bytes)."""
    m, k = a.shape
    n = b.shape[1]
    mt, nt, q = -(-m // 8), -(-n // 8), -(-k // 64)
    ap = np.zeros((mt * 8, q * 64), np.int8)
    ap[:m, :k] = a
    bp = np.zeros((q * 64, nt * 8), np.int8)
    bp[:k, :n] = b
    at = ap.reshape(mt, 8, q, 64).transpose(0, 2, 3, 1)            # (mt, q, 64, 8)
    at = np.broadcast_to(at[:, None], (mt, nt, q, 64, 8))
    bt = bp.reshape(q, 64, nt, 8).transpose(2, 0, 1, 3)            # (nt, q, 64, 8)
    bt = np.broadcast_to(bt[None], (mt, nt, q, 64, 8))
    return np.ascontiguousarray(at).tobytes(), np.ascontiguousarray(bt).tobytes()


def vgu_tiles(logical, m, n):
    """VGU-L-07 bytes of a logical (M, N) INT8 tensor (padded rows and columns 0)."""
    mt, nt = -(-m // 8), -(-n // 8)
    grid = np.zeros((mt * 8, nt * 8), np.int8)
    grid[:m, :n] = logical.reshape(m, n)
    return grid.reshape(mt, 8, nt, 8).transpose(0, 2, 1, 3).tobytes()


def raw_logical(span, m, n):
    """INT32 tiles (VGU-L-06) -> logical (M, N) and the padded-lane values."""
    mt, nt = -(-m // 8), -(-n // 8)
    tiles = np.frombuffer(span, "<i4").reshape(mt, nt, 8, 8)
    grid = tiles.transpose(0, 2, 1, 3).reshape(mt * 8, nt * 8)
    pad = np.concatenate([grid[m:, :].ravel(), grid[:m, n:].ravel()])
    return grid[:m, :n], pad


def tables(model, layer, n):
    bias = np.zeros(32, np.uint32)
    m0 = np.zeros(32, np.uint32)
    shift = np.zeros(32, np.uint32)
    bias[:n] = model[layer + ".bias"].astype(np.int64) & 0xFFFFFFFF
    m0[:n] = model[layer + ".m0"]
    shift[:n] = model[layer + ".shift"]
    return "".join(f"{int(v):08x}\n" for v in np.concatenate([bias, m0, shift]))


def build_jobs(tensors, model, images, raw_images, out, dma_bits=0):
    jobs, meta = [], []
    data_dir = out / "jobs"
    data_dir.mkdir(parents=True)
    for img in images:
        modes = ["vgu"] + (["raw"] if img in raw_images else [])
        for layer in CONVS:
            x = tensors[LAYER_INPUT[layer]][img]
            a = im2col(x)
            b = conv_weights(model[layer + ".w"])
            m, k = a.shape
            n = b.shape[1]
            ab, bb = pack_abi10(a, b)
            for mode in modes:
                name = f"i{img:03d}_{layer}_{mode}"
                data = data_dir / f"{name}.bin"
                data.write_bytes(ab + bb)
                tab = data_dir / f"{name}.tab"
                tab.write_text(tables(model, layer, n))
                ext = dma_bits | (0x60 if mode == "vgu" else 0)
                jobs.append((name, m, n, k, ext, len(ab), len(bb), data, tab, data_dir / f"{name}.out"))
                meta.append({"name": name, "image": img, "layer": layer, "mode": mode, "m": m, "n": n, "k": k})
        flat = tensors["flatten"][img].reshape(1, -1)
        ab, bb = pack_abi10(flat, model["fc10.w"])
        name = f"i{img:03d}_fc10_raw"
        data = data_dir / f"{name}.bin"
        data.write_bytes(ab + bb)
        tab = data_dir / f"{name}.tab"
        tab.write_text("00000000\n" * 96)
        jobs.append((name, 1, 10, flat.shape[1], dma_bits, len(ab), len(bb), data, tab, data_dir / f"{name}.out"))
        meta.append({"name": name, "image": img, "layer": "fc10", "mode": "raw", "m": 1, "n": 10, "k": flat.shape[1]})
    lines = []
    for name, m, n, k, ext, la, lb, data, tab, res in jobs:
        lines.append(f"{name} {m} {n} {k} {ext:x} {la} {lb} {data.as_posix()} {tab.as_posix()} {res.as_posix()}\n")
    (out / "jobs.txt").write_text("".join(lines))
    return meta


def rtl_sources():
    rtl = sorted((ZB / "rtl").glob("*.sv")) + [ZB / "rtl/zedboard_npu_subsys_v.v"]
    return rtl + [ROOT / "p4/assertions/npu_assertions.sv", ZB / "sim/cnn_postproc_properties.sv",
                  ZB / "sim/vgu_layer_tb.sv"]


def run(cmd, cwd, log):
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, text=True)
    return r.returncode, time.time() - t0


def to_wsl(path):
    p = Path(path).resolve().as_posix()
    return f"/mnt/{p[0].lower()}{p[2:]}" if len(p) > 1 and p[1] == ":" else p


def simulate(sim, out, stall):
    srcs = rtl_sources()
    plus = ["+JOBS=" + (out / "jobs.txt").as_posix()] + (["+STALL"] if stall else [])
    if sim == "questa":
        rc, _ = run(["vlib", "work"], out, out / "vlib.log")
        rc, _ = run(["vlog", "-sv", "-timescale", "1ns/1ps", *srcs], out, out / "compile.log")
        if rc:
            raise SystemExit(f"vlog failed, see {out / 'compile.log'}")
        rc, secs = run(["vsim", "-c", "work.vgu_layer_tb", *plus, "-do", "run -all; quit -f"], out, out / "sim.log")
        cmds = [["vlog", "-sv", "-timescale", "1ns/1ps", "<rtl/*.sv> zedboard_npu_subsys_v.v npu_assertions.sv cnn_postproc_properties.sv vgu_layer_tb.sv"],
                ["vsim", "-c", "work.vgu_layer_tb", *plus, "-do", "run -all; quit -f"]]
    else:
        wsrcs = [to_wsl(s) for s in srcs]
        mdir = to_wsl(out / "obj")
        build = ["verilator", "--binary", "--timing", "--timescale", "1ns/1ps", "--assert", "-Wno-fatal", "-Wno-lint",
                 "-Wno-style", "--top-module", "vgu_layer_tb", "--Mdir", mdir, "-o", "vgu_layer_tb", "-j", "4", *wsrcs]
        rc, _ = run(["wsl", "-e", *build], out, out / "compile.log")
        if rc:
            raise SystemExit(f"verilator failed, see {out / 'compile.log'}")
        wplus = ["+JOBS=" + to_wsl(out / "jobs_wsl.txt")] + (["+STALL"] if stall else [])
        text = (out / "jobs.txt").read_text()
        (out / "jobs_wsl.txt").write_text("".join(
            " ".join(f[:7] + [to_wsl(x) for x in f[7:]]) + "\n" for f in (l.split() for l in text.splitlines())))
        rc, secs = run(["wsl", "-e", mdir + "/vgu_layer_tb", *wplus], out, out / "sim.log")
        cmds = [["verilator", *build[1:]], [mdir + "/vgu_layer_tb", *wplus]]
    log = (out / "sim.log").read_text(errors="replace")
    if rc or "PASS vgu_layer_tb" not in log:
        raise SystemExit(f"simulation failed (rc={rc}), see {out / 'sim.log'}")
    return cmds, secs, log


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--images", default="0-9")
    ap.add_argument("--raw-images", default="0-1")
    ap.add_argument("--sim", choices=("questa", "verilator"), default="questa")
    ap.add_argument("--stall", action="store_true")
    ap.add_argument("--dma-options", choices=("on", "off"), default="on",
                    help="enable TRIM_K and DMA_PIPE together (default on)")
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit("select a fresh output directory")
    a.out.mkdir(parents=True)
    out = a.out.resolve()
    manifest, tensors = load_reference(a.reference.resolve())
    model = dict(np.load(PKG / "artifacts/int8.npz"))
    images, raw_images = parse_range(a.images), set(parse_range(a.raw_images))
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta = build_jobs(tensors, model, images, raw_images, out, 0x0c if a.dma_options == "on" else 0)
    cmds, secs, log = simulate(a.sim, out, a.stall)
    cycles = {}
    for line in log.splitlines():
        if "[LAYER " in line and " DONE " in line:
            name = line.split("[LAYER ")[1].split("]")[0].strip()
            cycles[name] = {"total": int(line.split("total=")[1].split()[0]),
                            "dma_wr": int(line.split("dma_wr=")[1].split()[0])}
    results, failures = [], []
    for job in meta:
        span = bytes.fromhex((out / "jobs" / f"{job['name']}.out").read_text().strip())
        img, layer, m, n = job["image"], job["layer"], job["m"], job["n"]
        row = dict(job, span_bytes=len(span), span_sha256=sha(span), **cycles.get(job["name"], {}))
        if layer == "fc10":
            acc, pad = raw_logical(span, m, n)
            logits = acc.astype(np.int64) + model["fc10.bias"]
            row["acc_match"] = bool(np.array_equal(acc[0], tensors["fc10.acc"][img]))
            row["logits_match"] = bool(np.array_equal(logits[0], tensors["logits"][img].astype(np.int64)))
            row["argmax_match"] = int(np.argmax(logits[0])) == int(tensors["argmax"][img][0])
            row["pad_zero"] = bool(np.all(pad == 0))
            ok = row["acc_match"] and row["logits_match"] and row["argmax_match"] and row["pad_zero"]
        elif job["mode"] == "vgu":
            exp = vgu_tiles(tensors[layer + ".out"][img], m, n)
            row["expected_sha256"] = sha(exp)
            ok = row["match"] = span == exp
            if not ok:
                diff = np.flatnonzero(np.frombuffer(span, np.int8) != np.frombuffer(exp, np.int8))
                row["mismatched_bytes"], row["first_mismatch"] = int(diff.size), int(diff[0])
        else:
            acc, pad = raw_logical(span, m, n)
            exp = tensors[layer + ".acc"][img].reshape(m, n)
            row["match"] = bool(np.array_equal(acc, exp))
            row["pad_zero"] = bool(np.all(pad == 0))
            ok = row["match"] and row["pad_zero"]
        row["pass"] = bool(ok)
        results.append(row)
        if not ok:
            failures.append(job["name"])
    vgu_jobs = [r for r in results if r["mode"] == "vgu"]
    record = {
        "status": "PASS" if not failures else "FAIL",
        "scope": "CIFAR-10 diagnostic images through zedboard_npu_subsys_v RTL, per-layer jobs from frozen boundary tensors",
        "started_utc": started,
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "simulator": a.sim, "dma_options": a.dma_options, "stall": a.stall, "sim_wall_seconds": round(secs, 1),
        "commands": cmds,
        "images": images, "raw_images": sorted(raw_images),
        "jobs": len(results), "failures": failures,
        "vgu_layer_jobs": len(vgu_jobs), "vgu_layer_matches": sum(r["pass"] for r in vgu_jobs),
        "raw_conv_jobs": sum(1 for r in results if r["mode"] == "raw" and r["layer"] != "fc10"),
        "fc10_jobs": sum(1 for r in results if r["layer"] == "fc10"),
        "fc10_logit_matches": sum(1 for r in results if r["layer"] == "fc10" and r.get("logits_match")),
        "argmax_matches": sum(1 for r in results if r["layer"] == "fc10" and r.get("argmax_match")),
        "packed_write_bytes_per_image": {l: next((r["span_bytes"] for r in vgu_jobs if r["layer"] == l), None) for l in CONVS},
        "raw_write_bytes_per_image": {l: next((r["span_bytes"] for r in results if r["mode"] == "raw" and r["layer"] == l), None)
                                      for l in (*CONVS, "fc10")},
        "reference_manifest_sha256": file_sha(a.reference / "manifest.json"),
        "model_sha256": file_sha(PKG / "artifacts/int8.npz"),
        "sources_sha256": {p.relative_to(ROOT).as_posix(): file_sha(p) for p in rtl_sources() + [Path(__file__).resolve()]},
        "results": results,
    }
    (out / "layer_cosim.json").write_text(json.dumps(record, indent=1) + "\n")
    print(f"{record['status']}: {record['jobs']} jobs, VGU layers {record['vgu_layer_matches']}/{record['vgu_layer_jobs']}, "
          f"fc10 logits {record['fc10_logit_matches']}/{record['fc10_jobs']}, argmax {record['argmax_matches']}/{record['fc10_jobs']}, "
          f"sim {secs:.0f} s")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
