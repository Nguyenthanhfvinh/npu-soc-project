"""Original-vs-narrow CSR lockstep and independent boundary oracle, normal/-O."""
from datetime import datetime, timezone
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'reports/csr_width_20261021'
BEFORE=ROOT/'tools/csr_width/reference/npu_csr_original.sv'
RTL=ROOT/'p4/rtl/npu_csr.sv'
INPUTS={'clk_i':1,'rst_ni':1,'isolate_i':1,'valid_i':1,'write_i':1,'addr_i':64,'wdata_i':32,'wstrb_i':4,
 'dma_addr_bits_i':7,'ram_first_i':192,'ram_last_i':192,'ram_region_valid_i':3,
 'stage_advance_i':1,'job_done_i':1,'job_error_i':1,'fault_i':1,'reset_ack_i':1,'recovery_ack_i':1,'engine_error_i':32}
OUTPUTS={'ready_o':1,'error_o':1,'rdata_o':32,'start_o':1,'soft_reset_o':1,'idle_o':1,'busy_o':1,
 'quiesce_o':1,'fault_hold_o':1,'irq_o':1,'m_o':32,'n_o':32,'k_o':32,'job_id_o':32,'action_count_o':32,
 'action_index_o':32,'a_o':64,'b_o':64,'c_o':64,'monitor_status_o':32,'monitor_error_o':32,
 'monitor_pending_o':32,'monitor_mask_o':32,'monitor_reject_o':32}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def require(ok,msg):
 if not ok:raise ValueError(msg)
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n',encoding='utf-8')
def fingerprints():
 return {p.relative_to(ROOT).as_posix():sha(p) for p in (BEFORE,RTL,HERE/'lockstep.cpp',Path(__file__))}
def command(cmd,name,timeout=300):
 started=now();r=subprocess.run(list(map(str,cmd)),cwd=ROOT,capture_output=True,text=True,timeout=timeout)
 path=OUT/(name+'.txt');path.write_text(repr(list(map(str,cmd)))+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr,encoding='utf-8')
 require(r.returncode==0,'CSR verification failed: '+str(path)+'\n'+r.stdout[-2000:]+r.stderr[-2000:])
 return dict(command=list(map(str,cmd)),started_utc=started,finished_utc=now(),returncode=r.returncode,
             log=path.relative_to(ROOT).as_posix(),log_sha256=sha(path))
def prepare():
 (OUT/'npu_csr_before.sv').write_text(BEFORE.read_text().replace('module npu_csr #','module npu_csr_before #',1))
 def decl(name,width):return ('wire ' if width==1 else f'wire [{width-1}:0] ')+name
 ports=['input '+decl(n,w) for n,w in INPUTS.items()]+['output '+decl(n,w) for n,w in OUTPUTS.items()]+['output wire mismatch_o','output wire math_mismatch_o']
 text='module csr_width_miter (\n'+',\n'.join(ports)+'\n);\n'
 text+='\n'.join(decl('old_'+n,w)+';' for n,w in OUTPUTS.items())+'\n'
 for module,prefix in [('npu_csr_before','old_'),('npu_csr','')]:
  text+=module+' '+('gold' if prefix else 'narrow')+' ('+','.join('.'+n+'('+n+')' for n in INPUTS)
  text+=','+','.join('.'+n+'('+prefix+n+')' for n in OUTPUTS)+');\n'
 text+='assign mismatch_o={'+','.join('old_'+n for n in OUTPUTS)+'}!={'+','.join(OUTPUTS)+'};\n'
 text+="assign math_mismatch_o=(gold.tiles!=64'(narrow.tiles)) || (gold.chunks!=64'(narrow.chunks)) || (gold.alen!=64'(narrow.ab_bytes)) || (gold.blen!=64'(narrow.ab_bytes)) || (gold.clen!=64'(narrow.c_bytes)) || ((gold.tiles*(3*gold.chunks+2))!=64'(narrow.action_total));\n"
 text+='CSR_exact_edge: assert property (@(posedge clk_i) disable iff(!rst_ni) !mismatch_o);\nendmodule\n'
 (OUT/'csr_width_miter.sv').write_text(text)
def worker(binary,path):
 started=now();r=subprocess.run([str(binary)],capture_output=True,text=True,timeout=120)
 require(r.returncode==0,r.stdout+r.stderr)
 result=json.loads(r.stdout.strip().splitlines()[-1]);require(result['status']=='PASS','Lockstep failed')
 result.update(optimization=sys.flags.optimize,started_utc=started,finished_utc=now(),skip_count=0)
 save(path,result);print(r.stdout,flush=True)
def run():
 require(os.name!='nt','Native WSL required');OUT.mkdir(exist_ok=True);started=now();before=fingerprints();prepare()
 build=Path.home()/'npu-tests/csr-width-build';build.mkdir(parents=True,exist_ok=True)
 rows=[command(['verilator','--cc','--exe','--build','--assert','-Wno-fatal','--top-module','csr_width_miter',
  '--Mdir',build,'-o','csr_lockstep',OUT/'npu_csr_before.sv',RTL,OUT/'csr_width_miter.sv',HERE/'lockstep.cpp',
  '-CFLAGS','-std=c++17 -O2','-j','2'],'lockstep_build')]
 for mode,opt in [('normal',0),('optimized',1)]:
  path=OUT/('lockstep_'+mode+'.json')
  row=command([sys.executable,*(['-O'] if opt else []),Path(__file__).resolve(),'--worker',build/'csr_lockstep','--out',path],
              'lockstep_'+mode)
  row.update(result=path.relative_to(ROOT).as_posix(),result_sha256=sha(path),optimization=opt);rows.append(row)
 require(before==fingerprints(),'CSR inputs changed during verification')
 save(OUT/'lockstep_verification.json',dict(status='PASS',started_utc=started,finished_utc=now(),inputs=before,
  commands=rows,binary_sha256=sha(build/'csr_lockstep'),skip_count=0,
  scope='Exact before/after CSR outputs pre-edge and post-edge; independent directed validation and same-edge START/snapshot checks; finite lockstep, not exhaustive sequential formal'))
 check()
def check():
 record=json.loads((OUT/'lockstep_verification.json').read_text())
 require(record['status']=='PASS' and record['inputs']==fingerprints(),'CSR evidence stale')
 for row in record['commands']:
  require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'CSR log drift')
  if 'result' in row:
   require(sha(ROOT/row['result'])==row['result_sha256'],'CSR result drift')
   result=json.loads((ROOT/row['result']).read_text())
   require(result['optimization']==row['optimization'] and result['skip_count']==0 and
           result['random_cycles']==1000000 and result['directed_jobs']>2700 and
           result['exhaustive_tile_chunk_triples']==262144 and result['assertions_enabled'],
           'Incomplete CSR boundary/lockstep evidence')
 print('CSR lockstep PASS normal/-O: all 262144 legal tile/chunk triples, independent boundary/error oracle, same-edge START/snapshot, 1M arbitrary cycles per mode; no skips')
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');parser.add_argument('--check',action='store_true')
 parser.add_argument('--worker',type=Path);parser.add_argument('--out',type=Path);args=parser.parse_args()
 if args.worker:worker(args.worker,args.out)
 elif args.run:run()
 elif args.check:check()
 else:parser.error('select a mode')
