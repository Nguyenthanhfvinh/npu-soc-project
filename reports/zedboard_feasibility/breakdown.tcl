open_checkpoint [file join [file dirname [info script]] npu_platform_routed.dcp]
set paths [get_timing_paths -delay_type max -max_paths 20000 -nworst 1 -slack_lesser_than 0]
array set worst {}; array set cnt {}
foreach p $paths {
  set ep [get_property NAME [get_property ENDPOINT_PIN $p]]
  set sp [get_property NAME [get_property STARTPOINT_PIN $p]]
  set k "[join [lrange [split $sp /] 0 1] /] -> [join [lrange [split $ep /] 0 1] /]"
  set s [get_property SLACK $p]
  if {![info exists worst($k)] || $s < $worst($k)} {set worst($k) $s}
  incr cnt($k)
}
set fd [open [file join [file dirname [info script]] breakdown.txt] w]
foreach k [lsort [array names worst]] {puts $fd [format "%10.3f %6d  %s" $worst($k) $cnt($k) $k]}
close $fd
