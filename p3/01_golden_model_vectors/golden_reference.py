"""Independent V0 mathematical/serialization oracle, never a FSM or DMA engine.

Only Python standard library imports. No P0/P1/P2 source is imported here.
Logical GEMM uses dot products; packing uses explicit byte-offset equations.
"""
from dataclasses import dataclass
from enum import IntEnum
import struct

D, K_TILE, MAX_K = 8, 64, 4096
U64 = 1 << 64


def integer(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} must be an integer in [{low}, {high}] (not bool)')
    return value


def matrix_shape(matrix, name, low, high):
    if not isinstance(matrix, (list, tuple)) or not matrix:
        raise ValueError(f'{name} must be a nonempty rectangular matrix')
    if not isinstance(matrix[0], (list, tuple)) or not matrix[0]:
        raise ValueError(f'{name} must have columns')
    width = len(matrix[0])
    for row in matrix:
        if not isinstance(row, (list, tuple)) or len(row) != width:
            raise ValueError(f'{name} is ragged')
        for value in row:
            integer(value, name, low, high)
    return len(matrix), width


def dimensions(m, n, k):
    integer(m, 'M', 1, U64 - 1)
    integer(n, 'N', 1, U64 - 1)
    integer(k, 'K', 1, MAX_K)
    return (m + 7) // 8, (n + 7) // 8, (k + 63) // 64


def validate_matrices(a, b):
    m, k = matrix_shape(a, 'A', -128, 127)
    kb, n = matrix_shape(b, 'B', -128, 127)
    if k != kb:
        raise ValueError('A columns must equal B rows')
    dimensions(m, n, k)
    return m, n, k


def gemm(a, b):
    """Exact dot-product oracle; no bias, quantization, wrap or saturation."""
    m, n, k = validate_matrices(a, b)
    columns = tuple(zip(*b))
    return [[sum(x * y for x, y in zip(row, col)) for col in columns] for row in a]


def sizes(m, n, k):
    mt, nt, q = dimensions(m, n, k)
    t = mt * nt
    return {'m_tiles': mt, 'n_tiles': nt, 'k_chunks': q, 'output_tiles': t,
            'a_bytes': t * q * 512, 'b_bytes': t * q * 512,
            'c_bytes': t * 256, 'action_count': t * (3 * q + 2)}


