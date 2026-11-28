"""Replay the existing independent HAL corpus through the new ASIC wrapper."""
import argparse
import json
from pathlib import Path
import sys
from common import HERE, ROOT, BUILD, REPORTS, artifact, check, command, environment, execute, require


def run(record):
    old = ROOT / "p4/platform_integration"
    sys.path.insert(0, str(old))
    from build_native import sources
    fixture = BUILD / "npu_hal_asic.sv"
    text = (old / "npu_hal_soc.sv").read_text()
    require(text.count("npu_platform_wrapper dut(") == 1, "Fixture wrapper changed")
    require(text.count(".TECH(1)") == 1, "Fixture memory contract changed")
    fixture.write_text(text.replace("npu_platform_wrapper dut(", "npu_asic_top dut(").replace(".TECH(1)", ".TECH(0)"))
    selected = [p for p in sources() if p.name not in ("RAMB36E2_verilator.v", "npu_hal_soc.sv")]
    selected += [HERE / "rtl/npu_asic_top.sv", fixture]
    dest = BUILD / "rtl_sim"
    dest.mkdir(exist_ok=True)
    include = ROOT / "p2/01_register_abi_interfaces/include"
    plat = ROOT / "platform/cheshire_v0"
    hal = dest / "npu_hal.o"
    env = environment()
    command(record, ["gcc", "-std=c11", "-O2", "-fPIC", "-Wall", "-Wextra", "-Werror",
                     "-I" + str(include), "-c", plat / "npu_hal.c", "-o", hal], "rtl_hal_compile", env=env)
    cmd = ["verilator", "--cc", "--exe", "--build", "--timing", "--assert", "--coverage-user", "-Wno-fatal",
           "--top-module", "npu_hal_soc", "--Mdir", str(dest), "-o", "libnpu_hal_soc.so",
           "-I" + str(plat / "vendor/common_cells/include"), "-I" + str(plat / "vendor/register_interface/include"),
           *map(str, selected), str(old / "hal_bridge.cpp"), "-CFLAGS",
           "-std=c++17 -fPIC -I" + str(plat) + " -I" + str(include), "-LDFLAGS", "-shared " + str(hal),
           "-MAKEFLAGS", "OPT_FAST=-O3 OPT_SLOW=-O1", "-j", "2"]
    command(record, cmd, "rtl_verilator_build", env=env, timeout=1200)
    library = dest / "libnpu_hal_soc.so"
    for mode, flags in [("normal", []), ("optimized", ["-O"])]:
        out = REPORTS / ("rtl_" + mode + ".json")
        cov = REPORTS / ("rtl_" + mode + "_coverage.dat")
        mode_env = dict(env, NPU_SOC_LIBRARY=str(library), NPU_SOC_COVERAGE=str(cov))
        command(record, [sys.executable, *flags, old / "verify_soc.py", "--out", out],
                "rtl_" + mode, env=mode_env, timeout=7200)
        result = json.loads(out.read_text())
        require(result["status"] == "PASS" and result["skip_count"] == 0, "Incomplete verification")
        require(len(result["vectors"]) == 20 and len(result["rejections"]) == 7
                and len(result["fault_recovery"]) == 2 and result["trained_gemm_jobs"] == 400, "Incomplete corpus")
        artifact(record, out)
        artifact(record, cov)
    record["scope"] = "ASIC wrapper TECH=0 RTL simulation; 20 vectors, 7 rejects, 2 recovery, 200 trained networks per mode; no mapped-netlist or silicon proof"
    artifact(record, fixture)
    artifact(record, library)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    check("rtl") if args.check else execute("rtl", run)
