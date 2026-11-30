"""Golden model of the direct 3x3 window generator (B1).

Two independent constructions of the scratchpad-A operand of a 3x3, stride-1, dilation-1
convolution job with zero-point 0:

  reference_span()  the definition: VGU-L-02 im2col followed by the ABI 1.0 Packed-A layout
                    (VGU-L-06), computed with NumPy array slicing.
  generate()        the proposed hardware algorithm: input rows fetched from an NHWC tensor in
                    DDR with aligned <=512-byte reads, written into an 8-bank line buffer with
                    4 row slots, then read back one 64-bit scratchpad word per pass in the order
                    the controller consumes it (m-tile, n-tile, K chunk, K word).

Neither function imports firmware, RTL or the CIFAR reference code. check_golden.py proves both
equal to each other and to the current firmware Packed-A.

Terms follow SPEC.md: H, W, Cin input shape; P padding (0 = valid, 1 = same); Hout = H + 2P - 2;
Wout = W + 2P - 2; M = Hout*Wout; K = 9*Cin; Q = ceil(K/64); MT = ceil(M/8); NT = ceil(N/8);
tile t = mt*NT + nt. Scratch word u of chunk q holds K index k = 64q + u; byte lane i holds GEMM
row 8*mt + i.
"""
from dataclasses import dataclass, field

import numpy as np

# Architecture constants (ARCHITECTURE.md section 2).
BANKS = 8            # line-buffer banks, bank = input column mod 8
SLOTS = 4            # resident input rows, slot = row mod 4
WORDS_PER_SLOT = 16  # 64-bit words per bank per slot; row store = ceil(W/8)*ceil(Cin/8) words
CMD_MAX = 512        # largest DMA command, bytes (npu_axi_dma cmd_bytes_i <= 512)

# ABI 1.0 limits (npu_csr).
MAX_M, MAX_N, MAX_K = 1024, 256, 4096


@dataclass(frozen=True)
class Geometry:
    h: int
    w: int
    cin: int
    pad: int
    n: int

    @property
    def hout(self): return self.h + 2*self.pad - 2
    @property
    def wout(self): return self.w + 2*self.pad - 2
    @property
    def m(self): return self.hout * self.wout
    @property
    def k(self): return 9 * self.cin
    @property
    def q(self): return (self.k + 63) // 64
    @property
    def mt(self): return (self.m + 7) // 8
    @property
    def nt(self): return (self.n + 7) // 8
    @property
    def cg(self): return (self.cin + 7) // 8          # 8-channel groups per pixel
    @property
    def row_bytes(self): return self.w * self.cin     # one NHWC input row in DDR
    @property
    def row_words(self): return (self.w + 7) // 8 * self.cg  # per bank per slot
    @property
    def span_bytes(self): return self.mt * self.nt * self.q * 512

    def valid_k(self, q):
        return min(64, self.k - 64*q)


def reject_reasons(g):
    """SPEC.md WG-V-02: every reason the START validation must reject, in bit order."""
    r = []
    if g.pad not in (0, 1): r.append("pad")
    if g.h < 1 or g.w < 1 or g.cin < 1 or g.n < 1: r.append("zero")
    if g.hout < 1 or g.wout < 8: r.append("min_output")
    if g.row_words > WORDS_PER_SLOT or g.h > 255 or g.w > 255 or g.cin > 255: r.append("row_capacity")
    if g.m > MAX_M or g.k > MAX_K or g.n > MAX_N: r.append("abi_limit")
    return r


def reference_span(x, g):
    """Packed-A bytes by definition. x: int8 array (H, W, Cin)."""
    assert x.shape == (g.h, g.w, g.cin) and x.dtype == np.int8
    xp = np.pad(x, ((g.pad, g.pad), (g.pad, g.pad), (0, 0)))
    cols = [xp[kh:kh+g.hout, kw:kw+g.wout, :] for kh in range(3) for kw in range(3)]
    a = np.concatenate(cols, axis=2).reshape(g.m, g.k)               # A[r][k], VGU-L-02
    a = np.pad(a, ((0, g.mt*8 - g.m), (0, g.q*64 - g.k)))            # zero M and K tails
    tiles = a.reshape(g.mt, 8, g.q, 64).transpose(0, 2, 3, 1)        # [mt][q][u][i]
    span = np.repeat(tiles[:, None], g.nt, axis=1)                   # [mt][nt][q][u][i]
    return span.reshape(-1).view(np.uint8).tobytes()


@dataclass
class Stats:
    fetch_commands: list = field(default_factory=list)  # (byte offset from A, bytes)
    fetch_bytes: int = 0
    lb_writes: int = 0            # bank word writes
    write_cycles: int = 0         # cycles at one word address per bank per cycle
    gen_words: int = 0            # scratch words written (sum of valid_k over stages)
    gen_passes: int = 0           # line-buffer read passes (1 per word, 2 for straddling tiles)
    straddle_tiles: int = 0       # m-tiles whose lanes span two output rows
    gen_stages: int = 0           # GEN_A stages = MT*NT*Q
    max_resident_rows: int = 0
    rows_fetched: list = field(default_factory=list)


