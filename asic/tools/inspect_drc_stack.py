"""Read stack of only our exact active NPU DRC process, then detach/resume."""
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parents[1]
expected = "in_gds=" + str(HERE / "build/npu_asic_top.gds")
targets = []
for proc in Path("/proc").iterdir():
    if not proc.name.isdigit():
        continue
    try:
        args = (proc / "cmdline").read_bytes().split(b"\0")
        if expected.encode() in args and any(b"FreePDK45.lydrc" in arg for arg in args):
            targets.append(int(proc.name))
    except (OSError, PermissionError):
        pass
if len(targets) != 1:
    raise RuntimeError("Expected exactly one matching NPU DRC process: " + str(targets))
runtime = HERE / "toolchain/debug_runtime/root"
env = dict(os.environ)
env["LD_LIBRARY_PATH"] = ":".join(map(str, [runtime / "usr/lib/x86_64-linux-gnu", runtime / "lib/x86_64-linux-gnu"]))
env["DEBUGINFOD_URLS"] = ""
args = [str(runtime / "usr/bin/gdb"), "-nx", "-nh", "--batch",
        "-iex", "set auto-load off", "-ex", "set pagination off", "-p", str(targets[0]),
        "-ex", "thread apply all bt 60", "-ex", "detach"]
result = subprocess.run(args, capture_output=True, text=True, env=env, timeout=60)
(HERE / "reports/drc_stack.txt").write_text(result.stdout + result.stderr)
print((result.stdout + result.stderr)[-12000:])
raise SystemExit(result.returncode)
