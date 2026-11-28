"""Validate the delivered app, cached RTL runs and actual GUI/WSL execution."""
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

from model import HERE, ROOT
from rtl_backend import validate_result


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    paths=[*HERE.glob('*.py'),HERE/'firmware.c',HERE/'run.cmd',HERE/'README.md',ROOT.parent/'MO_APP_MNIST.cmd']
    before={str(p.relative_to(ROOT.parent)):sha(p) for p in sorted(paths)}
    log=HERE/'TEST_RESULTS.log'
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run([sys.executable,HERE/'test_app.py'],stdout=stream,stderr=subprocess.STDOUT,
                              cwd=HERE,env=dict(os.environ,PYTHONIOENCODING='utf-8'),timeout=120)
    if result.returncode:
        raise ValueError(log.read_text(encoding='utf-8'))
    interactive=json.loads((HERE/'INTERACTIVE_VALIDATION.json').read_text())
    if interactive['status']!='PASS' or interactive['errors']:
        raise ValueError('Interactive end-to-end validation missing')
    runs=[]
    for path in [HERE/'runs/validation_mlp/result.json',HERE/'runs/validation_cnn/result.json',HERE/interactive['measured']/'result.json']:
        record=validate_result(path)
        runs.append(dict(file=str(path.relative_to(HERE)),sha256=sha(path),model=record['model'],speedup=record['speedup']))
    if before!={str(p.relative_to(ROOT.parent)):sha(p) for p in sorted(paths)}:
        raise ValueError('App source changed during verification')
    count=re.search(r'Ran (\d+) tests?',log.read_text(encoding='utf-8'))
    if count is None:raise ValueError('Missing unittest execution count')
    count=int(count[1])
    audit_path=HERE/(HERE/'LATEST_AUDIT.txt').read_text().strip()/'AUDIT.json'
    audit=json.loads(audit_path.read_text())
    if audit['status']!='PASS_INDEPENDENT_RTL_AUDIT':raise ValueError('Independent RTL audit missing')
    record=dict(status='PASS_LOCAL_MNIST_APP',validated_utc=datetime.now(timezone.utc).isoformat(),
                test_count=count,test_returncode=result.returncode,test_log_sha256=sha(log),sources_sha256=before,
                interactive_sha256=sha(HERE/'INTERACTIVE_VALIDATION.json'),measured_runs=runs,
                independent_audit_sha256=sha(audit_path),
                scope='Windows desktop app and actual baseline CVA6/NPU RTL network inference; not FPGA board execution')
    (HERE/'APP_VALIDATION.json').write_text(json.dumps(record,indent=2)+'\n')
    print(f'PASS: {count} tests, three full-network CPU/NPU comparisons, GUI/WSL integration, cancellation and independent RTL audit.')


if __name__=='__main__':
    main()
