"""Run and reverify the two supplemental Gate 4 replays in fresh local ledgers."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import mutate
from mutation_cases import CASES, apply
from qualification_evidence import git, save_ledger, sha256, verify_transcript
from run_qualification import JOB, ROOT, runner

ARCHIVE = ROOT / "obj_dir/c3-p76"
SMOKE = ARCHIVE / "r4-final/replay/smoke"
VARIANT = "M15_gap_release"
QUESTA_LOG = ARCHIVE / f"r4-audit3/mutation-logs/questa/{VARIANT}/smoke.log"
QUESTA_SHA = "dd72e6aff202fc10b1a86e069c9626ecc236b2648a4f61a6c7733993f67b30e2"
B3 = "53e91deadffd44bef7869e45433a40fc8613c575"
B3_FILES = ("golden.py", "dv/oracle/wg_oracle.py", "dv/run_dv.py", "dv/run_subsystem.py",
            "dv/replay_subsystem.py", "dv/adapter/wg_dut_adapter.sv",
            "dv/tb/wg_props.sv", "dv/tb/wg_tb_top.sv")
BASE = "8c2b459"
LIMIT = 600


def require(condition, message):
    if not condition:
        raise ValueError(message)


def room(folder):
    mutate.ram()
    require(shutil.disk_usage(folder).free >= 15 * 1024**3, "disk reserve")


def command(args, cwd, log, timeout=None):
    room(cwd)
    with log.open("xb") as stream:
        start = time.monotonic()
        code = subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                              timeout=timeout).returncode
    return code, round(time.monotonic() - start, 2)


def selected():
    require(sha256(QUESTA_LOG) == QUESTA_SHA, "original Questa transcript changed")
    records = JOB.findall(QUESTA_LOG.read_text(encoding="utf-8"))
    manifest = json.loads((SMOKE / "manifest.json").read_text(encoding="utf-8"))
    ok, detail = runner.verify_fixtures_on_disk(SMOKE, manifest, "smoke")
    require(ok, detail)
    require([(int(i), name) for i, name, _ in records] ==
            list(enumerate(r["name"] for r in manifest["records"])), "original ticket order")
    names = [name for _, name, verdict in records if verdict == "FAIL"]
    require(len(set(names)) == len(names) == 135, "unexpected Questa failing jobs")
    return names


def selected_job(name, names, original_order):
    """Preserve the target job of each cross-job comparison when the shard is indexed from zero."""
    source = (SMOKE / name / "job.txt").read_bytes()

    def reindex(match):
        original = int(match[1], 16)
        peer = original_order[original]
        require(peer in names and names.index(peer) < names.index(name), "missing predecessor: " + peer)
        return b"cmp_with " + format(names.index(peer), "x").encode("ascii")

    return re.sub(rb"(?m)^cmp_with ([0-9a-fA-F]+)(?=\r?$)", reindex, source)


def check_view(view, names, original_order):
    require((view / "campaign.txt").read_text(encoding="utf-8").splitlines() == names,
            "selected campaign changed")
    require(sha256(view / "required_bins.txt") == sha256(SMOKE / "required_bins.txt"),
            "coverage list changed")
    for name in names:
        for file in runner.FIXTURE_FILE_MAP.values():
            expected = (selected_job(name, names, original_order) if file == "job.txt"
                        else (SMOKE / name / file).read_bytes())
            require((view / name / file).read_bytes() == expected, name + "/" + file)


def gap_row(folder, kind, names, code, elapsed):
    work = folder / kind
    log = work / "run.log"
    output = log.read_text(encoding="utf-8", errors="replace")
    require(output.startswith("C3 TB: VEC=../selected SEED=1 BP=0\n"), "unexpected replay arguments")
    marks = [m[1] for line in output.splitlines() if (m := runner.MARKER_RE.fullmatch(line.strip()))]
    rows = JOB.findall(output)
    require([(int(i), name) for i, name, _ in rows] == list(enumerate(names[:len(rows)])),
            "wrong Verilator job selection")
    marker = runner.COUNTERS_RE.fullmatch(marks[0]) if len(marks) == 1 else None
    complete = (code == 0 and "Verilog $finish" in output and marker and len(rows) == int(marker[1]) == len(names)
                and marker.groups()[-2:] == ("1", "0")
                and int(marker[2]) == sum(v == "FAIL" for _, _, v in rows))
    clean = (complete and marks[0].startswith("C3_RESULT PASS ") and
             tuple(map(int, marker.groups()[1:4])) == (0, 0, 0) and
             not re.search(r"\bDUT_ASSERT\b|\bSVA_FAIL\b", output))
    row = {"sim": "verilator", "native_exit": code, "markers": marks, "verdict": "UNRESOLVED",
           "log": f"{kind}/run.log"}
    verify_transcript(output, row)
    verdict, named = mutate.classify(output, row, CASES[VARIANT][1])
    if kind == "clean":
        verdict = "PASS" if clean else "CONTROL_FAIL"
    elif not (complete and verdict == "KILLED" and any(map(int, marker.groups()[1:4]))):
        verdict = "UNRESOLVED"
    _, sources = mutate.production_sources()
    expected = sources if kind == "clean" else apply(sources, VARIANT)
    require(all((work / "rtl" / f).read_text(encoding="utf-8") == s for f, s in expected.items()),
            "scratch source differs from recorded polarity")
    return dict(row, verdict=verdict, named=named, id=VARIANT, polarity=kind, seconds=elapsed,
                pin="4da1d20", dv=BASE, bank="pingpong", seed=1, bp=0, watchdog_s=LIMIT,
                selected=len(names), completed=len(rows), log_sha256=sha256(log),
                selected_sha256=sha256(folder / "selected/campaign.txt"), questa_log_sha256=QUESTA_SHA,
                source_sha256=mutate.fingerprint(expected), binary_sha256=sha256(work / "vl/pk_tb"),
                compile_sha256=sha256(work / "compile.log"))


def gap(folder, verify):
    names = selected()
    original_order = (SMOKE / "campaign.txt").read_text(encoding="utf-8").splitlines()
    view = folder / "selected"
    ledger = folder / "gap.jsonl"
    if not verify:
        view.mkdir()
        (view / "campaign.txt").write_bytes(("\n".join(names) + "\n").encode("utf-8"))
        shutil.copyfile(SMOKE / "required_bins.txt", view / "required_bins.txt")
        for name in names:
            shutil.copytree(SMOKE / name, view / name)
            (view / name / "job.txt").write_bytes(selected_job(name, names, original_order))
    check_view(view, names, original_order)
    files, original = mutate.production_sources()
    rows = []
    for index, kind in enumerate(("clean", "mutant")):
        work = folder / kind
        if verify:
            saved = load_rows(ledger, 2)[index]
            code, elapsed = saved["native_exit"], saved["seconds"]
        else:
            (work / "rtl").mkdir(parents=True)
            sources = original if kind == "clean" else apply(original, VARIANT)
            for filename, source in sources.items():
                (work / "rtl" / filename).write_text(source, encoding="utf-8")
            paths = [work / "rtl" / p.name if p.name in sources else p for p in files]
            build = ["wsl", "--cd", runner.wsl_path(work), "-e", "verilator", "--binary", "--timing",
                     "--assert", "-j", "1", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module",
                     "pk_tb_top", "-Mdir", "vl", "-o", "pk_tb", "-MAKEFLAGS", "OPT_FAST=-O1 OPT_SLOW=-O0",
                     *map(runner.wsl_path, [*paths, *runner.TB])]
            result, _ = command(build, work, work / "compile.log")
            require(result == 0, f"{kind} compilation failed")
            args = ["wsl", "--cd", runner.wsl_path(work), "-e", "timeout", "600s", "./vl/pk_tb",
                    "+VEC=../selected", "+SEED=1", "+BP=0", "+CHECK_BIND"]
            code, elapsed = command(args, work, work / "run.log", LIMIT + 15)
        row = gap_row(folder, kind, names, code, elapsed)
        print(kind, row["verdict"], row["markers"], row["named"], elapsed, flush=True)
        if verify:
            require(row == saved, "gap ledger mismatch")
        rows.append(row)
        require(kind != "clean" or row["verdict"] == "PASS", "clean control failed")
    require(rows[0]["binary_sha256"] != rows[1]["binary_sha256"], "identical clean and mutant executables")
    if not verify:
        save_ledger(ledger, rows)


def load_rows(path, count):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    require(len(rows) == count, f"incomplete {path.name}")
    return rows


def tme(folder, verify):
    work = folder / "tme"
    src = work / "b3"
    ledger = folder / "tme.jsonl"
    if not verify:
        work.mkdir()
    for name in B3_FILES:
        blob = git(ROOT, "show", f"{B3}:p3/08_window_gen/{name}")
        path = src / name
        if not verify:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
        require(path.read_bytes() == blob, f"B3 input {name}")
    if not verify:
        subprocess.run([sys.executable, "-B", "-c",
                        "from replay_subsystem import supplemental; from pathlib import Path; "
                        "import sys; supplemental(Path(sys.argv[1]), 'tme')", str(work)],
                       cwd=src / "dv", check=True)
        files, _ = mutate.production_sources()
        files = [path for path in files if path.name != "pk_dut_adapter.sv"]
        files += [src / name for name in B3_FILES if name.endswith(".sv")]
        require(command(["vlib", "work"], work, work / "vlib.log")[0] == 0, "vlib")
        require(command(["vlog", "-sv", *map(str, files)], work, work / "compile.log")[0] == 0, "vlog")
        scope = "/wg_tb_top/dut/u_subsys"
        script = (f"onerror {{quit -code 1}}; vcd file pk.vcd; vcd add /wg_tb_top/rstn "
                  f"{scope}/opt_pk_en {scope}/u_npu_wrapper/core/csr_pk_en; run -all; "
                  "vcd flush; quit -code 0")
        code, elapsed = command(["vsim", "-c", "-voptargs=+acc", "-onfinish", "stop",
                                 "wg_tb_top", "+VEC=tme", "+SEED=1", "+BP=1", "-do", script],
                                work, work / "run.log", LIMIT)
    else:
        saved = load_rows(ledger, 1)[0]
        code, elapsed = saved["native_exit"], saved["seconds"]
    output = (work / "run.log").read_text(encoding="utf-8")
    marker = re.findall(r"(?m)^# (B3_RESULT [^\n]+)", output)
    wait = re.findall(r"(?m)^# B3_TME_WAIT (\d+)$", output)
    hits = re.findall(r"(?m)^# B3_READY_WITNESS tme_r=(\d+) tme_b=(\d+) ", output)
    require(code == 0 and len(marker) == len(wait) == len(hits) == 1 and
            re.fullmatch(r"B3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0 "
                         r"sva_unexercised=\d+ cov=\d+/\d+ seed=1 bp=1 pp=1", marker[0]) and
            int(wait[0]) > 0 and min(map(int, hits[0])) > 0 and
            re.search(r"\[job 0 tme/wg_tme\] PASS \(0 errors,", output) and
            not re.search(r"(?m)^# \*\* (?:Fatal|Error):", output), "TME contention result")
    vcd = (work / "pk.vcd").read_text(encoding="utf-8")
    refs = {name: symbol for symbol, name in re.findall(r"\$var \w+\s+1\s+(\S+)\s+(\w+)\s+\$end", vcd)}
    reset = refs["rstn"]
    states = {}
    pk = [refs["opt_pk_en"], refs["csr_pk_en"]]
    active = False
    for line in [*vcd.splitlines(), "#end"]:
        if line.startswith("#") and states.get(reset) == "1":
            active = True
            require(all(states.get(key) == "0" for key in pk), "pool enabled after reset")
        elif line and line[0] in "01xXzZ":
            states[line[1:]] = line[0]
    require(active, "reset never released in capture")
    fixtures = {p.relative_to(work).as_posix(): sha256(p) for p in (work / "tme").rglob("*") if p.is_file()}
    row = dict(id="wg_tme", sim="questa", pin="4da1d20", b3=B3, native_exit=code, seconds=elapsed,
               markers=marker, verdict="PASS", seed=1, bp=1, bank="pingpong", pool_enable=[0, 0],
               wait_cycles=int(wait[0]), tme_r=int(hits[0][0]), tme_b=int(hits[0][1]),
               log_sha256=sha256(work / "run.log"), vcd_sha256=sha256(work / "pk.vcd"),
               compile_sha256=sha256(work / "compile.log"), fixtures=fixtures)
    if verify:
        require(row == saved, "TME ledger mismatch")
    else:
        save_ledger(ledger, [row])
    print(marker[0], "wait", wait[0], "R/B", hits[0], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["gap", "tme"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--recorded", type=Path, help="compare the verified local ledger to the published ledger")
    args = parser.parse_args()
    folder = args.folder.resolve()
    require(folder.drive.upper() == "D:" and ROOT / "obj_dir" in folder.parents and
            not folder.is_relative_to(ARCHIVE), "use a fresh ignored build directory")
    require(not git(ROOT, "diff", "--name-only", "4da1d20", "--", "fpga/zedboard/rtl",
                    "p4/assertions/npu_assertions.sv"), "production pin")
    require(not git(ROOT, "diff", "--name-only", BASE, "--", "p3/09_pool_pack/dv",
                    ":(exclude)**/gate4_replay.py"), "DV baseline changed")
    if args.recorded and not args.verify:
        parser.error("--recorded requires --verify")
    if not args.verify:
        folder.mkdir(parents=True, exist_ok=True)
        require(not (folder / (args.case + ".jsonl")).exists(), "ledger already exists")
        temp = folder / "temp"
        temp.mkdir(exist_ok=True)
        os.environ.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
                          WSLENV=os.environ.get("WSLENV", "").strip(":") + ":TMPDIR/p")
    (gap if args.case == "gap" else tme)(folder, args.verify)
    if args.recorded:
        count = 2 if args.case == "gap" else 1
        require(load_rows(args.recorded, count) == load_rows(folder / (args.case + ".jsonl"), count),
                "published ledger differs from local evidence")


if __name__ == "__main__":
    main()
