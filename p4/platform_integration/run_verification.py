"""Native WSL HAL/RTL platform integration evidence and freshness gate."""
import argparse,hashlib,json,os,platform,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];REPORTS=HERE/'reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def require(c,m):
 if not c:raise ValueError(m)
def save(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def inputs():
 folders=[ROOT/'p4',ROOT/'platform/cheshire_v0',ROOT/'p3']
 paths=set()
 for folder in folders:
  for p in folder.rglob('*'):
   if p.is_file() and not any(x in p.relative_to(folder).parts for x in ('reports','__pycache__','archive')) and p.name!='SHA256SUMS.txt':paths.add(p)
 paths.add(ROOT/'p2/01_register_abi_interfaces/include/npu_csr.h')
 return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
def command(args,name,env,timeout=7200):
 start=now();r=subprocess.run([str(x) for x in args],cwd=ROOT,env=env,capture_output=True,text=True,timeout=timeout)
 log=REPORTS/(name+'.txt');log.write_text(repr([str(x) for x in args])+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
 row=dict(command=[str(x) for x in args],started_utc=start,finished_utc=now(),returncode=r.returncode,log=log.relative_to(ROOT).as_posix(),log_sha256=sha(log))
 require(r.returncode==0,'Platform command failed: '+str(log)+'\n'+r.stderr[-2000:]);return row
def run():
 require(os.name!='nt','Use native Linux/WSL');REPORTS.mkdir(exist_ok=True)
 # Reproduce vendor compatibility bytes before the frozen input fingerprint.
 from unisim_compat import generate
 generate()
 record=dict(status='RUNNING',started_utc=now(),platform=platform.platform(),inputs=inputs(),commands=[])
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
 try:
  build=Path.home()/'npu-tests/platform-build-final'
  print('Build actual HAL/PLIC/UNISIM RTL',flush=True)
  record['commands'].append(command([sys.executable,HERE/'build_native.py',build],'build',env,600))
  lib=build/'libnpu_hal_soc.so';env['NPU_SOC_LIBRARY']=str(lib);record['library_sha256']=sha(lib)
  def execute_mode(pair):
   mode,opt=pair
   print('HAL/RTL 20 vectors, faults, all 200 trained networks:',mode,flush=True)
   result=REPORTS/(mode+'.json');mode_env=dict(env,NPU_SOC_COVERAGE=str(REPORTS/(mode+'_coverage.dat')))
   row=command([sys.executable,*(['-O'] if opt else []),HERE/'verify_soc.py','--out',result],mode,mode_env)
   row.update(optimization=opt,result=result.relative_to(ROOT).as_posix(),result_sha256=sha(result),coverage_sha256=sha(Path(mode_env['NPU_SOC_COVERAGE'])))
   return row
  with ThreadPoolExecutor(max_workers=2) as pool:
   record['commands'].extend(pool.map(execute_mode,[('normal',0),('optimized',1)]))
  print('Technology mapping and composed isolation bounded proof',flush=True)
  record['commands'].append(command([sys.executable,HERE/'check_synthesis.py'],'synthesis',env,900))
  record['synthesis_sha256']=sha(REPORTS/'synthesis.json')
  record['tools']={n:subprocess.check_output([n,v],text=True).strip() for n,v in [('verilator','--version'),('yosys','-V'),('gcc','--version')]}
  require(record['inputs']==inputs(),'Source changed during verification');record['status']='PASS'
 finally:
  if record['status']!='PASS':record['status']='FAIL'
  record['finished_utc']=now();save(REPORTS/'verification.json',record)
 check()
def check():
 d=json.loads((REPORTS/'verification.json').read_text());require(d['status']=='PASS' and d['inputs']==inputs(),'Platform RTL stale/non-PASS')
 require(sha(REPORTS/'synthesis.json')==d['synthesis_sha256'],'Synthesis result changed')
 s=json.loads((REPORTS/'synthesis.json').read_text());require(s['yosys_check_errors']==0 and s['physical_RAMBs']==3,'Wrong mapping/check errors')
 for row in d['commands']:
  require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Log changed/failed')
  if 'result' not in row:continue
  require(sha(ROOT/row['result'])==row['result_sha256'],'Result changed')
  r=json.loads((ROOT/row['result']).read_text());mode='optimized' if row['optimization'] else 'normal'
  require(sha(REPORTS/(mode+'_coverage.dat'))==row['coverage_sha256'],'SVA coverage changed')
  require(r['status']=='PASS' and r['optimization']==row['optimization'] and r['skip_count']==0,'Mode/skip/status')
  require(len(r['vectors'])==20 and len(r['rejections'])==7 and len(r['fault_recovery'])==2,'Missing scenarios')
  require(r['trained_gemm_jobs']==400 and len(r['models'])==2,'Trained jobs incomplete')
  for model in r['models']:
   require(model['examples']==len(model['cases'])==100,'Trained subset incomplete')
   require(model['correct']==sum(c['prediction']==c['label'] for c in model['cases']),'Accuracy mismatch')
   require(all(c['intermediate_count']==(10 if model['model']=='mlp' else 13) for c in model['cases']),'Tensor comparisons missing')
 print('PLATFORM RTL PASS: 20 vectors, 7 HAL rejections, 2 physical-fence recovery cases, 200 trained networks/400 jobs, normal/-O; 3 RAMB36E2; Yosys 0 errors; 40-clock composed write-isolation proof; no CVA6 boot/DDR silicon/FPGA sign-off')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');a=p.parse_args()
 if a.run:run()
 elif a.check:check()
 else:p.error('select --run or --check')
