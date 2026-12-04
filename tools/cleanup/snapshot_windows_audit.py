"""Expose original blocked Windows records in the named verification_snapshots tree."""
from pathlib import Path
import hashlib,json,shutil
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'reports/technical_cleanup_20261018'
BEFORE=BASE/'before';DEST=ROOT/'reports/verification_snapshots/windows_blocked_20261018T095735Z'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if DEST.exists():raise SystemExit('Refusing overwrite of immutable Windows snapshot')
DEST.mkdir(parents=True);files={}
original=json.loads((BEFORE/'SNAPSHOT.json').read_text())['files']
for folder in ['p2/05_soc_integration_verification/reports','p3/01_golden_model_vectors/reports','p3/02_quantized_mlp_cnn/reports']:
 for p in sorted((BEFORE/folder).rglob('*')):
  if not p.is_file():continue
  name=p.relative_to(BEFORE).as_posix();target=DEST/name;target.parent.mkdir(parents=True,exist_ok=True)
  if sha(p)!=original[name]:raise ValueError('Original snapshot drift')
  shutil.copyfile(p,target)
  if sha(target)!=original[name]:raise ValueError('Copy mismatch')
  files[name]=original[name]
capture={'captured_utc':datetime.now(timezone.utc).isoformat(),'original_capture_utc':'2026-10-18T09:57:35.418121+00:00',
 'scope':'Original pre-cleanup Windows mutable FAIL/BLOCKED records and logs; not active native WSL status',
 'original_manifest_sha256':sha(BEFORE/'SNAPSHOT.json'),'files':files,'bytes_verified':True}
(DEST/'CAPTURE.json').write_text(json.dumps(capture,indent=2)+'\n')
(DEST/'README.md').write_text('# Original Windows blocked verification records\n\nOriginal byte-identical P2-05/P3-01/P3-02 reports/logs from the pre-cleanup snapshot. CAPTURE.json records all hashes. These files describe Windows failures and are not current mutable WSL records. No Windows security policy was changed.\n')
report=ROOT/'PROJECT_STATUS_REPORT.md';text=report.read_text()
anchor='The mutable packages are now WSL PASS results;'
text=text.replace(anchor,'A byte-exact copy of the Windows records/logs is still in a [separate verification snapshot](reports/verification_snapshots/windows_blocked_20261018T095735Z/CAPTURE.json), with hashes cross-checked against the before snapshot.\n\n'+anchor)
report.write_text(text)
audit=json.loads((ROOT/'PROJECT_STATUS_AUDIT.json').read_text())
audit['windows_blocked_snapshot']={'path':str(DEST.relative_to(ROOT)),'files':len(files),'capture_sha256':sha(DEST/'CAPTURE.json'),'bytes_verified':True}
audit['project_report_sha256']=sha(report)
for p in [ROOT/'PROJECT_STATUS_AUDIT.json',BASE/'AUDIT.json']:p.write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
print(f'Preserved Windows blocked audit under verification_snapshots: {len(files)} exact files; active evidence unchanged')
