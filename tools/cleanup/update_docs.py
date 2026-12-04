"""Update current navigation; preserve historical documents in the before snapshot."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def replace(name,old,new):
 p=ROOT/name;s=p.read_text(encoding='utf-8-sig')
 if old not in s:raise ValueError('Missing expected prose '+name)
 p.write_text(s.replace(old,new),encoding='utf-8')
def append(name,text):
 p=ROOT/name;s=p.read_text(encoding='utf-8-sig')
 if '## Technical cleanup — 2026-10-18' not in s:p.write_text(s+'\n\n## Technical cleanup — 2026-10-18\n\n'+text+'\n',encoding='utf-8')
replace('p3/02_quantized_mlp_cnn/README.md',
 '**Current handoff: BLOCKED_APPLICATION_CONTROL**, following the user\'s choice to deliver the code and report the blocker. Windows blocks the P2-01 baseline executable and the DLL when collecting the P3-02 normal log with `WinError 4551`. Errors are not ignored and incomplete suites are not assigned PASS. See the [delivery status](reports/DELIVERY_STATUS.json) and [report](P3_02_IMPLEMENTATION_REPORT.md). The final verification record is FAIL; the expected numbers below are the conditions for closing the gate, not results achieved in the final log collection.',
 'The current evidence was regenerated natively on WSL/Linux: see the [verification record](reports/verification.json) and [delivery status](reports/DELIVERY_STATUS.json). The Windows WinError4551 is history preserved in `reports/technical_cleanup_20261018/before/` at the root. The Windows policy was not changed. The synthetic source/profile is unchanged; the trained workloads are checked separately in [P3-04](../04_trained_workloads/README.md).')
replace('p2/04_controller_fsm_reset/README.md','Physical AXI reset/isolation and RTL sign-off remain open; P2-05 is not started.',
 'P2-05 MAS and P3 VP now exist; initial RTL is in P4. Physical reset/isolation and SoC sign-off remain open. The active FSM uses IsolationPins/isolation_edge with two qualified samples; the old boolean recovery API is removed.')
append('p2/04_controller_fsm_reset/P2_04_CONTROLLER_FSM_RESET_MAS_V0.md',
 'Recovery uses typed `IsolationPins` samples via `isolation_edge`, matched to the current owner. Two consecutive identical qualified samples require isolate_req, fabric_isolated, old_responses_blocked and domain_reset_done for FAULT_HOLD. Interrupted/incorrect/zero-count-only evidence cannot release. Physical implementation uses a separate supervisor register/signal protocol in `platform/cheshire_v0/ISOLATION_PROTOCOL.md` (project root). This supersedes the earlier simulated report_verified_isolation boolean; core ABI1.0 remains unchanged.')
append('p2/04_controller_fsm_reset/LIVE_INTEGRATION_REPORT.md',
 'The active recovery API is now IsolationPins/isolation_edge, not report_verified_isolation(True). INT-08 additionally rejects wrong owner, absent isolation/request/suppression, zero-count without reset acknowledgement and interrupted qualification. Fresh WSL structured 9 INT/51 discovery/5 crosscheck records replace mutable logs; original report/log bytes are preserved in the cleanup before snapshot. Physical proof producer is still a SoC gate.')
for name in ['02_pe_array_dataflow','03_scratchpad_dma','04_control_csr_integration']:
 append('p1/'+name+'/README.md',
 'Native WSL normal/-O reruns now have structured results in reports/verification.json (optimization, UTC start/finish, zero skips, exact test IDs and SHA-256 log hashes). Legacy text logs were regenerated from actual execution; original bytes remain in the root cleanup snapshot. SHA256SUMS.txt covers all active package files including logs and archives. Run python tools/cleanup/run_p1.py --check from the project root for the 9/9 manifest audit.')
append('p1/01_system_architecture/README.md','An active SHA256SUMS.txt now covers this package. All nine P1-01…05/P2-01…04 active package manifests are required by the P2-05 verifier. This adds integrity evidence, not implementation proof.')
append('p0/README.md','The active reference/config/tests are migrated to V0 raw INT32, K4096, K_TILE64 and action cap65536; bias/requant/ReLU are CPU-only. See reference/README.md and its structured verification record. Earlier fused P0-R1 requirements and result logs are historical scope; pre-cleanup bytes are preserved in reports/technical_cleanup_20261018/before/ at root.')
p=ROOT/'p0/requirements/P0_NPU_SOC_REQUIREMENTS.md';s=p.read_text(encoding='utf-8-sig')
if not s.startswith('> Historical'):p.write_text('> Historical P0-R1 requirements: fused/V1 scope below is superseded for active V0 by NPU_SoC_P0_V0_BASELINE.md. Active p0/reference is now raw INT32/K4096, not this historical fused contract.\n\n'+s,encoding='utf-8')
append('p2/05_soc_integration_verification/P2_05_HANDOFF_REPORT.md',
 'Current cleanup requires 9/9 active manifests, including P1-01/P1-02 and P1-02 text logs in fingerprints. P0 is V0-aligned. PLAT-01…08 are selected concrete contracts in INTEGRATION_DECISIONS.md; full SoC acceptance remains separate. Current mutable records are native WSL, and the before snapshot preserves original Windows blocked bytes. The original 22-row traceability matrix describes P2-era Python evidence; newer SystemC/trained/RTL evidence is linked by the root project audit and P3/P4 records, not retroactively counted as P2 Python tests.')
append('p2/05_soc_integration_verification/VERIFICATION_PLAN.md',
 'The 12 planned SVA obligation groups now have executable checks in p4/assertions and local RTL modules, plus actual Verilator golden/CSR replay and generic synthesis. See p4/ASSERTION_MAPPING.md at root for implemented safety checks and remaining physical/formal boundaries. PLAT decisions now select an explicit hardware isolation handshake; arbitrary permanently stalled fabric, real cache/PLIC visibility and board timing still require SoC/FPGA gates.')
append('p2/README.md','Current selected Cheshire/CVA6 platform contract and C11/RV64 HAL are in platform/cheshire_v0 at project root. Nine active package manifests, P0 alignment, structured P1 records and refreshed native WSL chain are audited by tools/cleanup. P4 contains the initial actual RTL; physical SoC gates remain separate.')
replace('p3/03_systemc_tlm_vp/README.md','runs 24 tests in Release normal/-O and Debug normal;',
 'runs 24 tests in Release normal/-O and Debug+UBSan normal/-O;')
append('p3/03_systemc_tlm_vp/P3_03_IMPLEMENTATION_REPORT.md','Current verifier binds the refreshed active native WSL chain; Release and Debug+UBSan both run normal/-O. A separate supervisor MMIO/signal protocol replaces a recovery boolean, with two-edge qualification and hardware authority assumptions. Trained MNIST parity/accuracy is a separate P3-04 record; actual beat-level RTL evidence is a separate P4 record.')
print('Current navigation/spec addenda updated; original bytes preserved in before snapshot')