class LineBuffer:
    """8 banks x (SLOTS*WORDS_PER_SLOT) words x 8 bytes, plus the row tag of each slot."""

    def __init__(self):
        self.mem = np.zeros((BANKS, SLOTS*WORDS_PER_SLOT, 8), dtype=np.uint8)
        self.tag = [None]*SLOTS

    @staticmethod
    def place(g, y, ix, ci):
        """(bank, word, byte) of input element (y, ix, ci)."""
        return ix % BANKS, (y % SLOTS)*WORDS_PER_SLOT + (ix // BANKS)*g.cg + ci // 8, ci % 8


def fetch_row(ddr, g, y, lb, st, live_lo):
    """Fetch input row y with aligned reads and write it into its slot (SPEC WG-F-*)."""
    slot = y % SLOTS
    old = lb.tag[slot]
    assert old is None or old < live_lo, f"row {y} would evict live row {old}"
    start, end = y*g.row_bytes, (y+1)*g.row_bytes
    lo, hi = start & ~7, (end + 7) & ~7
    lb.tag[slot] = None                       # slot invalid while it is being written
    addr = lo
    while addr < hi:
        n = min(CMD_MAX, hi - addr)
        st.fetch_commands.append((addr, n))
        st.fetch_bytes += n
        for beat in range(addr, addr + n, 8):
            writes = {}
            for j in range(8):
                o = beat + j - start
                if not 0 <= o < g.row_bytes:
                    continue                     # neighbouring row or tensor tail: discarded
                ix, ci = divmod(o, g.cin)
                bank, word, byte = LineBuffer.place(g, y, ix, ci)
                writes.setdefault(bank, {}).setdefault(word, []).append((byte, ddr[beat + j]))
            passes = max(len(group) for group in writes.values())
            assert passes <= 2
            for bank, group in writes.items():
                for word, lanes in group.items():
                    for byte, value in lanes:
                        lb.mem[bank, word, byte] = value
            st.lb_writes += sum(len(group) for group in writes.values())
            st.write_cycles += passes
        addr += n
    lb.tag[slot] = y
    st.rows_fetched.append(y)


def generate(x, g, base_misalign=0):
    """Hardware-order operand stream and the equivalent Packed-A span.

    Returns (stream, span, stats). stream is a list of (mt, nt, q, words) with words a bytes
    object of valid_k(q)*8 bytes, in controller stage order. span places each stream word at
    its ABI 1.0 Packed-A address and leaves words >= valid_k zero (not written by the generator).
    base_misalign models an A base that is 8-byte aligned in DDR but whose rows are not
    (row_bytes % 8 != 0); it must be 0 because ABI 1.0 requires A % 8 == 0.
    """
    assert not reject_reasons(g), reject_reasons(g)
    assert base_misalign == 0
    tensor = x.reshape(-1).view(np.uint8)
    ddr = np.concatenate([tensor, np.zeros(8, np.uint8)])  # an aligned read may pass the end
    lb, st = LineBuffer(), Stats()
    span = bytearray(g.span_bytes)
    stream = []
    fetched_hi = -1
    for mt in range(g.mt):
        rows = min(8, g.m - 8*mt)
        lane_pos = [divmod(8*mt + i, g.wout) for i in range(rows)]      # (oh, ow) per lane
        oh_lo, oh_hi = lane_pos[0][0], lane_pos[-1][0]
        assert oh_hi - oh_lo <= 1
        straddle = oh_hi != oh_lo
        st.straddle_tiles += straddle
        y_lo = max(0, oh_lo - g.pad)
        y_hi = min(g.h - 1, oh_hi + 2 - g.pad)
        while fetched_hi < y_hi:                 # on-demand ROW stages before GEN of the tile
            fetched_hi += 1
            fetch_row(ddr, g, fetched_hi, lb, st, y_lo)
        resident = [t for t in lb.tag if t is not None and t >= y_lo]
        st.max_resident_rows = max(st.max_resident_rows, y_hi - y_lo + 1)
        assert all(y in resident for y in range(y_lo, y_hi + 1))
        for nt in range(g.nt):
            for q in range(g.q):
                st.gen_stages += 1
                words = bytearray()
                for u in range(g.valid_k(q)):
                    k = 64*q + u
                    tap, ci = divmod(k, g.cin)
                    kh, kw = divmod(tap, 3)
                    word = bytearray(8)
                    banks = {}
                    for i, (oh, ow) in enumerate(lane_pos):
                        iy, ix = oh + kh - g.pad, ow + kw - g.pad
                        if not (0 <= iy < g.h and 0 <= ix < g.w):
                            continue             # spatial padding: zero byte
                        assert lb.tag[iy % SLOTS] == iy, "read of a non-resident row"
                        bank, w_addr, byte = LineBuffer.place(g, iy, ix, ci)
                        key = (oh, bank)         # one read per bank per pass (pass = output row)
                        assert banks.setdefault(key, w_addr) == w_addr, "bank conflict in a pass"
                        word[i] = lb.mem[bank, w_addr, byte]
                    st.gen_words += 1
                    st.gen_passes += 2 if straddle else 1
                    words += word
                    t = mt*g.nt + nt
                    off = (t*g.q + q)*512 + 8*u
                    span[off:off+8] = word
                stream.append((mt, nt, q, bytes(words)))
    return stream, bytes(span), st


def consumed_mask(g):
    """Byte mask of the span the compute engine reads: words u < valid_k(q) of every chunk."""
    m = np.zeros((g.mt*g.nt, g.q, 64, 8), dtype=bool)
    for q in range(g.q):
        m[:, q, :g.valid_k(q), :] = True
    return m.reshape(-1)


CIFAR_LAYERS = {   # name: (geometry, frozen input tensor of the layer)
    "conv1": (Geometry(32, 32, 3, 1, 16), "input"),
    "conv2": (Geometry(32, 32, 16, 1, 16), "conv1.out"),
    "conv3": (Geometry(16, 16, 16, 1, 32), "pool1.out"),
    "conv4": (Geometry(16, 16, 32, 1, 32), "conv3.out"),
}
MNIST_CONV = Geometry(28, 28, 1, 0, 8)
