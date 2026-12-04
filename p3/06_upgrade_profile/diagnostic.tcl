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
    if {$kind eq "counters"} {
        # Control word 3: bit 0 mode (raw 0, VGU 1) | policy (off 2, on 4) | WG on 8 | PK on 16 (VGU only).
        # Auto (0/1) is refused here: its EXT_CTRL value depends on the probed capability.
        # Checked before connect, so a bad request never resets or loads the board.
        if {[lindex $args 1] ni {2 3 4 5 10 11 12 13 19 21 27 29}} {
            error "Need an explicit off (2/3) or on (4/5) CIFAR request, plus 8 for WG and 16 for PK (VGU only)"
        }
    }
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
        set mode [expr {$request & 1}]
        set options [expr {($request & 4) ? 12 : 0}]
        set wg [expr {($request & 8) != 0}]
        set pk [expr {($request & 16) != 0}]
        dow -data $input 0x04000000
        mwr 0x10fe0000 0x43494632
        mwr 0x10fe0004 1
        mwr 0x10fe000c $request
        set pcs [lmap p [lrange $args 2 end] {expr {wide($p)}}]
        foreach pc $pcs {lappend bps [bpadd -addr $pc -type hw]}
        puts "layer M N K EXT LAST_TOTAL LAST_COMP LAST_RD LAST_WR LAST_OVERLAP"
        foreach layer {conv1 conv2 conv3 conv4 fc10} dims {{1024 16 27} {1024 16 144} {256 32 144} {256 32 288} {1 10 2048}} \
                geom {0x01032020 0x01102020 0x01101010 0x01201010 0} pkgeom {0 0x00002020 0 0x00001010 0} {
            set conv [expr {$layer ne "fc10"}]
            set pc [run_to_breakpoint]
            if {$pc ni $pcs} {error "Unexpected PC $pc"}
            if {![regexp -nocase {r0:\s*0+\s*$} [rrd -no-bits r0]]} {error "GEMM returned an error"}
            set actual {}
            foreach addr {0x43c00038 0x43c0003c 0x43c00040} {lappend actual [expr {[mrd -value $addr]+0}]}
            if {$actual ne $dims} {error "Wrong job shape $actual"}
            set ext [mrd -value 0x43c02000]
            # PK applies to the two pooled convolutions only.
            set pooled [expr {$pk && $pkgeom != 0}]
            set expected [expr {$options | (($conv && $mode) ? 96 : 0) | (($conv && $wg) ? 128 : 0) | ($pooled ? 256 : 0)}]
            if {$ext != $expected} {error "Unexpected job mode $ext, expected $expected"}
            if {$wg && $conv} {
                # WG_GEOM, WG_CAP, WG_STS: programmed geometry, version 1, no reject reason.
                set regs {}
                foreach addr {0x43c02600 0x43c02604 0x43c02608} {lappend regs [expr {[mrd -value $addr]+0}]}
                lassign $regs got cap sts
                if {$got != $geom || ($cap & 255) != 1 || ($sts & 3) != 0} {
                    error "WG readback geom=$got cap=$cap sts=$sts, expected geom=[expr {$geom+0}]"
                }
                puts [format "%s WG_GEOM=0x%08x WG_CAP=0x%08x WG_STS=0x%08x" $layer {*}$regs]
            }
            if {$pooled} {
                # PK_GEOM, PK_CAP, PK_STS: programmed geometry, v1 (128 wide, 32 channels), no reject reason.
                set regs {}
                foreach addr {0x43c02700 0x43c02704 0x43c02708} {lappend regs [expr {[mrd -value $addr]+0}]}
                lassign $regs got cap sts
                if {$got != $pkgeom || $cap != 0x00208001 || ($sts & 7) != 0} {
                    error "PK readback geom=$got cap=$cap sts=$sts, expected geom=[expr {$pkgeom+0}]"
                }
                puts [format "%s PK_GEOM=0x%08x PK_CAP=0x%08x PK_STS=0x%08x" $layer {*}$regs]
            }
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
