"""Build the raw baseline from the frozen checkpoint into a fresh directory."""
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
sys.path.insert(0, str(WORKLOAD))
from derive_contract import derive


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def model_header(out):
    graph = read(WORKLOAD / "graph.json")
    contract = derive(graph)
    if contract != read(WORKLOAD / "reports/derived.json") or not contract["totals"]["all_checks_pass"]:
        raise ValueError("graph or limits differ from frozen contract")
    if digest(MODEL) != read(WORKLOAD / "reports/goldens.json")["int8_sha256"]:
        raise ValueError("checkpoint hash mismatch")
    jobs = contract["gemm"]
    tensors = contract["tensors"]
    limits = dict(CLASS_COUNT=jobs[-1]["N"], JOB_COUNT=len(jobs),
                  MAX_ACT=max(j["M"]*j["N"] for j in jobs),
                  MAX_PAD_K=max(j["k_chunks"]*64 for j in jobs),
                  INPUT_BYTES=tensors[0]["bytes"], DIAG_BYTES=sum(t["bytes"] for t in tensors))
    lines = [f"#define {k} {v}" for k, v in limits.items()]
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
    addr = 0x10400000
    layers = graph["layers"]
    for job in jobs:
        name = job["layer"]
        i = next(i for i, l in enumerate(layers) if l["id"] == name)
        l = layers[i]
        conv = l["op"] == "conv2d"
        pool = i+1 < len(layers) and layers[i+1]["op"] == "maxpool2d"
        values = [l.get("in_hw", 1), l.get("cin", 1), job["N"], job["K"], job["M"], int(pool),
                  name+"_w", name+"_bias", name+"_m0" if conv else "NULL",
                  name+"_shift" if conv else "NULL", f"0x{addr:x}u"]
        lines.append("  {" + ", ".join(map(str, values)) + "},")
        end = addr + job["b_bytes"]
        if (0x10000000 + job["a_bytes"] > 0x10400000 or end > 0x10800000
                or 0x10800000 + job["c_bytes_raw"] > 0x10fe0000):
            raise ValueError(f"{name} exceeds physical allocation")
        inventory.append(dict(layer=name, M=job["M"], N=job["N"], K=job["K"],
                              actions=job["actions"], a_bytes=job["a_bytes"],
                              b_base=hex(addr), b_bytes=job["b_bytes"], c_bytes=job["c_bytes_raw"]))
        addr = end
    (out / "model.h").write_text("\n".join(lines + ["};", ""]), encoding="utf-8")
    return inventory


def build(out, target, cc):
    out.mkdir(parents=True, exist_ok=False)
    inventory = model_header(out)
    arm = target == "board"
    if not cc and arm:
        vite = Path("C:/Xilinx/2025.1/gnu/aarch32/nt/gcc-arm-none-eabi/bin/arm-none-eabi-gcc.exe")
        cc = str(vite) if vite.exists() else "arm-none-eabi-gcc"
    cc = shutil.which(cc or "gcc")
    if not cc:
        raise ValueError("supply a compiler with --cc")
    exe = "raw.elf" if arm else "raw-host.exe"
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11", "-I.", "-I"+str(SW)]
    if arm:
        flags += ["-mcpu=cortex-a9", "-marm", "-mfpu=vfpv3", "-mfloat-abi=hard",
                  "-ffreestanding", "-fno-strict-aliasing", "-nostartfiles", "-Wl,--build-id=none",
                  "-T"+str(SW/"zynq_ddr.ld"), str(SW/"boot_a9.S")]
    else:
        flags += ["-DZEDBOARD_HOST_EMULATION"]
    command = [cc, *flags, str(SW/"zedboard_npu_driver.c"), str(HERE/"baseline.c"), "-o", exe]
    subprocess.run(command, cwd=out, check=True)
    meta = dict(target=target, executable=exe, executable_sha256=digest(out/exe),
                model_sha256=digest(MODEL), compiler=subprocess.check_output(
                    [cc, "--version"], text=True).splitlines()[0], command=command, allocation=inventory)
    if arm:
        nm = Path(cc).with_name(Path(cc).name.replace("gcc", "nm"))
        symbols = {}
        for line in subprocess.check_output([nm, "-n", out/exe], text=True).splitlines():
            fields = line.split()
            if len(fields) == 3:
                symbols[fields[2]] = int(fields[0], 16)
        if symbols["_vector_table"] != 0x100000 or symbols["_svc_stack_top"] >= 0x04000000:
            raise ValueError("ELF overlaps input or has wrong vector address")
        meta["done_pc"] = hex(symbols["_zb_jtag_done"])
    write(out/"build.json", meta)
    print(exe, meta["executable_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("board", "host"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--cc")
    args = parser.parse_args()
    build(args.out.resolve(), args.target, args.cc)
