"""P1-03 V0 reference: packed INT8 GEMM tiles, AXI burst plans and INT32 result layout.

Pure Python standard library. Architecture assumptions:
D=8, K_TILE=64, row-major outer output tiles (m_tile then n_tile),
per-output-tile/per-K-chunk A[k][row_lane] and B[k][col_lane] packing,
fixed-size zero-padded 512-byte A and B chunks, 256-byte C tiles,
64-bit aligned DDR addresses and max 16-beat AXI INCR bursts.

This is a functional DDR-addressed transaction MODEL, not RTL or a cycle-accurate AXI model.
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


def validate_zero_padding(pa, pb, m, n, k):
    """Optional software-side diagnostic for canonical zero-padded DDR images.

    PE arithmetic does not depend on this check: all invalid M/N/K lanes are masked.
    """
    s = shapes(m, n, k)
    if type(pa) is not bytes or len(pa) != s['a_size']:
        raise ValueError('invalid packed A size/type')
    if type(pb) is not bytes or len(pb) != s['b_size']:
        raise ValueError('invalid packed B size/type')
    for mi in range(s['m_tiles']):
        for ni in range(s['n_tiles']):
            tile = mi * s['n_tiles'] + ni
            for ch in range(s['k_chunks']):
                offset = (tile*s['k_chunks']+ch)*D*K_TILE
                for kk in range(K_TILE):
                    valid_k = ch*K_TILE+kk < k
                    for i in range(D):
                        if not (valid_k and mi*D+i < m) and pa[offset+kk*D+i] != 0:
                            raise ValueError('nonzero packed A padding')
                    for j in range(D):
                        if not (valid_k and ni*D+j < n) and pb[offset+kk*D+j] != 0:
                            raise ValueError('nonzero packed B padding')


def _mac_chunk(acc, packed_a, packed_b, m_valid, n_valid, k_valid):
    """Apply explicit M/N/K valid masks; invalid bytes MUST NOT affect the MACs."""
    for kk in range(k_valid):
        for i in range(m_valid):
            a = _read_signed_byte(packed_a[kk*D+i])
            for j in range(n_valid):
                b = _read_signed_byte(packed_b[kk*D+j])
                acc[i][j] += a*b
    return acc


def _pack_output_tile(acc, m_valid, n_valid):
    result = bytearray()
    for i in range(D):
        for j in range(D):
            value = acc[i][j] if i < m_valid and j < n_valid else 0
            if not -(1 << 31) <= value < (1 << 31):
                raise ValueError('INT32 overflow')
            result.extend(struct.pack('<i', value))
    return bytes(result)


def compute_packed_gemm(pa, pb, m, n, k):
    """Compute fixed-size DDR tiles with explicit M/N/K valid masks.

    Nonzero *invalid* packed bytes never affect logical results. The canonical
    format still prescribes zero padding (validate_zero_padding can diagnose).
    """
    s = shapes(m, n, k)
    if type(pa) is not bytes or len(pa) != s['a_size']:
        raise ValueError('invalid packed A size/type')
    if type(pb) is not bytes or len(pb) != s['b_size']:
        raise ValueError('invalid packed B size/type')
    c = bytearray()
    for mi in range(s['m_tiles']):
        for ni in range(s['n_tiles']):
            tile = mi*s['n_tiles']+ni
            m_valid = min(D, m-mi*D)
            n_valid = min(D, n-ni*D)
            accum = [[0 for _ in range(D)] for _ in range(D)]
            for ch in range(s['k_chunks']):
                offset = (tile*s['k_chunks']+ch)*D*K_TILE
                a_chunk = pa[offset:offset+D*K_TILE]
                b_chunk = pb[offset:offset+D*K_TILE]
                k_valid = min(K_TILE, k-ch*K_TILE)
                _mac_chunk(accum, a_chunk, b_chunk, m_valid, n_valid, k_valid)
            c.extend(_pack_output_tile(accum, m_valid, n_valid))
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


class AddressedDDR:
    """Minimal byte-addressed DDR image; rejects out-of-range/misdirected writes.

    This is NOT an AXI bus functional model. It records requested byte ranges.
    """
    def __init__(self, a_base, pa, b_base, pb, c_base, c_size):
        if type(pa) is not bytes or type(pb) is not bytes:
            raise ValueError('A/B DDR payloads must be bytes')
        if type(c_size) is not int or c_size <= 0:
            raise ValueError('invalid C allocation size')
        self.regions = {
            'A': (a_base, bytearray(pa)),
            'B': (b_base, bytearray(pb)),
            'C': (c_base, bytearray([0xA5]*c_size)),
        }
        self.read_log = []
        self.write_log = []
        ranges = []
        for name, (base, data) in self.regions.items():
            if type(base) is not int or base < 0 or base % AXI_BEAT_BYTES or base+len(data) > MAX_ADDR_EXCLUSIVE:
                raise ValueError('DDR mapping invalid or unaligned')
            ranges.append((base, base+len(data)))
        for i in range(len(ranges)):
            for j in range(i+1, len(ranges)):
                if max(ranges[i][0],ranges[j][0]) < min(ranges[i][1],ranges[j][1]):
                    raise ValueError('DDR regions overlap')

    def _locate(self, addr, length):
        if type(addr) is not int or type(length) is not int or length < 1:
            raise ValueError('invalid DDR access')
        for name, (base, data) in self.regions.items():
            if base <= addr and addr+length <= base+len(data):
                return name, addr-base, data
        raise ValueError(f'DDR access outside mapped region: {addr:#x}, {length}')

    def read(self, addr, length, expected_region):
        name, offset, data = self._locate(addr,length)
        if name != expected_region:
            raise ValueError(f'DDR read wrong region: expected {expected_region}, got {name}')
        self.read_log.append((name,addr,length))
        return bytes(data[offset:offset+length])

    def write(self, addr, payload, expected_region='C'):
        if type(payload) is not bytes or not payload:
            raise ValueError('invalid DDR write payload')
        name, offset, data = self._locate(addr,len(payload))
        if name != expected_region:
            raise ValueError(f'DDR write wrong region: expected {expected_region}, got {name}')
        data[offset:offset+len(payload)] = payload
        self.write_log.append((name,addr,len(payload)))

    def image(self, name):
        if name not in self.regions:
            raise ValueError('unknown DDR region')
        return bytes(self.regions[name][1])


def _expected_transfers(m, n, k, a_base, b_base, c_base):
    """Independent specification-side trace; does not call dma_plan()."""
    s = shapes(m,n,k)
    expected = []
    for tile in range(s['output_tiles']):
        for ch in range(s['k_chunks']):
            off = (tile*s['k_chunks']+ch)*512
            expected.extend([
                Transfer('READ_A',tile,ch,a_base+off,512,'A_SPM'),
                Transfer('READ_B',tile,ch,b_base+off,512,'B_SPM'),
                Transfer('COMPUTE',tile,ch,-1,0,'PE_LOCAL_ACC')])
        expected.extend([
            Transfer('COLLECT',tile,-1,-1,256,'C_SPM'),
            Transfer('WRITE_C',tile,-1,c_base+tile*256,256,'C_SPM')])
    return expected


def execute_dma_plan(actions, memory, m, n, k, a_base, b_base, c_base):
    """Replay actual transfer addresses against mapped DDR bytes and check trace.

    Address expectations are derived independently of dma_plan(); wrong tile
    pointers are rejected even when the wrong pointer still lies within DDR.
    """
    if not isinstance(memory, AddressedDDR):
        raise ValueError('memory must be AddressedDDR')
    if not isinstance(actions, (list,tuple)):
        raise ValueError('actions must be a list or tuple')
    expected = _expected_transfers(m,n,k,a_base,b_base,c_base)
    if len(actions) != len(expected):
        raise ValueError('DMA trace length mismatch')
    s = shapes(m,n,k)
    nchunks = s['k_chunks']
    for a in actions:
        if not isinstance(a,Transfer):
            raise ValueError('DMA action invalid type')
    # Validate all requested addresses and stage ordering before writing any C.
    for index,(action,expect) in enumerate(zip(actions,expected)):
        if action != expect:
            raise ValueError(f'DMA transfer mismatch at action {index}: {action} != {expect}')
        if action.kind in ('READ_A','READ_B','WRITE_C'):
            bursts(action.addr,action.size)
    a_before,b_before = memory.image('A'),memory.image('B')
    accum = None
    a_spm = b_spm = collected = None
    for action in actions:
        mi = action.tile // s['n_tiles']
        ni = action.tile % s['n_tiles']
        m_valid = min(D,m-mi*D)
        n_valid = min(D,n-ni*D)
        if action.kind == 'READ_A':
            if action.chunk == 0:
                accum = [[0]*D for _ in range(D)]
            a_spm = memory.read(action.addr,action.size,'A')
        elif action.kind == 'READ_B':
            b_spm = memory.read(action.addr,action.size,'B')
        elif action.kind == 'COMPUTE':
            if a_spm is None or b_spm is None or accum is None:
                raise ValueError('compute before operand load')
            _mac_chunk(accum,a_spm,b_spm,m_valid,n_valid,min(K_TILE,k-action.chunk*K_TILE))
            a_spm = b_spm = None
        elif action.kind == 'COLLECT':
            collected = _pack_output_tile(accum,m_valid,n_valid)
        elif action.kind == 'WRITE_C':
            if collected is None:
                raise ValueError('write before output collection')
            memory.write(action.addr,collected)
            collected = None
    if memory.image('A') != a_before or memory.image('B') != b_before:
        raise ValueError('DMA modified source DDR regions')
    if len(memory.write_log) != s['output_tiles']:
        raise ValueError('C write count mismatch')
    return memory.image('C')


def pack_logical_c(logical_c, m, n, k):
    """Independent logical M×N -> fixed padded C tile encoder (INT32 LE)."""
    s=shapes(m,n,k)
    if len(logical_c)!=m or any(len(row)!=n for row in logical_c):
        raise ValueError('bad logical C shape')
    chunks=[]
    for mi in range(s['m_tiles']):
        for ni in range(s['n_tiles']):
            for i in range(D):
                for j in range(D):
                    val=logical_c[mi*D+i][ni*D+j] if mi*D+i<m and ni*D+j<n else 0
                    if type(val) is not int or not -(1<<31)<=val<(1<<31):
                        raise ValueError('logical C must contain INT32')
                    chunks.append(struct.pack('<i',val))
    return b''.join(chunks)


def run_ddr_scoreboard(a, b, actions, a_base=0x100000, b_base=0x400000, c_base=0x700000):
    """Complete DDR-image scoreboard: address trace, data payload and C bytes.

    Input A/B images come from the reference packer; expected C is computed
    from independent logical GEMM, NOT from compute_packed_gemm or dma_plan.
    """
    m,n,k=validate_matrix(a,b)
    pa,pb=pack_operands(a,b)
    memory=AddressedDDR(a_base,pa,b_base,pb,c_base,shapes(m,n,k)['c_size'])
    actual=execute_dma_plan(actions,memory,m,n,k,a_base,b_base,c_base)
    expected=pack_logical_c(matmul_golden(a,b),m,n,k)
    if actual!=expected:
        raise ValueError('DDR C contents do not match independently computed golden C')
    if unpack_outputs(actual,m,n,k)!=matmul_golden(a,b):
        raise ValueError('logical GEMM scoreboard failure')
    if memory.image('A') != pa or memory.image('B') != pb:
        raise ValueError('source DDR regions unexpectedly modified')
    return actual,memory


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
        ddr_c, ddr = run_ddr_scoreboard(a, b, plan)
        self.assertEqual(ddr_c, got_c)
        self.assertEqual(len(ddr.read_log),2*s['output_tiles']*s['k_chunks'])
        self.assertEqual(len(ddr.write_log),s['output_tiles'])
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

    def test_valid_mask_k_tail_dirty_padding(self):
        pa,pb=pack_operands([[1]],[[1]])
        a=bytearray(pa); b=bytearray(pb)
        a[8]=1; b[8]=1  # kk=1 is past K=1
        got=compute_packed_gemm(bytes(a),bytes(b),1,1,1)
        self.assertEqual(unpack_outputs(got,1,1,1),[[1]])
        with self.assertRaisesRegex(ValueError,'padding'):
            validate_zero_padding(bytes(a),bytes(b),1,1,1)

    def test_valid_mask_m_n_tail_dirty_padding(self):
        pa,pb=pack_operands([[2]],[[3]])
        a=bytearray(pa); b=bytearray(pb)
        a[1]=27  # invalid M lane, k=0
        b[1]=22  # invalid N lane, k=0
        got=compute_packed_gemm(bytes(a),bytes(b),1,1,1)
        self.assertEqual(unpack_outputs(got,1,1,1),[[6]])
        self.assertEqual(got[4:],bytes(252))
        with self.assertRaises(ValueError):
            validate_zero_padding(bytes(a),bytes(b),1,1,1)

    def test_canonical_packed_padding_accept(self):
        a=[[1,-1,5],[2,3,-7]]
        b=[[4,0],[-1,2],[3,3]]
        pa,pb=pack_operands(a,b)
        validate_zero_padding(pa,pb,2,2,3)
        self.assertEqual(unpack_outputs(compute_packed_gemm(pa,pb,2,2,3),2,2,3),matmul_golden(a,b))

    def test_scoreboard_multitile_1x10_k1352(self):
        m,n,k=1,10,1352
        a=[[((q*11)%127)-63 for q in range(k)]]
        b=[[((q*7+j*19)%99)-49 for j in range(n)] for q in range(k)]
        actions=dma_plan(m,n,k,0x100000,0x400000,0x700000)
        c,ddr=run_ddr_scoreboard(a,b,actions)
        self.assertEqual(len(ddr.write_log),2)
        self.assertEqual(ddr.write_log[0][1],0x700000)
        self.assertEqual(ddr.write_log[1][1],0x700100)
        self.assertEqual(c,pack_logical_c(matmul_golden(a,b),m,n,k))

    def test_detect_wrong_second_tile_read_a(self):
        from dataclasses import replace
        a=[[i*3-17 for _ in range(65)] for i in range(10)]
        b=[[i%9-4 for _ in range(3)] for i in range(65)]
        plan=dma_plan(10,3,65,0x100000,0x400000,0x700000)
        tampered=list(plan)
        idx=next(i for i,x in enumerate(plan) if x.kind=='READ_A' and x.tile==1)
        tampered[idx]=replace(plan[idx],addr=0x100000)
        with self.assertRaisesRegex(ValueError,'DMA transfer mismatch'):
            run_ddr_scoreboard(a,b,tampered)

    def test_detect_wrong_second_tile_read_b(self):
        from dataclasses import replace
        a=[[q-32 for q in range(65)]]
        b=[[j*3+(q%4) for j in range(10)] for q in range(65)]
        plan=dma_plan(1,10,65,0x100000,0x400000,0x700000)
        tampered=list(plan)
        idx=next(i for i,x in enumerate(plan) if x.kind=='READ_B' and x.tile==1)
        tampered[idx]=replace(plan[idx],addr=0x400000)
        with self.assertRaisesRegex(ValueError,'DMA transfer mismatch'):
            run_ddr_scoreboard(a,b,tampered)

    def test_detect_c_write_overlap_second_tile(self):
        from dataclasses import replace
        a=[[q-33 for q in range(5)]]
        b=[[q+j for j in range(10)] for q in range(5)]
        plan=dma_plan(1,10,5,0x100000,0x400000,0x700000)
        tampered=list(plan)
        idx=next(i for i,x in enumerate(plan) if x.kind=='WRITE_C' and x.tile==1)
        tampered[idx]=replace(plan[idx],addr=0x700000)
        with self.assertRaisesRegex(ValueError,'DMA transfer mismatch'):
            run_ddr_scoreboard(a,b,tampered)

    def test_reject_missing_and_reordered_transfer(self):
        a=[[1]]; b=[[2]]
        plan=dma_plan(1,1,1,0x100000,0x400000,0x700000)
        with self.assertRaisesRegex(ValueError,'length mismatch'):
            run_ddr_scoreboard(a,b,plan[:-1])
        other=list(plan); other[0],other[1]=other[1],other[0]
        with self.assertRaisesRegex(ValueError,'transfer mismatch'):
            run_ddr_scoreboard(a,b,other)

    def test_masked_memory_execution_dirty_k_padding(self):
        a=[[1]]; b=[[1]]
        pa,pb=pack_operands(a,b)
        aa=bytearray(pa); bb=bytearray(pb)
        aa[8]=1; bb[8]=1
        ddr=AddressedDDR(0x100000,bytes(aa),0x400000,bytes(bb),0x700000,256)
        plan=dma_plan(1,1,1,0x100000,0x400000,0x700000)
        packed=execute_dma_plan(plan,ddr,1,1,1,0x100000,0x400000,0x700000)
        self.assertEqual(unpack_outputs(packed,1,1,1),[[1]])

    def test_no_write_to_input_or_weight_memory(self):
        memory=AddressedDDR(0x100000,bytes(512),0x400000,bytes(512),0x700000,256)
        with self.assertRaisesRegex(ValueError,'wrong region'):
            memory.write(0x100000,bytes(8))

    def test_packed_c_padding_vs_logical_output(self):
        a=[[1,2]]
        b=[[1]*10,[2]*10]
        plan=dma_plan(1,10,2,0x100000,0x400000,0x700000)
        packed,memory=run_ddr_scoreboard(a,b,plan)
        self.assertEqual(len(packed),512)
        self.assertEqual(unpack_outputs(packed,1,10,2),[[5]*10])
        self.assertEqual(packed[8*4:256], bytes(256-8*4))
        self.assertEqual(packed[256+2*4:],bytes(256-2*4))


if __name__ == '__main__':
    unittest.main(verbosity=2)
