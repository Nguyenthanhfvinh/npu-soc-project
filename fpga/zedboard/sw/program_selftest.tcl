# XSDB JTAG script for the NPU robustness self-test (sw/build/zedboard_npu_selftest.elf).
# Same flow as program_zedboard.tcl (system reset -> bitstream -> ps7_init -> ELF -> run to the
# _zb_jtag_done breakpoint -> read the 0x10FF_FF00 mailbox while the core is halted), with the
# self-test ELF and its own result decoding. Normally launched via scripts\selftest.cmd.
#
#   C:\Xilinx\2025.1\Vitis\bin\xsdb.bat fpga/zedboard/sw/program_selftest.tcl

set sw_dir  [file normalize [file dirname [info script]]]
set root    [file normalize [file join $sw_dir ..]]
set rpt_dir [file join $root reports soc_100mhz]
set xsa     [file join $rpt_dir zedboard_soc_wrapper.xsa]
set bit     [file join $rpt_dir zedboard_soc_wrapper.bit]
set elf     [file join $sw_dir build zedboard_npu_selftest.elf]
set sym_tcl [file join $sw_dir build zedboard_selftest_symbols.tcl]

foreach f [list $xsa $bit $elf $sym_tcl] {
    if {![file exists $f]} {
        error "Missing required self-test artifact: $f"
    }
}
set ZB_JTAG_DONE_ADDR ""
source $sym_tcl

puts "========================================================================"
puts " ZedBoard NPU robustness self-test (error paths, recovery, size limits)"
puts "========================================================================"
connect

set hw_tmp [file join $sw_dir build hw_handoff]
file mkdir $hw_tmp
exec tar -xf $xsa -C $hw_tmp ps7_init.tcl

puts "\[1/4\] Resetting Zynq-7020 APU / System..."
targets -set -nocase -filter {name =~ "APU*"}
rst -system
after 500

puts "\[2/4\] Programming PL Bitstream: $bit"
fpga -file $bit

puts "\[3/4\] Running ps7_init & ps7_post_config..."
targets -set -nocase -filter {name =~ "APU*"}
source [file join $hw_tmp ps7_init.tcl]
ps7_init
ps7_post_config
after 100

puts "\[4/4\] Downloading & Launching self-test firmware: $elf"
targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
rst -processor
after 50
dow $elf

set bp_id ""
if {[catch {set bp_id [bpadd -addr $ZB_JTAG_DONE_ADDR -type hw]}]} {
    catch {set bp_id [bpadd -addr $ZB_JTAG_DONE_ADDR]}
}
con

puts "Waiting for the self-test to finish (UART1 shows each test)..."
set timeout_iters 240
set halted 0
for {set i 0} {$i < $timeout_iters} {incr i} {
    after 500
    if {[catch {set core_state [state]}]} { continue }
    if {![string match -nocase "*running*" $core_state]} {
        set halted 1
        puts "  Cortex-A9 #0 halted ($core_state) after [expr {($i + 1) * 500}] ms."
        break
    }
}
if {!$halted} {
    puts "  Timeout (120 s) while Running; stopping the CPU before the mailbox read..."
    catch {stop}
    after 100
}
if {$bp_id ne ""} { catch {bpremove $bp_id} }

if {[catch {set words [mrd -value 0x10FFFF00 14]} mrd_err]} {
    puts "ERROR: JTAG mailbox read failed: $mrd_err"
    disconnect
    exit 4
}
set magic   [lindex $words 0]
set state   [lindex $words 1]
set stage   [lindex $words 2]
set run     [lindex $words 3]
set passed  [lindex $words 4]
set total   [lindex $words 5]
set failed  [lindex $words 6]
set irqs    [lindex $words 7]
set aborts  [lindex $words 8]
set fpc     [lindex $words 11]
set ffsr    [lindex $words 12]
set ffar    [lindex $words 13]

puts "------------------------------------------------------------------------"
if {$magic != 0x5A424D42} {
    puts [format "JTAG MAILBOX NOT INITIALIZED (magic=0x%08X)" $magic]
    disconnect
    exit 2
} elseif {$state == 0xDEAD} {
    puts [format "CPU EXCEPTION (type=%d) at PC=0x%08X | FSR=0x%08X | FAR=0x%08X (during group G%d, after %d tests)" \
          $run $fpc $ffsr $ffar $stage $passed]
    disconnect
    exit 3
} elseif {$state == 2} {
    puts "SELFTEST HARDWARE RESULT : PASS"
    puts [format "  Tests passed           : %d / %d" $passed $total]
    puts [format "  SLVERR aborts caught   : %d" $aborts]
    puts [format "  GIC IRQs handled       : %d" $irqs]
    puts "------------------------------------------------------------------------"
    disconnect
    exit 0
} else {
    puts [format "SELFTEST HARDWARE RESULT : FAIL (state=0x%X group=G%d run=%d passed=%d failed=%d total=%d)" \
          $state $stage $run $passed $failed $total]
    disconnect
    exit 1
}
