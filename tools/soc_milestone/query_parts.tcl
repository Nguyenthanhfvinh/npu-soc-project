set fd [open [file join [file dirname [info script]] ../../reports/soc_boot_20261018/vivado/installed_parts.txt] w]
puts $fd [version]
puts $fd "VCU118 matches: [get_parts -quiet *xcvu9p*]"
puts $fd "All installed parts: [get_parts -quiet]"
close $fd
exit
