"""Finish reporting an actually completed route without rerunning physical design.

Only accepts the observed STA-0563 reporting error AFTER complete detail route,
zero final router violations and saved routed ODB/DEF. Original failed command
and return code are preserved, never relabeled as a successful execution.
"""
import json
from pathlib import Path
import re
import shutil
from common import HERE, ROOT, BUILD, REPORTS, LIB, artifact, command, execute, inputs, require, sha
from physical import tool_env


def prepare():
    source = REPORTS / "physical.json"
    prior = json.loads(source.read_text())
    require(prior["status"] == "FAIL" and "STA-0563" in prior.get("error", "")
            and "-group_path_count" in prior["error"], "Not the diagnosed post-route report failure")
    require(prior["inputs"] == inputs("physical"), "Original physical source hashes changed")
    require(prior["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Synthesis ancestry mismatch")
    for row in prior["commands"]:
        require(sha(ROOT / row["log"]) == row["sha256"], "Original command/log changed")
    text = (ROOT / prior["commands"][-1]["log"]).read_text()
    counts = re.findall(r"Number of violations\s*=\s*(\d+)", text)
    require(counts and int(counts[-1]) == 0 and "Complete detail routing." in text,
            "No completed clean detail route in actual log")
    require((REPORTS / "route_drc.rpt").read_text() == "", "Nonempty router DRC report")
    for path in [BUILD / "routed.odb", BUILD / "routed.def"]:
        require(path.is_file() and path.stat().st_size > 1000000, "Missing routed checkpoint")
    archive = REPORTS / "route_complete_report_failed.json"
    if archive.exists():
        require(sha(archive) == sha(source), "Existing archived route record differs")
    else:
        shutil.copyfile(source, archive)
    return archive


def run(record, prior):
    record["synthesis_record_sha256"] = sha(REPORTS / "synthesis.json")
    record["completed_route_execution_sha256"] = sha(prior)
    record["route_command_status"] = "FAILED_ON_REPORT_KEYWORD_AFTER_COMPLETED_CLEAN_ROUTE"
    record["router_violation_count"] = 0
    record["source_checkpoint_sha256"] = sha(BUILD / "routed.odb")
    driver_digest = sha(__file__)
    script = BUILD / "seal_physical.tcl"
    metrics = REPORTS / "physical_metrics.json"
    script.write_text("\n".join([
        "set_thread_count 2", f"read_liberty {LIB}", f"read_db {BUILD / 'routed.odb'}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"source {HERE / 'platform/nangate45/setRC.tcl'}", "estimate_parasitics -placement",
        "report_checks -path_delay max -group_count 10 -format full_clock_expanded",
        "report_checks -path_delay min -group_count 10 -format full_clock_expanded",
        "report_check_types -max_slew -max_capacitance -max_fanout -violators", "check_setup -verbose",
        "report_design_area", "report_power",
        f"write_verilog {BUILD / 'npu_asic_physical.v'}", f"write_sdc {BUILD / 'npu_asic_physical.sdc'}",
        f"set fp [open {metrics} w]",
        'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
        "close $fp", "exit", ""]))
    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    command(record, [binary, "-exit", script], "physical_seal", env=tool_env(), timeout=1200)
    record["metrics"] = json.loads(metrics.read_text())
    record["timing_met"] = record["metrics"]["setup_wns_ns"] >= 0 and record["metrics"]["hold_wns_ns"] >= 0
    record["scope"] = "Actual completed detail route with zero router violations; successful reporting from its routed ODB using placement-estimated RC; extracted STA is a separate gate; no sign-off"
    require(sha(BUILD / "routed.odb") == record["source_checkpoint_sha256"] and sha(__file__) == driver_digest,
            "Checkpoint or reporting driver changed during analysis")
    for path in [prior, REPORTS / "physical_initial_attempt.json", REPORTS / "physical.log",
                 REPORTS / "physical_finish.log", BUILD / "physical.tcl", BUILD / "finish_route.tcl",
                 HERE / "finish_route.py", Path(__file__), BUILD / "placed_cts.odb", BUILD / "placed_cts.def",
                 script, metrics, BUILD / "routed.odb", BUILD / "routed.def", BUILD / "route.guide",
                 REPORTS / "route_drc.rpt", BUILD / "npu_asic_physical.v", BUILD / "npu_asic_physical.sdc"]:
        artifact(record, path)
    record["openroad_binary_sha256"] = sha(binary)
    print(json.dumps(record["metrics"]), flush=True)


if __name__ == "__main__":
    prior = prepare()
    execute("physical", lambda record: run(record, prior))
