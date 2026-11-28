"""Actual UltraScale+ cell mapping and reset/DDR epoch formal safety."""
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'reports/soc_boot_20261018'
def run(script,name,timeout=600):
 file=OUT/(name+'.ys');file.write_text(script+'\n')
 r=subprocess.run(['yosys','-Q','-T','-s',str(file)],capture_output=True,text=True,timeout=timeout)
 (OUT/(name+'.txt')).write_text(r.stdout+r.stderr)
 if r.returncode:raise ValueError(name+' failed: '+(r.stdout+r.stderr)[-2000:])
 return r.stdout
def mapping():
 rtl=sorted((ROOT/'p4/rtl').glob('*.sv'));net=OUT/'xilinx_mapped.json'
 run('read_verilog -sv -DSYNTHESIS '+' '.join(map(str,rtl))+'\nsynth_xilinx -family xcup -top npu_platform_wrapper -noiopad -noclkbuf\ncheck -assert\nstat\nwrite_json '+str(net),'target_synthesis',900)
 data=json.loads(net.read_text());counts={}
 def walk(name):
  for c in data['modules'][name].get('cells',{}).values():
   t=c['type']
   if t in data['modules'] and not int(data['modules'][t].get('attributes',{}).get('blackbox','0'),2):walk(t)
   else:counts[t]=counts.get(t,0)+1
 walk('npu_platform_wrapper')
 record=dict(status='PASS_SYNTHESIS_ONLY',family='xcup',part='xcvu9p-flga2104-2L-e',yosys_check_errors=0,cells=counts,
  lut=sum(v for k,v in counts.items() if k.startswith('LUT')),ff=sum(v for k,v in counts.items() if k.startswith('FD')),dsp=counts.get('DSP48E2',0),ramb36=counts.get('RAMB36E2',0),carry8=counts.get('CARRY8',0),carry4=counts.get('CARRY4',0),clock_ns=10.0,
  routed_timing='SEPARATE_VIVADO_IMPLEMENTATION_GATE',scope='NPU wrapper only; not full Cheshire utilization or timing closure')
 if record['ramb36']!=3:raise ValueError('NPU physical RAMB count changed')
 (OUT/'target_synthesis.json').write_text(json.dumps(record,indent=2)+'\n')
def formal():
 ddr=ROOT/'p4/soc_boot'
 log=run('read_verilog -formal -sv -DSYNTHESIS '+' '.join(str(ddr/n) for n in ['npu_ddr_queued_target.sv','npu_target_reset_supervisor.sv','ddr_reset_proof.sv'])+'\nprep -top ddr_reset_proof -flatten\nasync2sync\nopt\nmemory_map\nopt\nsat -seq 2 -tempinduct -set-init-zero -prove-asserts -verify -maxsteps 16','ddr_reset_formal',900)
 if 'SUCCESS' not in log:raise ValueError('No successful induction proof')
 (OUT/'ddr_reset_formal.json').write_text(json.dumps(dict(status='PASS',method='Yosys SAT temporal induction',payload_abstraction='zero data/full byte masks, real four-slot/three-stage controls',scope='DDR generation/physical-write gating and reset authority; admission cut at isolation request is modeled. Not whole-SoC liveness/Byzantine proof.'),indent=2)+'\n')
 print('Technology synthesis and DDR reset induction PASS',flush=True)

def control_sim(top, sources, name):
 build=Path.home()/'npu-tests/cheshire-boot-build'/name;build.mkdir(parents=True,exist_ok=True)
 cmd=['verilator','--binary','--timing','--assert','-Wno-fatal','--top-module',top,'--Mdir',str(build),'-o',name,*[str(ROOT/'p4/soc_boot'/s) for s in sources]]
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
 (OUT/(name+'_build.txt')).write_text(r.stdout+r.stderr)
 if r.returncode:raise ValueError(name+' build failed: '+r.stderr[-2000:])
 r=subprocess.run([str(build/name)],capture_output=True,text=True,timeout=60)
 (OUT/(name+'.txt')).write_text(r.stdout+r.stderr)
 if r.returncode or 'PASS:' not in r.stdout:raise ValueError(name+' controls failed: '+r.stdout+r.stderr)
 print(r.stdout,flush=True)
if __name__=='__main__':
 if '--formal' not in sys.argv:mapping()
 formal()
 control_sim('replay_guard_tb',['npu_ddr_queued_target.sv','replay_guard_tb.sv'],'replay_guard')
 control_sim('target_reset_tb',['npu_target_reset_supervisor.sv','target_reset_tb.sv'],'target_reset_controls')
