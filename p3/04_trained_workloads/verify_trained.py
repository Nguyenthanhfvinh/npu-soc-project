"""Real trained V0 parity/accuracy across independent golden, Python-live+C11, SystemC+C11."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from trained_data import HERE,ROOT,load,require,sha
sys.path.insert(0,str(HERE.parent/'03_systemc_tlm_vp'))
from tensor_io import tensor,binary
import trained_golden

REPORTS=HERE/'reports'
def save(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
BINARY_SUFFIXES=('.bin','.npz')
def source_sha(p):
 # Text inputs are hashed with CRLF folded to LF, so the record does not depend on the checkout's
 # line-ending conversion (the repository stores them as LF, see .gitattributes). Binary payloads
 # are hashed byte for byte.
 data=p.read_bytes()
 if p.suffix not in BINARY_SUFFIXES:data=data.replace(b'\r\n',b'\n')
 return hashlib.sha256(data).hexdigest()
def fingerprints():
 folders=[HERE,ROOT/'p3/01_golden_model_vectors',ROOT/'p3/02_quantized_mlp_cnn',ROOT/'p3/03_systemc_tlm_vp',
          ROOT/'p2',ROOT/'p1']
 paths=set()
 for folder in folders:
  for p in folder.rglob('*'):
   if not p.is_file() or '__pycache__' in p.parts or 'archive' in p.parts or 'reports' in p.relative_to(folder).parts:continue
   if p.name=='SHA256SUMS.txt':continue
   if p.suffix in ('.py','.c','.h','.cpp','.hpp','.json','.bin','.npz') or p.name=='CMakeLists.txt':paths.add(p)
 return {p.relative_to(ROOT).as_posix():source_sha(p) for p in sorted(paths)}
def evaluate_worker(mode,out):
 from cpu_path import CPUPath
 from network_driver import evaluate
 from live_network import live_gemm
 from vp_client import vp_gemm
 models,x,labels,training=load();records=[]
 with CPUPath() as cpu:
  for model,p in models.items():
   # Batch-1 uses exactly the approved per-image network profiles in all backends.
   correct=0;cases=[]
   for index,label in enumerate(labels):
    shape=[1,784] if model=='mlp' else [1,28,28,1]
    inp=tensor(shape,x[index*784:(index+1)*784])
    expected=trained_golden.evaluate(model,p,inp)
    actual,host_ledger=evaluate(model,p,inp,cpu,gemm_engine=live_gemm)
    vp,vp_ledger=evaluate(model,p,inp,cpu,gemm_engine=vp_gemm)
    require(list(expected)==list(actual)==list(vp),'Intermediate names/order')
    for name in expected:require(expected[name]==actual[name]==vp[name],f'Trained bit parity failed {model}/{index}/{name}')
    prediction=expected['argmax']['data'][0];correct+=int(prediction==label)
    cases.append({'index':index,'mnist_test_index':training['validation_indices'][index],'label':label,'prediction':prediction,
       'intermediates':len(expected),'tensor_sha256':{name:hashlib.sha256(binary(value)).hexdigest() for name,value in expected.items()},
       'host_ledger':host_ledger,'vp_ledger':vp_ledger,'all_three_backends_bit_exact':True})
    if (index+1)%10==0:print(model,index+1,'/100, exact; correct',correct,flush=True)
   records.append({'model':model,'examples':100,'correct':correct,'accuracy':correct/100,'cases':cases})
  save(out,{'status':'PASS','optimization':sys.flags.optimize,'skip_count':0,'python':sys.version,'models':records,
    'cpu_compiler':cpu.build,'cpu_calls':dict(cpu.calls),'scope':'100 stratified held-out MNIST test examples/model; integer exact parity; not population accuracy or FPGA proof'})
def portable(text,build):
 # Recorded text names the checkout and the temporary build tree by placeholder, so the evidence
 # does not depend on where it was produced. Executed commands keep their real paths.
 return text.replace(str(build),'<build>').replace(str(ROOT),'<repo>')
def command(cmd,log,env,build):
 cmd=[str(x) for x in cmd];start=datetime.now(timezone.utc).isoformat()
 r=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,encoding='utf-8',timeout=1200)
 recorded=['<python>' if x==sys.executable else portable(x,build) for x in cmd]
 log.write_text(repr(recorded)+'\n'+portable(r.stdout,build)+'\nSTDERR:\n'+portable(r.stderr,build),encoding='utf-8')
 return {'command':recorded,'returncode':r.returncode,'started_utc':start,'finished_utc':datetime.now(timezone.utc).isoformat(),
         'log':log.relative_to(ROOT).as_posix(),'log_sha256':sha(log)}
def manifest():
 paths=sorted(p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p!=HERE/'SHA256SUMS.txt')
 (HERE/'SHA256SUMS.txt').write_text(''.join(f'{source_sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in paths))
def run():
 REPORTS.mkdir(exist_ok=True);load();before=fingerprints()
 record={'status':'RUNNING','started_utc':datetime.now(timezone.utc).isoformat(),'inputs':before,'commands':[]}
 try:
  require(os.name!='nt','Native WSL required')
  env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
  with tempfile.TemporaryDirectory(prefix='npu_trained_vp_') as tmp:
   build=Path(tmp)/'build'
   for cmd,name in [(['cmake','-S',HERE.parent/'03_systemc_tlm_vp','-B',build,'-DCMAKE_BUILD_TYPE=Release'],'configure'),
                    (['cmake','--build',build,'--parallel','2'],'build')]:
    row=command(cmd,REPORTS/(name+'.txt'),env,build);record['commands'].append(row);require(row['returncode']==0,'Trained VP build failed')
   env['NPU_VP_BINARY']=str(build/'npu_vp');record['vp_binary_sha256']=sha(build/'npu_vp')
   for mode,opt in [('normal',0),('optimized',1)]:
    result=REPORTS/(mode+'.json');print('Trained validation',mode,flush=True)
    row=command([sys.executable,*(['-O'] if opt else []),Path(__file__).resolve(),'--worker','--out',result],REPORTS/(mode+'.txt'),env,build)
    row.update(optimization=opt,result=result.relative_to(ROOT).as_posix(),result_sha256=sha(result))
    record['commands'].append(row);require(row['returncode']==0,'Trained parity failed: '+mode)
  require(before==fingerprints(),'Inputs changed during trained verification');record['status']='PASS'
 finally:
  if record['status']!='PASS':record['status']='FAIL'
  record['finished_utc']=datetime.now(timezone.utc).isoformat();save(REPORTS/'verification.json',record);manifest()
 check()
def check():
 load();record=json.loads((REPORTS/'verification.json').read_text());require(record['status']=='PASS' and record['inputs']==fingerprints(),'Trained record stale/non-PASS')
 for row in record['commands']:
  require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Trained log mismatch')
  if 'result' in row:
   require(sha(ROOT/row['result'])==row['result_sha256'],'Trained result changed')
   d=json.loads((ROOT/row['result']).read_text());require(d['status']=='PASS' and d['skip_count']==0 and d['optimization']==row['optimization'],'Wrong mode/non-PASS')
   for model in d['models']:
    require(len(model['cases'])==model['examples']==100,'Validation subset incomplete')
    require(sum(c['prediction']==c['label'] for c in model['cases'])==model['correct'],'Accuracy numerator mismatch')
    require(model['accuracy']==model['correct']/100 and all(c['all_three_backends_bit_exact'] for c in model['cases']),'Non-exact trained result')
 for line in (HERE/'SHA256SUMS.txt').read_text().splitlines():
  expected,name=line.split('  ',1);require(source_sha(HERE/name)==expected,'Trained package manifest mismatch')
 print('TRAINED PASS: MNIST 100 examples/model, three exact backends, normal/-O, zero skips')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');p.add_argument('--worker',action='store_true');p.add_argument('--out',type=Path);a=p.parse_args()
 if a.worker:evaluate_worker(sys.flags.optimize,a.out)
 elif a.run:run()
 elif a.check:check()
 else:p.error('select --run or --check')
