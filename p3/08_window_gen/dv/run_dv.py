"""B3 campaign runner (Questa on Windows, Verilator in WSL).

  python -B p3/08_window_gen/dv/run_dv.py --dut stub   [--sim questa|verilator|both]
  python -B p3/08_window_gen/dv/run_dv.py --dut rtl --dut-files <adapter + RTL filelist> \
         [--campaign smoke|full] [--seeds 1 2 3] [--sim both]

Steps: (1) regenerate the oracle vectors into dv/build/<campaign> and compare their aggregate
digest with ORACLE_MANIFEST.md, (2) compile the testbench once per bank configuration
(ENABLE_PINGPONG 1 and 0), (3) run the matrix ideal(seed 1) + random backpressure x seeds,
(4) write dv/build/results_<dut>_<sim>.json and print one line per run.

--dut stub is the compile/elaboration check of part 1. The stub is not a design, so every run
must end with "B3_RESULT FAIL"; a PASS against the stub would mean the testbench is vacuous and
is reported as an error. Stub runs are limited to 2 jobs.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DV = Path(__file__).resolve().parent
BUILD = DV/"build"
TB = [DV/"tb/wg_props.sv", DV/"tb/wg_tb_top.sv"]
STUB = [DV/"stub/wg_dut_stub.sv"]
MANIFEST_RE = re.compile(r"\| *(smoke|full) *\| *(\d+) *\| *(\d+) *\| *`([0-9a-f]{64})`")


def sh(cmd, cwd, timeout=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def wsl_path(p):
    p = Path(p).resolve()
    return "/mnt/" + p.drive[0].lower() + p.as_posix()[2:]


def frozen_digest(campaign):
    for m in MANIFEST_RE.finditer((DV/"ORACLE_MANIFEST.md").read_text(encoding="utf8")):
        if m.group(1) == campaign:
            return m.group(4)
    return None


def gen_vectors(campaign):
    code, out = sh([sys.executable, "-B", str(DV/"oracle/wg_oracle.py"), str(BUILD), "--campaign",
                    campaign, "--check"], DV)
    if code:
        raise SystemExit(out)
    got = json.loads((BUILD/campaign/"manifest.json").read_text())["aggregate_sha256"]
    want = frozen_digest(campaign)
    status = "MATCH" if got == want else f"MISMATCH (frozen {want})"
    print(f"oracle {campaign}: aggregate {got} {status}")
    return got == want


def files_of(args):
    if args.dut == "stub":
        return [str(p) for p in STUB]
    out = []
    for line in Path(args.dut_files).read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.append(line)
    return out


def compile_questa(pp, dut_files, defines):
    lib = BUILD/f"questa_pp{pp}"
    lib.mkdir(parents=True, exist_ok=True)
    sh(["vlib", "work"], lib)
    d = [] if pp else ["+define+WG_SINGLE_BANK"]
    code, out = sh(["vlog", "-sv", "-work", "work", *d, *defines, *dut_files, *map(str, TB)], lib)
    (lib/"vlog.log").write_text(out)
    ok = code == 0 and "Errors: 0" in out
    print(f"questa compile pp={pp}: {'OK' if ok else 'FAIL'}")
    return ok


def compile_verilator(pp, dut_files, defines):
    mdir = f"vl_pp{pp}"
    d = "" if pp else "+define+WG_SINGLE_BANK"
    files = " ".join(wsl_path(f) for f in [*dut_files, *map(str, TB)])
    cmd = (f"cd {wsl_path(BUILD)} && rm -rf {mdir} && verilator --binary --timing --assert -Wno-fatal "
           f"-Wno-lint -Wno-style {d} {' '.join(defines)} --top-module wg_tb_top -Mdir {mdir} -o wg_tb {files}")
    code, out = sh(["wsl", "-e", "bash", "-lc", cmd], DV)
    (BUILD/f"{mdir}.log").write_text(out)
    ok = code == 0 and (BUILD/mdir/"wg_tb").exists()
    print(f"verilator compile pp={pp}: {'OK' if ok else 'FAIL'}")
    return ok


def run_one(sim, pp, campaign, seed, bp, extra):
    plus = [f"+VEC=../{campaign}", f"+SEED={seed}", f"+BP={bp}", *extra]
    if sim == "questa":
        code, out = sh(["vsim", "-c", "wg_tb_top", *plus, "-do", "run -all; quit -f"],
                       BUILD/f"questa_pp{pp}", timeout=36000)
    else:
        cmd = f"cd {wsl_path(BUILD)}/vl_pp{pp} && ./wg_tb {' '.join(plus)}"
        code, out = sh(["wsl", "-e", "bash", "-lc", cmd], DV, timeout=36000)
    log = BUILD/f"run_{sim}_pp{pp}_s{seed}_bp{bp}.log"
    log.write_text(out)
    m = re.search(r"B3_RESULT (PASS|FAIL)(.*)", out)
    return (m.group(1) if m else "NO_RESULT"), (m.group(2).strip() if m else ""), log.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dut", choices=["stub", "rtl"], required=True)
    ap.add_argument("--dut-files", help="filelist: adapter (module wg_dut) and the design RTL")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--campaign", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--sim", default="both", choices=["questa", "verilator", "both"])
    ap.add_argument("--require-cov", action="store_true")
    a = ap.parse_args()
    BUILD.mkdir(exist_ok=True)
    frozen = gen_vectors(a.campaign)
    dut_files = files_of(a)
    sims = ["questa", "verilator"] if a.sim == "both" else [a.sim]
    extra = ["+MAXJOBS=2"] if a.dut == "stub" else []
    if a.require_cov:
        extra.append("+REQUIRE_COV")
    results, bad = [], 0
    for sim in sims:
        for pp in (1, 0):
            ok = (compile_questa if sim == "questa" else compile_verilator)(pp, dut_files, a.define)
            if not ok:
                results.append(dict(sim=sim, pp=pp, result="COMPILE_FAIL"))
                bad += 1
                continue
            matrix = [(a.seeds[0], 0)] + [(s, 1) for s in a.seeds]
            for seed, bp in matrix:
                res, detail, log = run_one(sim, pp, a.campaign, seed, bp, extra)
                expect = "FAIL" if a.dut == "stub" else "PASS"
                good = res == expect
                bad += not good
                print(f"{sim:9s} pp={pp} seed={seed} bp={bp}: {res} {detail} [{log}]"
                      f"{'' if good else '  <-- unexpected'}")
                results.append(dict(sim=sim, pp=pp, seed=seed, bp=bp, result=res, detail=detail, log=log,
                                    expected=expect))
    (BUILD/f"results_{a.dut}_{a.sim}.json").write_text(json.dumps(
        dict(dut=a.dut, campaign=a.campaign, oracle_frozen_match=frozen, runs=results), indent=1))
    if not frozen:
        bad += 1
    print(f"SUMMARY dut={a.dut} runs={len(results)} unexpected={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
