"""Run the serial C3 matrix and assemble the full-shard, endpoint and fault evidence."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from qualify import single_bank_filelist
from qualification_evidence import (Revision, clear_ledger, row_inputs, save_ledger,
                                    verified_ledger, verify_transcript)

DV = Path(__file__).resolve().parents[1]
ROOT = DV.parents[2]
sys.path.insert(0, str(DV))
import run_dv as runner

ENDPOINT = "env_max_actions_65536"
FAULT = "env_min_2x8_n8_relu"
BANK_BINS = {"pp_read_a_pass", "pp_read_b_pass", "pp_coincident"}
JOB = re.compile(r"\[job (\d+) [^\]]*/([^/\s\]]+)\] (PASS|FAIL) \(")
BIN = re.compile(r"(?:#\s*)?C3_BIN (\w+)")
VALIDATION = ("P_VAL_NO_STAGE", "P_EXT_STAGE_OUTSIDE_VAL", "P_MAIN_STAGE_OUTSIDE_VAL")
FAULT_PROPERTY = "P_B_ID_MATCH"
POOL_CLEAR = ("P_POOL_RESET_CLEAR", "P_POOL_RECOVERY_CLEAR", "P_POOL_START_CLEAR")
POOL_DIRTY = re.compile(r"(?:#\s*)?C3_POOL_DIRTY reset=(\d+) recovery=(\d+) start=(\d+)")


def evidence(log, run, kind, expected_jobs, bins, split=False):
    jobs = [(int(i), n, result) for i, n, result in JOB.findall(log)]
    if jobs != [(i, name, "PASS") for i, name in expected_jobs]:
        return "CASE_IDENTITY_MISS"
    if (run["native_exit"] != 0 or len(run["markers"]) != 1 or
            not run["ready_clean"] or not run["validation_clean"]):
        return "RUNTIME_EVIDENCE_MISS"
    stats = {m[1]: (int(m[2]), int(m[3])) for line in log.splitlines()
             if (m := runner.SVA_LINE_RE.match(line.strip()))}
    # A filtered endpoint or fault run must exercise its START check. It cannot
    # substitute for the three dirty-state witnesses in an unfiltered campaign.
    if (any(name not in stats or stats[name][1] for name in POOL_CLEAR) or
            stats[POOL_CLEAR[-1]][0] == 0):
        return "POOL_CLEAR_MISS"
    if kind == "matrix":
        dirty = [m.groups() for line in log.splitlines() if (m := POOL_DIRTY.fullmatch(line.strip()))]
        if (len(dirty) != 1 or any(not 0 < int(count) <= stats[name][0]
                                   for count, name in zip(dirty[0], POOL_CLEAR))):
            return "POOL_DIRTY_EVIDENCE_MISS"
    credit = [m[1] for line in log.splitlines() if (m := BIN.fullmatch(line.strip()))]
    if len(credit) != len(set(credit)) or set(credit) != bins:
        return "BIN_IDENTITY_MISS"
    marker = run["markers"][0]
    counters = runner.COUNTERS_RE.fullmatch(marker)
    if not counters:
        return "BAD_MARKER"
    jobs_run, job_fail, sb_err, sva_fail, _, hit, _, seed, bp = map(int, counters.groups())
    if (jobs_run, job_fail, sb_err, hit, seed, bp) != (len(jobs), 0, 0, len(bins), run["seed"], run["bp"]):
        return "BAD_COUNTERS"
    write_count = sum(a > 0 and f == 0 for a, f in list(stats.values())[20:44])
    if kind != "fault" and write_count < 20:
        return "HP0_WRITE_EVIDENCE_MISS"
    if kind == "fault":
        failures = re.findall(r"\bSVA_FAIL (\w+)", log)
        marker_exact = "C3_FAULT_RECOVERY_OK bad_bid=1 fault_hold=1 recovered=1"
        if (marker.startswith("C3_RESULT FAIL ") and sva_fail == 1 and
                failures == [FAULT_PROPERTY] and stats.get(FAULT_PROPERTY, (0, 0))[1] == 1 and
                log.count(marker_exact) == 1):
            return "EXPECTED_FAULT_RECOVERED"
        return "FAULT_SIGNATURE_MISS"
    if kind == "endpoint":
        exact = f"C3_ENDPOINT_OK {ENDPOINT} observed=65536 idx=65536 count=65536"
        if (marker.startswith("C3_RESULT PASS ") and sva_fail == 0 and
                run["sva_log_fails"] == 0 and log.count(exact) == 1):
            return "ISOLATED_PASS"
        return "ENDPOINT_SIGNATURE_MISS"
    if split and log.count(f"C3_ENDPOINT_SEPARATE {ENDPOINT}") != 1:
        return "SHARD_SIGNATURE_MISS"
    return runner.assess_run(run, "rtl", len(jobs), len(bins))


def run_group(build, sim, bank, tickets, revision, evidence_root):
    flags = ["+define+C3_SINGLE_BANK"] if bank == "single" else []
    filelist = single_bank_filelist(ROOT, DV / "adapter", build) if flags else DV / "adapter/production.f"
    paths = [str(ROOT / line) for line in filelist.read_text(encoding="utf-8").splitlines()]
    if sim == "verilator":
        for _ in range(90):
            ram = subprocess.check_output(["powershell", "-NoProfile", "-Command",
                "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"], text=True)
            if int(ram.strip()) >= 2621440:
                break
            time.sleep(10)
        else:
            return [{"sim":sim, "bank":bank, "phase":"compile", "verdict":"NOT_RUN_RAM"}]
    compile_design = runner.compile_questa if sim == "questa" else runner.compile_verilator
    if not compile_design(paths, flags, build):
        log = build / ("verilator_compile.log" if sim=="verilator" else "questa/vlog.log")
        resource = re.search(r"out of memory|cannot allocate|killed",
                             log.read_text(encoding="utf-8"), re.I)
        verdict = "NOT_RUN_RESOURCE" if resource else "COMPILE_FAIL"
        return [{"sim":sim, "bank":bank, "phase":"compile", "verdict":verdict}]
    ledger = []
    for campaign, phase, seed, bp in tickets:
        fixture = build / campaign
        manifest = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
        ok, detail = runner.verify_fixtures_on_disk(fixture, manifest, campaign)
        if not ok:
            raise ValueError(detail)
        entries = list(enumerate((fixture / "campaign.txt").read_text(encoding="utf-8").splitlines()))
        required = set((fixture / "required_bins.txt").read_text(encoding="utf-8").splitlines())
        split = campaign == "full" and phase == "matrix"
        if phase == "fault":
            entries = [x for x in entries if x[1]==FAULT] * 2
            required = set()
            args = [f"+ONLY_JOB={FAULT}", "+FAULT_RECOVERY"]
        elif phase == "endpoint":
            entries = [x for x in entries if x[1]==ENDPOINT]
            required = set()
            args = [f"+ONLY_JOB={ENDPOINT}", "+CHECK_BIND", "+ISOLATED_ENDPOINT"]
        else:
            args = ["+REQUIRE_COV"]
            if bank == "single":
                required -= BANK_BINS
            if split:
                args.append("+SEPARATE_MAX_ACTIONS")
                entries = [x for x in entries if x[1]!=ENDPOINT]
                required.remove("max_actions_65536")
        run = runner.run_one(sim,campaign,seed,bp,args,build,600,expected_jobs=len(entries))
        source = build / run["log"]
        log = source.read_text(encoding="utf-8")
        dest = build / f"{phase}_{source.name}"
        source.replace(dest)
        verdict = evidence(log, run, phase, entries, required, split)
        stats = {m[1]: (int(m[2]), int(m[3])) for line in log.splitlines()
                 if (m := runner.SVA_LINE_RE.match(line.strip()))}
        run.update(row_inputs(revision, evidence_root, manifest, dest))
        ledger.append(dict(run,bank=bank,campaign=campaign,phase=phase,verdict=verdict,
                           validation={k:stats.get(k) for k in VALIDATION},
                           hp0_write=sum(a>0 and f==0 for a,f in list(stats.values())[20:44])))
        print(sim, bank, phase, campaign, bp, seed, verdict, flush=True)
    if any(row["phase"] == "endpoint" and row["verdict"] != "ISOLATED_PASS" for row in ledger):
        for row in ledger:
            if row["phase"] == "matrix" and row["campaign"] == "full" and row["verdict"] == "PASS":
                row["verdict"] = "ENDPOINT_MISS"
    return ledger


def tickets_for(sim):
    tickets = [("smoke", "fault", 1, 0)]
    tickets.extend((c, "matrix", seed, bp)
                   for c in ("smoke", "full") for bp in (0, 1) for seed in (1, 2, 3))
    tickets.append(("full", "endpoint", 1, 0))
    if sim == "verilator":
        tickets.extend(("full", "endpoint", seed, 1) for seed in (1, 2))
    return tickets


def key(row):
    return tuple(row[name] for name in ("bank", "sim", "campaign", "phase", "seed", "bp"))


def verify_matrix(evidence_root, revision):
    manifests = {}
    for campaign in ("smoke", "full"):
        fixture = evidence_root / "replay" / campaign
        manifest = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
        valid, detail = runner.verify_fixtures_on_disk(fixture, manifest, campaign)
        if not valid:
            raise ValueError(detail)
        manifests[campaign] = manifest
    expected_keys = {(bank, sim, *ticket) for bank in ("pingpong", "single")
                     for sim in ("questa", "verilator") for ticket in tickets_for(sim)}
    rows = verified_ledger(evidence_root / "matrix.jsonl", revision, expected_keys, key, manifests)
    expected = {"matrix":"PASS", "endpoint":"ISOLATED_PASS", "fault":"EXPECTED_FAULT_RECOVERED"}
    for row in rows:
        c, phase = row["campaign"], row["phase"]
        fixture = evidence_root / "replay" / c
        entries = list(enumerate((fixture / "campaign.txt").read_text(encoding="utf-8").splitlines()))
        req = set((fixture / "required_bins.txt").read_text(encoding="utf-8").splitlines())
        split = c == "full" and phase == "matrix"
        if phase in ("endpoint", "fault"):
            selected = ENDPOINT if phase == "endpoint" else FAULT
            entries = [x for x in entries if x[1] == selected] * (2 if phase == "fault" else 1)
            req = set()
        else:
            if row["bank"] == "single":
                req -= BANK_BINS
            if split:
                entries = [x for x in entries if x[1] != ENDPOINT]
                req.remove("max_actions_65536")
        log = (evidence_root / row["log"]).read_text(encoding="utf-8")
        filename = f"{phase}_run_{row['sim']}_{c}_s{row['seed']}_bp{row['bp']}.log"
        verify_transcript(log, row, f"replay/{row['bank']}/{row['sim']}/{filename}")
        actual = evidence(log, row, phase, entries, req, split)
        if actual != expected[phase] or row["verdict"] != actual:
            raise ValueError(f"unqualified matrix ticket {key(row)}: {actual}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--verify", action="store_true", help="verify a complete, clean evidence ledger")
    args = parser.parse_args()
    root = args.build.resolve()
    if ROOT / "obj_dir" not in root.parents:
        parser.error("build must be in the repository's ignored obj_dir")
    ledger_path = root / "matrix.jsonl"
    if not args.verify:
        clear_ledger(ledger_path)
        clear_ledger(root / "matrix-progress.jsonl")
    revision = Revision.capture(ROOT)
    if args.verify:
        print(f"Verified {len(verify_matrix(root, revision))} qualification tickets")
        return 0
    temp = root / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    os.environ.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
        WSLENV=os.environ.get("WSLENV", "").strip(":") + ":TMPDIR/p")
    for campaign in ("smoke", "full"):
        if not (root / "replay" / campaign / "manifest.json").exists():
            runner.gen_vectors(campaign, root / "replay")
    ledger = []
    for bank in ("pingpong", "single"):
        for sim in ("questa", "verilator"):
            build = root / "replay" / bank / sim
            build.mkdir(parents=True, exist_ok=True)
            for campaign in ("smoke", "full"):
                junction = build / campaign
                if not junction.exists():
                    subprocess.run(["cmd","/c","mklink","/J",str(junction),str(root/"replay"/campaign)],
                                   capture_output=True,check=True)
            revision.match_current(ROOT)
            ledger.extend(run_group(build, sim, bank, tickets_for(sim), revision, root))
            save_ledger(root / "matrix-progress.jsonl", ledger)
    revision.match_current(ROOT)
    expected = {"matrix":"PASS","endpoint":"ISOLATED_PASS","fault":"EXPECTED_FAULT_RECOVERED"}
    counts = {k: sum(r["phase"]==k and r["verdict"]==v for r in ledger) for k,v in expected.items()}
    print(counts, flush=True)
    if counts != {"matrix":48,"endpoint":8,"fault":4}:
        return 1
    save_ledger(ledger_path, ledger)
    try:
        verify_matrix(root, revision)
    except Exception:
        clear_ledger(ledger_path)
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
