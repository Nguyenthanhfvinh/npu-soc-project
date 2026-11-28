"""Technology mapping and bounded composed write-isolation proof with Yosys."""
from pathlib import Path
import subprocess,json
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];REPORTS=HERE/'reports'
def command(script,name,timeout=300):
 p=REPORTS/(name+'.ys');p.write_text(script+'\n')
 r=subprocess.run(['yosys','-Q','-T','-s',str(p)],cwd=ROOT,capture_output=True,text=True,timeout=timeout)
 (REPORTS/(name+'.txt')).write_text(r.stdout+r.stderr)
 if r.returncode:raise ValueError(name+' failed: '+(r.stdout+r.stderr)[-3000:])
 return r.stdout+r.stderr
def run():
 REPORTS.mkdir(exist_ok=True)
 rtl=sorted((ROOT/'p4/rtl').glob('*.sv'))
 script='read_verilog -lib -sv /usr/share/yosys/xilinx/cells_xtra.v\nread_verilog -sv -DSYNTHESIS '+' '.join(map(str,rtl))+'\nhierarchy -check -top npu_platform_wrapper\nproc\nopt\nmemory\nopt\ncheck -assert\nstat\nwrite_json '+str(REPORTS/'mapped.json')
 log=command(script,'mapping')
 d=json.loads((REPORTS/'mapped.json').read_text());count=0
 for module in d['modules'].values():
  count+=sum(c['type']=='RAMB36E2' for c in module.get('cells',{}).values())
 # Parameterized A/B share a module definition: count hierarchical instances.
 def cells(name):
  total=0
  for c in d['modules'][name].get('cells',{}).values():
   if c['type']=='RAMB36E2':total+=1
   elif c['type'] in d['modules'] and not d['modules'][c['type']].get('attributes',{}).get('blackbox'):total+=cells(c['type'])
  return total
 count=cells('npu_platform_wrapper')
 if count!=3:raise ValueError('Expected three physical RAMB36E2 instances, got '+str(count))
 proof='read_verilog -formal -sv -DSYNTHESIS '+str(ROOT/'p4/rtl/npu_axi_isolation.sv')+' '+str(ROOT/'p4/rtl/npu_ddr_commit_fence.sv')+' '+str(HERE/'isolation_proof.sv')+'\nprep -top isolation_proof -flatten\nasync2sync\nopt\nmemory_map\nopt\nsat -seq 40 -set-init-zero -prove-asserts -verify\n'
 log=command(proof,'isolation_proof',600)
 if 'SUCCESS' not in log:raise ValueError('Isolation proof did not pass')
 result={'status':'PASS','yosys_check_errors':0,'physical_RAMBs':count,'proof':'bounded safety, 40 clocks, composed real gasket/fence, arbitrary AW/W ordering/stalls/early B/length1..16; no fairness or completion guarantee','simulation_only_payload_abstraction':True}
 (REPORTS/'synthesis.json').write_text(json.dumps(result,indent=2)+'\n');print('Yosys mapping and bounded isolation proof PASS',flush=True)
if __name__=='__main__':run()
