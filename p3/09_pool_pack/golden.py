"""Golden model of the inline 2x2/s2 max-pool and compact NHWC output packer (C1).

Two independent constructions of the pooled output of one VGU convolution job:

  reference_pool()  the definition: NumPy reshape/max over the logical NHWC convolution output
                    (VGU-L-04, VGU-W-06), the same expression the CIFAR reference uses.
  pool_stream()     the proposed hardware algorithm: consumes the VGU tile stream in controller
                    order (m-tile outer, n-tile inner, eight 64-bit tile-row words per tile,
                    VGU-L-07), pairs adjacent lanes horizontally, keeps half-pooled rows in a
                    two-slot row buffer across M tiles, completes them vertically and emits each
                    finished pooled row as aligned <=512-byte write commands into a compact NHWC
                    C span (SPEC.md PP-L-01).

Neither function imports firmware, RTL or the CIFAR reference code. check_golden.py proves both
equal to each other, to the current firmware unpack_c8() + pool2() output, to the frozen
pool1.out/pool2.out tensors, and to the input the window generator expects for the next layer.

Terms follow SPEC.md: Hout, Wout, N are the convolution output (pool input) shape; Hp = Hout/2,
Wp = Wout/2; M = Hout*Wout; MT = ceil(M/8); NT = N/8; tile t = mt*NT + nt. Byte lane i of a tile
row word holds GEMM row r = 8*mt + i; byte j holds channel 8*nt + j.
"""
from dataclasses import dataclass, field

import numpy as np

# Architecture constants (ARCHITECTURE.md section 2).
SLOTS = 2              # pooled-row slots in the row buffer, slot = pooled row mod 2
WORDS_PER_SLOT = 256   # 64-bit words per slot: Wp*NT <= 64*4
CMD_MAX = 512          # largest DMA command, bytes (npu_axi_dma cmd_bytes_i <= 512)
WOUT_MIN, WOUT_MAX = 8, 128
VGU_MAX_N = 32         # programmable VGU channel table depth (ZB_VGU_MAX_CHANNELS)

# ABI 1.0 limits (npu_csr).
MAX_M, MAX_N = 1024, 256

OPS = {0: "max2x2s2"}  # PP_GEOM.op encodings; every other value is reserved


@dataclass(frozen=True)
class PoolGeometry:
    hout: int
    wout: int
    n: int
    op: int = 0

    @property
    def hp(self): return self.hout // 2
    @property
    def wp(self): return self.wout // 2
    @property
    def m(self): return self.hout * self.wout
    @property
    def mt(self): return (self.m + 7) // 8
    @property
    def nt(self): return (self.n + 7) // 8
    @property
    def row_bytes(self): return self.wp * self.n          # one pooled NHWC row in DDR
    @property
    def row_words(self): return self.wp * self.nt         # 64-bit words per slot in use
    @property
    def span_bytes(self): return self.hp * self.wp * self.n
    @property
    def vgu_span_bytes(self): return self.mt * self.nt * 64  # VGU-L-07 C span, pool disabled


def reject_reasons(g, m=None, vgu_en=True, cnn_int8=False):
    """SPEC.md PP-V-02: every reason START validation must reject, in priority order.

    m is the GEMM M register; it defaults to Hout*Wout (a consistent descriptor)."""
    m = g.m if m is None else m
    r = []
    if not vgu_en or cnn_int8: r.append("mode")
    if g.op not in OPS: r.append("op")
    if (g.hout < 2 or g.wout < WOUT_MIN or g.wout > WOUT_MAX or g.hout > 255
            or g.hout % 2 or g.wout % 2): r.append("geometry")
    if g.hout * g.wout != m: r.append("m_mismatch")
    if g.n % 8 or g.n > VGU_MAX_N: r.append("channels")
    if m > MAX_M or g.n < 1: r.append("abi")  # inherited code-1 fault, not a PK_STS reason
    return r


def reference_pool(y, g):
    """Pooled tensor by definition. y: int8 array (Hout, Wout, N) -> (Hp, Wp, N)."""
    assert y.shape == (g.hout, g.wout, g.n) and y.dtype == np.int8
    return y.reshape(g.hp, 2, g.wp, 2, g.n).max(axis=(1, 3))


def vgu_tile_stream(y, g):
    """VGU-L-07 tile stream of a logical NHWC output: list of (mt, nt, eight 8-byte words).

    Padded rows (r >= M) and padded columns (c >= N) are zero (VGU-T-03)."""
    flat = y.reshape(g.m, g.n)
    rows = np.zeros((g.mt*8, g.nt*8), dtype=np.int8)
    rows[:g.m, :g.n] = flat
    out = []
    for mt in range(g.mt):
        for nt in range(g.nt):
            tile = rows[8*mt:8*mt+8, 8*nt:8*nt+8]
            out.append((mt, nt, [tile[i].tobytes() for i in range(8)]))
    return out


def stream_from_span(span, g):
    """Split a VGU-L-07 C span (bytes) into the same tile stream."""
    assert len(span) == g.vgu_span_bytes
    out = []
    for mt in range(g.mt):
        for nt in range(g.nt):
            t = mt*g.nt + nt
            out.append((mt, nt, [bytes(span[t*64 + 8*i:t*64 + 8*i + 8]) for i in range(8)]))
    return out


