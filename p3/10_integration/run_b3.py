"""Run the frozen B3 window-generator verification on the integrated RTL pin 4da1d20.

    python -B p3/10_integration/run_b3.py                                   # dry run: checks only
    python -B p3/10_integration/run_b3.py --stage matrix --out <fresh dir>  # one simulation stage

B3 was qualified on 94e31ee and its runners refuse any other RTL. This wrapper edits no B3 file. It
checks every input, prints every difference from the 94e31ee inputs, and only then sets
run_subsystem.PIN in its own process, so the B3 runners take their file list (with
npu_pool_pack.sv) from 4da1d20 and keep their own diff check against it. Any unexpected, missing
or changed input stops the run with a nonzero exit before a simulator starts, and the checks are
repeated after the stage. Dry run is the default; no stage runs without --stage and --out.

Stages, in order: matrix (48 cells), directed (R5 directed + R4 supplemental + controls),
burst (3-offer premature_b), formal (HP0 readiness). directed and burst need the matrix build.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DV = ROOT/"p3/08_window_gen/dv"
B3_PIN = "94e31ee88eba671ce90f81879515f04d375ecdb0"     # RTL that B3 qualified
PIN = "4da1d20c12e3284a5757608cc72ddfe12b1c003c"        # integrated RTL (WG + PK)
DV_PIN = "53e91deadffd44bef7869e45433a40fc8613c575"     # B3 files at its Gate 4 approval
EVIDENCE_TAGS = {
    "evidence/b3-rtl-pin": B3_PIN,
    "evidence/integrated-rtl-pin": PIN,
    "evidence/b3-dv-pin": DV_PIN,
}
RTL = "fpga/zedboard/rtl"
ASSERTIONS = "p4/assertions/npu_assertions.sv"
BOOK = "fpga/zedboard/spec/zedboard_postproc_csr.xlsx"
BOOK_SHEETS = {"ZED_CTRL": "xl/worksheets/sheet1.xml", "WG_B1_PROPOSAL": "xl/worksheets/sheet2.xml"}
MIN_FREE_BYTES = 15 * 2**30
ABSENT = "0"*40

# Every input that differs from 94e31ee: path -> (blob at 94e31ee, blob at 4da1d20).
EXPECTED = {
    RTL+"/m_zed_ctrl_csr.sv": ("781aa44de541eab4729d4fe47136d2805178e3e8", "fde978012c03a422bdf727a8336db319069762df"),
    RTL+"/npu_csr.sv": ("c2dec523da359e6d9475eb385b445b207114b929", "be17bd7cbafc966955e503127decd6cfde6a2dcf"),
    RTL+"/npu_platform_wrapper.sv": ("8043c24946ba952fbfced2b7b75138252431b118", "500a5c353dcdc1a9eae830b32e939c8684255892"),
    RTL+"/npu_pool_pack.sv": (ABSENT, "122d8628258d151072ac52fad442726b214fda6b"),
    RTL+"/npu_top.sv": ("44a1cf98be6366d8789c09b094c701684f936c30", "f863c9f449f5800c266e50470c28da10f0f7637c"),
    RTL+"/zedboard_npu_subsys.sv": ("68fd110a6a38398ad09d96eaf3b90b564426b2a2", "996ccac9a0e9caaa72d4c073bbbc82adfaf963b0"),
    BOOK: ("bdb53bbccfe7040d204c77ed66eb538bd98d5196", "f7d387fcf623a9cfa9172908a6af5744a102981a"),
}


class CheckError(RuntimeError):
    pass


def git(*args, raw=False):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    if r.returncode:
        raise CheckError(f"git {' '.join(args)}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout if raw else r.stdout.decode("utf-8")


def raw_diff(*args):
    rows = {}
    for line in git("diff", "--raw", "--abbrev=40", "--no-renames", "--no-ext-diff", *args).splitlines():
        meta, path = line.split("\t", 1)
        _, _, old, new, kind = meta.split()
        rows[path] = (old, new, kind)
    return rows


def require(ok, message):
    if not ok:
        raise CheckError(message)


def check_pins():
    for tag, rev in EVIDENCE_TAGS.items():
        ref = f"refs/tags/{tag}"
        try:
            commit = git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        except CheckError as exc:
            raise CheckError(
                f"{ref} is missing or cannot resolve to a commit. See p3/10_integration/EVIDENCE_REFS.md."
            ) from exc
        require(commit == rev, f"{ref} resolves to {commit}, expected {rev}")
    print(f"HEAD {git('rev-parse', 'HEAD').strip()}, RTL pin {PIN}, B3 RTL pin {B3_PIN}, B3 DV pin {DV_PIN}")


def check_worktree():
    """The simulators read the working tree: it must equal the pins, untracked files included."""
    for rev, paths in ((PIN, (RTL, ASSERTIONS, BOOK)), (DV_PIN, (str(DV.relative_to(ROOT).as_posix()),))):
        for args in ((rev,), (rev, "HEAD"), ("--cached", rev)):
            changed = raw_diff(*args, "--", *paths)
            require(not changed, f"differs from {rev[:7]} ({' '.join(args)}): {', '.join(sorted(changed))}")
    for path in (RTL, "p3/08_window_gen/dv"):
        extra = git("ls-files", "--others", "--exclude-standard", "--", path).splitlines()
        require(not extra, f"untracked files in {path}: {', '.join(extra)}")
    index = [l for l in git("ls-files", "-v", "--", RTL, ASSERTIONS, BOOK, "p3/08_window_gen").splitlines()
             if l[0].islower() or l[0] == "S"]
    require(not index, f"files hidden from git status: {', '.join(index)}")
    print(f"worktree RTL/assertions/workbook == {PIN[:7]}, B3 DV == {DV_PIN[:7]}, no untracked input")


def check_differences():
    found = raw_diff(B3_PIN, PIN, "--", RTL, ASSERTIONS, BOOK)
    stat = {}
    for line in git("diff", "--numstat", "--no-renames", "--no-ext-diff", B3_PIN, PIN, "--",
                    RTL, ASSERTIONS, BOOK).splitlines():
        add, sub, path = line.split("\t")
        stat[path] = f"+{add} -{sub}"
    print(f"Differences of the simulated inputs, {B3_PIN[:7]} -> {PIN[:7]}:")
    for path, (old, new, kind) in sorted(found.items()):
        print(f"  {kind} {path} {old[:12]} -> {new[:12]} {stat.get(path, '')}")
    require({p: v[:2] for p, v in found.items()} == EXPECTED,
            f"unexpected difference set: {sorted(set(found) ^ set(EXPECTED)) or 'blob mismatch'}")
    same = [p for p in git("ls-tree", "-r", "--name-only", PIN, RTL).splitlines()
            if p.endswith(".sv") and p not in found]
    print(f"  unchanged RTL files: {len(same)}; {ASSERTIONS}: unchanged")
    other = raw_diff(B3_PIN, "HEAD", "--", "p3/08_window_gen", "p3/05_cifar10_vgu/SPEC.md")
    print(f"Other p3/08 inputs changed {B3_PIN[:7]} -> HEAD (documents, B3 itself and qualification files): {len(other)}")
    for path, (old, new, kind) in sorted(other.items()):
        print(f"  {kind} {path} {old[:12]} -> {new[:12]}")


def module_header(text, name):
    m = re.search(rf"\bmodule\s+{name}\b.*?\)\s*;", text, re.S)
    require(m, f"module {name} not found")
    return re.sub(r"\s+", " ", m[0])


def check_binding():
    """The frozen adapter still fits: same subsystem ports, every observed name still present."""
    show = lambda rev, name: git("show", f"{rev}:{RTL}/{name}")
    require(module_header(show(B3_PIN, "zedboard_npu_subsys.sv"), "zedboard_npu_subsys") ==
            module_header(show(PIN, "zedboard_npu_subsys.sv"), "zedboard_npu_subsys"),
            "zedboard_npu_subsys ports changed")
    anchor = "npu_top #(.CSR_BASE(CSR_BASE)"
    require(show(PIN, "npu_platform_wrapper.sv").count(anchor) == 1, "single-bank parameter anchor changed")
    adapter = (DV/"adapter/wg_dut_adapter.sv").read_text(encoding="utf-8")
    scopes = (("u_subsys.u_npu_wrapper.core.csr.", "npu_csr.sv"),
              ("u_subsys.u_npu_wrapper.core.u_window_gen.", "npu_window_gen.sv"),
              ("u_subsys.u_npu_wrapper.core.", "npu_top.sv"), ("u_subsys.", "zedboard_npu_subsys.sv"))
    names = {}
    for path in set(re.findall(r"\bu_subsys\.[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", adapter)):
        scope, file = next(s for s in scopes if path.startswith(s[0]))
        names.setdefault(file, set()).add(path[len(scope):].split(".")[0])
    for file, idents in sorted(names.items()):
        text = re.sub(r"//.*|/\*.*?\*/", "", show(PIN, file))
        gone = sorted(i for i in idents if not re.search(rf"\b{i}\b", text))
        require(not gone, f"{file}: observed names missing: {gone}")
    print(f"adapter binding: ports identical, {sum(map(len, names.values()))} observed names present "
          "(elaboration itself is not checked by a dry run)")


def check_manifest():
    rows = re.findall(r"^\| `([^`]+)`(?: \(([^)]+)\))? \| `([0-9a-f]{64})` \|$",
                      (DV/"ORACLE_MANIFEST.md").read_text(encoding="utf-8"), re.M)
    require(len(rows) == 9, f"oracle manifest lists {len(rows)} sources, expected 9")
    differ = []
    for path, _, want in rows:
        data = (ROOT/path).read_bytes()
        if not path.endswith(".xlsx"):
            data = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != want:
            differ.append(path)
    require(differ == [BOOK], f"oracle sources that differ from the freeze: {differ}, expected only {BOOK}")
    old, new = (zipfile.ZipFile(io.BytesIO(git("show", f"{rev}:{BOOK}", raw=True))) for rev in (B3_PIN, PIN))
    require(hashlib.sha256(git("show", f"{B3_PIN}:{BOOK}", raw=True)).hexdigest() ==
            next(w for p, _, w in rows if p == BOOK), "workbook at the B3 pin is not the frozen one")
    for sheet, part in BOOK_SHEETS.items():
        for book in (old, new):
            require(f'name="{sheet}"' in book.read("xl/workbook.xml").decode(), f"sheet {sheet} missing")
        require(old.read(part) == new.read(part), f"workbook sheet {sheet} changed")
    added = sorted(set(re.findall(r'name="([^"]+)"', new.read("xl/workbook.xml").decode())) -
                   set(re.findall(r'name="([^"]+)"', old.read("xl/workbook.xml").decode())))
    require(added == ["PK_C1_PROPOSAL"], f"workbook sheets added: {added}")
    print(f"oracle manifest: 8/9 digests match; {BOOK} differs only by added sheet PK_C1_PROPOSAL "
          f"({', '.join(BOOK_SHEETS)} worksheet parts byte-identical)")


def check_all():
    for check in (check_pins, check_worktree, check_differences, check_binding, check_manifest):
        check()


def load_b3():
    """Import the B3 runners and point their pin at 4da1d20 in this process only."""
    sys.path[:0] = [str(DV), str(DV/"formal")]
    import run_subsystem
    require(run_subsystem.PIN == B3_PIN, "run_subsystem.PIN is not the recorded B3 pin")
    run_subsystem.PIN = PIN
    files = run_subsystem.pinned_sources()
    want = [ROOT/p for p in git("ls-tree", "-r", "--name-only", PIN, RTL).splitlines() if p.endswith(".sv")]
    require(files == want and ROOT/RTL/"npu_pool_pack.sv" in files, "pinned file list is not that of 4da1d20")
    print(f"B3 file list: {len(files)} RTL files from {PIN[:7]}, npu_pool_pack.sv included")
    return run_subsystem


def run_stage(stage, out, sim):
    import importlib
    name = dict(matrix="run_subsystem", directed="run_r5", burst="run_r5_burst", formal="check_hp0")[stage]
    module = importlib.import_module(name)
    matrix = out/"matrix"
    if stage == "matrix":
        require(not matrix.exists(), "matrix build directory exists: use a fresh --out")
        argv = ["--build-dir", str(matrix), "--sim", sim, "--jobs", "1"]
    elif stage == "formal":
        argv = ["--build-dir", str(out/"formal")]
    else:
        require((matrix/"matrix.json").is_file(), f"{stage} needs the finished matrix stage in --out")
        argv = ["--matrix", str(matrix), "--out", str(out/stage)]
        if stage == "directed":
            argv += ["--mode", "directed"]
        else:
            require((matrix/"r5_response_chain").is_dir(), "burst needs the directed stage in --out")
    if stage != "matrix":
        require(not (out/("formal" if stage == "formal" else stage)).exists(), f"{stage} output exists")
    saved, sys.argv = sys.argv, [name, *argv]
    try:
        return int(module.main() if hasattr(module, "main") else module.run(matrix, out/stage))
    finally:
        sys.argv = saved


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=("matrix", "directed", "burst", "formal"),
                        help="run one simulation stage; without it only the checks run")
    parser.add_argument("--out", type=Path, help="git-ignored build directory for the stages")
    parser.add_argument("--sim", choices=("questa", "verilator", "both"), default="both",
                        help="matrix only; the other stages use both simulators")
    args = parser.parse_args()
    if bool(args.stage) != bool(args.out):
        parser.error("--stage and --out go together")
    if args.sim != "both" and args.stage != "matrix":
        parser.error("--sim applies to the matrix stage")
    try:
        check_all()
        load_b3()
        if not args.stage:
            print("DRY RUN PASS: inputs checked, nothing simulated")
            return 0
        out = args.out.resolve()
        inside = out.is_relative_to(ROOT)
        require(not inside or subprocess.run(["git", "check-ignore", "-q", str(out)], cwd=ROOT).returncode == 0,
                "--out must be git-ignored or outside the repository")
        out.mkdir(parents=True, exist_ok=True)
        require(shutil.disk_usage(out).free >= MIN_FREE_BYTES, "less than 15 GiB free")
        (out/"tmp").mkdir(exist_ok=True)
        os.environ["TMP"] = os.environ["TEMP"] = str(out/"tmp")
        status = run_stage(args.stage, out, args.sim)
        check_all()
        print(f"B3 on {PIN[:7]} stage {args.stage}: exit {status}")
        return status
    except (CheckError, subprocess.CalledProcessError, OSError, StopIteration, KeyError) as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
