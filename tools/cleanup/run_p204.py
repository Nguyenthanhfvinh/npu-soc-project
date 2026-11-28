"""Refresh current P2-04 package logs/structured records after isolation binding."""
import argparse,hashlib,importlib.util,json,os,subprocess,sys,unittest
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=ROOT/'p2/04_controller_fsm_reset';REPORTS=HERE/'reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def save(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def worker(suite,out):
 sys.path.insert(0,str(HERE));start=now()
 if suite=='discovery':tests=unittest.defaultTestLoader.discover(str(HERE/'tests'));count=51
 else:
  name='test_controller_fsm_live' if suite=='live' else 'test_against_p103';count=9 if suite=='live' else 5
  spec=importlib.util.spec_from_file_location(name,HERE/(name+'.py'));m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m)
  tests=unittest.defaultTestLoader.loadTestsFromModule(m)
 class Result(unittest.TextTestResult):
  def __init__(self,*a,**kw):super().__init__(*a,**kw);self.ids=[]
  def startTest(self,t):self.ids.append(t.id());super().startTest(t)
 r=unittest.TextTestRunner(stream=sys.stdout,verbosity=2,resultclass=Result).run(tests)
 success=r.wasSuccessful() and r.testsRun==count and not r.skipped
 save(out,{'status':'PASS' if success else 'FAIL','suite':suite,'optimization':sys.flags.optimize,'started_utc':start,'finished_utc':now(),
 'tests_run':r.testsRun,'skip_count':len(r.skipped),'skipped':len(r.skipped),'errors':len(r.errors),'failures':len(r.failures),'test_ids':r.ids})
 return 0 if success else 1
def run():
 inputs={p.relative_to(ROOT).as_posix():sha(p) for folder in ['p1','p2'] for p in (ROOT/folder).rglob('*.py') if 'archive' not in p.parts and '__pycache__' not in p.parts}
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None);results=[]
 for suite,stem in [('discovery','P2_04_TEST_RESULTS'),('live','P2_04_LIVE_INT_RESULTS'),('crosscheck','P2_04_P103_CROSSCHECK')]:
  for mode,opt in [('normal',0),('optimized',1)]:
   prefix=stem+('_OPT' if opt else '');out=REPORTS/(prefix+'.json');log=REPORTS/(prefix+'.txt')
   cmd=[sys.executable,*(['-O'] if opt else []),Path(__file__).resolve(),'--worker',suite,'--out',out]
   r=subprocess.run([str(x) for x in cmd],cwd=ROOT,env=env,capture_output=True,text=True,timeout=180)
   log.write_text(repr([str(x) for x in cmd])+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
   if r.returncode:raise ValueError('P204 failed '+str(log))
   data=json.loads(out.read_text());data.update(inputs=inputs,log_sha256=sha(log));save(out,data)
   results.append({'suite':suite,'optimization':opt,'result':out.relative_to(ROOT).as_posix(),'sha256':sha(out),'log_sha256':sha(log)})
 save(REPORTS/'verification.json',{'status':'PASS','inputs':inputs,'results':results,'skip_count':0})
 print('P2-04 PASS: 51 discovery, 9 same INT standalone, 5 crosscheck, normal/-O; qualified isolation signals')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--worker');p.add_argument('--out',type=Path);a=p.parse_args()
 if a.worker:sys.exit(worker(a.worker,a.out))
 else:run()
