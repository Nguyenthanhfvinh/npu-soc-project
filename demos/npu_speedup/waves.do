add wave -divider {Clock and result}
add wave /questa_tb/clk /questa_tb/rst_n /questa_tb/status /questa_tb/irq /questa_tb/passed
add wave -radix unsigned /questa_tb/job_cycles /questa_tb/read_beats /questa_tb/write_beats
add wave -divider {DMA and controller}
add wave /questa_tb/dut/mon_kind_o /questa_tb/dut/mon_stage_accept_o
add wave /questa_tb/arvalid /questa_tb/rvalid /questa_tb/awvalid /questa_tb/wvalid /questa_tb/bvalid
add wave -divider {64 PEs computing in parallel}
add wave /questa_tb/dut/comp_start /questa_tb/dut/comp_active /questa_tb/dut/comp_done
add wave -radix decimal {/questa_tb/dut/compute/array/rows[0]/cols[0]/pe/acc_o}
add wave -radix decimal {/questa_tb/dut/compute/array/rows[0]/cols[1]/pe/acc_o}
add wave -radix decimal {/questa_tb/dut/compute/array/rows[1]/cols[0]/pe/acc_o}
add wave -radix decimal {/questa_tb/dut/compute/array/rows[7]/cols[7]/pe/acc_o}
add wave -divider {Collect and store}
add wave /questa_tb/dut/col_start /questa_tb/dut/col_done /questa_tb/dut/col_we
