"""Capture one simulated ZedBoard NPU job, or verify its checked-in offline trace.

From the repository root on Linux/WSL:
    python3 -B demos/systolic_viewer/capture_trace.py
    python3 -B demos/systolic_viewer/capture_trace.py --check
The capture builds in a temporary directory. --check needs only Python and the repo.
"""
import argparse
from contextlib import chdir
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
P3 = ROOT / "p3/01_golden_model_vectors"
VECTOR = "mixed_signed"
sys.path.insert(0, str(ROOT / "p4"))
from rtl_client import fixture, script
from vector_package import read_case
from vp_client import matrix_from_packed, require

# Core source set from step 1 of fpga/zedboard/sim/run_regression.py.
RTL = [ROOT / "fpga/zedboard/rtl" / (name + ".sv") for name in (
    "npu_pe", "npu_array", "npu_skew", "npu_compute", "npu_sram_macro",
    "npu_scratchpad", "m_cnn_postproc", "npu_collector", "npu_csr",
    "npu_controller", "npu_axi_dma", "npu_isolation_guard", "npu_top",
)]
INPUTS = [*RTL, ROOT / "p4/assertions/npu_assertions.sv", HERE / "trace_probe.sv",
          ROOT / "p4/sim/simulator.cpp"]
TRACE = HERE / "trace.js"
PREFIX = "window.NPU_TRACE = "


def source_hashes():
    files = [*INPUTS, Path(__file__).resolve(), ROOT / "p4/rtl_client.py",
             ROOT / "p3/03_systemc_tlm_vp/vp_client.py",
             ROOT / "p2/01_register_abi_interfaces/spec/npu_csr_abi.json",
             P3 / "vector_package.py", P3 / "vectors" / VECTOR / "case.json"]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}


def bits(word, signed=False):
    if any(bit not in "01xzXZ" for bit in word):
        raise ValueError(f"Invalid captured binary word {word!r}")
    if any(bit in "xzXZ" for bit in word):
        return None
    value = int(word, 2)
    return value - (1 << len(word)) if signed and word[0] == "1" else value


def frames_from_capture(path):
    frames = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            cycle, flags, *cells = line.split()
            require(len(flags) == 4 and len(cells) == 64, "Incomplete frame")
            start, active, done, job_done = map(bits, flags)
            pes = []
            for word in cells:
                require(len(word) == 68, "Incomplete PE")
                pes.append([bits(word[:8], True), bits(word[8:16], True),
                            bits(word[16]), bits(word[17]), bits(word[18:34], True),
                            bits(word[34]), bits(word[35:67], True), bits(word[67])])
            frames.append(dict(cycle=int(cycle), start=start, active=active, done=done,
                               jobDone=job_done, pes=pes))
    return frames


