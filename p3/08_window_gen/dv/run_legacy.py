"""Run the original ZedBoard bypass regression on the pinned RTL."""

import argparse
from pathlib import Path
import re
import sys

from run_dv import sh, wsl_path
from run_subsystem import QUESTA_ERROR, ROOT, pinned_sources

ZB = ROOT / "fpga/zedboard"
TOP = "zedboard_subsys_tb"
PASS = re.compile(r"^(?:# )?PASS zedboard_subsys_tb:", re.MULTILINE)


def run(sim, build, sources, timeout):
    build.mkdir(parents=True, exist_ok=True)
    if sim == "questa":
        sh(["vlib", "work"], build)
        compile_cmd = ["vlog", "-sv", "-timescale", "1ns/1ps", *sources]
        sim_cmd = ["vsim", "-c", "-onfinish", "stop", TOP,
                   "-do", "onerror {quit -code 1}; run -all; quit -code 0"]
    else:
        prefix = ["wsl", "--cd", wsl_path(build), "-e"]
        compile_cmd = [*prefix, "verilator", "--binary", "--timing", "--assert", "-j", "4",
                       "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0",
                       "--timescale", "1ns/1ps", "-Wno-fatal", "-Wno-lint", "-Wno-style",
                       "--top-module", TOP, "-o", "subsys_tb", *map(wsl_path, sources)]
        sim_cmd = [*prefix, "timeout", f"{timeout}s", "./obj_dir/subsys_tb"]
    code, log = sh(compile_cmd, build)
    (build / "compile.log").write_text(log, encoding="utf-8")
    if code or (sim == "questa" and "Errors: 0" not in log):
        print(f"{sim}: compile failed, native exit {code}")
        return False
    code, log = sh(sim_cmd, build, timeout + 10)
    (build / "run.log").write_text(log, encoding="utf-8")
    # A production SVA can report an assertion error before Questa reaches $finish.
    clean = not QUESTA_ERROR.search(log)
    passed = code == 0 and clean and bool(PASS.search(log))
    print(f"{sim}: {'PASS' if passed else 'FAIL'}, native exit {code}")
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sim", choices=("questa", "verilator"), required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    sources = [*pinned_sources(), ZB / "rtl/zedboard_npu_subsys_v.v",
               ROOT / "p4/assertions/npu_assertions.sv", ZB / "sim/cnn_postproc_properties.sv",
               ZB / f"sim/{TOP}.sv"]
    return int(not run(args.sim, args.build_dir.resolve(), sources, args.timeout))


if __name__ == "__main__":
    sys.exit(main())
