"""P3-02 reproducible integer/C11/network gate, chaining prior P3-01 evidence."""
import argparse
import ast
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest

from artifact_io import integrity, load_case
from generate_artifacts import generate
from tensor_io import HERE, binary, digest, json_bytes, strict_json

ROOT, REPORTS = HERE.parents[1], HERE / 'reports'
P301 = HERE.parent / '01_golden_model_vectors'
MODES = {'normal': 0, 'optimized': 1}
TEST_COUNT = 43


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rel(path): return path.relative_to(ROOT).as_posix()
def sha(path): return digest(path.read_bytes())


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(data))


def previous():
    sys.path.insert(0, str(P301))
    spec = importlib.util.spec_from_file_location('p302_previous_gate', P301 / 'run_verification.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fingerprints():
    data = previous().fingerprints()
    data[rel(P301 / 'SHA256SUMS.txt')] = sha(P301 / 'SHA256SUMS.txt')
    for p in sorted(HERE.rglob('*')):
        if p.is_file() and not p.is_relative_to(REPORTS) and p != HERE / 'SHA256SUMS.txt' and '__pycache__' not in p.parts:
            data[rel(p)] = sha(p)
    return data


def check_documents():
    for doc in HERE.rglob('*.md'):
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if target.startswith('#') or '://' in target:
                continue
            path = (doc.parent / target.split('#')[0]).resolve()
            require(path.is_relative_to(ROOT) and path.exists(), f'Broken link: {rel(doc)} -> {target}')


def test_ids():
    ids = set()
    for p in (HERE / 'tests').glob('test_*.py'):
        for cls in ast.parse(p.read_text(encoding='utf-8')).body:
            if isinstance(cls, ast.ClassDef):
                ids.update(f'{p.stem}.{cls.name}.{fn.name}' for fn in cls.body
                           if isinstance(fn, ast.FunctionDef) and fn.name.startswith('test_'))
    require(len(ids) == TEST_COUNT, 'Reviewed P3-02 test set/count changed')
    return ids


def worker():
    suite = unittest.TestLoader().discover(str(HERE / 'tests'))

    class Result(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ids = []

        def startTest(self, test):
            self.ids.append(test.id())
            super().startTest(test)

    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, resultclass=Result).run(suite)
    write_json(REPORTS / f'unit_{"optimized" if sys.flags.optimize else "normal"}.json',
        {'python': sys.version, 'optimization': sys.flags.optimize, 'test_ids': result.ids,
         'tests_run': result.testsRun, 'successful': result.wasSuccessful(), 'skipped': len(result.skipped),
         'failures': len(result.failures), 'errors': len(result.errors),
         'expected_failures': len(result.expectedFailures), 'unexpected_successes': len(result.unexpectedSuccesses)})
    return 0 if result.wasSuccessful() else 1


def check_units(data, mode):
    require(data['optimization'] == MODES[mode] and data['successful'] and data['tests_run'] == TEST_COUNT,
            'Wrong mode/failed unit suite')
    require(len(data['test_ids']) == TEST_COUNT and set(data['test_ids']) == test_ids(), 'Unit IDs incomplete/duplicate')
    require(all(data[key] == 0 for key in ('skipped', 'failures', 'errors', 'expected_failures', 'unexpected_successes')),
            'Non-passing/skip unit outcome')


def check_live(data, mode):
    require(data['status'] == 'PASS' and data['optimization'] == MODES[mode], 'Wrong mode/failed live suite')
    require(data['physical_signoff'] is False and data['trained_accuracy_claim'] is False, 'Invalid scope claims')
    runs = data['runs']
    wanted = {('mlp_b1', False), ('mlp_b13', False), ('cnn_b1', False), ('mlp_b1', True), ('cnn_b1', True)}
    require(len(runs) == 5 and {(r['id'], r['stalled']) for r in runs} == wanted, 'Network run coverage mismatch')
    for row in runs:
        model, p, inp, expected = load_case(HERE / 'artifacts', row['id'])
        require(row['status'] == 'PASS' and row['cpu_input_from_actual_previous_layer'] is True,
                'Missing complete network execution')
        require(row['intermediate_count'] == len(expected) and row['tensor_sha256'] ==
                {key: digest(binary(value)) for key, value in expected.items()}, 'Intermediate tensor digest mismatch')
        require(row['argmax'] == expected['argmax']['data'], 'Argmax mismatch')
        require(len(row['gemm_ledger']) == 2 and all(not x['physical_timing_verified'] for x in row['gemm_ledger']),
                'Invalid GEMM evidence scope')
        shape = ([inp['shape'][0], 100, 784], [inp['shape'][0], 10, 100]) if model == 'mlp' else ([676, 8, 9], [1, 10, 1352])
        require([r['shape'] for r in row['gemm_ledger']] == list(shape), 'Wrong GEMM graph')
        for record in row['gemm_ledger']:
            m, n, k = record['shape']; t = ((m + 7) // 8) * ((n + 7) // 8); q = (k + 63) // 64
            require(record['actions'] == t * (3 * q + 2) and record['sessions'] == t * (2 * q + 1), 'Wrong stage/session counts')
        calls = row['cpu_calls']
        require(calls.get('npu_bias') == 2 and calls.get('npu_requant') == 1 and calls.get('npu_argmax') == 1
                and calls.get('npu_relu') == 1 and calls.get('npu_pixels', 0) == 0, 'CPU pipeline order/number mismatch')
        if model == 'cnn':
            require(calls.get('npu_im2col') == 1 and calls.get('npu_weight_matrix') == 1 and calls.get('npu_pool2') == 1,
                    'Missing native CNN fallback operators')
    from live_network import source_paths
    require(data['installed_sources'] == source_paths(), 'Installed module identity mismatch')
    require(data['compiler']['source_sha256'] == sha(HERE / 'cpu_ops.c') and
            data['compiler']['header_sha256'] == sha(HERE / 'cpu_ops.h'), 'Native source mismatch')


def execute(command, name):
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE', None)
    for key in ('P102_PATH', 'P103_PATH', 'P105_PATH'):
        env.pop(key, None)
    env.update(PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    start, tick = datetime.now(timezone.utc).isoformat(), time.monotonic_ns()
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                            text=True, encoding='utf-8', errors='replace', timeout=180)
    end = datetime.now(timezone.utc).isoformat()
    path = REPORTS / name
    path.write_text('Command: ' + subprocess.list2cmdline(command) + f'\nReturn code: {result.returncode}\n'
                    f'Started UTC: {start}\nFinished UTC: {end}\nSTDOUT:\n' + result.stdout + '\nSTDERR:\n' + result.stderr,
                    encoding='utf-8')
    return {'command': command, 'returncode': result.returncode, 'started_utc': start, 'finished_utc': end,
            'elapsed_ms': (time.monotonic_ns() - tick) // 1000000, 'log': rel(path), 'log_sha256': sha(path)}


def manifest():
    paths = sorted(p for p in HERE.rglob('*') if p.is_file() and p != HERE / 'SHA256SUMS.txt' and '__pycache__' not in p.parts)
    (HERE / 'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in paths), encoding='utf-8')


def run(*, collect_local=False):
    REPORTS.mkdir(exist_ok=True)
    retained_baseline = None
    if collect_local:
        old = strict_json((REPORTS / 'verification.json').read_bytes())
        retained_baseline = old['baseline']
        require(retained_baseline['returncode'] != 0 and
                sha(ROOT / retained_baseline['log']) == retained_baseline['log_sha256'],
                'Local collection requires intact evidence of the failed baseline; it cannot waive a passing/missing gate')
    report = {'status': 'RUNNING', 'scope': 'approved synthetic functional profile; no trained accuracy/VP/RTL/SoC signoff',
              'started_utc': datetime.now(timezone.utc).isoformat(), 'python': sys.version, 'commands': [],
              'physical_signoff': False, 'trained_accuracy_claim': False}
    write_json(REPORTS / 'verification.json', report)
    try:
        check_documents(); test_ids(); generate(HERE / 'artifacts', check=True)
        if collect_local:
            print('Retaining recorded failed baseline; executing only independent P3-02 checks', flush=True)
            entry = retained_baseline
            report['baseline_reused_failure'] = True
        else:
            print('Refreshing full prior P3-01/P2-05 evidence chain', flush=True)
            entry = execute([sys.executable, str(P301 / 'run_verification.py'), '--run'], 'p301_baseline.txt')
            report['baseline_reused_failure'] = False
        report['baseline'] = entry
        baseline_ok = entry['returncode'] == 0
        report['baseline_status'] = 'PASS' if baseline_ok else 'FAIL'
        if not baseline_ok:
            print('Prior baseline failed; collecting independent local evidence without waiving that gate', flush=True)
        before = fingerprints(); report['inputs'] = before
        for mode, optimization in MODES.items():
            flags = ['-O'] if optimization else []
            for name, script, arguments in (
                ('unit', Path(__file__).resolve(), ['--worker']),
                ('artifacts', HERE / 'generate_artifacts.py', ['--check']),
                ('live', HERE / 'crosscheck_networks.py', ['--out', str(REPORTS / f'live_{mode}.json')]),
            ):
                print(f'{mode}: {name}', flush=True)
                item = execute([sys.executable, *flags, str(script), *arguments], f'{name}_{mode}.txt')
                item.update(name=name, mode=mode)
                if name in ('unit', 'live'):
                    path = REPORTS / f'{name}_{mode}.json'
                    item.update(result=rel(path), result_sha256=sha(path))
                report['commands'].append(item)
                require(item['returncode'] == 0, f'{name}/{mode} failed')
                if name == 'unit': check_units(strict_json(path.read_bytes()), mode)
                if name == 'live': check_live(strict_json(path.read_bytes()), mode)
        # Diagnostic quality/argmax agreement never gates integer PASS.
        item = execute([sys.executable, str(HERE / 'float_diagnostics.py'), '--out', str(REPORTS / 'float_diagnostics.json')],
                       'float_diagnostics.txt')
        report['diagnostic'] = item
        if item['returncode'] == 0:
            report['diagnostic'].update(result=rel(REPORTS / 'float_diagnostics.json'),
                                        result_sha256=sha(REPORTS / 'float_diagnostics.json'))
        require(before == fingerprints(), 'Inputs changed during verification')
        if baseline_ok:
            previous().check()
            report['status'] = 'PASS'
        else:
            report['status'] = 'BLOCKED_BASELINE'
            report['blocker'] = 'Prior baseline subprocess failed; inspect p301_baseline.txt and its nested logs. Local evidence is separate, not a full-chain PASS.'
    except Exception as error:
        report.update(status='FAIL', error=str(error))
        raise
    finally:
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(REPORTS / 'verification.json', report)
        manifest()
    check(local_only=not baseline_ok)
    return 0 if baseline_ok else 1


def check(*, local_only=False):
    check_documents(); generate(HERE / 'artifacts', check=True)
    data = strict_json((REPORTS / 'verification.json').read_bytes())
    require(data['status'] in (('PASS', 'BLOCKED_BASELINE') if local_only else ('PASS',)) and
            not data['physical_signoff'] and not data['trained_accuracy_claim'], 'No valid full-chain scoped record')
    require(data['inputs'] == fingerprints(), 'Source/spec/artifact fingerprints changed; rerun --run')
    expected = {(name, mode) for name in ('unit', 'artifacts', 'live') for mode in MODES}
    require(len(data['commands']) == len(expected) and {(x['name'], x['mode']) for x in data['commands']} == expected,
            'Missing/duplicate command coverage')
    for entry in [data['baseline'], *data['commands'], data['diagnostic']]:
        if entry is not data['diagnostic'] and not (local_only and entry is data['baseline']):
            require(entry['returncode'] == 0, 'Recorded gate subprocess failed')
        for key in ('log', 'result'):
            if key in entry:
                p = (ROOT / entry[key]).resolve()
                require(p.is_relative_to(REPORTS) and sha(p) == entry[key + '_sha256'], 'Log/result digest mismatch')
        if entry.get('name') == 'unit': check_units(strict_json((ROOT / entry['result']).read_bytes()), entry['mode'])
        if entry.get('name') == 'live': check_live(strict_json((ROOT / entry['result']).read_bytes()), entry['mode'])
    if not local_only:
        previous().check()
    previous().baseline_module().check_manifest(HERE / 'SHA256SUMS.txt')
    covered = [line.split(maxsplit=1)[1] for line in (HERE / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()]
    actual = {p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file() and p != HERE / 'SHA256SUMS.txt' and '__pycache__' not in p.parts}
    require(len(covered) == len(set(covered)) and set(covered) == actual, 'Package manifest incomplete/duplicate')
    print(('P3-02 LOCAL EVIDENCE VALID; full-chain status=' + data['status'] if local_only else 'P3-02 PASS') +
          ': 43 tests + 5 complete synthetic network runs (10 actual GEMM jobs), normal/-O, '
          'all 56 intermediate comparisons per mode; no skips. Host C11; no CVA6/RTL/accuracy signoff.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--run', action='store_true')
    action.add_argument('--collect-local', action='store_true', help='collect P3-02 checks while retaining, not retrying/waiving, a recorded baseline failure')
    action.add_argument('--check', action='store_true')
    action.add_argument('--check-local', action='store_true', help='audit local evidence only; does not waive a failed baseline')
    action.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker: return worker()
    if args.run: return run()
    if args.collect_local: return run(collect_local=True)
    check(local_only=args.check_local)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(1)
