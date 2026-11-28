"""Repeatable continuation for the diagnosed empty-zero-net router limitation."""
import json
from pathlib import Path
import shutil
from common import ROOT, BUILD, REPORTS, artifact, execute, inputs, require, sha
from finish_route import run as finish


def main():
    source = REPORTS / "physical.json"
    prior = json.loads(source.read_text())
    require(prior["status"] == "FAIL" and "DRT-0305" in prior.get("error", ""), "Not the diagnosed empty-net failure")
    require(prior["inputs"] == inputs("physical"), "Initial physical sources changed")
    require(prior["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Synthesis ancestry changed")
    for row in prior["commands"]:
        require(sha(ROOT / row["log"]) == row["sha256"], "Initial execution log changed")
    archive = REPORTS / "initial_attempts" / (sha(source) + ".json")
    archive.parent.mkdir(exist_ok=True)
    if archive.exists():
        require(sha(archive) == sha(source), "Archive mismatch")
    else:
        shutil.copyfile(source, archive)
    checkpoint_digest = sha(BUILD / "placed_cts.odb")
    driver_digest = sha(__file__)

    def run(record):
        record["source_checkpoint_sha256"] = checkpoint_digest
        finish(record, archive)
        require(sha(BUILD / "placed_cts.odb") == checkpoint_digest and sha(__file__) == driver_digest,
                "Continuation input changed during execution")
        artifact(record, Path(__file__))

    execute("physical", run)


if __name__ == "__main__":
    main()
