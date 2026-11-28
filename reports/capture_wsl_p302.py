"""Archive an existing WSL PASS without changing Windows package evidence.

Run with Linux Python, passing source and destination project roots. Runs only
the existing read-only --check gates; does not rebuild or execute native tests.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    source, destination = args.source.resolve(), args.destination.resolve()
    require(source != destination, 'Separate source and destination required')
    modules = ['p2/05_soc_integration_verification',
               'p3/01_golden_model_vectors', 'p3/02_quantized_mlp_cnn']
    records = ['reports/regression.json', 'reports/verification.json',
               'reports/verification.json']
    record_data = {}
    for module, name in zip(modules, records):
        data = json.loads((source / module / name).read_text(encoding='utf-8'))
        require(data['status'] == 'PASS', f'Non-PASS source record: {module}')
        for relative, expected in data['inputs'].items():
            require(sha(source / relative) == expected, f'Stale input: {relative}')
        record_data[module] = data

    last = record_data[modules[-1]]
    stamp = datetime.fromisoformat(last['finished_utc']).strftime('%Y%m%dT%H%M%SZ')
    archive = destination / 'reports/verification_snapshots' / ('wsl_p302_' + stamp)
    require(not (archive / 'CAPTURE.json').exists(), 'Completed snapshot already exists; will not overwrite')
    checks = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    python = source / '.venv/bin/python'
    for flags in ([], ['-O']):
        command = [str(python), *flags, str(source / modules[-1] / 'run_verification.py'), '--check']
        start = datetime.now(timezone.utc).isoformat()
        result = subprocess.run(command, cwd=source, env=env, capture_output=True,
                                encoding='utf-8', errors='replace', timeout=180)
        require(result.returncode == 0, result.stdout + result.stderr)
        checks.append(dict(command=command, returncode=result.returncode,
                           started_utc=start, finished_utc=datetime.now(timezone.utc).isoformat(),
                           output=result.stdout + result.stderr))

    comparisons = []
    for relative, expected in last['inputs'].items():
        path = destination / relative
        actual = sha(path) if path.is_file() else None
        if actual != expected:
            comparisons.append(dict(path=relative, wsl_sha256=expected,
                                    windows_sha256=actual))
    # Existing Windows reports/manifests differ by design; code must match.
    expected_metadata = {module + '/SHA256SUMS.txt' for module in modules[:2]}
    unexpected = [row for row in comparisons if row['path'] not in expected_metadata]
    require(not unexpected, 'Source differences require review: ' + repr(unexpected))

    # Resume an interrupted capture only when every existing byte still matches.
    # Never overwrite evidence, and never remove an incomplete capture.
    archive.mkdir(parents=True, exist_ok=True)
    for module in modules:
        for original in sorted((source / module).rglob('*')):
            if not original.is_file() or '__pycache__' in original.parts:
                continue
            copied = archive / original.relative_to(source)
            if copied.exists():
                require(sha(copied) == sha(original), 'Existing snapshot differs: ' + str(copied))
            else:
                copied.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, copied)

    summary = dict(status='PASS_WSL_HOST_FUNCTIONAL', source_root=str(source),
                   captured_utc=datetime.now(timezone.utc).isoformat(),
                   python=last['python'], regression_started_utc=last['started_utc'],
                   regression_finished_utc=last['finished_utc'],
                   checks=checks, windows_input_differences=comparisons,
                   windows_native_status='BLOCKED_APPLICATION_CONTROL',
                   physical_signoff=False, trained_accuracy_claim=False,
                   copied_packages=modules,
                   note='Original JSON paths retain WSL invocation paths. Package copies and their internal manifests are byte-preserved. Windows active evidence is unchanged.')
    (archive / 'CAPTURE.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    files = sorted(p for p in archive.rglob('*') if p.is_file())
    (archive / 'SHA256SUMS.txt').write_text(''.join(
        f'{sha(p)}  {p.relative_to(archive).as_posix()}\n' for p in files), encoding='utf-8')
    print(json.dumps(dict(snapshot=str(archive), files=len(files),
                          source_differences=comparisons, status=summary['status']), indent=2))


if __name__ == '__main__':
    main()
