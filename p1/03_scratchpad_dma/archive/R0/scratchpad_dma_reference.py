"""P1-03 V0 reference: packed INT8 GEMM tiles, AXI burst plans and INT32 result layout.

Pure Python standard library. Architecture assumptions:
D=8, K_TILE=64, row-major outer output tiles (m_tile then n_tile),
per-output-tile/per-K-chunk A[k][row_lane] and B[k][col_lane] packing,
fixed-size zero-padded 512-byte A and B chunks, 256-byte C tiles,
64-bit aligned DDR addresses and max 16-beat AXI INCR bursts.

This is a functional/transaction PLAN, not an RTL or cycle-accurate AXI model.
"""
from dataclasses import dataclass
import random
import struct
import unittest

D = 8
K_TILE = 64
AXI_BEAT_BYTES = 8
MAX_BURST_BEATS = 16
MAX_K = 4096
MAX_ADDR_EXCLUSIVE = 1 << 64


def positive_integer(name, x):
    if type(x) is not int or x < 1:
        raise ValueError(f"{name} must be a positive built-in integer")


def validate_matrix(a, b):
    if not isinstance(a, (list, tuple)) or not a or not isinstance(b, (list, tuple)) or not b:
        raise ValueError("A and B must be nonempty 2D sequences")
    if not isinstance(a[0], (list, tuple)) or not a[0]:
        raise ValueError("A must have columns")
    if not isinstance(b[0], (list, tuple)) or not b[0]:
        raise ValueError("B must have columns")
    m, k, n = len(a), len(a[0]), len(b[0])
    if k > MAX_K or len(b) != k:
        raise ValueError("invalid K or incompatible matrices")
    for label, matrix, width in (("A", a, k), ("B", b, n)):
        for row in matrix:
            if not isinstance(row, (list, tuple)) or len(row) != width:
                raise ValueError(f"invalid {label} shape")
            for value in row:
                if type(value) is not int or not -128 <= value <= 127:
                    raise ValueError(f"invalid {label} signed INT8 element")
    return m, n, k


def dimensions(m, n, k):
    for key, value in (("M", m), ("N", n), ("K", k)):
        positive_integer(key, value)
    if k > MAX_K:
        raise ValueError("K must be <= 4096")
    return m, n, k


def shapes(m, n, k):
    dimensions(m, n, k)
    mt = (m + D - 1) // D
    nt = (n + D - 1) // D
    kt = (k + K_TILE - 1) // K_TILE
    tiles = mt * nt
    return {"m_tiles": mt, "n_tiles": nt, "k_chunks": kt,
            "output_tiles": tiles, "a_size": tiles * kt * D * K_TILE,
            "b_size": tiles * kt * D * K_TILE,
            "c_size": tiles * D * D * 4}


def _signed_byte(value):
    return value & 255


def _read_signed_byte(x):
    return x if x < 128 else x - 256


def pack_operands(a, b):
    """Return packed A and B DDR images. A repeats across N tiles, B across M tiles."""
    m, n, k = validate_matrix(a, b)
    pa = bytearray()
    pb = bytearray()
    for m0 in range(0, m, D):
        for n0 in range(0, n, D):
            for k0 in range(0, k, K_TILE):
                for kk in range(K_TILE):
                    for i in range(D):
                        valid = m0+i < m and k0+kk < k
                        pa.append(_signed_byte(a[m0+i][k0+kk]) if valid else 0)
                    for j in range(D):
                        valid = n0+j < n and k0+kk < k
                        pb.append(_signed_byte(b[k0+kk][n0+j]) if valid else 0)
    expected = shapes(m, n, k)
    if len(pa) != expected['a_size'] or len(pb) != expected['b_size']:
        raise RuntimeError("internal packing length error")
    return bytes(pa), bytes(pb)


def compute_packed_gemm(pa, pb, m, n, k):
    """Functional packed-memory compute with an INT32 PE accumulator per output lane."""
    s = shapes(m, n, k)
    if not isinstance(pa, bytes) or len(pa) != s['a_size']:
        raise ValueError("invalid packed A size/type")
    if not isinstance(pb, bytes) or len(pb) != s['b_size']:
        raise ValueError("invalid packed B size/type")
    c = bytearray()
    nchunks = s['k_chunks']
    for tile in range(s['output_tiles']):
        accum = [[0 for _ in range(D)] for _ in range(D)]
        for chunk in range(nchunks):
            start = (tile * nchunks + chunk) * D * K_TILE
            for kk in range(K_TILE):
                va = [_read_signed_byte(pa[start + kk*D + i]) for i in range(D)]
                vb = [_read_signed_byte(pb[start + kk*D + j]) for j in range(D)]
                for i in range(D):
                    for j in range(D):
                        accum[i][j] += va[i] * vb[j]
        for row in accum:
            for value in row:
                if not -(1 << 31) <= value < (1 << 31):
                    raise ValueError("INT32 overflow")
                c.extend(struct.pack('<i', value))
    return bytes(c)


