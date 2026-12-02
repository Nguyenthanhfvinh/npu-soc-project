# Complete ZedBoard (xc7z020clg484-1) Zynq-7020 PS + PL SoC Build Flow (100.0 MHz):
# - Instantiates Zynq7 PS (ZedBoard preset: ARM Cortex-A9 @ 667 MHz, 512 MB DDR3, UART1 MIO 48..49)
# - Connects M_AXI_GP0 (0x43C0_0000) -> zedboard_npu_subsys_v (ABI 1.0 + Isolation + PerfCounters)
# - Connects zedboard_npu_subsys_v 64-bit DMA -> S_AXI_HP0 (64-bit high-throughput DDR3 slave)
# - Connects NPU irq_o -> PS IRQ_F2P[0] (GIC ID 61) and leds_o[7:0] -> ZedBoard LD0..LD7
# - Executes Synthesis, Opt, Place, PhysOpt, Route, DRC, Bitstream (.bit), and Hardware Export (.xsa)

set here [file normalize [file dirname [info script]]]
set root [file normalize [file join $here ..]]
set proj_dir [file join $root build zedboard_soc_proj]
set rpt_dir  [file join $root reports soc_100mhz]

if {[llength $argv] >= 2} {
    set dev_dir [file normalize [lindex $argv 1]]
    set proj_dir [file join $dev_dir project]
    set rpt_dir [file join $dev_dir hardware]
    if {[file exists $proj_dir] || [file exists $rpt_dir]} {
        error "Select a new development output directory: $dev_dir"
    }
} else {
    file delete -force $proj_dir
    file delete -force [file join $rpt_dir failure.txt]
}
file mkdir $proj_dir
file mkdir $rpt_dir

set target_freq_mhz 100.0
if {[llength $argv] >= 1} {
    set target_freq_mhz [lindex $argv 0]
}
set clk_hz [expr {int($target_freq_mhz * 1000000.0)}]

