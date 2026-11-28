"""Reproduce P3-01 evidence with real suites, byte checks and installed live runs."""
import argparse
import ast
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

from vector_package import HERE, digest, generate, json_bytes, read_case, strict_json

ROOT = HERE.parents[1]
REPORTS = HERE / 'reports'
MODES = {'normal': 0, 'optimized': 1}
EXPECTED_TESTS = 38
STALLED_CASES = {'chunk_cancellation', 'page_edge', 'dirty_1x10x65'}
P205 = ROOT / 'p2/05_soc_integration_verification'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rel(path):
    return path.relative_to(ROOT).as_posix()


def sha(path):
    return digest(path.read_bytes())


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(value))


def baseline_module():
    spec = importlib.util.spec_from_file_location('p301_baseline_audit', P205 / 'verify_handoff.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fingerprints():
    result = baseline_module().fingerprints()
    result[rel(P205 / 'SHA256SUMS.txt')] = sha(P205 / 'SHA256SUMS.txt')
    result['p3/README.md'] = sha(ROOT / 'p3/README.md')
    for p in sorted(HERE.rglob('*')):
        if p.is_file() and not p.is_relative_to(REPORTS) and p != HERE / 'SHA256SUMS.txt' and '__pycache__' not in p.parts:
            result[rel(p)] = sha(p)
    return result


def check_documents():
    for doc in [ROOT / 'README.md', ROOT / 'p3/README.md', *HERE.rglob('*.md')]:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path = (doc.parent / target.split('#')[0]).resolve()
            require(path.is_relative_to(ROOT) and path.exists(), f'Broken link: {rel(doc)} -> {target}')


def expected_test_ids():
    ids = set()
    for file in (HERE / 'tests').glob('test_*.py'):
        for node in ast.parse(file.read_text(encoding='utf-8')).body:
            if isinstance(node, ast.ClassDef):
                ids.update(f'{file.stem}.{node.name}.{fn.name}' for fn in node.body
                           if isinstance(fn, ast.FunctionDef) and fn.name.startswith('test_'))
    require(len(ids) == EXPECTED_TESTS, 'Reviewed test set changed; update expected count deliberately')
    return ids


def worker():
    sys.path.insert(0, str(HERE / 'tests'))
    suite = unittest.TestLoader().discover(str(HERE / 'tests'))

    class Result(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ids = []

        def startTest(self, test):
            self.ids.append(test.id())
            super().startTest(test)

    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, resultclass=Result).run(suite)
    record = {'python': sys.version, 'optimization': sys.flags.optimize, 'tests_run': result.testsRun,
              'test_ids': result.ids, 'successful': result.wasSuccessful(), 'skipped': len(result.skipped),
              'errors': len(result.errors), 'failures': len(result.failures),
              'expected_failures': len(result.expectedFailures), 'unexpected_successes': len(result.unexpectedSuccesses)}
    write_json(REPORTS / f'unit_{"optimized" if sys.flags.optimize else "normal"}.json', record)
    return 0 if result.wasSuccessful() else 1


def check_unit(record, mode):
    require(record['optimization'] == MODES[mode], 'Incorrect unit-test optimization')
    require(record['successful'] and record['tests_run'] == EXPECTED_TESTS, 'Unit suite failed/wrong count')
    require(len(record['test_ids']) == EXPECTED_TESTS and set(record['test_ids']) == expected_test_ids(), 'Missing/duplicate test IDs')
    require(all(record[k] == 0 for k in ('skipped', 'errors', 'failures', 'expected_failures', 'unexpected_successes')),
            'Non-passing/skip unit outcome')


def check_live(record, mode):
    index = strict_json((HERE / 'vectors/index.json').read_bytes())
    require(record['status'] == 'PASS' and record['optimization'] == MODES[mode], 'Live suite failed/wrong mode')
    expected = {(name, False) for name in index['cases']} | {(name, True) for name in STALLED_CASES}
    rows = record['live_cases']
    require(len(rows) == len(expected) and {(r['id'], r['stalled']) for r in rows} == expected, 'Live vector coverage mismatch')
    for row in rows:
        case, files = read_case(HERE / 'vectors', row['id'])
        shape = case['sizes']
        require(row['status'] == 'PASS' and row['physical_timing_verified'] is False, 'Invalid live evidence scope')
        require(row['actual_c_sha256'] == digest(files['c_packed.bin']), 'Live C digest mismatch')
        require(row['actions'] == shape['action_count'] and
                row['dma_sessions'] == shape['output_tiles'] * (2 * shape['k_chunks'] + 1) and
                row['read_beats'] == shape['output_tiles'] * shape['k_chunks'] * 128 and
                row['write_beats'] == shape['output_tiles'] * 32, 'Live action/beat count mismatch')
    expected_requests = strict_json((HERE / 'vectors/request_cases.json').read_bytes())['cases']
    actual = record['requests']
    require(len(actual) == len(expected_requests) and {r['id'] for r in actual} == {r['id'] for r in expected_requests},
            'Request coverage mismatch')
    by_id = {r['id']: r for r in expected_requests}
    for row in actual:
        require(row['status'] == 'PASS' and row['error_code'] == by_id[row['id']]['expected_error'] and
                row['action_count'] == by_id[row['id']]['expected_actions'], 'Request result mismatch')
    # Bind the recorded module names to actual project paths, not an override.
    from installed_bindings import source_paths
    require(record['installed_sources'] == source_paths(), 'Installed source binding mismatch')


def execute(command, logname):
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE', None)
    for key in ('P102_PATH', 'P103_PATH', 'P105_PATH'):
        env.pop(key, None)
    env.update(PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True,
                             encoding='utf-8', errors='replace', timeout=120)
    path = REPORTS / logname
    path.write_text('Command: ' + subprocess.list2cmdline(command) + f'\nReturn code: {process.returncode}\nSTDOUT:\n'
                    + process.stdout + '\nSTDERR:\n' + process.stderr, encoding='utf-8')
    return {'command': command, 'returncode': process.returncode, 'log': rel(path), 'log_sha256': sha(path)}


def make_manifest():
    files = sorted(p for p in HERE.rglob('*') if p.is_file() and p != HERE / 'SHA256SUMS.txt' and '__pycache__' not in p.parts)
    (HERE / 'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in files), encoding='utf-8')


def run():
    REPORTS.mkdir(exist_ok=True)
    report = {'status': 'RUNNING', 'scope': 'P3-01 independent functional oracle/vectors and installed Python/C evidence',
              'vp_implemented': False, 'rtl_signoff': False, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'python': sys.version, 'executable': sys.executable, 'commands': []}
    write_json(REPORTS / 'verification.json', report)
    try:
        check_documents()
        generate(HERE / 'vectors', check=True)
        expected_test_ids()
        print('Refreshing unchanged P2-05 baseline suites/evidence after navigation updates', flush=True)
        baseline = execute([sys.executable, str(P205 / 'verify_handoff.py'), '--run'], 'p205_baseline.txt')
        report['baseline'] = baseline
        require(baseline['returncode'] == 0, 'P2-05 baseline regression failed')
        before = fingerprints()
        report['inputs'] = before
        for mode, optimization in MODES.items():
            flags = ['-O'] if optimization else []
            for name, script, arguments in (
                ('unit', Path(__file__).resolve(), ['--worker']),
                ('vectors', HERE / 'generate_vectors.py', ['--check']),
                ('live', HERE / 'crosscheck_vectors.py', ['--out', str(REPORTS / f'live_{mode}.json')]),
            ):
                print(f'{mode}: {name}', flush=True)
                entry = execute([sys.executable, *flags, str(script), *arguments], f'{name}_{mode}.txt')
                entry.update(name=name, mode=mode)
                if name != 'vectors':
                    path = REPORTS / f'{name}_{mode}.json'
                    entry.update(result=rel(path), result_sha256=sha(path))
                report['commands'].append(entry)
                require(entry['returncode'] == 0, f'{name}/{mode} failed')
                if name == 'unit':
                    check_unit(strict_json(path.read_bytes()), mode)
                elif name == 'live':
                    check_live(strict_json(path.read_bytes()), mode)
        require(before == fingerprints(), 'Inputs changed during verification')
        baseline_module().check()
        report['status'] = 'PASS'
    except Exception as error:
        report.update(status='FAIL', error=str(error))
        raise
    finally:
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(REPORTS / 'verification.json', report)
        make_manifest()
    check()


def check():
    check_documents()
    generate(HERE / 'vectors', check=True)
    report = strict_json((REPORTS / 'verification.json').read_bytes())
    require(report['status'] == 'PASS' and report['vp_implemented'] is False and report['rtl_signoff'] is False,
            'No valid scoped P3-01 evidence')
    require(report['inputs'] == fingerprints(), 'Source/spec/vector fingerprints changed; rerun --run')
    expected = {(name, mode) for name in ('unit', 'vectors', 'live') for mode in MODES}
    require(len(report['commands']) == len(expected) and
            {(r['name'], r['mode']) for r in report['commands']} == expected, 'Missing/duplicate verification commands')
    for entry in [report['baseline'], *report['commands']]:
        require(entry['returncode'] == 0, 'Recorded subprocess failure')
        for key in ('log', 'result'):
            if key not in entry:
                continue
            path = (ROOT / entry[key]).resolve()
            require(path.is_relative_to(REPORTS) and sha(path) == entry[key + '_sha256'], 'Log/result hash mismatch')
        if entry.get('name') == 'unit':
            check_unit(strict_json((ROOT / entry['result']).read_bytes()), entry['mode'])
        if entry.get('name') == 'live':
            check_live(strict_json((ROOT / entry['result']).read_bytes()), entry['mode'])
    baseline_module().check()
    manifest = HERE / 'SHA256SUMS.txt'
    baseline_module().check_manifest(manifest)
    covered = [line.split(maxsplit=1)[1] for line in manifest.read_text(encoding='utf-8').splitlines() if line]
    files = {p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file() and p != manifest and '__pycache__' not in p.parts}
    require(len(covered) == len(set(covered)) and set(covered) == files, 'Local manifest coverage mismatch')
    print(f'P3-01 PASS: {EXPECTED_TESTS} tests, 20 GEMM vectors, 23 actual live runs and 21 CSR request cases '
          'per mode; no skips. VP/RTL/SoC remain OPEN.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run', action='store_true')
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker()
    run() if args.run else check()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(1)
