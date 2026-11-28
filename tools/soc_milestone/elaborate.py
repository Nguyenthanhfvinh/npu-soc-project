"""Generate pinned full Cheshire flist and lint the actual CVA6/fabric shell."""
from pathlib import Path
import json,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];SOC=ROOT/'p4/soc_boot';OUT=ROOT/'reports/soc_boot_20261018';NATIVE=Path.home()/'npu-tests/cheshire-boot';BENDER=Path.home()/'npu-tests/tools/bender'
def run(args,timeout=300):
 r=subprocess.run(list(map(str,args)),cwd=NATIVE,capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise ValueError((r.stdout+r.stderr)[-6000:])
 return r.stdout
def path(name):return Path(run([BENDER,'-d',NATIVE,'path',name]).strip())
def sources():
 otp=path('opentitan_peripherals');plic=ROOT/'platform/cheshire_v0/generated/rv_plic'
 for p in (plic/'rtl').rglob('*'):
  if not p.is_file():continue
  target=otp/'src/rv_plic/rtl'/p.relative_to(plic/'rtl');target.parent.mkdir(parents=True,exist_ok=True)
  if not target.exists() or target.read_bytes()!=p.read_bytes():shutil.copy2(p,target)
 flist=run([BENDER,'-d',NATIVE,'script','verilator','-t','rtl','-t','cva6','-t','cv64a6_imafdchsclic_sv39_wb'])
 missing=[line for line in flist.splitlines() if line.startswith('/') and not Path(line).exists()]
 (OUT/'missing_sources.json').write_text(json.dumps(missing,indent=2)+'\n')
 # Conditional disabled peripherals do not require their generated modules.
 flist='+define+ASSERTS_OFF\n'+'\n'.join(line for line in flist.splitlines() if line not in missing)
 output=OUT/'cheshire.f'
 if not output.exists() or output.read_text()!=flist+'\n':output.write_text(flist+'\n')
 return output
def lint():
 flist=sources();args=['verilator','--lint-only','--timing','--assert','-Wno-fatal','-Wno-BLKANDNBLK','--top-module','npu_cheshire_soc','-f',flist,
 ROOT/'platform/cheshire_v0/cheshire_npu_cfg_pkg.sv',*sorted((ROOT/'p4/rtl').glob('*.sv')),ROOT/'p4/assertions/npu_assertions.sv',ROOT/'p4/platform_integration/RAMB36E2_verilator.v',*sorted(SOC.glob('*.sv'))]
 r=subprocess.run(list(map(str,args)),cwd=NATIVE,capture_output=True,text=True,timeout=300)
 (OUT/'elaboration.txt').write_text(repr(list(map(str,args)))+'\n'+r.stdout+r.stderr)
 if r.returncode:raise ValueError((r.stdout+r.stderr)[-6000:])
 print('Full pinned Cheshire/CVA6 shell elaboration PASS',flush=True)
if __name__=='__main__':lint()
