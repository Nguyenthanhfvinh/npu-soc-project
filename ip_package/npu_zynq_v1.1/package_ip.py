"""Build and verify the Vivado IP-Catalog package npu-soc:ip:npu_zynq:1.1.

  python ip_package/npu_zynq_v1.1/package_ip.py                copy sources + package (component.xml, xgui) + SHA256SUMS
  python ip_package/npu_zynq_v1.1/package_ip.py --validate     ... + rebuild ZedBoard PS+PL SoC from the IP to a bitstream
  python ip_package/npu_zynq_v1.1/package_ip.py --check        verify raw-byte SHA256SUMS integrity (exit 0/1) and report source drift (info)
  python ip_package/npu_zynq_v1.1/package_ip.py --check-drift  report drift vs development source only (exit 0 if equal, 2 if drifted)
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


def check_integrity() -> tuple[list[str], list[str], list[str], int]:
    """Verify raw-byte SHA256 of every file in the package against SHA256SUMS.txt."""
    manifest = HERE / "SHA256SUMS.txt"
    if not manifest.is_file():
        return [], ["SHA256SUMS.txt"], [], 0
    listed = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, n = line.split("  ", 1)
        listed[n] = h
    missing = [n for n in listed if not (HERE / n).is_file()]
    mismatched = [n for n, h in listed.items() if (HERE / n).is_file() and sha(HERE / n) != h]
    unlisted = [p.relative_to(HERE).as_posix() for p in manifest_files() if p.relative_to(HERE).as_posix() not in listed]
    return mismatched, missing, unlisted, len(listed)


def check_source_drift() -> tuple[list[str], list[str]]:
    """Compare frozen package files against current development sources (informational)."""
    drifted = []
    src_missing = []
    for rel, src in COPIES.items():
        if not src.is_file():
            src_missing.append(rel)
        elif not (HERE / rel).is_file() or sha(HERE / rel) != sha(src):
            drifted.append(rel)
    return drifted, src_missing


def report_drift(drifted: list[str], src_missing: list[str]) -> None:
    if src_missing:
        print(
            f"[SOURCE DRIFT] INFO: {len(src_missing)}/{len(COPIES)} development source(s) unavailable "
            f"(standalone package check); {len(drifted)} drifted: {drifted}"
        )
    elif drifted:
        print(
            f"[SOURCE DRIFT] INFO: {len(drifted)}/{len(COPIES)} package files differ from development source "
            f"(valid for frozen v1.1 baseline): {drifted}"
        )
    else:
        print(f"[SOURCE DRIFT] INFO: {len(COPIES)}/{len(COPIES)} package files match development source")


def check() -> int:
    mismatched, missing, unlisted, total = check_integrity()
    drifted, src_missing = check_source_drift()
    report_drift(drifted, src_missing)
    if mismatched or missing or unlisted:
        print(
            f"[INTEGRITY] FAIL: mismatched={len(mismatched)} {mismatched} "
            f"missing={len(missing)} {missing} unlisted={len(unlisted)} {unlisted}",
            file=sys.stderr,
        )
        return 1
    print(f"[INTEGRITY] PASS: {total}/{total} manifest raw-byte SHA256 hashes OK, 0 missing, 0 unlisted")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-drift", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if a.check_drift:
        drifted, src_missing = check_source_drift()
        report_drift(drifted, src_missing)
        sys.exit(2 if (drifted or src_missing) else 0)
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
    sys.exit(check())


if __name__ == "__main__":
    main()
