set tb   /zedboard_subsys_tb
set core /zedboard_subsys_tb/dut/u_impl/u_npu_wrapper/core
add wave -divider {Clock / reset / IRQ / LEDs}
add wave $tb/aclk $tb/aresetn $tb/irq
add wave -radix binary $tb/leds
add wave -divider {AXI4-Lite (M_AXI_GP0 -> CSR)}
add wave $tb/awvalid $tb/awready -radix hex $tb/awaddr $tb/wdata
add wave $tb/wvalid $tb/wready $tb/bvalid $tb/bready
add wave $tb/arvalid $tb/arready -radix hex $tb/araddr $tb/rdata
add wave $tb/rvalid $tb/rready
add wave -divider {CSR / controller}
add wave -radix unsigned $core/csr/status_word
add wave $core/csr_start $core/csr_busy $core/csr_idle $core/csr_quiesce $core/csr_a_bcast
add wave -radix unsigned $core/controller/state_q $core/m $core/n $core/k
add wave $core/job_done $core/job_error
add wave -divider {S_AXI_HP0 64-bit DMA}
add wave $tb/m_arvalid $tb/m_arready -radix hex $tb/m_araddr -radix unsigned $tb/m_arlen
add wave $tb/m_rvalid $tb/m_rready $tb/m_rlast -radix hex $tb/m_rdata
add wave $tb/m_awvalid $tb/m_awready -radix hex $tb/m_awaddr -radix unsigned $tb/m_awlen
add wave $tb/m_wvalid $tb/m_wready $tb/m_wlast -radix hex $tb/m_wdata $tb/m_wstrb
add wave $tb/m_bvalid $tb/m_bready
add wave -divider {Ping-pong scratchpad / compute / collect}
add wave $core/buffer_we -radix unsigned $core/buffer_word
add wave $core/wr_bank $core/rd_bank $core/bg_busy
add wave $core/comp_start $core/comp_active $core/comp_done
add wave $core/col_start $core/col_done $core/col_we
add wave -divider {X/Z monitor}
add wave -radix unsigned /zedboard_xcheck/x_errors /zedboard_xcheck/checked_cycles
