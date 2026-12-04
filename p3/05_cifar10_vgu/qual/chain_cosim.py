"""Replay the diagnostic set through two independent RTL chains (raw and VGU dispatch).

Run under Linux/WSL: python3 -B chain_cosim.py REFERENCE FRESH_OUTPUT
Only pixels enter either chain. Compare a completed boundary before consuming it.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from layer_cosim import (PKG, conv_weights, file_sha, im2col, load_reference, pack_abi10,
                         raw_logical, rtl_sources, sha, tables)

sys.path.insert(0, str(PKG))
from reference import requant


def run_logged(command, log):
    with log.open("w", encoding="utf-8") as stream:
        subprocess.run(command, cwd=log.parent, stdout=stream, stderr=subprocess.STDOUT, check=True)


def simulate_layer(layer, values, model, out, exe, dma):
    name = layer["id"]
    conv = layer["op"] == "conv2d"
    weights = model[name + ".w"]
    b = conv_weights(weights) if conv else weights
    k, n = b.shape
    count = len(values["raw"])
    folder = out / name
    folder.mkdir()
    table = folder / "params.tab"
    table.write_text(tables(model, name, n) if conv else "00000000\n" * 96, encoding="utf-8")
    lines = []
    for mode, batch in values.items():
        ext = dma | (0x60 if conv and mode == "vgu" else 0)
        for index, x in enumerate(batch):
            a = im2col(x) if conv else x.reshape(1, -1)
            m = len(a)
            ab, bb = pack_abi10(a, b)
            tag = f"{mode}_{index:03d}"
            data = folder / (tag + ".bin")
            data.write_bytes(ab + bb)
            lines.append(f"{tag} {m} {n} {k} {ext:x} {len(ab)} {len(bb)} "
                         f"{data} {table} {folder / (tag + '.out')}\n")
    jobs = folder / "jobs.txt"
    jobs.write_text("".join(lines), encoding="utf-8")
    log = folder / "sim.log"
    run_logged([exe, f"+JOBS={jobs}"], log)
    if f"PASS vgu_layer_tb: {len(lines)} jobs," not in log.read_text(encoding="utf-8"):
        raise ValueError(f"{name}: incomplete RTL job stream")
    outputs = {}
    for mode in values:
        rows = []
        for index in range(count):
            path = folder / f"{mode}_{index:03d}.out"
            span = bytes.fromhex(path.read_text(encoding="utf-8"))
            if conv and mode == "vgu":
                # All frozen conv layers have full 8x8 output tiles (VGU-L-07).
                tiles = np.frombuffer(span, np.int8).reshape(m // 8, n // 8, 8, 8)
                mat = tiles.transpose(0, 2, 1, 3).reshape(m, n)
            else:
                mat, pad = raw_logical(span, m, n)
                if np.any(pad):
                    raise ValueError(f"{name}/{mode}/{index}: nonzero padded raw lane")
            rows.append(mat)
        shape = (count, layer["in_hw"], layer["in_hw"], n) if conv else (count, n)
        outputs[mode] = np.stack(rows).reshape(shape)
    return outputs


def main(reference, out, dma=0x0c):
    out.mkdir(parents=True, exist_ok=False)
    if file_sha(reference / "manifest.json") != file_sha(PKG / "reports/goldens.json"):
        raise ValueError("reference manifest differs from the frozen diagnostic set")
    _, gold = load_reference(reference)
    with np.load(PKG / "artifacts/int8.npz") as archive:
        model = dict(archive)
    layers = json.loads((PKG / "graph.json").read_text(encoding="utf-8"))["layers"]
    sources = rtl_sources()
    obj = out / "obj"
    exe = obj / "vgu_layer_tb"
    cmd = ["verilator", "--binary", "--timing", "--timescale", "1ns/1ps", "--assert",
           "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "vgu_layer_tb",
           "--Mdir", str(obj), "-o", exe.name, "-j", "4", *map(str, sources)]
    run_logged(cmd, out / "compile.log")
    values = {mode: gold["input"].copy() for mode in ("raw", "vgu")}
    checks = {mode: {} for mode in values}

    def check(mode, boundary, tensor):
        expected = gold[boundary]
        if tensor.dtype != expected.dtype or not np.array_equal(tensor, expected):
            raise ValueError(f"{mode}/{boundary}: tensor differs from frozen reference")
        checks[mode][boundary] = {"bytes": tensor.nbytes, "sha256": sha(tensor.tobytes())}

    for layer in layers:
        name, op = layer["id"], layer["op"]
        if op == "maxpool2d":
            for mode, x in values.items():
                batch, h, w, c = x.shape
                values[mode] = x.reshape(batch, h//2, 2, w//2, 2, c).max(axis=(2, 4))
                check(mode, name + ".out", values[mode])
            continue
        if op == "fc":
            for mode, x in values.items():
                values[mode] = x.reshape(len(x), -1)
                check(mode, "flatten", values[mode])
        outputs = simulate_layer(layer, values, model, out, exe, dma)
        for mode, x in outputs.items():
            if mode == "raw" or op == "fc":
                check(mode, name + ".acc", x)
            if op == "fc":
                logits = x + model[name + ".bias"]
                check(mode, "logits", logits)
                check(mode, "argmax", logits.argmax(axis=1).astype(np.uint8).reshape(-1, 1))
            else:
                if mode == "raw":
                    x = requant(x, model[name + ".bias"], model[name + ".m0"],
                                model[name + ".shift"], relu=True)
                check(mode, name + ".out", x)
                values[mode] = x
    count = len(gold["input"])
    record = dict(status="PASS", diagnostic_images=count, jobs_per_mode=count*5,
                  dma_options="on" if dma else "off", raw_ext=hex(dma),
                  vgu_conv_ext=hex(dma | 0x60), fc10_ext=hex(dma), boundaries=checks,
                  manifest_sha256=file_sha(reference / "manifest.json"), compile=cmd,
                  verilator=subprocess.check_output(["verilator", "--version"], text=True).strip(),
                  simulator_sha256=file_sha(exe), model_sha256=file_sha(PKG / "artifacts/int8.npz"))
    (out / "chain.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"PASS {count} chained images per mode through conv1..4 and fc10")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dma-options", choices=("on", "off"), default="on",
                        help="enable TRIM_K and DMA_PIPE together (default on)")
    args = parser.parse_args()
    main(args.reference.resolve(), args.out.resolve(), 0x0c if args.dma_options == "on" else 0)
