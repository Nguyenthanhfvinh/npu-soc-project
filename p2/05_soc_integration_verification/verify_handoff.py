"""Audit P2-05 documents and run installed suites; no replacement NPU model."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REPORTS = HERE / 'reports'
SUITES = {
    'P105': ('p1/05_performance_has_review/tests', 'test*.py', 15),
    'P201': ('p2/01_register_abi_interfaces/tests', 'test*.py', 28),
    'P202': ('p2/02_compute_timing_feeder/tests', 'test*.py', 38),
    'P203': ('p2/03_axi_dma/tests', 'test*.py', 63),
    'P204': ('p2/04_controller_fsm_reset/tests', 'test*.py', 51),
    'P204_X': ('p2/04_controller_fsm_reset', 'test_against_p103.py', 5),
}
COMMANDS = (
    'p2/01_register_abi_interfaces/generate_abi.py',
    'p2/03_axi_dma/generate_reports.py',
)
MODES = {'normal': 0, 'optimized': 1}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return path.relative_to(ROOT).as_posix()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def local_path(value):
    path = (ROOT / value).resolve()
    require(path.is_relative_to(ROOT) and path.is_file(), f'Missing/unsafe project file: {value}')
    return path


def matrix_data():
    data = json.loads((HERE / 'traceability.json').read_text(encoding='utf-8'))
    rows = data['requirements']
    baseline = local_path(data['baseline']).read_text(encoding='utf-8')
    original = set(re.findall(r'\|\s*(P0-[A-Z]+-\d{3})\s*\|', baseline))
    ids = [row['id'] for row in rows]
    require(len(original) == 14, 'Baseline P0 IDs changed; review scope explicitly')
    require(len(ids) == len(set(ids)), 'Duplicate requirement ID')
    require({v for v in ids if v.startswith('P0-')} == original, 'P0 requirement coverage mismatch')
    plan = (HERE / 'VERIFICATION_PLAN.md').read_text(encoding='utf-8')
    for row in rows:
        require(row['statement'] and row['gap'], f'Incomplete requirement: {row["id"]}')
        require(row['status'] in ('OPEN', 'PYTHON_PARTIAL'), 'No system PASS status allowed')
        require(bool(row['tests']) == (row['status'] == 'PYTHON_PARTIAL'), 'Evidence/status mismatch')
        require(row['gates'] and all(f'| {gate} |' in plan for gate in row['gates']), 'Unknown planned gate')
        for ref in row['tests']:
            require(ref['suite'] in SUITES, 'Unknown evidence suite')
            source = local_path(ref['file'])
            cls, method = ref['selector'].split('.')
            tree = ast.parse(source.read_text(encoding='utf-8-sig'))
            found = any(isinstance(c, ast.ClassDef) and c.name == cls and
                        any(isinstance(m, ast.FunctionDef) and m.name == method for m in c.body)
                        for c in tree.body)
            require(found, f'Unknown test: {ref}')
    return data


def render_matrix(data):
    lines = [
        '# P2-05 — Requirements traceability', '',
        'Generated from [traceability.json](traceability.json) by `verify_handoff.py --render`. '
        '14 original P0 IDs plus local P205 obligations. Statuses/test selectors refer to the P2 Python registry; '
        'OPEN has no registered P2 suite. Later SystemC/trained/RTL/HAL evidence is in traceability.json supplemental_evidence and the project audit; full SoC/physical closure remains pending.', '',
        '| ID | Requirement / obligation | Evidence scope | Installed tests | Required future gates / gap |',
        '|---|---|---|---|---|',
    ]
    for row in data['requirements']:
        refs = '<br>'.join(f'[{r["suite"]}: {r["selector"]}](../../{r["file"]})' for r in row['tests']) or 'None'
        cells = [row['id'], row['statement'], row['status'], refs,
                 ', '.join(row['gates']) + ': ' + row['gap']]
        lines.append('| ' + ' | '.join(c.replace('|', '&#124;') for c in cells) + ' |')
    lines += ['', 'Gate definitions: [verification plan](VERIFICATION_PLAN.md). '
              'Actual execution/freshness: [regression record](reports/regression.json). '
              'Planned work is not an executed test or an approved waiver.', '']
    return '\n'.join(lines)


def check_documents():
    data = matrix_data()
    require((HERE / 'REQUIREMENTS_TRACEABILITY.md').read_bytes() == render_matrix(data).encode('utf-8'),
            'Generated matrix differs; use --render and review')
    mas = (HERE / 'P2_05_NPU_SOC_MAS_V0.md').read_text(encoding='utf-8')
    block = re.search(r'```mermaid\n(.*?)```', mas, re.S)
    require(block is not None and block.group(1).strip() ==
            (HERE / 'diagrams/P2_05_NPU_SOC.mmd').read_text(encoding='utf-8').strip(), 'Mermaid mismatch')
    decisions = (HERE / 'INTEGRATION_DECISIONS.md').read_text(encoding='utf-8')
    decision_ids = re.findall(r'^\|\s*((?:P2-D|PLAT-)\d{2})\b', decisions, re.M)
    for prefix in ('P2-D', 'PLAT-'):
        require(all(decision_ids.count(f'{prefix}{i:02}') == 1 for i in range(1, 9)), 'Decision register incomplete')
    for doc in [ROOT / 'README.md', ROOT / 'p2/README.md', *HERE.rglob('*.md')]:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path = (doc.parent / unquote(target.split('#')[0])).resolve()
            require(path.is_relative_to(ROOT) and path.exists(), f'Broken/unsafe link in {rel(doc)}: {target}')
    return data


def check_manifest(path):
    entries = 0
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        digest, name = line.split(maxsplit=1)
        file = (path.parent / name.lstrip('*')).resolve()
        require(file.is_relative_to(path.parent) and file.is_file(), f'Invalid manifest entry: {path}: {name}')
        require(sha(file) == digest, f'Manifest mismatch: {rel(file)}')
        entries += 1
    require(entries > 0, f'Empty manifest: {path}')
    return entries


def check_previous_manifests():
    paths = [p for top in ('p1', 'p2') for p in (ROOT / top).rglob('SHA256SUMS.txt')
             if 'archive' not in p.parts and not p.is_relative_to(HERE)]
    expected={f'p1/{name}/SHA256SUMS.txt' for name in ('01_system_architecture','02_pe_array_dataflow',
       '03_scratchpad_dma','04_control_csr_integration','05_performance_has_review')} | {
       f'p2/{name}/SHA256SUMS.txt' for name in ('01_register_abi_interfaces','02_compute_timing_feeder',
       '03_axi_dma','04_controller_fsm_reset')}
    require({rel(p) for p in paths} == expected, 'Require all nine reviewed active package manifests')
    return {rel(p): check_manifest(p) for p in sorted(paths)}


def fingerprints():
    paths = {ROOT / 'README.md', ROOT / 'p0/requirements/NPU_SoC_P0_V0_BASELINE.md'}
    for top in ('p0/reference', 'p1', 'p2'):
        for p in (ROOT / top).rglob('*'):
            if not p.is_file() or 'archive' in p.parts or '__pycache__' in p.parts:
                continue
            if p.is_relative_to(REPORTS) or p == HERE / 'SHA256SUMS.txt':
                continue
            if p.suffix in ('.py', '.json', '.md', '.mmd', '.h', '.c', '.yaml') or p.name == 'SHA256SUMS.txt' or (
                p.suffix=='.txt' and p.is_relative_to(ROOT/'p1')):
                paths.add(p)
    return {rel(p): sha(p) for p in sorted(paths)}


def worker(suite_id):
    # A separate interpreter per suite prevents identically named test modules
    # from contaminating sibling package discovery/import state.
    folder, pattern, _ = SUITES[suite_id]
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / folder))
    suite = unittest.TestLoader().discover(str(ROOT / folder), pattern=pattern)

    class ObservedResult(unittest.TextTestResult):
        def startTest(self, test):
            self.ids.append(test.id())
            super().startTest(test)

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ids = []

    started=datetime.now(timezone.utc).isoformat()
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, resultclass=ObservedResult).run(suite)
    record = {
        'suite': suite_id, 'optimization': sys.flags.optimize, 'python': sys.version,
        'tests_run': result.testsRun, 'test_ids': result.ids,
        'skipped': len(result.skipped), 'failures': len(result.failures), 'errors': len(result.errors),
        'expected_failures': len(result.expectedFailures), 'unexpected_successes': len(result.unexpectedSuccesses),
        'successful': result.wasSuccessful(),
        'skip_count':len(result.skipped),'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),
    }
    mode = 'optimized' if sys.flags.optimize else 'normal'
    write_json(REPORTS / f'{suite_id}_{mode}.json', record)
    return 0 if result.wasSuccessful() else 1


def check_suite_record(record, suite_id, mode, matrix):
    require(record['suite'] == suite_id and record['optimization'] == MODES[mode], 'Suite/mode mismatch')
    require(record['successful'] and record['tests_run'] == SUITES[suite_id][2], f'Failed/wrong-count suite {suite_id}')
    ids = record['test_ids']
    require(len(ids) == record['tests_run'] and len(ids) == len(set(ids)), 'Test IDs missing/duplicated')
    require(all(record[k] == 0 for k in ('skipped', 'failures', 'errors', 'expected_failures', 'unexpected_successes')),
            f'Suite {suite_id} has skips/failures/non-passing outcomes')
    for row in matrix['requirements']:
        for ref in row['tests']:
            if ref['suite'] == suite_id:
                require(any(t.endswith('.' + ref['selector']) for t in ids), f'Traceability test was not executed: {ref}')
    if suite_id == 'P204':
        ints = [t for t in ids if '.test_INT_' in t]
        require(len(ints) == 9 and {re.search(r'\.test_INT_(\d\d)_', t).group(1) for t in ints} ==
                {f'{i:02}' for i in range(1, 10)}, 'INT-01..09 execution incomplete')


def subprocess_env():
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE', None)
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    for key, value in (
        ('P102_PATH', 'p1/02_pe_array_dataflow/systolic_reference.py'),
        ('P103_PATH', 'p1/03_scratchpad_dma/scratchpad_dma_reference.py'),
        ('P105_PATH', 'p1/05_performance_has_review/performance_reference.py'),
    ):
        env[key] = str(ROOT / value)
    return env


def execute(command, log):
    started=datetime.now(timezone.utc).isoformat()
    proc = subprocess.run(command, cwd=ROOT, env=subprocess_env(), capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=180)
    log.write_text('Command: ' + subprocess.list2cmdline(command) + '\nReturn code: ' + str(proc.returncode) +
                   '\nSTDOUT:\n' + proc.stdout + '\nSTDERR:\n' + proc.stderr, encoding='utf-8')
    return {'command': command, 'returncode': proc.returncode, 'log': rel(log), 'log_sha256': sha(log),
            'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat()}


def make_manifest():
    files = sorted(p for p in HERE.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.txt'
                   and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo'))
    (HERE / 'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in files),
                                       encoding='utf-8')


def run():
    REPORTS.mkdir(exist_ok=True)
    # The regression report is linked from the documents; defer that one link
    # check until evidence is written. All other validation happens pre-run.
    if not (REPORTS / 'regression.json').exists():
        write_json(REPORTS / 'regression.json', {'status': 'RUNNING'})
    matrix = check_documents()
    prior = check_previous_manifests()
    before = fingerprints()
    report = {'status': 'RUNNING', 'scope': 'P2-05 documentation and installed Python/C regression only',
              'physical_signoff': False, 'python': sys.version, 'executable': sys.executable,
              'started_utc': datetime.now(timezone.utc).isoformat(), 'suites': [], 'generators': [],
              'inputs': before, 'previous_manifests': prior}
    write_json(REPORTS / 'regression.json', report)
    try:
        for mode, optimization in MODES.items():
            flags = ['-O'] if optimization else []
            for suite_id in SUITES:
                print(f'{mode}: {suite_id}', flush=True)
                command = [sys.executable, *flags, str(Path(__file__).resolve()), '--worker', suite_id]
                entry = execute(command, REPORTS / f'{suite_id}_{mode}.txt')
                entry.update(suite=suite_id, mode=mode)
                result_path = REPORTS / f'{suite_id}_{mode}.json'
                entry.update(result=rel(result_path), result_sha256=sha(result_path))
                report['suites'].append(entry)
                require(entry['returncode'] == 0, f'Suite process failed: {suite_id} ({mode})')
                check_suite_record(json.loads(result_path.read_text(encoding='utf-8')), suite_id, mode, matrix)
            for i, script in enumerate(COMMANDS):
                entry = execute([sys.executable, *flags, str(ROOT / script), '--check'],
                                REPORTS / f'generator_{i}_{mode}.txt')
                entry.update(script=script, mode=mode)
                report['generators'].append(entry)
                require(entry['returncode'] == 0, f'Generator check failed: {script}')
        require(before == fingerprints(), 'Inputs changed during regression')
        require(prior == check_previous_manifests(), 'Previous manifests changed during regression')
        report['status'] = 'PASS'
    except Exception as error:
        report['status'] = 'FAIL'
        report['error'] = str(error)
        raise
    finally:
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(REPORTS / 'regression.json', report)
        make_manifest()
    check()


def check():
    matrix = check_documents()
    report = json.loads((REPORTS / 'regression.json').read_text(encoding='utf-8'))
    require(report['status'] == 'PASS' and report['physical_signoff'] is False, 'No passing scoped evidence')
    require(report['inputs'] == fingerprints(), 'Source/spec/document fingerprints changed; rerun --run')
    require(report['previous_manifests'] == check_previous_manifests(), 'Previous manifest set changed')
    expected = {(suite, mode) for suite in SUITES for mode in MODES}
    require(len(report['suites']) == len(expected) and
            {(e['suite'], e['mode']) for e in report['suites']} == expected, 'Missing/duplicate suite record')
    for entry in report['suites']:
        require(entry['returncode'] == 0, 'Failed recorded command')
        for key in ('log', 'result'):
            require(sha(local_path(entry[key])) == entry[key + '_sha256'], 'Log/result digest mismatch')
        check_suite_record(json.loads(local_path(entry['result']).read_text(encoding='utf-8')),
                           entry['suite'], entry['mode'], matrix)
    expected_commands = {(script, mode) for script in COMMANDS for mode in MODES}
    require(len(report['generators']) == len(expected_commands) and
            {(e['script'], e['mode']) for e in report['generators']} == expected_commands, 'Missing generator checks')
    for entry in report['generators']:
        require(entry['returncode'] == 0 and sha(local_path(entry['log'])) == entry['log_sha256'], 'Bad generator evidence')
    manifest = HERE / 'SHA256SUMS.txt'
    count = check_manifest(manifest)
    expected_files = {p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file() and p != manifest
                      and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo')}
    covered = {line.split(maxsplit=1)[1].lstrip('*') for line in manifest.read_text(encoding='utf-8').splitlines() if line}
    require(expected_files == covered and len(covered) == count, 'Incomplete/duplicate local manifest')
    print(f'PASS: {len(matrix["requirements"])} traceability rows; 14 P0 IDs; '
          f'6 suites x 2 modes, 200 test executions per mode, zero skips; {count} local files checked. '
          'Physical/RTL/SoC sign-off remains OPEN.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--run', action='store_true')
    action.add_argument('--check', action='store_true')
    action.add_argument('--render', action='store_true')
    action.add_argument('--worker', choices=SUITES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    if args.render:
        (HERE / 'REQUIREMENTS_TRACEABILITY.md').write_bytes(render_matrix(matrix_data()).encode('utf-8'))
        print('Rendered traceability Markdown; evidence must be regenerated after changes.')
    elif args.run:
        run()
    else:
        check()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(1)
