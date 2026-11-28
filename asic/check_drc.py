"""Run the pinned educational FreePDK45 DRC deck and count actual markers."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from common import HERE, ROOT, BUILD, REPORTS, artifact, command, now, require, save, sha
from streamout import layout_environment, main as check_stream


def _text(value):
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return value or ""


def main(check_only=False, timeout_seconds=14400):
    check_stream(check_only=True)
    # The pinned hierarchical runset exceeded its 2-hour budget while merging
    # deep regions. This derivative changes only evaluation mode: flat full-chip
    # geometry, with all FreePDK45 rule groups and thresholds preserved.
    deck = HERE / "toolchain/layout_assets/platforms/nangate45/drc/FreePDK45_flat.lydrc"
    paths = [Path(__file__), HERE / "streamout.py", REPORTS / "streamout.json",
             BUILD / "npu_asic_top.gds", deck]
    fingerprints = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    record_path = REPORTS / "drc.json"
    if check_only:
        record = json.loads(record_path.read_text())
        require(record["status"] in ("PASS", "DRC_VIOLATIONS") and record["inputs"] == fingerprints, "DRC evidence stale/incomplete")
        for path, digest in record["artifacts"].items():
            require(sha(ROOT / path) == digest, "DRC report changed")
        for row in record["commands"]:
            require(row["returncode"] == 0 and sha(ROOT / row["log"]) == row["sha256"], "DRC command changed")
        print("DRC evidence integrity verified: " + record["status"])
        return record
    record = {"status": "RUNNING", "started_utc": now(), "inputs": fingerprints,
              "commands": [], "artifacts": {}, "physical_signoff": False}
    try:
        runtime = HERE / "toolchain/layout_native/root"
        env = layout_environment()
        report = REPORTS / "npu_asic_drc_flat.lyrdb"
        binary = runtime / "usr/lib/klayout/klayout"
        args = [binary, "-b", "-rd", "in_gds=" + str(BUILD / "npu_asic_top.gds"),
                "-rd", "report_file=" + str(report), "-r", deck]
        record["execution_mode"] = "flat full-chip geometry; rule body copied from pinned FreePDK45 deck"
        record["timeout_seconds"] = timeout_seconds
        try:
            command(record, args, "drc", env=env, timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            log = REPORTS / "drc.log"
            log.write_text(json.dumps(list(map(str, args))) + "\n" + _text(exc.stdout) +
                           "\nSTDERR:\n" + _text(exc.stderr) +
                           f"\nTIMEOUT after {timeout_seconds} seconds\n")
            record["commands"].append({
                "argv": list(map(str, args)), "started_utc": record["started_utc"],
                "finished_utc": now(), "returncode": None,
                "timed_out_after_seconds": timeout_seconds,
                "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
            raise
        categories = Counter()
        for event, element in ET.iterparse(report, events=("end",)):
            if element.tag == "item":
                categories[element.findtext("category", "UNKNOWN")] += 1
                element.clear()
        record["marker_count"] = sum(categories.values())
        record["markers_by_category"] = dict(categories)
        record["scope"] = ("FreePDK45 educational DRC rules in flat full-chip evaluation; configured "
                           "FEOL/BEOL/grid/antenna groups; not foundry-approved sign-off")
        artifact(record, report)
        require(fingerprints == {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}, "DRC inputs changed")
        record["status"] = "PASS" if record["marker_count"] == 0 else "DRC_VIOLATIONS"
    except Exception as exc:
        record["status"] = "FAIL"
        record["error"] = str(exc)
        raise
    finally:
        record["finished_utc"] = now()
        save(record_path, record)
    print(record["status"], record.get("marker_count"))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--timeout-seconds", type=int, default=14400)
    args = parser.parse_args()
    record = main(args.check, args.timeout_seconds)
    raise SystemExit(0 if record["status"] == "PASS" else 1)
