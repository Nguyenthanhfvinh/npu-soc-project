"""B3 campaign runner (Questa on Windows, Verilator in WSL).

  python -B p3/08_window_gen/dv/run_dv.py --dut stub   [--sim questa|verilator|both]
  python -B p3/08_window_gen/dv/run_dv.py --dut rtl --dut-files <adapter + RTL filelist> \
         [--campaign smoke|full] [--seeds 1 2 3] [--sim both]

Steps: (1) regenerate the oracle vectors into the selected build directory and compare their aggregate
digest with ORACLE_MANIFEST.md, (2) compile the testbench once per bank configuration
(ENABLE_PINGPONG 1 and 0), (3) run the matrix ideal(seed 1) + random backpressure x seeds,
(4) write results_<dut>_<sim>_<campaign>.json and print one line per run.

--dut stub is the compile/elaboration check of part 1. The stub is not a design, so every run
must end with "B3_RESULT FAIL"; a PASS against the stub would mean the testbench is vacuous and
is reported as an error. Stub runs are limited to 2 jobs, or one named job with --stub-case.
RTL runs always require the complete frozen campaign and configuration-aware coverage.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DV = Path(__file__).resolve().parent
BUILD = DV/"build/current"
TB = [DV/"tb/wg_props.sv", DV/"tb/wg_tb_top.sv"]
STUB = [DV/"stub/wg_dut_stub.sv"]
MANIFEST_RE = re.compile(r"\| *(smoke|full) *\| *(\d+) *\| *(\d+) *\| *`([0-9a-f]{64})`")
MARKER_RE = re.compile(r"(?:#\s*)?(B3_RESULT (PASS|FAIL)\b.*)")
COUNTERS_RE = re.compile(
    r"B3_RESULT (?:PASS|FAIL) jobs=(\d+) job_fail=(\d+) sb_err=(\d+) sva_fail=(\d+) "
    r"sva_unexercised=(\d+) cov=(\d+)/(\d+) seed=(\d+) bp=([01]) pp=([01])"
)


def sh(cmd, cwd, timeout=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode(errors="replace")


def wsl_path(p):
    p = Path(p).resolve()
    return "/mnt/" + p.drive[0].lower() + p.as_posix()[2:]


def frozen_manifest(campaign):
    for m in MANIFEST_RE.finditer((DV/"ORACLE_MANIFEST.md").read_text(encoding="utf8")):
        if m.group(1) == campaign:
            return int(m.group(2)), int(m.group(3)), m.group(4)
    raise ValueError(f"campaign {campaign} has no frozen manifest")


def gen_vectors(campaign, build):
    code, out = sh([sys.executable, "-B", str(DV/"oracle/wg_oracle.py"), str(build), "--campaign",
                    campaign, "--check"], DV)
    if code:
        raise SystemExit(out)
    data = json.loads((build/campaign/"manifest.json").read_text(encoding="utf-8"))
    got = data["jobs"], data["required_bins"], data["aggregate_sha256"]
    want = frozen_manifest(campaign)
    status = "MATCH" if got == want else f"MISMATCH (frozen {want})"
    print(f"oracle {campaign}: aggregate {got[2]} {status}")
    return data, got == want


def files_of(args):
    if args.dut == "stub":
        return [str(p) for p in STUB]
    out = []
    for line in Path(args.dut_files).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.append(line)
    return out


def compile_questa(pp, dut_files, defines, build):
    lib = build/f"questa_pp{pp}"
    lib.mkdir(parents=True, exist_ok=True)
    sh(["vlib", "work"], lib)
    d = [] if pp else ["+define+WG_SINGLE_BANK"]
    code, out = sh(["vlog", "-sv", "-work", "work", *d, *defines, *dut_files, *map(str, TB)], lib)
    (lib/"vlog.log").write_text(out, encoding="utf-8")
    ok = code == 0 and "Errors: 0" in out
    print(f"questa compile pp={pp}: {'OK' if ok else 'FAIL'}")
    return ok


def compile_verilator(pp, dut_files, defines, build):
    mdir = f"vl_pp{pp}"
    d = [] if pp else ["+define+WG_SINGLE_BANK"]
    files = [wsl_path(f) for f in [*dut_files, *TB]]
    cmd = ["wsl", "--cd", wsl_path(build), "-e", "verilator", "--binary", "--timing", "--assert",
           "-Wno-fatal", "-Wno-lint", "-Wno-style", *d, *defines, "--top-module", "wg_tb_top",
           "-Mdir", mdir, "-o", "wg_tb", *files]
    code, out = sh(cmd, DV)
    (build/f"{mdir}.log").write_text(out, encoding="utf-8")
    ok = code == 0 and (build/mdir/"wg_tb").exists()
    print(f"verilator compile pp={pp}: {'OK' if ok else 'FAIL'}")
    return ok


def run_one(sim, pp, campaign, seed, bp, extra, build, timeout):
    plus = [f"+VEC=../{campaign}", f"+SEED={seed}", f"+BP={bp}", *extra]
    if sim == "questa":
        cwd = build/f"questa_pp{pp}"
        cmd = ["vsim", "-c", "-onfinish", "stop", "wg_tb_top", *plus,
               "-do", "onerror {quit -code 1}; run -all; quit -code 0"]
    else:
        cwd = DV
        cmd = ["wsl", "--cd", wsl_path(build/f"vl_pp{pp}"), "-e",
               "timeout", f"{timeout:g}s", "./wg_tb", *plus]

    code, timed_out, launch_error = None, False, None
    try:
        watchdog = timeout if sim == "questa" else timeout + 10
        code, out = sh(cmd, cwd, timeout=watchdog)
        timed_out = sim == "verilator" and code == 124
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        out = b"".join(part or b"" for part in (exc.stdout, exc.stderr)).decode(errors="replace")
    except OSError as exc:
        launch_error = str(exc)
        out = launch_error
    log = build/f"run_{sim}_{campaign}_pp{pp}_s{seed}_bp{bp}.log"
    log.write_text(out, encoding="utf-8")
    markers = [m.group(1) for line in out.splitlines() if (m := MARKER_RE.fullmatch(line.strip()))]
    return dict(sim=sim, pp=pp, seed=seed, bp=bp, native_exit=code, timed_out=timed_out,
                launch_error=launch_error, markers=markers, log=log.name)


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
    jobs, job_fail, sb_err, sva_fail, unexercised, hit, bins, seed, bp, pp = map(int, counters.groups())
    if (jobs, seed, bp, pp) != (expected_jobs, run["seed"], run["bp"], run["pp"]):
        return "BAD_MARKER"
    if dut == "stub":
        if marker.startswith("B3_RESULT FAIL ") and (job_fail or sb_err or sva_fail):
            return "EXPECTED_STUB_FAIL"
        return "UNEXPECTED_STUB_RESULT"
    if job_fail or sb_err or sva_fail:
        return "CHECK_FAILURE"
    if unexercised or hit != required_bins or bins != required_bins:
        return "COVERAGE_MISS"
    return "PASS" if marker.startswith("B3_RESULT PASS ") else "CHECK_FAILURE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dut", choices=["stub", "rtl"], required=True)
    ap.add_argument("--dut-files", help="filelist: adapter (module wg_dut) and the design RTL")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--campaign", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--sim", default="both", choices=["questa", "verilator", "both"])
    ap.add_argument("--build-dir", type=Path, help="separate directory for vectors, builds and logs")
    ap.add_argument("--timeout", type=float, default=36000, help="per-simulation watchdog in seconds")
    ap.add_argument("--stub-case", help="run one named frozen case in negative stub mode")
    a = ap.parse_args()
    if a.dut == "rtl" and not a.dut_files:
        ap.error("--dut rtl requires --dut-files")
    if a.stub_case and a.dut != "stub":
        ap.error("--stub-case is limited to negative stub replays")
    if not 0 < a.timeout < float("inf"):
        ap.error("--timeout must be positive and finite")
    if len(set(a.seeds)) != len(a.seeds) or any(not 0 < s < 2**32 for s in a.seeds):
        ap.error("--seeds must be distinct positive 32-bit values")
    if a.dut == "rtl" and len(a.seeds) < 3:
        ap.error("RTL qualification requires at least three backpressure seeds")

    build = a.build_dir.resolve() if a.build_dir else BUILD/a.dut
    build.mkdir(parents=True, exist_ok=True)
    manifest, frozen = gen_vectors(a.campaign, build)
    if a.stub_case and a.stub_case not in {record["name"] for record in manifest["records"]}:
        ap.error(f"unknown frozen case {a.stub_case!r}")
    dut_files = files_of(a)
    sims = ["questa", "verilator"] if a.sim == "both" else [a.sim]
    extra = ["+REQUIRE_COV"]
    expected_jobs = manifest["jobs"]
    if a.dut == "stub":
        expected_jobs = 1 if a.stub_case else min(expected_jobs, 2)
        extra = [f"+ONLY_JOB={a.stub_case}"] if a.stub_case else ["+MAXJOBS=2"]
    expected = "EXPECTED_STUB_FAIL" if a.dut == "stub" else "PASS"
    results, bad = [], int(not frozen)
    for sim in (sims if frozen else ()):
        for pp in (1, 0):
            ok = (compile_questa if sim == "questa" else compile_verilator)(pp, dut_files, a.define, build)
            if not ok:
                results.append(dict(sim=sim, pp=pp, result="COMPILE_FAIL"))
                bad += 1
                continue
            matrix = [(a.seeds[0], 0)] + [(s, 1) for s in a.seeds]
            for seed, bp in matrix:
                run = run_one(sim, pp, a.campaign, seed, bp, extra, build, a.timeout)
                result = assess_run(run, a.dut, expected_jobs, manifest["required_bins"])
                good = result == expected
                bad += not good
                print(f"{sim:9s} pp={pp} seed={seed} bp={bp}: {result} "
                      f"exit={run['native_exit']} {run['markers']} [{run['log']}]"
                      f"{'' if good else '  <-- unexpected'}")
                results.append(dict(**run, result=result, expected=expected))
    (build/f"results_{a.dut}_{a.sim}_{a.campaign}.json").write_text(json.dumps(
        dict(dut=a.dut, campaign=a.campaign, stub_case=a.stub_case, oracle_frozen_match=frozen,
             coverage_required=a.dut == "rtl", runs=results), indent=1) + "\n", encoding="utf-8")
    print(f"SUMMARY dut={a.dut} runs={len(results)} unexpected={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
