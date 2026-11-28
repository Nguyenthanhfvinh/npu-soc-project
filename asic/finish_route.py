"""Continue the actual post-CTS checkpoint after diagnosing an empty ground net.

Only an unconnected zero_ database net is removed; no connected power, signal,
cell or logic is changed. The failed initial execution remains pinned evidence.
"""
import json
from pathlib import Path
import shutil
import subprocess
from common import HERE, ROOT, BUILD, REPORTS, LIB, artifact, check, execute, inputs, now, require, sha
from physical import tool_env


def prepare():
    prior = json.loads((REPORTS / "physical.json").read_text())
    require(prior["status"] == "FAIL" and "DRT-0305" in prior.get("error", ""), "Expected diagnosed initial route failure")
    require(prior["inputs"] == inputs("physical"), "Initial physical sources stale")
    require(prior["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Wrong synthesis ancestry")
    for row in prior["commands"]:
        require(sha(ROOT / row["log"]) == row["sha256"], "Initial command log changed")
    target = REPORTS / "physical_initial_attempt.json"
    if target.exists():
        require(sha(target) == sha(REPORTS / "physical.json"), "Existing initial attempt differs")
    else:
        shutil.copyfile(REPORTS / "physical.json", target)
    return target


def run(record, initial):
    check("synthesis")
    record["synthesis_record_sha256"] = sha(REPORTS / "synthesis.json")
    record["initial_execution_sha256"] = sha(initial)
    record["continuation"] = "Same placed_cts.odb from failed initial run; remove only empty zero_ net, then route"
    source = BUILD / "placed_cts.odb"
    script = BUILD / "finish_route.tcl"
    metrics = REPORTS / "physical_metrics.json"
    script.write_text("\n".join([
        "set_thread_count 2", f"read_liberty {LIB}", f"read_db {source}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"source {HERE / 'platform/nangate45/setRC.tcl'}",
        "set empty [[ord::get_db_block] findNet zero_]",
        'if {$empty == "NULL"} {error "Expected zero_ diagnosis missing"}',
        'if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0} {error "Refusing to remove connected/nonempty zero_"}',
        'puts "REMOVING_ONLY_EMPTY_GROUND_NET zero_"',
        "odb::dbNet_destroy $empty",
        "set_routing_layers -signal metal2-metal10 -clock metal4-metal10",
        f"global_route -guide_file {BUILD / 'route.guide'} -verbose",
        "estimate_parasitics -global_routing",
        f"detailed_route -output_drc {REPORTS / 'route_drc.rpt'} -output_maze {REPORTS / 'route_maze.log'} -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30",
        "filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}",
        f"write_db {BUILD / 'routed.odb'}", f"write_def {BUILD / 'routed.def'}",
        "report_checks -path_delay max -group_path_count 10 -format full_clock_expanded",
        "report_checks -path_delay min -group_path_count 10 -format full_clock_expanded",
        "report_check_types -max_slew -max_capacitance -max_fanout -violators", "check_setup -verbose",
        "report_design_area", "report_power",
        f"write_verilog {BUILD / 'npu_asic_physical.v'}", f"write_sdc {BUILD / 'npu_asic_physical.sdc'}",
        f"set fp [open {metrics} w]",
        'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
        "close $fp", "exit", ""]))
    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    log = REPORTS / "physical_finish.log"
    started = now()
    with log.open("w") as output:
        result = subprocess.run([str(binary), "-exit", str(script)], cwd=ROOT, env=tool_env(),
                                stdout=output, stderr=subprocess.STDOUT, timeout=14400)
    record["commands"].append({"argv": [str(binary), "-exit", str(script)], "started_utc": started,
                               "finished_utc": now(), "returncode": result.returncode,
                               "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
    require(result.returncode == 0, "Route continuation failed: " + log.read_text()[-3000:])
    record["metrics"] = json.loads(metrics.read_text())
    record["timing_met"] = record["metrics"]["setup_wns_ns"] >= 0 and record["metrics"]["hold_wns_ns"] >= 0
    record["scope"] = "Detailed route from actual placed/CTS checkpoint; typical corner, global-route estimated RC, steady-state functional reset; not sign-off"
    for path in [initial, REPORTS / "physical.log", BUILD / "physical.tcl", Path(__file__), source,
                 BUILD / "placed_cts.def", script, metrics, BUILD / "routed.odb", BUILD / "routed.def",
                 BUILD / "route.guide", REPORTS / "route_drc.rpt", BUILD / "npu_asic_physical.v", BUILD / "npu_asic_physical.sdc"]:
        artifact(record, path)
    record["openroad_binary_sha256"] = sha(binary)
    print(json.dumps(record["metrics"]), flush=True)


if __name__ == "__main__":
    initial = prepare()
    execute("physical", lambda record: run(record, initial))
