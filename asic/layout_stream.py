"""KLayout batch worker: merge routed DEF with actual Nangate cell GDS.

Uses the same top-only merge/check procedure as ORFS util/def2stream.py.
This checks stream integrity only; it does not perform DRC or LVS.
"""
import json
from pathlib import Path
import klayout.db as pya

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
assets = HERE / "toolchain/layout_assets/platforms/nangate45"
platform = HERE / "platform/nangate45"
technology = pya.Technology()
technology.load(str(assets / "FreePDK45.lyt"))
options = technology.load_layout_options
options.lefdef_config.lef_files = [str(platform / "lef/NangateOpenCellLibrary.tech.lef"),
                                 str(platform / "lef/NangateOpenCellLibrary.macro.mod.lef")]
main = pya.Layout()
main.read(str(BUILD / "routed.def"), options)
top_index = main.cell("npu_asic_top").cell_index()
for cell in main.each_cell():
    if cell.cell_index() != top_index and not cell.name.startswith("VIA_") and not cell.name.endswith("_DEF_FILL"):
        cell.clear()
main.read(str(assets / "gds/NangateOpenCellLibrary.gds"))
layout = pya.Layout()
layout.dbu = main.dbu
top = layout.create_cell("npu_asic_top")
top.copy_tree(main.cell("npu_asic_top"))
empty = [cell.name for cell in layout.each_cell() if cell.is_empty()]
orphans = [cell.name for cell in layout.each_cell() if cell.name != top.name and cell.parent_cells() == 0]
if empty or orphans:
    raise RuntimeError("Invalid stream: " + json.dumps({"empty_cells": empty, "orphan_cells": orphans}))
output = BUILD / "npu_asic_top.gds"
layout.write(str(output))
verify = pya.Layout()
verify.read(str(output))
if len(verify.top_cells()) != 1 or verify.top_cell().name != "npu_asic_top":
    raise RuntimeError("GDS readback top mismatch")
box = verify.top_cell().dbbox()
metrics = {"top": verify.top_cell().name, "cells": verify.cells(),
           "bbox_um": [box.left, box.bottom, box.right, box.top],
           "empty_cells": empty, "orphan_cells": orphans,
           "scope": "Routed DEF plus real Nangate45 cell GDS; stream/readback integrity only, no DRC/LVS"}
(HERE / "reports/stream_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
print(json.dumps(metrics))
