# Local NPU clock target; merge with pinned VCU118 generated-clock constraints.
# This constraint is a target, not a timing-closure report.
create_clock -name npu_clk -period 10.000 [get_ports clk_i]
