#!/usr/bin/env python3
"""Assemble the standalone NPU IP package (`ip_package/npu_v1.0/`) and write SHA256SUMS.txt.

Copies the frozen R1 RTL/HAL/ABI from the project, regenerates file lists and package metadata,
runs the model compiler and hashes every packaged file. Run tb/run_tests.sh (Linux/WSL) for the
adapter / R2 testbenches; this script does not run simulation.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def copy_core_assets():
    # 1. Copy core RTL
    rtl_core = HERE / "rtl/core"
    rtl_core.mkdir(parents=True, exist_ok=True)
    for sv in sorted((ROOT / "p4/rtl").glob("*.sv")):
        shutil.copy2(sv, rtl_core / sv.name)

    # 2. Copy SVA assertions
    sva_dir = HERE / "rtl/assertions"
    sva_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "p4/assertions/npu_assertions.sv", sva_dir / "npu_assertions.sv")

    # 2b. Copy the controller testbench and its frozen R1 reference
    (HERE / "tb/reference").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "p4/reference/npu_controller_r1.sv", HERE / "tb/reference/npu_controller_r1.sv")
    shutil.copy2(ROOT / "p4/tb/npu_controller_tb.sv", HERE / "tb/npu_controller_tb.sv")

    # 3. Copy Software HAL, CSR headers, ABI spec, and CPU reference ops
    sw_inc = HERE / "sw/include"
    sw_src = HERE / "sw/src"
    sw_spec = HERE / "sw/spec"
    for d in (sw_inc, sw_src, sw_spec):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "p2/01_register_abi_interfaces/include/npu_csr.h", sw_inc / "npu_csr.h")
    shutil.copy2(ROOT / "platform/cheshire_v0/npu_hal.h", sw_inc / "npu_hal.h")
    shutil.copy2(ROOT / "p3/02_quantized_mlp_cnn/cpu_ops.h", sw_inc / "cpu_ops.h")
    shutil.copy2(ROOT / "platform/cheshire_v0/npu_hal.c", sw_src / "npu_hal.c")
    shutil.copy2(ROOT / "p3/02_quantized_mlp_cnn/cpu_ops.c", sw_src / "cpu_ops.c")
    shutil.copy2(ROOT / "p2/01_register_abi_interfaces/spec/npu_csr_abi.json", sw_spec / "npu_csr_abi.json")

    # 4. Copy Constraints (XDC for FPGA OOC, SDC for ASIC)
    con_dir = HERE / "constraints"
    con_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "reports/csr_width_20261021/vivado/constraints.xdc", con_dir / "npu_ooc_100mhz.xdc")
    shutil.copy2(ROOT / "asic/constraints/npu_asic.sdc", con_dir / "npu_asic_100mhz.sdc")

    # 5. Copy Documentation deliverables
    doc_dir = HERE / "doc"
    doc_dir.mkdir(parents=True, exist_ok=True)
    # Single architecture specification since 2026-11-22 (doc/spec.md was merged into it).
    # Word/PDF only: the Markdown source keeps repo-relative links and stays in reports/do_an_npu.
    for fn in ("NPU_IP_HAS_v1.0.docx", "NPU_IP_HAS_v1.0.pdf"):
        src = ROOT / "reports/do_an_npu" / fn
        if src.is_file():
            shutil.copy2(src, doc_dir / fn)


def write_packaging_metadata():
    # 1. File list (npu.f) in dependency order
    flist = [
        "# npu v1.0 synthesis and simulation file list",
        "rtl/core/npu_sram_macro.sv",
        "rtl/core/npu_scratchpad.sv",
        "rtl/core/npu_pe.sv",
        "rtl/core/npu_array.sv",
        "rtl/core/npu_skew.sv",
        "rtl/core/npu_compute.sv",
        "rtl/core/npu_collector.sv",
        "rtl/core/npu_csr.sv",
        "rtl/core/npu_controller.sv",
        "rtl/core/npu_axi_dma.sv",
        "rtl/core/npu_isolation_guard.sv",
        "rtl/core/npu_axi_isolation.sv",
        "rtl/core/npu_ddr_commit_fence.sv",
        "rtl/core/npu_top.sv",
        "rtl/core/npu_platform_wrapper.sv",
        "# Standard Bus & Platform Adapters",
        "rtl/adapters/npu_apb_bridge.sv",
        "rtl/adapters/npu_axil_bridge.sv",
        "rtl/adapters/npu_mig_retire_bridge.sv",
        "# R2 extension (stand-alone, not instantiated in npu_top): post-processing unit",
        "rtl/r2_extensions/npu_postproc.sv",
    ]
    (HERE / "npu.f").write_text("\n".join(flist) + "\n", encoding="utf-8")

    # 2. Bender.yml (PULP / Cheshire ecosystem package manifest)
    bender = """package:
  name: npu
  authors:
    - "NPU SoC V0 project"