def pack_operands(a, b, *, padding=0):
    """padding is a byte value for INVALID lanes only; zero is canonical."""
    m, n, k = validate_matrices(a, b)
    integer(padding, 'padding byte', 0, 255)
    s = sizes(m, n, k)
    pa, pb = bytearray([padding]) * s['a_bytes'], bytearray([padding]) * s['b_bytes']
    for i, row in enumerate(a):
        for q, value in enumerate(row):
            # A is duplicated over all output-column tiles.
            for nj in range(s['n_tiles']):
                tile = (i // 8) * s['n_tiles'] + nj
                offset = (tile * s['k_chunks'] + q // 64) * 512 + (q % 64) * 8 + i % 8
                pa[offset] = value & 255
    for q, row in enumerate(b):
        for j, value in enumerate(row):
            # B is duplicated over all output-row tiles.
            for mi in range(s['m_tiles']):
                tile = mi * s['n_tiles'] + j // 8
                offset = (tile * s['k_chunks'] + q // 64) * 512 + (q % 64) * 8 + j % 8
                pb[offset] = value & 255
    return bytes(pa), bytes(pb)


def pack_c(c, m, n, k):
    s = sizes(m, n, k)
    if matrix_shape(c, 'C', -(1 << 31), (1 << 31) - 1) != (m, n):
        raise ValueError('C dimensions do not match')
    data = bytearray(s['c_bytes'])
    for i, row in enumerate(c):
        for j, value in enumerate(row):
            tile = (i // 8) * s['n_tiles'] + j // 8
            struct.pack_into('<i', data, tile * 256 + ((i % 8) * 8 + j % 8) * 4, value)
    return bytes(data)


def unpack_c(data, m, n, k):
    s = sizes(m, n, k)
    if type(data) is not bytes or len(data) != s['c_bytes']:
        raise ValueError('C must be exact-length packed bytes')
    result = [[0] * n for _ in range(m)]
    for tile in range(s['output_tiles']):
        mi, nj = divmod(tile, s['n_tiles'])
        for lane in range(64):
            i, j = mi * 8 + lane // 8, nj * 8 + lane % 8
            value = struct.unpack_from('<i', data, tile * 256 + lane * 4)[0]
            if i < m and j < n:
                result[i][j] = value
            elif value:
                raise ValueError('C padding must be zero')
    return result


def logical_i8(matrix):
    matrix_shape(matrix, 'INT8 matrix', -128, 127)
    return bytes(value & 255 for row in matrix for value in row)


def logical_i32(matrix):
    matrix_shape(matrix, 'INT32 matrix', -(1 << 31), (1 << 31) - 1)
    return b''.join(struct.pack('<i', value) for row in matrix for value in row)


class Error(IntEnum):
    NONE = 0
    BAD_DIM = 1
    BAD_ALIGN = 2
    ADDRESS_OVERFLOW = 3
    ADDRESS_OVERLAP = 4
    DMA_ADDRESS_RANGE = 9


@dataclass(frozen=True)
class Job:
    m: int
    n: int
    k: int
    a_base: int
    b_base: int
    c_base: int


def validate_job(job, regions, address_bits=64):
    """Pure request-validation oracle, with P1/P2 error precedence; no state."""
    if type(job) is not Job:
        raise ValueError('expected Job')
    integer(address_bits, 'address_bits', 1, 64)
    if not isinstance(regions, (list, tuple)) or not regions:
        raise ValueError('nonempty RAM regions required')
    for region in regions:
        if not isinstance(region, (list, tuple)) or len(region) != 2:
            raise ValueError('RAM region must be (inclusive start, exclusive end)')
        lo, hi = region
        integer(lo, 'region start', 0, (1 << address_bits) - 1)
        integer(hi, 'region end', lo + 1, 1 << address_bits)
    if any(type(x) is not int or not 1 <= x <= limit
           for x, limit in ((job.m, 1024), (job.n, 256), (job.k, 4096))):
        return Error.BAD_DIM
    s = sizes(job.m, job.n, job.k)
    if s['action_count'] > 65536:
        return Error.BAD_DIM
    spans = []
    for base, size in zip((job.a_base, job.b_base, job.c_base), (s['a_bytes'], s['b_bytes'], s['c_bytes'])):
        if type(base) is not int or not 0 <= base < U64:
            return Error.ADDRESS_OVERFLOW
        if base % 8:
            return Error.BAD_ALIGN
        if base + size > U64:
            return Error.ADDRESS_OVERFLOW
        spans.append((base, base + size))
    if any(max(a[0], b[0]) < min(a[1], b[1]) for i, a in enumerate(spans) for b in spans[i + 1:]):
        return Error.ADDRESS_OVERLAP
    if any(not any(lo <= start and end <= hi for lo, hi in regions) for start, end in spans):
        return Error.DMA_ADDRESS_RANGE
    return Error.NONE


def burst_plan(address, length):
    integer(address, 'burst address', 0, U64 - 1)
    integer(length, 'transfer length', 1, U64)
    if address % 8 or length % 8 or address + length > U64:
        raise ValueError('transfer alignment/overflow')
    bursts = []
    while length:
        count = min(length, 128, 4096 - address % 4096)
        bursts.append({'addr': address, 'beats': count // 8, 'size': 3, 'len': count // 8 - 1, 'burst': 'INCR'})
        address, length = address + count, length - count
    return bursts


def expected_actions(job, regions, *, job_id=1, address_bits=64):
    """Expected transaction description ONLY; never issues/accepts/completes work."""
    integer(job_id, 'job_id', 0, (1 << 32) - 1)
    error = validate_job(job, regions, address_bits)
    if error:
        raise ValueError(f'invalid job: {error.name}')
    s = sizes(job.m, job.n, job.k)
    actions = []
    for tile in range(s['output_tiles']):
        mi, ni = divmod(tile, s['n_tiles'])
        for op in range(3 * s['k_chunks'] + 2):
            chunk = op // 3 if op < 3 * s['k_chunks'] else None
            kind = op % 3 if chunk is not None else 3 + op - 3 * s['k_chunks']
            name = ('READ_A', 'READ_B', 'COMPUTE', 'COLLECT', 'WRITE_C')[kind]
            addr = ((job.a_base if kind == 0 else job.b_base) + (tile * s['k_chunks'] + chunk) * 512
                    if kind < 2 else job.c_base + tile * 256 if kind == 4 else None)
            size = 512 if kind < 2 else 256 if kind >= 3 else 0
            actions.append({'index': len(actions), 'kind': name, 'tile': tile, 'chunk': chunk,
                            'addr': addr, 'size': size,
                            'wire': {'kind': kind, 'job_id': job_id, 'tile': tile, 'chunk': chunk or 0,
                                     'addr': addr or 0, 'byte_count': size,
                                     'm_valid': min(8, job.m - mi * 8), 'n_valid': min(8, job.n - ni * 8),
                                     'k_valid': min(64, job.k - chunk * 64) if chunk is not None else 0,
                                     'clear_acc': kind == 0 and chunk == 0,
                                     'last_k': chunk is not None and chunk == s['k_chunks'] - 1},
                            'bursts': burst_plan(addr, size) if addr is not None else []})
    return actions
