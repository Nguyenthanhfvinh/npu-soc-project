# Baseline assumptions, not measured system IO requirements.
# Nangate45 typical, 10 ns functional clock, 1 ns IO budgets, 0.1 ns uncertainty.
create_clock -name core_clk -period 10.000 [get_ports clk_i]
set_clock_uncertainty 0.100 [get_clocks core_clk]
set_clock_transition 0.100 [get_clocks core_clk]
set data_inputs [all_inputs -no_clocks]
set_input_delay -max 1.000 -clock core_clk $data_inputs
set_input_delay -min 0.000 -clock core_clk $data_inputs
set_input_transition 0.100 $data_inputs
set_output_delay -max 1.000 -clock core_clk [all_outputs]
set_output_delay -min 0.000 -clock core_clk [all_outputs]
set_load 0.005 [all_outputs]
# Only steady-state functional mode. Reset release/recovery/removal is OPEN.
set_case_analysis 1 [get_ports rst_ni]
