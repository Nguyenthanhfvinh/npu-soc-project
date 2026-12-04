"""Capture the dense signed 3x3x3 and 8x8x8 viewer jobs, or verify the published traces.

From the repository root on Linux/WSL:
    python3 -B demos/systolic_viewer/capture_dense.py
    python3 -B demos/systolic_viewer/capture_dense.py --check
Capture builds the ZedBoard npu_top RTL with the trace probe in a temporary directory, runs
each job through the P4 CSR/AXI harness and writes trace3.js (window.NPU_TRACE_3) and
trace8.js (window.NPU_TRACE_8) with the same schema as trace.js. capture_trace.py and
trace.js (mixed_signed) are reused unchanged. Expected values come only from the P3
independent oracle (golden_reference.py) applied to the logical operands.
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
sys.path.insert(0, str(HERE))
import capture_trace as base  # noqa: E402  (shared probe parsing, RTL source set, revision)

ROOT = base.ROOT
P3 = base.P3
sys.path.insert(0, str(P3))
from golden_reference import Job, expected_actions, gemm, pack_c, pack_operands, unpack_c  # noqa: E402
from fixtures import BASES, exact_regions  # noqa: E402
from rtl_client import script  # noqa: E402
from vp_client import matrix_from_packed, program, require  # noqa: E402

JOBS = (
    # size, vector name, LCG seed, operand magnitude limit, output file, global name
    (3, "dense_signed_3x3", 82, 9, "trace3.js", "NPU_TRACE_3"),
    (8, "dense_signed_8x8", 3, 127, "trace8.js", "NPU_TRACE_8"),
)
SAMPLING = ("Operands, start and commit qualification at rising edge; "
            "product, product valid, accumulator, active, done and jobDone after edge.")


def operands(size, seed, limit):
    """P3 fixtures LCG32 (state=1664525*state+1013904223 mod 2^32, byte=state>>24).

    Each byte gives one nonzero signed INT8 operand: magnitude 1 + byte % limit,
    sign from state bit 23. A is filled first (row-major), then B.
    """
    state = seed

    def value():
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xffffffff
        magnitude = 1 + (state >> 24) % limit
        return -magnitude if state & 0x800000 else magnitude

    a = [[value() for _ in range(size)] for _ in range(size)]
    b = [[value() for _ in range(size)] for _ in range(size)]
    for name, m in (("A", a), ("B", b)):
        for line in m + [list(col) for col in zip(*m)]:
            require(all(line) and min(line) < 0 < max(line),
                    f"{name} row/column lacks nonzero values of both signs: {line}")
        require(len({v for row in m for v in row}) >= min(size * size, 2 * limit) // 2,
                f"{name} operands are not varied enough")
    return a, b


def expected_job(size, seed, limit):
    """Independent expectation from the P3 oracle; never derived from DUT output."""
    a, b = operands(size, seed, limit)
    job = Job(size, size, size, *BASES)
    regions = exact_regions(job)
    golden = gemm(a, b)
    packed_a, packed_b = pack_operands(a, b, padding=0)
    return dict(a=a, b=b, golden=golden, job=job, regions=regions, packed_a=packed_a,
                packed_b=packed_b, packed_c=pack_c(golden, size, size, size),
                actions=expected_actions(job, regions))


def source_hashes():
    files = [*base.INPUTS, Path(base.__file__).resolve(), Path(__file__).resolve(),
             ROOT / "p4/rtl_client.py", ROOT / "p3/03_systemc_tlm_vp/vp_client.py",
             ROOT / "p2/01_register_abi_interfaces/spec/npu_csr_abi.json",
             P3 / "golden_reference.py", P3 / "fixtures.py"]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}


def build(tmp):
    version = subprocess.check_output(["verilator", "--version"], encoding="utf-8").strip()
    out = tmp / "build"
    subprocess.run([
        "verilator", "--cc", "--exe", "--build", "--assert", "--coverage",
        "--timescale", "1ns/1ps", "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC",
        "--top-module", "npu_top", "--Mdir", out, "-o", "npu_rtl", *base.INPUTS,
        "-CFLAGS", "-std=c++17", "-j", "4",
    ], cwd=tmp, check=True)
    os.environ["NPU_RTL_BINARY"] = str(out / "npu_rtl")
    return version


def capture(folder, name, exp, version, revision):
    folder.mkdir()
    size = exp["job"].m
    images = {"A": (BASES[0], exp["packed_a"], False), "B": (BASES[1], exp["packed_b"], False),
              "C": (BASES[2], bytes([0xcc]) * len(exp["packed_c"]), True)}
    commands = [f"ALLOW {lo} {hi - 1}" for lo, hi in exp["regions"]]
    commands += program(size, size, size, BASES)
    with chdir(folder):
        # rtl_client returns the images from a DUMP of the harness AXI memory target.
        run, actual = script(commands + ["WRITE 12 3 15", "WRITE 4 1 15", "POLL 6 50000"], images)
    (folder / "c_writeback.bin").write_bytes(actual["C"])
    (folder / "harness.json").write_text(json.dumps(run), encoding="utf-8")
    final = run["checkpoints"][-1]
    require(final["status"] == 2 and final["error"] == 0 and final["irq_status"] == 1
            and final["index"] == len(exp["actions"]), f"{name}: unsuccessful terminal CSR state {final}")
    require(actual["A"] == exp["packed_a"] and actual["B"] == exp["packed_b"], f"{name}: input images changed")
    require(actual["C"] == exp["packed_c"], f"{name}: packed C writeback differs from P3 oracle")
    require(len(run["actions"]) == len(exp["actions"]), f"{name}: action count")
    for got, want in zip(run["actions"], exp["actions"]):
        got = {k: v for k, v in got.items() if k != "index"}
        got["addr"] = int(got["addr"], 16)
        require(got == want["wire"], f"{name}: stage mismatch {got} != {want['wire']}")
    bursts = [(b["addr"], b["beats"], e["kind"] == "WRITE_C") for e in exp["actions"] for b in e["bursts"]]
    require([(int(b["addr"], 16), b["beats"], b["write"]) for b in run["bursts"]] == bursts,
            f"{name}: AXI burst replay mismatch")
    frames = base.frames_from_capture(folder / "pe_edges.txt")
    require(len(frames) == run["cycles"], f"{name}: observer and harness edge counts differ")
    observed = matrix_from_packed(actual["C"], size, size)
    require(observed == unpack_c(actual["C"], size, size, size), f"{name}: C unpack helpers disagree")
    return {
        "meta": {"vector": name, "revision": revision,
                 "source": "fpga/zedboard/rtl/npu_top.sv (P4 CSR/AXI simulation harness)",
                 "simulator": version, "sourceSha256": source_hashes(),
                 "observedPackedSha256": hashlib.sha256(actual["C"]).hexdigest(),
                 "cycles": run["cycles"], "stages": len(run["actions"]),
                 "axiBursts": len(run["bursts"]), "terminalStatus": final["status"],
                 "sampling": SAMPLING},
        "a": exp["a"], "b": exp["b"], "golden": exp["golden"], "observed": observed,
        "frames": frames,
    }


def verify(trace, name, exp):
    size = exp["job"].m
    meta = trace["meta"]
    require(set(trace) == {"meta", "a", "b", "golden", "observed", "frames"}, f"{name}: top-level schema")
    require(meta["vector"] == name and meta["sourceSha256"] == source_hashes(), f"{name}: source identity mismatch")
    require(meta["sampling"] == SAMPLING and meta["terminalStatus"] == 2, f"{name}: metadata mismatch")
    for field in ("a", "b", "golden"):
        require(trace[field] == exp[field], f"{name}: {field} differs from the P3 oracle job")
    require(trace["observed"] == exp["golden"], f"{name}: observed writeback differs from golden")
    require(meta["observedPackedSha256"] == hashlib.sha256(exp["packed_c"]).hexdigest(),
            f"{name}: whole packed AXI writeback digest differs from P3 pack_c(golden)")
    frames = trace["frames"]
    require(frames and len(frames) == meta["cycles"], f"{name}: missing captured frames")
    for edge, frame in enumerate(frames, start=1):
        require(set(frame) == {"cycle", "start", "active", "done", "jobDone", "pes"}, f"{name}: frame schema")
        require(frame["cycle"] == edge and len(frame["pes"]) == 64, f"{name}: missing edge or PE")
        require(all(frame[f] in (0, 1) for f in ("start", "active", "done", "jobDone")),
                f"{name}: unknown or invalid control signal at edge {edge}")
        for sample in frame["pes"]:
            require(len(sample) == 8, f"{name}: invalid PE sample")
            for value, (low, high) in zip(sample, (
                    (-128, 127), (-128, 127), (0, 1), (0, 1), (-32768, 32767),
                    (0, 1), (-(2**31), 2**31 - 1), (0, 1))):
                require(type(value) is int and low <= value <= high, f"{name}: X or out-of-range PE value")
    marker = {f: [x["cycle"] for x in frames if x[f] == 1] for f in ("start", "active", "done", "jobDone")}
    require(all(marker.values()) and max(marker["start"]) <= min(marker["active"])
            and max(marker["active"]) < min(marker["done"])
            and max(marker["done"]) < min(marker["jobDone"]), f"{name}: incomplete job timeline")

    # Per-PE signed term and accumulator sequence, from the logical operands only.
    commits = outputs = 0
    for index in range(64):
        row, col = divmod(index, 8)
        wanted, acc = [], 0
        if row < size and col < size:
            for k in range(size):
                x, y = exp["a"][row][k], exp["b"][k][col]
                acc += x * y
                wanted.append((x, y, x * y, acc))
        actual = []
        for pos, frame in enumerate(frames):
            cell = frame["pes"][index]
            if cell[7] == 1:
                require(pos > 0, f"{name}: commit before a product exists")
                prev = frames[pos - 1]["pes"][index]
                require(prev[2:4] == [1, 1] and prev[5] == 1, f"{name}: commit without valid operands/product")
                actual.append((prev[0], prev[1], prev[4], cell[6]))
        require(actual == wanted, f"{name}: PE({row},{col}) signed term/accumulator sequence mismatch")
        require(frames[-1]["pes"][index][6] == acc, f"{name}: final PE({row},{col}) accumulator mismatch")
        commits += len(actual)
        if row < size and col < size:
            require(acc == exp["golden"][row][col], f"{name}: PE({row},{col}) final differs from golden")
            outputs += 1
    require(commits == size ** 3, f"{name}: {commits} commits, expected {size ** 3}")
    require(outputs == size * size, f"{name}: {outputs} final outputs, expected {size * size}")
    macs = [f["cycle"] for f in frames if any(p[7] for p in f["pes"])]
    print(f"PASS {name}: {len(frames)} consecutive edges x 64 PEs, {commits}/{size ** 3} commits "
          f"(edges {macs[0]}-{macs[-1]}), {outputs}/{size * size} PE finals == golden, "
          f"{64 - outputs} unused PEs idle at 0, packed writeback sha256 {meta['observedPackedSha256'][:16]}..., "
          f"start {marker['start']} done {marker['done']} jobDone {marker['jobDone']}, "
          f"{meta['stages']} stages, {meta['axiBursts']} AXI bursts")


def read_trace(path, var):
    prefix = f"window.{var} = "
    raw = path.read_text(encoding="utf-8")
    require(raw.startswith(prefix) and raw.endswith(";\n"), f"{path.name}: invalid offline trace assignment")
    return json.loads(raw[len(prefix):-2])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="verify trace3.js/trace8.js without simulation")
    args = parser.parse_args()
    expected = {name: expected_job(size, seed, limit) for size, name, seed, limit, _, _ in JOBS}
    if args.check:
        for _, name, _, _, out, var in JOBS:
            verify(read_trace(HERE / out, var), name, expected[name])
        return
    revision = base.source_revision()
    folder = Path(tempfile.mkdtemp(prefix="zedboard_dense_viewer_"))
    try:
        version = build(folder)
        traces = {}
        for _, name, _, _, _, _ in JOBS:
            traces[name] = capture(folder / name, name, expected[name], version, revision)
            verify(traces[name], name, expected[name])
        for _, name, _, _, out, var in JOBS:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                             dir=HERE, delete=False) as stream:
                stream.write(f"window.{var} = ")
                json.dump(traces[name], stream, separators=(",", ":"), allow_nan=False)
                stream.write(";\n")
            os.replace(stream.name, HERE / out)
    except BaseException:
        print(f"Capture evidence retained in {folder}", file=sys.stderr)
        raise
    shutil.rmtree(folder)


if __name__ == "__main__":
    main()
