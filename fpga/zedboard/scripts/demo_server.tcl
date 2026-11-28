# ZedBoard NPU demo server (XSDB). Programs the board with the demo firmware, then serves
# line-based requests on stdin. Driven by sw/demo/zedboard_demo.py; can also be used by hand.
#
#   xsdb.bat fpga/zedboard/scripts/demo_server.tcl [div0 div1]     (optional FCLK0 divisors)
#
# stdin commands (one per line):
#   RUN_IMAGES  <images.bin> <count> <flags> <results_out.bin> <ctl_out.bin>
#   RUN_BUILTIN <start>      <count> <flags> <results_out.bin> <ctl_out.bin>
#   QUIT
# stdout replies: "DEMO_READY ...", "DONE status=.. processed=.. batch_us=..", "ERR <msg>"
#
# Memory is only read/written while Cortex-A9 #0 is halted at the zb_demo_sync breakpoint
# (live memory access on a running Zynq-7000 A9 is not guaranteed).

set here    [file normalize [file dirname [info script]]]
set zed     [file normalize [file join $here ..]]
set sw_dir  [file join $zed sw]
set rpt_dir [file join $zed reports soc_100mhz]
set fw_dir [file join $sw_dir build]
if {[info exists ::env(ZB_DEV_ROOT)]} {
    set dev_dir [file normalize $::env(ZB_DEV_ROOT)]
    set rpt_dir [file join $dev_dir hardware]
    set fw_dir [file join $dev_dir firmware]
}
set xsa     [file join $rpt_dir zedboard_soc_wrapper.xsa]
set bit     [file join $rpt_dir zedboard_soc_wrapper.bit]
set elf     [file join $fw_dir zedboard_npu_demo.elf]
set sym_tcl [file join $fw_dir zedboard_demo_symbols.tcl]

set CTL 0x10C00000
set RES 0x10C01000
set IMG 0x10D00000
set MAGIC 0x5A42444D

proc reply {msg} { puts $msg; flush stdout }
proc fail  {msg} { reply "ERR $msg"; catch {disconnect}; exit 1 }

foreach f [list $xsa $bit $elf $sym_tcl] {
    if {![file exists $f]} { fail "missing $f (run sw/build_demo_firmware.py)" }
}
source $sym_tcl

# Wait until the core leaves Running. Returns 1 if halted, 0 on timeout.
proc wait_halt {timeout_ms} {
    set waited 0
    while {$waited < $timeout_ms} {
        after 50
        incr waited 50
        if {[catch {set st [state]}]} { continue }
        if {![string match -nocase "*running*" $st]} { return 1 }
    }
    return 0
}
proc pc_now {} {
    # rrd has no -value option: output looks like "pc: 001025d0"
    set v -1
    if {![catch {set out [rrd -no-bits pc]}]} {
        if {[regexp -nocase {pc:\s*([0-9a-f]+)} $out -> h]} { set v [expr {"0x$h"}] }
    }
    return $v
}
proc ctl_rd {off} { global CTL; return [mrd -value [expr {$CTL + $off}]] }
proc ctl_wr {off v} { global CTL; mwr [expr {$CTL + $off}] $v }

# ------------------------------------------------------------------ program board
reply "INFO connecting to hw_server"
if {[catch {connect} e]} { fail "connect: $e" }

set hw_tmp [file join $fw_dir hw_handoff]
file mkdir $hw_tmp
set tar [file join $::env(SystemRoot) System32 tar.exe]
if {![file exists $tar]} { set tar tar }
if {[catch {exec $tar -xf $xsa -C $hw_tmp ps7_init.tcl} e]} { fail "extract ps7_init.tcl: $e" }

if {[catch {
    targets -set -nocase -filter {name =~ "APU*"}
    rst -system
    after 500
    reply "INFO programming PL bitstream"
    fpga -file $bit
    targets -set -nocase -filter {name =~ "APU*"}
    source [file join $hw_tmp ps7_init.tcl]
    ps7_init
    ps7_post_config
    after 100
    if {[llength $argv] >= 2} {
        source [file join $here set_fclk0.tcl]
        zb_set_fclk0 [lindex $argv 0] [lindex $argv 1]
    }
    targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
    rst -processor
    after 50
    reply "INFO downloading $elf"
    dow $elf
} e]} { fail "program: $e" }

