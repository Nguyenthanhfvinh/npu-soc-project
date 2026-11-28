"""Inspect the actual streamed ANTENNA_X1 GDS geometry by layer."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "asic/toolchain/python_layout"))
import klayout.db as db

layout = db.Layout()
gds = root / "asic/toolchain/layout_assets/platforms/nangate45/gds/NangateOpenCellLibrary.gds"
layout.read(str(gds))
cell = layout.cell("ANTENNA_X1")
if cell is None:
    raise SystemExit("ANTENNA_X1 is absent from streamed GDS")
print("cell", cell.name, "dbu_um", layout.dbu, "bbox_dbu", cell.bbox())
for layer_num in range(1, 31):
    layer_index = layout.find_layer(layer_num, 0)
    if layer_index is None:
        continue
    shapes = cell.shapes(layer_index)
    if shapes.is_empty():
        continue
    region = db.Region(shapes)
    print("layer", layer_num, 0, "shape_count", shapes.size(),
          "area_um2", region.area() * layout.dbu * layout.dbu,
          "bbox_dbu", region.bbox())

active = db.Region(cell.shapes(layout.find_layer(1, 0)))
nwell = db.Region(cell.shapes(layout.find_layer(3, 0)))
nplus = db.Region(cell.shapes(layout.find_layer(4, 0)))
diode = nplus & active - nwell
print("FreePDK45 diode geometry nplus&active-nwell area_um2",
      diode.area() * layout.dbu * layout.dbu, "polygons", diode.count())
