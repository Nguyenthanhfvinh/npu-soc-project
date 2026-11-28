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
 return f'''# Báo cáo tổng hợp NPU SoC V0 — P0 đến RTL P4

Cập nhật từ thực thi native WSL ngày 18/10/2026. Audit hoàn tất: **{a['finished_utc']}**.
Nguồn authoritative: [PROJECT_STATUS_AUDIT.json](PROJECT_STATUS_AUDIT.json).
Số nguyên trong bảng dùng khoảng trắng phân nhóm hàng nghìn; literal code/JSON giữ nguyên.

**Đã đóng các nợ baseline/evidence P0–P3 và khởi động P4 bằng RTL chạy thật.**
Chuỗi mutable P2-05/P3-01/P3-02/P3-03 hiện PASS native WSL, không còn trạng thái
Windows BLOCKED làm gate hiện hành. Có trained MNIST bit-exact và RTL/AXI/SVA
replay. Chưa có xác nhận boot Cheshire/CVA6 hoặc FPGA. Các mục1–10 dưới đây
phân biệt kết quả đã thực thi, lịch sử và phần chờ kiểm chứng vật lý.

## 1. Hợp đồng V0 và P0 đã đồng bộ

| Thành phần | Hợp đồng hiện tại |
|---|---|
| Core | Signed INT8×INT8→raw signed INT32; zero-point0; bias/requant/ReLU ở CPU |
| Compute | 8×8 output-stationary, K_TILE64, valid-K, accumulator qua K chunk |
| Giới hạn | M≤1 024, N≤256, K≤4 096; action cap≤65 536 |
| Bộ nhớ | A 512 B, B 512 B, C 256 B; 64 accumulator INT32 riêng |
| ABI/DMA | ABI1.0/25 CSR; AXI64, căn8 B, ≤16 beat, không vượt4 KiB, AW/W độc lập |

Action: `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
128×256×2 688 đạt đúng65 536 action; K=2 689 thành67 072 nên bị loại.
Tổ hợp cực đại1 024×256×4 096 sinh794 624 action nên không hợp lệ.

[P0 active reference](p0/reference/README.md) đã bỏ API fused/K2048 cũ;
20 test thường/-O gồm đối chiếu toàn bộ20 golden P3-01. Config và README đã
đồng bộ. Requirements P0-R1 fused được gắn nhãn lịch sử, bản V0 có ưu tiên.

## 2. Đã làm tới đâu

| Giai đoạn | Kết quả hiện có | Bằng chứng |
|---|---|---|
| P0 | Raw-only V0 model/config |20 test/mode, WSL chạy lại |
| P1-01 | HAS/diagram + active manifest | Hash đã kiểm; chưa là SoC build |
| P1-02 | Systolic/math R1 |19 test/mode, WSL chạy lại |
| P1-03 | Packing/planner/addressed DDR |29 test +32-shape crosscheck/mode, WSL chạy lại |
| P1-04 | CSR/controller/DDR R1 |28 unit +11 integration/mode, WSL chạy lại |
| P1-05 | Analytical budgets |15 test/mode trong refreshed chain |
| P2-01/02/03 | ABI, timing, beat DMA |28/38/63 test/mode, WSL chạy lại |
| P2-04 | Live FSM + qualified isolation protocol |51 discovery=42 unit+9 INT, crosscheck5/mode |
| P2-05 | MAS, traceability, selected PLAT decisions |200 lượt test/mode;9 active manifests |
| P3-01 | Independent golden/vector |38 test;20 vector,23 live=20+3 stall,21 requests/mode |
| P3-02 | Synthetic complete networks/C11 |43 test;5 networks/10 jobs/56 tensors mỗi mode |
| P3-03 | Actual SystemC/TLM LT |24 directed test Release và Debug+UBSan, cả normal/-O;5 synthetic networks/mode |
| P3-04 | Real trained MNIST |100 held-out/model, ba backend khớp mọi tensor/logit, normal/-O |
| P4 | Synthesizable RTL + SVA/actual bus simulation |9 directed groups,20 golden+21 requests, normal/-O; Yosys check PASS |

Không cộng các hàng thành số requirement/test độc lập: nhiều subcase và phạm vi
chồng nhau. Các số P1-02/03/04 hiện là **lượt WSL đã chạy lại có metadata**, không
còn chỉ dựa vào log text cũ.

## 3. Baseline debts và manifest đã đóng

Active manifests **9/9**: P1-01…05 và P2-01…04, gồm P1-02 logs và archive.
P2-05 từ chối thiếu bất kỳ manifest nào, fingerprint cả P0 active và P1 text logs.
[Structured P0/P1 audit](reports/technical_cleanup_20261018/p0_p1_regression.json)
lưu optimization, started_utc/finished_utc, skip_count=0 và SHA-256 từng log.
Crosscheck32 shape cũng thực sự chạy `-O` trong lượt optimized.

[Audit cuối](reports/technical_cleanup_20261018/AUDIT.json) xác nhận16 lệnh
freshness read-only (8 verifier×2 mode), **0 hash mismatch,0 skip**. Hash là
bằng chứng toàn vẹn local, không phải chữ ký hay chứng minh phần cứng.

## 4. Thực thi native WSL và thời gian

| Record | started_utc | finished_utc | Bằng chứng |
|---|---|---|---|
{table}

Đây là UTC ghi từ từng runner; Bangkok=UTC+7. P3-02 gọi refresh P3-01/P2-05,
nên khoảng thực thi lồng nhau là chủ ý; không suy ra thời lượng bằng cách trừ
hai dấu finished của hai record khác nhau. `--check` chỉ kiểm tính mới, không
được tính thành một lượt chạy test mới. P3-03 kiểm đệ quy chuỗi mutable mới,
không còn chỉ reuse snapshot WSL cũ.

## 5. Trained quantized MLP/CNN

Huấn luyện NumPy Adam trên60 000 MNIST training examples: MLP8 epochs,
CNN6 epochs, seed/model cố định; calibration chỉ dùng512 ảnh train.
Validation chọn trước100 ảnh test held-out/model,10/class; không dùng để train,
calibrate hay chọn scale. [Artifacts/provenance](p3/04_trained_workloads/README.md)
pin SHA-256 dataset, integer weights/bias/M0/S và float checkpoints.

| Mạng | Đúng/tổng | Accuracy subset | Tensor trung gian/mode |
|---|---:|---:|---:|
| MLP 784→100→10 |{acc['mlp']['correct']}/{acc['mlp']['examples']} |{100*acc['mlp']['accuracy']:.0f}% |{acc['mlp']['intermediate_tensors']} |
| CNN 28 NHWC→Conv3valid8→ReLU→Pool2→FC10 |{acc['cnn']['correct']}/{acc['cnn']['examples']} |{100*acc['cnn']['accuracy']:.0f}% |{acc['cnn']['intermediate_tensors']} |

Mọi tensor/logit/argmax khớp bit-exact giữa golden độc lập, live P2 GEMM+C11
và SystemC GEMM+C11. Normal/-O đều khớp:2 300 tensor/mode,400 GEMM/backend/mode
(800 actual jobs/mode cho hai backend). Accuracy là **subset100 ảnh/mạng**,
không phải toàn bộ10 000 test MNIST, trained production accuracy hay FPGA proof.
Core vẫn raw INT32; per-tensor, bias trước requant, half-away, final logits INT32.

## 6. Platform và driver đã chốt ở mức hợp đồng

[PLAT-01…08](p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md) đã chọn
revision Cheshire/CVA6/AXI, VCU118, map, width/ID, common100 MHz, SRAM logical,
reset/isolation, IRQ/cache contract, quantization và measurement target.

CSR0x03010000; isolation0x03011000; DMA uncached[0x80400000,0x80800000);
AXI addr48/data64/masterID2 fixed0; PLIC0x04000000/source58/hart0-M context0;
CLINT0x02040000. Cache carve-out patch đã dry-run trên source pin; chưa apply
hay boot toàn SoC. FENCE chỉ ordering, không được thay cho clean/invalidate.
[HAL C11](platform/cheshire_v0/npu_hal.h) đã host-test và cross-compile RV64,
object có `fence iorw,iorw`; chưa chạy trên CVA6. Linker/BSP phải giữ vùng DMA
uncached, không alias, single-owner và giữ buffer qua timeout.
Job hợp lệ theo dimension/action cap vẫn phải vừa RAM allowlist của platform;
HAL từ chối span vượt vùng 4 MiB. Ca exact-cap 65 536 kiểm acceptance/đếm,
không giả định cấp đủ RAM để chạy shape đó trên vùng DMA đã chọn.

## 7. P4 RTL và SVA

[RTL P4](p4/README.md) có CSR25,8×8 PE/skew/feeder, A/B/C synchronous scratchpad,
collector32 write, AXI beat DMA và controller có soft-reset drain/FAULT_HOLD.
Actual Verilator chạy **{r['rtl_executions']} executions/mode** trong9 nhóm test:
20 golden vectors,21 requests, bốn thứ tự AW/W, stall/CE/page, reset từng
stage/channel, SLVERR/DECERR, partial C, early/missing RLAST, MMIO races/recovery.
Input A/B không bị ghi; C và full descriptors so với oracle độc lập.

[12 SVA obligation groups](p4/ASSERTION_MAPPING.md) có executable assertions,
gồm hold toàn PE/skew/RAM/counter, AW/W/AR payload và geometry, ownership,
last-B→DONE, W1C/pre-edge, cap/snapshot và isolation authority. Bốn local cover
đều có hit. Yosys process/memory lowering và `check -assert` báo0 problem.
Đây là local simulation/generic synthesis; không phải formal closure của mọi
schedule, physical SRAM timing hoặc place-route/resource sign-off.
Cycle trong trace RTL gồm pipeline/dispatch và khoảng trống WVALID thực của
thiết kế ban đầu; không đồng nhất với lower-bound serialized ledger P1/P2,
không suy ra speedup hay latency CPU/SoC từ các số đó.

## 8. Windows BLOCKED và lịch sử được giữ nguyên

Record Windows WinError4551/BLOCKED_APPLICATION_CONTROL cũ được lưu nguyên byte
trong [before snapshot](reports/technical_cleanup_20261018/before/SNAPSHOT.json):
**{a['historical_snapshot']['file_count']} file đã kiểm hash**. Gồm P0 cũ,
legacy P1 logs/manifests, P2/P3 mutable FAIL và P3-02 DELIVERY_STATUS cũ.
Các snapshot review P3-01 và WSL cũ vẫn giữ nguyên. Không sửa Windows policy.

Bản sao record/log Windows nguyên byte nằm trong
[verification snapshot riêng](reports/verification_snapshots/windows_blocked_20261018T095735Z/CAPTURE.json).

Các package mutable hiện là kết quả WSL PASS; DELIVERY_STATUS hiện liên kết
record mới và chỉ rõ BLOCKED là lịch sử. Không dùng log fail cũ thay gate hiện tại.

## 9. Recovery và giới hạn SoC còn mở

Đã bỏ `report_verified_isolation(True)` khỏi API FSM/adapter active. Python dùng
IsolationPins/isolation_edge đối chiếu owner và hai sample hợp lệ; VP/RTL dùng
supervisor REQUEST→qualified ACK→RECOVER→RECOVER_ACK→RELEASE riêng ABI.
W1C/START/reset/timeout không tạo ACK. Protocol fault cần response-domain reset,
fabric isolation và old-response suppression; đếm0 một mình không đủ.

**Còn mở để sign-off SoC/FPGA:** full Cheshire dependency build/boot CVA6;
thực thi cache/PLIC/IRQ và lifetime DMA; bộ tạo isolation/reset/suppression thật
và proof không late physical write; primitive SRAM mapping; post-route timing,
tài nguyên, bandwidth DDR và latency end-to-end. Pins testbench kiểm thứ tự
local, không chứng minh chính fabric tạo proof. PLAT decision CLOSED không
đồng nghĩa physical acceptance PASS.

## 10. Tái lập và bước tiếp theo

WSL đã có Python3.14.4, GCC15.2, SystemC3.0.2, Verilator5.032, Yosys0.52 và
RV64 cross compiler. Từ project root, chỉ kiểm freshness (không build/test lại):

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

Chạy thêm `python -O` tương ứng để kiểm mode optimized; audit cuối đã thực hiện
đủ16 lệnh. `--run` của từng runner dùng khi source thay đổi, theo thứ tự
P0/P1/P2-04 package logs/manifests → P3-02 (refresh P2-05/P3-01) → P3-03;
trained/P4 có record riêng, phải tái sinh nếu input của chúng đổi.

Bước P4 tiếp theo là full platform wrapper/elaboration và SoC testbench với HAL,
đóng các gate vật lý ở mục9 trước khi gọi là NPU SoC sign-off. Hiện có nền
RTL/golden/trained workload để làm việc đó, cùng audit tái lập cho phần đã chạy.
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
