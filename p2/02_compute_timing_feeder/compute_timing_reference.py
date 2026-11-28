"""P2-02 R1: edge-stepped, valid-K, output-stationary compute contract.

One-cycle A/B RAM read, bounded lane-skew registers, tagged PE forwarding,
global CE freeze, drained chunks and 32 ideal collector writes. Not RTL/AXI.
Standalone math permits arbitrary positive M/N; controller limits live in P2-01.
"""
from dataclasses import dataclass
import struct

D, K_TILE, K_MAX = 8, 64, 4096


def _int(name, value, lo=1, hi=None):
    if type(value) is not int or value < lo or (hi is not None and value > hi):
        raise ValueError(f'{name} invalid')


def _validate(a, b):
    if not isinstance(a, (list, tuple)) or not a or not isinstance(b, (list, tuple)) or not b:
        raise ValueError('nonempty matrices required')
    if not isinstance(a[0], (list, tuple)) or not a[0] or not isinstance(b[0], (list, tuple)) or not b[0]:
        raise ValueError('2-D matrices required')
    m, k, n = len(a), len(a[0]), len(b[0])
    _int('K', k, 1, K_MAX)
    if len(b) != k:
        raise ValueError('shape mismatch')
    for tag, matrix, width in (('A', a, k), ('B', b, n)):
        for row in matrix:
            if not isinstance(row, (list, tuple)) or len(row) != width:
                raise ValueError(tag + ' ragged')
            if any(type(v) is not int or not -128 <= v <= 127 for v in row):
                raise ValueError(tag + ' not signed INT8')
    return m, n, k


def golden(a, b):
    m, n, k = _validate(a, b)
    return [[sum(a[i][q] * b[q][j] for q in range(k)) for j in range(n)] for i in range(m)]


def _packed(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) != 512:
        raise ValueError('packed tile must be 512 bytes or bytearray')
    return bytes(data)


def _stalls(ticks, wave_cycles):
    """Logical wave tick -> count of frozen wall-clock edges before that tick."""
    if isinstance(ticks, (set, frozenset)):
        pairs = ((tick, 1) for tick in ticks)
    elif isinstance(ticks, dict):
        pairs = ticks.items()
    else:
        raise ValueError('stalls must be a set/frozenset or tick-to-duration dict')
    result = {}
    for tick, duration in pairs:
        _int('stall tick', tick, 0, wave_cycles - 1)
        _int('stall duration', duration)
        result[tick] = duration
    return result


