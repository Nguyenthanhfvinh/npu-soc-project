"""Stream and run full FreePDK45 flat DRC on the isolated diode-route trial."""
import json
import argparse
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, ROOT, BUILD, REPORTS, environment, now, save, sha
from streamout import layout_environment


def main(route_name="incremental"):
    prefix = "antenna_diode_" + route_name
    route_record_path = REPORTS / (prefix + "_trial.json")
    route_record = json.loads(route_record_path.read_text(encoding="utf-8"))
    if route_record.get("status") != "PASS_TRIAL_ONLY":
        raise RuntimeError("A complete detailed-route diode trial is required")
    trial_def = BUILD / (prefix + ".def")
    trial_gds = REPORTS / (prefix + "_trial.gds")
    trial_lyrdb = REPORTS / (prefix + "_trial.lyrdb")
    metrics_path = REPORTS / (prefix + "_trial_stream_metrics.json")
    log = REPORTS / (prefix + "_trial_stream_drc.log")
    stream_script = BUILD / (prefix + "_stream.py")
    deck = HERE / "toolchain/layout_assets/platforms/nangate45/drc/FreePDK45_flat.lydrc"
    layout_assets = HERE / "toolchain/layout_assets/platforms/nangate45"
    gds_lib = layout_assets / "gds/NangateOpenCellLibrary.gds"
    technology_file = layout_assets / "FreePDK45.lyt"
    tech_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef"
    macro_lef = HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"
    stream_lines = [
        "import json", "from pathlib import Path", "import klayout.db as pya",
        "HERE = Path(__file__).resolve().parent.parent", "BUILD = HERE / 'build'",
        "REPORTS = HERE / 'reports'", "assets = HERE / 'toolchain/layout_assets/platforms/nangate45'",
        "platform = HERE / 'platform/nangate45'", "technology = pya.Technology()",
        "technology.load(str(assets / 'FreePDK45.lyt'))", "options = technology.load_layout_options",
        "options.lefdef_config.lef_files = [str(platform / 'lef/NangateOpenCellLibrary.tech.lef'), str(platform / 'lef/NangateOpenCellLibrary.macro.mod.lef')]",
        "main = pya.Layout()", f"main.read(str(BUILD / '{prefix}.def'), options)",
        "top_index = main.cell('npu_asic_top').cell_index()",
        "for cell in main.each_cell():",
        "    if cell.cell_index() != top_index and not cell.name.startswith('VIA_') and not cell.name.endswith('_DEF_FILL'):",
        "        cell.clear()", "main.read(str(assets / 'gds/NangateOpenCellLibrary.gds'))",
        "layout = pya.Layout()", "layout.dbu = main.dbu", "top = layout.create_cell('npu_asic_top')",
        "top.copy_tree(main.cell('npu_asic_top'))",
        "empty = [c.name for c in layout.each_cell() if c.is_empty()]",
        "orphans = [c.name for c in layout.each_cell() if c.name != top.name and c.parent_cells() == 0]",
        "if empty or orphans: raise RuntimeError(json.dumps({'empty': empty, 'orphans': orphans}))",
        f"layout.write(str(REPORTS / '{prefix}_trial.gds'))",
        f"verify = pya.Layout(); verify.read(str(REPORTS / '{prefix}_trial.gds'))",
        "if len(verify.top_cells()) != 1 or verify.top_cell().name != 'npu_asic_top': raise RuntimeError('GDS top mismatch')",
        "box = verify.top_cell().dbbox()", "metrics = {'top': verify.top_cell().name, 'cells': verify.cells(), 'bbox_um': [box.left, box.bottom, box.right, box.top], 'empty_cells': empty, 'orphan_cells': orphans}",
        f"(REPORTS / '{prefix}_trial_stream_metrics.json').write_text(json.dumps(metrics, indent=2) + '\\n', encoding='utf-8')",
        "print(json.dumps(metrics))",
    ]
    stream_script.write_text("\n".join(stream_lines) + "\n", encoding="utf-8")
    python = Path(sys.executable)
    python_env = environment()
    python_env["PYTHONPATH"] = str(HERE / "toolchain/python_layout")
    layout_env = layout_environment()
    command_records = []
    inputs = {"route_record": sha(route_record_path), "trial_def": sha(trial_def),
              "deck": sha(deck), "gds_library": sha(gds_lib), "technology": sha(technology_file),
              "tech_lef": sha(tech_lef), "macro_lef": sha(macro_lef),
              "stream_helper": sha(Path(__file__)), "stream_script": sha(stream_script)}
    try:
        with log.open("w", encoding="utf-8") as out:
            stream = subprocess.run([str(python), "-B", str(stream_script)], cwd=ROOT,
                                    env=python_env, stdout=out, stderr=subprocess.STDOUT,
                                    timeout=1800)
            command_records.append({"command": "streamout_trial", "returncode": stream.returncode})
            if stream.returncode:
                raise RuntimeError("Trial streamout failed")
            binary = HERE / "toolchain/layout_native/root/usr/lib/klayout/klayout"
            drc = subprocess.run([str(binary), "-b", "-rd", "in_gds=" + str(trial_gds),
                                  "-rd", "report_file=" + str(trial_lyrdb), "-r", str(deck)],
                                 cwd=ROOT, env=layout_env, stdout=out, stderr=subprocess.STDOUT,
                                 timeout=14400)
            command_records.append({"command": "full_chip_flat_drc", "returncode": drc.returncode})
            if drc.returncode:
                raise RuntimeError("Trial DRC process failed")
        categories = Counter()
        for _, element in ET.iterparse(trial_lyrdb, events=("end",)):
            if element.tag == "item":
                categories[element.findtext("category", "UNKNOWN")] += 1
                element.clear()
        status = "PASS_TRIAL_ONLY" if sum(categories.values()) == 0 else "DRC_VIOLATIONS_TRIAL"
        result = {"status": status, "started_utc": now(), "inputs": inputs,
                  "scope": "Full-chip flat FreePDK45 DRC on isolated streamout with physical ANTENNA_X1 cells; not accepted baseline",
                  "marker_count": sum(categories.values()), "markers_by_category": dict(categories),
                  "commands": command_records, "artifacts": {}, "finished_utc": now()}
        for path in [trial_gds, trial_lyrdb, metrics_path, log, stream_script]:
            if path.exists():
                result["artifacts"][path.relative_to(ROOT).as_posix()] = sha(path)
    except Exception as exc:
        result = {"status": "FAIL_TRIAL", "started_utc": now(), "inputs": inputs,
                  "commands": command_records, "artifacts": {}, "error": str(exc),
                  "log": log.relative_to(ROOT).as_posix(), "finished_utc": now()}
        if log.exists():
            result["log_sha256"] = sha(log)
    save(REPORTS / (prefix + "_trial_stream_drc.json"), result)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["status"] == "PASS_TRIAL_ONLY" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route-name", choices=("incremental", "connected"), default="incremental")
    args = parser.parse_args()
    raise SystemExit(main(args.route_name))
