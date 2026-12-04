"""Remove obsolete active gap statements; retain system-level acceptance boundaries."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2]
path=ROOT/'p2/05_soc_integration_verification/traceability.json';d=json.loads(path.read_text())
gaps={
'P0-SYS-001':'CSR allocation is selected at 0x03010000 and local RTL/VP decode is tested; actual CVA6/Cheshire bus access remains unverified.',
'P0-SYS-002':'RTL snapshot and 21 request/range checkpoints are tested; full Cheshire bridge ordering and physical protection remain unverified.',
'P0-CMP-001':'Independent Python, SystemC and actual RTL packed-output replay pass; physical SoC output comparison remains open.',
'P0-CMP-002':'RTL tail masks/collector pass all 20 golden vectors; primitive SRAM and SoC output validation remain open.',
'P0-CMP-003':'RTL START errors/range/action cap pass request replay; full interconnect protection and physical recovery remain open.',
'P0-MEM-001':'Actual local RTL beat-written memory and fixed ID0 are tested; physical Cheshire interconnect/DDR integration remains open.',
'P0-CTRL-001':'Local RTL pre-edge/W1C/START races and IRQ mask are tested; real PLIC/handler and physical reset remain open.',
'P0-SW-001':'C11 npu_hal submit/poll/IRQ/reset/recover is host-tested and RV64 cross-compiled; actual CVA6 runtime execution remains open.',
'P0-AI-001':'Trained MLP whole-graph tensors/logits match golden, Python-live+C11 and SystemC+C11 on 100 held-out MNIST examples; CVA6/SoC inference remains open.',
'P0-AI-002':'Trained CNN im2col/requant/ReLU/pool/FC tensors match all three host backends on 100 held-out examples; CVA6/SoC inference remains open.',
'P0-VER-001':'P0 is V0-aligned; independent golden/SystemC/RTL vector replay exists. Physical platform integration and broader coverage remain open.',
'P0-PORT-001':'Vendor-neutral synthesizable RTL and Yosys process/memory/check pass; FPGA primitive mapping/timing and full SoC elaboration remain open.',
'P205-STAGE-001':'Actual RTL offered/owned stages, backpressure/reset and ownership assertions are tested; full interconnect fault schedules remain open.',
'P205-CE-001':'RTL PE/skew/SRAM response/counter CE holds are asserted and tested; mapped memory/clock implementation remains open.',
'P205-READ-001':'RTL read errors drain current burst, suppress compute/store and preserve buffer validity policy; physical target/fabric behavior remains open.',
'P205-RESET-001':'Local RTL retained offers and per-channel/stage reset stalls pass; authentic physical response-domain reset/isolation and unbounded target recovery remain open.',
'P205-HOLD-001':'Boolean proof API removed; explicit qualified fabric/reset/suppression handshake is tested in Python/VP/RTL. A real hardware proof producer and no-late-write system evidence remain open.',
'P205-ABI-001':'ABI1.0/25-register RTL decode/reset/W1C and generated header are tested; no undeclared core CSR extension. Separate supervisor window has its own protocol; full SoC mapping remains open.'}
for row in d['requirements']:
 if row['id'] in gaps:row['gap']=gaps[row['id']]
d['status_policy']='The statuses/test selectors describe the P2 Python suite registry only. OPEN means no registered P2 suite, not absence of later host/RTL evidence. Supplemental evidence is listed separately; full-system requirements stay open until physical gates pass.'
d['supplemental_evidence']={'P0_alignment':'p0/reference/reports/verification.json',
 'trained_networks':'p3/04_trained_workloads/reports/verification.json','SystemC':'p3/03_systemc_tlm_vp/reports/verification.json',
 'RTL':'p4/reports/verification.json','HAL_and_platform':'platform/cheshire_v0/reports/verification.json'}
path.write_text(json.dumps(d,indent=2)+'\n')
path=ROOT/'p2/05_soc_integration_verification/verify_handoff.py';s=path.read_text()
s=s.replace('14 original P0 IDs plus local P205 obligations. PYTHON_PARTIAL is limited behavioral evidence; ',
 '14 original P0 IDs plus local P205 obligations. Statuses/test selectors refer to the P2 Python registry; ')
s=s.replace('OPEN has no direct functional proof. All system/RTL/SoC closure remains pending.',
 'OPEN has no registered P2 suite. Later SystemC/trained/RTL/HAL evidence is in traceability.json supplemental_evidence and the project audit; full SoC/physical closure remains pending.')
path.write_text(s)
path=ROOT/'p2/05_soc_integration_verification/README.md';s=path.read_text()
old=s[s.index('Sources for P1/P2-01…04 and manifests'):]
path.write_text(s.replace(old,'Active P0 is now V0-aligned. All nine P1/P2 package manifests and structured P1 reruns are checked. Current mutable evidence is native WSL; original package bytes remain in the root cleanup snapshot. P3 SystemC/trained and P4 RTL are supplemental execution records, distinct from these six P2 Python suites. Physical SoC sign-off stays open.\n'))
path=ROOT/'p2/05_soc_integration_verification/P2_05_HANDOFF_REPORT.md'
path.write_text('''# P2-05 — Current MAS/verification handoff

Current native WSL record: [regression.json](reports/regression.json). It includes
UTC start/finish, mode/test IDs/zero skips, source fingerprints and log hashes.
Six suites execute200 tests/mode: P1-05=15, P2-01=28, P2-02=38, P2-03=63,
P2-04=51 (42+9 INT), P2-04/P1-03 crosscheck=5. They overlap in scope.

Active manifests are9/9: P1-01…05/P2-01…04. Fingerprints include active P0,
P1-02 test logs and all package source/spec/log metadata. Missing manifests,
skip, source/log mismatch or generator mismatch fail the verifier.

MAS retains raw INT32/core ABI1.0. P0 model/config is now aligned. The22-row
matrix retains14 P0 IDs and8 P2 obligations; P2 test-selector statuses are not
full-system acceptance. Supplemental SystemC/trained/RTL/HAL evidence is linked
in traceability.json and the root project audit. PLAT-01…08 now select a pinned
Cheshire/CVA6 contract in [the decision register](INTEGRATION_DECISIONS.md).

Original Windows blocked records and older text reports are byte-preserved in
reports/technical_cleanup_20261018/before/ at project root. Mutable records now
describe WSL execution; they do not claim Windows policy changed.

Full Cheshire build/boot, real cache/PLIC execution, physical isolation/reset
proof, primitive SRAM and FPGA timing/resources remain separate OPEN gates.
No full P2/SoC sign-off is inferred from Python/SystemC or local RTL synthesis.
''')
path=ROOT/'p3/02_quantized_mlp_cnn/P3_02_IMPLEMENTATION_REPORT.md';s=path.read_text()
if not s.startswith('> Historical'):
 path.write_text('> Historical initial Windows delivery report below. Current native WSL PASS is authoritative in reports/verification.json and reports/DELIVERY_STATUS.json; original blocked bytes are retained in the root technical-cleanup before snapshot. References to mutable FAIL/normal logs below describe the earlier Windows run, not current execution.\n\n'+s)
path=ROOT/'p3/03_systemc_tlm_vp/P3_03_IMPLEMENTATION_REPORT.md';s=path.read_text()
s=s.replace('**24 Debug+UBSan**','**24 Debug+UBSan per normal/-O**')
start=s.index('Entry baseline reuse');end=s.index('\n\n',start)
s=s[:start]+'Entry baseline recursively checks current mutable native WSL P3-02/P3-01/P2-05 PASS. Historical frozen WSL and Windows blocked records remain unchanged in snapshots; they are no longer the sole current baseline binding.'+s[end:]
s=s.replace('FAULT_HOLD is not released in R0.','FAULT_HOLD is only released through supervisor MMIO and two qualified fabric/reset/suppression samples; the stimulus pins do not prove the physical fabric.')
s=s.replace('firmware BSP, trained accuracy or FPGA.','real running firmware BSP or FPGA. Trained MNIST host parity/accuracy is verified separately in P3-04.')
path.write_text(s)
print('Obsolete gap statements replaced; 22-row P2 selector scope preserved')
