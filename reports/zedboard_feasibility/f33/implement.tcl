# ZedBoard feasibility: standalone NPU wrapper OOC on xc7z020clg484-1, portable SRAM (TECH=0). Not a board build.
set root [file normalize [file join [file dirname [info script]] ../../..]]
set out [file dirname [info script]]
set stage preflight
if {[catch {
    if {[llength [get_parts -quiet xc7z020clg484-1]] != 1} {error "Required ZedBoard (xc7z020) part not installed"}
    create_project -in_memory -part xc7z020clg484-1
    set_param general.maxThreads 4
    set_property verilog_define {SYNTHESIS} [current_fileset]
    read_verilog -sv [glob [file join $root p4 rtl *.sv]]
    read_xdc [file join $out constraints.xdc]
    set stage synthesis
    synth_design -top npu_platform_wrapper -generic SRAM_TECH=0 -part xc7z020clg484-1 -mode out_of_context
    report_utilization -hierarchical -file [file join $out synth_utilization.txt]
    set stage optimization
    opt_design
    set stage placement
    place_design
    phys_opt_design
    set stage routing
    route_design
    set stage reporting
    report_utilization -hierarchical -file [file join $out routed_utilization.txt]
    report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file [file join $out timing.txt]
    report_timing -delay_type max -max_paths 20 -nworst 1 -file [file join $out setup_paths.txt]
    report_route_status -file [file join $out route_status.txt]
    report_drc -file [file join $out drc.txt]
    report_methodology -file [file join $out methodology.txt]
    write_xdc -force [file join $out implemented_constraints.xdc]
    write_checkpoint -force [file join $out npu_platform_routed.dcp]
    set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
    set hold [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
    set fd [open [file join $out implementation.json] w]
    puts $fd "\{\"scope\":\"standalone NPU wrapper out-of-context; not full Cheshire\",\"part\":\"xc7z020clg484-1\",\"clock_ns\":10.0,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"lut_cells_by_prefix\":[llength [get_cells -hier -filter {REF_NAME =~ LUT*}]],\"ff\":[llength [get_cells -hier -filter {REF_NAME =~ FD*}]],\"dsp\":[llength [get_cells -hier -filter {REF_NAME == DSP48E1}]],\"ramb36\":[llength [get_cells -hier -filter {REF_NAME == RAMB36E1}]],\"drc_errors\":[llength [get_drc_violations -filter {SEVERITY == Error}]]\}"
    close $fd
} message options]} {
    set fd [open [file join $out failure.txt] w]
    puts $fd "Failed stage: $stage"
    puts $fd $message
    puts $fd [dict get $options -errorinfo]
    close $fd
    puts stderr "ZedBoard feasibility failed at $stage: $message"
    exit 1
}
exit


