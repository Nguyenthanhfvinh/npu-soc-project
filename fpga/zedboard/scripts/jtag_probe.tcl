# XSDB JTAG probe for ZedBoard: checks that a Digilent cable and the Zynq-7020 targets are visible.
# Exit 0 = Zynq-7020 (xc7z020 + Cortex-A9) found, 1 = hw_server connect failed, 2 = no Zynq target.
if {[catch {connect} err]} {
    puts "PROBE_FAIL connect: $err"
    exit 1
}
after 1500
set t ""
catch {set t [targets]}
puts "---- JTAG targets ----"
puts $t
puts "----------------------"
if {[string match -nocase "*xc7z020*" $t] && [string match -nocase "*Cortex-A9*" $t]} {
    puts "PROBE_OK"
    catch {disconnect}
    exit 0
}
puts "PROBE_FAIL no Zynq-7020 target (board power off, PROG cable J17 unplugged, or boot jumpers not JTAG)"
catch {disconnect}
exit 2
