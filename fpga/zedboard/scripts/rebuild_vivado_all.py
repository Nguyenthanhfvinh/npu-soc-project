#!/usr/bin/env python3
"""Run Vivado 2025.1 OOC (100 MHz) + Full ZedBoard PS+PL SoC (100 MHz) builds and record structured implementation.json manifests."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ZB = HERE.parent
RPT = ZB / "reports"
VIVADO = Path(r"C:\Xilinx\2025.1\Vivado\bin\vivado.bat")


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_slice_luts_from_hier(txt: str) -> int:
    # First non-header data row in report_utilization -hierarchical is the top module
    for line in txt.splitlines():
        if "|" in line and ("npu_platform_wrapper" in line or "zedboard_soc_wrapper" in line):
            cols = [c.strip() for c in line.split("|")]
            if len(cols) >= 4 and cols[3].isdigit():
                return int(cols[3])
    raise ValueError("Could not parse top-level Total LUTs from hierarchical utilization report")


def parse_summary_table(txt: str) -> dict:
    out = {}
    for key, pat in [
        ("slice_luts", r"\|\s*Slice LUTs\*?\s*\|\s*(\d+)\s*\|"),
        ("slice_registers", r"\|\s*Slice Registers\s*\|\s*(\d+)\s*\|"),
        ("ramb36e1", r"\|\s*RAMB36/FIFO\*?\s*\|\s*(\d+)\s*\|"),
        ("dsp48e1", r"\|\s*DSPs\s*\|\s*(\d+)\s*\|"),
    ]:
        m = re.search(pat, txt)
        if not m:
            raise ValueError(f"Could not parse {key} from utilization_summary.txt")
        out[key] = int(m.group(1))
    return out


def main() -> None:
    soc_only = "--soc-only" in sys.argv[1:]
    ooc_dir = RPT / "ooc_100mhz"
    soc_dir = RPT / "soc_100mhz"
    ooc_dir.mkdir(parents=True, exist_ok=True)
    soc_dir.mkdir(parents=True, exist_ok=True)

    # 1. Run OOC 100 MHz (unless --soc-only)
    if not soc_only:
        t0_ooc = now_utc()
        subprocess.run(
            [
                str(VIVADO), "-mode", "batch", "-nojournal",
                "-log", str(ooc_dir / "vivado.log"),
                "-source", str(HERE / "ooc_compare.tcl"),
            ],
            check=True,
        )
        t1_ooc = now_utc()
        raw_ooc = json.loads((ooc_dir / "implementation.json").read_text(encoding="utf-8"))
        ooc_luts = parse_slice_luts_from_hier((ooc_dir / "routed_utilization.txt").read_text(encoding="utf-8"))
        ooc_manifest = {
            "status": "PASS" if (raw_ooc["setup_slack_ns"] >= 0.0 and raw_ooc["hold_slack_ns"] >= 0.0 and raw_ooc["drc_errors"] == 0) else "FAIL",
            "scope": "optimized standalone NPU wrapper OOC on ZedBoard (xc7z020clg484-1)",
            "part": "xc7z020clg484-1",
            "clock_ns": 10.0,
            "freq_mhz": 100.0,
            "started_utc": t0_ooc,
            "finished_utc": t1_ooc,
            "setup_slack_ns": round(float(raw_ooc["setup_slack_ns"]), 3),
            "hold_slack_ns": round(float(raw_ooc["hold_slack_ns"]), 3),
            "slice_luts": ooc_luts,
            "slice_luts_pct": round(ooc_luts * 100.0 / 53200.0, 2),
            "lut_cells_by_prefix": int(raw_ooc["lut_cells_by_prefix"]),
            "ff": int(raw_ooc["ff"]),
            "dsp": int(raw_ooc["dsp"]),
            "ramb36": int(raw_ooc["ramb36"]),
            "drc_errors": int(raw_ooc["drc_errors"]),
        }
        (ooc_dir / "implementation.json").write_text(json.dumps(ooc_manifest, indent=2) + "\n", encoding="utf-8")
        print("[OOC 100 MHz]", json.dumps(ooc_manifest))

    # 2. Run Full ZedBoard PS + PL SoC 100 MHz
    t0_soc = now_utc()
    subprocess.run(
        [
            str(VIVADO), "-mode", "batch", "-nojournal",
            "-log", str(soc_dir / "vivado.log"),
            "-source", str(HERE / "build_zedboard_soc.tcl"),
        ],
        check=True,
    )
    t1_soc = now_utc()
    raw_soc = json.loads((soc_dir / "implementation.json").read_text(encoding="utf-8"))
    util = parse_summary_table((soc_dir / "utilization_summary.txt").read_text(encoding="utf-8"))
    bit_p = soc_dir / "zedboard_soc_wrapper.bit"
    xsa_p = soc_dir / "zedboard_soc_wrapper.xsa"
    soc_manifest = {
        "status": raw_soc["status"],
        "scope": "Full ZedBoard Zynq-7020 PS + PL NPU SoC @ 100.0 MHz",
        "part": "xc7z020clg484-1",
        "freq_mhz": 100.0,
        "started_utc": t0_soc,
        "finished_utc": t1_soc,
        "setup_wns_ns": round(float(raw_soc["setup_slack_ns"]), 3),
        "hold_whs_ns": round(float(raw_soc["hold_slack_ns"]), 3),
        "slice_luts": util["slice_luts"],
        "slice_luts_pct": round(util["slice_luts"] * 100.0 / 53200.0, 2),
        "lut_cells_by_prefix": int(raw_soc["lut_cells_by_prefix"]),
        "slice_registers": util["slice_registers"],
        "slice_registers_pct": round(util["slice_registers"] * 100.0 / 106400.0, 2),
        "ramb36e1": util["ramb36e1"],
        "ramb36e1_pct": round(util["ramb36e1"] * 100.0 / 140.0, 2),
        "dsp48e1": util["dsp48e1"],
        "dsp48e1_pct": round(util["dsp48e1"] * 100.0 / 220.0, 2),
        "drc_errors": int(raw_soc["drc_errors"]),
        "bitstream": {
            "file": bit_p.name,
            "bytes": bit_p.stat().st_size,
            "compressed": True,
            "sha256": sha256(bit_p),
        },
        "xsa": {
            "file": xsa_p.name,
            "bytes": xsa_p.stat().st_size,
            "sha256": sha256(xsa_p),
        },
    }
    (soc_dir / "implementation.json").write_text(json.dumps(soc_manifest, indent=2) + "\n", encoding="utf-8")
    print("[SoC 100 MHz]", json.dumps(soc_manifest))


if __name__ == "__main__":
    main()
