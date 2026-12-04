"""Shared simulation compilation, execution, and strict log verification for Phase C sysqual.

Enforces:
  - TEMP/TMP redirected to the D:-drive build/worktree output directory
  - At most 2 concurrent simulator/build jobs
  - Strict failure on: nonzero simulator exit, missing PASS marker, incomplete job metrics,
    any SVA/assertion/runtime error, or failed/missing QuestaSim SVA/X-check summaries.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PKG = ROOT / "p3" / "05_cifar10_vgu"
ZB = ROOT / "fpga" / "zedboard"

sys.path.insert(0, str(PKG / "qual"))
from layer_cosim import to_wsl  # noqa: E402

SYSQUAL_COLS = (
    "total rd_a rd_b comp ol_a ol_b collect wr wg_row_dma "
    "bytes_a bytes_b bytes_c win_a win_b win_c actions aw_bursts"
).split()

MAX_SIM_JOBS = 2

ASSERT_PATTERNS = (
    re.compile(r"%Error:[^\n]*Assertion\s+(?:failed|error)\b", re.IGNORECASE),
    re.compile(r"\*\*\s*Error:[^\n]*Assertion\s+(?:failed|error)\b", re.IGNORECASE),
    re.compile(r"\bSVA_FAILS=[1-9]\d*\b"),
    re.compile(r"\bXCHECK\s+FAIL\b"),
    re.compile(r"\bNEG_CTRL_ASSERT\b"),
)

GENERAL_ERROR_PATTERNS = (
    re.compile(r"%Error\b"),
    re.compile(r"\*\*\s*(?:Error|Fatal)\b"),
    re.compile(r"\bErrors:\s*[1-9]\d*\b"),
    re.compile(r"\bFatal:"),
)


class SimFailure(RuntimeError):
    """Structured simulation failure with machine-checkable failure class."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def pack_b_only(b, m):
    """ABI 1.0 tile layout for B replicated across MT spatial row tiles."""
    k, n = b.shape
    mt, nt, q = -(-m // 8), -(-n // 8), -(-k // 64)
    bp = np.zeros((q * 64, nt * 8), np.int8)
    bp[:k, :n] = b
    bt = bp.reshape(q, 64, nt, 8).transpose(2, 0, 1, 3)
    bt = np.broadcast_to(bt[None], (mt, nt, q, 64, 8))
    return np.ascontiguousarray(bt).tobytes()


def pack_wg_geom(w, h, cin, pad):
    return (w & 0xFF) | ((h & 0xFF) << 8) | ((cin & 0xFF) << 16) | ((pad & 1) << 24)


def pack_pk_geom(wout, hout, op=0):
    return (wout & 0xFF) | ((hout & 0xFF) << 8) | ((op & 0x3) << 16)


def make_tool_env(base_dir):
    tmp = Path(base_dir).resolve() / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["TEMP"] = str(tmp)
    env["TMP"] = str(tmp)
    return env


def rtl_sources(sim="verilator"):
    rtl = sorted((ZB / "rtl").glob("*.sv")) + [ZB / "rtl" / "zedboard_npu_subsys_v.v"]
    srcs = rtl + [
        ROOT / "p4" / "assertions" / "npu_assertions.sv",
        ZB / "sim" / "cnn_postproc_properties.sv",
        HERE / "pk_sysqual_tb.sv",
    ]
    if sim == "questa":
        srcs.append(HERE / "pk_sysqual_xcheck.sv")
    return srcs


def sim_path(path, sim):
    p = Path(path).resolve()
    if sim == "verilator" and os.name == "nt":
        return to_wsl(p)
    return p.as_posix()


def run_cmd(cmd, cwd, log, env=None):
    t0 = time.time()
    with Path(log).open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
    return r.returncode, time.time() - t0


def compile_sim(sim, out, single_bank=False):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = make_tool_env(out)
    srcs = rtl_sources(sim=sim)

    if sim == "questa":
        rc, _ = run_cmd(["vlib", "work"], out, out / "vlib.log", env=env)
        if rc:
            raise SimFailure("compile_error", f"vlib failed (rc={rc}), see {out / 'vlib.log'}")
        defs = ["+define+PK_SINGLE_BANK"] if single_bank else []
        rc, secs = run_cmd(["vlog", "-sv", "-timescale", "1ns/1ps", *defs, *srcs], out, out / "compile.log", env=env)
        clog = (out / "compile.log").read_text(encoding="utf-8", errors="replace")
        if rc or re.search(r"\bErrors:\s*[1-9]", clog):
            raise SimFailure("compile_error", f"vlog failed (rc={rc}), see {out / 'compile.log'}")
        ver = subprocess.check_output(["vsim", "-version"], text=True, env=env).strip()
        return {
            "sim": "questa",
            "work": out,
            "single_bank": single_bank,
            "version": ver,
            "compile_s": round(secs, 2),
        }

    if single_bank:
        raise ValueError("ENABLE_PINGPONG=0 via defparam requires sim='questa' (Verilator rejects multi-dot defparam)")

    obj = out / "obj"
    obj.mkdir(parents=True, exist_ok=True)
    wsrcs = [sim_path(s, "verilator") for s in srcs]
    mdir = sim_path(obj, "verilator")
    build = [
        "verilator", "--binary", "--timing", "--timescale", "1ns/1ps", "--assert",
        "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "pk_sysqual_tb",
        "--Mdir", mdir, "-o", "pk_sysqual_tb", "-j", str(MAX_SIM_JOBS), *wsrcs,
    ]
    cmd = (["wsl", "-e", *build] if os.name == "nt" else build)
    rc, secs = run_cmd(cmd, out, out / "compile.log", env=env)
    if rc or not (obj / "pk_sysqual_tb").exists():
        raise SimFailure("compile_error", f"verilator compile failed (rc={rc}), see {out / 'compile.log'}")
    ver_cmd = (["wsl", "-e", "verilator", "--version"] if os.name == "nt" else ["verilator", "--version"])
    ver = subprocess.check_output(ver_cmd, text=True, env=env).strip()
    return {
        "sim": "verilator",
        "exe": obj / "pk_sysqual_tb",
        "work": out,
        "single_bank": False,
        "version": ver,
        "compile_s": round(secs, 2),
    }


def check_sim_log(rc, text, sim, log_file, expect_xcheck=False):
    """Strictly verify assertion cleanliness, exit code, and PASS/SVA/XCHECK markers."""
    for pat in ASSERT_PATTERNS:
        m = pat.search(text)
        if m:
            raise SimFailure("assertion_failure", f"assertion matched ({m.group(0)!r}), see {log_file}")
    if rc != 0:
        raise SimFailure("nonzero_exit", f"simulator exited nonzero (rc={rc}), see {log_file}")
    for pat in GENERAL_ERROR_PATTERNS:
        m = pat.search(text)
        if m:
            raise SimFailure("assertion_failure", f"simulator error matched ({m.group(0)!r}), see {log_file}")
    if "PASS pk_sysqual_tb:" not in text:
        raise SimFailure("missing_marker", f"missing 'PASS pk_sysqual_tb:' marker, see {log_file}")
    sva_total = None
    xcheck_cycles = None
    if sim == "questa":
        mt = re.search(r"SVA_TOTAL=(\d+)", text)
        mf = re.search(r"SVA_FAILS=(\d+)", text)
        if not mt or not mf:
            raise SimFailure("missing_marker", f"missing Questa SVA summary lines, see {log_file}")
        sva_total = int(mt.group(1))
        if int(mf.group(1)) != 0:
            raise SimFailure("assertion_failure", f"Questa SVA_FAILS={mf.group(1)}, see {log_file}")
        if expect_xcheck:
            mx = re.search(r"XCHECK PASS:\s*0 X/Z events over\s+(\d+)\s+checked cycles", text)
            if not mx:
                raise SimFailure("missing_marker", f"missing 'XCHECK PASS' summary, see {log_file}")
            xcheck_cycles = int(mx.group(1))
    return {"sva_total": sva_total, "xcheck_cycles": xcheck_cycles}


def run_sim_jobs(sim_info, jobs_file, log_file, stall=False, extra_plusargs=()):
    sim = sim_info["sim"]
    env = make_tool_env(sim_info["work"])
    plus = []
    if jobs_file is not None:
        plus.append("+JOBS=" + sim_path(jobs_file, sim))
    if stall:
        plus.append("+STALL")
    plus.extend(extra_plusargs)

    if sim == "questa":
        do_file = Path(log_file).with_suffix(".do")
        do_file.write_text(
            "onerror {quit -code 1 -force}\n"
            "run -all\n"
            "set rstat [string tolower [runStatus -full]]\n"
            "set sva_fails [assertion count -fails -recursive /pk_sysqual_tb/*]\n"
            "set sva_total 0\n"
            "foreach line [split [assertion report -recursive /pk_sysqual_tb/*] \"\\n\"] {\n"
            "  if {[string match \"/pk_sysqual_tb/*\" [string trim $line]]} {incr sva_total}\n"
            "}\n"
            "echo \"SVA_TOTAL=$sva_total\"\n"
            "echo \"SVA_FAILS=$sva_fails\"\n"
            "quit -sim\n"
            "if {$sva_fails != 0} {quit -code 1 -force}\n"
            "if {![string match \"*finish*\" $rstat]} {quit -code 2 -force}\n"
            "quit -code 0 -force\n",
            encoding="utf-8",
        )
        cmd = [
            "vsim", "-c", "-assertdebug", "-onfinish", "stop", "-voptargs=+acc",
            "work.pk_sysqual_tb", "work.pk_sysqual_xcheck", *plus,
            "-do", str(do_file),
        ]
        rc, secs = run_cmd(cmd, sim_info["work"], log_file, env=env)
    else:
        exe = sim_path(sim_info["exe"], "verilator")
        run = [exe, *plus]
        cmd = (["wsl", "-e", *run] if os.name == "nt" else run)
        cwd = Path(jobs_file).parent if jobs_file is not None else Path(log_file).parent
        rc, secs = run_cmd(cmd, cwd, log_file, env=env)

    text = Path(log_file).read_text(encoding="utf-8", errors="replace")
    meta = check_sim_log(rc, text, sim, log_file, expect_xcheck=(sim == "questa"))

    metrics = {}
    for line in text.splitlines():
        s = line[2:].strip() if line.startswith("# ") else line.strip()
        if s.startswith("SYSQUAL "):
            parts = s.split()
            tag = parts[1]
            vals = [int(x) for x in parts[2:]]
            metrics[tag] = dict(zip(SYSQUAL_COLS, vals, strict=True))
    return secs, metrics, meta


def run_sim_jobs_parallel(sim_info, lines, folder, stall=False, workers=1):
    folder = Path(folder)
    jobs = folder / "jobs.txt"
    jobs.write_text("".join(lines), encoding="utf-8")
    capped = max(1, min(workers, MAX_SIM_JOBS, len(lines))) if sim_info["sim"] == "verilator" else 1
    if capped == 1:
        return run_sim_jobs(sim_info, jobs, folder / "sim.log", stall=stall)
    chunks = [lines[i::capped] for i in range(capped)]
    chunk_jobs = []
    for k, ch in enumerate(chunks):
        jf = folder / f"jobs_w{k}.txt"
        jf.write_text("".join(ch), encoding="utf-8")
        chunk_jobs.append((jf, folder / f"sim_w{k}.log"))
    t0 = time.time()
    merged = {}
    meta_last = {}
    with ThreadPoolExecutor(max_workers=capped) as pool:
        futs = [pool.submit(run_sim_jobs, sim_info, jf, lf, stall) for jf, lf in chunk_jobs]
        for fut in futs:
            _, m, meta_last = fut.result()
            merged.update(m)
    return time.time() - t0, merged, meta_last
