"""Pin selected source profile, host HAL tests and RV64 object (no boot claim)."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,sys
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];CHESHIRE=ROOT.parent/'cheshire'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cmd(args,**kw):
 r=subprocess.run([str(x) for x in args],capture_output=True,text=True,**kw)
 if r.returncode:raise ValueError(r.stdout+r.stderr)
 return r.stdout+r.stderr
def run():
 start=datetime.now(timezone.utc).isoformat()
 revision=cmd(['git','-c','safe.directory='+str(CHESHIRE),'-C',CHESHIRE,'rev-parse','HEAD']).strip()
 if revision!='292d2c091ffed3e194b0f437b5b3460813905e26':raise ValueError('Unpinned Cheshire')
 profile={'status':'SELECTED_CONTRACT','cheshire_revision':revision,'cva6_revision':'4c02b24fe7c04690f626776a92274da24f80d1da',
 'axi_revision':'78831b6feba265d5ee2683bbf42b4150f8a35c43',
 'target':'VCU118 xcvu9p-flga2104-2L-e','csr_base':'0x03010000','isolation_base':'0x03011000',
 'dma_uncached_half_open':['0x80400000','0x80800000'],'axi':{'addr_bits':48,'data_bits':64,'master_id_bits':2,'master_id':0,'user_bits':2,'user':0,'max_burst_beats':16,'outstanding_bursts':1,'xbar_id_bits':4},
 'clock_hz':100000000,'cdc':'common domain, no CDC','plic_base':'0x04000000','plic_source':58,'plic_context':0,'plic_num_sources':64,'plic_contexts':2,'clint_base':'0x02040000',
 'cache':'cached DDR length restricted to 4 MiB by pinned patch; DMA uncached, FENCE is ordering only',
 'physical_build_boot_timing_verified':False,
 'upstream_inputs':{p:sha(CHESHIRE/p) for p in ['hw/cheshire_pkg.sv','hw/cheshire_soc.sv','Bender.lock','target/xilinx/scripts/common.tcl']}}
 (HERE/'profile.json').write_text(json.dumps(profile,indent=2)+'\n')
 include=ROOT/'p2/01_register_abi_interfaces/include'
 if not (include/'npu_csr.h').exists():include=ROOT/'p2/01_register_abi_interfaces/generated'
 with tempfile.TemporaryDirectory(prefix='npu_hal_') as tmp:
  tmp=Path(tmp);native=tmp/'hal';obj=tmp/'hal.o'
  args=['-std=c11','-O2','-Wall','-Wextra','-Werror','-I'+str(include),'-I'+str(HERE)]
  outputs=[cmd(['gcc',*args,HERE/'npu_hal.c',HERE/'test_hal.c','-o',native]),cmd([native]),
   cmd(['riscv64-unknown-elf-gcc',*args,'-march=rv64imac','-mabi=lp64','-ffreestanding','-c',HERE/'npu_hal.c','-o',obj]),
   cmd(['riscv64-unknown-elf-objdump','-d',obj])]
  if 'fence' not in outputs[-1]:raise ValueError('RV64 fence missing')
  overlays={}
  for patch in ('cache_uncached_dma.patch','plic_64_sources.patch'):
   reverse=subprocess.run(['git','-c','safe.directory='+str(CHESHIRE),'-C',str(CHESHIRE),'apply','--reverse','--check','--ignore-space-change',str(HERE/patch)],capture_output=True,text=True)
   if reverse.returncode:cmd(['git','apply','--check','--ignore-space-change',HERE/patch],cwd=CHESHIRE);overlays[patch]='DRY_RUN_ONLY'
   else:overlays[patch]='APPLIED'
  generated=json.loads((HERE/'generated/PROVENANCE.json').read_text())
  if generated['NumSrc']!=64 or generated['NumTarget']!=2:raise ValueError('PLIC source 58 requires >=59 sources')
  for name,h in generated['files'].items():
   if sha(HERE/name)!=h:raise ValueError('Generated PLIC differs from pinned provenance')
  (HERE/'reports').mkdir(exist_ok=True)
  log=HERE/'reports/host_and_rv64.txt';log.write_text('\n'.join(outputs))
  d={'status':'PASS','started_utc':start,'finished_utc':datetime.now(timezone.utc).isoformat(),'skip_count':0,
   'host_hal_executed':True,'rv64_cross_compiled':True,'rv64_executed':False,'patch_apply_check':True,'overlays':overlays,
   'rv64_object_sha256':sha(obj),'log_sha256':sha(log),'inputs':{p.relative_to(HERE).as_posix():sha(p) for p in HERE.rglob('*') if p.is_file() and 'reports' not in p.parts and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt'}}
  (HERE/'reports/verification.json').write_text(json.dumps(d,indent=2)+'\n')
 print('PLATFORM PASS: source pin/overlay state verified, host HAL and RV64 compile; CPU boot evidence is separate')
def check():
 d=json.loads((HERE/'reports/verification.json').read_text())
 if d['status']!='PASS' or d['skip_count'] or sha(HERE/'reports/host_and_rv64.txt')!=d['log_sha256']:raise ValueError('Platform result/log mismatch')
 actual={p.relative_to(HERE).as_posix():sha(p) for p in HERE.rglob('*') if p.is_file() and 'reports' not in p.parts and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt'}
 if d['inputs']!=actual:raise ValueError('Platform source changed')
 profile=json.loads((HERE/'profile.json').read_text())
 for name,h in profile['upstream_inputs'].items():
  if sha(CHESHIRE/name)!=h:raise ValueError('Pinned platform source changed')
 print('PLATFORM fresh PASS: source pin, host HAL/RV64 object; no CVA6 execution claim')
if __name__=='__main__':
 if '--check' in sys.argv:check()
 else:run();check()
