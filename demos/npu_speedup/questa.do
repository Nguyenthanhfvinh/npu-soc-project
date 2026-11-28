onerror {quit -code 1 -force}
onbreak {resume}
set here [file normalize [pwd]]
if {![file exists "$here/questa_tb.sv"]} {error "Start Questa in demos/npu_speedup (use run.cmd questa)."}
set root [file normalize "$here/../.."]
file mkdir "$here/questa_build"
cd "$here/questa_build"
transcript file transcript.log
if {![file isdirectory work]} {vlib work}
vmap work work
vlog -sv -timescale 1ns/1ps {*}[glob "$root/p4/rtl/*.sv"] "$root/p4/assertions/npu_assertions.sv" "$here/questa_tb.sv"
vsim -assertdebug -onfinish stop -voptargs=+acc -wlf npu_demo.wlf work.questa_tb
log -r /*
if {![batch_mode] || [info exists env(NPU_CHECK_WAVES)]} {
    view wave
    do "$here/waves.do"
}
run -all
if {[examine -radix unsigned /questa_tb/passed] != 1} {quit -code 1 -force}
set failures [assertion count -fails -recursive /questa_tb/*]
if {$failures != 0} {error "NPU assertion failure"}
puts "PASS: NPU SVA failure count = $failures"
if {[batch_mode]} {quit -code 0 -force}
wave zoom full
