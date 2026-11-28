"""Capture both fixed passes in a new directory and verify against frozen tensor bytes."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import zipfile

import numpy as np

from build import HERE, HW, MODEL, WORKLOAD, digest, read, write

TIMER_HZ = 333333333
HEADER = struct.Struct("<4IQ")
STAGES = ("prep", "gemm", "post", "pool")


def now():
    return datetime.now(timezone.utc).isoformat()


def stats(values):
    return {k: round(float(v), 3) for k, v in zip(("min", "median", "mean", "p95", "max"),
            (np.min(values), np.median(values), np.mean(values),
             np.percentile(values, 95), np.max(values)))}


def verify_tensor(data, name, gold, reference, parity):
    raw = data.tobytes()
    actual = hashlib.sha256(raw).hexdigest()
    expected = gold["files"][name]["sha256"]
    if actual != expected:
        wanted = (reference/name).read_bytes()
        first = next(i for i, (a, b) in enumerate(zip(raw, wanted)) if a != b)
        raise ValueError(f"{name} first difference at byte {first}: {raw[first]} != {wanted[first]}")
    parity[name] = dict(bytes=len(raw), sha256=actual)


def analyze(payload, mode, contract, gold, reference, out, result):
    names = [j["layer"] for j in contract["gemm"]]
    classes = contract["gemm"][-1]["N"]
    count = len(gold["test_indices"][mode])
    magic, processed, pl_hz, options, load = HEADER.unpack_from(payload)
    if (magic, processed, pl_hz, options) != (0x52415731, count, 100000000, 0):
        raise ValueError(f"bad run header: {magic:x}/{processed}/{pl_hz}/{options}")
    result.update(model_load_ticks=load, model_load_us=load*1e6/TIMER_HZ,
                  ext_ctrl=options, pl_hz=pl_hz, samples=count)
    parity = result["parity"] = {}
    if mode == "diagnostic":
        rows = np.frombuffer(payload, dtype="u1", offset=HEADER.size).reshape(count, -1)
        pos = 0
        for t in contract["tensors"]:
            end = pos + t["bytes"]
            verify_tensor(rows[:, pos:end], mode+"."+t["boundary"]+".bin", gold, reference, parity)
            pos = end
        if pos != rows.shape[1]:
            raise ValueError("unexpected diagnostic record length")
        return
    dtype = np.dtype([("logits", "<i4", (classes,)), ("prediction", "<u4"), ("reserved", "<u4"),
                      ("stages", "<u8", (len(names), len(STAGES))), ("e2e", "<u8")])
    rows = np.frombuffer(payload, dtype=dtype, offset=HEADER.size)
    if len(rows) != count or np.any(rows["prediction"] >= classes):
        raise ValueError("invalid timed record")
    verify_tensor(rows["logits"], "board.logits.bin", gold, reference, parity)
    predictions = rows["prediction"].astype("u1")
    verify_tensor(predictions, "board.argmax.bin", gold, reference, parity)
    labels = np.fromfile(reference/"board.labels.bin", dtype="u1")
    result["correct"] = int(np.count_nonzero(labels == predictions))
    timings = {}
    for j, name in enumerate(names):
        for k, stage in enumerate(STAGES):
            timings[name+"."+stage] = rows["stages"][:, j, k]
    timings["cpu"] = rows["stages"][:, :, [0, 2, 3]].sum(axis=(1, 2))
    timings["e2e"] = rows["e2e"]
    if np.any(rows["stages"].sum(axis=(1, 2)) > rows["e2e"]):
        raise ValueError("stage times exceed elapsed time")
    with (out/"samples.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["test_index", "label", "prediction", *timings])
        for i, idx in enumerate(gold["test_indices"]["board"]):
            w.writerow([idx, labels[i], predictions[i], *(v[i] for v in timings.values())])
    result["ticks"] = {k: stats(v) for k, v in timings.items()}
    result["microseconds"] = {k: stats(v*(1e6/TIMER_HZ)) for k, v in timings.items()}


def run(build, reference, out, xsdb):
    meta = read(build/"build.json")
    exe = build/meta["executable"]
    board = meta["target"] == "board"
    gold = read(WORKLOAD/"reports/goldens.json")
    contract = read(WORKLOAD/"reports/derived.json")
    if digest(exe) != meta["executable_sha256"] or digest(MODEL) != meta["model_sha256"]:
        raise ValueError("build provenance mismatch")
    if board and not xsdb:
        raise ValueError("board build requires --xsdb")
    if xsdb and not board:
        raise ValueError("--xsdb requires a board build")
    refs = {name: info["sha256"] for name, info in gold["files"].items()
            if name.startswith(("diagnostic.", "board."))}
    for name, expected in refs.items():
        if digest(reference/name) != expected:
            raise ValueError(f"frozen artifact mismatch: {name}")
    out.mkdir(parents=True, exist_ok=False)
    shutil.copy2(exe, out/exe.name)
    shutil.copy2(build/"build.json", out/"build.json")
    report = dict(backend=meta["target"], started_utc=now(), warmup_images=0,
                  timer_hz=TIMER_HZ, completion="poll", executable_sha256=digest(out/exe.name),
                  model_sha256=digest(MODEL), inputs={k: v for k, v in refs.items() if ".input." in k},
                  passes={})
    if board:
        impl = read(HW/"implementation.json")
        bit = HW/impl["bitstream"]["file"]
        xsa = HW/impl["xsa"]["file"]
        for key, path in (("bitstream", bit), ("xsa", xsa)):
            report[key+"_sha256"] = digest(path)
            if report[key+"_sha256"] != impl[key]["sha256"]:
                raise ValueError(f"{key} hash mismatch")
        with zipfile.ZipFile(xsa) as z:
            z.extract("ps7_init.tcl", out)
    for mode in ("diagnostic", "board"):
        dest = out/(mode+".bin")
        inp = reference/(mode+".input.bin")
        phase = report["passes"][mode] = dict(started_utc=now())
        if board:
            if mode == "diagnostic":
                record_bytes = sum(t["bytes"] for t in contract["tensors"])
            else:
                record_bytes = 4*contract["gemm"][-1]["N"] + 16 + 32*len(contract["gemm"])
            size = HEADER.size + len(gold["test_indices"][mode]) * record_bytes
            cmd = [xsdb, HERE/"profile.tcl", bit, out/"ps7_init.tcl", out/exe.name, meta["done_pc"],
                   inp, str(int(mode == "diagnostic")), str(size), dest]
        else:
            cmd = [out/exe.name, mode, inp, dest]
        phase["command"] = [str(item) for item in cmd]
        write(out/"summary.json", report)
        with (out/(mode+".log")).open("w", encoding="utf-8") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=900)
        phase["finished_utc"] = now()
        analyze(dest.read_bytes(), mode, contract, gold, reference, out, phase)
        write(out/"summary.json", report)
    report["finished_utc"] = now()
    write(out/"summary.json", report)
    print(f"{meta['target']}: 15 boundaries x 100, logits and predictions x 1000 byte-exact")
    print("mean e2e us:", report["passes"]["board"]["microseconds"]["e2e"]["mean"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--xsdb", help="program the board and capture both passes")
    args = parser.parse_args()
    run(args.build.resolve(), args.reference.resolve(), args.out.resolve(), args.xsdb)
