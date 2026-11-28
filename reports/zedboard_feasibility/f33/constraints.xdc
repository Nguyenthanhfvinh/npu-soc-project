# OOC wrapper boundary budget only: 33.3 MHz, 1 ns input/output delays.
# No board pin, generated-clock or full Cheshire timing sign-off is implied.
create_clock -name npu_clk -period 30.000 [get_ports clk_i]
set_input_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == IN && NAME != clk_i && NAME != rst_ni}]
set_output_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == OUT}]
set_false_path -from [get_ports rst_ni]
