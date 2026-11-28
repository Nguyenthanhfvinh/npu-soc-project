"""Inspect command syntax of the exact pinned OpenROAD/OpenSTA executable."""
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, BUILD
from physical import tool_env
script = BUILD / "command_help.tcl"
script.write_text("help report_checks\nhelp extract_parasitics\nhelp report_check_types\nexit\n")
result = subprocess.run([str(HERE / "toolchain/openroad/usr/bin/openroad"), "-exit", str(script)],
                        env=tool_env(), capture_output=True, text=True)
print(result.stdout, result.stderr)
raise SystemExit(result.returncode)
