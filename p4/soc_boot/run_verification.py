"""Actual native CVA6/Cheshire firmware verification, distinct from host HAL."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import argparse,hashlib,json,os,subprocess,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=ROOT/'reports/soc_boot_20261018'
sys.path.insert(0,str(ROOT/'tools/soc_milestone'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def require(ok,msg):
 if not ok:raise ValueError(msg)
def inputs():
 paths=set()
 for folder in [ROOT/'p4',ROOT/'platform/cheshire_v0',ROOT/'p3',ROOT/'tools/soc_milestone']:
  paths.update(p for p in folder.rglob('*') if p.is_file() and not any(x in p.relative_to(folder).parts for x in ('reports','__pycache__','archive')) and p.name!='SHA256SUMS.txt')
 paths.add(ROOT/'p2/01_register_abi_interfaces/include/npu_csr.h')
 return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
def native_inputs():
 paths=set()
 for line in (OUT/'cheshire.f').read_text().splitlines():
  if line.startswith('/') and Path(line).is_file():paths.add(Path(line))
  if line.startswith('+incdir+'):
   folder=Path(line[8:]);paths.update(p for p in folder.rglob('*') if p.is_file() and p.suffix in ('.svh','.sv','.vh'))
 native=Path.home()/'npu-tests/cheshire-boot'
 for name in ('Bender.lock','hw/rv_plic.cfg.hjson'):paths.add(native/name)
 return {str(p):sha(p) for p in sorted(paths)}
def command(args,name,env,timeout=14400):
 started=now();log=OUT/(name+'.txt')
 with log.open('w') as f:
  f.write(repr(list(map(str,args)))+'\n');f.flush();r=subprocess.run(list(map(str,args)),cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
 require(r.returncode==0,'CPU SoC command failed: '+str(log)+'\n'+log.read_text()[-3500:])
 return dict(command=list(map(str,args)),returncode=0,started_utc=started,finished_utc=now(),log=log.relative_to(ROOT).as_posix(),log_sha256=sha(log))
def run():
 require(os.name!='nt','Native Linux/WSL required');env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
 record=dict(status='RUNNING',started_utc=now(),commands=[],inputs=inputs())
 try:
  record['commands'].append(command([sys.executable,ROOT/'tools/soc_milestone/build_boot.py'],'final_build',env,1800))
  record['native_inputs']=native_inputs();record['firmware_sha256']=sha(OUT/'firmware.elf');record['binary_sha256']=sha(OUT/'firmware.bin')
  def mode(pair):
   name,opt=pair;print('Actual CVA6 full regression',name,flush=True);result=OUT/(name+'.json')
   row=command([sys.executable,*(['-O'] if opt else []),HERE/'verify_boot.py','--out',result],name,env)
   row.update(optimization=opt,result=result.relative_to(ROOT).as_posix(),result_sha256=sha(result));return row
  with ThreadPoolExecutor(max_workers=2) as pool:record['commands'].extend(pool.map(mode,[('normal',0),('optimized',1)]))
  record['commands'].append(command([sys.executable,ROOT/'tools/soc_milestone/synthesize.py'],'synthesis_and_reset_proof',env,1200))
  record['proof_sha256']=sha(OUT/'ddr_reset_formal.json');record['synthesis_sha256']=sha(OUT/'target_synthesis.json')
  record['replay_controls_sha256']=sha(OUT/'replay_guard.txt')
  record['reset_controls_sha256']=sha(OUT/'target_reset_controls.txt')
  require(record['inputs']==inputs() and record['native_inputs']==native_inputs(),'Source changed during CPU execution')
  record.update(status='PASS_CPU_RTL_GATES',skip_count=0,timing_status='SEPARATE_VIVADO_IMPLEMENTATION_GATE',scope='Actual CVA6/Cheshire RTL, DDR queue/reset model and RV64 firmware; optional LLC bypassed; not FPGA/physical DDR or production boot-ROM sign-off')
 finally:
  if record['status']=='RUNNING':record['status']='FAIL'
  record['finished_utc']=now();(OUT/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
 check()
def check():
 d=json.loads((OUT/'verification.json').read_text());require(d['status']=='PASS_CPU_RTL_GATES' and d['skip_count']==0,'CPU SoC not PASS')
 require(d['inputs']==inputs() and d['native_inputs']==native_inputs(),'CPU SoC source mismatch')
 require(sha(OUT/'firmware.elf')==d['firmware_sha256'] and sha(OUT/'firmware.bin')==d['binary_sha256'],'Firmware changed')
 for row in d['commands']:
  require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Command/log drift')
  if 'result' not in row:continue
  require(sha(ROOT/row['result'])==row['result_sha256'],'Result drift');r=json.loads((ROOT/row['result']).read_text())
  require(r['status']=='PASS' and r['skip_count']==0 and r['optimization']==row['optimization'],'Mode/status/skip error')
  require(len(r['vectors'])==20 and len(r['faults'])==2 and r['rejections']['tensor_comparisons']==7,'Directed coverage incomplete')
  require(len(r['models'])==2 and all(m['examples']==len(m['cases'])==100 for m in r['models']),'Held-out validation incomplete')
  for entry in r['executions']:
   require(entry['actual_cva6'] and entry['actual_cheshire'] and entry['assertions_enabled'] and entry['fence_instructions']>0,'CPU not executed')
   require(sha(ROOT/entry['log'])==entry['log_sha256'],'Execution log drift')
  for m in r['models']:
   require(m['correct']==sum(c['prediction']==c['label'] for c in m['cases']),'Accuracy mismatch')
   require(all(c['execution']['tensor_comparisons']==(10 if m['model']=='mlp' else 13) and c['execution']['isr_claims']==c['execution']['isr_completes']==2 for c in m['cases']),'Network ISR/tensor comparisons incomplete')
 require(sha(OUT/'ddr_reset_formal.json')==d['proof_sha256'] and sha(OUT/'target_synthesis.json')==d['synthesis_sha256'],'Proof/synthesis drift')
 require(sha(OUT/'replay_guard.txt')==d['replay_controls_sha256'] and 'PASS:' in (OUT/'replay_guard.txt').read_text(),'Replay controls missing')
 require(sha(OUT/'target_reset_controls.txt')==d['reset_controls_sha256'] and 'PASS:' in (OUT/'target_reset_controls.txt').read_text(),'Repeated reset controls missing')
 print('CPU RTL PASS: actual CVA6/Cheshire, 20 vectors, 7 HAL rejections, 2 forced target resets, 200 trained networks/400 GEMM jobs per mode, normal/-O; zero skips. VCU118 timing is a separate Vivado implementation gate.')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');a=p.parse_args()
 if a.run:run()
 elif a.check:check()
 else:p.error('select --run or --check')
