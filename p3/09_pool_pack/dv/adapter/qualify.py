"""Run the frozen C3 production matrices with one simulator invocation at a time."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"pinned wrapper layout changed at {before!r}")
    return text.replace(before, after, 1)


def single_bank_filelist(root, adapter, output):
    """Expose the existing core bank parameter through simulation-only wrappers.

    The shipping wrappers hardwire the parameter default and Verilator cannot
    elaborate a multi-level defparam. Only module names and the bank parameter
    connection change in the generated wrappers.
    """
    rtl = root / "fpga/zedboard/rtl"
    subsystem = (rtl / "zedboard_npu_subsys.sv").read_text(encoding="utf-8")
    wrapper = (rtl / "npu_platform_wrapper.sv").read_text(encoding="utf-8")
    subsystem = replace_once(subsystem, "module zedboard_npu_subsys #(", "module c3_single_subsystem #(")
    subsystem = replace_once(subsystem, " npu_platform_wrapper #(", " c3_single_wrapper #(")
    wrapper = replace_once(wrapper, "module npu_platform_wrapper #(", "module c3_single_wrapper #(")
    wrapper = replace_once(wrapper, " npu_top #(.CSR_BASE(CSR_BASE)",
                           " npu_top #(.ENABLE_PINGPONG(1'b0),.CSR_BASE(CSR_BASE)")
    sources = []
    for name, text in (("c3_single_subsystem", subsystem), ("c3_single_wrapper", wrapper)):
        source = output / f"{name}.sv"
        source.write_text(text, encoding="utf-8")
        sources.append(source.relative_to(root).as_posix())
    filelist = output / "single.f"
    base = (adapter / "production.f").read_text(encoding="utf-8")
    filelist.write_text(base + "\n".join(sources) + "\n", encoding="utf-8")
    return filelist


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build_dir", type=Path)
    parser.add_argument("--sim", choices=("questa", "verilator", "both"), default="both")
    parser.add_argument("--bank", choices=("single", "pingpong", "both"), default="both")
    parser.add_argument("--campaign", choices=("smoke", "full", "both"), default="both")
    parser.add_argument("--timeout", type=float, default=3600)
    args = parser.parse_args()
    adapter = Path(__file__).resolve().parent
    root = adapter.parents[3]
    build = args.build_dir.resolve()
    if build != root / "obj_dir" and root / "obj_dir" not in build.parents:
        parser.error("build_dir must be under the repository's ignored obj_dir")
    temp = build / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    translations = os.environ.get("WSLENV", "").strip(":")
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
               WSLENV=":".join(filter(None, (translations, "TMPDIR/p"))))
    status = 0
    banks = ("single", "pingpong") if args.bank == "both" else (args.bank,)
    campaigns = ("smoke", "full") if args.campaign == "both" else (args.campaign,)
    for bank in banks:
        for campaign in campaigns:
            case = build / bank / campaign
            case.mkdir(parents=True, exist_ok=True)
            filelist = single_bank_filelist(root, adapter, case) if bank == "single" else adapter / "production.f"
            cmd = [
                sys.executable, "-B", str(adapter.parent / "run_dv.py"),
                "--dut", "rtl", "--dut-files", str(filelist),
                "--sim", args.sim, "--campaign", campaign, "--build-dir", str(case),
                "--timeout", str(args.timeout),
            ]
            if bank == "single":
                cmd.extend(("--define", "+define+C3_SINGLE_BANK"))
            with (case / "matrix.log").open("wb") as log:
                result = subprocess.run(cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
            print(f"{bank} {campaign} {args.sim}: runner exit {result.returncode}", flush=True)
            status |= int(result.returncode != 0)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
