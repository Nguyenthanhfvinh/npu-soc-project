"""Checked ctypes bridge to independent scalar C11 CPU operators, no golden imports."""
import ctypes as c
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
I8, U8, I32, U32, I64, SIZE, INT = c.c_int8, c.c_uint8, c.c_int32, c.c_uint32, c.c_int64, c.c_size_t, c.c_int
P8, PU8, P32, PU32, P64 = map(c.POINTER, (I8, U8, I32, U32, I64))


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('invalid integer argument')
    return value


def _array(data, kind, low, high, count=None):
    if not isinstance(data, (list, tuple)) or not data or (count is not None and len(data) != count):
        raise ValueError('invalid array shape')
    for value in data:
        _integer(value, low, high)
    return (kind * len(data))(*data)


def _matrix(data):
    if not isinstance(data, (list, tuple)) or not data or not isinstance(data[0], (list, tuple)) or not data[0]:
        raise ValueError('nonempty matrix required')
    cols = len(data[0])
    if any(not isinstance(row, (list, tuple)) or len(row) != cols for row in data):
        raise ValueError('ragged matrix')
    return len(data), cols, [x for row in data for x in row]


class CPUPath:
    def __init__(self):
        compiler = shutil.which('gcc')
        if compiler is None:
            raise RuntimeError('GCC is required for actual host C11 CPU verification; no SKIP/fallback')
        self._temp = tempfile.TemporaryDirectory(prefix='npu_p302_cpu_')
        self._closed = False
        path = Path(self._temp.name) / ('cpu_ops.dll' if os.name == 'nt' else 'cpu_ops.so')
        command = [compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-shared']
        if os.name != 'nt':
            command.append('-fPIC')
        command += [str(HERE / 'cpu_ops.c'), '-o', str(path)]
        try:
            process = subprocess.run(command, capture_output=True, text=True, timeout=60)
            if process.returncode:
                raise RuntimeError('C11 compile failed:\n' + process.stdout + process.stderr)
            self.library = c.CDLL(str(path))
        except Exception:
            self._temp.cleanup()
            raise
        self.build = {'compiler': compiler, 'flags': command[1:-3],
                      'version': subprocess.check_output([compiler, '--version'], text=True).splitlines()[0],
                      'source_sha256': hashlib.sha256((HERE / 'cpu_ops.c').read_bytes()).hexdigest(),
                      'header_sha256': hashlib.sha256((HERE / 'cpu_ops.h').read_bytes()).hexdigest()}
        signatures = {
            'npu_round_shift': [I64, INT, P64], 'npu_sat8': [I64, P8],
            'npu_bias': [P32, SIZE, SIZE, P32, P32],
            'npu_requant': [P32, SIZE, I32, INT, P32, P8],
            'npu_relu': [P8, SIZE, P8], 'npu_pixels': [PU8, SIZE, P8],
            'npu_copy_i8': [P8, SIZE, P8],
            'npu_im2col': [P8, SIZE, INT, INT, INT, INT, INT, P8, SIZE],
            'npu_weight_matrix': [P8, SIZE, INT, INT, INT, INT, P8],
            'npu_pool2': [P8, SIZE, INT, INT, INT, P8, SIZE],
            'npu_argmax': [P32, SIZE, SIZE, PU32],
        }
        for name, args in signatures.items():
            fn = getattr(self.library, name)
            fn.argtypes, fn.restype = args, INT
        self.calls = {}

    def call(self, name, *args):
        if self._closed:
            raise RuntimeError('CPU library closed')
        result = getattr(self.library, name)(*args)
        self.calls[name] = self.calls.get(name, 0) + 1
        if result:
            raise ValueError(f'C operator {name} rejected argument/range (local code {result})')

    def close(self):
        if not self._closed:
            import _ctypes
            handle = self.library._handle
            self.library = None
            self._closed = True
            if os.name == 'nt':
                _ctypes.FreeLibrary(handle)
            else:
                _ctypes.dlclose(handle)
            self._temp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def round_shift(self, value, shift):
        _integer(value, -(1 << 63), (1 << 63) - 1)
        _integer(shift, 31, 62)
        out = I64()
        self.call('npu_round_shift', value, shift, c.byref(out))
        return out.value

    def saturate(self, value):
        _integer(value, -(1 << 63), (1 << 63) - 1)
        out = I8()
        self.call('npu_sat8', value, c.byref(out))
        return out.value

    def bias_add(self, raw, bias):
        rows, cols, flat = _matrix(raw)
        source = _array(flat, I32, -(1 << 31), (1 << 31) - 1)
        bb = _array(bias, I32, -(1 << 31), (1 << 31) - 1, cols)
        out = (I32 * len(flat))()
        self.call('npu_bias', source, rows, cols, bb, out)
        return [list(out[i * cols:(i + 1) * cols]) for i in range(rows)]

    def requantize(self, values, multiplier, shift):
        rows, cols, flat = _matrix(values)
        _integer(multiplier, 1 << 30, (1 << 31) - 1)
        _integer(shift, 31, 62)
        source = _array(flat, I32, -(1 << 31), (1 << 31) - 1)
        rr, qq = (I32 * len(flat))(), (I8 * len(flat))()
        self.call('npu_requant', source, len(flat), multiplier, shift, rr, qq)
        return ([list(rr[i * cols:(i + 1) * cols]) for i in range(rows)],
                [list(qq[i * cols:(i + 1) * cols]) for i in range(rows)])

    def _unary(self, name, data, unsigned=False):
        source = _array(data, U8 if unsigned else I8, 0 if unsigned else -128, 255 if unsigned else 127)
        out = (I8 * len(data))()
        self.call(name, source, len(data), out)
        return list(out)

    def relu(self, data): return self._unary('npu_relu', data)
    def pixels_to_int8(self, data): return self._unary('npu_pixels', data, unsigned=True)
    def copy(self, data): return self._unary('npu_copy_i8', data)

    def im2col(self, data, h, w, cin, kh=3, kw=3):
        for value in (h, w, cin, kh, kw):
            _integer(value, 1, 4096)
        if kh > h or kw > w:
            raise ValueError('kernel exceeds input')
        source = _array(data, I8, -128, 127, h * w * cin)
        rows, cols = (h - kh + 1) * (w - kw + 1), kh * kw * cin
        out = (I8 * (rows * cols))()
        self.call('npu_im2col', source, len(data), h, w, cin, kh, kw, out, len(out))
        return [list(out[i * cols:(i + 1) * cols]) for i in range(rows)]

    def weights_to_matrix(self, data, cout, kh, kw, cin):
        for value in (cout, kh, kw, cin):
            _integer(value, 1, 4096)
        k = kh * kw * cin
        source = _array(data, I8, -128, 127, cout * k)
        out = (I8 * len(data))()
        self.call('npu_weight_matrix', source, len(data), cout, kh, kw, cin, out)
        return [list(out[i * cout:(i + 1) * cout]) for i in range(k)]

    def pool2(self, data, h, w, channels):
        _integer(h, 2, 4096); _integer(w, 2, 4096); _integer(channels, 1, 4096)
        source = _array(data, I8, -128, 127, h * w * channels)
        out = (I8 * ((h // 2) * (w // 2) * channels))()
        self.call('npu_pool2', source, len(data), h, w, channels, out, len(out))
        return list(out)

    def argmax(self, data):
        rows, cols, flat = _matrix(data)
        source = _array(flat, I32, -(1 << 31), (1 << 31) - 1)
        out = (U32 * rows)()
        self.call('npu_argmax', source, rows, cols, out)
        return list(out)
