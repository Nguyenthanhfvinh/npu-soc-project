"""Isolated trial of OpenROAD's Nangate45 antenna-diode repair."""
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
    inputs = {
        "placed_cts_odb": sha(source),
        "synthesis_record": sha(REPORTS / "synthesis.json"),
        "nangate_tech_lef": sha(HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef"),
        "nangate_macro_lef": sha(HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"),
        "setrc_tcl": sha(HERE / "platform/nangate45/setRC.tcl"),
        "sdc": sha(HERE / "constraints/npu_asic.sdc"),
        "openroad": sha(binary),
        "driver": sha(Path(__file__)),
    }
    trial_db = BUILD / "antenna_repaired_trial.odb"
    trial_def = BUILD / "antenna_repaired_trial.def"
    guide = BUILD / "antenna_repaired_trial.guide"
    before = REPORTS / "antenna_before_repair.rpt"
    after = REPORTS / "antenna_after_repair.rpt"
    metrics = REPORTS / "antenna_repair_trial_metrics.json"
    script = BUILD / "antenna_repair_trial.tcl"
    script.write_text("\n".join([
        "set_thread_count 2", f"read_liberty {LIB}", f"read_db {source}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"source {HERE / 'platform/nangate45/setRC.tcl'}",
        "set empty [[ord::get_db_block] findNet zero_]",
        'if {$empty != "NULL"} {if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0} {error "Refusing to remove connected/nonempty zero_"}; odb::dbNet_destroy $empty}',
        "set_routing_layers -signal metal2-metal10 -clock metal4-metal10",
        f"global_route -guide_file {guide} -verbose",
        f"check_antennas -verbose -report_file {before}",
        "repair_antennas ANTENNA_X1 -iterations 5",
        "detailed_placement",
        f"global_route -guide_file {guide} -verbose",
        f"check_antennas -verbose -report_file {after}",
        "set antenna_count 0",
        "foreach inst [[ord::get_db_block] getInsts] {set master_name [[$inst getMaster] getName]; if {$master_name eq \"ANTENNA_X1\"} {incr antenna_count}}",
        'puts "ANTENNA_INSTANCE_COUNT $antenna_count"',
        "report_design_area",
        f"write_db {trial_db}", f"write_def {trial_def}",
        f"set fp [open {metrics} w]", 'puts $fp "{\\"antenna_instances\\": $antenna_count}"', "close $fp",
        "exit", ""]))
    log = REPORTS / "antenna_repair_trial.log"
    record = {"status": "RUNNING", "started_utc": now(), "inputs": inputs,
              "scope": "Isolated global-route antenna repair experiment from placed_cts.odb; does not replace routed baseline",
              "repair_cell": "ANTENNA_X1", "commands": [], "artifacts": {}}
    try:
        started = now()
        with log.open("w") as output:
            result = subprocess.run([str(binary), "-exit", str(script)], cwd=ROOT,
                                    env=tool_env(), stdout=output, stderr=subprocess.STDOUT,
                                    timeout=1800)
        record["commands"].append({"argv": [str(binary), "-exit", str(script)],
                                   "started_utc": started, "finished_utc": now(),
                                   "returncode": result.returncode,
                                   "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
        if result.returncode != 0:
            raise RuntimeError(log.read_text(errors="replace")[-5000:])
        text = log.read_text(errors="replace")
        match = re.search(r"ANTENNA_INSTANCE_COUNT (\d+)", text)
        record["antenna_instance_count"] = int(match[1]) if match else None
        record["metrics"] = json.loads(metrics.read_text())
        record["status"] = "PASS"
        for path in [Path(__file__), script, log, before, after, metrics, trial_db, trial_def, guide]:
            if path.exists():
                record["artifacts"][path.relative_to(ROOT).as_posix()] = sha(path)
        if inputs != {key: sha(source_path) for key, source_path in {
            "placed_cts_odb": source,
            "synthesis_record": REPORTS / "synthesis.json",
            "nangate_tech_lef": HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef",
            "nangate_macro_lef": HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef",
            "setrc_tcl": HERE / "platform/nangate45/setRC.tcl",
            "sdc": HERE / "constraints/npu_asic.sdc",
            "openroad": binary,
            "driver": Path(__file__),
        }.items()}:
            raise RuntimeError("Antenna repair inputs changed during trial")
    except Exception as exc:
        record["status"] = "FAIL"
        record["error"] = str(exc)
    finally:
        record["finished_utc"] = now()
        save(REPORTS / "antenna_repair_trial.json", record)
    print(json.dumps(record, indent=2), flush=True)
    return 0 if record["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
