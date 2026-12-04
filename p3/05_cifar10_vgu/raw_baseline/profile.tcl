# One reset and binary capture per pass. Input and result regions use cached DDR.
# Control block at 0x10fe0000: [0] magic, [1] diagnostic, [2] result bytes, [3] mode (0 raw,
# 1 vgu), [4] status, [5] detail, [6] image index (see baseline.c).
proc capture {bit init elf done input is_diagnostic mode expected output} {
    targets -set -nocase -filter {name =~ "APU*"}
    rst -system
    after 500
    fpga -file $bit
    targets -set -nocase -filter {name =~ "APU*"}
    uplevel #0 [list source $init]
    ps7_init
    ps7_post_config
    set fclk [mrd -force -value 0xf8000170]
    set div0 [expr {($fclk >> 8) & 63}]
    set div1 [expr {($fclk >> 20) & 63}]
    puts [format "FCLK0_CTRL=0x%08x div0=%d div1=%d" $fclk $div0 $div1]
    if {(($fclk >> 4) & 3) != 0 || $div0 * $div1 != 10} {
        error "unexpected FCLK0 source/divider for 100 MHz"
    }
    targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
    rst -processor
    after 100
    dow $elf
    dow -data $input 0x04000000
    mwr 0x10fe0000 0x43494632
    mwr 0x10fe0004 $is_diagnostic
    mwr 0x10fe0008 0
    mwr 0x10fe000c $mode
    mwr 0x10fe0010 0xffffffff
    set bp [bpadd -addr $done -type hw]
    con
    set deadline [expr {[clock seconds] + 300}]
    while {1} {
        after 500
        if {![string match -nocase "*running*" [state]]} break
        if {[clock seconds] >= $deadline} {
            stop
            error "CPU timeout"
        }
    }
    set regs [rrd -no-bits pc]
    set bytes [mrd -value 0x10fe0008]
    set status [mrd -value 0x10fe0010]
    set detail [mrd -value 0x10fe0014]
    set image [mrd -value 0x10fe0018]
    puts [format "status=%d detail=0x%08x image=%d" $status $detail $image]
    puts "CPU $regs, result bytes=$bytes, mailbox=[mrd -value 0x10ffff00 14]"
    if {![regexp -nocase {pc:\s*([[:xdigit:]]+)} $regs -> value]
        || [scan $value %x] != $done || $status != 0 || $bytes != $expected} {
        error "CPU stopped without a complete output"
    }
    bpremove $bp
    mrd -bin -file $output 0x05000000 [expr {($bytes+3)/4}]
}
if {[catch {
    if {[llength $argv] != 9} {error "expected BIT INIT ELF DONE INPUT DIAGNOSTIC MODE BYTES OUTPUT"}
    connect
    capture {*}$argv
} reason]} {
    puts stderr $reason
    catch {disconnect}
    exit 1
}
disconnect
exit 0
