"""Insert real ANTENNA_X1 cells into an isolated copy of the clean routed DB."""
import json
import argparse
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, ROOT, BUILD, REPORTS, LIB, now, save, sha
from physical import tool_env


def main(trial_name="incremental"):
    source = BUILD / "routed.odb"
    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    prefix = "antenna_diode_" + trial_name
    trial_db = BUILD / (prefix + ".odb")
    trial_def = BUILD / (prefix + ".def")
    guide = BUILD / (prefix + ".guide")
    route_drc = REPORTS / (prefix + "_route_drc.rpt")
    route_maze = REPORTS / (prefix + "_route_maze.log")
    script = BUILD / (prefix + "_trial.tcl")
    log = REPORTS / (prefix + "_trial.log")
    tech_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef"
    macro_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"
    cell_gds = HERE / "toolchain/layout_assets/platforms/nangate45/gds/NangateOpenCellLibrary.gds"
    inputs = {"routed_odb": sha(source), "physical_record": sha(REPORTS / "physical.json"),
              "tech_lef": sha(tech_lef), "macro_lef": sha(macro_lef), "antenna_cell_gds": sha(cell_gds),
              "sdc": sha(HERE / "constraints/npu_asic.sdc"),
              "setrc_tcl": sha(HERE / "platform/nangate45/setRC.tcl"), "openroad": sha(binary),
              "driver": sha(Path(__file__))}
    lines = [
        "set_thread_count 2", f"read_liberty {LIB}", f"read_db {source}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"source {HERE / 'platform/nangate45/setRC.tcl'}",
        "set block [ord::get_db_block]", "set db [ord::get_db]",
        "set fillers {}",
        'foreach inst [$block getInsts] {if {[string match "FILLCELL_*" [[$inst getMaster] getName]]} {lappend fillers $inst}}',
        "foreach inst $fillers {odb::dbInst_destroy $inst}",
        "puts \"REMOVED_FILLERS [llength $fillers]\"",
        "set diode_master [$db findMaster ANTENNA_X1]",
        'if {$diode_master == "NULL"} {error "ANTENNA_X1 master missing"}',
        "set diode_width 380", "set power_net [$block findNet VDD]", "set ground_net [$block findNet VSS]",
        'if {$power_net == "NULL" || $ground_net == "NULL"} {error "Supply net missing"}',
        "proc add_diodes {block master power ground net_name count start_x start_y width prefix} {",
        "  set net [$block findNet $net_name]",
        '  if {$net == "NULL"} {error "Missing signal net $net_name"}',
        "  for {set i 0} {$i < $count} {incr i} {",
        '    set inst_name "${prefix}_${i}"',
        "    set inst [odb::dbInst_create $block $master $inst_name]",
        '    if {$inst == "NULL"} {error "Failed to create $inst_name"}',
        '    $inst setOrient R0',
        "    $inst setLocation [expr {$start_x + $i * $width}] $start_y",
        "    $inst setPlacementStatus PLACED",
        "    [$inst findITerm A] connect $net",
        "    [$inst findITerm VDD] connect $power",
        "    [$inst findITerm VSS] connect $ground",
        "  }", "}",
        "add_diodes $block $diode_master $power_net $ground_net clk_i 24 721000 753200 $diode_width ANTENNA_CLK",
        "add_diodes $block $diode_master $power_net $ground_net rvalid_i 2 684700 1408400 $diode_width ANTENNA_RVALID",
        "proc clear_signal_wire {block net_name} {",
        "  set net [$block findNet $net_name]",
        '  if {$net == "NULL"} {error "Missing signal net $net_name"}',
        "  set wire [$net getWire]",
        '  if {$wire != "NULL"} {odb::dbWire_destroy $wire}',
        "}",
        "clear_signal_wire $block clk_i",
        "clear_signal_wire $block rvalid_i",
        "set_routing_layers -signal metal2-metal10 -clock metal4-metal10",
        f"global_route -guide_file {guide} -verbose",
        "detailed_placement",
        f"global_route -guide_file {guide} -verbose",
        f"detailed_route -output_drc {route_drc} -output_maze {route_maze} -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30",
        "filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}",
        "check_placement -verbose",
        "set antenna_count 0",
        'foreach inst [$block getInsts] {if {[[$inst getMaster] getName] eq "ANTENNA_X1"} {incr antenna_count}}',
        'puts "ANTENNA_INSTANCE_COUNT $antenna_count"',
        "report_design_area", f"write_db {trial_db}", f"write_def {trial_def}", "exit", "",
    ]
    script.write_text("\n".join(lines), encoding="utf-8")
    record_path = REPORTS / (prefix + "_trial.json")
    record = {"status": "RUNNING", "started_utc": now(), "inputs": inputs,
              "scope": "Isolated trial from accepted routed.odb; adds real ANTENNA_X1 cells to clk_i/rvalid_i and clears/reroutes those signal nets; never overwrites baseline",
              "inserted_diodes": {"clk_i": 24, "rvalid_i": 2}, "commands": [], "artifacts": {}}
    try:
        started = now()
        with log.open("w", encoding="utf-8") as output:
            result = subprocess.run([str(binary), "-exit", str(script)], cwd=ROOT,
                                    env=tool_env(), stdout=output, stderr=subprocess.STDOUT,
                                    timeout=3600)
        record["commands"].append({"argv": [str(binary), "-exit", str(script)],
                                   "started_utc": started, "finished_utc": now(),
                                   "returncode": result.returncode,
                                   "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
        text = log.read_text(encoding="utf-8", errors="replace")
        if result.returncode != 0:
            raise RuntimeError(text[-6000:])
        match = re.search(r"ANTENNA_INSTANCE_COUNT (\d+)", text)
        record["antenna_instance_count"] = int(match[1]) if match else None
        router_counts = [int(value) for value in re.findall(r"Number of violations\s*=\s*(\d+)", text)]
        record["router_violation_count"] = router_counts[-1] if router_counts else None
        if record["router_violation_count"] is None:
            raise RuntimeError("No final detailed-router violation count found")
        record["status"] = "PASS_TRIAL_ONLY" if record["router_violation_count"] == 0 else "ROUTE_VIOLATIONS_TRIAL"
        for path in [Path(__file__), script, log, route_drc, route_maze, trial_db, trial_def, guide]:
            if path.exists():
                record["artifacts"][path.relative_to(ROOT).as_posix()] = sha(path)
    except Exception as exc:
        record["status"] = "FAIL_TRIAL"
        record["error"] = str(exc)
    finally:
        record["finished_utc"] = now()
        save(record_path, record)
    print(json.dumps(record, indent=2), flush=True)
    return 0 if record["status"] == "PASS_TRIAL_ONLY" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", choices=("incremental", "connected"), default="incremental")
    args = parser.parse_args()
    raise SystemExit(main(args.name))
