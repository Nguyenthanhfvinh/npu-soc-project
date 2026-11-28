"""Inspect constant net classification in the actual post-CTS checkpoint."""
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, BUILD, LIB
from physical import tool_env

script = BUILD / "inspect_constants.tcl"
script.write_text(f"read_liberty {LIB}\nread_db {BUILD / 'placed_cts.odb'}\n" + """
foreach net [[ord::get_db_block] getNets] {
 if {[$net getSigType] in {POWER GROUND}} {
  set drivers {}
  foreach pin [$net getITerms] {
   if {[$pin getIoType] == "OUTPUT"} {
    lappend drivers [list [[[$pin getInst] getMaster] getName] [[$pin getMTerm] getName]]
   }
  }
  puts "CONST_NET [$net getName] [$net getSigType] DRIVERS=$drivers PINS=[llength [$net getITerms]]"
 }
}
exit
""")
result = subprocess.run([str(HERE / "toolchain/openroad/usr/bin/openroad"), "-exit", str(script)],
                        capture_output=True, text=True, env=tool_env())
print(result.stdout, result.stderr)
raise SystemExit(result.returncode)