if {[catch {bpadd -addr $ZB_DEMO_SYNC_ADDR -type hw} e]} { fail "bpadd sync: $e" }
if {[catch {bpadd -addr $ZB_JTAG_DONE_ADDR -type hw} e]} { fail "bpadd done: $e" }
con
if {![wait_halt 20000]} { catch {stop}; fail "firmware did not reach zb_demo_sync within 20 s" }
set pc [pc_now]
if {$pc == $ZB_JTAG_DONE_ADDR} {
    fail [format "firmware ended early (NPU init failed?) mailbox state=0x%X" [mrd -value 0x10FFFF04]]
}
if {[ctl_rd 0] != $MAGIC} { fail [format "demo ctl magic 0x%08X (pc=%s)" [ctl_rd 0] $pc] }
reply [format "DEMO_READY fw=0x%08X pl_clk_hz=%u max_images=%u dma_opts=0x%X" [ctl_rd 4] [ctl_rd 44] [ctl_rd 48] [ctl_rd 56]]

# ------------------------------------------------------------------ request loop
proc do_request {cmd count flags start res_out ctl_out timeout_ms} {
    global RES CTL ZB_DEMO_SYNC_ADDR
    set seq [expr {([ctl_rd 8] + 1) & 0xFFFFFFFF}]
    ctl_wr 12 $cmd
    ctl_wr 16 $count
    ctl_wr 20 $flags
    ctl_wr 24 $start
    ctl_wr 8  $seq
    con
    if {![wait_halt $timeout_ms]} { catch {stop}; return "ERR timeout after $timeout_ms ms" }
    set pc [pc_now]
    if {$pc != $ZB_DEMO_SYNC_ADDR} {
        set mb [mrd -value 0x10FFFF00 14]
        return [format "ERR core halted at pc=%s (not zb_demo_sync); mailbox state=0x%X fault_pc=0x%08X fsr=0x%08X far=0x%08X" \
                $pc [lindex $mb 1] [lindex $mb 11] [lindex $mb 12] [lindex $mb 13]]
    }
    if {[ctl_rd 28] != $seq} { return "ERR done_seq mismatch" }
    set processed [ctl_rd 40]
    if {$processed > 0} { mrd -bin -file $res_out $RES [expr {$processed * 32}] }
    mrd -bin -file $ctl_out $CTL 16
    return [format "DONE status=%u processed=%u batch_us=%u npu_rc=%d" [ctl_rd 32] $processed [ctl_rd 52] [ctl_rd 36]]
}

while {[gets stdin line] >= 0} {
    set line [string trim $line]
    if {$line eq ""} { continue }
    set args [regexp -all -inline {\S+} $line]
    set op [lindex $args 0]
    if {[catch {
        switch -- $op {
            RUN_IMAGES {
                lassign [lrange $args 1 end] img count flags res_out ctl_out
                dow -data $img $IMG
                # budget: ~40 ms per image + 5 s
                reply [do_request 1 $count $flags 0 $res_out $ctl_out [expr {5000 + 40 * $count}]]
            }
            RUN_BUILTIN {
                lassign [lrange $args 1 end] start count flags res_out ctl_out
                reply [do_request 2 $count $flags $start $res_out $ctl_out [expr {5000 + 40 * $count}]]
            }
            QUIT {
                ctl_wr 12 3
                ctl_wr 8 [expr {([ctl_rd 8] + 1) & 0xFFFFFFFF}]
                con
                wait_halt 3000
                reply "BYE"
                catch {disconnect}
                exit 0
            }
            default { reply "ERR unknown command: $op" }
        }
    } e]} { reply "ERR $e" }
}
catch {disconnect}
exit 0
