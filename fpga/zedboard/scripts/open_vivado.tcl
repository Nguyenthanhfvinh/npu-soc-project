# Opened by open_vivado.cmd. argv[0] = project | bd | routed
set mode [expr {[llength $argv] > 0 ? [lindex $argv 0] : "project"}]
set zb   [file normalize [file join [file dirname [info script]] ..]]
set xpr  [file join $zb build zedboard_soc_proj zedboard_soc.xpr]
set dcp  [file join $zb reports soc_100mhz zedboard_soc_routed.dcp]

switch -- $mode {
    routed {
        # Read-only analysis of the signed-off 100 MHz routed design (timing, device view, utilization).
        if {![file exists $dcp]} {error "Missing $dcp - run scripts/rebuild_vivado_all.py first."}
        open_checkpoint $dcp
        report_timing_summary -name timing_100mhz -max_paths 10
        puts "Opened routed checkpoint: $dcp"
    }
    bd - project {
        if {![file exists $xpr]} {error "Missing $xpr - run scripts/rebuild_vivado_all.py first."}
        open_project $xpr
        if {$mode eq "bd"} {
            open_bd_design [lindex [get_files -all *zedboard_soc.bd] 0]
        }
        puts "Opened project: $xpr"
    }
    default { error "Unknown mode '$mode' (use project | bd | routed)" }
}
