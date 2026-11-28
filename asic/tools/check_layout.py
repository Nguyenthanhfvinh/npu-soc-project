"""Probe the local KLayout runtime without requiring a completed layout."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from streamout import layout_environment
from common import HERE

binary = HERE / "toolchain/layout_native/root/usr/lib/klayout/klayout"
probe = HERE / "build/klayout_probe.py"
probe.write_text('import pya, json\nfrom pathlib import Path\nprint(json.dumps({"python_script": __file__, "dbu": pya.Layout().dbu}))\n')
for args in ([str(binary), "-v"], [str(binary), "-b", "-r", str(probe)]):
    result = subprocess.run(args, env=layout_environment(), capture_output=True, text=True)
    print(result.stdout, result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)
