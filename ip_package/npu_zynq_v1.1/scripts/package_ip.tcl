# Package the ZedBoard-optimised NPU subsystem as a Vivado IP-Catalog IP (IP-XACT component.xml).
# Run by ../package_ip.py:  vivado -mode batch -source scripts/package_ip.tcl
# VLNV: npu-soc:ip:npu_zynq:1.1   Top: zedboard_npu_subsys_v (Verilog-2001 wrapper with X_INTERFACE_INFO)
set pkg  [file normalize [file join [file dirname [info script]] ..]]
set tmp  [file join $pkg build package_proj]
file delete -force $tmp
file delete -force [file join $pkg component.xml] [file join $pkg xgui]

create_project -force npu_zynq_pkg $tmp -part xc7z020clg484-1
set rtl [lsort [glob [file join $pkg rtl *.sv]]]
lappend rtl [file join $pkg rtl zedboard_npu_subsys_v.v]
add_files -norecurse $rtl
set_property top zedboard_npu_subsys_v [current_fileset]
update_compile_order -fileset sources_1

ipx::package_project -root_dir $pkg -vendor npu-soc -library ip -taxonomy /UserIP -force
set core [ipx::current_core]
set_property name             npu_zynq                                        $core
set_property version          1.1                                             $core
set_property display_name     "NPU INT8 GEMM 8x8 (Zynq-7000, 100 MHz)"        $core
set_property description      "Output-stationary 8x8 INT8 GEMM accelerator, ABI 1.0 (25 CSR) + supervisor isolation + ZED1 perf counters. AXI4-Lite control, 64-bit AXI4 DMA master, level IRQ." $core
set_property vendor_display_name "NPU SoC project"                            $core
set_property company_url      ""                                              $core
set_property supported_families {zynq Production artix7 Production} $core
set_property core_revision    1                                               $core

# Control window: 0x0000 CSR (ABI 1.0) | 0x1000 supervisor isolation | 0x2000 ZED1 extension = 64 KiB map
set mm [ipx::get_memory_maps s_axil -of_objects $core]
set blk [ipx::get_address_blocks -of_objects $mm]
if {[llength $blk] == 0} {set blk [ipx::add_address_block reg0 $mm]}
set_property name  reg0  $blk
set_property range 65536 $blk
set_property width 32    $blk

# User-visible parameters (customisation GUI)
foreach {p disp} {CLK_FREQ_HZ "Clock frequency (Hz)" DMA_ADDR_BITS "DMA address bits" DMA_FIRST "Allowed DMA window first byte" DMA_LAST "Allowed DMA window last byte"} {
    set up [ipx::get_user_parameters $p -of_objects $core]
    if {$up ne ""} {set_property display_name $disp $up}
}

ipx::create_xgui_files $core
ipx::update_checksums  $core
set errs [ipx::check_integrity -quiet $core]
ipx::save_core $core
# package_project first writes an xgui file under the HDL top name; only npu_zynq_v1_1.tcl is referenced.
foreach f [glob -nocomplain [file join $pkg xgui *.tcl]] {
    if {[file tail $f] ne "npu_zynq_v1_1.tcl"} {file delete -force $f}
}
puts "PACKAGE_RESULT: vlnv=[get_property VLNV $core] integrity_messages=[llength $errs]"
puts "INTERFACES: [lsort [get_property NAME [ipx::get_bus_interfaces -of_objects $core]]]"
puts "PARAMETERS: [lsort [get_property NAME [ipx::get_user_parameters -of_objects $core]]]"
close_project
exit