def unpack_outputs(packed_c, m, n, k):
    s = shapes(m, n, k)
    if not isinstance(packed_c, bytes) or len(packed_c) != s['c_size']:
        raise ValueError("invalid output byte size/type")
    result = [[0] * n for _ in range(m)]
    for mi in range(s['m_tiles']):
        for ni in range(s['n_tiles']):
            tile = mi * s['n_tiles'] + ni
            for i in range(D):
                for j in range(D):
                    value = struct.unpack_from('<i', packed_c, tile*D*D*4 + (i*D+j)*4)[0]
                    if mi*D+i < m and ni*D+j < n:
                        result[mi*D+i][ni*D+j] = value
                    elif value != 0:
                        raise ValueError("nonzero padded output lane")
    return result


def matmul_golden(a, b):
    m, n, k = validate_matrix(a, b)
    return [[sum(a[i][q] * b[q][j] for q in range(k)) for j in range(n)] for i in range(m)]


@dataclass(frozen=True)
class Burst:
    addr: int
    beats: int

    @property
    def byte_count(self):
        return self.beats * AXI_BEAT_BYTES


def bursts(start, byte_count):
    """Split an aligned transaction into <=16-beat, non-4KiB-crossing AXI INCR bursts."""
    if type(start) is not int or start < 0 or start >= MAX_ADDR_EXCLUSIVE:
        raise ValueError("invalid 64-bit start address")
    positive_integer('byte_count', byte_count)
    if start % AXI_BEAT_BYTES or byte_count % AXI_BEAT_BYTES:
        raise ValueError("address and length must be AXI beat-aligned")
    if start + byte_count > MAX_ADDR_EXCLUSIVE:
        raise ValueError("address overflow")
    result = []
    cursor = start
    end = start + byte_count
    while cursor < end:
        until_page = 4096 - (cursor % 4096)
        portion = min(end - cursor, until_page, MAX_BURST_BEATS * AXI_BEAT_BYTES)
        result.append(Burst(cursor, portion // AXI_BEAT_BYTES))
        cursor += portion
    return result


@dataclass(frozen=True)
class Transfer:
    kind: str
    tile: int
    chunk: int
    addr: int
    size: int
    local_buffer: str


def dma_plan(m, n, k, a_base, b_base, c_base):
    """Serial LOAD_A, LOAD_B, COMPUTE, ... then COLLECT/WRITE_C plan."""
    s = shapes(m, n, k)
    spans = []
    for label, addr, size in (("A", a_base, s['a_size']), ("B", b_base, s['b_size']),
                              ("C", c_base, s['c_size'])):
        if type(addr) is not int or addr < 0 or addr % AXI_BEAT_BYTES or addr+size > MAX_ADDR_EXCLUSIVE:
            raise ValueError(f"invalid {label} base/range")
        spans.append((addr, addr+size, label))
    for i in range(3):
        for j in range(i+1, 3):
            if max(spans[i][0], spans[j][0]) < min(spans[i][1], spans[j][1]):
                raise ValueError("DDR packed buffer regions overlap")
    actions = []
    for tile in range(s['output_tiles']):
        for chunk in range(s['k_chunks']):
            byte_offset = (tile*s['k_chunks']+chunk)*D*K_TILE
            actions.append(Transfer('READ_A', tile, chunk, a_base+byte_offset, D*K_TILE, 'A_SPM'))
            actions.append(Transfer('READ_B', tile, chunk, b_base+byte_offset, D*K_TILE, 'B_SPM'))
            actions.append(Transfer('COMPUTE', tile, chunk, -1, 0, 'PE_LOCAL_ACC'))
        actions.append(Transfer('COLLECT', tile, -1, -1, D*D*4, 'C_SPM'))
        actions.append(Transfer('WRITE_C', tile, -1, c_base+tile*D*D*4, D*D*4, 'C_SPM'))
    for action in actions:
        if action.kind.startswith('READ_') or action.kind.startswith('WRITE_'):
            bursts(action.addr, action.size)
    return actions


def memory_data_bytes(actions):
    return sum(x.size for x in actions if x.kind in ('READ_A', 'READ_B', 'WRITE_C'))


class P103Tests(unittest.TestCase):
    def check(self, m, n, k):
        rng = random.Random(11*m+7*n+k)
        a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(m)]
        b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
        pa, pb = pack_operands(a, b)
        got_c = compute_packed_gemm(pa, pb, m, n, k)
        self.assertEqual(unpack_outputs(got_c, m, n, k), matmul_golden(a, b))
        plan = dma_plan(m, n, k, 0x100000, 0x400000, 0x700000)
        s = shapes(m, n, k)
        self.assertEqual(memory_data_bytes(plan), s['a_size']+s['b_size']+s['c_size'])
        return pa, pb, got_c, plan

    def test_1x1_k1(self): self.check(1, 1, 1)
    def test_8x8_k64(self): self.check(8, 8, 64)
    def test_1x10_k1352(self): self.check(1, 10, 1352)
    def test_17x19_k21(self): self.check(17, 19, 21)
    def test_random_small_1(self): self.check(9, 1, 7)
    def test_random_small_2(self): self.check(3, 5, 131)

    def test_extreme_k4096(self):
        a = [[-128]*4096]
        b = [[-128] for _ in range(4096)]
        pa, pb = pack_operands(a, b)
        out = compute_packed_gemm(pa, pb, 1, 1, 4096)
        self.assertEqual(unpack_outputs(out, 1, 1, 4096), [[67108864]])

    def test_alignment_padding_signed(self):
        a = [[-128, 127, 3]]
        b = [[-7], [2], [-1]]
        pa, pb = pack_operands(a, b)
        self.assertEqual(list(pa[:8]), [128,0,0,0,0,0,0,0])
        self.assertEqual(list(pa[8:16]), [127,0,0,0,0,0,0,0])
        self.assertEqual(list(pb[:8]), [249,0,0,0,0,0,0,0])
        self.assertEqual(pa[3*8:], bytes(512-24))
        c = compute_packed_gemm(pa, pb, 1, 1, 3)
        self.assertEqual(unpack_outputs(c, 1, 1, 3), [[-128*-7+127*2+3*-1]])
        self.assertEqual(c[4:], bytes(256-4))

    def test_packing_traffic_1x10(self):
        s = shapes(1, 10, 1352)
        self.assertEqual((s['output_tiles'], s['k_chunks']), (2, 22))
        self.assertEqual((s['a_size'], s['b_size'], s['c_size']), (22528,22528,512))
        actions = dma_plan(1, 10, 1352, 0x100000, 0x200000, 0x300000)
        self.assertEqual((len([x for x in actions if x.kind=='READ_A']),len([x for x in actions if x.kind=='WRITE_C'])),(44,2))
        self.assertEqual(memory_data_bytes(actions), 45568)
        self.assertEqual(45568 // AXI_BEAT_BYTES, 5696)

    def test_burst_unaligned_reject(self):
        for start,count in ((3,8),(0,7),(-1,8),(0,0),(1<<64,8),((1<<64)-8,16)):
            with self.subTest(start=start,count=count), self.assertRaises(ValueError):
                bursts(start,count)

    def test_burst_four_k_boundary(self):
        bs = bursts(0xff8, 512)
        self.assertEqual(bs[0], Burst(0xff8, 1))
        self.assertEqual(sum(x.byte_count for x in bs),512)
        for b in bs:
            self.assertLessEqual(b.beats,16)
            self.assertEqual(b.addr // 4096,(b.addr+b.byte_count-1)//4096)

    def test_bursts_16_beat_cap(self):
        bs = bursts(0x1000,512)
        self.assertEqual([x.beats for x in bs], [16,16,16,16])

    def test_reject_float_bool_out_of_range(self):
        for inval in (0.5,200,-129,True,None,'-1'):
            with self.subTest(inval=inval), self.assertRaises(ValueError):
                pack_operands([[inval]], [[1]])

    def test_reject_bad_shapes_and_k(self):
        for a,b in (([],[[1]]),([[1]],[]),([[1,2]],[[1]]),([[1]],[[1],[2]]),
                    ([[1],[2,3]],[[1]])):
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                pack_operands(a,b)
        with self.assertRaises(ValueError):
            shapes(1,1,4097)
        with self.assertRaises(ValueError):
            shapes(True,1,1)

    def test_reject_ddr_overlap(self):
        with self.assertRaises(ValueError):
            dma_plan(8,8,64,0x1000,0x1100,0x3000)

    def test_reject_ddr_alignment(self):
        with self.assertRaises(ValueError):
            dma_plan(1,1,1,0x1001,0x2000,0x3000)

    def test_transfer_plan_order_and_layout(self):
        x=dma_plan(1,1,65,0x1000,0x2000,0x3000)
        self.assertEqual([e.kind for e in x], ['READ_A','READ_B','COMPUTE','READ_A','READ_B','COMPUTE','COLLECT','WRITE_C'])
        self.assertEqual([e.addr for e in x if e.kind=='READ_A'],[0x1000,0x1200])
        self.assertEqual(x[-1].addr,0x3000)

    def test_reject_corrupt_packed_outputs(self):
        with self.assertRaises(ValueError):
            unpack_outputs(bytes(255),1,1,1)
        buf=bytearray(256)
        buf[4]=1
        with self.assertRaises(ValueError):
            unpack_outputs(bytes(buf),1,1,1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
