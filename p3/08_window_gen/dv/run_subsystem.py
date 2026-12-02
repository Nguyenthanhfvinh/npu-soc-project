"""Run the pinned subsystem through the B3 qualification runner."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

import run_dv

DV = run_dv.DV
ROOT = DV.parents[2]
RTL = ROOT / "fpga/zedboard/rtl"
PIN = "94e31ee88eba671ce90f81879515f04d375ecdb0"
ADAPTER = DV / "adapter/wg_dut_adapter.sv"
WRAPPER = "npu_platform_wrapper.sv"
QUESTA_ERROR = re.compile(r"^# \*\* (?:Error|Fatal):", re.MULTILINE)


def pinned_sources():
    subprocess.run(["git", "diff", "--exit-code", PIN, "--", str(RTL.relative_to(ROOT))],
                   cwd=ROOT, check=True)
    files = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", PIN, str(RTL.relative_to(ROOT))],
        cwd=ROOT, encoding="utf-8",
    ).splitlines()
    return [ROOT / f for f in files if f.endswith(".sv")]


def simulator_files(sim, pp, sources, build):
    if sim == "verilator" and not pp:
        # Verilator 5.032 cannot elaborate a hierarchical defparam with multiple dots.
        # Keep the production sources intact and override just the core parameter.
        scratch = build / WRAPPER
        src = (RTL / WRAPPER).read_text(encoding="utf-8")
        anchor = "npu_top #(.CSR_BASE(CSR_BASE)"
        assert src.count(anchor) == 1, "pinned core parameter binding changed"
        scratch.write_text(src.replace(anchor, "npu_top #(.ENABLE_PINGPONG(1'b0),.CSR_BASE(CSR_BASE)"),
                           encoding="utf-8")
        sources = [scratch if p.name == WRAPPER else p for p in sources]
    return [str(p) for p in [*sources, ROOT / "p4/assertions/npu_assertions.sv", ADAPTER]]


def campaign_runs(sim, pp, sources, manifests, build, timeout, seeds):
    compile_sim = run_dv.compile_questa if sim == "questa" else run_dv.compile_verilator
    options = ["--trace", "-j", "2", "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0"] if sim == "verilator" else []
    if not compile_sim(pp, simulator_files(sim, pp, sources, build), options, build):
        return [dict(sim=sim, pp=pp, campaign=c, bp=bp, seed=seed, result="NOT_RUN",
                     blocker="COMPILE_FAIL")
                for c in manifests for bp in (0, 1) for seed in seeds]

    runs = []
    for camp, manifest in manifests.items():
        for bp in (0, 1):
            for seed in seeds:
                run = run_dv.run_one(sim, pp, camp, seed, bp, ["+REQUIRE_COV", "+READY_AUX=../ready_aux"], build, timeout)
                result = run_dv.assess_run(run, "rtl", manifest["jobs"], manifest["required_bins"])
                if result == "PASS" and sim == "questa":
                    log = (build / run["log"]).read_text(encoding="utf-8")
                    if QUESTA_ERROR.search(log):
                        result = "SIMULATOR_DIAGNOSTIC"
                print(f"{sim} {camp} pp={pp} seed={seed} bp={bp}: {result} "
                      f"exit={run['native_exit']} {run['markers']}", flush=True)
                runs.append(dict(**run, campaign=camp, result=result))
    return runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--campaigns", nargs="+", choices=("smoke", "full"),
                        default=("smoke", "full"))
    parser.add_argument("--sim", choices=("questa", "verilator", "both"), default="both")
    parser.add_argument("--seeds", type=int, nargs="+", default=(1, 2, 3))
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds) or len(args.seeds) < 3 or any(
        not 0 < s < 2**32 for s in args.seeds
    ):
        parser.error("use at least three distinct positive 32-bit seeds")
    if not 0 < args.timeout < float("inf"):
        parser.error("timeout must be positive and finite")

    sources = pinned_sources()
    build = args.build_dir.resolve()
    build.mkdir(parents=True, exist_ok=True)
    manifests = {}
    for camp in dict.fromkeys(args.campaigns):
        manifest, verified = run_dv.gen_vectors(camp, build)
        if not verified:
            return 1
        manifests[camp] = manifest

    from replay_subsystem import supplemental
    supplemental(build, "ready_aux")
    simulators = ("questa", "verilator") if args.sim == "both" else (args.sim,)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(campaign_runs, sim, pp, sources, manifests, build,
                               args.timeout, args.seeds) for sim in simulators for pp in (0, 1)]
        runs = [run for group in pending for run in group.result()]
    (build / "matrix.json").write_text(json.dumps(runs, indent=2) + "\n", encoding="utf-8")
    pinned_sources()
    return int(any(row["result"] != "PASS" for row in runs))


if __name__ == "__main__":
    sys.exit(main())
