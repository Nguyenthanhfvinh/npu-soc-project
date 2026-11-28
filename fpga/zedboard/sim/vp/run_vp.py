#!/usr/bin/env python3
"""Build and run the ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform.

Supports:
  1. Engine A (--engine=tlm): Cycle-Faithful SystemC/TLM-2.0 Virtual Platform
     running 7 board-level hardware diagnostics + 4-shape GEMM sweep + full
     100-image trained MNIST MLP (99/100) & CNN (97/100) + GIC SPI 61 WFI test
     + Virtual XSDB JTAG mailbox inspection (0x10FFFF00) using the unmodified
     bare-metal ARM Cortex-A9 driver (fpga/zedboard/sw/zedboard_npu_driver.c).
  2. Engine B (--engine=rtl): Cycle-Accurate SystemC + Verilator (--sc) RTL
     Co-Simulation wrapping Vzedboard_npu_subsys (14 synthesizable RTL modules
     + 132 SystemVerilog Assertions) inside the exact same SystemC Zynq-7020 PS
     Virtual Platform.
  3. Existing SystemC installations in WSL:
     - /opt/systemc-2.3.4 (Accellera SystemC 2.3.4, default)
     - /usr (Ubuntu libsystemc-dev 3.0.2)
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZB   = HERE.parents[1]
ROOT = ZB.parents[1]
RPT  = HERE / "reports"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cmd(cmd: list[str], cwd: Path | None = None) -> str:
    print("==>", " ".join(str(x) for x in cmd), flush=True)
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, text=True, capture_output=True)
    if r.stdout:
        print(r.stdout, end="", flush=True)
    if r.stderr:
        print(r.stderr, end="", file=sys.stderr, flush=True)
    if r.returncode != 0:
        raise RuntimeError(f"Command failed (exit {r.returncode}): {' '.join(str(x) for x in cmd)}")
    return r.stdout


def verify_baseline_frozen() -> dict[str, str]:
    """Verify that none of the SHA-256-locked ZedBoard RTL/SW files were modified."""
    ver_json = ZB / "reports/verification.json"
    if not ver_json.is_file():
        return {}
    expected = json.loads(ver_json.read_text(encoding="utf-8")).get("inputs_sha256", {})
    for rel, exp_hash in expected.items():
        p = ROOT / rel
        if p.is_file():
            got = sha256(p)
            if got != exp_hash:
                raise RuntimeError(f"Baseline file {rel} hash changed: got {got}, expected {exp_hash}")
    return expected


def main() -> int:
    # If invoked from Windows Python, transparently forward to WSL Python
    if os.name == "nt":
        wsl_script = f"/mnt/{HERE.drive[0].lower()}{HERE.as_posix()[2:]}/run_vp.py"
        cmd = ["wsl", "python3", wsl_script, *sys.argv[1:]]
        return subprocess.call(cmd)

    parser = argparse.ArgumentParser(description="ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform Runner")
    parser.add_argument("--engine", choices=["all", "tlm", "rtl"], default="all",
                        help="Simulation engine: 'tlm', 'rtl' (Verilator --sc co-sim), or 'all' (default)")
    parser.add_argument("--systemc-home", default="/opt/systemc-2.3.4",
                        help="SystemC installation prefix (default: /opt/systemc-2.3.4; pass '' or '/usr' for SystemC 3.0.2)")
    parser.add_argument("--rtl-images", type=int, default=5,
                        help="Number of MNIST images to run in RTL co-sim mode (default: 5)")
    parser.add_argument("--full-firmware", action="store_true",
                        help="Run all 100 MNIST images + 256^3 GEMM sweep in RTL co-sim mode too")
    parser.add_argument("--build-dir", default=str(Path.home() / ".cache/zedboard_systemc_vp_build"),
                        help="CMake build directory inside Linux filesystem")
    args = parser.parse_args()

    started = now_utc()
    verify_baseline_frozen()
    RPT.mkdir(parents=True, exist_ok=True)

    sc_home = args.systemc_home
    if sc_home == "/opt/systemc-2.3.4" and not Path("/opt/systemc-2.3.4/include/systemc.h").is_file():
        sc_home = "/usr"

    build_dir = Path(args.build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)

    cmake_cfg = [
        "cmake",
        "-S", str(HERE),
        "-B", str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DSYSTEMC_HOME={sc_home}",
        "-DZB_VP_ENABLE_VERILATOR_COSIM=ON",
    ]
    run_cmd(cmake_cfg)
    run_cmd(["cmake", "--build", str(build_dir), "-j", "4"])

    vp_bin = build_dir / "zedboard_vp"
    ldd_out = run_cmd(["ldd", str(vp_bin)])
    (RPT / "vp_libraries.txt").write_text(ldd_out, encoding="utf-8")

    results = {}

    if args.engine in ("all", "tlm"):
        tlm_json = RPT / "vp_tlm_report.json"
        tlm_log  = RPT / "vp_tlm_output.log"
        out = run_cmd([str(vp_bin), "--engine=tlm", f"--report-json={tlm_json}"])
        tlm_log.write_text(out, encoding="utf-8")
        results["tlm"] = json.loads(tlm_json.read_text(encoding="utf-8"))
        if results["tlm"]["status"] != "PASS":
            raise RuntimeError("ZedBoard SystemC TLM-2.0 VP failed")

    if args.engine in ("all", "rtl"):
        rtl_json = RPT / "vp_rtl_cosim_report.json"
        rtl_log  = RPT / "vp_rtl_cosim_output.log"
        cmd = [
            str(vp_bin),
            "--engine=rtl",
            f"--rtl-images={args.rtl_images}",
            f"--report-json={rtl_json}",
        ]
        if args.full_firmware:
            cmd.append("--full-firmware")
        out = run_cmd(cmd)
        rtl_log.write_text(out, encoding="utf-8")
        results["rtl_cosim"] = json.loads(rtl_json.read_text(encoding="utf-8"))
        if results["rtl_cosim"]["status"] != "PASS":
            raise RuntimeError("ZedBoard SystemC + Verilator RTL Co-Sim VP failed")

    verify_baseline_frozen()

    summary = {
        "status": "PASS",
        "scope": "ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform (Unmodified Bare-Metal ARM Cortex-A9 Driver over TLM-2.0 + Verilator --sc RTL Co-Simulation)",
        "started_utc": started,
        "finished_utc": now_utc(),
        "platform": platform.platform(),
        "systemc_home": sc_home,
        "engines_executed": list(results.keys()),
        "results": results,
    }
    (RPT / "vp_verification.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("\n========================================================================")
    print("  ALL ZEDBOARD SYSTEMC VIRTUAL PLATFORM PRE-BRING-UP CHECKS PASSED!")
    print(f"  Report saved to: {RPT / 'vp_verification.json'}")
    print("========================================================================")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
