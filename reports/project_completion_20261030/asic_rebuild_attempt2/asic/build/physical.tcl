set_thread_count 2
define_corners typical slow fast
read_liberty -corner typical /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_liberty -corner slow /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_slow.lib
read_liberty -corner fast /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_fast.lib
read_lef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lef/NangateOpenCellLibrary.tech.lef
read_lef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef
read_verilog /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_mapped.v
link_design npu_asic_top
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/constraints/npu_asic.sdc
initialize_floorplan -utilization 35 -aspect_ratio 1.0 -core_space 12 -site FreePDK45_38x28_10R_NP_162NW_34O
make_tracks
source /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/setRC.tcl
add_global_connection -net VDD -inst_pattern .* -pin_pattern VDD -power
add_global_connection -net VSS -inst_pattern .* -pin_pattern VSS -ground
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core -voltage_domains CORE
add_pdn_ring -grid core -layers {metal6 metal7} -widths {2 2} -spacings {2 2} -core_offsets {4 4}
add_pdn_stripe -grid core -layer metal1 -width 0.17 -followpins
add_pdn_stripe -grid core -layer metal4 -width 1.6 -pitch 40 -offset 10
add_pdn_stripe -grid core -layer metal7 -width 1.6 -pitch 40 -offset 10
add_pdn_connect -grid core -layers {metal1 metal4}
add_pdn_connect -grid core -layers {metal4 metal6}
add_pdn_connect -grid core -layers {metal4 metal7}
add_pdn_connect -grid core -layers {metal6 metal7}
pdngen
place_pins -hor_layers metal5 -ver_layers metal6
global_placement -density 0.45 -timing_driven -routability_driven
detailed_placement
estimate_parasitics -placement
repair_design
detailed_placement
clock_tree_synthesis -root_buf CLKBUF_X3 -buf_list {CLKBUF_X1 CLKBUF_X2 CLKBUF_X3} -sink_clustering_enable
set_propagated_clock [all_clocks]
estimate_parasitics -placement
repair_timing -setup
write_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/physical_runs/202610300517374792920000/cts_pre_hold.odb
repair_timing -hold -hold_margin 0.02 -max_buffer_percent 60
detailed_placement
check_placement -verbose
set block [ord::get_db_block]
set db [ord::get_db]
set diode_master [$db findMaster ANTENNA_X1]
if {$diode_master == "NULL"} {error "ANTENNA_X1 master missing"}
set power_net [$block findNet VDD]
set ground_net [$block findNet VSS]
if {$power_net == "NULL" || $ground_net == "NULL"} {error "Supply net missing"}
proc add_antenna_diodes {block master power ground net_name count start_x start_y width prefix} {
  set net [$block findNet $net_name]
  if {$net == "NULL"} {error "Missing signal net $net_name"}
  for {set i 0} {$i < $count} {incr i} {
    set inst_name "${prefix}_${i}"
    set inst [odb::dbInst_create $block $master $inst_name]
    if {$inst == "NULL"} {error "Failed to create $inst_name"}
    $inst setOrient R0
    $inst setLocation [expr {$start_x + $i * $width}] $start_y
    $inst setPlacementStatus PLACED
    [$inst findITerm A] connect $net
    [$inst findITerm VDD] connect $power
    [$inst findITerm VSS] connect $ground
  }
}
add_antenna_diodes $block $diode_master $power_net $ground_net clk_i 24 721000 753200 380 ANTENNA_CLK
add_antenna_diodes $block $diode_master $power_net $ground_net rvalid_i 2 684700 1408400 380 ANTENNA_RVALID
detailed_placement
check_placement -verbose
set antenna_count 0
foreach inst [$block getInsts] {if {[[$inst getMaster] getName] eq "ANTENNA_X1"} {incr antenna_count}}
if {$antenna_count != 26} {error "Expected exactly 26 real antenna cells"}
puts "ANTENNA_DIODE_COUNT $antenna_count"
set empty [[ord::get_db_block] findNet zero_]
if {$empty != "NULL"} {
  if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0 || [$empty getWire] != "NULL"} {
    error "Refusing to remove connected/nonempty zero_"
  }
  puts "REMOVING_ONLY_EMPTY_GROUND_NET zero_"
  odb::dbNet_destroy $empty
}
write_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/placed_cts.odb
write_def /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/placed_cts.def
set_routing_layers -signal metal2-metal10 -clock metal4-metal10
global_route -guide_file /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/route.guide -verbose
estimate_parasitics -global_routing
detailed_route -output_drc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/route_drc.rpt -output_maze /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/route_maze.log -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30
filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}
check_placement -verbose
write_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.odb
write_def /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.def
report_checks -path_delay max -group_count 10 -format full_clock_expanded
report_checks -path_delay min -group_count 10 -format full_clock_expanded
report_check_types -max_slew -max_capacitance -max_fanout -violators
check_setup -verbose
report_design_area
report_power
write_verilog /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_physical.v
write_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_physical.sdc
set fp [open /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/physical_metrics.json w]
puts $fp [format {{"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f}} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]
close $fp
exit
