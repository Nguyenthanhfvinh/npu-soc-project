"""Replay a deterministic sample of Yosys netlist mutants on the WG leaf."""

import argparse
import json
from pathlib import Path
import subprocess

import run_dv
from mutate_subsystem import WG, compile_mutation, stage_vectors
from replay_subsystem import replay
from run_subsystem import ADAPTER, RTL, pinned_sources, simulator_files

CASE = "cin013"


def yosys(build, tail, log):
    build.mkdir(parents=True, exist_ok=True)
    rtl = run_dv.wsl_path(RTL / WG)
    script = f'read_verilog -sv -DSYNTHESIS "{rtl}"; hierarchy -top npu_window_gen; proc; {tail}'
    code, out = run_dv.sh(["wsl", "--cd", run_dv.wsl_path(build), "-e",
                            "yosys", "-Q", "-T", "-p", script], build, timeout=120)
    (build / log).write_text(out, encoding="utf-8")
    return code


def check_leaf(build, sim, baseline, mutation=""):
    netlist = build / WG
    command = f"{mutation}; " if mutation else ""
    if yosys(build, command + f"write_verilog -sv -noattr {WG}", "export.log"):
        return dict(result="EXPORT_FAIL")
    stage_vectors(baseline, build, CASE)
    files = [netlist if p.name == WG else p for p in pinned_sources()]
    files = simulator_files(sim, 1, files, build)
    # The exported memory elements carry escaped names. Observe the same four tag words.
    binding = ADAPTER.read_text(encoding="utf-8")
    for slot in range(4):
        name = f"slot_tag_q[{slot}]"
        binding = binding.replace(f".{name})", f".\\{name} )")
    scratch_adapter = build / ADAPTER.name
    scratch_adapter.write_text(binding, encoding="utf-8")
    files[files.index(str(ADAPTER))] = str(scratch_adapter)
    if not compile_mutation(sim, files, build, trace=True):
        return dict(result="COMPILE_FAIL")
    code, marker, log = replay(build, sim, 1, "full", 1, 1, case=CASE, trace=True)
    if "CHK_A_DATA" in log or "CHK_A_COUNT" in log or "CHK_SRC_BEATS" in log:
        result = "DETECTED"
    elif code == 0 and len(marker) == 1 and marker[0].startswith("B3_RESULT PASS "):
        result = "CLEAN"
    else:
        result = "UNRESOLVED"
    return dict(result=result, native_exit=code, marker=marker)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--sim", choices=("questa", "verilator"), required=True)
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()
    path = args.build_dir.resolve()
    if yosys(path, f"mutate -list {args.count} -seed 1 -o selection.txt", "selection.log"):
        return 1
    mutations = (path / "selection.txt").read_text(encoding="utf-8").splitlines()
    rows = []
    for n, mutation in enumerate(["", *mutations]):
        try:
            row = check_leaf(path / f"leaf_{n}", args.sim, args.baseline.resolve(), mutation)
        except subprocess.TimeoutExpired:
            row = dict(result="TIMEOUT")
        rows.append(dict(index=n, **row))
        print(rows[-1], flush=True)
        (path / "results.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        if n == 0 and row["result"] != "CLEAN":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