set stage preflight
if {[catch {
    if {[llength [get_parts -quiet xc7z020clg484-1]] != 1} {
        error "Required ZedBoard part xc7z020clg484-1 is not installed in Vivado"
    }

    create_project zedboard_soc $proj_dir -part xc7z020clg484-1 -force
    set_param general.maxThreads 8

    # Note: Do NOT set global SYNTHESIS define before adding zedboard_npu_subsys_v.v if module ref parser inspects it;
    # set it on synth_design instead, or after BD creation.
    set rtl_sv [list \
        [file join $root rtl npu_pe.sv] \
        [file join $root rtl npu_array.sv] \
        [file join $root rtl npu_skew.sv] \
        [file join $root rtl npu_compute.sv] \
        [file join $root rtl npu_sram_macro.sv] \
        [file join $root rtl npu_scratchpad.sv] \
        [file join $root rtl m_cnn_postproc.sv] \
        [file join $root rtl m_zed_ctrl_csr.sv] \
        [file join $root rtl m_csr_sync_fifo.sv] \
        [file join $root rtl npu_collector.sv] \
        [file join $root rtl npu_csr.sv] \
        [file join $root rtl npu_controller.sv] \
        [file join $root rtl npu_axi_dma.sv] \
        [file join $root rtl npu_window_linebuf.sv] \
        [file join $root rtl npu_window_gen.sv] \
        [file join $root rtl npu_pool_pack.sv] \
        [file join $root rtl npu_isolation_guard.sv] \
        [file join $root rtl npu_axi_isolation.sv] \
        [file join $root rtl npu_top.sv] \
        [file join $root rtl npu_platform_wrapper.sv] \
        [file join $root rtl zedboard_axil_bridge.sv] \
        [file join $root rtl npu_tensor_mover.sv] \
        [file join $root rtl zedboard_npu_subsys.sv] \
    ]
    add_files -fileset sources_1 -norecurse $rtl_sv
    add_files -fileset sources_1 -norecurse [file join $root rtl zedboard_npu_subsys_v.v]
    add_files -fileset constrs_1 -norecurse [file join $root constraints zedboard.xdc]
    update_compile_order -fileset sources_1

    set stage block_design
    create_bd_design "zedboard_soc"

    # 1. Zynq7 Processing System with official ZedBoard preset
    set ps7 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0]
    set_property -dict [list CONFIG.preset {ZedBoard}] $ps7
    set_property -dict [list \
        CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ $target_freq_mhz \
        CONFIG.PCW_EN_CLK0_PORT {1} \
        CONFIG.PCW_EN_RST0_PORT {1} \
        CONFIG.PCW_USE_M_AXI_GP0 {1} \
        CONFIG.PCW_USE_S_AXI_HP0 {1} \
        CONFIG.PCW_S_AXI_HP0_DATA_WIDTH {64} \
        CONFIG.PCW_USE_FABRIC_INTERRUPT {1} \
        CONFIG.PCW_IRQ_F2P_INTR {1} \
    ] $ps7

    apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
        -config {make_external "FIXED_IO, DDR" Master "Disable" Slave "Disable"} $ps7

    # 2. Processor System Reset
    set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 rst_ps7_100M]

    # 3. NPU Subsystem Module Reference
    set npu [create_bd_cell -type module -reference zedboard_npu_subsys_v npu_subsys_0]
    set_property -dict [list CONFIG.CLK_FREQ_HZ $clk_hz] $npu

    # 4. AXI Interconnects (with full register slices for 100 MHz timing closure)
    set axi_gp0 [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_gp0_ic]
    set_property -dict [list \
        CONFIG.NUM_SI {1} \
        CONFIG.NUM_MI {1} \
        CONFIG.S00_HAS_REGSLICE {4} \
        CONFIG.M00_HAS_REGSLICE {4} \
    ] $axi_gp0

    set axi_hp0 [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_hp0_ic]
    set_property -dict [list \
        CONFIG.NUM_SI {1} \
        CONFIG.NUM_MI {1} \
        CONFIG.S00_HAS_REGSLICE {4} \
        CONFIG.M00_HAS_REGSLICE {4} \
    ] $axi_hp0

    # 5. Clock & Reset wiring
    set fclk [get_bd_pins processing_system7_0/FCLK_CLK0]
    connect_bd_net $fclk [get_bd_pins rst_ps7_100M/slowest_sync_clk]
    connect_bd_net $fclk [get_bd_pins processing_system7_0/M_AXI_GP0_ACLK]
    connect_bd_net $fclk [get_bd_pins processing_system7_0/S_AXI_HP0_ACLK]
    connect_bd_net $fclk [get_bd_pins axi_gp0_ic/ACLK]
    connect_bd_net $fclk [get_bd_pins axi_gp0_ic/S00_ACLK]
    connect_bd_net $fclk [get_bd_pins axi_gp0_ic/M00_ACLK]
    connect_bd_net $fclk [get_bd_pins axi_hp0_ic/ACLK]
    connect_bd_net $fclk [get_bd_pins axi_hp0_ic/S00_ACLK]
    connect_bd_net $fclk [get_bd_pins axi_hp0_ic/M00_ACLK]
    connect_bd_net $fclk [get_bd_pins npu_subsys_0/aclk]

    connect_bd_net [get_bd_pins processing_system7_0/FCLK_RESET0_N] [get_bd_pins rst_ps7_100M/ext_reset_in]
    connect_bd_net [get_bd_pins rst_ps7_100M/interconnect_aresetn] [get_bd_pins axi_gp0_ic/ARESETN]
    connect_bd_net [get_bd_pins rst_ps7_100M/interconnect_aresetn] [get_bd_pins axi_hp0_ic/ARESETN]

    set periph_rstn [get_bd_pins rst_ps7_100M/peripheral_aresetn]
    connect_bd_net $periph_rstn [get_bd_pins axi_gp0_ic/S00_ARESETN]
    connect_bd_net $periph_rstn [get_bd_pins axi_gp0_ic/M00_ARESETN]
    connect_bd_net $periph_rstn [get_bd_pins axi_hp0_ic/S00_ARESETN]
    connect_bd_net $periph_rstn [get_bd_pins axi_hp0_ic/M00_ARESETN]
    connect_bd_net $periph_rstn [get_bd_pins npu_subsys_0/aresetn]

    # 6. AXI Control & 64-bit High-Performance DMA wiring
    connect_bd_intf_net [get_bd_intf_pins processing_system7_0/M_AXI_GP0] [get_bd_intf_pins axi_gp0_ic/S00_AXI]
    connect_bd_intf_net [get_bd_intf_pins axi_gp0_ic/M00_AXI] [get_bd_intf_pins npu_subsys_0/s_axil]

    connect_bd_intf_net [get_bd_intf_pins npu_subsys_0/m_axi_dma] [get_bd_intf_pins axi_hp0_ic/S00_AXI]
    connect_bd_intf_net [get_bd_intf_pins axi_hp0_ic/M00_AXI] [get_bd_intf_pins processing_system7_0/S_AXI_HP0]

    # 7. Interrupt & ZedBoard User LEDs
    connect_bd_net [get_bd_pins npu_subsys_0/irq_o] [get_bd_pins processing_system7_0/IRQ_F2P]
    set leds_port [create_bd_port -dir O -from 7 -to 0 leds_o]
    connect_bd_net [get_bd_pins npu_subsys_0/leds_o] $leds_port

    # 8. Address Assignments
    assign_bd_address -offset 0x43C00000 -range 0x00010000 \
        -target_address_space [get_bd_addr_spaces processing_system7_0/Data] \
        [get_bd_addr_segs npu_subsys_0/s_axil/reg0] -force

    assign_bd_address -offset 0x00000000 -range 0x20000000 \
        -target_address_space [get_bd_addr_spaces npu_subsys_0/m_axi_dma] \
        [get_bd_addr_segs processing_system7_0/S_AXI_HP0/HP0_DDR_LOWOCM] -force

    validate_bd_design
    save_bd_design

    set bd_file [get_files zedboard_soc.bd]
    set_property synth_checkpoint_mode None $bd_file
    generate_target all $bd_file

    set wrapper_path [make_wrapper -files $bd_file -top]
    add_files -norecurse $wrapper_path
    set_property top zedboard_soc_wrapper [current_fileset]
    set_property verilog_define {SYNTHESIS} [current_fileset]
    update_compile_order -fileset sources_1

    # 9. Global Synthesis + Implementation
    set stage synthesis
    synth_design -top zedboard_soc_wrapper -part xc7z020clg484-1 -directive PerformanceOptimized -retiming
    report_utilization -hierarchical -file [file join $rpt_dir synth_utilization_hier.txt]

    set stage optimization
    opt_design -directive Explore

    set stage placement
    place_design -directive ExtraTimingOpt
    phys_opt_design -directive AggressiveExplore

    set stage routing
    route_design -directive AggressiveExplore
    if {[get_property SLACK [get_timing_paths -delay_type max -max_paths 1]] < 0.0} {
        phys_opt_design -directive AggressiveExplore
    }

    set stage reporting
    report_utilization -file [file join $rpt_dir utilization_summary.txt]
    report_utilization -hierarchical -file [file join $rpt_dir routed_utilization_hier.txt]
    report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file [file join $rpt_dir timing_summary.txt]
    report_timing -delay_type max -max_paths 20 -nworst 1 -file [file join $rpt_dir setup_paths.txt]
    report_route_status -file [file join $rpt_dir route_status.txt]
    report_drc -file [file join $rpt_dir drc.txt]
    write_checkpoint -force [file join $rpt_dir zedboard_soc_routed.dcp]

    set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
    set hold  [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
    set luts  [llength [get_cells -hier -filter {REF_NAME =~ LUT*}]]
    set ffs   [llength [get_cells -hier -filter {REF_NAME =~ FD*}]]
    set dsps  [llength [get_cells -hier -filter {REF_NAME == DSP48E1}]]
    set brams [llength [get_cells -hier -filter {REF_NAME == RAMB36E1 || REF_NAME == RAMB18E1}]]
    set drcs  [llength [get_drc_violations -filter {SEVERITY == Error}]]

    set bit_file [file join $rpt_dir zedboard_soc_wrapper.bit]
    set xsa_file [file join $rpt_dir zedboard_soc_wrapper.xsa]

    if {$setup >= 0.0 && $hold >= 0.0 && $drcs == 0} {
        set stage bitstream
        set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
        write_bitstream -force $bit_file
        set impl_dir [file join $proj_dir zedboard_soc.runs impl_1]
        file mkdir $impl_dir
        file copy -force $bit_file [file join $impl_dir zedboard_soc_wrapper.bit]
        write_hw_platform -fixed -force -file $xsa_file
        set status_str "PASS_BITSTREAM_AND_XSA_READY"
    } else {
        set status_str "TIMING_OR_DRC_OPEN"
    }

    set fd [open [file join $rpt_dir implementation.json] w]
    puts $fd "\{\"status\":\"$status_str\",\"scope\":\"Full ZedBoard Zynq-7020 PS + PL NPU SoC\",\"part\":\"xc7z020clg484-1\",\"freq_mhz\":$target_freq_mhz,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"lut_cells_by_prefix\":$luts,\"ff\":$ffs,\"dsp\":$dsps,\"bram\":$brams,\"drc_errors\":$drcs,\"bitstream\":\"zedboard_soc_wrapper.bit\",\"xsa\":\"zedboard_soc_wrapper.xsa\"\}"
    close $fd
    puts "ZEDBOARD_SOC_RESULT: status=$status_str, freq=${target_freq_mhz}MHz, setup=${setup}ns, hold=${hold}ns, LUT=$luts, FF=$ffs, DSP=$dsps, BRAM=$brams, DRC=$drcs"
} message options]} {
    set fd [open [file join $rpt_dir failure.txt] w]
    puts $fd "Failed stage: $stage"
    puts $fd $message
    puts $fd [dict get $options -errorinfo]
    close $fd
    puts stderr "ZedBoard SoC build failed at $stage: $message"
    exit 1
}
exit
