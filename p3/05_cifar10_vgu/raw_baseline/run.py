"""Capture both fixed passes of one mode (raw or vgu) in a new directory and verify them
against the frozen tensor bytes."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import shutil
import struct
import subprocess
import zipfile

import numpy as np

from build import HERE, HW, MODEL, RUN_MAGIC, digest, read, write, WORKLOAD

TIMER_HZ = 333333333
HEADER = struct.Struct("<4IQ2I4I8I32s32s")
STAGES = ("cfg", "prep", "gemm", "post", "pool")
MODES = {"raw": 0, "vgu": 1}
DMA_POLICIES = {"auto": 0, "off": 2, "on": 4}  # OR with control word 3, mode in bit 0
WG_POLICIES = {"off": 0, "on": 8}             # OR with control word 3, bit 3
PK_POLICIES = {"off": 0, "on": 16}            # OR with control word 3, bit 4 (vgu mode only)
DMA_PAIR = 0x0c
WG_EN_BIT = 0x80
PK_EN_BIT = 0x100
NPU_IDENT = (0x4E505530, 0x00010000, 0x5A454431)
STATUS = {0: "OK", 2: "BAD_CONTROL", 3: "INPUT_READ", 4: "NPU_INIT", 5: "EXT_STATE", 6: "JOB_ERROR",
          7: "RECORD_SIZE", 8: "OUTPUT_WRITE", 9: "VGU_UNSUPPORTED", 10: "BAD_VGU_PARAMS",
          11: "VGU_PARAM_LOAD", 12: "MODE_READBACK", 13: "VGU_PARAM_READBACK", 14: "DMA_GUARD",
          15: "DMA_PAIR_UNSUPPORTED", 16: "WG_UNSUPPORTED", 17: "WG_GEOM_ERROR",
          18: "PK_UNSUPPORTED", 19: "PK_GEOM_ERROR"}


class RunError(RuntimeError):
    pass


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


def expected_packed(logical, m, n):
    """VGU-L-07 tile bytes (padded rows/columns 0) from the frozen logical NHWC tensor."""
    count = logical.shape[0]
    mt, nt = -(-m // 8), -(-n // 8)
    grid = np.zeros((count, mt*8, nt*8), dtype=np.int8)
    grid[:, :m, :n] = logical.reshape(count, m, n)
    return grid.reshape(count, mt, 8, nt, 8).transpose(0, 1, 3, 2, 4).reshape(count, -1)


def pk_layers(contract, pk):
    """Layers whose job pools inline: a VGU convolution followed by a max-pool tensor."""
    names = [t["boundary"] for t in contract["tensors"]]
    return {a.split(".")[0]: b for a, b in zip(names, names[1:])
            if a.endswith(".out") and b.startswith("pool")} if pk == "on" else {}


def check_header(payload, mode, count, meta, result, dma_policy="auto", wg="off", pooled=()):
    (magic, processed, pl_hz, options, load, run_mode, caps, npu_id, abi, ext_id, jobs,
     *rest) = HEADER.unpack_from(payload)
    job_ext, model_sha, fw_sha = rest[:8], rest[8].hex(), rest[9].hex()
    alloc = meta["allocation"]
    has_pair = (caps & DMA_PAIR) == DMA_PAIR
    want_dma = DMA_PAIR if meta.get("dma_policy_control") and dma_policy != "off" and has_pair else 0
    want_ext = [want_dma |
                (int(a["vgu_mode_bits"], 16) if mode == "vgu" else 0) |
                (WG_EN_BIT if wg == "on" and a["post"].startswith("vgu") else 0) |
                (PK_EN_BIT if a["layer"] in pooled else 0)
                for a in alloc]
    checks = {
        "magic": magic == RUN_MAGIC, "count": processed == count, "pl_hz": pl_hz == 100000000,
        "dma_request_supported": dma_policy != "on" or has_pair,
        "dma_options_readback": options == want_dma, "mode": run_mode == MODES[mode],
        "identity": (npu_id, abi, ext_id) == NPU_IDENT, "jobs": jobs == len(alloc),
        "job_mode_readback": list(job_ext[:jobs]) == want_ext,
        "model_sha256": model_sha == meta["model_sha256"] == digest(MODEL),
        "firmware_sha256": fw_sha == meta["firmware_sha256"],
        "vgu_capability": mode != "vgu" or bool(caps & 1),
    }
    result.update(model_load_ticks=load, model_load_us=load*1e6/TIMER_HZ, ext_ctrl=options,
                  pl_hz=pl_hz, samples=processed, mode=mode, capabilities=dict(
                      raw=caps, vgu=bool(caps & 1), cnn_int8=bool(caps & 2), dma_opts=caps & 0xC),
                  npu_id=hex(npu_id), abi_version=hex(abi), ext_id=hex(ext_id),
                  job_ext_ctrl=[hex(v) for v in job_ext[:jobs]],
                  firmware_sha256=fw_sha, model_sha256=model_sha, header_checks=checks)
    bad = [k for k, ok in checks.items() if not ok]
    if bad:
        raise ValueError(f"run header check failed: {', '.join(bad)}")


def analyze(payload, pas, mode, meta, contract, gold, reference, out, result, dma_policy="auto", wg="off", pk="off"):
    names = [j["layer"] for j in contract["gemm"]]
    classes = contract["gemm"][-1]["N"]
    count = len(gold["test_indices"][pas])
    pooled = pk_layers(contract, pk)
    check_header(payload, mode, count, meta, result, dma_policy, wg, pooled)
    parity = result["parity"] = {}
    if pas == "diagnostic":
        rows = np.frombuffer(payload, dtype="u1", offset=HEADER.size).reshape(count, -1)
        jobs = {j["layer"]: j for j in contract["gemm"]}
        pos = 0
        packed = {}
        for t in contract["tensors"]:
            layer = t["boundary"].split(".")[0]
            job = jobs.get(layer)
            name = pas+"."+t["boundary"]+".bin"
            if layer in pooled and t["boundary"] != pooled[layer]:
                continue  # inline pooling: only the poolN.out span reaches DDR
            if mode == "vgu" and t["boundary"].endswith(".acc") and job["post"].startswith("vgu"):
                # No raw accumulator exists on the VGU path: the slot holds the packed C span.
                end = pos + job["c_bytes_vgu"]
                packed[layer] = rows[:, pos:end]
                pos = end
                continue
            end = pos + t["bytes"]
            verify_tensor(rows[:, pos:end], name, gold, reference, parity)
            pos = end
        if pos != rows.shape[1]:
            raise ValueError("unexpected diagnostic record length")
        for layer, data in packed.items():
            job = jobs[layer]
            logical = np.fromfile(reference/f"{pas}.{layer}.out.bin", dtype=np.int8).reshape(count, -1)
            want = expected_packed(logical, job["M"], job["N"])
            got = data.view(np.int8)
            if not np.array_equal(got, want):
                img, byte = map(int, np.argwhere(got != want)[0])
                raise ValueError(f"{layer} packed C span differs: image {img} byte {byte} "
                                 f"{got[img, byte]} != {want[img, byte]}")
            parity[f"{pas}.{layer}.packed_c8"] = dict(bytes=int(data.size),
                                                     sha256=hashlib.sha256(data.tobytes()).hexdigest(),
                                                     padded_lanes_zero=True)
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
    cpu = [STAGES.index(s) for s in ("cfg", "prep", "post", "pool")]
    timings["cpu"] = rows["stages"][:, :, cpu].sum(axis=(1, 2))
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


def run_status(log, returncode):
    """Decode the firmware status line (host) or control-block readback (board)."""
    text = log.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"status=(\d+)(?: detail=0x([0-9a-fA-F]+) image=(\d+))?", text)
    code = int(match.group(1)) if match else returncode
    info = dict(code=code, name=STATUS.get(code, "UNKNOWN"), returncode=returncode)
    if match and match.group(2):
        detail = int(match.group(2), 16)
        info.update(detail=detail, detail_signed=detail - (1 << 32) if detail >> 31 else detail,
                    image=int(match.group(3)))
    return info


def run(build, reference, out, mode, xsdb, dma_policy="auto", hardware=None, wg="off", pk="off"):
    meta = read(build/"build.json")
    if meta.get("app") != "bench":
        raise ValueError("build is not the CIFAR-10 benchmark")
    exe = build/meta["executable"]
    board = meta["target"] == "board"
    if dma_policy not in DMA_POLICIES or (dma_policy == "on" and not meta.get("dma_policy_control")):
        raise ValueError("selected firmware build does not support the requested DMA policy")
    if wg not in WG_POLICIES:
        raise ValueError("unknown wg policy")
    if pk not in PK_POLICIES or (pk == "on" and mode != "vgu"):
        raise ValueError("pk needs vgu mode")
    hw = hardware or HW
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
    report = dict(backend=meta["target"], mode=mode, started_utc=now(), warmup_images=0,
                  timer_hz=TIMER_HZ, completion="poll", dma_policy=dma_policy,
                  executable_sha256=digest(out/exe.name), firmware_sha256=meta["firmware_sha256"],
                  model_sha256=digest(MODEL), inputs={k: v for k, v in refs.items() if ".input." in k},
                  passes={})
    if board:
        impl = read(hw/"implementation.json")
        bit = hw/impl["bitstream"]["file"]
        xsa = hw/impl["xsa"]["file"]
        for key, path in (("bitstream", bit), ("xsa", xsa)):
            report[key+"_sha256"] = digest(path)
            if report[key+"_sha256"] != impl[key]["sha256"]:
                raise ValueError(f"{key} hash mismatch")
        with zipfile.ZipFile(xsa) as z:
            z.extract("ps7_init.tcl", out)
    else:
        report["bitstream_sha256"] = None  # host emulation of the VGU v1 ABI
    for pas in ("diagnostic", "board"):
        dest = out/(pas+".bin")
        inp = reference/(pas+".input.bin")
        phase = report["passes"][pas] = dict(started_utc=now())
        if board:
            key = "diagnostic_record_" + mode if pas == "diagnostic" else None
            record_bytes = (meta["records"][key] if key else
                            4*contract["gemm"][-1]["N"] + 16 + 8*len(STAGES)*len(contract["gemm"]))
            if key:
                jobs = {j["layer"]: j for j in contract["gemm"]}
                record_bytes -= sum(jobs[n]["c_bytes_vgu"] + jobs[n]["M"]*jobs[n]["N"]
                                    for n in pk_layers(contract, pk))
            size = HEADER.size + len(gold["test_indices"][pas]) * record_bytes
            control = MODES[mode] | (DMA_POLICIES[dma_policy] if meta.get("dma_policy_control") else 0) | WG_POLICIES[wg] | PK_POLICIES[pk]
            cmd = [xsdb, HERE/"profile.tcl", bit, out/"ps7_init.tcl", out/exe.name, meta["done_pc"],
                   inp, str(int(pas == "diagnostic")), str(control), str(size), dest]
        else:
            cmd = [out/exe.name, pas, mode, inp, dest]
            if meta.get("dma_policy_control"):
                cmd.append(dma_policy)
                if wg == "on" or pk == "on":
                    cmd.append("wg_" + wg)
                if pk == "on":
                    cmd.append("pk_on")
        phase["command"] = [str(item) for item in cmd]
        write(out/"summary.json", report)
        log = out/(pas+".log")
        with log.open("w", encoding="utf-8") as f:
            proc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=900)
        phase["finished_utc"] = now()
        phase["status"] = run_status(log, proc.returncode)
        if proc.returncode or phase["status"]["code"]:
            report["result"] = "FAILED"
            write(out/"summary.json", report)
            raise RunError(f"{pas} pass failed: {phase['status']}")
        analyze(dest.read_bytes(), pas, mode, meta, contract, gold, reference, out, phase, dma_policy, wg, pk)
        effective = dict(a_broadcast=False, trim_k=bool(phase["ext_ctrl"] & 4),
                         dma_pipe=bool(phase["ext_ctrl"] & 8))
        if report.setdefault("gemm_options", effective) != effective:
            raise ValueError("diagnostic and timed DMA readbacks differ")
        write(out/"summary.json", report)
    report["finished_utc"] = now()
    report["result"] = "PASS"
    write(out/"summary.json", report)
    vgu_note = " (VGU layers: packed C spans incl. padded lanes)" if mode == "vgu" else ""
    print(f"{meta['target']} {mode}: diagnostic boundaries x 100{vgu_note}, "
          "logits and predictions x 1000 byte-exact")
    print("mean e2e us:", report["passes"]["board"]["microseconds"]["e2e"]["mean"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--mode", choices=sorted(MODES), required=True)
    parser.add_argument("--xsdb", help="program the board and capture both passes")
    parser.add_argument("--dma-options", choices=DMA_POLICIES, default="auto")
    parser.add_argument("--wg", choices=WG_POLICIES, default="off")
    parser.add_argument("--pk", choices=PK_POLICIES, default="off")
    parser.add_argument("--hardware", type=Path, help="staged board handoff with hash-pinned implementation.json")
    args = parser.parse_args()
    run(args.build.resolve(), args.reference.resolve(), args.out.resolve(), args.mode, args.xsdb,
        args.dma_options, args.hardware, args.wg, args.pk)
