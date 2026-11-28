"""Check the locally extracted OpenROAD and report its actual dependencies."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from physical import tool_env
from common import HERE

binary = HERE / "toolchain/openroad/usr/bin/openroad"
for args in (["ldd", str(binary)], [str(binary), "-version"]):
    result = subprocess.run(args, env=tool_env(), capture_output=True, text=True)
    print(result.stdout, result.stderr, flush=True)
    if result.returncode:
        sys.exit(result.returncode)
