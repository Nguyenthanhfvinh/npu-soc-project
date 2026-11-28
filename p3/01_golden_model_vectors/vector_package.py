"""Deterministic portable vectors. Uses the independent oracle, not P1/P2."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re

from fixtures import cases, exact_regions, request_cases
from golden_reference import (Job, U64, expected_actions, gemm, logical_i8, logical_i32,
                              pack_c, pack_operands, sizes, validate_job, validate_matrices)

HERE = Path(__file__).resolve().parent
FORMAT = 'npu-v0-golden-v1'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def hex_address(value):
    return f'0x{value:016x}'


def wire_export(action):
    value = dict(action)
    value['addr'] = None if value['addr'] is None else hex_address(value['addr'])
    value['wire'] = dict(value['wire'], addr=hex_address(value['wire']['addr']))
    value['bursts'] = [dict(b, addr=hex_address(b['addr'])) for b in value['bursts']]
    return value


def job_export(job):
    return {name: hex_address(value) if name.endswith('_base') else value for name, value in asdict(job).items()}


def parse_hex(value, *, end=False):
    pattern = r'0x[0-9a-f]{16}' if not end else r'0x(?:[0-9a-f]{16}|10000000000000000)'
    if type(value) is not str or re.fullmatch(pattern, value) is None or int(value, 16) > U64 - (not end):
        raise ValueError('address must be canonical lowercase hexadecimal string')
    return int(value, 16)


def job_import(value):
    if type(value) is not dict or set(value) != {'m', 'n', 'k', 'a_base', 'b_base', 'c_base'}:
        raise ValueError('invalid serialized Job')
    return Job(**{name: parse_hex(v) if name.endswith('_base') else v for name, v in value.items()})


def action_import(value):
    value = dict(value)
    value['addr'] = None if value['addr'] is None else parse_hex(value['addr'])
    value['wire'] = dict(value['wire'], addr=parse_hex(value['wire']['addr']))
    value['bursts'] = [dict(b, addr=parse_hex(b['addr'])) for b in value['bursts']]
    return value


def regions_export(regions):
    return [[hex_address(lo), hex_address(hi)] for lo, hi in regions]


def regions_import(regions):
    return tuple((parse_hex(lo), parse_hex(hi, end=True)) for lo, hi in regions)


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f'duplicate JSON key: {key}')
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(f'floating/nonfinite JSON number is forbidden: {value}')

    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid, parse_float=invalid)


def build_files():
    files = {}
    names = []
    for case in cases():
        name, a, b = case['id'], case['a'], case['b']
        if not re.fullmatch('[a-z0-9_]+', name) or name in names:
            raise ValueError('unsafe/duplicate vector name')
        names.append(name)
        m, n, k = validate_matrices(a, b)
        job = Job(m, n, k, *case['bases'])
        regions = exact_regions(job)
        c = gemm(a, b)
        pa, pb = pack_operands(a, b, padding=case['padding'])
        parts = {'a_rowmajor_i8.bin': logical_i8(a), 'b_rowmajor_i8.bin': logical_i8(b),
                 'c_rowmajor_i32.bin': logical_i32(c), 'a_packed.bin': pa, 'b_packed.bin': pb,
                 'c_packed.bin': pack_c(c, m, n, k),
                 'actions.json': json_bytes([wire_export(v) for v in expected_actions(job, regions)])}
        metadata = {'format': FORMAT, 'id': name, 'description': case['description'],
                    'job': job_export(job), 'job_id': 1, 'address_bits': 64,
                    'dma_regions': regions_export(regions), 'padding_byte': case['padding'],
                    'seed': case['seed'], 'a': a, 'b': b, 'expected_c': c, 'sizes': sizes(m, n, k),
                    'files': {key: {'bytes': len(data), 'sha256': digest(data)} for key, data in parts.items()}}
        parts['case.json'] = json_bytes(metadata)
        files.update({f'{name}/{key}': data for key, data in parts.items()})
    requests = []
    for row in request_cases():
        actual = int(validate_job(row['job'], row['regions'], row['address_bits']))
        if actual != row['expected_error']:
            raise ValueError(f'explicit request checkpoint disagrees: {row["id"]}')
        requests.append(dict(row, job=job_export(row['job']), regions=regions_export(row['regions'])))
    files['request_cases.json'] = json_bytes({'format': FORMAT, 'cases': requests})
    files['index.json'] = json_bytes({'format': FORMAT, 'scope': 'functional GEMM/data/descriptor oracle; not timing',
                                     'cases': names, 'request_cases': len(requests),
                                     'files': {key: {'bytes': len(data), 'sha256': digest(data)}
                                               for key, data in sorted(files.items())}})
    files['SHA256SUMS.txt'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode('ascii')
    return files


def existing_files(out):
    if out.is_symlink():
        raise ValueError('vector directory must not be a symlink')
    paths = list(out.rglob('*')) if out.exists() else []
    if any(p.is_symlink() for p in paths):
        raise ValueError('symlinks are not permitted inside vector bundle')
    return {p.relative_to(out).as_posix() for p in paths if p.is_file()}


def generate(out, *, check=False):
    out = Path(out)
    expected = build_files()
    actual = existing_files(out)
    if check:
        if actual != set(expected):
            raise ValueError(f'vector file set differs; missing={sorted(set(expected)-actual)}, extra={sorted(actual-set(expected))}')
        for name, data in expected.items():
            if (out / name).read_bytes() != data:
                raise ValueError(f'vector bytes differ: {name}')
    else:
        if actual - set(expected):
            raise ValueError('output has unmanaged files; use a new/empty output directory')
        for name, data in expected.items():
            path = out / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return strict_json(expected['index.json'])


def read_case(out, name):
    """Consumer-side integrity checks; build_files is deliberately not called."""
    if not isinstance(name, str) or re.fullmatch('[a-z0-9_]+', name) is None:
        raise ValueError('unsafe vector name')
    out = Path(out)
    if out.is_symlink() or (out / name).is_symlink() or (out / 'index.json').is_symlink() or (out / name / 'case.json').is_symlink():
        raise ValueError('symlinks are not permitted in case metadata paths')
    index = strict_json((out / 'index.json').read_bytes())
    if index['format'] != FORMAT or name not in index['cases']:
        raise ValueError('unknown vector/version')
    case_file = f'{name}/case.json'
    data = (out / case_file).read_bytes()
    if {'bytes': len(data), 'sha256': digest(data)} != index['files'][case_file]:
        raise ValueError('case metadata digest mismatch')
    case = strict_json(data)
    if case['format'] != FORMAT or case['id'] != name:
        raise ValueError('case identity/version mismatch')
    expected_names = {'a_rowmajor_i8.bin', 'b_rowmajor_i8.bin', 'c_rowmajor_i32.bin',
                      'a_packed.bin', 'b_packed.bin', 'c_packed.bin', 'actions.json'}
    if set(case['files']) != expected_names:
        raise ValueError('case file list mismatch')
    payload = {}
    for filename, record in case['files'].items():
        path = out / name / filename
        if path.is_symlink():
            raise ValueError('case payload cannot be a symlink')
        value = path.read_bytes()
        if {'bytes': len(value), 'sha256': digest(value)} != record or record != index['files'][f'{name}/{filename}']:
            raise ValueError(f'payload digest mismatch: {filename}')
        payload[filename] = value
    return case, payload