def _max8(a, b):
    """Byte-wise signed maximum of two 64-bit words (eight INT8 lanes)."""
    return np.maximum(np.frombuffer(a, np.int8), np.frombuffer(b, np.int8)).tobytes()


@dataclass
class Stats:
    tiles: int = 0
    lane_words: int = 0           # valid tile-row words consumed (r < M)
    pad_words: int = 0            # padded tile-row words ignored (r >= M)
    hmax_ops: int = 0             # 8-lane horizontal max operations
    vmax_ops: int = 0             # 8-lane vertical max operations (read-modify-write)
    buf_writes: int = 0
    buf_reads: int = 0            # vertical reads plus emission reads
    straddle_tiles: int = 0       # tiles whose lanes span two output rows
    emitting_tiles: int = 0       # tiles whose WRITE_C stage writes a pooled row
    silent_tiles: int = 0         # tiles whose WRITE_C stage retires without a transaction
    commands: list = field(default_factory=list)   # (tile, byte offset in C span, bytes)
    write_bytes: int = 0
    max_live_slots: int = 0


def pool_stream(stream, g, poison=0x5A):
    """Hardware-order pool and pack. Returns (span, stats).

    stream is the tile stream in controller order. span is the compact NHWC C span with every byte
    written exactly once by an emitted command; a byte left at `poison` or written twice fails."""
    assert not reject_reasons(g), reject_reasons(g)
    buf = [[None]*WORDS_PER_SLOT for _ in range(SLOTS)]
    # owner[s] = pooled row currently held in slot s, emitted[s] = it has been written to DDR.
    owner, emitted = [None]*SLOTS, [True]*SLOTS
    span = bytearray([poison])*g.span_bytes
    written = np.zeros(g.span_bytes, dtype=np.int32)
    st = Stats()
    expect = [(mt, nt) for mt in range(g.mt) for nt in range(g.nt)]
    assert [(mt, nt) for mt, nt, _ in stream] == expect, "tile stream not in controller order"
    for mt, nt, words in stream:
        st.tiles += 1
        rows_seen = set()
        hold, hold_lane = None, None
        completes = None
        for i in range(8):
            r = 8*mt + i
            if r >= g.m:
                st.pad_words += 1
                assert words[i] == bytes(8), "VGU-T-03 padded row must be zero"
                continue
            st.lane_words += 1
            oh, ow = divmod(r, g.wout)       # RTL: increment-and-wrap counters, no division
            rows_seen.add(oh)
            if ow % 2 == 0:
                hold, hold_lane = words[i], i
                continue
            assert hold_lane == i - 1, "horizontal pair split across tiles"
            h = _max8(hold, words[i])
            st.hmax_ops += 1
            hold = hold_lane = None
            p, px = oh // 2, ow // 2
            s, addr = p % SLOTS, px*g.nt + nt
            if oh % 2 == 0:
                if owner[s] != p:            # first write of a new pooled row into this slot
                    assert emitted[s], f"slot {s} reused before pooled row {owner[s]} was emitted"
                    owner[s], emitted[s] = p, False
                    buf[s] = [None]*WORDS_PER_SLOT
                assert buf[s][addr] is None
                buf[s][addr] = h
                st.buf_writes += 1
            else:
                assert owner[s] == p and buf[s][addr] is not None, "odd row without even half"
                buf[s][addr] = _max8(buf[s][addr], h)
                st.vmax_ops += 1
                st.buf_reads += 1
                st.buf_writes += 1
                if ow == g.wout - 1:
                    completes = p
        assert hold is None, "unpaired even lane at end of tile"
        assert len(rows_seen) <= 2
        st.straddle_tiles += len(rows_seen) == 2
        st.max_live_slots = max(st.max_live_slots,
                                sum(o is not None and not e for o, e in zip(owner, emitted)))
        # WRITE_C stage of this tile: a pooled row is emitted only by its last channel group.
        if completes is not None and nt == g.nt - 1:
            s = completes % SLOTS
            assert owner[s] == completes and not emitted[s]
            assert all(buf[s][a] is not None for a in range(g.row_words)), "incomplete row"
            data = b"".join(buf[s][:g.row_words])
            st.buf_reads += g.row_words
            base = completes * g.row_bytes
            off = 0
            while off < g.row_bytes:
                n = min(CMD_MAX, g.row_bytes - off)
                st.commands.append((mt*g.nt + nt, base + off, n))
                span[base + off:base + off + n] = data[off:off + n]
                written[base + off:base + off + n] += 1
                off += n
            st.write_bytes += g.row_bytes
            emitted[s] = True
            st.emitting_tiles += 1
        else:
            st.silent_tiles += 1
    assert np.all(written == 1), "C span bytes not written exactly once"
    assert all(emitted), "pooled row left in the buffer at job end"
    return bytes(span), st


def pool_job(y, g):
    """Convenience: logical NHWC conv output -> (pooled span, stats) through the HW model."""
    return pool_stream(vgu_tile_stream(y, g), g)


CIFAR_POOLS = {   # name: (geometry of the producing conv job, frozen input, frozen output, fw job)
    "pool1": (PoolGeometry(32, 32, 16), "conv2.out", "pool1.out", 1),
    "pool2": (PoolGeometry(16, 16, 32), "conv4.out", "pool2.out", 3),
}
MNIST_POOL = PoolGeometry(26, 26, 8)   # legacy MNIST conv output shape, generic coverage only
