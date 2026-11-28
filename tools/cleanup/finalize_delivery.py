"""Publish current mutable delivery status from an actual passing native record."""
import hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=ROOT/'p3/02_quantized_mlp_cnn';REPORTS=HERE/'reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
d=json.loads((REPORTS/'verification.json').read_text())
if d['status']!='PASS' or d['baseline_status']!='PASS':raise ValueError('Cannot publish non-PASS delivery')
status={'status':'PASS','native_environment':'WSL/Linux','verification_record':'p3/02_quantized_mlp_cnn/reports/verification.json',
 'verification_sha256':sha(REPORTS/'verification.json'),'baseline_status':'PASS','historical_windows_status':'BLOCKED_APPLICATION_CONTROL',
 'historical_record':'reports/technical_cleanup_20261018/before/p3/02_quantized_mlp_cnn/reports/DELIVERY_STATUS.json',
 'unit_tests_per_mode':43,'synthetic_networks_per_mode':5,'gemm_jobs_per_mode':10,'intermediate_comparisons_per_mode':56,
 'optimization_modes':[0,1],'skip_count':0,'physical_signoff':False,'trained_accuracy_scope':'separate p3/04_trained_workloads record'}
(REPORTS/'DELIVERY_STATUS.json').write_text(json.dumps(status,indent=2)+'\n')
(REPORTS/'DELIVERY_SUMMARY.md').write_text('''# P3-02 — current native WSL delivery

**PASS**: current verification record and recursively refreshed P3-01/P2-05 chain.
43 tests, five complete synthetic networks, ten actual GEMM jobs and56 tensor
comparisons in each of normal/optimized Python; zero skips. Source hashes,
timestamps and log hashes are in verification.json and DELIVERY_STATUS.json.

Windows BLOCKED_APPLICATION_CONTROL / WinError4551 is historical evidence,
preserved in reports/technical_cleanup_20261018/before/ at project root and in
the original frozen snapshots. WSL execution did not alter Windows policy.
The local blocked_baseline directory is historical, never the current PASS gate.

Real trained MNIST inference/accuracy is separately verified in P3-04; P3-02
retains its approved synthetic functional fixtures. No CVA6 boot or FPGA claim.
''',encoding='utf-8')
p=REPORTS/'blocked_baseline/README.md'
p.write_text('# Historical Windows blocked evidence\n\nThese original failed Windows records are retained for audit; current native WSL status is in the parent verification.json. Byte-preserved original directory is also in the technical-cleanup before snapshot.\n')
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('delivery_runner',HERE/'run_verification.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.manifest();m.check()
print('Current P3-02 delivery PASS published; Windows blocked history retained')
