"""Replay each architectural mutant after verified matrix and READY controls."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from mutation_cases import ADDITIONS, BASE_CASES, CASES, STRESS_ONLY, apply, soften
from qualification_evidence import (Revision, clear_ledger, historical_revision, row_inputs,
                                    save_ledger, verified_ledger, verify_transcript)
from ready_controls import verify_ready, ram
from run_qualification import ENDPOINT, JOB, ROOT, runner, verify_matrix

SIMS = ("questa", "verilator")
CAMPAIGNS = ("smoke", "full")
NAMED = re.compile(r"\b(?:SB_ERR|SB_COUNT|SVA_FAIL) (\w+)")

def key(row):
    return row["sim"], row["id"]

def classify(log, run, expected):
    marks = run["markers"]
    found = sorted(set(NAMED.findall(log)) & set(expected))
    if run["native_exit"] != 0 or len(marks) != 1:
        return "UNRESOLVED", found
    if marks[0].startswith("C3_RESULT FAIL ") and found:
        return "KILLED", found
    if run["verdict"] == "PASS":
        return "SURVIVED", []
    return "UNRESOLVED", found

def summarize(rows):
    scores = {}
    for sim in SIMS:
        counter = scores[sim] = {}
        for row in rows:
            if row["sim"] == sim and row["id"] not in STRESS_ONLY:
                for req in row["requirements"]:
                    counter.setdefault(req, Counter())[row["verdict"]] += 1
    return scores

def persist_build(base, files):
    scratch = base / "rtl"
    scratch.mkdir(parents=True, exist_ok=True)
    for campaign in CAMPAIGNS:
        path = base / campaign
        if not path.exists():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(path), str(files[campaign])],
                           capture_output=True, check=True)
    return scratch

def compile_one(sim, build, source_paths, log_dir):
    ram()
    if sim == "questa":
        result = runner.compile_questa(source_paths, [], build)
        (log_dir / "compile.log").write_bytes((build / "questa/vlog.log").read_bytes())
        return result
    command = ["wsl", "--cd", runner.wsl_path(build), "-e", "verilator", "--binary", "--timing",
               "--assert", "-j", "1", "-Wno-fatal", "-Wno-lint", "-Wno-style",
               "-MAKEFLAGS", "OBJCACHE=ccache OPT_FAST=-O0 OPT_SLOW=-O0",
               "--top-module", "pk_tb_top", "-Mdir", "verilator", "-o", "pk_tb",
               *[runner.wsl_path(p) for p in [*source_paths, *runner.TB]]]
    code, out = runner.sh(command, runner.DV)
    (log_dir / "compile.log").write_text(out, encoding="utf-8")
    return code == 0 and (build / "verilator/pk_tb").is_file()

def replay(sim, build, campaign, manifest, log_dir):
    ram()
    split = campaign == "full"
    flags = ["+REQUIRE_COV"] + (["+SEPARATE_MAX_ACTIONS"] if split else [])
    jobs = manifest["jobs"] - int(split)
    run = runner.run_one(sim, campaign, 1, 0, flags, build, 300, expected_jobs=jobs)
    run["verdict"] = runner.assess_run(run, "rtl", jobs, manifest["required_bins"] - int(split))
    log = (build / run["log"]).replace(log_dir / f"{campaign}.log")
    return run, log

def production_sources():
    filelist = ROOT / "p3/09_pool_pack/dv/adapter/production.f"
    sources = [ROOT / path for path in filelist.read_text(encoding="utf-8").splitlines()]
    rtl = {path.name: soften(path.read_text(encoding="utf-8")) for path in sources
           if path.parent == ROOT / "fpga/zedboard/rtl" or path.name == "npu_assertions.sv"}
    return sources, rtl


def fingerprint(sources):
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode("utf-8")).hexdigest()


def verify_survivor(row, log, full):
    """A clean smoke run alone cannot establish that a mutant survived."""
    expected_jobs = [(str(idx), record["name"], "PASS")
                     for idx, record in enumerate(full["records"]) if record["name"] != ENDPOINT]
    required_bins = full["required_bins"] - 1
    marker = runner.COUNTERS_RE.fullmatch(row["markers"][0]) if len(row["markers"]) == 1 else None
    if (row["campaign"] != "full" or row["native_exit"] != 0 or not marker or
            not row["markers"][0].startswith("C3_RESULT PASS ") or
            tuple(map(int, marker.groups())) !=
            (len(expected_jobs), 0, 0, 0, 0, required_bins, required_bins, row["seed"], row["bp"]) or
            JOB.findall(log) != expected_jobs or log.count(f"C3_ENDPOINT_SEPARATE {ENDPOINT}") != 1):
        raise ValueError(f"survivor lacks passing full shard: {key(row)}")


def verify_mutations(base, revision, manifests, cases=CASES, partial=False):
    expected = [(sim, kind) for sim in SIMS for kind in ("clean", *cases)]
    path = base / ("mutations-progress.jsonl" if partial else "mutations.jsonl")
    if partial:
        identities = [key(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()]
        if identities != expected[:len(identities)]:
            raise ValueError("resume evidence must be a contiguous ticket prefix")
        expected = identities
    rows = verified_ledger(path, revision, set(expected), key, manifests)
    _, rtl = production_sources()
    for row in rows:
        sim, kind = key(row)
        requirements, diagnostics, _ = cases.get(kind, ((), (), ()))
        source = rtl if kind == "clean" else apply(rtl, kind, cases)
        if row["requirements"] != list(requirements) or row["mutant_sha256"] != fingerprint(source):
            raise ValueError(f"mutation definition disagrees with ticket {key(row)}")
        compiled = row["result"] != "COMPILE_FAIL"
        log_name = f"{row['campaign']}.log" if compiled else "compile.log"
        expected_log = f"mutation-logs/{sim}/{kind}/{log_name}"
        if row["log"] != expected_log or row["compile_ok"] != compiled:
            raise ValueError(f"compile state or log path disagrees with ticket {key(row)}")
        if not compiled:
            if kind == "clean":
                raise ValueError(f"clean calibration failed to compile in {sim}")
            continue
        log = (base / row["log"]).read_text(encoding="utf-8")
        verify_transcript(log, row, expected_log)
        if kind == "clean":
            if (row["result"] != "PASS" or row["native_exit"] != 0 or len(row["markers"]) != 1
                    or not row["markers"][0].startswith("C3_RESULT PASS ") or "DUT_ASSERT" in log):
                raise ValueError(f"invalid clean calibration {key(row)}")
            continue
        outcome, found = classify(log, row, diagnostics)
        if row["result"] != outcome or row["named"] != found:
            raise ValueError(f"inconsistent mutation {key(row)}")
        if outcome == "SURVIVED":
            verify_survivor(row, log, manifests["full"])
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--historical-revision", help="verify archived evidence against its commit")
    parser.add_argument("--historical-windows-dv", action="store_true", help="reproduce R4 archived checkout EOLs")
    parser.add_argument("--baseline", type=Path, help="use an archived baseline and run only additions")
    parser.add_argument("--resume", action="store_true", help="verify and resume a contiguous partial ledger")
    args = parser.parse_args()
    base = args.build.resolve()
    if ROOT / "obj_dir" not in base.parents:
        parser.error("build must be in the repository's ignored obj_dir")
    ledger = base / "mutations.jsonl"
    if args.historical_revision and not args.verify and not args.baseline:
        parser.error("historical revision requires an archived baseline or verification")
    evidence = args.baseline.resolve() if args.baseline else base
    historical = (historical_revision(ROOT, args.historical_revision, args.historical_windows_dv)
                  if args.historical_revision else None)
    revision = historical if historical and not args.baseline else Revision.capture(ROOT)
    cases = ADDITIONS if args.baseline else BASE_CASES if historical else CASES
    verify_matrix(evidence, historical or revision)
    verify_ready(evidence, historical or revision)
    fixtures = {c: evidence / "replay" / c for c in CAMPAIGNS}
    manifests = {c: json.loads((path / "manifest.json").read_text(encoding="utf-8"))
                 for c, path in fixtures.items()}
    if args.baseline:
        verify_mutations(evidence, historical or revision, manifests, BASE_CASES)
    if args.verify:
        rows = verify_mutations(base, revision, manifests, cases)
        print(json.dumps(summarize([{**row, "verdict": row["result"]} for row in rows]), indent=2))
        return 0
    if args.resume and ledger.exists():
        parser.error("cannot resume a finalized ledger")
    if not args.resume:
        clear_ledger(ledger)
        clear_ledger(base / "mutations-progress.jsonl")
    env = {"TEMP": str(base / "temp"), "TMP": str(base / "temp"), "TMPDIR": str(base / "temp"),
           "CCACHE_DIR": str(base / "ccache"), "CCACHE_MAXSIZE": "3G"}
    for name in ("temp", "ccache"):
        (base / name).mkdir(parents=True, exist_ok=True)
    os.environ.update(**env, WSLENV=os.environ.get("WSLENV", "").strip(":") + ":TMPDIR/p:CCACHE_DIR/p:CCACHE_MAXSIZE")
    sources, rtl = production_sources()
    for kind in cases:
        apply(rtl, kind, cases)
    rows = verify_mutations(base, revision, manifests, cases, partial=True) if args.resume else []
    completed = {key(row) for row in rows}
    if args.resume:
        print(f"Reverified {len(rows)} complete tickets before resuming", flush=True)
    for sim in SIMS:
        work = base / "mutable" / sim
        scratch = persist_build(work, fixtures)
        source_paths = [str(scratch / path.name if path.name in rtl else path) for path in sources]
        for kind in ("clean", *cases):
            if (sim, kind) in completed:
                continue
            revision.match_current(ROOT)
            log_dir = base / "mutation-logs" / sim / kind
            log_dir.mkdir(parents=True, exist_ok=True)
            mutated = rtl if kind == "clean" else apply(rtl, kind, cases)
            for name, src in mutated.items():
                target = scratch / name
                if not target.exists() or target.read_text(encoding="utf-8") != src:
                    target.write_text(src, encoding="utf-8")
            source_hash = fingerprint(mutated)
            reqs, expected, _ = cases.get(kind, ((), (), ()))
            campaign = "smoke"
            compiled = compile_one(sim, work, source_paths, log_dir)
            row = dict(sim=sim, id=kind, requirements=reqs, compile_ok=compiled, mutant_sha256=source_hash)
            if compiled:
                run, log = replay(sim, work, campaign, manifests[campaign], log_dir)
                text = log.read_text(encoding="utf-8")
                if kind == "clean":
                    result = "PASS" if run["verdict"] == "PASS" and "DUT_ASSERT" not in text else "CONTROL_FAIL"
                    found = []
                else:
                    if run["verdict"] == "PASS":
                        campaign = "full"
                        run, log = replay(sim, work, campaign, manifests[campaign], log_dir)
                        text = log.read_text(encoding="utf-8")
                    result, found = classify(text, run, expected)
                row.update(run, result=result, named=found)
            else:
                log = log_dir / "compile.log"
                row["result"] = "COMPILE_FAIL"
            row.update(row_inputs(revision, base, manifests[campaign], log), campaign=campaign)
            rows.append(row)
            print(key(row), row["result"], row.get("named", []), flush=True)
            save_ledger(base / "mutations-progress.jsonl", rows)
            if kind == "clean" and row["result"] != "PASS":
                return 1
    revision.match_current(ROOT)
    save_ledger(ledger, rows)
    verify_mutations(base, revision, manifests, cases)
    scores = summarize([{**row, "verdict": row["result"]} for row in rows])
    print(json.dumps(scores, indent=2))
    gates = [tallies for engine in scores.values() for tallies in engine.values()]
    return int(any(100 * tallies["KILLED"] < 85 * sum(tallies.values()) for tallies in gates))

if __name__ == "__main__":
    sys.exit(main())
