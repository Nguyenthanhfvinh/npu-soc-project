"""Inventory obsolete build files, preserving source-bound current evidence.

This script only writes a reviewable plan. Deletion uses the native PowerShell
executor after containment, identity and protected-file checks.
"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import os
import re
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'toolchain', '__pycache__', '.git', '.Xil', 'exports', 'prior_reference',
        'prior_publication', 'asic_before_rebuild', 'r1_baseline_20261115',
        'eqy_attempts', 'equivalence_attempts', 'pvt_attempts'}
HISTORICAL_EXPERIMENT_RECORDS = {'PARALLEL_CSR_EQY_20261101.json', 'SLOW_MAPPING_20261101.json'}
OLD_DIRS = [
    'asic/build/equivalence_eqy/eqy_complete_cuts_20261101',
    'asic/build/equivalence_eqy/eqy_complete_cuts_20261101_frontend',
    'asic/build/parallel_csr_eqy_20261101',
    'asic/build/parallel_csr_20261101',
    'asic/build/slow_mapping_20261101',
    'asic/build/equivalence',
]
HASH = re.compile(r'^[0-9a-fA-F]{64}$')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024*1024), b''):
            h.update(data)
    return h.hexdigest()


def main():
    protected = set()
    bindings = {}
    records = []
    root_text = ROOT.as_posix()
    linux_root = '/mnt/'+root_text[0].lower()+root_text[2:]
    top_names = {p.name.lower() for p in ROOT.iterdir()}

    @lru_cache(maxsize=100000)
    def normalize(value):
        if not isinstance(value, str) or len(value) > 2048 or '\n' in value:
            return None
        value = value.replace('\\', '/').strip()
        if value.startswith(linux_root+'/'):
            value = value[len(linux_root)+1:]
        elif value.lower().startswith(root_text.lower()+'/'):
            value = value[len(root_text)+1:]
        if value.startswith('/') or ':' in value or not value:
            return None
        if value.split('/', 1)[0].lower() not in top_names:
            return None
        path = ROOT/value
        try:
            if not path.resolve().is_relative_to(ROOT) or not path.is_file():
                return None
        except OSError:
            return None
        return path.relative_to(ROOT).as_posix()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                name = normalize(key)
                if name:
                    protected.add(name)
                    if isinstance(item, str) and HASH.fullmatch(item):
                        bindings.setdefault(name, set()).add(item.lower())
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            name = normalize(value)
            if name:
                protected.add(name)
            # Command strings may embed an absolute native checkpoint path.
            for token in re.findall(r'(?:'+re.escape(linux_root)+r'/|asic/build/|fpga/vcu118/build/)[^\s\]\[\"\';,}]+', value):
                name = normalize(token)
                if name:
                    protected.add(name)

    # Read current records, not historical snapshots or giant Yosys netlists.
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP and d != 'build' and
                   not d.startswith(('archive', 'before_'))]
        for filename in files:
            path = Path(directory)/filename
            if filename.endswith('.json') and path.stat().st_size < 16*1024**2:
                if filename.startswith(('CLEANUP_', 'PROJECT_CLEANUP_')):
                    continue
                if filename in HISTORICAL_EXPERIMENT_RECORDS:
                    continue
                try:
                    data = json.loads(path.read_text(encoding='utf-8-sig'))
                except (ValueError, OSError):
                    continue
                # Failed ASIC attempts retain their report/log, not large workspaces.
                status = data.get('status', '') if isinstance(data, dict) else ''
                if path.is_relative_to(ROOT/'asic/reports') and status in ('FAIL', 'UNPROVEN', 'STALE', 'DRC_VIOLATIONS'):
                    continue
                records.append(path.relative_to(ROOT).as_posix())
                walk(data)
            elif filename == 'SHA256SUMS.txt':
                for line in path.read_text(encoding='utf-8').splitlines():
                    if '  ' not in line:
                        continue
                    expected, name = line.split('  ', 1)
                    target = path.parent/name
                    if target.is_file() and target.resolve().is_relative_to(ROOT):
                        protected.add(target.relative_to(ROOT).as_posix())
    # App's local build manifest records the simulator and immutable source snapshots.
    app_manifest = ROOT/'demos/mnist_app/rtl_build/manifest.json'
    if app_manifest.exists():
        walk(json.loads(app_manifest.read_text(encoding='utf-8')))
    protected.update(CORE for CORE in ['exports/NPU_SoC_Docs_20261116.zip', 'exports/DOCS_TONG_HOP.md'])
    # No current evidence may be silently missing or rebound by cleanup.
    guard = {}
    for name in sorted(protected):
        p = ROOT/name
        if p.is_file():
            guard[name] = dict(size=p.stat().st_size, mtime_ns=p.stat().st_mtime_ns)

    targets = {}
    skipped = []
    old_files = set()
    for folder in OLD_DIRS:
        path = ROOT/folder
        if path.is_dir():
            old_files.update(p.relative_to(ROOT).as_posix() for p in path.rglob('*') if p.is_file())
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        relative = Path(directory).relative_to(ROOT)
        dirs[:] = [d for d in dirs if d not in {'toolchain', '.git', 'exports'} and not (Path(directory)/d).is_symlink()]
        for filename in files:
            path = Path(directory)/filename
            rel = path.relative_to(ROOT).as_posix()
            reason = None
            if '__pycache__' in path.parts or filename.endswith(('.pyc', '.pyo')):
                reason = 'Python bytecode cache'
            elif relative.parts and relative.parts[0] == '.Xil':
                reason = 'Vivado temporary scratch'
            elif rel in ('dfx_runtime.txt', 'trace_hart_0.dasm'):
                reason = 'Root tool scratch'
            elif rel in old_files:
                reason = 'Superseded R1/failed ASIC proof workspace; historical reports retained'
            elif rel.startswith('asic/build/antenna_') and path.suffix in ('.odb', '.def', '.guide', '.v', '.sdc'):
                reason = 'Superseded antenna repair trial output'
            elif rel in ('asic/reports/antenna_diode_trial.gds', 'asic/reports/antenna_diode_connected_trial.gds'):
                reason = 'Superseded antenna trial GDS; accepted R2 GDS retained'
            elif any(rel.startswith(prefix) for prefix in ('asic/build/', 'fpga/vcu118/build/', 'demos/mnist_app/rtl_build/', 'demos/npu_speedup/questa_build/')):
                if path.suffix in ('.o', '.a', '.gch', '.d'):
                    reason = 'Regenerable compilation intermediate; simulator binary retained'
                elif rel.startswith('fpga/vcu118/build/') and '.runs/' in rel and path.suffix in ('.dcp', '.rtd', '.str', '.pb', '.wdb'):
                    reason = 'Vivado run-directory duplicate; sealed checkpoints retained'
            if reason:
                if rel in protected:
                    skipped.append(rel)
                else:
                    stat = path.stat()
                    targets[rel] = dict(path=rel, bytes=stat.st_size, mtime_ns=stat.st_mtime_ns, reason=reason)
    stats = Counter()
    for row in targets.values():
        stats[row['reason']] += row['bytes']
    result = dict(root=str(ROOT), scope='Only obsolete build workspaces and unreferenced generated files; no source/document/record deletion.',
                  protected=guard, record_count=len(records), protected_count=len(guard),
                  skipped_protected_candidates=skipped, targets=list(targets.values()),
                  bytes=sum(row['bytes'] for row in targets.values()), by_reason=dict(stats))
    report = ROOT/'reports/PROJECT_CLEANUP_PLAN.json'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('record_count', 'protected_count', 'bytes', 'by_reason')}, ensure_ascii=False, indent=2))
    print('Candidates:', len(targets), 'protected candidates retained:', len(skipped))
    print('Plan:', report)


if __name__ == '__main__':
    main()
