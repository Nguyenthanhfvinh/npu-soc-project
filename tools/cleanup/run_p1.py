"""Native WSL P0/P1 regression and complete active P1/P2 manifest inventory."""
import argparse
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
PACKAGES=['p1/'+x for x in ['01_system_architecture','02_pe_array_dataflow','03_scratchpad_dma',
 '04_control_csr_integration','05_performance_has_review']]+['p2/'+x for x in
 ['01_register_abi_interfaces','02_compute_timing_feeder','03_axi_dma','04_controller_fsm_reset']]
SUITES={
 'P0':('p0/reference','tests/test_npu_reference.py',20),
 'P102':('p1/02_pe_array_dataflow','systolic_reference.py',19),
 'P103':('p1/03_scratchpad_dma','scratchpad_dma_reference.py',29),
 'P103X':('p1/03_scratchpad_dma','test_against_p102.py',32),
 'P104':('p1/04_control_csr_integration','controller_reference.py',28),
 'P104X':('p1/04_control_csr_integration','test_against_p103.py',11),
}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def require(ok,message):
 if not ok:raise ValueError(message)
def source_inputs():
 paths=[p for folder in [ROOT/'p0/reference',ROOT/'p1'] for p in folder.rglob('*.py')
        if 'archive' not in p.parts and '__pycache__' not in p.parts]
 paths.append(Path(__file__).resolve())
 return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
def make_manifest(folder):
 files=sorted(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts
              and p!=folder/'SHA256SUMS.txt' and p.suffix not in ('.pyc','.pyo'))
 (folder/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(folder).as_posix()}\n' for p in files),encoding='utf-8')
 return len(files)
def verify_manifests():
 result={}
 for name in PACKAGES:
  folder=ROOT/name;manifest=folder/'SHA256SUMS.txt';rows={}
  for line in manifest.read_text(encoding='utf-8-sig').splitlines():
   if not line.strip():continue
   expected,relative=line.split(maxsplit=1);relative=relative.lstrip('*')
   require(relative not in rows,'Duplicate manifest entry')
   path=(folder/relative).resolve();require(path.is_relative_to(folder) and sha(path)==expected,'Manifest mismatch '+str(path))
   rows[relative]=expected
  actual={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts
          and p!=manifest and p.suffix not in ('.pyc','.pyo')}
  require(set(rows)==actual,'Incomplete active manifest '+name)
  result[name]={'entries':len(rows),'sha256':sha(manifest)}
 require(len(result)==9,'Expected exactly nine P1-01..05/P2-01..04 packages')
 return result
def worker(name,out):
 folder,file,total=SUITES[name];path=ROOT/folder/file
 sys.path.insert(0,str(path.parent));sys.path.insert(0,str(ROOT/folder))
 start=datetime.now(timezone.utc).isoformat()
 if name=='P103X':
  r=subprocess.run([sys.executable,*(['-O'] if sys.flags.optimize else []),str(path)],capture_output=True,encoding='utf-8',timeout=180)
  sys.stdout.write(r.stdout);sys.stderr.write(r.stderr)
  success=r.returncode==0 and 'PASS: 32 independent shapes agree' in r.stdout
  data={'successful':success,'shape_count':32 if success else 0,'tests_run':0,'skip_count':0,'test_ids':[],'errors':int(not success),'failures':0}
 else:
  spec=importlib.util.spec_from_file_location('cleanup_'+name,path);module=importlib.util.module_from_spec(spec)
  sys.modules[spec.name]=module;spec.loader.exec_module(module)
  class Result(unittest.TextTestResult):
   def __init__(self,*a,**kw):super().__init__(*a,**kw);self.ids=[]
   def startTest(self,test):self.ids.append(test.id());super().startTest(test)
  result=unittest.TextTestRunner(stream=sys.stdout,verbosity=2,resultclass=Result).run(unittest.defaultTestLoader.loadTestsFromModule(module))
  data={'successful':result.wasSuccessful() and result.testsRun==total and not result.skipped,
        'tests_run':result.testsRun,'skip_count':len(result.skipped),'test_ids':result.ids,
        'errors':len(result.errors),'failures':len(result.failures)}
 data.update(suite=name,optimization=sys.flags.optimize,started_utc=start,
             finished_utc=datetime.now(timezone.utc).isoformat(),python=sys.version,platform=sys.platform)
 save(out,data);return 0 if data['successful'] else 1
