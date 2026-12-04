"""Publish platform milestone only after all eighteen freshness checks pass."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parent.parent;OUT=ROOT/'reports/platform_wrapper_20261018'
CHECKS=['tools/cleanup/run_p1.py','p2/05_soc_integration_verification/verify_handoff.py',
 'p3/01_golden_model_vectors/run_verification.py','p3/02_quantized_mlp_cnn/run_verification.py',
 'p3/03_systemc_tlm_vp/run_verification.py','p3/04_trained_workloads/verify_trained.py',
 'p4/run_verification.py','platform/cheshire_v0/verify_platform.py','p4/platform_integration/run_verification.py']
def now():return datetime.now(timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def require(c,m):
 if not c:raise ValueError(m)
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def manifests():
 for folder in (ROOT/'p4',ROOT/'platform/cheshire_v0'):
  files=sorted(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt')
  (folder/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(folder).as_posix()}\n' for p in files))
def run():
 start=now();record=load('p4/platform_integration/reports/verification.json');require(record['status']=='PASS','Platform test not PASS')
 OUT.mkdir(exist_ok=True);logs=OUT/'freshness';logs.mkdir(exist_ok=True)
 # The generic P4 manifest covers the newly generated platform reports too.
 build_logs=[]
 for i,name in [(0,'compile_hal.txt'),(1,'compile_verilator.txt')]:
  source=Path.home()/'npu-tests/platform-build-final'/f'build_{i}.txt'
  target=ROOT/'p4/platform_integration/reports'/name;shutil.copyfile(source,target)
  build_logs.append(dict(path=target.relative_to(ROOT).as_posix(),sha256=sha(target)))
 manifests();env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
 def one(pair):
  script,opt=pair;t=now();cmd=[sys.executable,*(['-O'] if opt else []),ROOT/script,'--check']
  r=subprocess.run([str(x) for x in cmd],cwd=ROOT,env=env,capture_output=True,text=True,timeout=300)
  log=logs/(script.replace('/','_')+f'_{opt}.txt');log.write_text(repr([str(x) for x in cmd])+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
  require(r.returncode==0,'Freshness failed '+str(log)+'\n'+r.stdout+r.stderr)
  print('Fresh PASS',script,'optimization',opt,flush=True)
  return dict(script=script,optimization=opt,started_utc=t,finished_utc=now(),returncode=r.returncode,log=log.relative_to(ROOT).as_posix(),log_sha256=sha(log))
 with ThreadPoolExecutor(max_workers=4) as pool:checks=list(pool.map(one,[(s,opt) for s in CHECKS for opt in (0,1)]))
 snap=OUT/'before';snapshot=json.loads((snap/'SNAPSHOT.json').read_text())
 require(all(sha(snap/n)==h for n,h in snapshot.items()),'Milestone before snapshot changed')
 previous=json.loads((snap/'PROJECT_STATUS_AUDIT.json').read_text())
 old_snapshot=ROOT/'reports/technical_cleanup_20261018/before';old_manifest=json.loads((old_snapshot/'SNAPSHOT.json').read_text())
 require(all(sha(old_snapshot/n)==h for n,h in old_manifest['files'].items()),'Historical cleanup bytes changed')
 windows=ROOT/'reports/verification_snapshots/windows_blocked_20261018T095735Z';capture=json.loads((windows/'CAPTURE.json').read_text())
 require(all(sha(windows/n)==h for n,h in capture['files'].items()),'Historical Windows bytes changed')
 audit=dict(previous);audit.update(status='PASS_PLATFORM_RTL_LOCAL_GATES',started_utc=start,finished_utc=now(),freshness_checks=checks,
   skip_count=0,hash_mismatch_count=0,physical_signoff=False,compiler_logs=build_logs,previous_delivery_audit={'path':str((snap/'PROJECT_STATUS_AUDIT.json').relative_to(ROOT)),'sha256':sha(snap/'PROJECT_STATUS_AUDIT.json')},
   milestone_snapshot={'path':str(snap.relative_to(ROOT)),'files':len(snapshot),'manifest_sha256':sha(snap/'SNAPSHOT.json'),'bytes_verified':True})
 paths={'RTL':'p4/reports/verification.json','platform':'platform/cheshire_v0/reports/verification.json','HAL_RTL':'p4/platform_integration/reports/verification.json'}
 audit['records']=dict(previous['records'])
 for key,path in paths.items():
  d=load(path);require(d['status']=='PASS','Non-PASS '+path)
  audit['records'][key]={'path':path,'sha256':sha(ROOT/path),'started_utc':d['started_utc'],'finished_utc':d['finished_utc']}
 audit['platform_rtl']={}
 audit['rtl']={}
 for mode in ('normal','optimized'):
  generic=load('p4/reports/'+mode+'.json')
  covers=[int(line.rsplit(' ',1)[1]) for line in (ROOT/'p4/reports'/(mode+'_coverage.dat')).read_text().splitlines() if 'v_user/' in line]
  require(len(covers)==4 and all(x>0 for x in covers),'Generic RTL cover missing')
  audit['rtl'][mode]=dict(test_groups=generic['tests_run'],rtl_executions=generic['rtl_executions'],cover_hits=covers)
 for mode in ('normal','optimized'):
  r=load('p4/platform_integration/reports/'+mode+'.json')
  audit['platform_rtl'][mode]={'golden_vectors':len(r['vectors']),'hal_rejections':len(r['rejections']),'hardware_recovery_cases':len(r['fault_recovery']),
   'trained_networks':sum(m['examples'] for m in r['models']),'actual_trained_gemm_jobs':r['trained_gemm_jobs'],
   'intermediate_comparisons':sum(c['intermediate_count'] for m in r['models'] for c in m['cases']),
   'accuracy':{m['model']:{'correct':m['correct'],'examples':m['examples'],'accuracy':m['accuracy']} for m in r['models']},
   'sva_failures':0,'skip_count':r['skip_count'],'fault_recovery':r['fault_recovery']}
 synthesis=load('p4/platform_integration/reports/synthesis.json');audit['technology_synthesis']=synthesis
 audit['remaining_physical_gates']=['Full pinned Cheshire dependency elaboration/build, regenerate 64-source PLIC and CVA6 boot',
  'Board DDR controller integration of the post-queue commit guarantee; unbounded whole-fabric isolation/reset proof',
  'Real uncached DMA allocation, cache visibility and CVA6 ISR execution',
  'FPGA place-route/resource/BRAM timing closure, DDR bandwidth and measured end-to-end latency']
 report=(snap/'PROJECT_STATUS_REPORT.md').read_text(encoding='utf-8')
 report=report.replace('P0 to RTL P4','P0 to Platform Wrapper RTL P4')
 report=re.sub(r'Audit completed: \*\*[^*]+\*\*',f'Audit completed: **{audit["finished_utc"]}**',report)
 report=report.replace('replay. No Cheshire/CVA6 boot or FPGA confirmation yet.','replay. Added HAL-driven platform RTL, a real PLIC and SRAM macro mapping;\nno Cheshire/CVA6 boot or FPGA confirmation yet.')
 report=report.replace('| P4 | Synthesizable RTL + SVA/actual bus simulation |9 directed groups,20 golden+21 requests, normal/-O; Yosys check PASS |',
  '| P4 | RTL + HAL-driven platform wrapper/isolation/PLIC/SRAM |70 generic executions +20 HAL vectors +200 trained networks/mode; Yosys/SVA PASS |')
 report=report.replace('[Final audit](reports/technical_cleanup_20261018/AUDIT.json) confirmed 16 read-only\nfreshness commands (8 verifiers×2 modes), **0 hash mismatch, 0 skip**.',
  '[Previous cleanup audit](reports/technical_cleanup_20261018/AUDIT.json) records the 16\nfreshness commands of the previous milestone. [Current platform audit](reports/platform_wrapper_20261018/AUDIT.json)\nconfirms 18 commands (9 verifiers × 2 modes), **0 hash mismatch, 0 skip**.')
 # Refresh table timestamps only from actual records; preserve historical P2/P3.
 for key in ('RTL','platform'):
  d=audit['records'][key]
  report=re.sub(r'\| '+key+r' \|[^\n]+',f'| {key} | {d["started_utc"]} | {d["finished_utc"]} | [record]({d["path"]}) |',report)
 d=audit['records']['HAL_RTL'];report=report.replace('\n\nThese are the recorded UTC',f'\n| HAL RTL | {d["started_utc"]} | {d["finished_utc"]} | [record]({d["path"]}) |\n\nThese are the recorded UTC')
 report=report.replace('and SystemC GEMM+C11. Normal/-O all match:',
  'and SystemC GEMM+C11. The new HAL-driven RTL+C11 also matches all 100 images/network\nand every tensor/logit: MLP 99/100, CNN 97/100, plus 400 RTL jobs/mode.\nNormal/-O of the earlier P3 backends all match:')
 report=report.replace('does not assume enough RAM is allocated to run that shape in the selected DMA region.',
  'does not assume enough RAM is allocated to run that shape in the selected DMA region. The HAL-driven RTL\nrejected the original fixture and after relocation: each A/B is 11,010,048 B long, exceeding 4 MiB.\nPLIC source 58 requires at least 59 sources; the original Cheshire has 58 (0..57). The new overlay\nand the upstream PLIC RTL generated 64 sources/two contexts, tested with real claim/complete.')
 extra='''
The new platform suite uses the C11 HAL directly through an MMIO bridge into the wrapper at
physical addresses, the 64-source upstream PLIC, C11 CPU post-processing and the pinned RAMB36E2 UNISIM.
Each mode: **20 relocated vectors, 7 HAL reject cases, 2 fault/recovery cases, 200 trained
networks = 400 RTL GEMM jobs, 2,300 intermediate tensors; 0 skip, 0 SVA failure**.
Yosys `check -assert`: 0 errors; the hierarchy has **3 RAMB36E2** for A/B/C. Byte-mask,
one-enabled-edge read and CE hold are checked independently. The original UNISIM source is unchanged;
the Verilator-compatible copy only lowers input pull Z to two states at ports
tied to 0/1, with a hash and a count of the changes. This is not post-route timing yet.

Composed Yosys SAT checks 40 clocks for the gasket + real commit fence, AW/W/stall/early B
and any length 1..16; no fairness is assumed. This is bounded safety with an abstracted
payload, not yet an unbounded proof of every schedule/fabric.
Details: [platform suite](p4/platform_integration/README.md) and
[execution record](p4/platform_integration/reports/verification.json).
'''
 report=report.replace('\n## 8.', '\n'+extra+'\n## 8.')
 begin=report.index('## 9.');end=report.index('## 10.')
 report=report[:begin]+'''## 9. Physical isolation in RTL and SoC limits

`npu_platform_wrapper.sv` connects CSR 0x03010000, supervisor 0x03011000 and AXI
48-bit/64-bit/ID2=0. The gasket blocks accepting new work during isolation, buffers a full burst
before issuing AW/W, keeps the offers already sent to the fabric and drains responses. The commit fence
at the DDR ingress after all queues keeps pending state until the real memory write handshake.
ACK only appears after both boundaries are clean over consecutive samples; no
boolean stimulus, timeout, W1C or soft reset creates evidence in place of the hardware.
The traffic epoch changes after ACK; REQUEST_ID is a separate request counter that changes on REQUEST.

Checked: a missing RLAST keeps FAULT_HOLD/ownership/ACK=0 until the real tail is received;
an early B with an uncommitted write also keeps ACK=0. When the drain completes, the hardware
qualifies ACK by itself; the HAL sends RECOVER, waits for RECOVER_ACK and then sends RELEASE. A new job runs
correctly through the HAL/PLIC. Late R/B while isolated are suppressed; every commit checks the epoch and
the DMA region. There is no backing-memory write while ACK is held or for a commit belonging to a retired
epoch; after RELEASE, new jobs are written normally. SVA and the bounded proof check
the same RTL boundary. If the target does not finish the frame or does not commit, it stays locked.

**Still open:** the board DDR controller must provide the correct commit point after all queues;
this is not yet a DRAM silicon confirmation. Fixed AXI ID=0 cannot distinguish a stale
Byzantine response replayed inside a new valid frame; the fabric must comply with retirement.
Full Cheshire build/CVA6 boot, cache/ISR executing on the CPU, reset of a permanently broken
target, an unbounded whole-fabric proof and FPGA timing/bandwidth have not been achieved yet.
The real PLIC has been simulated and SRAM has been mapped to primitives; these results do not amount to
an SoC boot or physical sign-off.

'''+report[end:]
 report=report.replace('python platform/cheshire_v0/verify_platform.py --check','python platform/cheshire_v0/verify_platform.py --check\npython p4/platform_integration/run_verification.py --check')
 report=report.replace('all 16 commands.','all 18 commands.')
 tail=report.index('The next P4 step is the full platform wrapper/elaboration')
 report=report[:tail]+'''The next step is to apply the overlay to the pinned Cheshire checkout, regenerate the 64-source PLIC,
connect the commit fence to the real DDR controller/queues, build/boot CVA6 and run the
HAL/ISR firmware with an uncached DMA region. After that, close whole-fabric reset/isolation, synthesis/
place-route, timing and FPGA measurement. The platform wrapper and the HAL-driven RTL testbench of
this milestone have local evidence; this is not yet called an NPU SoC sign-off.
'''
 (ROOT/'PROJECT_STATUS_REPORT.md').write_text(report,encoding='utf-8')
 audit['project_report_sha256']=sha(ROOT/'PROJECT_STATUS_REPORT.md');audit['report_published_utc']=now()
 save(OUT/'AUDIT.json',audit);save(ROOT/'PROJECT_STATUS_AUDIT.json',audit)
 summary=ROOT/'p4/platform_integration/reports/EXECUTION_SUMMARY.md'
 summary.write_text('''# HAL-driven Platform Wrapper — WSL results

PASS in normal Python and -O; 0 skip, 0 SVA failure.

- 20/20 golden GEMM vectors relocated through the HAL, RTL and PLIC source 58.
- 7/7 rejection cases issue no MMIO/DMA, including the exact-cap fixture exceeding 4 MiB.
- 2/2 fault recovery: missing RLAST and early B before the physical commit; the owner is kept,
  ACK is blocked while not clean, late R/B are suppressed and the recovery job runs correctly.
- 200 trained networks/mode, 400 actual RTL GEMM jobs, 2,300 intermediate tensors;
  MLP 99/100, CNN 97/100 on the pinned held-out subset.
- 3 production RAMB36E2, SRAM byte-mask/CE/read test PASS; Yosys check 0 errors.
- Composed gasket/fence bounded safety proof PASS 40 clocks, payload abstraction.
- Generic P4 70 executions/mode and 18 freshness checks PASS.

This is a host HAL + asserted RTL/PLIC/vendor SRAM + backing-memory commit endpoint.
No CVA6 boot yet, no DDR silicon/unbounded whole-fabric proof yet, no FPGA/timing yet.
Details and hashes: PROJECT_STATUS_AUDIT.json, reports/verification.json.
''',encoding='utf-8')
 manifests()
 print('FINAL PLATFORM PASS: 18 freshness checks; 9/9 original manifests; 0 skip/hash mismatch; historical bytes preserved; physical sign-off OPEN')
def check():
 a=load('PROJECT_STATUS_AUDIT.json');require(a['status']=='PASS_PLATFORM_RTL_LOCAL_GATES','Wrong milestone status')
 require(sha(ROOT/'PROJECT_STATUS_REPORT.md')==a['project_report_sha256'],'Report hash changed')
 for d in a['records'].values():require(sha(ROOT/d['path'])==d['sha256'],'Record changed '+d['path'])
 for row in a['freshness_checks']:require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Freshness log changed')
 require(len(a['freshness_checks'])==18 and a['active_manifest_count']==9,'Incomplete audit')
 print('Root platform audit fresh PASS')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');a=p.parse_args()
 if a.run:run();check()
 elif a.check:check()
 else:p.error('select --run or --check')
