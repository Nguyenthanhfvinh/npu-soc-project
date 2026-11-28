read_db /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/asic/build/placed_cts.odb
set rows {}
foreach net [[ord::get_db_block] getNets] {if {[$net getSigType] ni {POWER GROUND}} {set n [llength [$net getITerms]];if {$n>100} {lappend rows [list $n [$net getName] [$net getSigType]]}}}
foreach row [lrange [lsort -integer -decreasing -index 0 $rows] 0 14] {puts "HIGH_FANOUT $row"}
help *case_analysis*
exit
