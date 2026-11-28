# 1-Click XSDB / Vitis JTAG Programming & Post-Halt Mailbox Verification Script for ZedBoard
# Usage (from PowerShell / Command Prompt with ZedBoard JTAG + UART cables plugged in):
#   C:\Xilinx\2025.1\Vitis\bin\xsdb.bat fpga/zedboard/sw/program_zedboard.tcl
#
# Design note on JTAG mailbox readback:
#   On Zynq-7000, XSDB memory reads (`mrd`) on Cortex-A9 require the core to be halted in Debug
#   state (live `mrd` while Cortex-A9 is Running is not guaranteed on Zynq-7000 AHB-AP/DAP).
#   Therefore, this script places an ARMv7-A hardware breakpoint at `_zb_jtag_done` (reached after
#   UART flush + DSB on PASS, FAIL, or CPU exception), lets Cortex-A9 #0 run completely undisturbed
#   while UART1 streams live output, waits for core halt (or issues `stop` on timeout), and ONLY
#   reads the Non-Cacheable DDR3 mailbox (`0x10FF_FF00`) after Cortex-A9 #0 is guaranteed halted.
#
# Hardware setup checklist before running:
#   1. Jumpers JP7..JP11 = all GND (JTAG boot mode)
#   2. Micro-USB PROG (J17) + Micro-USB UART (J14, 115200 8N1) connected to PC
#   3. Power switch SW8 = ON (green power LED LD13 lit)

set sw_dir  {D:/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/fpga/zedboard/sw}
set root    [file normalize [file join $sw_dir ..]]
set rpt_dir [file join $root reports soc_100mhz]
set xsa     [file join $rpt_dir zedboard_soc_wrapper.xsa]
set bit     [file join $rpt_dir zedboard_soc_wrapper.bit]
set elf     [file join $sw_dir build zedboard_npu_mnist.elf]
set sym_tcl [file join $sw_dir build zedboard_symbols.tcl]

foreach f [list $xsa $bit $elf] {
    if {![file exists $f]} {
        error "Missing required bring-up artifact: $f"
    }
}

set ZB_JTAG_DONE_ADDR ""
if {[file exists $sym_tcl]} {
    source $sym_tcl
}

puts "========================================================================"
puts " ZedBoard Zynq-7020 (100 MHz NPU SoC) JTAG Bring-Up & Verification"
puts "========================================================================"
puts "Connecting to hw_server..."
connect

# Extract ps7_init.tcl from exported XSA
set hw_tmp [file join $sw_dir build hw_handoff]
file mkdir $hw_tmp
exec tar -xf $xsa -C $hw_tmp ps7_init.tcl

puts "\[1/4\] Resetting Zynq-7020 APU / System..."
targets -set -nocase -filter {name =~ "APU*"}
rst -system
after 500

puts "\[2/4\] Programming PL Bitstream: $bit"
fpga -file $bit

puts "\[3/4\] Running ps7_init & ps7_post_config (DDR3 533 MHz, FCLK0 100 MHz, UART1 50 MHz, Level Shifters)..."
targets -set -nocase -filter {name =~ "APU*"}
source [file join $hw_tmp ps7_init.tcl]
ps7_init
ps7_post_config
source {D:/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/fpga/zedboard/scripts/set_fclk0.tcl}
zb_set_fclk0 5 4
after 100

puts "\[4/4\] Downloading & Launching ARM Cortex-A9 Firmware: $elf"
targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
rst -processor
after 50
dow $elf

# Arm hardware breakpoint at _zb_jtag_done so Cortex-A9 #0 halts automatically when finished
set bp_id ""
if {$ZB_JTAG_DONE_ADDR ne ""} {
    if {[catch {set bp_id [bpadd -addr $ZB_JTAG_DONE_ADDR -type hw]}]} {
        catch {set bp_id [bpadd -addr $ZB_JTAG_DONE_ADDR]}
    }
}
if {$bp_id eq ""} {
    catch {set bp_id [bpadd -addr &_zb_jtag_done]}
}

con

puts "Waiting for Cortex-A9 #0 completion breakpoint (live log streaming on UART1 @ 115200 8N1)..."
set timeout_iters 120
set halted 0
for {set i 0} {$i < $timeout_iters} {incr i} {
    after 500
    if {[catch {set core_state [state]}]} {
        continue
    }
    if {![string match -nocase "*running*" $core_state]} {
        set halted 1
        puts "  Cortex-A9 #0 halted cleanly ($core_state) after [expr {($i + 1) * 500}] ms."
        break
    }
}

if {!$halted} {
    puts "  Timeout (30 s) reached while Running; issuing explicit CPU stop before mailbox read..."
    catch {stop}
    after 100
}

if {$bp_id ne ""} {
    catch {bpremove $bp_id}
}

# Read Non-Cacheable DDR3 mailbox (0x10FF_FF00) ONLY now that Cortex-A9 #0 is halted
set mb_base 0x10FFFF00
if {[catch {set words [mrd -value $mb_base 14]} mrd_err]} {
    puts "ERROR: JTAG mailbox read failed on halted Cortex-A9 #0: $mrd_err"
    disconnect
    exit 4
}

set magic      [lindex $words 0]
set state      [lindex $words 1]
set stage      [lindex $words 2]
set prog       [lindex $words 3]
set mlp_ok     [lindex $words 4]
set cnn_ok     [lindex $words 5]
set mismatches [lindex $words 6]
set irq_cnt    [lindex $words 7]
set gemm256    [lindex $words 8]
set mlp_us     [lindex $words 9]
set cnn_us     [lindex $words 10]
set fault_pc   [lindex $words 11]
set fault_fsr  [lindex $words 12]
set fault_far  [lindex $words 13]

puts "------------------------------------------------------------------------"
if {$magic != 0x5A424D42} {
    puts [format "JTAG MAILBOX NOT INITIALIZED (magic=0x%08X)" $magic]
    disconnect
    exit 2
} elseif {$state == 0xDEAD} {
    puts [format "CPU EXCEPTION (type=%d) at PC=0x%08X | FSR=0x%08X | FAR=0x%08X" $prog $fault_pc $fault_fsr $fault_far]
    disconnect
    exit 3
} elseif {$state == 2} {
    puts [format "ZEDBOARD HARDWARE RESULT : PASS"]
    puts [format "  MLP Accuracy           : %d / 100" $mlp_ok]
    puts [format "  CNN Accuracy           : %d / 100" $cnn_ok]
    puts [format "  Bit-Exact Mismatches   : %d" $mismatches]
    puts [format "  GIC ID 61 IRQs Handled : %d (expected 4)" $irq_cnt]
    puts [format "  256x256x256 PL Cycles  : %u (@ 100.0 MHz)" $gemm256]
    puts [format "  100-img MLP-Turbo Time : %u us" $mlp_us]
    puts [format "  100-img CNN-Turbo Time : %u us" $cnn_us]
    puts "------------------------------------------------------------------------"
    disconnect
    exit 0
} else {
    puts [format "ZEDBOARD HARDWARE RESULT : INCOMPLETE/FAIL (state=0x%X stage=%d prog=%d mlp=%d cnn=%d mism=%d irqs=%d)" \
          $state $stage $prog $mlp_ok $cnn_ok $mismatches $irq_cnt]
    disconnect
    exit 1
}
