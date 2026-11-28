set_thread_count 1
define_corners typical slow fast
read_liberty -corner typical /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_typ.lib
read_liberty -corner slow /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_slow.lib
read_liberty -corner fast /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_fast.lib
read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/physical_runs/202610300523148280300000/cts_pre_hold.odb
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/constraints/npu_asic.sdc
source /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/setRC.tcl
set_propagated_clock [all_clocks]
estimate_parasitics -placement
puts {PRE_HOLD_ESTIMATED_ONLY typical}
report_checks -corner typical -path_delay max -group_count 1 -format full_clock_expanded
report_checks -corner typical -path_delay min -group_count 1 -format full_clock_expanded
puts {PRE_HOLD_ESTIMATED_ONLY slow}
report_checks -corner slow -path_delay max -group_count 1 -format full_clock_expanded
report_checks -corner slow -path_delay min -group_count 1 -format full_clock_expanded
puts {PRE_HOLD_ESTIMATED_ONLY fast}
report_checks -corner fast -path_delay max -group_count 1 -format full_clock_expanded
report_checks -corner fast -path_delay min -group_count 1 -format full_clock_expanded
exit
