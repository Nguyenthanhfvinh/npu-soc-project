"""Preserve milestone inputs and inspect native implementation tools."""
from pathlib import Path
import hashlib,json,shutil,subprocess
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/platform_wrapper_20261018/before'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if not OUT.exists():
 OUT.mkdir(parents=True)
 for name in ['p4','platform/cheshire_v0']:
  shutil.copytree(ROOT/name,OUT/name,ignore=shutil.ignore_patterns('__pycache__','build','.build'))
 for name in ['PROJECT_STATUS_REPORT.md','PROJECT_STATUS_AUDIT.json']:
  shutil.copyfile(ROOT/name,OUT/name)
 files={p.relative_to(OUT).as_posix():sha(p) for p in OUT.rglob('*') if p.is_file()}
 (OUT/'SNAPSHOT.json').write_text(json.dumps(files,indent=2)+'\n')
print('Milestone inputs preserved',OUT)
for name,args in [('verilator',['--version']),('yosys',['-V']),('sby',['--version']),('yosys-smtbmc',['--help']),('z3',['--version']),('boolector',['--version'])]:
 print(name,shutil.which(name),flush=True)
 if shutil.which(name):
  r=subprocess.run([name,*args],capture_output=True,text=True);print((r.stdout+r.stderr)[:120])
lib=Path('/usr/share/yosys/xilinx/cells_sim.v')
if lib.exists():
 lines=lib.read_text().splitlines()
 for i,line in enumerate(lines):
  if 'module RAMB36E2' in line:print('\n'.join(lines[i:i+100]))
