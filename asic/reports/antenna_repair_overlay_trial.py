"""Isolated antenna repair trial with GDS-derived Nangate metadata overlay.

This never modifies the accepted baseline ODB/DEF/GDS or platform LEFs.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, ROOT, BUILD, REPORTS, LIB, now, save, sha
from physical import tool_env


def main():
    source = BUILD / "placed_cts.odb"
    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    macro_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"
    tech_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef"
    cell_gds = HERE / "toolchain/layout_assets/platforms/nangate45/gds/NangateOpenCellLibrary.gds"
    trial_db = BUILD / "antenna_overlay_routed.odb"
    trial_def = BUILD / "antenna_overlay_routed.def"
    guide = BUILD / "antenna_overlay_routed.guide"
    before = REPORTS / "antenna_overlay_before.rpt"
    after_global = REPORTS / "antenna_overlay_after_global.rpt"
    after_detailed = REPORTS / "antenna_overlay_after_detailed.rpt"
    drt_drc = REPORTS / "antenna_overlay_route_drc.rpt"
    script = BUILD / "antenna_repair_overlay_trial.tcl"
    log = REPORTS / "antenna_repair_overlay_trial.log"
    inputs = {
        "placed_cts_odb": sha(source),
        "synthesis_record": sha(REPORTS / "synthesis.json"),
        "tech_lef": sha(tech_lef),
        "macro_lef": sha(macro_lef),
        "antenna_cell_gds": sha(cell_gds),
        "setrc_tcl": sha(HERE / "platform/nangate45/setRC.tcl"),
        "sdc": sha(HERE / "constraints/npu_asic.sdc"),
        "openroad": sha(binary),
        "driver": sha(Path(__file__)),
    }
    lines = [
        "set_thread_count 2", f"read_liberty {LIB}", f"read_db {source}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"source {HERE / 'platform/nangate45/setRC.tcl'}",
        "set empty [[ord::get_db_block] findNet zero_]",
        'if {$empty != "NULL"} {if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0} {error "Refusing to remove connected/nonempty zero_"}; odb::dbNet_destroy $empty}',
        "set db [ord::get_db]", "set tech [ord::get_db_tech]",
        "foreach layer_name {metal1 metal2 metal3 metal4 metal5 metal6 metal7 metal8 metal9 metal10} {",
        "  set layer [$tech findLayer $layer_name]",
        '  if {$layer == "NULL"} {error "Missing layer $layer_name"}',
        "  set antenna_rule [$layer createDefaultAntennaRule]",
        "  $antenna_rule setAreaFactor 300.0",
        "  $antenna_rule setDiffPAR 300.0",
        "}",
        "set diode_master [$db findMaster ANTENNA_X1]",
        'if {$diode_master == "NULL"} {error "ANTENNA_X1 master missing"}',
        "set diode_pin [$diode_master findMTerm A]",
        "$diode_pin addDiffAreaEntry 0.0081",
        "foreach {cell_name gate_area} {CLKBUF_X3 0.04125 CLKBUF_X1 0.0205} {",
        "  set master [$db findMaster $cell_name]",
        '  if {$master == "NULL"} {error "Missing gate master $cell_name"}',
        "  set pin [$master findMTerm A]",
        "  set model [$pin createDefaultAntennaModel]",
        "  $model addGateAreaEntry $gate_area",
        "}",
        "set_routing_layers -signal metal2-metal10 -clock metal4-metal10",
        f"global_route -guide_file {guide} -verbose",
        f"check_antennas -verbose -report_file {before}",
        "repair_antennas ANTENNA_X1 -iterations 5",
        "detailed_placement",
        "add_global_connection -net VDD -inst_pattern .* -pin_pattern VDD -power",
        "add_global_connection -net VSS -inst_pattern .* -pin_pattern VSS -ground",
        "global_connect",
        f"global_route -guide_file {guide} -verbose",
        f"check_antennas -verbose -report_file {after_global}",
        f"detailed_route -output_drc {drt_drc} -output_maze {REPORTS / 'antenna_overlay_route_maze.log'} -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30",
        f"check_antennas -verbose -report_file {after_detailed}",
        "filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}",
        "check_placement -verbose",
        "set antenna_count 0",
        'foreach inst [[ord::get_db_block] getInsts] {if {[[$inst getMaster] getName] eq "ANTENNA_X1"} {incr antenna_count}}',
        'puts "ANTENNA_INSTANCE_COUNT $antenna_count"',
        "report_design_area",
        f"write_db {trial_db}", f"write_def {trial_def}", "exit", "",
    ]
    script.write_text("\n".join(lines), encoding="utf-8")
    record = {"status": "RUNNING", "started_utc": now(), "inputs": inputs,
              "scope": "Isolated trial from placed_cts.odb; GDS-derived pin/diode areas and 300:1 educational deck threshold; does not replace baseline",
              "metadata_overlay": {"layer_area_ratio": 300.0, "layer_diff_partial_area_ratio": 300.0,
                                   "CLKBUF_X3/A_gate_area_um2": 0.04125,
                                   "CLKBUF_X1/A_gate_area_um2": 0.0205,
                                   "ANTENNA_X1/A_diffusion_area_um2": 0.0081},
              "commands": [], "artifacts": {}}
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
            raise RuntimeError(text[-8000:])
        match = re.search(r"ANTENNA_INSTANCE_COUNT (\d+)", text)
        record["antenna_instance_count"] = int(match[1]) if match else None
        record["status"] = "PASS_TRIAL_ONLY"
        for path in [Path(__file__), script, log, before, after_global, after_detailed,
                     drt_drc, trial_db, trial_def, guide]:
            if path.exists():
                record["artifacts"][path.relative_to(ROOT).as_posix()] = sha(path)
    except Exception as exc:
        record["status"] = "FAIL_TRIAL"
        record["error"] = str(exc)
    finally:
        record["finished_utc"] = now()
        save(REPORTS / "antenna_repair_overlay_trial.json", record)
    print(json.dumps(record, indent=2), flush=True)
    return 0 if record["status"] == "PASS_TRIAL_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
