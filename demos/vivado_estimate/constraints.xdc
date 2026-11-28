# Standalone NPU interface estimate, same 100 MHz target as the SoC.
# 1 ns interface budgets are assumptions, not board pin/DDR constraints.
create_clock -name npu_clk -period 10.000 [get_ports clk_i]
set_input_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == IN && NAME != clk_i && NAME != rst_ni}]
set_output_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == OUT}]
# External asynchronous reset; reset release is synchronized in the wrapper.
set_false_path -from [get_ports rst_ni]
