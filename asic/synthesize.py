"""Map the real NPU block to Nangate45 standard cells, including scratchpads."""
import argparse
import json
from common import HERE, ROOT, BUILD, LIB, artifact, check, command, execute, require, save


def run(record):
    require(LIB.is_file(), "Run bootstrap_nangate.py first")
    rtl = [*sorted((ROOT / "p4/rtl").glob("*.sv")), HERE / "rtl/npu_asic_top.sv"]
    script = BUILD / "synthesis.ys"
    netlist = BUILD / "npu_asic_mapped.v"
    mapped = BUILD / "npu_asic_mapped.json"
    stats = BUILD / "synthesis_stat.json"
    script.write_text(
        "read_liberty -lib " + str(LIB) + "\n"
        + "read_verilog -sv -DSYNTHESIS " + " ".join(map(str, rtl)) + "\n"
        + "hierarchy -check -top npu_asic_top\n"
        + "synth -top npu_asic_top -flatten -noabc\n"
        + "dfflibmap -liberty " + str(LIB) + "\n"
        + "abc -liberty " + str(LIB) + " -D 8000\n"
        + "hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z\n"
        + "delete t:$scopeinfo\nclean\ncheck -assert\n"
        + "tee -o " + str(stats) + " stat -json -liberty " + str(LIB) + "\n"
        + "write_verilog -noattr -noexpr " + str(netlist) + "\n"
        + "write_json " + str(mapped) + "\n")
    record["yosys_version"] = command(record, ["yosys", "-V"], "yosys_version").strip()
    command(record, ["yosys", "-Q", "-T", "-s", script], "synthesis", timeout=2400)
    data = json.loads(mapped.read_text())
    cells = data["modules"]["npu_asic_top"]["cells"]
    require(cells, "Empty mapped design")
    forbidden = [c["type"] for c in cells.values() if c["type"].startswith("$") or c["type"] not in data["modules"]]
    require(not forbidden, "Unmapped or unresolved cells: " + str(sorted(set(forbidden))))
    require(not any("RAMB" in c["type"] or "DSP48" in c["type"] for c in cells.values()), "FPGA cells survived")
    stat = json.loads(stats.read_text())
    top = stat["modules"]["\\npu_asic_top"]
    record["metrics"] = {"cell_count": len(cells), "cell_area_um2": top["area"],
                          "memory_implementation": "standard-cell flip-flops and muxes; 1280 bytes logical scratchpad",
                          "corner": "Nangate45 typical", "clock_target_ns": 10.0,
                          "timing_status": "NOT_MEASURED_BY_SYNTHESIS"}
    for path in [script, netlist, mapped, stats]:
        artifact(record, path)
    print(json.dumps(record["metrics"]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    check("synthesis") if args.check else execute("synthesis", run)
