"""Actual CVA6 firmware execution, golden fixture parity and trained validation."""
import argparse,hashlib,json,os,struct,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=ROOT/'reports/soc_boot_20261018'
sys.path[:0]=[str(ROOT/'p3/01_golden_model_vectors'),str(ROOT/'p3/04_trained_workloads'),str(ROOT/'p3/03_systemc_tlm_vp'),str(ROOT/'p3/02_quantized_mlp_cnn')]
from golden_reference import pack_operands,sizes
def require(ok,msg):
 if not ok:raise ValueError(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
RUNS=[]
def execute(name,params,maps,expected_c=None,hang=0,c_offset=0):
 with tempfile.TemporaryDirectory(prefix='npu_rv64_') as tmp:
  tmp=Path(tmp);rows=[]
  def add(addr,data):
   file=tmp/(str(len(rows))+'.bin');file.write_bytes(data);rows.append(f'{addr:x} {file}')
  add(0x80100000,struct.pack('<28Q',*params))
  for addr,data in maps:add(addr,data)
  script=tmp/'maps.txt';script.write_text('\n'.join(rows)+'\n');result=tmp/'result.json'
  binary=Path.home()/'npu-tests/cheshire-boot-build/npu_cheshire'
  cmd=[binary,OUT/'firmware.bin',script,result,str(hang)]
  logs=OUT/('optimized_cases' if sys.flags.optimize else 'normal_cases');logs.mkdir(exist_ok=True)
  log=logs/(name+'.txt')
  with log.open('w') as stream:
   stream.write(repr(list(map(str,cmd)))+'\n');stream.flush()
   r=subprocess.run(list(map(str,cmd)),cwd=tmp,stdout=stream,stderr=subprocess.STDOUT,timeout=600)
  require(r.returncode==0,'Actual CVA6 failed '+name+'\n'+log.read_text()[-3000:])
  d=json.loads(result.read_text());d['id']=name;d['log']=log.relative_to(ROOT).as_posix();d['log_sha256']=sha(log.read_bytes())
  if expected_c is not None:require(Path(str(result)+'.C.bin').read_bytes()[c_offset:c_offset+len(expected_c)]==expected_c,'Packed RTL C mismatch '+name)
  require(d['status']=='PASS' and d['actual_cva6'] and d['actual_cheshire'],'Real CPU binding missing')
  if params[0]!=3:require(d['isr_claims']==d['isr_completes'] and d['isr_claims']>0 and d['mret_instructions']>0 and d['wfi_instructions']>0 and d['cpu_sleep_cycles']>0 and d['meip_cycles']>0,'CPU ISR/WFI proof missing '+name)
  d['fixture_sha256']=sha(struct.pack('<28Q',*params)+b''.join(data for _,data in maps));RUNS.append(d)
  return d
def vector(name,*,hang=0):
 folder=ROOT/'p3/01_golden_model_vectors/vectors'/name;case=json.loads((folder/'case.json').read_text());j=case['job'];params=[0]*28
 params[:5]=[0,j['m'],j['n'],j['k'],hang]
 offset=0xff8 if name=='page_edge' else 0;params[5:8]=[0x80400000+offset,0x80600000+offset,0x807c0000+offset]
 return execute(name+('_reset'+str(hang) if hang else ''),params,[(params[5],(folder/'a_packed.bin').read_bytes()),(params[6],(folder/'b_packed.bin').read_bytes())],(folder/'c_packed.bin').read_bytes(),hang,offset)
def networks(limit=100):
 import trained_golden
 from trained_data import load
 from tensor_io import tensor,binary,matrix
 models,x,labels,training=load();records=[]
 for model,p in models.items():
  cases=[];correct=0
  def one(pair):
   index,label=pair
   inp=tensor([1,784] if model=='mlp' else [1,28,28,1],x[index*784:(index+1)*784]);expected=trained_golden.evaluate(model,p,inp)
   blob=bytearray();maps=[];params=[0]*28;params[0]=1 if model=='mlp' else 2
   def add(data):
    blob.extend(b'\0'*((-len(blob))%8));address=0x80101000+len(blob);blob.extend(data);return address
   params[5]=add(binary(inp))
   if model=='mlp':
    params[6]=add(binary(p['weights1']));params[7]=add(binary(p['weights2']));params[8]=add(binary(p['bias1']));params[9]=add(binary(p['bias2']));params[10]=p['requant1']['M0'];params[11]=p['requant1']['S']
    w1=matrix(p['weights1']);w2=matrix(p['weights2']);a1=matrix(inp);a2=matrix(expected['fc2.input'])
   else:
    params[6]=add(binary(p['conv_weights']));params[7]=add(binary(p['fc_weights']));params[8]=add(binary(p['conv_bias']));params[9]=add(binary(p['fc_bias']));params[10]=p['requant_conv']['M0'];params[11]=p['requant_conv']['S']
    w1=matrix(expected['conv.weights_b']);w2=matrix(p['fc_weights']);a1=matrix(expected['im2col']);a2=matrix(expected['flatten'])
   for i,t in enumerate(expected.values()):params[12+i]=add(binary(t))
   _,b1=pack_operands(a1,w1);_,b2=pack_operands(a2,w2)
   d=execute(f'{model}_{index:03}',params,[(0x80101000,bytes(blob)),(0x80600000,b1),(0x80640000,b2)])
   require(d['tensor_comparisons']==len(expected),'CPU intermediate comparisons incomplete')
   prediction=d['prediction'];require(prediction==expected['argmax']['data'][0],'CPU argmax mismatch')
   print('CVA6 trained',model,index,'exact',flush=True)
   return dict(index=index,label=label,prediction=prediction,mnist_test_index=training['validation_indices'][index],tensor_sha256={k:sha(binary(v)) for k,v in expected.items()},execution=d)
  with ThreadPoolExecutor(max_workers=4) as pool:cases=list(pool.map(one,enumerate(labels[:limit])))
  correct=sum(c['prediction']==c['label'] for c in cases)
  records.append(dict(model=model,examples=limit,correct=correct,accuracy=correct/limit,cases=cases))
 return records
def worker(out,smoke=False,probe=False):
 start=datetime.now(timezone.utc).isoformat();vectors=[]
 names=['scalar_negative'] if smoke or probe else [p.name for p in sorted((ROOT/'p3/01_golden_model_vectors/vectors').iterdir()) if p.is_dir()]
 for name in names:vectors.append(vector(name));print('CVA6 vector',name,'PASS',flush=True)
 if not smoke:
  params=[0]*28;params[0]=3;rejection=execute('hal_rejections',params,[]);require(rejection['tensor_comparisons']==7 and rejection['npu_write_beats']==0,'HAL rejection side effects')
  # The scalar fixture is an actual single-output signed extreme, reused after reset.
  faults=[vector('scalar_negative',hang=i) for i in (1,2)]
  for d in faults:require(d['target_resets']==1 and d['dropped_replays']>0 and d['isolation_ack_cycles']>0,'Hardware reset/retirement not exercised')
  models=networks(1 if probe else 100)
 else:rejection=None;faults=[];models=[]
 out.write_text(json.dumps(dict(status='PASS_DEBUG' if smoke or probe else 'PASS',optimization=sys.flags.optimize,skip_count=0,started_utc=start,finished_utc=datetime.now(timezone.utc).isoformat(),vectors=vectors,rejections=rejection,faults=faults,models=models,executions=RUNS),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--probe',action='store_true');a=p.parse_args();worker(a.out,a.smoke,a.probe)
