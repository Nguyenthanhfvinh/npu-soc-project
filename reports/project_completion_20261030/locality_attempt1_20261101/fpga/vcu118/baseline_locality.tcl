# Physical-only CVA6 locality and two-region MIG UI spill placement.
set root [lindex $argv 0]
set checkpoint [lindex $argv 1]
set name [lindex $argv 2]
set reference [lindex $argv 3]
if {![regexp {^closure_[a-z0-9_]+$} $name]} {error "Invalid locality stage"}
set_param general.maxThreads 4
open_checkpoint $reference
if {[get_property PART [current_design]] ne "xcvu9p-flga2104-2L-e"} {error "Wrong reference part"}
set rams [get_cells -hier -filter {NAME =~ i_dram_wrapper/i_dram/inst/u_ddr4_mem_intfc/u_ddr_ui/u_ddr_ui_wr_data/* && REF_NAME == RAMD32}]
if {![llength $rams]} {error "No reference MIG write-buffer RAM"}
set counts [dict create]
foreach ram $rams {
    set regions [get_clock_regions -of_objects [get_sites -of_objects $ram]]
    if {[llength $regions]!=1} {error "Ambiguous reference RAM region"}
    dict incr counts [get_property NAME [lindex $regions 0]]
}
set ui_regions [dict keys $counts]
set f [open "$root/reports/${name}_ui_locality.txt" w]
puts $f "Physical reference only: $reference"
puts $f "MIG write-buffer clock regions=$counts"
puts $f "All observed regions are available to the UI spill placement"
close $f
close_design
open_checkpoint $checkpoint
if {[get_property PART [current_design]] ne "xcvu9p-flga2104-2L-e"} {error "Wrong baseline part"}
set queue [get_cells -quiet {i_cheshire_soc/gen_llc_atomics.i_llc_atomics/i_axi_riscv_atomics_wrap/i_atomics/i_lrsc/i_b_status_queue}]
if {[llength $queue]!=1} {error "Missing original queue"}
if {[string tolower [get_property CUT_OUP_POP_INP_GNT $queue]] ni {0 false 1'b0}} {error "Requires original CUT=0 RTL"}
set generated "$root/build/$name/generated"
source "$generated/reset_normalize.tcl"
set normalized_resets [llength $macros]
if {[llength [get_cells -hier -quiet -filter {IS_BLACKBOX == 1 && IS_PRIMITIVE == 0}]]} {error "Unresolved blackboxes"}
if {[llength [get_cells -hier -quiet -filter {REF_NAME == FDCPE}]]} {error "Unnormalized reset macros"}
if {[llength [get_cells -hier -filter {NAME =~ i_npu_attach/* && REF_NAME == RAMB36E2}]]!=3} {error "Expected three NPU RAMs"}
if {abs([get_property PERIOD [get_clocks clk_100_clkwiz]]-10.0)>0.001} {error "SoC target changed"}
source "$generated/qualify_dma_cdc.tcl"
set cva6 [get_cells -hier -quiet -filter {NAME =~ i_cheshire_soc/gen_cva6* && REF_NAME == cva6}]
if {[llength $cva6]!=1} {error "Expected one CVA6 hierarchy"}
set compact [create_pblock ${name}_cva6]
foreach x {1 2 3} {
    foreach y {6 7 8} {
        set region [get_clock_regions -quiet X${x}Y${y}]
        if {[llength $region]!=1} {error "Missing CVA6 clock region X${x}Y${y}"}
        resize_pblock $compact -add "CLOCKREGION_X${x}Y${y}:CLOCKREGION_X${x}Y${y}"
    }
}
add_cells_to_pblock $compact $cva6
set_property IS_SOFT false $compact
set spill [get_cells -quiet {i_dram_wrapper/gen_cdc.i_axi_cdc_mig/i_axi_cdc_dst/i_cdc_fifo_gray_dst_w/i_spill_register/spill_register_flushable_i}]
if {[llength $spill]!=1} {error "Missing exact UI W spill"}
set locality [create_pblock ${name}_ui_spill]
foreach region $ui_regions {
    regsub {^CLOCKREGION_} $region {} region
    if {![regexp {^X[0-9]+Y[0-9]+$} $region]} {error "Unknown UI clock region"}
    resize_pblock $locality -add "CLOCKREGION_${region}:CLOCKREGION_${region}"
}
add_cells_to_pblock $locality $spill
set_property IS_SOFT false $locality
set f [open "$root/reports/${name}_normalized_acceptance.json" w]
puts $f "{\"status\":\"PASS_BASELINE_CHECKPOINT\",\"soc_period_ns\":10.0,\"npu_ramb36e2\":3,\"unresolved_blackboxes\":0,\"queue_cut\":0,\"fdcpe_macros\":0,\"reset_macros_reduced\":$normalized_resets,\"cva6_regions\":9,\"ui_regions\":[llength $ui_regions]}"
close $f
write_checkpoint -force "$root/build/${name}_normalized.dcp"
report_utilization -pblocks [list $compact $locality] -file "$root/reports/${name}_pblocks_before_place.txt"
place_design -directive Explore
report_utilization -pblocks [list $compact $locality] -file "$root/reports/${name}_pblocks_placed.txt"
write_checkpoint -force "$root/build/${name}_placed.dcp"
phys_opt_design -directive AggressiveExplore
write_checkpoint -force "$root/build/${name}_physopt.dcp"
route_design -directive AggressiveExplore
source "$root/queue_diagnostics_r1.tcl"
set directive BaselineCva6CompactUILocality
source "$generated/implementation_reports.tcl"
