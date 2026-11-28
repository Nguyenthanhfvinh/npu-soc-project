"""HAL-driven RTL replay, real PLIC and trained C11 CPU graph verification."""
import argparse,hashlib,json,os,sys
from datetime import datetime,timezone
from pathlib import Path
from platform_client import Platform,hal_gemm,RUNS,ROOT,HERE
sys.path[:0]=[str(ROOT/'p3/04_trained_workloads'),str(ROOT/'p3/03_systemc_tlm_vp'),str(ROOT/'p3/02_quantized_mlp_cnn')]
def require(x,msg):
 if not x:raise ValueError(msg)
def worker(out,trained=True):
 start=datetime.now(timezone.utc).isoformat();vectors=[];faults=[];reject=[]
 with Platform() as p:p.macro_test()
 for folder in sorted((ROOT/'p3/01_golden_model_vectors/vectors').iterdir()):
  if not folder.is_dir():continue
  d=json.loads((folder/'case.json').read_text());j=d['job'];m,n,k=(j[x] for x in ('m','n','k'))
  with Platform() as p:
   actual=p.execute(m,n,k,(folder/'a_packed.bin').read_bytes(),(folder/'b_packed.bin').read_bytes(),offset=0xff8 if d['id']=='page_edge' else 0)
   require(actual==(folder/'c_packed.bin').read_bytes(),'Vector mismatch '+d['id'])
   stats=p.stats();require(stats['plic_claims']==stats['plic_completes']==1,'PLIC missing')
   vectors.append(dict(id=d['id'],shape=[m,n,k],packed_sha256=hashlib.sha256(actual).hexdigest(),**stats))
  print('HAL RTL vector',d['id'],'PASS',flush=True)
 require(len(vectors)==20,'Expected all twenty vectors')
 # Exact-cap fixture is logical ABI valid, but each A/B span is 11,010,048 B.
 requests=[('before_window',1,1,1,0x803ffff8,0x80600000,0x807c0000),
 ('after_window',1,1,1,0x80400000,0x80800000,0x807c0000),
 ('cross_end',1,1,1,0x807ffff8,0x80600000,0x807c0000),
 ('exact_cap_original',128,256,2688,0x100000,0x400000,0x700000),
 ('exact_cap_relocated_too_large',128,256,2688,0x80400000,0x80600000,0x807c0000),
 ('span_over_4MiB',1024,8,4096,0x80400000,0x80600000,0x807c0000),
 ('overlap',1,1,1,0x80400000,0x80400000,0x807c0000)]
 with Platform() as p:
  for name,m,n,k,a,b,c in requests:
   before=p.stats();r=p.validate(m,n,k,a,b,c);require(r==-1,name+' not rejected');require(p.stats()==before,'Rejected request touched bus')
   reject.append(dict(id=name,result=r,no_mmio_or_dma=True))
  require(p.validate(1,1,1,0x80400000,0x80600000,0x807c0000)==0,'Valid rejected')
 from golden_reference import pack_operands,unpack_c
 a,b=pack_operands([[2]],[[-3]])
 for kind in (1,2):
  with Platform() as p:
   result=p.execute(1,1,1,a,b,fault=kind);require(unpack_c(result,1,1,1)==[[-6]],'Recovery arithmetic')
   faults.append(dict(id='missing_RLAST' if kind==1 else 'B_before_commit_bad_ID',**p.stats()))
  print('HAL RTL recovery',kind,'PASS',flush=True)
 models_out=[]
 if trained:
  from trained_data import load
  import trained_golden
  from network_driver import evaluate
  from tensor_io import tensor,binary
  from cpu_path import CPUPath
  models,x,labels,training=load()
  with CPUPath() as cpu:
   for model,params in models.items():
    cases=[];correct=0
    for index,label in enumerate(labels):
     inp=tensor([1,784] if model=='mlp' else [1,28,28,1],x[index*784:(index+1)*784])
     expected=trained_golden.evaluate(model,params,inp)
     actual,ledger=evaluate(model,params,inp,cpu,gemm_engine=hal_gemm)
     require(list(actual)==list(expected),'Tensor names/order')
     for name in expected:require(actual[name]==expected[name],f'Trained mismatch {model}/{index}/{name}')
     prediction=actual['argmax']['data'][0];correct+=prediction==label
     cases.append(dict(index=index,mnist_test_index=training['validation_indices'][index],label=label,prediction=prediction,
      intermediate_count=len(actual),tensor_sha256={name:hashlib.sha256(binary(t)).hexdigest() for name,t in actual.items()},gemm_ledger=ledger))
     if (index+1)%10==0:print('HAL RTL trained',model,index+1,'/100 exact; correct',correct,flush=True)
    models_out.append(dict(model=model,examples=len(labels),correct=correct,accuracy=correct/len(labels),cases=cases))
   compiler=cpu.build;cpu_calls=dict(cpu.calls)
 else:compiler=None;cpu_calls={}
 record=dict(status='PASS',optimization=sys.flags.optimize,skip_count=0,started_utc=start,finished_utc=datetime.now(timezone.utc).isoformat(),
   vectors=vectors,rejections=reject,macro_contract='PASS',fault_recovery=faults,models=models_out,cpu_compiler=compiler,cpu_calls=cpu_calls,
   trained_gemm_jobs=len(RUNS),scope='Host C11 HAL + real RTL/PLIC/UNISIM; not CVA6 execution, DDR controller or FPGA sign-off')
 out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(record,indent=2)+'\n');print('HAL SoC worker PASS',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--smoke',action='store_true');a=p.parse_args();worker(a.out,not a.smoke)
