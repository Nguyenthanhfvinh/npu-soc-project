"""Run and verify the eight real-HP0 READY-drop controls."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import subprocess

from qualification_evidence import (Revision, clear_ledger, row_inputs, save_ledger,
                                    verified_ledger, verify_transcript)
from run_qualification import ROOT, runner, verify_matrix

JOB = "env_min_2x8_n8_relu"
DIAGNOSTICS = {"B": "P_B_READY_ON_VALID", "R": "P_R_READY_ON_VALID"}
BANKS = ("single", "pingpong")
SIMS = ("questa", "verilator")


def key(row):
    return row["bank"], row["sim"], row["channel"]


def classify(log, row):
    if row["native_exit"] != 0 or len(row["markers"]) != 1 or not row["validation_clean"]:
        return False
    stats = {match[1]: (int(match[2]), int(match[3]))
             for line in log.splitlines() if (match := runner.SVA_LINE_RE.fullmatch(line.strip()))}
    if len(stats) != 79:
        return False
    if row["channel"] == "clean":
        return (row["markers"][0].startswith("C3_RESULT PASS ") and
                all(stats[name][0] > 0 and stats[name][1] == 0 for name in DIAGNOSTICS.values()))
    expected = DIAGNOSTICS[row["channel"]]
    return (row["markers"][0].startswith("C3_RESULT FAIL ") and
            f"SVA_FAIL {expected}" in log and stats[expected][0] > 0 and stats[expected][1] > 0)


def verify_ready(base, revision):
    path = base / "ready.jsonl"
    smoke = json.loads((base / "replay/smoke/manifest.json").read_text(encoding="utf-8"))
    keys = {(bank, sim, channel) for bank in BANKS for sim in SIMS
            for channel in ("clean", *DIAGNOSTICS)}
    rows = verified_ledger(path, revision, keys, key, {"smoke": smoke})
    for row in rows:
        log = (base / row["log"]).read_text(encoding="utf-8")
        verify_transcript(log, row, f"replay/{row['bank']}/{row['sim']}/ready_{row['channel'].lower()}.log")
        if not classify(log, row):
            raise ValueError(f"missing expected READY control signature for {key(row)}")
    return rows


def ram(uses_kib=2621440):
    for _ in range(90):
        free = subprocess.check_output(["powershell", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"], text=True)
        if int(free.strip()) >= uses_kib:
            return
        time.sleep(10)
    raise RuntimeError("NOT_RUN_RAM")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    base = args.build.resolve()
    if ROOT / "obj_dir" not in base.parents:
        parser.error("build must be in the repository's ignored obj_dir")
    path = base / "ready.jsonl"
    if not args.verify:
        clear_ledger(path)
    revision = Revision.capture(ROOT)
    verify_matrix(base, revision)
    if args.verify:
        print(f"Verified {len(verify_ready(base, revision))} READY tickets")
        return 0
    temp = base / "temp"
    os.environ.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
        WSLENV=os.environ.get("WSLENV", "").strip(":") + ":TMPDIR/p")
    smoke = json.loads((base / "replay/smoke/manifest.json").read_text(encoding="utf-8"))
    rows = []
    for bank in BANKS:
        for sim in SIMS:
            dest = base / "replay" / bank / sim
            for channel in ("clean", *DIAGNOSTICS):
                ram()
                flags = ["+CHECK_BIND", f"+ONLY_JOB={JOB}"]
                if channel != "clean":
                    flags.append(f"+DROP_HP_{channel}READY")
                run = runner.run_one(sim, "smoke", 1, 0, flags, dest, 90, expected_jobs=1)
                log = (dest / run["log"]).replace(dest / f"ready_{channel.lower()}.log")
                row = dict(run, bank=bank, sim=sim, channel=channel, campaign="smoke")
                row.update(row_inputs(revision, base, smoke, log))
                print(key(row), row["native_exit"], row["markers"], flush=True)
                if not classify(log.read_text(encoding="utf-8"), row):
                    return 1
                rows.append(row)
    revision.match_current(ROOT)
    save_ledger(path, rows)
    verify_ready(base, revision)
    return 0


if __name__ == "__main__":
    sys.exit(main())
