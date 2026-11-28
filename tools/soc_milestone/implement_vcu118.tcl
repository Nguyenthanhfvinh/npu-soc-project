# Standalone NPU platform boundary implementation; not a full Cheshire bitstream.
set root [file normalize [file join [file dirname [info script]] ../..]]
set out [file join $root reports soc_boot_20261018 vivado]
file mkdir $out
create_project -in_memory -part xcvu9p-flga2104-2L-e
set_param general.maxThreads 4
read_verilog -sv -define SYNTHESIS [glob [file join $root p4 rtl *.sv]]
synth_design -top npu_platform_wrapper -part xcvu9p-flga2104-2L-e -mode out_of_context
create_clock -name npu_clk -period 10.000 [get_ports clk_i]
set_input_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == IN && NAME != clk_i && NAME != rst_ni}]
set_output_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == OUT}]
set_false_path -from [get_ports rst_ni]
write_xdc -force [file join $out implemented_constraints.xdc]
report_utilization -hierarchical -file [file join $out synth_utilization.txt]
opt_design
place_design
phys_opt_design
route_design
report_utilization -hierarchical -file [file join $out routed_utilization.txt]
report_timing_summary -delay_type min_max -check_timing_verbose -file [file join $out timing.txt]
report_route_status -file [file join $out route_status.txt]
report_drc -file [file join $out drc.txt]
write_checkpoint -force [file join $out npu_platform_routed.dcp]
set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
set hold [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
set fd [open [file join $out implementation.json] w]
puts $fd "\{\"scope\":\"standalone NPU wrapper out-of-context; not full Cheshire\",\"part\":\"xcvu9p-flga2104-2L-e\",\"clock_ns\":10.0,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"lut\":[llength [get_cells -hier -filter {REF_NAME =~ LUT*}]],\"ff\":[llength [get_cells -hier -filter {REF_NAME =~ FD*}]],\"dsp\":[llength [get_cells -hier -filter {REF_NAME =~ DSP*}]],\"ramb36\":[llength [get_cells -hier -filter {REF_NAME == RAMB36E2}]],\"drc_errors\":[llength [get_drc_violations -filter {SEVERITY == Error}]]\}"
close $fd
exit
