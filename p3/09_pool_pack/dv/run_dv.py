"""C3 campaign runner for pool+pack (QuestaSim on Windows, Verilator in WSL).

  python -B p3/09_pool_pack/dv/run_dv.py --dut stub [--sim questa|verilator|both]
  python -B p3/09_pool_pack/dv/run_dv.py --dut rtl --dut-files <adapter + RTL filelist> \
         [--campaign smoke|full] [--seeds 1 2 3] [--sim both]

Default qualification policy (FAIL by default on any of):
  - execution-time on-disk fixture SHA-256 mismatch or manifest mismatch (FIXTURE_HASH_MISMATCH)
  - non-zero simulator process exit (PROCESS_EXIT)
  - watchdog timeout (TIMEOUT)
  - missing, duplicate or malformed result marker (NO_RESULT / BAD_MARKER)
  - any SVA assertion failure (ASSERTION_FAIL) or scoreboard/job failure (CHECK_FAILURE)
  - missing required coverage bin or unexercised required SVA antecedent (COVERAGE_MISS)

--dut stub is the compile/elaboration and non-vacuity sanity check of Part 1. The stub is
explicitly inert and NEVER counts as RTL evidence; every stub run must terminate cleanly
(exit 0) with "C3_RESULT FAIL", cov=0/<bins>, and the full targeted stub failure signature
(EXPECTED_STUB_FAIL), including exercised Lite request-stall antecedents (P8..P10).
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

DV = Path(__file__).resolve().parent
BUILD = DV / "build/current"
TB = [DV / "tb/pk_props.sv", DV / "tb/pk_tb_top.sv"]
STUB = [DV / "stub/pk_dut_stub.sv"]

MANIFEST_RE = re.compile(r"\| *(smoke|full) *\| *(\d+) *\| *(\d+) *\| *`([0-9a-f]{64})`")
CAMP_SHA_RE = re.compile(
    r"\| *Campaign order \(`campaign\.txt`\) *\| *`([0-9a-f]{64})` *\| *`([0-9a-f]{64})` *\|"
)
RBINS_SHA_RE = re.compile(
    r"\| *Required bins \(`required_bins\.txt`\) *\| *`([0-9a-f]{64})` *\| *`([0-9a-f]{64})` *\|"
)
MARKER_RE = re.compile(r"(?:#\s*)?(C3_RESULT (PASS|FAIL)\b.*)")
SVA_FAIL_RE = re.compile(r"(?:#\s*)?SVA_FAIL\b")
CSR_DONE_RE = re.compile(r"(?:#\s*)?\[CSR checks\]\s+(?:PASS|FAIL)\b")
JOB_DONE_RE = re.compile(r"(?:#\s*)?\[job\s+(\d+)\s+\S+\]\s+(?:PASS|FAIL)\b")
COUNTERS_RE = re.compile(
    r"C3_RESULT (?:PASS|FAIL) jobs=(\d+) job_fail=(\d+) sb_err=(\d+) sva_fail=(\d+) "
    r"sva_unexercised=(\d+) cov=(\d+)/(\d+) seed=(\d+) bp=([01])"
)
SVA_LINE_RE = re.compile(r"(?:#\s*)?SVA\s+(\S+)\s+ante=(\d+)\s+fail=(\d+)")

FIXTURE_FILE_MAP = {
    "job":         "job.txt",
    "ddr":         "ddr.txt",
    "guards":      "guards.txt",
    "exp_c":       "exp_c.txt",
    "exp_cmd":     "exp_cmd.txt",
    "exp_col":     "exp_col.txt",
    "exp_buf":     "exp_buf.txt",
    "exp_emit_rd": "exp_emit_rd.txt",
}

# Targeted diagnostic signature attributed per-section on every --dut stub run (for legal PK stub jobs)
STUB_CSR_TOKENS = (
    "CHK_CSR_RESET_PK_CAP",
    "SVA_FAIL P_CSR_READBACK",
)

STUB_JOB_TOKENS = (
    "CHK_TIMEOUT",
    "CHK_ACTION_COUNT",
    "CHK_LAST_DMA_WR",
    "CHK_WR_PEND_OBS",
    "CHK_C_BYTES",
    "CHK_C_WRITE_ONCE",
    "CHK_COL_COUNT",
    "CHK_BUF_COUNT",
    "CHK_CMD_COUNT",
    "CHK_EMIT_COUNT",
    "CHK_EMIT_RD_COUNT",
)

# Lite request-stall SVA properties that MUST be exercised (ante > 0, fail == 0) even on stub
STUB_REQUIRED_LITE_STALL_SVA = (
    "P_AXIL_AW_STABLE",
    "P_AXIL_W_STABLE",
    "P_AXIL_AR_STABLE",
)


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sh(cmd, cwd, timeout=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode(errors="replace")


def wsl_path(p):
    p = Path(p).resolve()
    return "/mnt/" + p.drive[0].lower() + p.as_posix()[2:]


def frozen_manifest(campaign):
    text = (DV / "ORACLE_MANIFEST.md").read_text(encoding="utf-8")
    row = None
    for m in MANIFEST_RE.finditer(text):
        if m.group(1) == campaign:
            row = (int(m.group(2)), int(m.group(3)), m.group(4))
            break
    if row is None:
        raise ValueError(f"campaign {campaign} has no frozen manifest in ORACLE_MANIFEST.md")
    cm = CAMP_SHA_RE.search(text)
    rm = RBINS_SHA_RE.search(text)
    if cm is None or rm is None:
        raise ValueError("ORACLE_MANIFEST.md is missing published campaign.txt or required_bins.txt SHA-256")
    idx = 1 if campaign == "smoke" else 2
    return row[0], row[1], row[2], cm.group(idx), rm.group(idx)


def verify_fixtures_on_disk(campaign_dir, manifest, campaign):
    """Independently rehash every fixture file on disk before simulation and compare to manifest & ORACLE_MANIFEST.md."""
    cdir = Path(campaign_dir)
    want_jobs, want_bins, want_agg, want_camp_sha, want_rbins_sha = frozen_manifest(campaign)

    camp_path = cdir / "campaign.txt"
    rbins_path = cdir / "required_bins.txt"
    if not camp_path.exists():
        return False, "missing campaign.txt on disk"
    if not rbins_path.exists():
        return False, "missing required_bins.txt on disk"

    disk_camp = sha256_file(camp_path)
    if disk_camp != want_camp_sha:
        return False, f"campaign.txt SHA-256 mismatch vs ORACLE_MANIFEST.md: got {disk_camp}, frozen {want_camp_sha}"
    if disk_camp != manifest.get("campaign_sha256"):
        return False, "campaign.txt SHA-256 mismatch vs manifest.json"

    disk_rbins = sha256_file(rbins_path)
    if disk_rbins != want_rbins_sha:
        return False, f"required_bins.txt SHA-256 mismatch vs ORACLE_MANIFEST.md: got {disk_rbins}, frozen {want_rbins_sha}"
    if disk_rbins != manifest.get("required_bins_sha256"):
        return False, "required_bins.txt SHA-256 mismatch vs manifest.json"

    disk_order = [ln.strip() for ln in camp_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if disk_order != [r["name"] for r in manifest["records"]]:
        return False, "campaign.txt job order mismatch vs manifest records"

    recomputed_maps = []
    for rec in manifest["records"]:
        jdir = cdir / rec["name"]
        disk_files = {}
        for key, fname in FIXTURE_FILE_MAP.items():
            fpath = jdir / fname
            if not fpath.exists():
                return False, f"missing fixture file {rec['name']}/{fname}"
            digest = sha256_file(fpath)
            if digest != rec["files"].get(key):
                return False, f"fixture hash mismatch on disk: {rec['name']}/{fname}"
            disk_files[key] = digest
        recomputed_maps.append(json.dumps(disk_files, sort_keys=True))

    disk_agg = hashlib.sha256("".join(recomputed_maps).encode("utf-8")).hexdigest()
    got = (len(manifest["records"]), manifest["required_bins"], disk_agg)
    want = (want_jobs, want_bins, want_agg)
    if got != want:
        return False, f"aggregate mismatch on disk: got {got}, frozen {want}"
    return True, disk_agg


def gen_vectors(campaign, build):
    code, out = sh([sys.executable, "-B", str(DV / "oracle/pk_oracle.py"),
                    str(build), "--campaign", campaign, "--check"], DV)
    if code:
        raise SystemExit(out)
    data = json.loads((build / campaign / "manifest.json").read_text(encoding="utf-8"))
    ok, detail = verify_fixtures_on_disk(build / campaign, data, campaign)
    status = "MATCH (rehashed on disk)" if ok else f"MISMATCH ({detail})"
    print(f"oracle {campaign}: aggregate {data['aggregate_sha256']} {status}")
    return data, ok


def files_of(args):
    if args.dut == "stub":
        return [str(p) for p in STUB]
    out = []
    for line in Path(args.dut_files).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.append(line)
    return out


def compile_questa(dut_files, defines, build):
    lib = build / "questa"
    lib.mkdir(parents=True, exist_ok=True)
    sh(["vlib", "work"], lib)
    t_start = now_iso()
    code, out = sh(["vlog", "-sv", "-work", "work", *defines, *dut_files, *map(str, TB)], lib)
    t_end = now_iso()
    (lib / "vlog.log").write_text(out, encoding="utf-8")
    ok = code == 0 and "Errors: 0" in out
    print(f"questa compile [{t_start} .. {t_end}]: {'OK' if ok else 'FAIL'}")
    return ok


def compile_verilator(dut_files, defines, build):
    mdir = "verilator"
    files = [wsl_path(f) for f in [*dut_files, *TB]]
    # Single-job C++ build (-j 1) to stay within tight host RAM budgets.
    cmd = ["wsl", "--cd", wsl_path(build), "-e", "verilator", "--binary", "--timing", "--assert",
           "-j", "1", "-Wno-fatal", "-Wno-lint", "-Wno-style", *defines, "--top-module", "pk_tb_top",
           "-Mdir", mdir, "-o", "pk_tb", *files]
    t_start = now_iso()
    code, out = sh(cmd, DV)
    t_end = now_iso()
    (build / f"{mdir}_compile.log").write_text(out, encoding="utf-8")
    ok = code == 0 and (build / mdir / "pk_tb").exists()
    print(f"verilator compile [{t_start} .. {t_end}]: {'OK' if ok else 'FAIL'}")
    return ok


def parse_stub_signature(out, expected_jobs=None, expected_cases=None):
    """Attribute stub diagnostics per section ([CSR checks] and each [job <idx> <name>])."""
    csr_block = None
    job_blocks = []
    buf = []
    for line in out.splitlines():
        s = line.strip()
        buf.append(s)
        if CSR_DONE_RE.match(s) and csr_block is None:
            csr_block = "\n".join(buf)
            buf = []
        else:
            jm = JOB_DONE_RE.match(s)
            if jm:
                banner = s.split("[job ", 1)[1].split("]", 1)[0].split()
                job_blocks.append((int(banner[0]), Path(banner[1]).name, "\n".join(buf)))
                buf = []

    missing_tokens = []
    if csr_block is None:
        missing_tokens.append("CSR:MISSING_BLOCK")
    else:
        for tok in STUB_CSR_TOKENS:
            if tok not in csr_block:
                missing_tokens.append(f"CSR:{tok}")

    if expected_jobs is not None and len(job_blocks) != expected_jobs:
        missing_tokens.append(f"JOBS:COUNT({len(job_blocks)}!={expected_jobs})")
    elif expected_jobs is None and not job_blocks:
        missing_tokens.append("JOBS:MISSING_BLOCK")

    identities = [(idx, name) for idx, name, _ in job_blocks]
    if len(set(identities)) != len(identities) or len({idx for idx, _ in identities}) != len(identities):
        missing_tokens.append("JOBS:DUPLICATE_IDENTITY")
    if expected_cases is not None and identities != expected_cases:
        missing_tokens.append("JOBS:IDENTITY_OR_ORDER")
    for jidx, _, jtext in job_blocks:
        for tok in STUB_JOB_TOKENS:
            if tok not in jtext:
                missing_tokens.append(f"job{jidx}:{tok}")

    sva_stats = {}
    for line in out.splitlines():
        m = SVA_LINE_RE.match(line.strip())
        if m:
            sva_stats[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    missing_stalls = [
        name for name in STUB_REQUIRED_LITE_STALL_SVA
        if name not in sva_stats or sva_stats[name][0] == 0 or sva_stats[name][1] != 0
    ]
    return missing_tokens, missing_stalls


def run_one(sim, campaign, seed, bp, extra, build, timeout, expected_jobs=None, expected_cases=None):
    plus = [f"+VEC=../{campaign}", f"+SEED={seed}", f"+BP={bp}", *extra]
    if sim == "questa":
        cwd = build / "questa"
        cmd = ["vsim", "-c", "-onfinish", "stop", "pk_tb_top", *plus,
               "-do", "onerror {quit -code 1}; run -all; quit -code 0"]
    else:
        cwd = DV
        cmd = ["wsl", "--cd", wsl_path(build / "verilator"), "-e",
               "timeout", f"{timeout:g}s", "./pk_tb", *plus]

    t_start = now_iso()
    code, timed_out, launch_error = None, False, None
    try:
        watchdog = timeout if sim == "questa" else timeout + 10
        code, out = sh(cmd, cwd, timeout=watchdog)
        timed_out = (sim == "verilator" and code == 124)
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        out = b"".join(part or b"" for part in (exc.stdout, exc.stderr)).decode(errors="replace")
    except OSError as exc:
        launch_error = str(exc)
        out = launch_error
    t_end = now_iso()

    log = build / f"run_{sim}_{campaign}_s{seed}_bp{bp}.log"
    log.write_text(out, encoding="utf-8")
    lines = out.splitlines()
    markers = [m.group(1) for line in lines if (m := MARKER_RE.fullmatch(line.strip()))]
    sva_log_fails = sum(1 for line in lines if SVA_FAIL_RE.match(line.strip()))
    sva_stats = {
        m.group(1): (int(m.group(2)), int(m.group(3)))
        for line in lines if (m := SVA_LINE_RE.match(line.strip()))
    }
    ready_clean = all(
        sva_stats.get(name, (0, 1))[0] > 0 and sva_stats[name][1] == 0
        for name in ("P_B_READY_ON_VALID", "P_R_READY_ON_VALID")
    )
    validation_clean = all(
        sva_stats.get(name, (0, 1))[0] > 0 and sva_stats[name][1] == 0
        for name in ("P_VAL_NO_STAGE", "P_EXT_STAGE_OUTSIDE_VAL", "P_MAIN_STAGE_OUTSIDE_VAL")
    )
    missing_tokens, missing_stalls = parse_stub_signature(out, expected_jobs, expected_cases)
    return dict(
        sim=sim, seed=seed, bp=bp, start_time=t_start, end_time=t_end,
        native_exit=code, timed_out=timed_out, launch_error=launch_error,
        markers=markers, sva_log_fails=sva_log_fails, ready_clean=ready_clean, validation_clean=validation_clean,
        stub_missing_tokens=missing_tokens, stub_missing_stalls=missing_stalls,
        log=log.name,
    )


def assess_run(run, dut, expected_jobs, required_bins):
    if run["timed_out"]:
        return "TIMEOUT"
    if run["launch_error"] is not None:
        return "LAUNCH_ERROR"
    if run["native_exit"] != 0:
        return "PROCESS_EXIT"
    if not run["markers"]:
        return "NO_RESULT"
    if len(run["markers"]) != 1:
        return "BAD_MARKER"
    marker, = run["markers"]
    counters = COUNTERS_RE.fullmatch(marker)
    if counters is None:
        return "BAD_MARKER"
    jobs, job_fail, sb_err, sva_fail, unexercised, hit, bins, seed, bp = map(int, counters.groups())
    if (jobs, seed, bp) != (expected_jobs, run["seed"], run["bp"]):
        return "BAD_MARKER"
    if dut == "stub":
        if not (marker.startswith("C3_RESULT FAIL ") and (job_fail or sb_err or sva_fail)
                and hit == 0 and bins == required_bins):
            return "UNEXPECTED_STUB_RESULT"
        if run.get("stub_missing_tokens") or run.get("stub_missing_stalls"):
            return "STUB_SIGNATURE_MISS"
        return "EXPECTED_STUB_FAIL"
    if sva_fail or run.get("sva_log_fails", 0):
        return "ASSERTION_FAIL"
    if job_fail or sb_err:
        return "CHECK_FAILURE"
    if unexercised or hit != required_bins or bins != required_bins:
        return "COVERAGE_MISS"
    if not run.get("ready_clean"):
        return "READY_EVIDENCE_MISS"
    if not run.get("validation_clean"):
        return "VALIDATION_EVIDENCE_MISS"
    return "PASS" if marker.startswith("C3_RESULT PASS ") else "CHECK_FAILURE"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dut", choices=["stub", "rtl"], required=True)
    ap.add_argument("--dut-files", help="filelist: adapter (module pk_dut) and design RTL")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--campaign", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--sim", default="both", choices=["questa", "verilator", "both"])
    ap.add_argument("--build-dir", type=Path, help="directory for generated vectors, builds and logs")
    ap.add_argument("--timeout", type=float, default=36000, help="per-simulation watchdog in seconds")
    ap.add_argument("--stub-case", help="run one named frozen case in stub negative sanity mode")
    args = ap.parse_args()

    if args.dut == "rtl" and not args.dut_files:
        ap.error("--dut rtl requires --dut-files")
    if args.stub_case and args.dut != "stub":
        ap.error("--stub-case is limited to stub negative sanity runs")
    if not 0 < args.timeout < float("inf"):
        ap.error("--timeout must be positive and finite")
    if len(set(args.seeds)) != len(args.seeds) or any(not 0 < s < 2**32 for s in args.seeds):
        ap.error("--seeds must be distinct positive 32-bit values")
    if args.dut == "rtl" and len(args.seeds) < 3:
        ap.error("RTL qualification requires at least three distinct backpressure seeds")

    build = args.build_dir.resolve() if args.build_dir else BUILD / args.dut
    build.mkdir(parents=True, exist_ok=True)
    manifest, frozen = gen_vectors(args.campaign, build)
    if args.stub_case and args.stub_case not in {r["name"] for r in manifest["records"]}:
        ap.error(f"unknown frozen case {args.stub_case!r}")

    dut_files = files_of(args)
    sims = ["questa", "verilator"] if args.sim == "both" else [args.sim]
    extra = ["+REQUIRE_COV"]
    expected_jobs = manifest["jobs"]
    expected_cases = None
    if args.dut == "stub":
        expected_jobs = 1 if args.stub_case else min(expected_jobs, 2)
        extra = [f"+ONLY_JOB={args.stub_case}"] if args.stub_case else ["+MAXJOBS=2"]
        cases = list(enumerate((build / args.campaign / "campaign.txt").read_text(encoding="utf-8").split()))
        expected_cases = [case for case in cases if case[1] == args.stub_case] if args.stub_case else cases[:2]

    expected = "EXPECTED_STUB_FAIL" if args.dut == "stub" else "PASS"
    results, bad = [], int(not frozen)

    # Execute strictly one simulator job at a time (sequentially), rehashing fixtures before each simulator.
    for sim in (sims if frozen else ()):
        ok_disk, detail = verify_fixtures_on_disk(build / args.campaign, manifest, args.campaign)
        if not ok_disk:
            print(f"{sim:9s} pre-run fixture check: FIXTURE_HASH_MISMATCH ({detail})")
            results.append(dict(sim=sim, result="FIXTURE_HASH_MISMATCH", expected=expected, detail=detail))
            bad += 1
            continue
        ok = (compile_questa if sim == "questa" else compile_verilator)(dut_files, args.define, build)
        if not ok:
            results.append(dict(sim=sim, result="COMPILE_FAIL", expected=expected))
            bad += 1
            continue
        matrix = [(args.seeds[0], 0)] + [(s, 1) for s in args.seeds]
        for seed, bp in matrix:
            ok_disk, detail = verify_fixtures_on_disk(build / args.campaign, manifest, args.campaign)
            if not ok_disk:
                print(f"{sim:9s} seed={seed} bp={bp}: FIXTURE_HASH_MISMATCH ({detail})")
                results.append(dict(sim=sim, seed=seed, bp=bp, result="FIXTURE_HASH_MISMATCH", detail=detail))
                bad += 1
                break
            run = run_one(sim, args.campaign, seed, bp, extra, build, args.timeout,
                          expected_jobs=expected_jobs, expected_cases=expected_cases)
            required_bins = manifest["required_bins"]
            if args.dut == "rtl" and "+define+C3_SINGLE_BANK" in args.define:
                names = (build / args.campaign / "required_bins.txt").read_text(encoding="utf-8").splitlines()
                required_bins -= sum(name.startswith("pp_") for name in names)
            result = assess_run(run, args.dut, expected_jobs, required_bins)
            good = (result == expected)
            bad += not good
            print(f"{sim:9s} seed={seed} bp={bp} [{run['start_time']} .. {run['end_time']}]: {result} "
                  f"exit={run['native_exit']} {run['markers']} [{run['log']}]"
                  f"{'' if good else '  <-- unexpected'}")
            results.append(dict(**run, result=result, expected=expected))

    (build / f"results_{args.dut}_{args.sim}_{args.campaign}.json").write_text(
        json.dumps(dict(
            dut=args.dut, campaign=args.campaign, stub_case=args.stub_case,
            oracle_frozen_match=frozen, coverage_required=(args.dut == "rtl"),
            runs=results,
        ), indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"SUMMARY dut={args.dut} runs={len(results)} unexpected={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
