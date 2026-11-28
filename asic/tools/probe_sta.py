"""Check STA command units against the tool's human-readable report."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, BUILD, LIB
from physical import tool_env

script = BUILD / "sta_probe.tcl"
script.write_text(f"""read_liberty {LIB}
read_lef {HERE / 'platform/nangate45/lef/NangateOpenCellLibrary.tech.lef'}
read_lef {HERE / 'platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef'}
read_verilog {BUILD / 'npu_asic_mapped.v'}
link_design npu_asic_top
read_sdc {HERE / 'constraints/npu_asic.sdc'}
report_worst_slack -max
report_worst_slack -min
puts "RAW_MAX=[sta::worst_slack -max]"
puts "UI_MAX=[sta::time_sta_ui [sta::worst_slack -max]]"
puts "RAW_TNS=[sta::total_negative_slack -max]"
exit
""")
result = subprocess.run([str(HERE / "toolchain/openroad/usr/bin/openroad"), "-exit", str(script)],
                        capture_output=True, text=True, env=tool_env())
print(result.stdout, result.stderr)
raise SystemExit(result.returncode)
