set_thread_count 2
read_liberty /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/antenna_diode_connected.odb
read_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/constraints/npu_asic.sdc
set_propagated_clock [all_clocks]
write_verilog /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/antenna_diode_connected_physical.v
write_sdc /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/antenna_diode_connected_physical.sdc
report_design_area
exit
