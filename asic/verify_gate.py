"""Replay directed functional corpus on the mapped standard-cell netlist.

Zero-delay Liberty-derived cell functions; not SDF timing simulation or LEC.
"""
import argparse
import json
import sys
from common import HERE, ROOT, BUILD, REPORTS, LIB, artifact, check, command, environment, execute, require, sha


def run(record):
    check("synthesis")
    record["synthesis_record_sha256"] = sha(REPORTS / "synthesis.json")
    old = ROOT / "p4/platform_integration"
    sys.path.insert(0, str(old))
    from build_native import sources
    models = BUILD / "nangate45_functional.v"
    script = BUILD / "cell_models.ys"
    script.write_text(f"read_liberty -ignore_miss_func -ignore_miss_dir {LIB}\nwrite_verilog -noattr {models}\n")
    command(record, ["yosys", "-Q", "-T", "-s", script], "gate_cell_models")
    fixture = BUILD / "npu_hal_gate.sv"
    text = (old / "npu_hal_soc.sv").read_text()
    require(text.count("npu_platform_wrapper dut(") == 1 and text.count(".TECH(1)") == 1, "Fixture changed")
    fixture.write_text(text.replace("npu_platform_wrapper dut(", "npu_asic_top dut(").replace(".TECH(1)", ".TECH(0)"))
    selected = [p for p in sources() if "p4/rtl" not in p.as_posix() and p.name not in
                ("RAMB36E2_verilator.v", "npu_hal_soc.sv", "npu_assertions.sv")]
    selected += [ROOT / "p4/rtl/npu_sram_macro.sv", ROOT / "p4/rtl/npu_ddr_commit_fence.sv",
                 BUILD / "npu_asic_mapped.v", models, fixture]
    dest = BUILD / "gate_sim"
    dest.mkdir(exist_ok=True)
    include = ROOT / "p2/01_register_abi_interfaces/include"
    plat = ROOT / "platform/cheshire_v0"
    hal = dest / "npu_hal.o"
    env = environment()
    command(record, ["gcc", "-std=c11", "-O2", "-fPIC", "-Wall", "-Wextra", "-Werror",
                     "-I" + str(include), "-c", plat / "npu_hal.c", "-o", hal], "gate_hal_compile", env=env)
    cmd = ["verilator", "--cc", "--exe", "--build", "--timing", "--assert", "--coverage-user", "-Wno-fatal",
           "--top-module", "npu_hal_soc", "--Mdir", str(dest), "-o", "libnpu_hal_soc.so",
           "-I" + str(plat / "vendor/common_cells/include"), "-I" + str(plat / "vendor/register_interface/include"),
           *map(str, selected), str(old / "hal_bridge.cpp"), "-CFLAGS",
           "-std=c++17 -fPIC -I" + str(plat) + " -I" + str(include), "-LDFLAGS", "-shared " + str(hal),
           "-MAKEFLAGS", "OPT_FAST=-O3 OPT_SLOW=-O1", "-j", "2"]
    command(record, cmd, "gate_verilator_build", env=env, timeout=1800)
    library = dest / "libnpu_hal_soc.so"
    for mode, flags in [("normal", []), ("optimized", ["-O"])]:
        out = REPORTS / ("gate_" + mode + ".json")
        cov = REPORTS / ("gate_" + mode + "_coverage.dat")
        mode_env = dict(env, NPU_SOC_LIBRARY=str(library), NPU_SOC_COVERAGE=str(cov))
        command(record, [sys.executable, *flags, old / "verify_soc.py", "--out", out, "--smoke"],
                "gate_" + mode, env=mode_env, timeout=3600)
        result = json.loads(out.read_text())
        require(result["status"] == "PASS" and result["skip_count"] == 0, "Incomplete gate simulation")
        require(len(result["vectors"]) == 20 and len(result["rejections"]) == 7
                and len(result["fault_recovery"]) == 2 and result["trained_gemm_jobs"] == 0, "Unexpected corpus")
        result["scope"] = "Zero-delay Nangate45 mapped netlist; directed vectors/reject/recovery only; no trained evaluation, SDF or RTL-netlist equivalence proof"
        out.write_text(json.dumps(result, indent=2) + "\n")
        artifact(record, out)
        artifact(record, cov)
    record["scope"] = "Mapped gate netlist, zero-delay functional replay; 20 vectors, 7 rejects, 2 recovery per mode; not LEC or timing sign-off"
    for path in [fixture, models, script, library]:
        artifact(record, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        record = check("gate")
        require(record["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Synthesis record changed")
    else:
        execute("gate", run)
