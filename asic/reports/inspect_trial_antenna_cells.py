"""Check whether trial GDS retains ANTENNA_X1 contacts and DEF instances."""
from pathlib import Path
import klayout.db as db

HERE = Path(__file__).resolve().parents[1]
for name, path in (("library", HERE / "toolchain/layout_assets/platforms/nangate45/gds/NangateOpenCellLibrary.gds"),
                   ("trial", HERE / "reports/antenna_diode_trial.gds")):
    layout = db.Layout()
    layout.read(str(path))
    cell = layout.cell("ANTENNA_X1")
    top = layout.cell("npu_asic_top") if name == "trial" else None
    if cell is None:
        print(name, "ANTENNA_X1 MISSING")
        continue
    active = db.Region(cell.shapes(layout.find_layer(1, 0)))
    nwell = db.Region(cell.shapes(layout.find_layer(3, 0)))
    nplus = db.Region(cell.shapes(layout.find_layer(4, 0)))
    contact = db.Region(cell.shapes(layout.find_layer(10, 0)))
    metal1 = db.Region(cell.shapes(layout.find_layer(11, 0)))
    diode = nplus & active - nwell
    print(name, "cell_layers", [(n, cell.shapes(layout.find_layer(n, 0)).size()) for n in (1, 2, 3, 4, 5, 10, 11)],
          "diode_area_um2", diode.area() * layout.dbu**2,
          "diode_cont_overlap_um2", (diode & contact).area() * layout.dbu**2,
          "cont_m1_overlap_um2", (contact & metal1).area() * layout.dbu**2)
    if top:
        insts = [inst for inst in top.each_inst() if layout.cell(inst.cell_index).name == "ANTENNA_X1"]
        print(name, "antenna_instances", len(insts), "first", insts[0].bbox() if insts else None)