sources:
  - files:
      - rtl/core/npu_sram_macro.sv
      - rtl/core/npu_scratchpad.sv
      - rtl/core/npu_pe.sv
      - rtl/core/npu_array.sv
      - rtl/core/npu_skew.sv
      - rtl/core/npu_compute.sv
      - rtl/core/npu_collector.sv
      - rtl/core/npu_csr.sv
      - rtl/core/npu_controller.sv
      - rtl/core/npu_axi_dma.sv
      - rtl/core/npu_isolation_guard.sv
      - rtl/core/npu_axi_isolation.sv
      - rtl/core/npu_ddr_commit_fence.sv
      - rtl/core/npu_top.sv
      - rtl/core/npu_platform_wrapper.sv
      - rtl/adapters/npu_apb_bridge.sv
      - rtl/adapters/npu_axil_bridge.sv
      - rtl/adapters/npu_mig_retire_bridge.sv
      - rtl/r2_extensions/npu_postproc.sv
"""
    (HERE / "Bender.yml").write_text(bender, encoding="utf-8")

    # 3. FuseSoC .core file
    fusesoc = """CAPI=2:
name: npu_soc:ip:npu:1.0.0
description: Output-Stationary 8x8 INT8 GEMM Neural Processing Unit IP Core

filesets:
  rtl:
    files:
      - rtl/core/npu_sram_macro.sv
      - rtl/core/npu_scratchpad.sv
      - rtl/core/npu_pe.sv
      - rtl/core/npu_array.sv
      - rtl/core/npu_skew.sv
      - rtl/core/npu_compute.sv
      - rtl/core/npu_collector.sv
      - rtl/core/npu_csr.sv
      - rtl/core/npu_controller.sv
      - rtl/core/npu_axi_dma.sv
      - rtl/core/npu_isolation_guard.sv
      - rtl/core/npu_axi_isolation.sv
      - rtl/core/npu_ddr_commit_fence.sv
      - rtl/core/npu_top.sv
      - rtl/core/npu_platform_wrapper.sv
      - rtl/adapters/npu_apb_bridge.sv
      - rtl/adapters/npu_axil_bridge.sv
      - rtl/adapters/npu_mig_retire_bridge.sv
      - rtl/r2_extensions/npu_postproc.sv
    file_type: systemVerilogSource

targets:
  default:
    filesets: [rtl]
    toplevel: npu_platform_wrapper
"""
    (HERE / "npu.core").write_text(fusesoc, encoding="utf-8")

    # 4. IEEE 1685 IP-XACT component.xml
    ipxact = """<?xml version="1.0" encoding="UTF-8"?>
<spirit:component xmlns:spirit="http://www.spiritconsortium.org/XMLSchema/SPIRIT/1685-2009">
  <spirit:vendor>npu-soc</spirit:vendor>
  <spirit:library>ip</spirit:library>
  <spirit:name>npu</spirit:name>
  <spirit:version>1.0.0</spirit:version>
  <spirit:busInterfaces>
    <spirit:busInterface>
      <spirit:name>m_axi_dma</spirit:name>
      <spirit:busType spirit:vendor="amba.com" spirit:library="AMBA4" spirit:name="AXI4" spirit:version="r0p0_0"/>
      <spirit:master/>
    </spirit:busInterface>
    <spirit:busInterface>
      <spirit:name>s_csr_regbus</spirit:name>
      <spirit:busType spirit:vendor="pulp-platform.org" spirit:library="interface" spirit:name="reg_iface" spirit:version="1.0"/>
      <spirit:slave/>
    </spirit:busInterface>
  </spirit:busInterfaces>
  <spirit:model>
    <spirit:views>
      <spirit:view>
        <spirit:name>rtl</spirit:name>
        <spirit:envIdentifier>systemVerilog:Kactus2:</spirit:envIdentifier>
        <spirit:topLevelModuleName>npu_platform_wrapper</spirit:topLevelModuleName>
      </spirit:view>
    </spirit:views>
  </spirit:model>
</spirit:component>
"""
    (HERE / "component.xml").write_text(ipxact, encoding="utf-8")


def main():
    copy_core_assets()
    write_packaging_metadata()
    # Run the model compiler (Direction 5)
    subprocess.run([sys.executable, str(HERE / "compiler/npu_compiler.py")], check=True)

    # Write SHA256SUMS.txt manifest for the entire IP package
    all_files = sorted(
        p for p in HERE.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != "SHA256SUMS.txt" and "obj_dir" not in p.parts
    )
    lines = [f"{sha256(p)}  {p.relative_to(HERE).as_posix()}" for p in all_files]
    (HERE / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[package_ip] Packaged {len(all_files)} files into {HERE} with SHA256SUMS.txt")


if __name__ == "__main__":
    main()
