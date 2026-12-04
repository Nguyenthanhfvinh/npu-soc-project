"""Run the unchanged peer assertions with a Verilator command adapter."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest

from ready_controls import ram
from run_qualification import DV as dv, ROOT, runner

base = Path(sys.argv[1]).resolve()
if ROOT / "obj_dir" not in base.parents:
    raise ValueError("build must be in obj_dir")
for directory in ("temp", "ccache"):
    (base / directory).mkdir(parents=True, exist_ok=True)

source = dv / "tests/test_high_controls.py"
spec = importlib.util.spec_from_file_location("peer_controls", source)
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

scratch = str(base / "temp")
os.environ.update(TEMP=scratch, TMP=scratch, TMPDIR=scratch,
                  CCACHE_DIR=str(base / "ccache"), CCACHE_MAXSIZE="3G",
                  WSLENV=os.environ.get("WSLENV", "").strip(":")
                  + ":TMPDIR/p:CCACHE_DIR/p:CCACHE_MAXSIZE")

def sh(cmd, cwd, timeout=60):
    ram()
    cwd = Path(cwd).resolve()
    prefix = ["wsl", "--cd", runner.wsl_path(cwd), "-e"]
    if cmd[0] == "vlib":
        return 0, ""
    if cmd[0] == "vlog":
        flags = [x for x in cmd if x.startswith("+define+")]
        sources = [runner.wsl_path(x) for x in cmd if x.endswith(".sv")]
        launch = prefix + ["verilator", "--binary", "--timing", "--assert", "-j", "1",
                           "-Wno-fatal", "-Wno-lint", "-Wno-style",
                           "-MAKEFLAGS", "OBJCACHE=ccache OPT_FAST=-O0 OPT_SLOW=-O0",
                           "--top-module", "pk_tb_top", "-Mdir", "verilator", "-o", "pk_tb",
                           *flags, *sources]
        timeout = 600
    elif cmd[0] == "vsim":
        launch = prefix + ["sh", "-c", 'ulimit -c 0; exec "$@"', "peer",
                           "timeout", str(timeout), "verilator/pk_tb",
                           *[x for x in cmd if x.startswith("+")]]
    else:
        raise ValueError(cmd[0])
    proc = subprocess.run(launch, cwd=cwd, capture_output=True, timeout=timeout+15)
    log = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")
    if cmd[0] == "vlog":
        name = f"peer-verilator-{cwd.name}-compile.log"
        (base / name).write_text(log, encoding="utf-8")
        if proc.returncode == 0 and (cwd / "verilator/pk_tb").is_file():
            return 0, log + "\nErrors: 0 (adapter: native Verilator build passed and produced binary)\n"
        return proc.returncode or 1, log
    stamp = "-".join(arg.split("=", 1)[-1] for arg in cmd
                     if arg.startswith(("+VEC=", "+ONLY_JOB=", "+INJECT=")))
    stamp = stamp.replace("/", "_").replace("\\", "_")
    (base / "peer-verilator-runs").mkdir(exist_ok=True)
    count = len(list((base / "peer-verilator-runs").glob("*.log"))) + 1
    (base / "peer-verilator-runs" / f"{count:03}-{cwd.name}-{stamp}.log").write_text(log, encoding="utf-8")
    return proc.returncode, log

tests.sh = sh
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(tests))
raise SystemExit(not result.wasSuccessful())
