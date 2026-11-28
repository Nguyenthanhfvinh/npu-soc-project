"""Repeatable report recovery, preserving each failed post-route record by hash."""
import json
from pathlib import Path
import re
import shutil
from common import ROOT, REPORTS, artifact, execute, inputs, require, sha
from seal_physical import run as report


def main():
    source = REPORTS / "physical.json"
    prior = json.loads(source.read_text())
    require(prior["status"] == "FAIL" and "STA-0563" in prior.get("error", "")
            and "-group_path_count" in prior["error"], "Not the diagnosed report-only failure")
    require(prior["inputs"] == inputs("physical"), "Physical sources changed")
    require(prior["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Synthesis ancestry changed")
    for row in prior["commands"]:
        require(sha(ROOT / row["log"]) == row["sha256"], "Original command/log changed")
    text = (ROOT / prior["commands"][-1]["log"]).read_text()
    counts = re.findall(r"Number of violations\s*=\s*(\d+)", text)
    require(counts and int(counts[-1]) == 0 and "Complete detail routing." in text,
            "No actually completed clean route")
    require((REPORTS / "route_drc.rpt").read_text() == "", "Nonempty router DRC report")
    archive = REPORTS / "initial_attempts" / (sha(source) + ".json")
    archive.parent.mkdir(exist_ok=True)
    if archive.exists():
        require(sha(archive) == sha(source), "Archive mismatch")
    else:
        shutil.copyfile(source, archive)
    driver_digest = sha(__file__)

    def run(record):
        report(record, archive)
        require(sha(__file__) == driver_digest, "Report continuation driver changed during run")
        artifact(record, Path(__file__))

    execute("physical", run)


if __name__ == "__main__":
    main()
