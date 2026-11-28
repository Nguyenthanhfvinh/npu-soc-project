# Integration proof for the packaged IP: rebuild the ZedBoard PS+PL SoC from the IP Catalog
# (ip_repo_paths + VLNV npu-soc:ip:npu_zynq:1.1) instead of a module reference, run it to a
# bitstream, and write timing/utilization to validation/. Same PS7, interconnect, address map and
# implementation directives as fpga/zedboard/scripts/build_zedboard_soc.tcl.
# Deliberately does NOT set a global SYNTHESIS define: the IP must synthesise on its own.
set pkg  [file normalize [file join [file dirname [info script]] ..]]
set root [file normalize [file join $pkg .. ..]]
set proj [file join $pkg build validate_proj]
set rpt  [file join $pkg validation]
file delete -force $proj
file mkdir $proj $rpt
set freq 100.0
set stage preflight
if {[catch {
    create_project -force npu_zynq_validate $proj -part xc7z020clg484-1
    set_param general.maxThreads 8
    set_property ip_repo_paths [list $pkg] [current_project]
    update_ip_catalog -rebuild
    set vlnv [get_ipdefs -filter {VLNV =~ npu-soc:ip:npu_zynq:1.1}]
    if {[llength $vlnv] != 1} {error "IP npu-soc:ip:npu_zynq:1.1 not found in catalog"}
    add_files -fileset constrs_1 -norecurse [file join $root fpga zedboard constraints zedboard.xdc]

    set stage block_design
    create_bd_design zedboard_soc
    set ps7 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0]
    set_property -dict [list CONFIG.preset {ZedBoard}] $ps7
    set_property -dict [list CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ $freq CONFIG.PCW_EN_CLK0_PORT {1} \
        CONFIG.PCW_EN_RST0_PORT {1} CONFIG.PCW_USE_M_AXI_GP0 {1} CONFIG.PCW_USE_S_AXI_HP0 {1} \
        CONFIG.PCW_S_AXI_HP0_DATA_WIDTH {64} CONFIG.PCW_USE_FABRIC_INTERRUPT {1} CONFIG.PCW_IRQ_F2P_INTR {1}] $ps7
    apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
        -config {make_external "FIXED_IO, DDR" Master "Disable" Slave "Disable"} $ps7
    create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 rst_ps7_100M
    set npu [create_bd_cell -type ip -vlnv npu-soc:ip:npu_zynq:1.1 npu_0]
    set_property -dict [list CONFIG.CLK_FREQ_HZ 100000000] $npu
    foreach ic {axi_gp0_ic axi_hp0_ic} {
        create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 $ic
        set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {1} CONFIG.S00_HAS_REGSLICE {4} CONFIG.M00_HAS_REGSLICE {4}] [get_bd_cells $ic]
    }
    set fclk [get_bd_pins processing_system7_0/FCLK_CLK0]
    foreach p {rst_ps7_100M/slowest_sync_clk processing_system7_0/M_AXI_GP0_ACLK processing_system7_0/S_AXI_HP0_ACLK
               axi_gp0_ic/ACLK axi_gp0_ic/S00_ACLK axi_gp0_ic/M00_ACLK axi_hp0_ic/ACLK axi_hp0_ic/S00_ACLK axi_hp0_ic/M00_ACLK npu_0/aclk} {
        connect_bd_net $fclk [get_bd_pins $p]
    }
    connect_bd_net [get_bd_pins processing_system7_0/FCLK_RESET0_N] [get_bd_pins rst_ps7_100M/ext_reset_in]
    connect_bd_net [get_bd_pins rst_ps7_100M/interconnect_aresetn] [get_bd_pins axi_gp0_ic/ARESETN] [get_bd_pins axi_hp0_ic/ARESETN]
    connect_bd_net [get_bd_pins rst_ps7_100M/peripheral_aresetn] [get_bd_pins axi_gp0_ic/S00_ARESETN] [get_bd_pins axi_gp0_ic/M00_ARESETN] \
        [get_bd_pins axi_hp0_ic/S00_ARESETN] [get_bd_pins axi_hp0_ic/M00_ARESETN] [get_bd_pins npu_0/aresetn]
    connect_bd_intf_net [get_bd_intf_pins processing_system7_0/M_AXI_GP0] [get_bd_intf_pins axi_gp0_ic/S00_AXI]
    connect_bd_intf_net [get_bd_intf_pins axi_gp0_ic/M00_AXI] [get_bd_intf_pins npu_0/s_axil]
    connect_bd_intf_net [get_bd_intf_pins npu_0/m_axi_dma] [get_bd_intf_pins axi_hp0_ic/S00_AXI]
    connect_bd_intf_net [get_bd_intf_pins axi_hp0_ic/M00_AXI] [get_bd_intf_pins processing_system7_0/S_AXI_HP0]
    connect_bd_net [get_bd_pins npu_0/irq_o] [get_bd_pins processing_system7_0/IRQ_F2P]
    connect_bd_net [get_bd_pins npu_0/leds_o] [create_bd_port -dir O -from 7 -to 0 leds_o]
    assign_bd_address -offset 0x43C00000 -range 0x00010000 \
        -target_address_space [get_bd_addr_spaces processing_system7_0/Data] [get_bd_addr_segs npu_0/s_axil/*] -force
    assign_bd_address -offset 0x00000000 -range 0x20000000 \
        -target_address_space [get_bd_addr_spaces npu_0/m_axi_dma] [get_bd_addr_segs processing_system7_0/S_AXI_HP0/HP0_DDR_LOWOCM] -force
    validate_bd_design
    save_bd_design
    set bd [get_files zedboard_soc.bd]
    set_property synth_checkpoint_mode None $bd
    generate_target all $bd
    add_files -norecurse [make_wrapper -files $bd -top]
    set_property top zedboard_soc_wrapper [current_fileset]
    update_compile_order -fileset sources_1

    set stage synthesis
    synth_design -top zedboard_soc_wrapper -part xc7z020clg484-1 -directive PerformanceOptimized -retiming
    if {[llength [get_cells -hier -quiet -filter {REF_NAME == npu_assertions}]] != 0} {error "npu_assertions leaked into synthesis"}
    set stage implementation
    opt_design -directive Explore
    place_design -directive ExtraTimingOpt
    phys_opt_design -directive AggressiveExplore
    route_design -directive AggressiveExplore
    if {[get_property SLACK [get_timing_paths -delay_type max -max_paths 1]] < 0.0} {phys_opt_design -directive AggressiveExplore}

    set stage reporting
    report_utilization -file [file join $rpt utilization_summary.txt]
    report_timing_summary -delay_type min_max -check_timing_verbose -file [file join $rpt timing_summary.txt]
    report_route_status -file [file join $rpt route_status.txt]
    report_drc -file [file join $rpt drc.txt]
    set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
    set hold  [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
    set drcs  [llength [get_drc_violations -quiet -filter {SEVERITY == Error}]]
    set luts NA; set ffs NA; set dsps NA; set bram NA
    set util  [report_utilization -return_string]
    regexp {\| Slice LUTs\s*\|\s*(\d+)} $util -> luts
    regexp {\| Slice Registers\s*\|\s*(\d+)} $util -> ffs
    regexp {\| DSPs\s*\|\s*(\d+)} $util -> dsps
    regexp {\| Block RAM Tile\s*\|\s*([\d.]+)} $util -> bram
    set stage bitstream
    set status TIMING_OR_DRC_OPEN
    if {$setup >= 0.0 && $hold >= 0.0 && $drcs == 0} {
        set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
        write_bitstream -force [file join $proj zedboard_soc_from_ip.bit]
        set status PASS_BITSTREAM_FROM_PACKAGED_IP
    }
    set fd [open [file join $rpt validation.json] w]
    puts $fd "\{\"status\":\"$status\",\"ip_vlnv\":\"npu-soc:ip:npu_zynq:1.1\",\"flow\":\"IP Catalog instance in ZedBoard PS+PL BD, no global SYNTHESIS define\",\"part\":\"xc7z020clg484-1\",\"freq_mhz\":$freq,\"setup_wns_ns\":$setup,\"hold_whs_ns\":$hold,\"slice_luts\":$luts,\"slice_registers\":$ffs,\"dsp48e1\":$dsps,\"bram_tiles\":$bram,\"drc_errors\":$drcs\}"
    close $fd
    puts "VALIDATE_RESULT: status=$status setup=$setup hold=$hold LUT=$luts FF=$ffs DSP=$dsps BRAM=$bram DRC=$drcs"
} msg opts]} {
    set fd [open [file join $rpt failure.txt] w]
    puts $fd "Failed stage: $stage\n$msg\n[dict get $opts -errorinfo]"
    close $fd
    puts stderr "VALIDATE FAILED at $stage: $msg"
    exit 1
}
# Timing/DRC failure must not look like success to the caller (package_ip.py checks rc and validation.json).
if {$status ne "PASS_BITSTREAM_FROM_PACKAGED_IP"} {
    puts stderr "VALIDATE FAILED: status=$status"
    exit 2
}
exit 0
