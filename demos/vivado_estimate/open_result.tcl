set here [file dirname [file normalize [info script]]]
set f [open "$here/LATEST.txt" r]
set out [string trim [read $f]]
close $f
open_checkpoint "$out/npu_routed.dcp"
report_utilization -name npu_utilization
report_timing_summary -delay_type min_max -name npu_timing
report_power -name npu_vectorless_power
puts "Routed NPU opened. Reports and checkpoints: $out"
