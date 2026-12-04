"""Reverify R4 audit and addendum evidence without changing revisions or running HDL."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

import mutate
from mutation_cases import ADDITIONS, CASES, apply
from qualification_evidence import historical_revision, row_inputs, sha256, verify_transcript
from ready_controls import verify_ready
from run_qualification import ROOT, runner, verify_matrix

WATCHDOG_CASES = ("M05_state", "M21_busy_launch", "M15_gap_release")
BANKS = ("pingpong", "single")
RECOVERY_CASE = "M05_recovery_retention"
RECOVERY_CLEAR = {
    "CHK_REC_ADD_PENDING_CLEAR", "CHK_REC_ADD_LIVE_CLEAR", "CHK_REC_ADD_FSM_CLEAR",
}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def exact_keys(rows, get_key, expected):
    keys = [get_key(row) for row in rows]
    if len(keys) != len(set(keys)) or set(keys) != expected:
        raise ValueError("incomplete, duplicate or unexpected addendum tickets")


def check_log(base, row, expected):
    if row["log"] != expected:
        raise ValueError(f"wrong log for addendum ticket: {row['log']}")
    log = (base / expected).resolve()
    if not log.is_relative_to(base) or sha256(log) != row["log_sha256"]:
        raise ValueError(f"changed or foreign addendum log: {expected}")
    return log


def watchdog_verdict(row, text, smoke):
    marks = row["markers"]
    marker = runner.COUNTERS_RE.fullmatch(marks[0]) if len(marks) == 1 else None
    if row["polarity"] == "clean":
        ok = (marker and marks[0].startswith("C3_RESULT PASS ") and row["native_exit"] == 0
              and tuple(map(int, marker.groups())) ==
                  (smoke["jobs"], 0, 0, 0, 0, smoke["required_bins"], smoke["required_bins"], 1, 0)
              and not re.search(r"\bDUT_ASSERT\b|\bSVA_FAIL\b", text))
        return ("PASS" if ok else "CONTROL_FAIL"), []
    verdict, names = mutate.classify(text, row, CASES[row["id"]][1])
    if verdict == "KILLED":
        if (not marker or int(marker[1]) != smoke["jobs"] or
                not any(map(int, marker.groups()[1:4])) or marker.groups()[-2:] != ("1", "0")):
            verdict = "UNRESOLVED"
    return verdict, names


def verify_watchdog(base, historical, smoke, softened):
    rows = read_jsonl(base / "watchdog.jsonl")
    exact_keys(rows, lambda r: (r["id"], r["polarity"]),
               {(v, p) for v in WATCHDOG_CASES for p in ("clean", "mutant")})
    for index, row in enumerate(rows):
        variant, polarity = row["id"], row["polarity"]
        if polarity == "mutant":
            if (index == 0 or rows[index - 1]["id"] != variant or
                    rows[index - 1]["polarity"] != "clean" or
                    datetime.fromisoformat(rows[index - 1]["end_time"]) >
                    datetime.fromisoformat(row["start_time"])):
                raise ValueError(f"missing preceding clean replay: {variant}")
            if row["result"] == "SURVIVED":
                raise ValueError(f"smoke-only watchdog replay cannot earn survival: {variant}")
        expected = f"watchdog-logs/{variant}/{polarity}/smoke.log"
        log = check_log(base, row, expected)
        text = log.read_text(encoding="utf-8")
        verify_transcript(text, row, expected)
        changed = softened if polarity == "clean" else apply(softened, variant)
        bindings = row_inputs(historical, base, smoke, log)
        if (any(row[k] != v for k, v in bindings.items()) or
                (row["sim"], row["bank"], row["watchdog_s"], row["seed"], row["bp"]) !=
                ("verilator", "pingpong", 600, 1, 0) or
                row["mutant_sha256"] != mutate.fingerprint(changed)):
            raise ValueError(f"watchdog provenance mismatch: {variant} {polarity}")
        actual, named = watchdog_verdict(row, text, smoke)
        if row["result"] != actual or row["named"] != named:
            raise ValueError(f"marker, status and diagnostics disagree for {variant} {polarity}")
        if polarity == "clean" and actual != "PASS":
            raise ValueError(f"invalid watchdog clean control for {variant}")
    return rows


def verify_recovery(base, test, historical, raw):
    rows = read_jsonl(base / "recovery.jsonl")
    exact_keys(rows, lambda r: (r["kind"], r["engine"], r["bank"]),
               {(kind, engine, bank) for kind in ("pinned", RECOVERY_CASE)
                for engine in mutate.SIMS for bank in BANKS})
    normalized = test.read_bytes().replace(b"\r\n", b"\n")
    allowed_hashes = {hashlib.sha256(b).hexdigest() for b in
                      (normalized, normalized.replace(b"\n", b"\r\n"))}
    for row in rows:
        kind, engine, bank = row["kind"], row["engine"], row["bank"]
        path = f"recovery-logs/{kind}/{engine}/{bank}/run.log"
        log = check_log(base, row, path).read_text(encoding="utf-8")
        changed = raw if kind == "pinned" else apply(raw, RECOVERY_CASE)
        if (row["head"] != historical.head or row["source_sha256"] != historical.source_sha256 or
                row["test_sha256"] not in allowed_hashes or
                row["mutant_sha256"] != mutate.fingerprint(changed)):
            raise ValueError(f"recovery provenance mismatch: {path}")
        signals = {tag: re.findall(rf"(?m)^(?:# )?(C3_RECOVERY_{tag} .*)$", log)
                   for tag in ("PRE", "POST", "RESULT")}
        named = set(re.findall(r"C3_RECOVERY_ERROR (\w+)", log))
        clean = kind == "pinned"
        required_pre = ["C3_RECOVERY_PRE pending=1 live=1 fsm=2"]
        required_post = (["C3_RECOVERY_POST pending=0 live=0 fsm=0"] if clean else required_pre)
        if not clean:
            required_post = [line.replace("_PRE ", "_POST ") for line in required_post]
        result = "PASS" if clean else "FAIL"
        errors = "000" if clean else "111"
        required_marker = [f"C3_RECOVERY_RESULT {result} dirty=111 clear_errors={errors} "
                           "aw=1 w=4 b=1 recover=1"]
        if (row["native_exit"] != 0 or row["pre"] != required_pre or row["pre"] != signals["PRE"]
                or row["post"] != required_post or row["post"] != signals["POST"]
                or row["markers"] != required_marker or row["markers"] != signals["RESULT"]
                or row["result"] != ("PASS" if clean else "KILLED") or
                named != set(row["named"]) or named != (set() if clean else RECOVERY_CLEAR)):
            raise ValueError(f"recovery result disagrees with transcript: {path}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="original R4 evidence at bad7e44")
    parser.add_argument("supplements", type=Path, help="R4 audit supplements at c61df6a")
    parser.add_argument("addendum", type=Path, help="watchdog and recovery evidence")
    args = parser.parse_args()
    baseline, supplements, addendum = (p.resolve() for p in
                                        (args.baseline, args.supplements, args.addendum))
    original = historical_revision(ROOT, "bad7e44", True)
    audit = historical_revision(ROOT, "c61df6a", True)
    replay_revision = historical_revision(ROOT, "28a37e2", True)
    verify_matrix(baseline, original)
    verify_ready(baseline, original)
    manifests = {c: json.loads((baseline / "replay" / c / "manifest.json").read_text(encoding="utf-8"))
                 for c in mutate.CAMPAIGNS}
    supplements_rows = mutate.verify_mutations(supplements, audit, manifests, ADDITIONS)
    paths, softened = mutate.production_sources()
    unsoftened = {path.name: path.read_text(encoding="utf-8") for path in paths
                  if path.parent == ROOT / "fpga/zedboard/rtl"}
    watchdog = verify_watchdog(addendum, replay_revision, manifests["smoke"], softened)
    test = ROOT / "p3/09_pool_pack/dv/tests/pk_recovery_addendum.sv"
    recovery = verify_recovery(addendum, test, replay_revision, unsoftened)
    print(f"Verified {len(supplements_rows)} audit, {len(watchdog)} watchdog "
          f"and {len(recovery)} recovery tickets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
