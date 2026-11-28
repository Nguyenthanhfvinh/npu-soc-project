"""Call installed Windows Vivado through WSL interoperability, preserving logs."""
from pathlib import Path
import json,subprocess
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'reports/soc_boot_20261018/vivado';OUT.mkdir(exist_ok=True)
def win(p):return subprocess.check_output(['wslpath','-w',str(p)],text=True).strip()
args=['/mnt/c/Windows/System32/cmd.exe','/c',r'C:\Xilinx\2025.1\Vivado\bin\vivado.bat','-mode','batch','-source',win(ROOT/'tools/soc_milestone/implement_vcu118.tcl'),'-log',win(OUT/'vivado.log'),'-journal',win(OUT/'vivado.jou')]
with (OUT/'invocation.txt').open('w') as stream:
 stream.write(repr(args)+'\n');stream.flush();r=subprocess.run(args,cwd=OUT,stdout=stream,stderr=subprocess.STDOUT,timeout=1800)
if r.returncode:raise ValueError('Vivado failed, inspect '+str(OUT/'invocation.txt'))
print((OUT/'implementation.json').read_text(),flush=True)
