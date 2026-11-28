"""Read-only freshness check for completed CDC/reset inspections and RTL lint.

Passing verifies evidence integrity only. Warnings, CDC/RDC and board/PDK
qualification retain the scope recorded by each producer.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent


def need(condition,message):
    if not condition:raise ValueError(message)


def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def identity(path):
    value=path.stat()
    return value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns


def main():
    inspections=[ROOT/'fpga/vcu118/reports'/f'{name}_execution.json'
                 for name in ('cdc_postphys_20261030','reset_cone_postphys_20261030','cdc_verified_20261102')]
    lint=[OUT/name for name in ('RTL_LINT_EXECUTION.json','RTL_MAPPED_LINT_EXECUTION.json')]
    bindings={};rows=[]
    def bind(path,digest):
        need(path not in bindings or bindings[path]==digest,'Conflicting source bindings: '+str(path))
        bindings[path]=digest
    for path in inspections+lint:
        before=sha(path);row=json.loads(path.read_text())
        expected='PASS_INSPECTION_NOT_CDC_SIGNOFF' if path in inspections else 'LINT_COMPLETED_WITH_WARNINGS'
        need(row['status']==expected and row['returncode']==0 and row['inputs_unchanged'] is True,
             'Incomplete auxiliary producer: '+str(path))
        need(row['physical_signoff'] is False,'Unsupported auxiliary scope')
        need(row['inputs'],'Missing auxiliary source bindings')
        for name,digest in row['inputs'].items():bind(ROOT/name,digest)
        for name,digest in row.get('outputs',{}).items():bind(ROOT/name,digest)
        bind(ROOT/row['log'],row['log_sha256']);bind(path,before)
        if path in lint:
            warnings=Counter(re.findall(r'%Warning-([A-Z0-9_]+)',(ROOT/row['log']).read_text()))
            need(dict(warnings)==row['warning_counts'],'Lint warning inventory changed')
        else:
            suffixes=('_structure.txt',) if path.name.startswith('reset_cone') else (
                '_details.txt','_check_timing.txt','_soc_to_sys.txt','_exceptions.txt')
            for suffix in suffixes:
                need(any(name.endswith(suffix) for name in row['outputs']),'Missing inspection report '+suffix)
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),status=row['status']))
    snapshots={p:identity(p) for p in bindings}
    for path,expected in bindings.items():
        need(sha(path)==expected and identity(path)==snapshots[path],'Auxiliary evidence stale: '+str(path))
    need(all(identity(p)==v for p,v in snapshots.items()),'Auxiliary file changed during verification')
    print(json.dumps(dict(status='PASS_AUXILIARY_EVIDENCE_INTEGRITY_ONLY',records=rows,
                          checked_files=len(bindings),physical_signoff=False),indent=2))


if __name__=='__main__':main()
