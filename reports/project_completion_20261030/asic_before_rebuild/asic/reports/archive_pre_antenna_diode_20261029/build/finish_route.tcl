set_thread_count 2
read_liberty /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/placed_cts.odb
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/constraints/npu_asic.sdc
set_propagated_clock [all_clocks]
source /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/setRC.tcl
set empty [[ord::get_db_block] findNet zero_]
if {$empty == "NULL"} {error "Expected zero_ diagnosis missing"}
if {[$empty getSigType] != "GROUND" || [llength [$empty getITerms]] != 0 || [llength [$empty getBTerms]] != 0 || [llength [$empty getSWires]] != 0} {error "Refusing to remove connected/nonempty zero_"}
puts "REMOVING_ONLY_EMPTY_GROUND_NET zero_"
odb::dbNet_destroy $empty
set_routing_layers -signal metal2-metal10 -clock metal4-metal10
global_route -guide_file /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/route.guide -verbose
estimate_parasitics -global_routing
detailed_route -output_drc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/route_drc.rpt -output_maze /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/route_maze.log -bottom_routing_layer metal2 -top_routing_layer metal10 -droute_end_iter 30
filler_placement {FILLCELL_X1 FILLCELL_X2 FILLCELL_X4 FILLCELL_X8 FILLCELL_X16 FILLCELL_X32}
write_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.odb
write_def /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.def
report_checks -path_delay max -group_path_count 10 -format full_clock_expanded
report_checks -path_delay min -group_path_count 10 -format full_clock_expanded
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
