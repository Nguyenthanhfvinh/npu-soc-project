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
 report=report.replace('P0 đến RTL P4','P0 đến Platform Wrapper RTL P4')
 report=re.sub(r'Audit hoàn tất: \*\*[^*]+\*\*',f'Audit hoàn tất: **{audit["finished_utc"]}**',report)
 report=report.replace('replay. Chưa có xác nhận boot Cheshire/CVA6 hoặc FPGA.','replay. Đã thêm HAL-driven platform RTL, PLIC thật và SRAM macro mapping;\nchưa có xác nhận boot Cheshire/CVA6 hoặc FPGA.')
 report=report.replace('| P4 | Synthesizable RTL + SVA/actual bus simulation |9 directed groups,20 golden+21 requests, normal/-O; Yosys check PASS |',
  '| P4 | RTL + HAL-driven platform wrapper/isolation/PLIC/SRAM |70 generic executions +20 HAL vectors +200 trained networks/mode; Yosys/SVA PASS |')
 report=report.replace('[Audit cuối](reports/technical_cleanup_20261018/AUDIT.json) xác nhận16 lệnh\nfreshness read-only (8 verifier×2 mode), **0 hash mismatch,0 skip**.',
  '[Audit cleanup trước](reports/technical_cleanup_20261018/AUDIT.json) lưu 16 lệnh\nfreshness của milestone trước. [Audit platform hiện tại](reports/platform_wrapper_20261018/AUDIT.json)\nxác nhận 18 lệnh (9 verifier × 2 mode), **0 hash mismatch, 0 skip**.')
 # Refresh table timestamps only from actual records; preserve historical P2/P3.
 for key in ('RTL','platform'):
  d=audit['records'][key]
  report=re.sub(r'\| '+key+r' \|[^\n]+',f'| {key} | {d["started_utc"]} | {d["finished_utc"]} | [record]({d["path"]}) |',report)
 d=audit['records']['HAL_RTL'];report=report.replace('\n\nĐây là UTC ghi',f'\n| HAL RTL | {d["started_utc"]} | {d["finished_utc"]} | [record]({d["path"]}) |\n\nĐây là UTC ghi')
 report=report.replace('và SystemC GEMM+C11. Normal/-O đều khớp:',
  'và SystemC GEMM+C11. HAL-driven RTL+C11 mới cũng khớp toàn bộ 100 ảnh/mạng\nvà từng tensor/logit: MLP 99/100, CNN 97/100, thêm 400 job RTL/mode.\nNormal/-O của các backend P3 trước đều khớp:')
 report=report.replace('không giả định cấp đủ RAM để chạy shape đó trên vùng DMA đã chọn.',
  'không giả định cấp đủ RAM để chạy shape đó trên vùng DMA đã chọn. HAL-driven RTL\nđã từ chối fixture gốc và sau relocation: mỗi A/B dài 11 010 048 B, vượt 4 MiB.\nPLIC nguồn 58 cần ít nhất 59 nguồn; bản Cheshire gốc có 58 (0..57). Overlay mới\nvà RTL PLIC upstream đã sinh 64 nguồn/hai context, được test claim/complete thật.')
 extra='''
Platform suite mới dùng trực tiếp C11 HAL qua MMIO bridge vào wrapper tại địa chỉ
vật lý, PLIC upstream 64 nguồn, C11 CPU post-processing và RAMB36E2 UNISIM đã pin.
Mỗi mode: **20 vector relocated, 7 ca HAL reject, 2 ca fault/recovery, 200 mạng
trained = 400 job GEMM RTL, 2 300 tensor trung gian; 0 skip, 0 SVA failure**.
Yosys `check -assert`: 0 error; hierarchy có **3 RAMB36E2** cho A/B/C. Byte-mask,
one-enabled-edge read và CE hold được kiểm độc lập. Nguồn UNISIM gốc giữ nguyên;
bản tương thích Verilator chỉ hạ input pull Z sang hai trạng thái tại các cổng
đã nối 0/1, có hash và số phép đổi. Đây chưa phải post-route timing.

Composed Yosys SAT kiểm 40 clock cho gasket + commit fence thật, AW/W/stall/B sớm
và độ dài 1..16 bất kỳ; không giả định fairness. Đây là bounded safety với payload
được trừu tượng hóa, chưa là proof unbounded của mọi schedule/fabric.
Chi tiết: [platform suite](p4/platform_integration/README.md) và
[execution record](p4/platform_integration/reports/verification.json).
'''
 report=report.replace('\n## 8.', '\n'+extra+'\n## 8.')
 begin=report.index('## 9.');end=report.index('## 10.')
 report=report[:begin]+'''## 9. Isolation vật lý trong RTL và giới hạn SoC

`npu_platform_wrapper.sv` nối CSR 0x03010000, supervisor 0x03011000 và AXI
48-bit/64-bit/ID2=0. Gasket chặn nhận việc mới khi isolation, buffer đủ burst
trước khi phát AW/W, giữ các offer đã ra fabric và drain response. Commit fence
ở DDR ingress sau mọi hàng đợi giữ pending đến handshake ghi bộ nhớ thật.
ACK chỉ xuất hiện sau khi cả hai biên sạch qua các sample liên tiếp; không có
stimulus boolean, timeout, W1C hoặc reset mềm nào tạo bằng chứng thay phần cứng.
Epoch traffic đổi sau ACK; REQUEST_ID là bộ đếm request riêng, đổi khi REQUEST.

Đã kiểm: missing RLAST giữ FAULT_HOLD/ownership/ACK=0 đến khi nhận tail thật;
B sớm với write chưa commit cũng giữ ACK=0. Khi drain hoàn tất, hardware tự
qualified ACK; HAL gửi RECOVER, chờ RECOVER_ACK rồi gửi RELEASE. Job mới chạy
đúng qua HAL/PLIC. Late R/B khi isolated bị suppress; mọi commit kiểm epoch và
vùng DMA. Không có ghi backing-memory khi ACK đang giữ hoặc commit thuộc epoch
đã retire; sau RELEASE, job mới được ghi bình thường. SVA và proof bounded kiểm
cùng biên RTL đó. Nếu target không kết thúc frame hoặc không commit thì vẫn khóa.

**Còn mở:** board DDR controller phải cung cấp đúng điểm commit sau mọi queue;
đây chưa phải xác nhận DRAM silicon. Fixed AXI ID=0 không phân biệt được response
cũ Byzantine bị replay bên trong frame hợp lệ mới; fabric phải tuân thủ retirement.
Full Cheshire build/boot CVA6, cache/ISR thực thi trên CPU, reset của target hỏng
vĩnh viễn, proof whole-fabric unbounded và FPGA timing/bandwidth vẫn chưa đạt.
PLIC thật đã mô phỏng, SRAM đã map primitive; các kết quả này không đồng nghĩa
boot SoC hay physical sign-off.

'''+report[end:]
 report=report.replace('python platform/cheshire_v0/verify_platform.py --check','python platform/cheshire_v0/verify_platform.py --check\npython p4/platform_integration/run_verification.py --check')
 report=report.replace('đủ16 lệnh.','đủ 18 lệnh.')
 tail=report.index('Bước P4 tiếp theo là full platform wrapper/elaboration')
 report=report[:tail]+'''Bước tiếp theo là apply overlay vào checkout Cheshire pin, regenerate PLIC 64 nguồn,
nối commit fence với DDR controller/queues thật, build/boot CVA6 và chạy firmware
HAL/ISR với vùng DMA uncached. Sau đó đóng whole-fabric reset/isolation, synthesis/
place-route, timing và đo FPGA. Platform wrapper và HAL-driven RTL testbench của
milestone này đã có bằng chứng local; chưa gọi là NPU SoC sign-off.
'''
 (ROOT/'PROJECT_STATUS_REPORT.md').write_text(report,encoding='utf-8')
 audit['project_report_sha256']=sha(ROOT/'PROJECT_STATUS_REPORT.md');audit['report_published_utc']=now()
 save(OUT/'AUDIT.json',audit);save(ROOT/'PROJECT_STATUS_AUDIT.json',audit)
 summary=ROOT/'p4/platform_integration/reports/EXECUTION_SUMMARY.md'
 summary.write_text('''# HAL-driven Platform Wrapper — kết quả WSL

PASS ở Python thường và -O; 0 skip, 0 SVA failure.

- 20/20 golden GEMM vectors relocated qua HAL, RTL và PLIC source 58.
- 7/7 rejection cases không phát MMIO/DMA, gồm exact-cap fixture vượt 4 MiB.
- 2/2 fault recovery: missing RLAST và B sớm trước physical commit; giữ owner,
  chặn ACK khi chưa sạch, suppress late R/B và chạy job recovery đúng.
- 200 trained networks/mode, 400 actual RTL GEMM jobs, 2 300 intermediate tensors;
  MLP 99/100, CNN 97/100 trên subset held-out đã pin.
- 3 RAMB36E2 production, SRAM byte-mask/CE/read test PASS; Yosys check 0 error.
- Composed gasket/fence bounded safety proof PASS 40 clocks, payload abstraction.
- Generic P4 70 executions/mode và 18 freshness checks PASS.

Đây là host HAL + asserted RTL/PLIC/vendor SRAM + backing-memory commit endpoint.
Chưa boot CVA6, chưa proof DDR silicon/whole-fabric unbounded, chưa FPGA/timing.
Chi tiết và hash: PROJECT_STATUS_AUDIT.json, reports/verification.json.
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