def source_revision():
    # Windows-managed linked worktrees can have an absolute drive path in .git.
    for executable in ("git", "git.exe"):
        if not shutil.which(executable):
            continue
        result = subprocess.run([executable, "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                                capture_output=True, encoding="utf-8")
        if result.returncode == 0:
            return result.stdout.strip()
    raise RuntimeError("Cannot resolve the repository revision with git or git.exe")


def capture(tmp, case, payload, revision):
    version = subprocess.check_output(["verilator", "--version"], encoding="utf-8").strip()
    build = tmp / "build"
    subprocess.run([
        "verilator", "--cc", "--exe", "--build", "--assert", "--coverage",
        "--timescale", "1ns/1ps", "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC",
        "--top-module", "npu_top", "--Mdir", build, "-o", "npu_rtl", *INPUTS,
        "-CFLAGS", "-std=c++17", "-j", "4",
    ], cwd=tmp, check=True)
    _, _, _, commands, images = fixture(VECTOR)
    os.environ["NPU_RTL_BINARY"] = str(build / "npu_rtl")
    with chdir(tmp):
        # rtl_client writes the returned images from a DUMP of the AXI memory target.
        run, actual = script(commands + ["WRITE 12 3 15", "WRITE 4 1 15", "POLL 6 50000"], images)
    (tmp / "c_writeback.bin").write_bytes(actual["C"])
    (tmp / "harness.json").write_text(json.dumps(run), encoding="utf-8")
    final = run["checkpoints"][-1]
    require(final["status"] == 2 and final["error"] == 0 and final["irq_status"] == 1,
            "Unsuccessful terminal CSR state")
    require(actual["A"] == payload["a_packed.bin"] and actual["B"] == payload["b_packed.bin"],
            "Input images changed")
    require(actual["C"] == payload["c_packed.bin"], "Packed C writeback mismatch")
    frames = frames_from_capture(tmp / "pe_edges.txt")
    require(len(frames) == run["cycles"], "Observer and harness edge counts differ")
    return {
        "meta": {"vector": VECTOR, "revision": revision,
                 "source": "fpga/zedboard/rtl/npu_top.sv (P4 CSR/AXI simulation harness)",
                 "simulator": version, "sourceSha256": source_hashes(),
                 "observedPackedSha256": hashlib.sha256(actual["C"]).hexdigest(),
                 "cycles": run["cycles"], "stages": len(run["actions"]),
                 "axiBursts": len(run["bursts"]), "terminalStatus": final["status"],
                 "sampling": "Operands, start and commit qualification at rising edge; "
                             "product, product valid, accumulator, active, done and jobDone after edge."},
        "a": case["a"], "b": case["b"], "golden": case["expected_c"],
        "observed": matrix_from_packed(actual["C"], case["job"]["m"], case["job"]["n"]),
        "frames": frames,
    }


def verify(trace, case):
    meta = trace["meta"]
    require(meta["vector"] == VECTOR and meta["sourceSha256"] == source_hashes(),
            "Capture source identity mismatch")
    require(meta["observedPackedSha256"] == case["files"]["c_packed.bin"]["sha256"],
            "Recorded packed C digest mismatch")
    for field, expected in (("a", "a"), ("b", "b"), ("golden", "expected_c"),
                            ("observed", "expected_c")):
        require(trace[field] == case[expected], f"{field} differs from P3 fixture")
    frames = trace["frames"]
    require(frames and len(frames) == meta["cycles"], "Missing captured frames")
    for edge, frame in enumerate(frames, start=1):
        require(frame["cycle"] == edge and len(frame["pes"]) == 64, "Missing edge or PE")
        require(all(frame[flag] in (0, 1, None) for flag in ("start", "active", "done", "jobDone")),
                "Invalid control signal")
        for sample in frame["pes"]:
            require(len(sample) == 8, "Invalid PE sample")
            for value, (low, high) in zip(sample, (
                    (-128, 127), (-128, 127), (0, 1), (0, 1), (-32768, 32767),
                    (0, 1), (-(2**31), 2**31-1), (0, 1))):
                require(value is None or type(value) is int and low <= value <= high,
                        "Out-of-range PE value")
    marker = {flag: [f["cycle"] for f in frames if f[flag] == 1]
              for flag in ("start", "active", "done", "jobDone")}
    require(all(marker.values()) and max(marker["start"]) <= min(marker["active"])
            and max(marker["active"]) < min(marker["done"])
            and max(marker["done"]) < min(marker["jobDone"]), "Incomplete job timeline")

    # The arithmetic oracle uses only logical P3 inputs, including the order of K.
    checkpoints = []
    for index in range(64):
        row, col = divmod(index, 8)
        wanted = []
        acc = 0
        if row < case["job"]["m"] and col < case["job"]["n"]:
            for k in range(case["job"]["k"]):
                a, b = case["a"][row][k], case["b"][k][col]
                acc += a * b
                wanted.append((a, b, a*b, acc))
        actual = []
        for pos, frame in enumerate(frames):
            cell = frame["pes"][index]
            if cell[7] == 1:
                require(pos > 0, "Commit before a product exists")
                prev = frames[pos-1]["pes"][index]
                require(prev[2:4] == [1, 1] and prev[5] == 1, "Commit without valid operands/product")
                actual.append((prev[0], prev[1], prev[4], cell[6]))
        require(actual == wanted, f"PE({row},{col}) operand/product/accumulator sequence mismatch")
        require(frames[-1]["pes"][index][6] == acc, f"Final PE({row},{col}) mismatch")
        if index == 0:
            checkpoints = [item[3] for item in actual]
    print(f"PASS {len(frames)} consecutive edges, 64 PEs per edge, PE(0,0) commits {checkpoints}, "
          f"writeback {trace['observed']}, compute start/done {marker['start']}/{marker['done']}, "
          f"jobDone {marker['jobDone']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the existing trace without simulation")
    args = parser.parse_args()
    case, payload = read_case(P3 / "vectors", VECTOR)
    if args.check:
        raw = TRACE.read_text(encoding="utf-8")
        require(raw.startswith(PREFIX) and raw.endswith(";\n"), "Invalid offline trace assignment")
        verify(json.loads(raw[len(PREFIX):-2]), case)
        return
    revision = source_revision()
    folder = Path(tempfile.mkdtemp(prefix="zedboard_viewer_"))
    try:
        trace = capture(folder, case, payload, revision)
        verify(trace, case)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=HERE, delete=False) as output:
            output.write(PREFIX)
            json.dump(trace, output, separators=(",", ":"), allow_nan=False)
            output.write(";\n")
        os.replace(output.name, TRACE)
    except BaseException:
        print(f"Capture evidence retained in {folder}", file=sys.stderr)
        raise
    shutil.rmtree(folder)


if __name__ == "__main__":
    main()
