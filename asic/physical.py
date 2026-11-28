"""Run source-bound Nangate45 physical exploration using the local OpenROAD.

The result is an educational block implementation, not foundry sign-off.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from common import HERE, ROOT, BUILD, REPORTS, LIB, artifact, check, command, environment, execute, require, sha, now
from corner_models import validate_corners, validate_upstream_typical
from tools.bootstrap_corner_libraries import DEST as CORNERS, BLOBS, git_blob_sha


def tool_env():
    env = environment()
    paths = [HERE / "toolchain/runtime/root/usr/lib/x86_64-linux-gnu",
             HERE / "toolchain/runtime/root/lib/x86_64-linux-gnu",
             HERE / "toolchain/openroad/opt/or-tools/lib"]
    env["LD_LIBRARY_PATH"] = ":".join(map(str, paths))
    env["QT_QPA_PLATFORM"] = "offscreen"
    return env


def empty_ground_cleanup_tcl():
    """Handle the diagnosed dangling Yosys ground net without deleting logic."""
    return '''set empty [[ord::get_db_block] findNet zero_]
if {$empty != "NULL"} {
  if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0 || [$empty getWire] != "NULL"} {
    error "Refusing to remove connected/nonempty zero_"
  }
  puts "REMOVING_ONLY_EMPTY_GROUND_NET zero_"
  odb::dbNet_destroy $empty
}'''


def run(record, route=False):
    upstream = check("synthesis")
    record["synthesis_record_sha256"] = sha(REPORTS / "synthesis.json")
    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    require(binary.is_file(), "Run tools/bootstrap_openroad.py and tools/bootstrap_runtime.py")
    env = tool_env()
    record["openroad_version"] = command(record, [binary, "-version"], "physical_version", env=env).strip()
    record["openroad_binary_sha256"] = sha(binary)
    corner_paths = [CORNERS / name for name in BLOBS]
    corner_provenance = CORNERS / "provenance.json"
    provenance = json.loads(corner_provenance.read_text())
    texts = {}
    for path in corner_paths:
        data = path.read_bytes()
        require(git_blob_sha(data) == BLOBS[path.name] and
                sha(path) == provenance["libraries"][path.name]["sha256"],
                "Corner library provenance changed: " + path.name)
        texts[path.stem.removeprefix("Nangate45_")] = data.decode()
    used_cells = set(re.findall(r"(?m)^\s*([A-Z][A-Z0-9_]*)\s+\S+\s*\(",
                               (BUILD / "npu_asic_mapped.v").read_text()))
    require(used_cells, "Missing mapped cell inventory")
    record["library_pvt_model_compatibility"] = validate_corners(LIB.read_text(), texts, used_cells)
    validate_upstream_typical(LIB.read_text(), texts['typ'])
    record["physical_typical_library"] = LIB.relative_to(ROOT).as_posix()
    record["physical_optimization_corners"] = ["typical"]
    record["typical_compatibility"] = "Exact characterization match after removing only unused physical-only TAPCELL_X1 from the ORFS copy"
    bound = [*corner_paths, corner_provenance, HERE / "corner_models.py",
             HERE / "tools/bootstrap_corner_libraries.py"]
    record["corner_inputs"] = {p.relative_to(ROOT).as_posix(): sha(p) for p in bound}
    for path in bound:
        artifact(record, path)
    run_folder = BUILD / "physical_runs" / re.sub(r"[^0-9]", "", record["started_utc"])
    run_folder.mkdir(parents=True, exist_ok=False)
    pre_hold = run_folder / "cts_pre_hold.odb"
    platform = HERE / "platform/nangate45"
    script = BUILD / "physical.tcl"
    metrics = REPORTS / "physical_metrics.json"
    lines = [
        "set_thread_count 2",
        f"read_liberty {LIB}",
        f"read_lef {platform / 'lef/NangateOpenCellLibrary.tech.lef'}",
        f"read_lef {platform / 'lef/NangateOpenCellLibrary.macro.mod.lef'}",
        f"read_verilog {BUILD / 'npu_asic_mapped.v'}",
        "link_design npu_asic_top",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}",
        "initialize_floorplan -utilization 35 -aspect_ratio 1.0 -core_space 12 -site FreePDK45_38x28_10R_NP_162NW_34O",
        "make_tracks",
        f"source {platform / 'setRC.tcl'}",
        "add_global_connection -net VDD -inst_pattern .* -pin_pattern VDD -power",
        "add_global_connection -net VSS -inst_pattern .* -pin_pattern VSS -ground",
        "global_connect",
        "set_voltage_domain -name CORE -power VDD -ground VSS",
        "define_pdn_grid -name core -voltage_domains CORE",
        "add_pdn_ring -grid core -layers {metal6 metal7} -widths {2 2} -spacings {2 2} -core_offsets {4 4}",
        "add_pdn_stripe -grid core -layer metal1 -width 0.17 -followpins",
        "add_pdn_stripe -grid core -layer metal4 -width 1.6 -pitch 40 -offset 10",
        "add_pdn_stripe -grid core -layer metal7 -width 1.6 -pitch 40 -offset 10",
        "add_pdn_connect -grid core -layers {metal1 metal4}",
        "add_pdn_connect -grid core -layers {metal4 metal6}",
        "add_pdn_connect -grid core -layers {metal4 metal7}",
        "add_pdn_connect -grid core -layers {metal6 metal7}",
        "pdngen",
        "place_pins -hor_layers metal5 -ver_layers metal6",
        "global_placement -density 0.45 -timing_driven -routability_driven",
        "detailed_placement",
        "estimate_parasitics -placement",
        "repair_design",
        "detailed_placement",
        "clock_tree_synthesis -root_buf CLKBUF_X3 -buf_list {CLKBUF_X1 CLKBUF_X2 CLKBUF_X3} -sink_clustering_enable",
        "set_propagated_clock [all_clocks]",
        "estimate_parasitics -placement",
        "repair_timing -setup",
        f"write_db {pre_hold}",
        # Reproduce the original TT target with the tool's zero hold margin.
        # Three real PVTs are measured separately after extraction. This flow
        # does not claim that an SS/FF violation was optimized away.
        "repair_timing -hold -hold_margin 0.0 -max_buffer_percent 20",
        "detailed_placement",
        "check_placement -verbose",
        "set block [ord::get_db_block]",
        "set db [ord::get_db]",
        "set diode_master [$db findMaster ANTENNA_X1]",
        'if {$diode_master == "NULL"} {error "ANTENNA_X1 master missing"}',
        "set power_net [$block findNet VDD]",
        "set ground_net [$block findNet VSS]",
        'if {$power_net == "NULL" || $ground_net == "NULL"} {error "Supply net missing"}',
        "proc add_antenna_diodes {block master power ground net_name count start_x start_y width prefix} {",
        "  set net [$block findNet $net_name]",
        '  if {$net == "NULL"} {error "Missing signal net $net_name"}',
        "  for {set i 0} {$i < $count} {incr i} {",
        '    set inst_name "${prefix}_${i}"',
        "    set inst [odb::dbInst_create $block $master $inst_name]",
        '    if {$inst == "NULL"} {error "Failed to create $inst_name"}',
        "    $inst setOrient R0",
        "    $inst setLocation [expr {$start_x + $i * $width}] $start_y",
        "    $inst setPlacementStatus PLACED",
        "    [$inst findITerm A] connect $net",
        "    [$inst findITerm VDD] connect $power",
        "    [$inst findITerm VSS] connect $ground",
        "  }",
        "}",
        "add_antenna_diodes $block $diode_master $power_net $ground_net clk_i 24 721000 753200 380 ANTENNA_CLK",
        "add_antenna_diodes $block $diode_master $power_net $ground_net rvalid_i 2 684700 1408400 380 ANTENNA_RVALID",
        # Ping-pong RTL (2026-11-15): nets of the 16 FreePDK45 antenna markers of the first route,
        # mapped from the routed DEF (reports/pingpong_20261115/antenna_marker_nets.json).
        "add_antenna_diodes $block $diode_master $power_net $ground_net rlast_i 2 854240 84000 380 ANTENNA_RLAST",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[44]} 2 62320 943600 380 ANTENNA_CSRADDR44",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[39]} 2 62320 949200 380 ANTENNA_CSRADDR39",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[34]} 2 62320 954800 380 ANTENNA_CSRADDR34",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[36]} 2 62320 960400 380 ANTENNA_CSRADDR36",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[2]} 4 62320 966000 380 ANTENNA_CSRADDR2",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[21]} 2 62320 971600 380 ANTENNA_CSRADDR21",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[20]} 2 62320 977200 380 ANTENNA_CSRADDR20",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[19]} 2 62320 982800 380 ANTENNA_CSRADDR19",
        "add_antenna_diodes $block $diode_master $power_net $ground_net {csr_addr_i[26]} 2 62320 988400 380 ANTENNA_CSRADDR26",
        # New instances must be legalized and checked before route. This was
        # required by the successful isolated trial as well.
        "detailed_placement",
        "check_placement -verbose",
        "set antenna_count 0",
        'foreach inst [$block getInsts] {if {[[$inst getMaster] getName] eq "ANTENNA_X1"} {incr antenna_count}}',
        'if {$antenna_count != 48} {error "Expected exactly 48 real antenna cells"}',
        'puts "ANTENNA_DIODE_COUNT $antenna_count"',
        *empty_ground_cleanup_tcl().splitlines(),
        f"write_db {BUILD / 'placed_cts.odb'}",
        f"write_def {BUILD / 'placed_cts.def'}",
        "set_routing_layers -signal metal2-metal10 -clock metal4-metal10",
        f"global_route -guide_file {BUILD / 'route.guide'} -verbose",
        "estimate_parasitics -global_routing",
    ]
    if route:
        lines.extend([
            "set_thread_count 4",
            f"detailed_route -output_drc {REPORTS / 'route_drc.rpt'} -output_maze {REPORTS / 'route_maze.log'} -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30",
            "filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}",
            "check_placement -verbose",
            f"write_db {BUILD / 'routed.odb'}",
            f"write_def {BUILD / 'routed.def'}",
        ])
    lines.extend([
        "report_checks -path_delay max -group_count 10 -format full_clock_expanded",
        "report_checks -path_delay min -group_count 10 -format full_clock_expanded",
        "report_check_types -max_slew -max_capacitance -max_fanout -violators",
        "check_setup -verbose",
        "report_design_area",
        "report_power",
        f"write_verilog {BUILD / 'npu_asic_physical.v'}",
        f"write_sdc {BUILD / 'npu_asic_physical.sdc'}",
        f"set fp [open {metrics} w]",
        'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
        "close $fp",
        "exit",
    ])
    script.write_text("\n".join(lines) + "\n")
    log = REPORTS / "physical.log"
    started = now()
    record["native_timeout_seconds"] = 28800
    with log.open("w") as output:
        result = subprocess.run([str(binary), "-exit", str(script)], cwd=ROOT, env=env,
                                stdout=output, stderr=subprocess.STDOUT, timeout=28800)
    record["commands"].append({"argv": [str(binary), "-exit", str(script)],
                               "started_utc": started, "finished_utc": now(),
                               "returncode": result.returncode,
                               "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
    if pre_hold.exists():
        artifact(record, pre_hold)
        record["cts_checkpoint_before_hold"] = pre_hold.relative_to(ROOT).as_posix()
    require(all(sha(ROOT / p) == digest for p, digest in record["corner_inputs"].items()),
            "Corner inputs changed during P&R")
    require(result.returncode == 0, "OpenROAD failed: " + log.read_text()[-3000:])
    if route:
        route_log = log.read_text()
        violations = re.findall(r"Number of violations\s*=\s*(\d+)", route_log)
        require('Complete detail routing.' in route_log and violations and int(violations[-1]) == 0,
                "Detailed route did not complete with zero final violations")
        record["router_violation_count"] = int(violations[-1])
    record["metrics"] = json.loads(metrics.read_text())
    measured_log = log.read_text()
    area = re.search(r"Design area\s+([0-9.]+)\s+u\^2", measured_log)
    if area:
        record["reported_cell_area_um2"] = float(area[1])
    hold_buffers = re.findall(r"Inserted\s+(\d+)\s+hold buffers", measured_log)
    if hold_buffers:
        record["hold_buffers_inserted"] = sum(map(int, hold_buffers))
    record["scope"] = ("detailed route" if route else "placement/CTS/global route") + "; Nangate45 typical optimization, steady-state reset; extracted TT and real SS/FF library checks separate; not sign-off"
    record["antenna_diodes"] = {"cell": "ANTENNA_X1", "clk_i": 24, "rvalid_i": 2, "rlast_i": 2,
                                 "csr_addr_i[2]": 4, "csr_addr_i[19,20,21,26,34,36,39,44]": 16, "total": 48,
                                 "scope": "Added after CTS and before global/detail route; supply pins explicitly connected"}
    record["hold_optimization_margin_ns"] = 0.0
    record["hold_max_buffer_percent"] = 20
    record["detailed_route_threads"] = 4 if route else None
    record["timing_met"] = record["metrics"]["setup_wns_ns"] >= 0 and record["metrics"]["hold_wns_ns"] >= 0
    for p in [script, metrics, BUILD / "placed_cts.odb", BUILD / "placed_cts.def", BUILD / "route.guide",
              BUILD / "npu_asic_physical.v", BUILD / "npu_asic_physical.sdc"]:
        artifact(record, p)
    if route:
        for p in [BUILD / "routed.odb", BUILD / "routed.def", REPORTS / "route_drc.rpt"]:
            artifact(record, p)
    print(json.dumps(record["metrics"]), flush=True)


def promote_connected_trial(record):
    """Promote the fully routed and DRC-clean isolated diode trial to the canonical outputs."""
    trial_record_path = REPORTS / "antenna_diode_connected_trial.json"
    drc_record_path = REPORTS / "antenna_diode_connected_trial_stream_drc.json"
    trial = json.loads(trial_record_path.read_text(encoding="utf-8"))
    drc = json.loads(drc_record_path.read_text(encoding="utf-8"))
    prior_physical_path = REPORTS / "physical.json"
    prior_physical = json.loads(prior_physical_path.read_text(encoding="utf-8"))
    require(trial.get("status") == "PASS_TRIAL_ONLY" and trial.get("router_violation_count") == 0,
            "Connected diode route trial is not complete and clean")
    require(drc.get("status") == "PASS_TRIAL_ONLY" and drc.get("marker_count") == 0,
            "Connected diode trial has not passed full-chip DRC")
    require(sha(prior_physical_path) == trial["inputs"]["physical_record"],
            "The routed diode trial does not descend from the current physical record")
    require(sha(BUILD / "routed.odb") == trial["inputs"]["routed_odb"],
            "The accepted routed checkpoint changed since the diode trial")
    require(prior_physical.get("status") == "PASS", "Prior physical checkpoint is not PASS")
    check("synthesis")
    require(prior_physical["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"),
            "Prior physical synthesis ancestry changed")
    # Promotion executes a new driver against a real completed route trial.
    # All of the old route's other sources must remain unchanged.
    for path, digest in prior_physical["inputs"].items():
        if path != "asic/physical.py":
            require(sha(ROOT / path) == digest, f"Prior physical source changed: {path}")
    for row in prior_physical["commands"]:
        require(row["returncode"] == 0 and sha(ROOT / row["log"]) == row["sha256"],
                "Prior physical command/log changed")
    route_inputs = {
        "tech_lef": HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef",
        "macro_lef": HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef",
        "antenna_cell_gds": HERE / "toolchain/layout_assets/platforms/nangate45/gds/NangateOpenCellLibrary.gds",
        "sdc": HERE / "constraints/npu_asic.sdc",
        "setrc_tcl": HERE / "platform/nangate45/setRC.tcl",
        "openroad": HERE / "toolchain/openroad/usr/bin/openroad",
    }
    for label, path in route_inputs.items():
        require(sha(path) == trial["inputs"][label], f"Diode trial source changed: {label}")
    require(drc["inputs"]["route_record"] == sha(trial_record_path) and
            drc["inputs"]["trial_def"] == sha(BUILD / "antenna_diode_connected.def"),
            "DRC trial does not belong to this repaired route")
    require(all(row["returncode"] == 0 for row in drc["commands"]),
            "Diode trial stream/DRC command failed")
    for path, digest in prior_physical.get("artifacts", {}).items():
        require(sha(ROOT / path) == digest, f"Prior physical artifact changed: {path}")
    for path, digest in trial.get("artifacts", {}).items():
        require(sha(ROOT / path) == digest, f"Connected diode trial artifact changed: {path}")
    for path, digest in drc.get("artifacts", {}).items():
        require(sha(ROOT / path) == digest, f"Connected diode DRC artifact changed: {path}")
    trial_command = trial["commands"][-1]
    require(trial_command.get("returncode") == 0 and
            sha(ROOT / trial_command["log"]) == trial_command["sha256"],
            "Connected diode route command evidence is missing or changed")

    promoted_log = REPORTS / "physical_antenna_repair.log"
    shutil.copy2(ROOT / trial_command["log"], promoted_log)
    route_command_row = dict(trial_command)
    route_command_row["log"] = promoted_log.relative_to(ROOT).as_posix()
    record["commands"].append(route_command_row)

    binary = HERE / "toolchain/openroad/usr/bin/openroad"
    export_tcl = BUILD / "antenna_diode_connected_export.tcl"
    export_verilog = BUILD / "antenna_diode_connected_physical.v"
    export_sdc = BUILD / "antenna_diode_connected_physical.sdc"
    export_tcl.write_text("\n".join([
        "set_thread_count 2", f"read_liberty {LIB}",
        f"read_db {BUILD / 'antenna_diode_connected.odb'}",
        f"read_sdc {HERE / 'constraints/npu_asic.sdc'}", "set_propagated_clock [all_clocks]",
        f"write_verilog {export_verilog}", f"write_sdc {export_sdc}",
        "report_design_area", "exit", ""]))
    command(record, [binary, "-exit", export_tcl], "physical_antenna_netlist_export",
            env=tool_env(), timeout=3600)
    require(export_verilog.is_file() and export_sdc.is_file(),
            "Physical netlist/SDC export from the repaired ODB did not complete")
    diode_instances = re.findall(r"\bANTENNA_(?:CLK|RVALID)_\d+\s*\(",
                                 export_verilog.read_text(encoding="utf-8", errors="replace"))
    require(len(diode_instances) == 26, f"Expected 26 physical diode instances, found {len(diode_instances)}")

    archive = REPORTS / "archive_pre_antenna_diode_20261029"
    require(not archive.exists(), f"Refusing to overwrite existing archive: {archive}")
    preserved = [
        REPORTS / "physical.json", REPORTS / "physical_initial_attempt.json",
        REPORTS / "physical.log", REPORTS / "physical_metrics.json",
        REPORTS / "route_drc.rpt", REPORTS / "route_maze.log",
        REPORTS / "postroute_timing.json", REPORTS / "postroute_timing.log",
        REPORTS / "postroute_metrics.json", REPORTS / "streamout.json",
        REPORTS / "streamout.log", REPORTS / "drc.json", REPORTS / "drc.log",
        REPORTS / "npu_asic_drc_flat.lyrdb", REPORTS / "STATUS.json", REPORTS / "STATUS.md",
        BUILD / "routed.odb", BUILD / "routed.def", BUILD / "route.guide",
        BUILD / "npu_asic_top.gds", BUILD / "npu_asic_extracted.spef",
        BUILD / "npu_asic_physical.v", BUILD / "npu_asic_physical.sdc",
    ]
    archived = []
    for source in preserved:
        if source.is_file():
            target = archive / source.relative_to(HERE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            archived.append(target)
    for relative in prior_physical.get("artifacts", {}):
        source = ROOT / relative
        target = archive / source.relative_to(HERE)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
            archived.append(target)
    (archive / "README.md").write_text(
        "# Baseline snapshot before antenna diodes\n\n"
        "These files preserve the accepted no-diode Nangate45 route and its reports. "
        "The original FreePDK45 flat DRC had three antenna markers (two METAL5, one METAL6). "
        "The snapshot is retained for comparison; the repaired baseline is recorded in the current reports.\n",
        encoding="utf-8")

    source_map = {
        BUILD / "routed.odb": BUILD / "antenna_diode_connected.odb",
        BUILD / "routed.def": BUILD / "antenna_diode_connected.def",
        BUILD / "route.guide": BUILD / "antenna_diode_connected.guide",
        REPORTS / "route_drc.rpt": REPORTS / "antenna_diode_connected_route_drc.rpt",
    }
    for destination, source in source_map.items():
        shutil.copy2(source, destination)
    shutil.copy2(export_verilog, BUILD / "npu_asic_physical.v")
    shutil.copy2(export_sdc, BUILD / "npu_asic_physical.sdc")
    record["synthesis_record_sha256"] = sha(REPORTS / "synthesis.json")
    record["previous_physical_record_sha256"] = sha(archive / "reports/physical.json")
    record["baseline_routed_odb_sha256"] = sha(archive / "build/routed.odb")
    record["antenna_diode_trial_record_sha256"] = sha(trial_record_path)
    record["antenna_diode_full_drc_record_sha256"] = sha(drc_record_path)
    record["openroad_binary_sha256"] = trial["inputs"]["openroad"]
    record["antenna_diodes"] = {"cell": "ANTENNA_X1", "clk_i": 24, "rvalid_i": 2}
    record["router_violation_count"] = 0
    record["scope"] = ("Incremental detailed-route antenna repair from the accepted Nangate45 checkpoint; "
                       "26 ANTENNA_X1 cells; clk_i and rvalid_i signal routes rebuilt; full-chip FreePDK45 DRC separately PASS; "
                       "extracted timing is a separate stage; not foundry sign-off")
    log_text = promoted_log.read_text(encoding="utf-8", errors="replace")
    area = re.search(r"Design area\s+([0-9.]+)\s+u\^2", log_text)
    if area:
        record["reported_cell_area_um2"] = float(area[1])
    metrics = REPORTS / "physical_metrics.json"
    metrics.write_text(json.dumps({"router_violation_count": 0, "antenna_diodes": record["antenna_diodes"],
                                   "timing": "See postroute_timing.json; timing is rerun after promotion"}, indent=2) + "\n",
                       encoding="utf-8")
    for path in [trial_record_path, drc_record_path, promoted_log, metrics,
                 BUILD / "routed.odb", BUILD / "routed.def", BUILD / "route.guide",
                 REPORTS / "route_drc.rpt", BUILD / "npu_asic_physical.v", BUILD / "npu_asic_physical.sdc",
                 export_tcl, export_verilog, export_sdc, REPORTS / "physical_antenna_netlist_export.log"]:
        artifact(record, path)
    for path in archived:
        artifact(record, path)
    artifact(record, archive / "README.md")
    record["status"] = "PASS"
    print(json.dumps({"router_violation_count": 0, "antenna_diodes": record["antenna_diodes"],
                      "archive": archive.relative_to(ROOT).as_posix()}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--route", action="store_true")
    parser.add_argument("--promote-antenna-trial", action="store_true",
                        help="Promote the recorded full-chip-DRC-clean connected diode trial")
    args = parser.parse_args()
    if args.check:
        record = check("physical")
        require(record["synthesis_record_sha256"] == sha(REPORTS / "synthesis.json"), "Synthesis record changed")
    elif args.promote_antenna_trial:
        execute("physical", promote_connected_trial)
    else:
        execute("physical", lambda record: run(record, args.route))
