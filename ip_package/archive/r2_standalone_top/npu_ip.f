# npu_ip v1.0 Master Synthesis & Simulation File List
rtl/core/npu_sram_macro.sv
rtl/core/npu_scratchpad.sv
rtl/core/npu_pe.sv
rtl/core/npu_array.sv
rtl/core/npu_skew.sv
rtl/core/npu_compute.sv
rtl/core/npu_collector.sv
rtl/core/npu_csr.sv
rtl/core/npu_controller.sv
rtl/core/npu_axi_dma.sv
rtl/core/npu_isolation_guard.sv
rtl/core/npu_axi_isolation.sv
rtl/core/npu_ddr_commit_fence.sv
rtl/core/npu_top.sv
rtl/core/npu_platform_wrapper.sv
# Standard Bus & Platform Adapters
rtl/adapters/npu_apb_bridge.sv
rtl/adapters/npu_axil_bridge.sv
rtl/adapters/npu_mig_retire_bridge.sv
# R2 Architecture Extensions (Ping-Pong SRAM, Overlapped Controller, Hardware Post-Proc)
rtl/r2_extensions/npu_scratchpad_pingpong.sv
rtl/r2_extensions/npu_controller_pingpong.sv
rtl/r2_extensions/npu_postproc.sv
rtl/r2_extensions/npu_top_r2.sv
