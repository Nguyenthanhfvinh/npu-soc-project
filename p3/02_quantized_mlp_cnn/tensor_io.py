"""Data-only tensor serialization shared by artifact readers/writers; no operators."""
import hashlib
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
FORMAT = 'npu-v0-quantized-networks-v1'
DTYPES = {'i8': ('b', -128, 127), 'i32': ('i', -(1 << 31), (1 << 31) - 1)}


def tensor(shape, data, dtype='i8'):
    if not isinstance(shape, (list, tuple)) or not shape or any(type(d) is not int or d < 1 for d in shape):
        raise ValueError('invalid tensor shape')
    if dtype not in DTYPES or not isinstance(data, (list, tuple)) or len(data) != math.prod(shape):
        raise ValueError('invalid tensor dtype/length')
    _, low, high = DTYPES[dtype]
    if any(type(v) is not int or not low <= v <= high for v in data):
        raise ValueError('tensor value out of dtype bounds')
    return {'shape': list(shape), 'dtype': dtype, 'data': list(data)}


def matrix(t):
    if len(t['shape']) != 2:
        raise ValueError('matrix shape required')
    rows, cols = t['shape']
    return [t['data'][i * cols:(i + 1) * cols] for i in range(rows)]


def flatten(matrix_value):
    return [v for row in matrix_value for v in row]


def binary(t):
    tensor(t['shape'], t['data'], t['dtype'])
    return struct.pack('<' + str(len(t['data'])) + DTYPES[t['dtype']][0], *t['data'])


def from_binary(shape, dtype, data):
    if dtype not in DTYPES:
        raise ValueError('unknown dtype')
    count = math.prod(shape)
    size = 1 if dtype == 'i8' else 4
    if len(data) != count * size:
        raise ValueError('binary length mismatch')
    return tensor(shape, list(struct.unpack('<' + str(count) + DTYPES[dtype][0], data)), dtype)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def strict_json(data):
    def invalid(v):
        raise ValueError('floating/nonfinite JSON numbers forbidden: ' + v)

    def pairs(items):
        obj = {}
        for key, val in items:
            if key in obj:
                raise ValueError('duplicate JSON key: ' + key)
            obj[key] = val
        return obj
    return json.loads(data, object_pairs_hook=pairs, parse_float=invalid, parse_constant=invalid)
