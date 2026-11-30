# Final bring-up only. Halted diagnostic runs are separate from latency samples.
proc run_to_breakpoint {} {
    con
    set deadline [expr {[clock seconds]+60}]
    while {[clock seconds] < $deadline} {
        after 50
        if {![string match -nocase "*running*" [state]]} {
            if {[regexp -nocase {pc:\s*([[:xdigit:]]+)} [rrd -no-bits pc] -> hex]} {
                return [scan $hex %x]
            }
            error "Cannot decode PC"
        }
    }
    stop
    error "Breakpoint timeout"
}
proc diagnostic {kind bit init elf args} {
    if {$kind eq "selftest" && [llength $args] != 2} {error "Need done PC and approved check count"}
    if {$kind eq "counters" && [llength $args] < 3} {error "Need input, mode and return PC(s)"}
    if {$kind ni {selftest counters}} {error "Unknown diagnostic"}
    connect
    targets -set -nocase -filter {name =~ "APU*"}
    rst -system
    after 500
    fpga -file $bit
    targets -set -nocase -filter {name =~ "APU*"}
    uplevel #0 [list source $init]
    ps7_init
    ps7_post_config
    set clk [mrd -force -value 0xf8000170]
    if {(($clk >> 4) & 3) || ((($clk >> 8) & 63) * (($clk >> 20) & 63) != 10)} {
        error "FCLK0 unexpected"
    }
    puts "FCLK0_CTRL=$clk"
    targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
    rst -processor
    after 100
    dow $elf
    set bps {}
    if {$kind eq "selftest"} {
        lassign $args done limit
        mwr 0x10fe0000 0x56545354
        mwr 0x10fe0008 0
        mwr 0x10fe0010 0xffffffff
        lappend bps [bpadd -addr $done -type hw]
        if {[run_to_breakpoint] != $done} {error "Unexpected self-test PC"}
        set n [mrd -value 0x10fe0008]
        set errors [mrd -value 0x10fe0010]
        puts "checks=$n failures=$errors first_failure=[mrd -value 0x10fe0014]"
        if {$n != $limit || $errors != 0} {error "Self-test gate mismatch"}
    } else {
        lassign $args input request
        # D2 control word 3: bit 0 mode (raw 0, VGU 1) | policy (off 2, on 4).
        # Auto (0/1) is refused here: its EXT_CTRL value depends on the probed capability.
        if {$request ni {2 3 4 5}} {error "Need an explicit off (2/3) or on (4/5) CIFAR request"}
        set mode [expr {$request & 1}]
        set options [expr {$request >= 4 ? 12 : 0}]
        dow -data $input 0x04000000
        mwr 0x10fe0000 0x43494632
        mwr 0x10fe0004 1
        mwr 0x10fe000c $request
        set pcs [lmap p [lrange $args 2 end] {expr {wide($p)}}]
        foreach pc $pcs {lappend bps [bpadd -addr $pc -type hw]}
        puts "layer M N K EXT LAST_TOTAL LAST_COMP LAST_RD LAST_WR LAST_OVERLAP"
        foreach layer {conv1 conv2 conv3 conv4 fc10} dims {{1024 16 27} {1024 16 144} {256 32 144} {256 32 288} {1 10 2048}} {
            set pc [run_to_breakpoint]
            if {$pc ni $pcs} {error "Unexpected PC $pc"}
            if {![regexp -nocase {r0:\s*0+\s*$} [rrd -no-bits r0]]} {error "GEMM returned an error"}
            set actual {}
            foreach addr {0x43c00038 0x43c0003c 0x43c00040} {lappend actual [expr {[mrd -value $addr]+0}]}
            if {$actual ne $dims} {error "Wrong job shape $actual"}
            set ext [mrd -value 0x43c02000]
            set expected [expr {$options | (($layer ne "fc10" && $mode) ? 96 : 0)}]
            if {$ext != $expected} {error "Unexpected job mode $ext, expected $expected"}
            set counts {}
            foreach addr {0x43c02008 0x43c0200c 0x43c02010 0x43c02014 0x43c02018} {
                lappend counts [expr {[mrd -value $addr]+0}]
            }
            puts "$layer $actual $ext $counts"
        }
    }
    foreach bp $bps {bpremove $bp}
}
if {[catch {diagnostic {*}$argv} message]} {
    puts stderr $message
    catch {disconnect}
    exit 1
}
disconnect
exit 0
