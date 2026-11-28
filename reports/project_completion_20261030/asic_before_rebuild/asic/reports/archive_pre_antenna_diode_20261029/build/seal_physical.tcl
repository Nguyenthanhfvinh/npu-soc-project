set_thread_count 2
read_liberty /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.odb
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/constraints/npu_asic.sdc
set_propagated_clock [all_clocks]
source /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/setRC.tcl
estimate_parasitics -placement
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
