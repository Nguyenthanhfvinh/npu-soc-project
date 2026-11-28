"""Independent fixture transport to assertion-enabled Verilated RTL; no DUT math."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'p3/03_systemc_tlm_vp'))
from vp_client import golden_case,program,require
RUNS=[]

def script(commands,images=None):
 with tempfile.TemporaryDirectory(prefix='npu_rtl_case_') as tmp:
  tmp=Path(tmp);setup=[];dumps=[]
  for name,(base,payload,writable) in (images or {}).items():
   p=tmp/(name+'.bin');p.write_bytes(payload)
   setup.append(f'MAP {name} {base} {int(writable)} {p}')
   dumps.append(f'DUMP {name} {tmp/(name+".out")}')
  p=tmp/'script';p.write_text('\n'.join(setup+commands+dumps)+'\n')
  trace=tmp/'trace.json';r=subprocess.run([os.environ['NPU_RTL_BINARY'],str(p),str(trace)],capture_output=True,text=True,timeout=90)
  require(r.returncode==0,'RTL failure: '+r.stdout+r.stderr+'\nSCRIPT:\n'+p.read_text())
  data=json.loads(trace.read_text());require(data['assertions_enabled'],'Assertions disabled')
  if os.environ.get('NPU_RTL_COVERAGE_DIR'):
   cov=Path(os.environ['NPU_RTL_COVERAGE_DIR'])/f'{len(RUNS):03}.dat'
   cov.write_bytes(Path(str(trace)+'.coverage').read_bytes())
  actual={name:(tmp/(name+'.out')).read_bytes() for name in (images or {})}
  data['image_sha256']={n:hashlib.sha256(x).hexdigest() for n,x in actual.items()}
  RUNS.append(data);return data,actual

def fixture(name):
 case,payload,expected=golden_case(name);j=case['job'];bases=[int(j[n+'_base'],16) for n in ('a','b','c')]
 images={n:(b,payload[n] if n!='C' else bytes([0xcc])*len(payload[n]),n=='C') for n,b in zip(('A','B','C'),bases)}
 cmd=[f'ALLOW {b} {b+len(payload[n])-1}' for n,b in zip(('A','B','C'),bases)]
 cmd+=program(j['m'],j['n'],j['k'],bases)
 return case,payload,expected,cmd,images

def gemm(name,extra=()):
 case,payload,expected,cmd,images=fixture(name)
 trace,actual=script(cmd+list(extra)+['WRITE 12 3 15','WRITE 4 1 15','POLL 6 2000000'],images)
 require(actual['C']==payload['C'],name+': packed output differs from independent golden')
 require(actual['A']==payload['A'] and actual['B']==payload['B'],'Input corruption')
 require(len(trace['actions'])==len(expected),'Action count')
 for a,e in zip(trace['actions'],expected):
  w=dict(e['wire']);w['addr']=int(w['addr'],16) if isinstance(w['addr'],str) else w['addr']
  v={k:x for k,x in a.items() if k!='index'};v['addr']=int(v['addr'],16)
  require(a['index']==e['index'] and v==w,f'{name}: stage mismatch {a} != {e}')
 eb=[(int(b['addr'],16) if isinstance(b['addr'],str) else b['addr'],b['beats'],e['kind']=='WRITE_C') for e in expected for b in e['bursts']]
 require([(int(b['addr'],16),b['beats'],b['write']) for b in trace['bursts']]==eb,'Burst replay mismatch')
 final=trace['checkpoints'][-1]
 require(final['status']==2 and final['error']==0 and final['irq_status']==1 and final['index']==len(expected),'Terminal state')
 trace['vector']=name
 return trace

def requests():
 cases=json.loads((ROOT/'p3/01_golden_model_vectors/vectors/request_cases.json').read_text())['cases']
 for c in cases:
  j=c['job'];cmd=['READY 0',f'DMA_BITS {c["address_bits"]}']
  cmd += [f'ALLOW {int(a,16)} {int(b,16)-1}' for a,b in c['regions']]
  cmd+=program(j['m'],j['n'],j['k'],[int(j[n+'_base'],16) for n in ('a','b','c')])
  t,_=script(cmd+['WRITE 4 1 15','TICKS 3']);f=t['checkpoints'][-1]
  require(f['error']==c['expected_error'] and f['count']==c['expected_actions'],f'Request {c["id"]}: {f}')
  require(not t['actions'] and not t['bursts'],'Unaccepted request touched engine')
  t['request_case']=c['id']
 return len(cases)

if __name__=='__main__':
 for name in json.loads((ROOT/'p3/01_golden_model_vectors/vectors/index.json').read_text())['cases']:
  print('RTL',name,flush=True);gemm(name)
 print('RTL request checkpoints',requests(),flush=True)
