"""Build the raw/VGU CIFAR-10 firmware (or the VGU dispatch self-test) into a fresh directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
WORKLOAD = HERE.parent
SW = WORKLOAD.parents[1] / "fpga/zedboard/sw"
HW = SW.parent / "reports/soc_100mhz"
MODEL = WORKLOAD / "artifacts/int8.npz"
DIRECTED = WORKLOAD / "artifacts/directed.json"
sys.path.insert(0, str(WORKLOAD))
from derive_contract import derive

# Physical map shared with run.py / profile.tcl (all inside the 16 MiB DMA window except I/O).
A_BASE, B_BASE, C_BASE = 0x10000000, 0x10400000, 0x10800000
CONTROL_BASE, MAILBOX = 0x10FE0000, 0x10FFFF00
INPUT_BASE, OUTPUT_BASE, ELF_LIMIT = 0x04000000, 0x05000000, 0x04000000
C_GUARD_BYTES = 4096
MAX_JOBS = 8
RUN_MAGIC = 0x43494632  # "CIF2": run record with mode and identity fields
TEST_MAGIC = 0x56545354  # "VTST": VGU dispatch self-test
APPS = {"bench": ("baseline.c", "cifar10"), "vgutest": ("vgu_selftest.c", "vgutest")}
FIRMWARE_SOURCES = [SW / "zedboard_npu_driver.c", SW / "zedboard_npu_driver.h",
                    SW / "boot_a9.S", SW / "zynq_ddr.ld"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def source_digest(paths):
    """Firmware identity: SHA-256 over the sources (line endings normalized) in fixed order."""
    h = hashlib.sha256()
    for path in paths:
        data = path.read_bytes().replace(b"\r\n", b"\n")
        h.update(path.name.encode() + b"\0" + len(data).to_bytes(8, "little") + data)
    return h.hexdigest()


def c_bytes(name, hexdigest):
    values = ",".join(f"0x{b:02x}" for b in bytes.fromhex(hexdigest))
    return f"static const uint8_t {name}[32] = {{{values}}};"


def model_header(out, firmware_sha):
    graph = read(WORKLOAD / "graph.json")
    contract = derive(graph)
    if contract != read(WORKLOAD / "reports/derived.json") or not contract["totals"]["all_checks_pass"]:
        raise ValueError("graph or limits differ from frozen contract")
    gold = read(WORKLOAD / "reports/goldens.json")
    if digest(MODEL) != gold["int8_sha256"]:
        raise ValueError("checkpoint hash mismatch")
    jobs = contract["gemm"]
    tensors = contract["tensors"]
    if len(jobs) > MAX_JOBS:
        raise ValueError("too many jobs for the run record")
    # Diagnostic record: VGU jobs export their packed C span in place of the INT32 accumulator.
    vgu_span = {j["layer"]+".acc": j["c_bytes_vgu"] for j in jobs if j["post"].startswith("vgu")}
    diag_raw = sum(t["bytes"] for t in tensors)
    diag_vgu = sum(vgu_span.get(t["boundary"], t["bytes"]) for t in tensors)
    limits = dict(CLASS_COUNT=jobs[-1]["N"], JOB_COUNT=len(jobs), MAX_JOBS=MAX_JOBS,
                  MAX_ACT=max(j["M"]*j["N"] for j in jobs),
                  MAX_PAD_K=max(j["k_chunks"]*64 for j in jobs),
                  INPUT_BYTES=tensors[0]["bytes"], DIAG_BYTES_RAW=diag_raw, DIAG_BYTES_VGU=diag_vgu,
                  DIAG_COUNT=len(gold["test_indices"]["diagnostic"]),
                  BOARD_COUNT=len(gold["test_indices"]["board"]),
                  C_GUARD_BYTES=C_GUARD_BYTES, RUN_MAGIC=f"0x{RUN_MAGIC:08x}u",
                  CONTROL_BASE=f"UINT32_C(0x{CONTROL_BASE:08x})")
    lines = [f"#define {k} {v}" for k, v in limits.items()]
    lines += [c_bytes("model_sha256", digest(MODEL)), c_bytes("firmware_sha256", firmware_sha)]
    types = {"int8": "int8_t", "uint8": "uint8_t", "int32": "int32_t", "uint32": "uint32_t"}
    with np.load(MODEL, allow_pickle=False) as model:
        for name, arr in model.items():
            values = arr.ravel()
            lines.append(f"static const {types[arr.dtype.name]} {name.replace('.', '_')}[] = {{")
            for pos in range(0, len(values), 32):
                lines.append(",".join(map(str, values[pos:pos+32])) + ",")
            lines.append("};")
    lines.append("static const struct layer layers[JOB_COUNT] = {")
    inventory = []
    addr = B_BASE
    layers = graph["layers"]
    for job in jobs:
        name = job["layer"]
        i = next(i for i, l in enumerate(layers) if l["id"] == name)
        l = layers[i]
        conv = l["op"] == "conv2d"
        pool = i+1 < len(layers) and layers[i+1]["op"] == "maxpool2d"
        post = job["post"]
        if post not in ("vgu_relu", "raw_int32") or (post == "vgu_relu") != conv:
            raise ValueError(f"{name}: post '{post}' is not supported by this firmware")
        vgu = post == "vgu_relu"
        if vgu and job["N"] > 32:
            raise ValueError(f"{name}: VGU layer has N > 32")
        values = [l.get("in_hw", 1), l.get("cin", 1), job["N"], job["K"], job["M"], int(pool),
                  int(vgu), int(vgu), name+"_w", name+"_bias", name+"_m0" if conv else "NULL",
                  name+"_shift" if conv else "NULL", f"0x{addr:x}u"]
        lines.append("  {" + ", ".join(map(str, values)) + "},")
        end = addr + job["b_bytes"]
        c_max = job["c_bytes_raw"] + C_GUARD_BYTES
        if A_BASE + job["a_bytes"] > B_BASE or end > C_BASE or C_BASE + c_max > CONTROL_BASE:
            raise ValueError(f"{name} exceeds physical allocation")
        if (vgu and job["tiles"]*64 != job["c_bytes_vgu"]) or job["tiles"]*256 != job["c_bytes_raw"]:
            raise ValueError(f"{name}: C span differs from VGU-L-06/07")
        inventory.append(dict(layer=name, M=job["M"], N=job["N"], K=job["K"], post=post,
                              vgu_mode_bits=hex(0x60) if vgu else hex(0),
                              actions=job["actions"], a_base=hex(A_BASE), a_bytes=job["a_bytes"],
                              b_base=hex(addr), b_bytes=job["b_bytes"], c_base=hex(C_BASE),
                              c_bytes_raw=job["c_bytes_raw"],
                              c_bytes_vgu=job["c_bytes_vgu"] if vgu else None,
                              c_guard=[hex(C_BASE + job["c_bytes_raw" if not vgu else "c_bytes_vgu"]),
                                       C_GUARD_BYTES]))
        addr = end
    (out / "model.h").write_text("\n".join(lines + ["};", ""]), encoding="utf-8")
    return inventory, dict(diagnostic_record_raw=diag_raw, diagnostic_record_vgu=diag_vgu)


def directed_header(out):
    """VGU-P-05 directed vectors as C tables for the dispatch self-test."""
    d = read(DIRECTED)
    seq = d["sequence"]
    m, n = seq["shape"]
    lines = [f"#define TEST_MAGIC 0x{TEST_MAGIC:08x}u",
             f"#define CONTROL_BASE UINT32_C(0x{CONTROL_BASE:08x})",
             f"#define SCALAR_COUNT {len(d['scalar'])}", f"#define SEQ_M {m}", f"#define SEQ_N {n}",
             "struct scalar_case { int64_t acc, bias; uint32_t m0; uint8_t shift; int8_t none, relu; };",
             "static const struct scalar_case scalars[SCALAR_COUNT] = {"]
    for s in d["scalar"]:
        lines.append(f"  {{{s['acc']}LL, {s['bias']}LL, {s['m0']}u, {s['shift']}, "
                     f"{s['expected_none']}, {s['expected_relu']}}},")
    lines.append("};")
    acc = [v for row in seq["acc"] for v in row]
    if max(map(abs, acc)) > 127:
        raise ValueError("directed accumulators must be INT8 to be formed as identity GEMMs")
    lines.append("static const int8_t seq_acc[SEQ_M*SEQ_N] = {" + ",".join(map(str, acc)) + "};")
    for key, ctype in (("bias", "int32_t"), ("m0", "uint32_t"), ("shift", "uint8_t")):
        lines.append(f"static const {ctype} seq_{key}[SEQ_N] = {{" +
                     ",".join(f"{v}u" if ctype == "uint32_t" else str(v) for v in seq[key]) + "};")
    modes = []
    for k, job in enumerate(seq["jobs"]):
        data = bytes.fromhex(job["packed_hex"])
        modes.append({"RAW": "0", "VGU_RELU": "ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU",
                      "VGU_NONE": "ZB_EXT_VGU_EN"}[job["mode"]])
        lines.append(f"static const uint8_t seq_job{k}[{len(data)}] = {{" +
                     ",".join(str(b) for b in data) + "};")
    lines.append(f"#define SEQ_JOBS {len(modes)}")
    lines.append("static const uint32_t seq_mode[SEQ_JOBS] = {" + ", ".join(modes) + "};")
    lines.append("static const uint8_t *const seq_expected[SEQ_JOBS] = {" +
                 ", ".join(f"seq_job{k}" for k in range(len(modes))) + "};")
    lines.append("static const uint32_t seq_bytes[SEQ_JOBS] = {" +
                 ", ".join(f"sizeof(seq_job{k})" for k in range(len(modes))) + "};")
    (out / "directed.h").write_text("\n".join(lines + [""]), encoding="utf-8")


def elf_symbols(cc, exe):
    nm = Path(cc).with_name(Path(cc).name.replace("gcc", "nm"))
    symbols = {}
    for line in subprocess.check_output([nm, "-n", "-S", exe], text=True).splitlines():
        fields = line.split()
        if len(fields) == 4:
            symbols[fields[3]] = (int(fields[0], 16), int(fields[1], 16))
        elif len(fields) == 3:
            symbols[fields[2]] = (int(fields[0], 16), 0)
    return symbols


def build(out, target, cc, app):
    out.mkdir(parents=True, exist_ok=False)
    source, stem = APPS[app]
    firmware_sha = source_digest([HERE / source, *FIRMWARE_SOURCES])
    if app == "bench":
        inventory, records = model_header(out, firmware_sha)
    else:
        directed_header(out)
        inventory, records = None, None
    arm = target == "board"
    if not cc and arm:
        vite = Path("C:/Xilinx/2025.1/gnu/aarch32/nt/gcc-arm-none-eabi/bin/arm-none-eabi-gcc.exe")
        cc = str(vite) if vite.exists() else "arm-none-eabi-gcc"
    cc = shutil.which(cc or "gcc")
    if not cc:
        raise ValueError("supply a compiler with --cc")
    exe = f"{stem}.elf" if arm else f"{stem}-host.exe"
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11", "-I.", "-I"+str(SW)]
    if arm:
        flags += ["-mcpu=cortex-a9", "-marm", "-mfpu=vfpv3", "-mfloat-abi=hard",
                  "-ffreestanding", "-fno-strict-aliasing", "-nostartfiles", "-Wl,--build-id=none",
                  "-T"+str(SW/"zynq_ddr.ld"), str(SW/"boot_a9.S")]
    else:
        flags += ["-DZEDBOARD_HOST_EMULATION"]
    command = [cc, *flags, str(SW/"zedboard_npu_driver.c"), str(HERE/source), "-o", exe]
    subprocess.run(command, cwd=out, check=True)
    meta = dict(app=app, target=target, executable=exe, executable_sha256=digest(out/exe),
                firmware_sha256=firmware_sha, model_sha256=digest(MODEL),
                compiler=subprocess.check_output([cc, "--version"], text=True).splitlines()[0],
                command=command)
    if inventory is not None:
        meta.update(dma_policy_control=True, packed_chunk_stride_bytes=512,
                    allocation=inventory, records=records, physical=dict(
            a_buffer=hex(A_BASE), b_resident=hex(B_BASE), c_buffer=hex(C_BASE),
            control=hex(CONTROL_BASE), mailbox=hex(MAILBOX), input=hex(INPUT_BASE),
            output=hex(OUTPUT_BASE), c_guard_bytes=C_GUARD_BYTES))
    if arm:
        symbols = elf_symbols(cc, out/exe)
        if symbols["_vector_table"][0] != 0x100000 or symbols["_svc_stack_top"][0] >= ELF_LIMIT:
            raise ValueError("ELF overlaps input or has wrong vector address")
        cached = {}
        for name in ("activation", "logical_acc", "tile_a", "input_data", "result", "h"):
            if name in symbols:
                base, size = symbols[name]
                if base + size > ELF_LIMIT:
                    raise ValueError(f"{name} overlaps the debugger input region")
                cached[name] = dict(base=hex(base), bytes=size)
        meta["cached_buffers"] = cached
        meta["done_pc"] = hex(symbols["_zb_jtag_done"][0])
    write(out/"build.json", meta)
    print(exe, meta["executable_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("board", "host"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--cc")
    parser.add_argument("--app", choices=sorted(APPS), default="bench")
    args = parser.parse_args()
    build(args.out.resolve(), args.target, args.cc, args.app)
