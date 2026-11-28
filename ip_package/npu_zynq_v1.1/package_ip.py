"""Build the Vivado IP-Catalog package npu-soc:ip:npu_zynq:1.1 from fpga/zedboard (single source of truth).

  python ip_package/npu_zynq_v1.1/package_ip.py              copy sources + package (component.xml, xgui) + SHA256SUMS
  python ip_package/npu_zynq_v1.1/package_ip.py --validate   ... + rebuild ZedBoard PS+PL SoC from the IP to a bitstream
  python ip_package/npu_zynq_v1.1/package_ip.py --check      verify sources still equal fpga/zedboard and SHA256SUMS
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ZB = ROOT / "fpga" / "zedboard"
VIVADO = Path(r"C:\Xilinx\2025.1\Vivado\bin\vivado.bat")
RTL = [
    "npu_pe.sv", "npu_array.sv", "npu_skew.sv", "npu_compute.sv", "npu_sram_macro.sv", "npu_scratchpad.sv",
    "npu_collector.sv", "npu_csr.sv", "npu_controller.sv", "npu_axi_dma.sv", "npu_isolation_guard.sv",
    "npu_axi_isolation.sv", "npu_top.sv", "npu_platform_wrapper.sv", "zedboard_axil_bridge.sv",
    "zedboard_npu_subsys.sv", "zedboard_npu_subsys_v.v",
]
COPIES = {f"rtl/{n}": ZB / "rtl" / n for n in RTL}
COPIES.update({
    "sw/zedboard_npu_driver.h": ZB / "sw" / "zedboard_npu_driver.h",
    "sw/zedboard_npu_driver.c": ZB / "sw" / "zedboard_npu_driver.c",
    "sim/npu_assertions.sv": ROOT / "p4" / "assertions" / "npu_assertions.sv",
    "sim/zedboard_subsys_tb.sv": ZB / "sim" / "zedboard_subsys_tb.sv",
    "constraints/zedboard_leds_example.xdc": ZB / "constraints" / "zedboard.xdc",
})
SKIP_DIRS = {"build", "__pycache__", ".Xil"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def vivado(script: str) -> None:
    log = HERE / "build" / (Path(script).stem + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(VIVADO), "-mode", "batch", "-nojournal", "-log", str(log), "-source", str(HERE / "scripts" / script)]
    r = subprocess.run(cmd, cwd=HERE / "build", capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith(("PACKAGE_RESULT", "INTERFACES", "PARAMETERS", "VALIDATE_RESULT", "ERROR", "CRITICAL WARNING")):
            print("  " + line)
    if r.returncode != 0:
        sys.exit(f"Vivado {script} failed (rc={r.returncode}); see {log}")


def manifest_files():
    return sorted(p for p in HERE.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"
                  and not (SKIP_DIRS & set(p.relative_to(HERE).parts)))


def write_manifest() -> None:
    lines = [f"{sha(p)}  {p.relative_to(HERE).as_posix()}" for p in manifest_files()]
    (HERE / "SHA256SUMS.txt").write_bytes(("\n".join(lines) + "\n").encode())
    print(f"[npu_zynq] SHA256SUMS.txt: {len(lines)} files")


def check() -> None:
    bad = [rel for rel, src in COPIES.items() if sha(HERE / rel) != sha(src)]
    listed = {}
    for line in (HERE / "SHA256SUMS.txt").read_text().splitlines():
        h, n = line.split("  ", 1)
        listed[n] = h
    bad += [n for n, h in listed.items() if not (HERE / n).is_file() or sha(HERE / n) != h]
    extra = [p.relative_to(HERE).as_posix() for p in manifest_files() if p.relative_to(HERE).as_posix() not in listed]
    if bad or extra:
        sys.exit(f"CHECK FAIL: stale/changed={bad} unlisted={extra}")
    print(f"CHECK PASS: {len(COPIES)} sources equal fpga/zedboard + p4 assertions; {len(listed)} manifest hashes OK")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    for rel, src in COPIES.items():
        dst = HERE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    print(f"[npu_zynq] copied {len(COPIES)} source files")
    vivado("package_ip.tcl")
    if a.validate:
        result = HERE / "validation" / "validation.json"
        result.unlink(missing_ok=True)  # never read a stale PASS from an earlier run
        vivado("validate_ip.tcl")
        status = json.loads(result.read_text(encoding="utf-8")).get("status") if result.is_file() else None
        if status != "PASS_BITSTREAM_FROM_PACKAGED_IP":
            sys.exit(f"VALIDATE FAIL: validation.json status={status}")
        print(f"[npu_zynq] validation.json status={status}")
    write_manifest()
    check()


if __name__ == "__main__":
    main()
