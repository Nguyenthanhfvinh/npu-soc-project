# Fresh NPU-only synthesis/place/route. Never writes historical SoC artifacts.
set here [file dirname [file normalize [info script]]]
set root [file normalize "$here/../.."]
if {$argc != 1} {error "usage: build.tcl OUTPUT_DIRECTORY"}
set out [file normalize [lindex $argv 0]]
file mkdir $out
set stage preflight
proc progress {stage out} {
    set f [open "$out/progress.txt" w]
    puts $f "[clock format [clock seconds] -format {%Y-%m-%d %H:%M:%S}] $stage"
    close $f
    puts "NPU_ESTIMATE_STAGE: $stage"
}
if {[catch {
    progress $stage $out
    set part xcvu9p-flga2104-2L-e
    if {[llength [get_parts -quiet $part]] != 1} {error "VCU118 device $part is not installed"}
    create_project npu_estimate "$out/project" -part $part
    set_param general.maxThreads 4
    set_property verilog_define {SYNTHESIS} [current_fileset]
    read_verilog -sv [glob "$root/p4/rtl/*.sv"]
    read_xdc "$here/constraints.xdc"
    set_property top npu_platform_wrapper [current_fileset]
    set stage synthesis
    progress $stage $out
    synth_design -top npu_platform_wrapper -part $part -mode out_of_context
    report_utilization -file "$out/synth_utilization.txt"
    report_utilization -hierarchical -file "$out/synth_hierarchy.txt"
    write_checkpoint "$out/npu_synth.dcp"
    set stage optimization
    progress $stage $out
    opt_design
    set stage placement
    progress $stage $out
    place_design
    phys_opt_design
    write_checkpoint "$out/npu_placed.dcp"
    set stage routing
    progress $stage $out
    route_design
    # Save the routed result before optional diagnostic reports.
    write_checkpoint "$out/npu_routed.dcp"
    set stage reporting
    progress $stage $out
    report_utilization -file "$out/routed_utilization.txt"
    report_utilization -hierarchical -file "$out/routed_hierarchy.txt"
    report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file "$out/timing.txt"
    report_timing -delay_type max -max_paths 10 -file "$out/setup_paths.txt"
    report_timing -delay_type min -max_paths 10 -file "$out/hold_paths.txt"
    report_route_status -file "$out/route_status.txt"
    report_drc -file "$out/drc.txt"
    report_methodology -file "$out/methodology.txt"
    report_clock_utilization -file "$out/clocks.txt"
    # Vectorless power includes device static power. No measured NPU watts claim.
    report_power -file "$out/power_vectorless.txt"
    write_xdc "$out/implemented_constraints.xdc"
    set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
    set hold [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
    set f [open "$out/implementation.json" w]
    puts $f "\{\"scope\":\"standalone NPU platform wrapper out-of-context\",\"part\":\"$part\",\"clock_ns\":10.0,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"drc_errors\":[llength [get_drc_violations -filter {SEVERITY == Error}]],\"blackboxes\":[llength [get_cells -hier -filter {IS_BLACKBOX == 1}]],\"vivado_version\":\"[version -short]\"\}"
    close $f
    progress complete $out
    close_project
} message options]} {
    set f [open "$out/failure.txt" w]
    puts $f "Failed stage: $stage\n$message\n[dict get $options -errorinfo]"
    close $f
    puts stderr "NPU estimate failed at $stage: $message"
    exit 1
}
exit 0
