# Apples-to-Apples OOC comparison on xc7z020clg484-1 at 100.0 MHz (10.000 ns)
# Exact same part, top, SRAM_TECH=0, and 1.0 ns I/O budget as reports/zedboard_feasibility/implement.tcl
set here [file normalize [file dirname [info script]]]
set root [file normalize [file join $here ..]]
set out  [file join $root reports ooc_100mhz]
file mkdir $out

set stage preflight
if {[catch {
    if {[llength [get_parts -quiet xc7z020clg484-1]] != 1} {
        error "Required ZedBoard (xc7z020clg484-1) part not installed"
    }
    create_project -in_memory -part xc7z020clg484-1
    set_param general.maxThreads 8
    set_property verilog_define {SYNTHESIS} [current_fileset]

    read_verilog -sv [list \
        [file join $root rtl npu_pe.sv] \
        [file join $root rtl npu_array.sv] \
        [file join $root rtl npu_skew.sv] \
        [file join $root rtl npu_compute.sv] \
        [file join $root rtl npu_sram_macro.sv] \
        [file join $root rtl npu_scratchpad.sv] \
        [file join $root rtl m_cnn_postproc.sv] \
        [file join $root rtl npu_collector.sv] \
        [file join $root rtl npu_csr.sv] \
        [file join $root rtl npu_controller.sv] \
        [file join $root rtl npu_axi_dma.sv] \
        [file join $root rtl npu_window_linebuf.sv] \
        [file join $root rtl npu_window_gen.sv] \
        [file join $root rtl npu_pool_pack.sv] \
        [file join $root rtl npu_isolation_guard.sv] \
        [file join $root rtl npu_axi_isolation.sv] \
        [file join $root rtl npu_top.sv] \
        [file join $root rtl npu_platform_wrapper.sv] \
    ]
    read_xdc [file join $here .. .. .. reports zedboard_feasibility constraints.xdc]

    set stage synthesis
    synth_design -top npu_platform_wrapper -generic SRAM_TECH=0 -part xc7z020clg484-1 -mode out_of_context -directive PerformanceOptimized -retiming
    report_utilization -hierarchical -file [file join $out synth_utilization.txt]

    set stage optimization
    opt_design -directive Explore

    set stage placement
    place_design -directive ExtraTimingOpt
    phys_opt_design -directive AggressiveExplore

    set stage routing
    route_design -directive AggressiveExplore
    if {[get_property SLACK [get_timing_paths -delay_type max -max_paths 1]] < 0.0} {
        phys_opt_design -directive AggressiveExplore
    }

    set stage reporting
    report_utilization -hierarchical -file [file join $out routed_utilization.txt]
    report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file [file join $out timing.txt]
    report_timing -delay_type max -max_paths 20 -nworst 1 -file [file join $out setup_paths.txt]
    report_route_status -file [file join $out route_status.txt]
    report_drc -file [file join $out drc.txt]
    write_checkpoint -force [file join $out npu_platform_routed.dcp]

    set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
    set hold  [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
    set luts  [llength [get_cells -hier -filter {REF_NAME =~ LUT*}]]
    set ffs   [llength [get_cells -hier -filter {REF_NAME =~ FD*}]]
    set dsps  [llength [get_cells -hier -filter {REF_NAME == DSP48E1}]]
    set brams [llength [get_cells -hier -filter {REF_NAME == RAMB36E1}]]
    set drcs  [llength [get_drc_violations -filter {SEVERITY == Error}]]

    set fd [open [file join $out implementation.json] w]
    puts $fd "\{\"scope\":\"optimized standalone NPU wrapper OOC on ZedBoard\",\"part\":\"xc7z020clg484-1\",\"clock_ns\":10.0,\"freq_mhz\":100.0,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"lut_cells_by_prefix\":$luts,\"ff\":$ffs,\"dsp\":$dsps,\"ramb36\":$brams,\"drc_errors\":$drcs\}"
    close $fd
    puts "OOC_100MHZ_RESULT: setup=$setup ns, hold=$hold ns, LUT=$luts, FF=$ffs, DSP=$dsps, BRAM=$brams, DRC=$drcs"
} message options]} {
    set fd [open [file join $out failure.txt] w]
    puts $fd "Failed stage: $stage"
    puts $fd $message
    puts $fd [dict get $options -errorinfo]
    close $fd
    puts stderr "OOC 100 MHz failed at $stage: $message"
    exit 1
}
exit
