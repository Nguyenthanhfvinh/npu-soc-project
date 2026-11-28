define_corners typical slow fast
read_liberty -corner typical /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_typ.lib
read_liberty -corner slow /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_slow.lib
read_liberty -corner fast /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/toolchain/nangate45_corners/Nangate45_fast.lib
read_lef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lef/NangateOpenCellLibrary.tech.lef
read_lef /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef
puts "PVT_LOADER_PREFLIGHT_PASS"
exit