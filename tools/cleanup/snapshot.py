"""Preserve existing P0-P3 package bytes before authorized cleanup mutations."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/'reports/technical_cleanup_20261018/before'

def main():
    if DEST.exists():
        raise SystemExit('Snapshot already exists; refusing overwrite')
    DEST.mkdir(parents=True)
    for top in ('p0','p1','p2','p3'):
        shutil.copytree(ROOT/top,DEST/top,ignore=shutil.ignore_patterns('__pycache__','.venv','build','.build','*.pyc','*.pyo'))
    for name in ('README.md','PROJECT_STATUS_REPORT.md','PROJECT_STATUS_AUDIT.json'):
        if (ROOT/name).exists():shutil.copy2(ROOT/name,DEST/name)
    rows={p.relative_to(DEST).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(DEST.rglob('*')) if p.is_file()}
    (DEST/'SNAPSHOT.json').write_text(json.dumps({'captured_utc':datetime.now(timezone.utc).isoformat(),
       'scope':'Byte-preserved active/archive P0-P3, including Windows blocked and old manifest/evidence state',
       'files':rows},indent=2)+'\n',encoding='utf-8')
    for name,sha in rows.items():
        if hashlib.sha256((DEST/name).read_bytes()).hexdigest()!=sha:raise ValueError(name)
    print('Preserved and hash-verified',len(rows),'files at',DEST)

if __name__=='__main__':main()
