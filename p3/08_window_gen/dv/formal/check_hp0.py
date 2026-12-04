"""Bounded HP0 readiness checks against the pinned RTL and an ordered peer."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_dv
from run_subsystem import ROOT, pinned_sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--solver-timeout", type=int, default=120)
    parser.add_argument("--split", action="store_true",
                        help="check NPU read and write commands independently")
    parser.add_argument("--induction", action="store_true",
                        help="try SAT temporal induction in place of bounded checking")
    parser.add_argument("--path", choices=("serial", "pipe", "tme"))
    parser.add_argument("--witness", choices=("rvalid", "bvalid"),
                        help="search for a solicited response at the requested depth")
    parser.add_argument("--independent-abort", action="store_true",
                        help="do not drive abort from the isolation request")
    parser.add_argument("--pdr", action="store_true", help="try ABC PDR through AIGER")
    args = parser.parse_args()
    if args.pdr and (args.witness or args.induction or args.split):
        parser.error("PDR uses the combined path and its own proof engine")
    if args.witness and args.induction:
        parser.error("witness search requires bounded checking")
    if args.depth < 2 or args.solver_timeout < 1:
        parser.error("depth must be at least two and solver timeout must be positive")
    pinned_sources()
    build = args.build_dir.resolve()
    build.mkdir(parents=True, exist_ok=True)
    formal = Path(__file__).with_name("hp0_ready_formal.sv")
    filenames = [ROOT / "fpga/zedboard/rtl" / name
                 for name in ("npu_axi_dma.sv", "npu_axi_isolation.sv", "npu_tensor_mover.sv")]
    sources = " ".join(f'"{run_dv.wsl_path(p)}"' for p in [*filenames, formal])
    reset = " ".join(f"-set-at {step} rstn 1" for step in range(2, args.depth + 1))
    status = 0
    modes = (("serial", 0, 0), ("pipe", 1, 0), ("tme", 0, 1))
    for base, pipe, tme in modes:
        if args.path and base != args.path:
            continue
        commands = (0, 1) if args.split and not tme else (None,)
        for write in commands:
            label = base if write is None else f"{base}_{'write' if write else 'read'}"
            constrain = "" if write is None else f"-set cmd_write {write}"
            depth = (f"-tempinduct -seq 2 -maxsteps {args.depth}" if args.induction else
                     f"-seq {args.depth} -set-at 1 rstn 0 {reset}")
            goal = (f"-set-at {args.depth} {args.witness} 1" if args.witness
                    else "-verify -prove-asserts")
            reset_initial = int(args.pdr)
            abort_on_isolate = int(not args.independent_abort)
            frontend = (f"read_verilog -formal -sv -DSYNTHESIS {sources}; "
                        f"chparam -set PIPE {pipe} -set TME {tme} "
                        f"-set RESET_INITIAL {reset_initial} -set ABORT_ON_ISOLATE {abort_on_isolate} hp0_ready_formal; "
                        "prep -top hp0_ready_formal -flatten; async2sync; chformal -lower; memory_map; opt; ")
            if args.pdr:
                script = frontend + (
                    f"formalff -clk2ff; techmap; opt; setundef -zero; aigmap; write_aiger -zinit -symbols {label}.aig"
                )
            else:
                script = frontend + (
                    f"sat {goal} -set-assumes -set-init-zero {depth} "
                    f"{constrain} -timeout {args.solver_timeout} "
                    f"-show-ports -show reads -show rready -show bready -show arvalid "
                    f"-show rlast -dump_vcd {label}.vcd"
                )
            code, log = run_dv.sh(["wsl", "--cd", run_dv.wsl_path(build), "-e",
                                   "yosys", "-Q", "-T", "-p", script], build)
            (build / f"{label}.log").write_text(log, encoding="utf-8")
            if args.pdr and code == 0:
                abc = f"read_aiger {label}.aig; fold; pdr -T {args.solver_timeout}; print_status"
                code, log = run_dv.sh(["wsl", "--cd", run_dv.wsl_path(build), "-e",
                                       "yosys-abc", "-c", abc], build)
                (build / f"{label}_pdr.log").write_text(log, encoding="utf-8")
                if "Property proved." not in log:
                    code = 1
            if args.witness and "SAT solving finished - model found" not in log:
                code = 1
            print(f"{label}: exit={code} depth={args.depth}", flush=True)
            status |= int(code != 0)
    return status


if __name__ == "__main__":
    sys.exit(main())
