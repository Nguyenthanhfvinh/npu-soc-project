"""Extract routed RC and report typical-corner timing, with source-bound evidence."""
import argparse
import json
from pathlib import Path
from common import HERE, ROOT, BUILD, REPORTS, LIB, artifact, check, command, now, require, save, sha
from physical import tool_env


def main(check_only=False):
    physical = check("physical")
    require("asic/build/routed.odb" in physical["artifacts"], "No accepted detailed-route ODB")
    paths = [Path(__file__), HERE / "common.py", HERE / "physical.py", REPORTS / "physical.json",
             BUILD / "routed.odb", BUILD / "npu_asic_physical.sdc", LIB,
             HERE / "platform/nangate45/rcx_patterns.rules"]
    fingerprints = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    record_path = REPORTS / "postroute_timing.json"
    if check_only:
        record = json.loads(record_path.read_text())
        require(record["status"] == "PASS" and record["inputs"] == fingerprints, "Postroute timing stale/non-PASS")
        for path, digest in record["artifacts"].items():
            require(sha(ROOT / path) == digest, "Postroute artifact changed: " + path)
        for row in record["commands"]:
            require(row["returncode"] == 0 and sha(ROOT / row["log"]) == row["sha256"], "Postroute command changed")
        print("Extracted postroute timing evidence PASS; multi-corner/reset sign-off OPEN")
        return record
    record = {"status": "RUNNING", "started_utc": now(), "inputs": fingerprints,
              "commands": [], "artifacts": {}, "physical_signoff": False}
    try:
        metrics = REPORTS / "postroute_metrics.json"
        spef = BUILD / "npu_asic_extracted.spef"
        script = BUILD / "postroute_timing.tcl"
        script.write_text("\n".join([
            "set_thread_count 2", f"read_liberty {LIB}", f"read_db {BUILD / 'routed.odb'}",
            f"read_sdc {BUILD / 'npu_asic_physical.sdc'}", "set_propagated_clock [all_clocks]",
            f"extract_parasitics -ext_model_file {HERE / 'platform/nangate45/rcx_patterns.rules'}",
            f"write_spef {spef}", f"read_spef {spef}",
            "report_checks -path_delay max -group_count 10 -format full_clock_expanded",
            "report_checks -path_delay min -group_count 10 -format full_clock_expanded",
            "report_check_types -max_slew -max_capacitance -max_fanout -violators",
            "check_setup -verbose", "report_design_area", "report_power",
            f"set fp [open {metrics} w]",
            'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
            "close $fp", "exit", ""]))
        binary = HERE / "toolchain/openroad/usr/bin/openroad"
        record["openroad_binary_sha256"] = sha(binary)
        command(record, [binary, "-exit", script], "postroute_timing", env=tool_env(), timeout=3600)
        record["metrics"] = json.loads(metrics.read_text())
        record["timing_met"] = record["metrics"]["setup_wns_ns"] >= 0 and record["metrics"]["hold_wns_ns"] >= 0
        record["scope"] = "Nangate45 typical; routed OpenRCX SPEF, propagated clock, 10 ns, steady-state functional reset mode; no multi-corner sign-off; power uses default activity"
        for path in [script, spef, metrics]:
            artifact(record, path)
        require(fingerprints == {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}, "Postroute inputs changed")
        record["status"] = "PASS"
    except Exception as exc:
        record["status"] = "FAIL"
        record["error"] = str(exc)
        raise
    finally:
        record["finished_utc"] = now()
        save(record_path, record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    main(args.check)