def run():
 require(os.name!='nt','Execute native regression in WSL/Linux')
 inputs=source_inputs();grouped={}
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8');env.pop('PYTHONOPTIMIZE',None)
 for name,(folder,file,total) in SUITES.items():
  reports=ROOT/folder/'reports';reports.mkdir(exist_ok=True)
  for mode,opt in [('normal',0),('optimized',1)]:
   print(name,mode,flush=True)
   result=reports/f'{name}_{mode}.json';log=reports/f'{name}_{mode}.txt'
   command=[sys.executable,*(['-O'] if opt else []),str(Path(__file__).resolve()),'--worker',name,'--out',str(result)]
   start=datetime.now(timezone.utc).isoformat()
   r=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,encoding='utf-8',timeout=240)
   end=datetime.now(timezone.utc).isoformat()
   log.write_text('Command: '+repr(command)+f'\nStarted UTC: {start}\nFinished UTC: {end}\nReturn code: {r.returncode}\n'+r.stdout+'\nSTDERR:\n'+r.stderr,encoding='utf-8')
   require(r.returncode==0,'Regression failed: '+name+'/'+mode+'; '+str(log))
   data=json.loads(result.read_text());data.update(log=log.relative_to(ROOT).as_posix(),log_sha256=sha(log),command=command,inputs=inputs)
   require(data['optimization']==opt and data['skip_count']==0 and data['successful'],'Invalid suite outcome')
   save(result,data)
   grouped.setdefault(folder,[]).append({'suite':name,'mode':mode,'result':result.relative_to(ROOT).as_posix(),'result_sha256':sha(result)})
   legacy={'P102':'P1_02_TEST_RESULTS','P103':'P1_03_TEST_RESULTS','P103X':'P1_03_P102_CROSSCHECK',
           'P104':'P1_04_TEST_RESULTS','P104X':'P1_04_P103_CROSSCHECK'}.get(name)
   if legacy:(ROOT/folder/(legacy+('_OPT' if opt else '')+'.txt')).write_bytes(log.read_bytes())
 require(inputs==source_inputs(),'Sources changed during regression')
 for folder,results in grouped.items():save(ROOT/folder/'reports/verification.json',{'status':'PASS','native_wsl':True,'skip_count':0,'inputs':inputs,'results':results})
 counts={name:make_manifest(ROOT/name) for name in PACKAGES}
 make_manifest(ROOT/'p0/reference')
 audit=ROOT/'reports/technical_cleanup_20261018';audit.mkdir(exist_ok=True)
 save(audit/'p0_p1_regression.json',{'status':'PASS','skip_count':0,'packages':grouped,'inputs':inputs,'active_manifests':verify_manifests()})
 print('PASS: V0 P0, P1 units/crosschecks normal/-O; active package manifests 9/9',counts)
def check():
 require(bool(verify_manifests()),'No manifest inventory')
 data=json.loads((ROOT/'reports/technical_cleanup_20261018/p0_p1_regression.json').read_text())
 require(data['status']=='PASS' and data['inputs']==source_inputs(),'P0/P1 evidence stale')
 for rows in data['packages'].values():
  for row in rows:
   file=ROOT/row['result'];require(sha(file)==row['result_sha256'],'Result changed')
   result=json.loads(file.read_text());require(result['skip_count']==0 and result['successful'],'Non-pass outcome')
   require(sha(ROOT/result['log'])==result['log_sha256'],'Log changed')
 print('PASS: P0/P1 structured evidence fresh, normal/-O, zero skips, 9/9 active manifests')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true')
 p.add_argument('--worker',choices=SUITES);p.add_argument('--out',type=Path);a=p.parse_args()
 if a.worker:sys.exit(worker(a.worker,a.out))
 elif a.run:run()
 elif a.check:check()
 else:p.error('choose --run or --check')
