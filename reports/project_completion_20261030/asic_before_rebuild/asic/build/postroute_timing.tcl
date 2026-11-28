set_thread_count 2
read_liberty /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/routed.odb
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_physical.sdc
set_propagated_clock [all_clocks]
extract_parasitics -ext_model_file /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/rcx_patterns.rules
write_spef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_extracted.spef
read_spef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/npu_asic_extracted.spef
report_checks -path_delay max -group_count 10 -format full_clock_expanded
report_checks -path_delay min -group_count 10 -format full_clock_expanded
report_check_types -max_slew -max_capacitance -max_fanout -violators
check_setup -verbose
report_design_area
report_power
set fp [open /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/reports/postroute_metrics.json w]
puts $fp [format {{"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f}} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]
close $fp
exit
