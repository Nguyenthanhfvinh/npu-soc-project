"""Deterministic two-state lowering of UNISIM input pull defaults only.

All primitive input ports in npu_sram_macro are driven 0/1. Verilator cannot
elaborate vendor Z-sensitive pull defaults on these input pins. The original
vendor file remains unchanged; RAM, timing and collision logic are retained.
This model does not support floating primitive input pins.
"""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent
def generate():
 src=HERE.parents[1]/'platform/cheshire_v0/vendor/xilinx/RAMB36E2.v'
 data=src.read_text()
 n=m=0
 lines=data.splitlines(keepends=True)
 for i,line in enumerate(lines):
  if line.lstrip().startswith('assign ') and re.search(r'_in(?:\[\d+\])? =',line):
   line,a=re.subn(r"\([^()\n]+ !== 1'bz\)","(1'b1)",line)
   line,b=re.subn(r"\([^()\n]+ === 1'bz\)","(1'b0)",line)
   n+=a;m+=b;lines[i]=line
 data=''.join(lines)
 data=data.replace('tri0 glblGSR','wire glblGSR')
 out=HERE/'RAMB36E2_verilator.v'
 if not out.exists() or out.read_text()!=data:out.write_text(data)
 meta=HERE/'UNISIM_COMPAT.json'
 value=json.dumps({'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'lowered_not_z':n,'lowered_z':m,'output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'boundary':'All primitive inputs must be driven binary; no floating pins supported.'},indent=2)+'\n'
 if not meta.exists() or meta.read_text()!=value:meta.write_text(value)
 return out
if __name__=='__main__':generate()

