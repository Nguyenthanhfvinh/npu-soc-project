"""Compile real RTL with SVA, replay golden fixtures, synthesize and audit evidence."""
import argparse,hashlib,json,os,platform,subprocess,sys,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;REPORTS=HERE/'reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(c,m):
 if not c:raise ValueError(m)
def now():return datetime.now(timezone.utc).isoformat()
def save(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def inputs():
 paths={p for p in HERE.rglob('*') if p.is_file() and 'reports' not in p.parts and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt'}
 for folder in [ROOT/'p3/01_golden_model_vectors',ROOT/'p3/03_systemc_tlm_vp']:
  paths.update(p for p in folder.rglob('*') if p.is_file() and 'reports' not in p.relative_to(folder).parts and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt')
 paths.add(ROOT/'p2/01_register_abi_interfaces/spec/npu_csr_abi.json')
 return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
def command(args,name,env=None,timeout=240):
 start=now();r=subprocess.run([str(x) for x in args],cwd=ROOT,env=env,capture_output=True,text=True,timeout=timeout)
 p=REPORTS/(name+'.txt');p.write_text(repr([str(x) for x in args])+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
 row={'command':[str(x) for x in args],'started_utc':start,'finished_utc':now(),'returncode':r.returncode,'log':p.relative_to(ROOT).as_posix(),'log_sha256':sha(p)}
 require(r.returncode==0,'RTL command failed: '+str(p));return row
def worker(out):
 import rtl_client
 start=now()
 class Result(unittest.TextTestResult):
  def __init__(self,*a,**kw):super().__init__(*a,**kw);self.ids=[]
  def startTest(self,t):self.ids.append(t.id());self.offset=len(rtl_client.RUNS);super().startTest(t)
  def stopTest(self,t):
   for row in rtl_client.RUNS[self.offset:]:row['test_id']=t.id()
   super().stopTest(t)
 result=unittest.TextTestRunner(stream=sys.stdout,verbosity=2,resultclass=Result).run(unittest.defaultTestLoader.discover(str(HERE),pattern='test_rtl.py'))
 save(out,{'status':'PASS' if result.wasSuccessful() else 'FAIL','optimization':sys.flags.optimize,'started_utc':start,'finished_utc':now(),
   'tests_run':result.testsRun,'skip_count':len(result.skipped),'errors':len(result.errors),'failures':len(result.failures),'test_ids':result.ids,
   'rtl_executions':len(rtl_client.RUNS),'runs':rtl_client.RUNS})
 return 0 if result.wasSuccessful() else 1
def manifest():
 (HERE/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in sorted(HERE.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt'))
def run():
 REPORTS.mkdir(exist_ok=True);record={'status':'RUNNING','started_utc':now(),'inputs':inputs(),'platform':platform.platform(),'commands':[],
   'scope':'RTL unit integration simulation and generic synthesis; not formal/SoC/FPGA sign-off'}
 try:
  require(os.name!='nt','Native WSL required');env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
  rtl=sorted((HERE/'rtl').glob('*.sv'));sva=HERE/'assertions/npu_assertions.sv'
  with tempfile.TemporaryDirectory(prefix='npu_p4_') as tmp:
   tmp=Path(tmp);build=tmp/'build'
   record['commands'].append(command(['verilator','--cc','--exe','--build','--assert','--coverage','--top-module','npu_top','--Mdir',build,'-o','npu_rtl',*rtl,sva,HERE/'sim/simulator.cpp','-CFLAGS','-std=c++17','-j','2'],'build',env))
   record['binary_sha256']=sha(build/'npu_rtl');env['NPU_RTL_BINARY']=str(build/'npu_rtl')
   # Stage controller: lockstep against the frozen R1 controller plus ping-pong bank/drain/abort checks.
   record['commands'].append(command(['verilator','--binary','--timing','--timescale','1ns/1ps','--assert','-Wno-fatal','-Wno-lint','-Wno-style',
     '--top-module','npu_controller_tb','--Mdir',tmp/'ctrl','-o','npu_controller_tb',HERE/'reference/npu_controller_r1.sv',HERE/'rtl/npu_controller.sv',
     HERE/'tb/npu_controller_tb.sv','-j','2'],'controller_tb_build',env))
   record['commands'].append(command([tmp/'ctrl/npu_controller_tb'],'controller_tb',env))
   require('PASS npu_controller_tb' in (REPORTS/'controller_tb.txt').read_text(),'Controller lockstep/ping-pong testbench did not pass')
   for mode,opt in [('normal',0),('optimized',1)]:
    print('Actual RTL replay',mode,flush=True);cov=tmp/mode;cov.mkdir();env['NPU_RTL_COVERAGE_DIR']=str(cov)
    result=REPORTS/(mode+'.json');row=command([sys.executable,*(['-O'] if opt else []),Path(__file__).resolve(),'--worker','--out',result],mode,env)
    row.update(optimization=opt,result=result.relative_to(ROOT).as_posix(),result_sha256=sha(result));record['commands'].append(row)
    merged=REPORTS/(mode+'_coverage.dat')
    record['commands'].append(command(['verilator_coverage','--write',merged,*sorted(cov.glob('*.dat'))],mode+'_coverage',env))
    record[mode+'_coverage_sha256']=sha(merged)
   synth='read_verilog -sv -DSYNTHESIS '+' '.join(str(x) for x in rtl)+'; hierarchy -check -top npu_top; proc; opt; memory; opt; check -assert; stat'
   record['commands'].append(command(['yosys','-Q','-T','-p',synth],'synthesis',env,timeout=240))
  record['tools']={name:subprocess.check_output([name,'--version' if name=='verilator' else '-V'],text=True).strip() for name in ('verilator','yosys')}
  require(record['inputs']==inputs(),'RTL inputs changed during run');record['status']='PASS'
 finally:
  if record['status']!='PASS':record['status']='FAIL'
  record['finished_utc']=now();save(REPORTS/'verification.json',record);manifest()
 check()
def check():
 d=json.loads((REPORTS/'verification.json').read_text());require(d['status']=='PASS' and d['inputs']==inputs(),'RTL source stale/non-PASS')
 for r in d['commands']:
  require(r['returncode']==0 and sha(ROOT/r['log'])==r['log_sha256'],'RTL log mismatch')
  if 'result' in r:
   require(sha(ROOT/r['result'])==r['result_sha256'],'RTL result changed');v=json.loads((ROOT/r['result']).read_text())
   require(v['optimization']==r['optimization'] and v['status']=='PASS' and v['tests_run']==9 and v['skip_count']==0 and v['errors']==v['failures']==0,'Incomplete RTL execution')
   require(len({x['vector'] for x in v['runs'] if 'vector' in x})==20 and len({x['request_case'] for x in v['runs'] if 'request_case' in x})==21,'Golden replay incomplete')
 for mode in ('normal','optimized'):require(sha(REPORTS/(mode+'_coverage.dat'))==d[mode+'_coverage_sha256'],'Coverage changed')
 for line in (HERE/'SHA256SUMS.txt').read_text().splitlines():
  h,n=line.split('  ',1);require(sha(HERE/n)==h,'RTL manifest mismatch')
 require(any(r['log'].endswith('controller_tb.txt') for r in d['commands']) and 'PASS npu_controller_tb' in (REPORTS/'controller_tb.txt').read_text(),'Controller testbench evidence missing')
 print('P4 PASS: actual RTL (ping-pong schedule) + 13 SVA obligation groups, controller lockstep vs R1, 20 golden vectors/21 CSR cases, nine directed groups normal/-O, generic Yosys synthesis; physical sign-off OPEN')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');p.add_argument('--worker',action='store_true');p.add_argument('--out',type=Path);a=p.parse_args()
 if a.worker:sys.exit(worker(a.out))
 elif a.run:run()
 elif a.check:check()
 else:p.error('choose --run/--check')