def validate_stall_map(stall_by_chunk, m, n, k):
    if stall_by_chunk is None:
        return {}
    if not isinstance(stall_by_chunk, dict):
        raise ValueError('stall_by_chunk must be dict')
    tiles, chunks = ((m + 7) // 8) * ((n + 7) // 8), (k + 63) // 64
    result = {}
    for key, ticks in stall_by_chunk.items():
        if not isinstance(key, tuple) or len(key) != 2:
            raise ValueError('stall key must be (tile, chunk)')
        tile, chunk = key
        _int('stall tile', tile, 0, tiles - 1)
        _int('stall chunk', chunk, 0, chunks - 1)
        result[key] = _stalls(ticks, min(64, k - chunk * 64) + 14)
    return result


@dataclass(frozen=True)
class ChunkInfo:
    valid_k: int
    cycles_prime: int
    cycles_wave: int
    cycles_stall: int
    read_a_words: int
    read_b_words: int
    useful_macs: int


@dataclass(frozen=True)
class Operand:
    k: int
    value: int


@dataclass(frozen=True)
class EdgeInfo:
    phase: str
    logical_tick: int
    ce: bool
    macs: int
    reads_a: int
    reads_b: int


class SyncTileRAM:
    """One read port; request before edge, response after next enabled tick.

    RAM is initialized by a completed LOAD, immutable during COMPUTE.
    CE gates this contract's read port and response register together.
    """
    def __init__(self, word_bytes):
        packed = _packed(word_bytes)
        self.words = tuple(tuple(x if x < 128 else x - 256 for x in packed[i*8:i*8+8]) for i in range(64))
        self.pending = None
        self.ready = None
        self.read_count = 0

    def request(self, index):
        _int('word_index', index, 0, 63)
        if self.pending is not None or self.ready is not None:
            raise ValueError('read port busy')
        self.pending = index

    def tick(self, ce=True):
        if type(ce) is not bool:
            raise ValueError('CE must be bool')
        if not ce:
            return
        if self.pending is not None:
            if self.ready is not None:
                raise ValueError('consumer did not accept data')
            self.ready = self.words[self.pending]
            self.pending = None
            self.read_count += 1

    def take(self):
        if self.ready is None:
            raise ValueError('no synchronous RAM response')
        word, self.ready = self.ready, None
        return word

    def state(self):
        return self.pending, self.ready, self.read_count


class TileWave:
    """One output tile: clear once, sequential chunks, one final collect.

    begin_chunk()/step() expose real frozen edges; run_chunk() drives them.
    Creation accounts for one local clear cycle charged to first READ_A.
    """
    def __init__(self, rows, cols):
        _int('rows', rows, 1, 8)
        _int('cols', cols, 1, 8)
        self.rows, self.cols = rows, cols
        self.acc = [[0] * 8 for _ in range(8)]
        self.total_cycles = 1
        self.total_mac = 0
        self.total_k = 0
        self.chunk_info = []
        self.collector_writes = []
        self.phase = 'EMPTY'
        self.wave_tick = 0

    def begin_chunk(self, a_packed, b_packed, valid_k):
        _int('valid_k', valid_k, 1, 64)
        aram, bram = SyncTileRAM(a_packed), SyncTileRAM(b_packed)
        if self.phase not in ('EMPTY', 'CHUNK_DONE'):
            raise ValueError('chunk requires idle, uncollected tile')
        if self.chunk_info and self.chunk_info[-1].valid_k != 64:
            raise ValueError('a short K chunk must be the last chunk')
        if self.total_k + valid_k > K_MAX:
            raise ValueError('cumulative K exceeds 4096')
        self.aram, self.bram, self.valid_k = aram, bram, valid_k
        self.a_pipe = [[None] * 8 for _ in range(8)]
        self.b_pipe = [[None] * 8 for _ in range(8)]
        self.a_skew = [[None] * i for i in range(8)]
        self.b_skew = [[None] * j for j in range(8)]
        self.wave_tick = self.chunk_stalls = self.chunk_macs = 0
        self.aram.request(0)
        self.bram.request(0)
        self.phase = 'PRIME'

    def pipeline_state(self):
        """Immutable snapshot of datapath/valid/read state; excludes wall counters."""
        matrix = lambda rows: tuple(tuple(row) for row in rows)
        return (self.phase, self.wave_tick, matrix(self.acc), matrix(self.a_pipe),
                matrix(self.b_pipe), matrix(self.a_skew), matrix(self.b_skew),
                self.aram.state(), self.bram.state(), self.chunk_macs)

    @staticmethod
    def _skew(delays, word, valid_lanes, logical_k):
        boundary = []
        for lane, delay in enumerate(delays):
            token = Operand(logical_k, word[lane]) if word is not None and lane < valid_lanes else None
            if delay:
                boundary.append(delay.pop(0))
                delay.append(token)
            else:
                boundary.append(token)
        return boundary

    def step(self, ce=True):
        if type(ce) is not bool:
            raise ValueError('CE must be bool')
        if self.phase not in ('PRIME', 'WAVE'):
            raise ValueError('no active chunk')
        phase, tick = self.phase, self.wave_tick
        self.total_cycles += 1
        if not ce:
            self.aram.tick(False)
            self.bram.tick(False)
            self.chunk_stalls += 1
            return EdgeInfo(phase, tick, False, 0, 0, 0)
        if phase == 'PRIME':
            self.aram.tick()
            self.bram.tick()
            self.phase = 'WAVE'
            return EdgeInfo(phase, tick, True, 0, 1, 1)
        aw = self.aram.take() if tick < self.valid_k else None
        bw = self.bram.take() if tick < self.valid_k else None
        a_edge = self._skew(self.a_skew, aw, self.rows, tick)
        b_edge = self._skew(self.b_skew, bw, self.cols, tick)
        next_a = [[None] * 8 for _ in range(8)]
        next_b = [[None] * 8 for _ in range(8)]
        macs = 0
        for i in range(8):
            for j in range(8):
                av = a_edge[i] if j == 0 else self.a_pipe[i][j-1]
                bv = b_edge[j] if i == 0 else self.b_pipe[i-1][j]
                next_a[i][j], next_b[i][j] = av, bv
                if i < self.rows and j < self.cols and av is not None and bv is not None:
                    if av.k != bv.k:
                        raise RuntimeError('misaligned K operands')
                    self.acc[i][j] += av.value * bv.value
                    macs += 1
        self.a_pipe, self.b_pipe = next_a, next_b
        self.chunk_macs += macs
        self.total_mac += macs
        reads = int(tick + 1 < self.valid_k)
        if reads:
            self.aram.request(tick + 1)
            self.bram.request(tick + 1)
            # Request presented before this edge; response held for next step.
            self.aram.tick()
            self.bram.tick()
        self.wave_tick += 1
        if self.wave_tick == self.valid_k + 14:
            if self.chunk_macs != self.rows * self.cols * self.valid_k:
                raise RuntimeError('MAC schedule mismatch')
            if self.aram.read_count != self.valid_k or self.bram.read_count != self.valid_k:
                raise RuntimeError('unexpected SRAM read count')
            self.total_k += self.valid_k
            self.chunk_info.append(ChunkInfo(self.valid_k, 1, self.wave_tick, self.chunk_stalls,
                                           self.aram.read_count, self.bram.read_count, self.chunk_macs))
            self.phase = 'CHUNK_DONE'
        return EdgeInfo(phase, tick, True, macs, reads, reads)

    def run_chunk(self, a_packed, b_packed, valid_k, stall_ticks=frozenset()):
        _int('valid_k', valid_k, 1, 64)
        stalls = _stalls(stall_ticks, valid_k + 14)
        self.begin_chunk(a_packed, b_packed, valid_k)
        self.step()  # PRIME
        while self.phase == 'WAVE':
            for _ in range(stalls.get(self.wave_tick, 0)):
                self.step(False)
            self.step()

    def collect_packed(self):
        if self.phase != 'CHUNK_DONE':
            raise ValueError('collect requires a completed, uncollected tile')
        flat = [self.acc[i][j] if i < self.rows and j < self.cols else 0 for i in range(8) for j in range(8)]
        self.collector_writes = [(addr, struct.pack('<ii', flat[2*addr], flat[2*addr+1])) for addr in range(32)]
        self.total_cycles += 32
        self.phase = 'COLLECTED'
        return b''.join(word for _, word in self.collector_writes)


def _pack_validated(a, b, m, n, k, m0, n0, k0):
    ap, bp = bytearray(512), bytearray(512)
    for kk in range(min(64, k - k0)):
        for i in range(8):
            if m0 + i < m:
                ap[kk*8+i] = a[m0+i][k0+kk] & 255
        for j in range(8):
            if n0 + j < n:
                bp[kk*8+j] = b[k0+kk][n0+j] & 255
    return bytes(ap), bytes(bp)


def _pack_chunk(a, b, m0, n0, k0, k):
    m, n, actual_k = _validate(a, b)
    for name, value, maximum, step in (('m0', m0, m-1, 8), ('n0', n0, n-1, 8), ('k0', k0, actual_k-1, 64)):
        _int(name, value, 0, maximum)
        if value % step:
            raise ValueError('unaligned tile/chunk origin')
    if type(k) is not int or k != actual_k:
        raise ValueError('K does not match operands')
    return _pack_validated(a, b, m, n, k, m0, n0, k0)


def run_gemm(a, b, stall_by_chunk=None):
    """Return logical C, internal cycles, chunk accounting; exclude DMA/CSR."""
    m, n, k = _validate(a, b)
    stalls = validate_stall_map(stall_by_chunk, m, n, k)
    output = [[0] * n for _ in range(m)]
    total, chunks, tile_idx = 0, [], 0
    for m0 in range(0, m, 8):
        for n0 in range(0, n, 8):
            rows, cols = min(8, m-m0), min(8, n-n0)
            tile = TileWave(rows, cols)
            for ch, k0 in enumerate(range(0, k, 64)):
                ka, kb = _pack_validated(a, b, m, n, k, m0, n0, k0)
                tile.run_chunk(ka, kb, min(64, k-k0), stalls.get((tile_idx, ch), {}))
            values = struct.unpack('<64i', tile.collect_packed())
            for i in range(rows):
                for j in range(cols):
                    output[m0+i][n0+j] = values[8*i+j]
            total += tile.total_cycles
            chunks.extend(tile.chunk_info)
            tile_idx += 1
    return output, total, chunks


def expected_cycles(m, n, k, stall_count=0):
    for name, value in (('M', m), ('N', n), ('K', k)):
        _int(name, value)
    _int('stall_count', stall_count, 0)
    if k > K_MAX:
        raise ValueError('K out of range')
    return ((m+7)//8) * ((n+7)//8) * (33 + k + 15*((k+63)//64)) + stall_count
