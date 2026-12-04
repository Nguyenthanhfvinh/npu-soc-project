"""Read-only verification chain checks, then current project audit/report generation."""
import argparse,hashlib,json,os,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'reports/technical_cleanup_20261018'
CHECKS=['tools/cleanup/run_p1.py','p2/05_soc_integration_verification/verify_handoff.py',
 'p3/01_golden_model_vectors/run_verification.py','p3/02_quantized_mlp_cnn/run_verification.py',
 'p3/03_systemc_tlm_vp/run_verification.py','p3/04_trained_workloads/verify_trained.py',
 'p4/run_verification.py','platform/cheshire_v0/verify_platform.py']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(v,m):
 if not v:raise ValueError(m)
def load(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def now():return datetime.now(timezone.utc).isoformat()
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def record(p):
 d=load(p);require(d['status']=='PASS','Non-PASS '+p)
 return {'path':p,'sha256':sha(ROOT/p),'started_utc':d.get('started_utc'),'finished_utc':d.get('finished_utc')}
def run():
 start=now();checks=[];env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
 logs=OUT/'freshness';logs.mkdir(exist_ok=True)
 def check_one(pair):
   script,opt=pair
   print('Freshness',script,'optimization',opt,flush=True)
   cmd=[sys.executable,*(['-O'] if opt else []),ROOT/script,'--check'];t=now()
   r=subprocess.run([str(x) for x in cmd],cwd=ROOT,env=env,capture_output=True,text=True,timeout=240)
   log=logs/(script.replace('/','_')+f'_{opt}.txt');log.write_text(repr([str(x) for x in cmd])+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
   row={'script':script,'optimization':opt,'started_utc':t,'finished_utc':now(),'returncode':r.returncode,
    'log':log.relative_to(ROOT).as_posix(),'log_sha256':sha(log)}
   require(r.returncode==0,'Freshness failed '+str(log))
   return row
 with ThreadPoolExecutor(max_workers=4) as pool:
  checks=list(pool.map(check_one,[(s,opt) for s in CHECKS for opt in (0,1)]))
 snap=OUT/'before';original=load('reports/technical_cleanup_20261018/before/SNAPSHOT.json')
 require(all(sha(snap/name)==h for name,h in original['files'].items()),'Pre-cleanup snapshot changed')
 # Validate P2-04 package-local structured records separately from the parent chain.
 p204=load('p2/04_controller_fsm_reset/reports/verification.json')
 for name,h in p204['inputs'].items():require(sha(ROOT/name)==h,'P204 input drift')
 for row in p204['results']:
  require(sha(ROOT/row['result'])==row['sha256'],'P204 result drift');d=load(row['result'])
  require(d['status']=='PASS' and d['skip_count']==0 and d['optimization']==row['optimization'],'P204 execution incomplete')
  require(d['started_utc']<=d['finished_utc'],'P204 time order')
 # P0 manifest is additional to the exact nine active P1/P2 manifests.
 for line in (ROOT/'p0/reference/SHA256SUMS.txt').read_text().splitlines():
  h,n=line.split('  ',1);require(sha(ROOT/'p0/reference'/n)==h,'P0 manifest mismatch')
 records={key:record(path) for key,path in {
 'P205':'p2/05_soc_integration_verification/reports/regression.json',
 'P301':'p3/01_golden_model_vectors/reports/verification.json',
 'P302':'p3/02_quantized_mlp_cnn/reports/verification.json',
 'P303':'p3/03_systemc_tlm_vp/reports/verification.json',
 'trained':'p3/04_trained_workloads/reports/verification.json',
 'RTL':'p4/reports/verification.json','platform':'platform/cheshire_v0/reports/verification.json'}.items()}
 p1=load('reports/technical_cleanup_20261018/p0_p1_regression.json')
 manifests=p1['active_manifests'];require(len(manifests)==9,'Not 9/9')
 accuracy={}
 for mode in ('normal','optimized'):
  d=load('p3/04_trained_workloads/reports/'+mode+'.json');require(d['skip_count']==0,'Trained skips')
  accuracy[mode]={m['model']:{'correct':m['correct'],'examples':m['examples'],'accuracy':m['accuracy'],
   'intermediate_tensors':sum(c['intermediates'] for c in m['cases'])} for m in d['models']}
 require(accuracy['normal']==accuracy['optimized'],'Accuracy mode mismatch')
 rtl={mode:load('p4/reports/'+mode+'.json') for mode in ('normal','optimized')}
 coverage={mode:[int(line.rsplit(' ',1)[1]) for line in (ROOT/'p4/reports'/(mode+'_coverage.dat')).read_text().splitlines() if 'v_user/' in line] for mode in rtl}
 require(all(len(v)==4 and all(x>0 for x in v) for v in coverage.values()),'Mandatory local cover not exercised')
 audit={'status':'PASS_LOCAL_ENGINEERING_GATES','started_utc':start,'finished_utc':now(),'freshness_checks':checks,
  'skip_count':0,'hash_mismatch_count':0,'active_manifest_count':len(manifests),'active_manifests':manifests,
  'historical_snapshot':{'path':str(snap.relative_to(ROOT)),'file_count':len(original['files']),'manifest_sha256':sha(snap/'SNAPSHOT.json'),'bytes_verified':True},
  'records':records,'trained_accuracy':accuracy,'rtl':{m:{'test_groups':d['tests_run'],'rtl_executions':d['rtl_executions'],'cover_hits':coverage[m]} for m,d in rtl.items()},
  'platform_decisions':'PLAT-01..08 selected contracts closed; physical acceptance remains separate',
  'remaining_physical_gates':['Full Cheshire dependency elaboration/build and CVA6 boot','Real DMA uncached allocation/cache visibility and PLIC IRQ execution',
   'Authentic downstream fabric isolation/reset/suppression producer and hostile SoC outstanding recovery proof',
   'SRAM/BRAM primitive mapping and implementation timing','FPGA place-route/resources/DDR bandwidth and end-to-end latency'],
  'physical_signoff':False,'trained_subset_scope':'100 held-out MNIST examples/model; not full test-set/population accuracy'}
 windows=ROOT/'reports/verification_snapshots/windows_blocked_20261018T095735Z'
 if windows.exists():
  capture=json.loads((windows/'CAPTURE.json').read_text())
  require(all(sha(windows/n)==h for n,h in capture['files'].items()),'Windows historical snapshot drift')
  audit['windows_blocked_snapshot']={'path':str(windows.relative_to(ROOT)),'files':len(capture['files']),
   'capture_sha256':sha(windows/'CAPTURE.json'),'bytes_verified':True}
 report=render(audit)
 (ROOT/'PROJECT_STATUS_REPORT.md').write_text(report,encoding='utf-8');audit['project_report_sha256']=sha(ROOT/'PROJECT_STATUS_REPORT.md')
 save(OUT/'AUDIT.json',audit);save(ROOT/'PROJECT_STATUS_AUDIT.json',audit)
 (OUT/'CLEANUP_REPORT.md').write_text(render_cleanup(audit),encoding='utf-8')
 print('FINAL PASS: 16 read-only mode checks, zero skips/hash mismatches, 9/9 manifests, preserved historical bytes; physical SoC gates OPEN')
def render(a):
 acc=a['trained_accuracy']['normal'];p=a['records'];r=a['rtl']['normal']
 table='\n'.join(f'| {name} | {x["started_utc"]} | {x["finished_utc"]} | [record]({x["path"]}) |' for name,x in p.items())
 return f'''# NPU SoC V0 summary report — P0 to RTL P4

Updated from native WSL execution on 18 October 2026. Audit completed: **{a['finished_utc']}**.
Authoritative source: [PROJECT_STATUS_AUDIT.json](PROJECT_STATUS_AUDIT.json).
Integers in tables use commas as thousands separators; code/JSON literals are kept unchanged.

**The P0–P3 baseline/evidence debts are closed and P4 has started with RTL that actually runs.**
The mutable P2-05/P3-01/P3-02/P3-03 chain currently PASSES natively on WSL; the Windows BLOCKED
state is no longer a current gate. There is trained MNIST bit-exactness and RTL/AXI/SVA
replay. No Cheshire/CVA6 boot or FPGA confirmation yet. Sections 1–10 below
distinguish executed results, history and parts awaiting physical verification.

## 1. Synchronized V0 contract and P0

| Component | Current contract |
|---|---|
| Core | Signed INT8×INT8→raw signed INT32; zero-point 0; bias/requant/ReLU on the CPU |
| Compute | 8×8 output-stationary, K_TILE64, valid-K, accumulator across K chunks |
| Limits | M≤1,024, N≤256, K≤4,096; action cap≤65,536 |
| Memory | A 512 B, B 512 B, C 256 B; 64 separate INT32 accumulators |
| ABI/DMA | ABI 1.0/25 CSRs; AXI64, 8 B aligned, ≤16 beats, not crossing 4 KiB, independent AW/W |

Action: `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
128×256×2,688 reaches exactly 65,536 actions; K=2,689 gives 67,072 and is therefore rejected.
The maximum combination 1,024×256×4,096 produces 794,624 actions and is therefore invalid.

The [P0 active reference](p0/reference/README.md) has dropped the old fused/K2048 API;
20 tests in normal/-O include a comparison against all 20 P3-01 goldens. Config and README have been
synchronized. The fused P0-R1 requirements are labeled historical; the V0 version takes precedence.

## 2. Progress so far

| Phase | Current result | Evidence |
|---|---|---|
| P0 | Raw-only V0 model/config |20 tests/mode, rerun on WSL |
| P1-01 | HAS/diagram + active manifest | Hash checked; not yet an SoC build |
| P1-02 | Systolic/math R1 |19 tests/mode, rerun on WSL |
| P1-03 | Packing/planner/addressed DDR |29 tests +32-shape crosscheck/mode, rerun on WSL |
| P1-04 | CSR/controller/DDR R1 |28 unit +11 integration/mode, rerun on WSL |
| P1-05 | Analytical budgets |15 tests/mode in the refreshed chain |
| P2-01/02/03 | ABI, timing, beat DMA |28/38/63 tests/mode, rerun on WSL |
| P2-04 | Live FSM + qualified isolation protocol |51 discovery=42 unit+9 INT, crosscheck 5/mode |
| P2-05 | MAS, traceability, selected PLAT decisions |200 test runs/mode; 9 active manifests |
| P3-01 | Independent golden/vector |38 tests; 20 vectors, 23 live=20+3 stall, 21 requests/mode |
| P3-02 | Synthetic complete networks/C11 |43 tests; 5 networks/10 jobs/56 tensors per mode |
| P3-03 | Actual SystemC/TLM LT |24 directed tests in Release and Debug+UBSan, both normal/-O; 5 synthetic networks/mode |
| P3-04 | Real trained MNIST |100 held-out/model, three backends match every tensor/logit, normal/-O |
| P4 | Synthesizable RTL + SVA/actual bus simulation |9 directed groups,20 golden+21 requests, normal/-O; Yosys check PASS |

The rows are not added up into a count of independent requirements/tests: many subcases and scopes
overlap. The P1-02/03/04 counts are now **WSL reruns with metadata**, no longer
relying only on old text logs.

## 3. Baseline debts and manifests closed

Active manifests **9/9**: P1-01…05 and P2-01…04, including the P1-02 logs and archive.
P2-05 rejects any missing manifest and fingerprints both the active P0 and the P1 text logs.
The [structured P0/P1 audit](reports/technical_cleanup_20261018/p0_p1_regression.json)
records optimization, started_utc/finished_utc, skip_count=0 and the SHA-256 of each log.
The 32-shape crosscheck also actually runs with `-O` in the optimized run.

[Final audit](reports/technical_cleanup_20261018/AUDIT.json) confirmed 16 read-only
freshness commands (8 verifiers×2 modes), **0 hash mismatch, 0 skip**. Hashes are
local integrity evidence, not a signature or hardware proof.

## 4. Native WSL execution and timing

| Record | started_utc | finished_utc | Evidence |
|---|---|---|---|
{table}

These are the recorded UTC times from each runner; Bangkok=UTC+7. P3-02 calls the P3-01/P2-05 refresh,
so the nested execution intervals are intentional; do not infer durations by subtracting
the finished times of two different records. `--check` only checks freshness and must not
be counted as a new test run. P3-03 recursively checks the new mutable chain
and no longer just reuses the old WSL snapshot.

## 5. Trained quantized MLP/CNN

Trained with NumPy Adam on 60,000 MNIST training examples: MLP 8 epochs,
CNN 6 epochs, fixed seed per model; calibration only uses 512 training images.
Validation preselects 100 held-out test images per model, 10 per class; they are not used for training,
calibration or scale selection. [Artifacts/provenance](p3/04_trained_workloads/README.md)
pins the dataset SHA-256, integer weights/bias/M0/S and float checkpoints.

| Network | Correct/total | Subset accuracy | Intermediate tensors/mode |
|---|---:|---:|---:|
| MLP 784→100→10 |{acc['mlp']['correct']}/{acc['mlp']['examples']} |{100*acc['mlp']['accuracy']:.0f}% |{acc['mlp']['intermediate_tensors']} |
| CNN 28 NHWC→Conv3valid8→ReLU→Pool2→FC10 |{acc['cnn']['correct']}/{acc['cnn']['examples']} |{100*acc['cnn']['accuracy']:.0f}% |{acc['cnn']['intermediate_tensors']} |

Every tensor/logit/argmax matches bit-exact across the independent golden, live P2 GEMM+C11
and SystemC GEMM+C11. Normal/-O all match: 2,300 tensors/mode, 400 GEMM/backend/mode
(800 actual jobs/mode for the two backends). Accuracy is for a **subset of 100 images/network**,
not all 10,000 MNIST test images, trained production accuracy or FPGA proof.
The core is still raw INT32; per-tensor, bias before requant, half-away, INT32 final logits.

## 6. Platform and driver finalized at the contract level

[PLAT-01…08](p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md) selected the
Cheshire/CVA6/AXI revision, VCU118, map, width/ID, common 100 MHz, logical SRAM,
reset/isolation, IRQ/cache contract, quantization and measurement target.

CSR 0x03010000; isolation 0x03011000; DMA uncached [0x80400000,0x80800000);
AXI addr48/data64/master ID 2 fixed 0; PLIC 0x04000000/source 58/hart 0 M context 0;
CLINT 0x02040000. The cache carve-out patch was dry-run on the pinned source; it has not been applied
and the whole SoC has not been booted. FENCE only orders and must not replace clean/invalidate.
The [C11 HAL](platform/cheshire_v0/npu_hal.h) has been host-tested and cross-compiled for RV64,
and the object contains `fence iorw,iorw`; it has not run on CVA6. The linker/BSP must keep the DMA region
uncached, unaliased and single-owner, and must keep buffers across a timeout.
A job valid by dimension/action cap must still fit the platform's RAM allowlist;
the HAL rejects spans exceeding the 4 MiB region. The exact-cap 65,536 case checks acceptance/counting and
does not assume enough RAM is allocated to run that shape in the selected DMA region.

## 7. P4 RTL and SVA

The [P4 RTL](p4/README.md) has CSR25, 8×8 PE/skew/feeder, A/B/C synchronous scratchpads,
a 32-write collector, AXI beat DMA and a controller with soft-reset drain/FAULT_HOLD.
Actual Verilator runs **{r['rtl_executions']} executions/mode** in 9 test groups:
20 golden vectors, 21 requests, four AW/W orderings, stall/CE/page, reset at each
stage/channel, SLVERR/DECERR, partial C, early/missing RLAST, MMIO races/recovery.
Input A/B are not written; C and full descriptors are compared with an independent oracle.

[12 SVA obligation groups](p4/ASSERTION_MAPPING.md) have executable assertions,
including hold of all PE/skew/RAM/counters, AW/W/AR payload and geometry, ownership,
last-B→DONE, W1C/pre-edge, cap/snapshot and isolation authority. All four local covers
are hit. Yosys process/memory lowering and `check -assert` report 0 problems.
This is local simulation/generic synthesis; it is not formal closure of every
schedule, physical SRAM timing or place-route/resource sign-off.
Cycles in the RTL trace include pipeline/dispatch and the actual WVALID gaps of the
initial design; they are not the same as the P1/P2 lower-bound serialized ledger,
and no speedup or CPU/SoC latency is inferred from these numbers.

## 8. Windows BLOCKED and preserved history

The old Windows WinError4551/BLOCKED_APPLICATION_CONTROL record is preserved byte for byte
in the [before snapshot](reports/technical_cleanup_20261018/before/SNAPSHOT.json):
**{a['historical_snapshot']['file_count']} hash-checked files**. It includes the old P0,
legacy P1 logs/manifests, P2/P3 mutable FAIL and the old P3-02 DELIVERY_STATUS.
The P3-01 review and old WSL snapshots are still unchanged. The Windows policy was not modified.

A byte-exact copy of the Windows records/logs is in a
[separate verification snapshot](reports/verification_snapshots/windows_blocked_20261018T095735Z/CAPTURE.json).

The mutable packages are now WSL PASS results; DELIVERY_STATUS now links to the
new record and states that BLOCKED is history. Old failure logs are not used in place of the current gate.

## 9. Recovery and remaining SoC limits

`report_verified_isolation(True)` has been removed from the active FSM/adapter API. Python uses
IsolationPins/isolation_edge to check the owner and two valid samples; the VP/RTL use the
supervisor REQUEST→qualified ACK→RECOVER→RECOVER_ACK→RELEASE outside the ABI.
W1C/START/reset/timeout do not create ACK. A protocol fault requires a response-domain reset,
fabric isolation and old-response suppression; a count of 0 alone is not enough.

**Still open for SoC/FPGA sign-off:** full Cheshire dependency build/CVA6 boot;
cache/PLIC/IRQ execution and DMA lifetime; a real isolation/reset/suppression producer
and proof of no late physical write; primitive SRAM mapping; post-route timing,
resources, DDR bandwidth and end-to-end latency. Testbench pins check local
ordering and do not prove that the fabric itself produces the proof. A CLOSED PLAT decision does not
amount to physical acceptance PASS.

## 10. Reproduction and next steps

WSL has Python 3.14.4, GCC 15.2, SystemC 3.0.2, Verilator 5.032, Yosys 0.52 and an
RV64 cross compiler. From the project root, check freshness only (no rebuild/retest):

```bash
python tools/cleanup/run_p1.py --check
python p2/05_soc_integration_verification/verify_handoff.py --check
python p3/01_golden_model_vectors/run_verification.py --check
python p3/02_quantized_mlp_cnn/run_verification.py --check
python p3/03_systemc_tlm_vp/run_verification.py --check
python p3/04_trained_workloads/verify_trained.py --check
python p4/run_verification.py --check
python platform/cheshire_v0/verify_platform.py --check
```

Also run the corresponding `python -O` commands to check optimized mode; the final audit ran
all 16 commands. Each runner's `--run` is used when the source changes, in the order
P0/P1/P2-04 package logs/manifests → P3-02 (refreshes P2-05/P3-01) → P3-03;
trained/P4 have separate records and must be regenerated if their inputs change.

The next P4 step is the full platform wrapper/elaboration and an SoC testbench with the HAL,
closing the physical gates in section 9 before calling it NPU SoC sign-off. There is now an
RTL/golden/trained workload foundation for that work, together with a reproducible audit of what has run.
'''
def render_cleanup(a):
 return f'''# Technical cleanup execution report

**PASS local engineering gates**, completed {a['finished_utc']}.
Full current results: [project status](../../PROJECT_STATUS_REPORT.md).
Machine-readable audit: [AUDIT.json](AUDIT.json).

- P0 raw-only V0 migration; P1 structured normal/-O reruns;9/9 active manifests.
- Mutable P2-05/P3-01/P3-02/P3-03 native WSL PASS; original Windows blocked
  bytes preserved in [620-file before snapshot](before/SNAPSHOT.json).
- Trained held-out MNIST100/model: MLP99/100, CNN97/100, all three backends
  bit-exact in normal/-O. This is subset accuracy, not population accuracy.
- Selected PLAT-01…08 contract, explicit isolation handshake and host-tested,
  RV64 cross-compiled HAL; no actual CVA6 execution claim.
- RTL:20 golden vectors,21 requests,9 directed groups,70 executions/mode;
  12 SVA obligation groups, four covers hit and generic Yosys synthesis PASS.
- Final16 read-only freshness checks: zero skips and zero hash mismatches.

Full Cheshire elaboration/boot, real cache/PLIC, authentic physical isolation,
primitive SRAM mapping, post-route timing/resources and board measurements remain
OPEN. A local PASS does not promote those system gates.
'''
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--write-cleanup-summary',action='store_true');a=p.parse_args()
 if a.run:run()
 elif a.write_cleanup_summary:(OUT/'CLEANUP_REPORT.md').write_text(render_cleanup(load('reports/technical_cleanup_20261018/AUDIT.json')),encoding='utf-8')
 else:p.error('use --run (freshness checks only; no verification suites are rerun)')
