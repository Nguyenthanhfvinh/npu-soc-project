# QuestaSim flow for the ZedBoard 100 MHz NPU subsystem (fpga/zedboard/rtl).
# Same RTL + SVA + self-checking testbench as fpga/zedboard/sim/run_regression.py (Verilator),
# plus a 4-state X/Z monitor and a waveform database (build/zedboard.wlf).
# Start from fpga/zedboard/sim/questa via run.cmd. Env NPU_XCHECK_SELFTEST=1 injects one X on irq
# to prove the X monitor detects it (that run is expected to report XCHECK FAIL).
onerror {quit -code 1 -force}
onbreak {resume}
set here [file normalize [pwd]]
if {![file exists "$here/zedboard_xcheck.sv"]} {error "Start Questa in fpga/zedboard/sim/questa (use run.cmd)."}
set root [file normalize "$here/../../../.."]
set zb   "$root/fpga/zedboard"
set output "$here/build"
if {[info exists env(ZB_SIM_OUT)]} {set output [file normalize $env(ZB_SIM_OUT)]}
file mkdir $output
cd $output
transcript file transcript.log
if {[file isdirectory work]} {vdel -lib work -all}
vlib work
vmap work work
# No -lint: it flags vlog-7061 in zedboard_subsys_tb.sv (DDR responder regs have declaration
# initialisers *and* an always_ff driver). TB style only; RTL itself is lint-clean under -lint.
vlog -sv -timescale 1ns/1ps \
    {*}[lsort [glob "$zb/rtl/*.sv"]] "$zb/rtl/zedboard_npu_subsys_v.v" \
    "$root/p4/assertions/npu_assertions.sv" \
    "$zb/sim/cnn_postproc_properties.sv" "$zb/sim/zedboard_subsys_tb.sv" "$here/zedboard_xcheck.sv"
vsim -assertdebug -onfinish stop -voptargs=+acc -wlf zedboard.wlf work.zedboard_subsys_tb work.zedboard_xcheck
log -r /*
if {![batch_mode]} {
    view wave
    do "$here/waves.do"
}
if {[info exists env(NPU_XCHECK_SELFTEST)]} {
    when {$now >= 2000ns} {force -freeze /zedboard_subsys_tb/irq 1'bx; when {$now >= 2020ns} {noforce /zedboard_subsys_tb/irq}}
    echo "SELFTEST: injecting X on /zedboard_subsys_tb/irq at 2000-2020 ns"
}
run -all
set sva_fails [assertion count -fails -recursive /zedboard_subsys_tb/*]
set sva_total 0
foreach line [split [assertion report -recursive /zedboard_subsys_tb/*] "\n"] {
    if {[string match "/zedboard_subsys_tb/*" [string trim $line]]} {incr sva_total}
}
echo "SVA_TOTAL=$sva_total"
echo "SVA_FAILS=$sva_fails"
# Cover directives (antecedent reachability): total, never hit, and the never-hit names.
set cov_total 0
set cov_zero {}
set cov_name ""
foreach line [split [fcover report -r /zedboard_subsys_tb/*] "\n"] {
    set l [string trim $line]
    if {[string match "/zedboard_subsys_tb/*" $l]} {set cov_name [lindex $l 0]}
    if {[regexp {(\d+)\s+(Covered|ZERO)$} $l -> n st]} {
        incr cov_total
        if {$st eq "ZERO"} {lappend cov_zero $cov_name}
    }
}
echo "COVER_TOTAL=$cov_total"
echo "COVER_ZERO=[llength $cov_zero] $cov_zero"
if {[batch_mode]} {
    # Let final blocks (XCHECK summary) execute before exiting.
    quit -sim
    if {$sva_fails != 0} {quit -code 1 -force}
    quit -code 0 -force
}
wave zoom full
