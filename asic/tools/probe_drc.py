"""Negative control: ensure the pinned deck detects a deliberately thin wire."""
from pathlib import Path
import subprocess
import sys
import argparse
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, BUILD, REPORTS
from streamout import layout_environment
sys.path.insert(0, str(HERE / "toolchain/python_layout"))
import klayout.db as db

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--deck", type=Path)
parser.add_argument("--name", default="drc_negative_control")
cli = parser.parse_args()

layout = db.Layout()
layout.dbu = 0.001
cell = layout.create_cell("DELIBERATE_DRC_VIOLATION")
cell.shapes(layout.layer(11, 0)).insert(db.Box(0, 0, 1000, 10))
gds = BUILD / "deliberate_drc_violation.gds"
layout.write(str(gds))
report = REPORTS / (cli.name + ".lyrdb")
binary = HERE / "toolchain/layout_native/root/usr/lib/klayout/klayout"
deck = (cli.deck.resolve() if cli.deck else
        HERE / "toolchain/layout_assets/platforms/nangate45/drc/FreePDK45.lydrc")
command_args = [str(binary), "-b", "-rd", "in_gds=" + str(gds), "-rd", "report_file=" + str(report), "-r", str(deck)]
result = subprocess.run(command_args, env=layout_environment(), capture_output=True, text=True, timeout=120)
(REPORTS / (cli.name + ".log")).write_text(result.stdout + result.stderr)
if result.returncode:
    print(result.stdout[-1000:], result.stderr[-2000:])
    raise SystemExit(result.returncode)
markers = len(ET.parse(report).findall(".//items/item"))
if markers == 0:
    raise RuntimeError("DRC negative control was not detected")
print("DRC negative control detected:", markers, "markers (test fixture, not NPU)")
