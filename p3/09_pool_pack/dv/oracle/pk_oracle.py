"""C3 independent oracle for inline 2x2/s2 max-pool and compact NHWC output (PK).

  python -B p3/09_pool_pack/dv/oracle/pk_oracle.py <out_dir> [--campaign smoke|full] [--check]

Builds every job of a campaign from SPEC.md (PK-*), p3/05_cifar10_vgu/SPEC.md (VGU-*),
and PP-01..PP-05 (legacy fixed MNIST) alone, writing simulator vectors plus a JSON
manifest of SHA-256 digests.

Independent constructions (never importing golden.pool_stream() or cost_model.py):
  direct_conv() / A@B    Direct 3x3 convolution (WG=1) or matrix multiply A@B (WG=0).
  vgu_requant()          Exact Python big-integer VGU-Q-05..10 requantization + clamp.
  scalar_pool_nhwc()     Literal SPEC PK-T-02 + PK-L-01 nested loops over (py, px, c)
                         with signed INT8 max over (dy, dx) in {0,1}x{0,1}.
  scalar_row_commands()  Literal SPEC PK-B-04 + PK-F-01 ascending <=512 B row writes.
  scalar_emit_reads()    Sequential row-buffer emission reads 0..Wp*NT-1 per pooled row.

--check cross-checks:
  1. scalar_pool_nhwc() == golden.reference_pool() byte-for-byte on every legal PK job.
  2. pool(requant(acc)) == requant(pool(acc)) on every legal PK job (PK-O-01 / VGU-Q-11).
  3. golden.reject_reasons() agrees with expected_error() on PK-specific fault reasons.
  4. Decoded ddr.txt matches every live operand byte (A, B, C poison, WG alignment suffix)
     and every guard address in guards.txt is strictly disjoint from all live allocations.
  5. Built-in negative self-checks prove guard overlap, corrupted guards, unsigned-max
     mutation, e130f5a fault precedence, and literal SPEC readings (M>1024, N=0, WG+PK).

Per job directory (<out_dir>/<campaign>/<job>/):
  job.txt          key/value descriptor read by pk_tb_top (hex values)
  ddr.txt          "<byte address> <64-bit word>" initial DDR image incl. guards/poison
  guards.txt       "<byte address>" explicit list of guard word addresses
  exp_c.txt        "<byte address> <64-bit word> <8-bit byte mask>" expected C span
  exp_cmd.txt      "<tile_idx> <py> <byte address> <byte length>" expected PK commands
  exp_col.txt      "<mt> <nt> <lane> <is_pad> <64-bit word>" expected collector words
  exp_buf.txt      "<slot> <word_addr> <is_odd> <64-bit word>" expected row-buffer writes
  exp_emit_rd.txt  "<py> <slot> <word_addr> <64-bit word>" expected emission reads
Campaign files: <out_dir>/<campaign>/campaign.txt and required_bins.txt.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PK_DIR = HERE.parents[1]
WG_DIR = PK_DIR.parent / "08_window_gen"


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Import ONLY definition helpers for --check cross-checking.
# Never import pool_stream(), pool_job(), vgu_tile_stream() or cost_model.py.
_PK_GOLD = _load_mod("pk_golden_def", PK_DIR / "golden.py")
_WG_GOLD = _load_mod("wg_golden_def", WG_DIR / "golden.py")
PoolGeometry = _PK_GOLD.PoolGeometry
reference_pool = _PK_GOLD.reference_pool
golden_reject_reasons = _PK_GOLD.reject_reasons
WgGeometry = _WG_GOLD.Geometry
wg_reference_span = _WG_GOLD.reference_span

# Subsystem aperture defaults (zedboard_npu_subsys, DMA_ADDR_BITS=32).
APER_FIRST, APER_LAST = 0x1000_0000, 0x10FF_FFFF
A_DEF, B_DEF, C_DEF = 0x1001_0000, 0x1040_0000, 0x1080_0000
GUARD = 64                       # poisoned bytes around every operand allocation
GUARD_C_POST = 4096              # 4 KiB post-C guard (PK-S-03) when non-overlapping & in-window
POISON_GUARD = 0x5A
POISON_SUFFIX = 0xA5
POISON_C = 0xC3

# Approved PP-01..PP-05 fixed MNIST conv1 post-processor constants (rtl_change_review.md).
MNIST_FIXED_BIAS = np.array([-1863, 2573, -51, -324, 1492, -1080, -195, -12], dtype=np.int64)
MNIST_FIXED_M0 = np.full(8, 1697394386, dtype=np.int64)
MNIST_FIXED_SHIFT = np.full(8, 39, dtype=np.int64)

# Core ERROR_CODE values (SPEC PK-V-02) and PK_STS.reason (SPEC PK-V-01, C-D7).
ERR_GEOM, ERR_ALIGN, ERR_WRAP, ERR_OVERLAP, ERR_REGION = 1, 2, 3, 4, 9
PK_R_CLEAR, PK_R_MODE, PK_R_OP, PK_R_GEOM, PK_R_MMIS, PK_R_CHAN = 0, 1, 2, 3, 4, 5
WG_R_CLEAR, WG_R_EMPTY, WG_R_ROWCAP, WG_R_MISMATCH = 0, 1, 2, 3

CMD_MAX = 512
WOUT_MIN, WOUT_MAX = 8, 128
VGU_MAX_N = 32
MAX_M, MAX_N, MAX_K, MAX_ACTIONS = 1024, 256, 4096, 65536


def cdiv(a, b):
    return -(-a // b)


def rnd8(x):
    return (x + 7) & ~7


def pack_pk_geom(wout, hout, op=0):
    return ((op & 0x3) << 16) | ((hout & 0xFF) << 8) | (wout & 0xFF)


def pack_wg_geom(w, h, cin, pad):
    return ((pad & 1) << 24) | ((cin & 0xFF) << 16) | ((h & 0xFF) << 8) | (w & 0xFF)


def pack_ext_ctrl(pk_en=0, wg_en=0, vgu_relu=0, vgu_en=0, cnn_int8=0,
                  dma_pipe=0, trim_k=0, a_bcast=0):
    return ((pk_en << 8) | (wg_en << 7) | (vgu_relu << 6) | (vgu_en << 5) |
            (cnn_int8 << 4) | (dma_pipe << 3) | (trim_k << 2) | a_bcast)


# ----------------------------------------------------------------------------- job model
@dataclass
class Job:
    name: str
    hout: int
    wout: int
    n: int
    k: int = 32
    pk_en: int = 1
    pk_op: int = 0
    vgu_en: int = 1
    vgu_relu: int = 1
    cnn_int8: int = 0
    wg_en: int = 0
    wg_h: int = 0
    wg_w: int = 0
    wg_cin: int = 0
    wg_pad: int = 1
    trim_k: int = 0
    dma_pipe: int = 0
    a_bcast: int = 0
    seed: int = 1
    a_base: int = A_DEF
    b_base: int = B_DEF
    c_base: int = C_DEF
    gemm_m: int = None
    gemm_k: int = None
    data: str = "random"
    stage_pk_geom: int = None
    stage_wg_geom: int = None
    abort_after_aw: int = 0
    abort_after_cyc: int = 0
    abort_phase: int = 0         # 0=none, 2=collect, 3=emit
    abort_bus_cond: int = 0      # 0=none, 1=mid_rmw, 2=aw_stalled, 3=w_stalled, 4=b_wait
    iso_abort_cyc: int = 0
    iso_abort_bus: int = 0       # 1=trigger isolation on abort_bus_cond (observed event)
    restage_after_cyc: int = 0
    restage_phase: int = 0       # 0=none, 1=validation, 2=collect, 3=emit
    restage_pk_geom: int = 0
    restage_ctrl: int = 0
    use_retained_staging: int = 0
    idle_recover: int = 0
    quiesce_coeff: int = 0
    direct_overlap: int = 0
    leave_reject_sticky: int = 0
    prove_start_clear: int = 0
    bresp_err_aw: int = 0
    delay_final_b: int = 0
    cmp_with: str = ""
    note: str = ""
    req: list = field(default_factory=list)

    @property
    def hp(self):
        return self.hout // 2

    @property
    def wp(self):
        return self.wout // 2

    @property
    def m(self):
        return self.gemm_m if self.gemm_m is not None else max(self.hout, 0) * max(self.wout, 0)

    @property
    def eff_k(self):
        if self.gemm_k is not None:
            return self.gemm_k
        return 9 * self.wg_cin if self.wg_en else self.k

    @property
    def mt(self):
        return cdiv(self.m, 8) if self.m > 0 else 0

    @property
    def nt(self):
        return cdiv(self.n, 8) if self.n > 0 else 0

    @property
    def q(self):
        return cdiv(self.eff_k, 64) if self.eff_k > 0 else 0

    def vk(self, q_idx):
        return min(64, self.eff_k - 64 * q_idx)

    @property
    def wg_hout(self):
        return self.wg_h + 2 * self.wg_pad - 2

    @property
    def wg_wout(self):
        return self.wg_w + 2 * self.wg_pad - 2

    @property
    def src_bytes(self):
        return self.wg_h * self.wg_w * self.wg_cin

    @property
    def a_span(self):
        if self.wg_en:
            return rnd8(self.src_bytes)
        return (self.mt if self.a_bcast else self.mt * self.nt) * self.q * 512

    @property
    def b_span(self):
        return self.mt * self.nt * self.q * 512

    @property
    def c_span(self):
        if self.pk_en:
            return (self.m * self.n) // 4
        if self.cnn_int8 and not self.vgu_en:
            return 5440
        return self.mt * self.nt * (64 if self.vgu_en else 256)


def expected_error(j):
    """Return (ERROR_CODE, pk_sts.reason, wg_sts.reason) per SPEC PK-V-01/02 + e130f5a + d79c4fe.

    Confirmed Gate C readings (d79c4fe):
      - PK-V-01 checks in strict order when pk_en = 1:
          (1 mode)       vgu_en == 1 and cnn_int8 == 0
          (2 op)         op == 0
          (3 geometry)   hout, wout even, hout >= 2, 8 <= wout <= 128
          (4 M mismatch) hout * wout == M (widened before compare)
          (5 channels)   N mod 8 == 0 and N <= 32
        Thus M > 1024 with hout*wout == M gives (1, 0), and N = 0 alone gives (1, 0)
        because inherited ABI bounds fail while all PK-V-01 checks pass.
      - Simultaneous bad WG and bad PK geometry latches each block's own first failing
        reason in its own status register (PK_STS and WG_STS).
      - PK-V-02 (e130f5a): code 1 first, then for each operand in A, B, C order check
        alignment (2) followed by 65-bit wrap (3), then overlap (4), then aperture (9).
    """
    pk_reason = PK_R_CLEAR
    if j.pk_en:
        if not (j.vgu_en == 1 and j.cnn_int8 == 0):
            pk_reason = PK_R_MODE
        elif j.pk_op != 0:
            pk_reason = PK_R_OP
        elif (j.hout < 2 or j.wout < WOUT_MIN or j.wout > WOUT_MAX or j.hout > 254
              or (j.hout % 2) != 0 or (j.wout % 2) != 0):
            pk_reason = PK_R_GEOM
        elif j.hout * j.wout != j.m:
            pk_reason = PK_R_MMIS
        elif (j.n % 8) != 0 or j.n > VGU_MAX_N:
            pk_reason = PK_R_CHAN

    wg_reason = WG_R_CLEAR
    if j.wg_en:
        if j.wg_h == 0 or j.wg_w == 0 or j.wg_cin == 0 or j.wg_hout < 1 or j.wg_wout < 8:
            wg_reason = WG_R_EMPTY
        elif cdiv(j.wg_w, 8) * cdiv(j.wg_cin, 8) > 16:
            wg_reason = WG_R_ROWCAP
        elif j.m != j.wg_hout * j.wg_wout or j.eff_k != 9 * j.wg_cin:
            wg_reason = WG_R_MISMATCH

    abi_bad = not (1 <= j.m <= MAX_M and 1 <= j.n <= MAX_N and 1 <= j.eff_k <= MAX_K)
    if not abi_bad:
        abi_bad = j.mt * j.nt * (3 * j.q + 2) > MAX_ACTIONS
    vgu_bad = bool(j.vgu_en and (j.n > VGU_MAX_N or j.cnn_int8))
    fixed_bad = bool(j.cnn_int8 and not j.vgu_en and (j.m, j.n, j.eff_k) != (676, 8, 9))

    if pk_reason or wg_reason or abi_bad or vgu_bad or fixed_bad:
        return ERR_GEOM, pk_reason, wg_reason

    spans = [(j.a_base, j.a_span), (j.b_base, j.b_span), (j.c_base, j.c_span)]
    for base, size in spans:
        if base % 8:
            return ERR_ALIGN, PK_R_CLEAR, WG_R_CLEAR
        if base + size - 1 >= (1 << 64):
            return ERR_WRAP, PK_R_CLEAR, WG_R_CLEAR
    for x in range(3):
        for y in range(x + 1, 3):
            (b0, s0), (b1, s1) = spans[x], spans[y]
            if b0 <= b1 + s1 - 1 and b1 <= b0 + s0 - 1:
                return ERR_OVERLAP, PK_R_CLEAR, WG_R_CLEAR
    for base, size in spans:
        if base < APER_FIRST or base + size - 1 > APER_LAST:
            return ERR_REGION, PK_R_CLEAR, WG_R_CLEAR
    return 0, PK_R_CLEAR, WG_R_CLEAR


# ----------------------------------------------------------------------------- independent arithmetic
def vgu_requant(acc, bias, m0, sh, relu):
    """Exact Python integer VGU-Q-05..10 requantization (round half away from zero, single clamp)."""
    m_rows, n_cols = acc.shape
    y = np.zeros((m_rows, n_cols), dtype=np.int8)
    lo = 0 if relu else -128
    for r in range(m_rows):
        for c in range(n_cols):
            p = (int(acc[r, c]) + int(bias[c])) * int(m0[c])
            s = int(sh[c])
            half = 1 << (s - 1)
            v = (p + half) >> s if p >= 0 else -((-p + half) >> s)
            if v > 127:
                v = 127
            elif v < lo:
                v = lo
            y[r, c] = v
    return y


def scalar_pool_nhwc(y, hout, wout, n):
    """SPEC PK-T-02 + PK-L-01 literal scalar definition. Returns dense NHWC bytes of (Hp, Wp, N)."""
    hp, wp = hout // 2, wout // 2
    out = bytearray(hp * wp * n)
    for py in range(hp):
        for px in range(wp):
            for c in range(n):
                mval = -128
                for dy in (0, 1):
                    oh = 2 * py + dy
                    for dx in (0, 1):
                        ow = 2 * px + dx
                        v = int(y[oh * wout + ow, c])
                        if v > mval:
                            mval = v
                out[(py * wp + px) * n + c] = mval & 0xFF
    return bytes(out)


def scalar_pool_int32(acc, hout, wout, n):
    """Max-pool INT32 accumulators directly (for PK-O-01 / VGU-Q-11 monotonicity cross-check)."""
    hp, wp = hout // 2, wout // 2
    out = np.zeros((hp * wp, n), dtype=np.int64)
    for py in range(hp):
        for px in range(wp):
            for c in range(n):
                out[py * wp + px, c] = max(
                    int(acc[(2 * py + dy) * wout + (2 * px + dx), c])
                    for dy in (0, 1) for dx in (0, 1)
                )
    return out


def scalar_row_commands(c_base, hout, wout, n):
    """SPEC PK-B-04 + PK-F-01 expected row emission commands: (tile_emit, py, addr, nbytes)."""
    hp, wp = hout // 2, wout // 2
    nt = n // 8
    row_bytes = wp * n
    cmds = []
    for py in range(hp):
        r_last = (2 * py + 1) * wout + (wout - 1)
        mt_emit = r_last // 8
        nt_emit = nt - 1
        tile_emit = mt_emit * nt + nt_emit
        row_base = c_base + py * row_bytes
        off = 0
        while off < row_bytes:
            nb = min(CMD_MAX, row_bytes - off)
            cmds.append((tile_emit, py, row_base + off, nb))
            off += nb
    return cmds


def scalar_emit_reads(pooled_bytes, hout, wout, n):
    """Expected sequential row-buffer emission reads: (py, slot, waddr, word64)."""
    hp, wp = hout // 2, wout // 2
    nt = n // 8
    row_words = wp * nt
    row_bytes = wp * n
    out = []
    for py in range(hp):
        slot = py & 1
        base = py * row_bytes
        for waddr in range(row_words):
            off = base + 8 * waddr
            word = int.from_bytes(pooled_bytes[off:off + 8], "little")
            out.append((py, slot, waddr, word))
    return out


def scalar_collector_words(y, m, n):
    """Expected VGU-L-07 collector row words (mt, nt, lane_i, is_pad, word64)."""
    mt_cnt, nt_cnt = cdiv(m, 8), cdiv(n, 8)
    out = []
    for mt in range(mt_cnt):
        for nt in range(nt_cnt):
            for i in range(8):
                r = 8 * mt + i
                is_pad = 1 if r >= m else 0
                if is_pad:
                    word = 0
                else:
                    b = bytearray(8)
                    for j in range(8):
                        c = 8 * nt + j
                        b[j] = (int(y[r, c]) & 0xFF) if c < n else 0
                    word = int.from_bytes(b, "little")
                out.append((mt, nt, i, is_pad, word))
    return out


def scalar_slot_writes(y, hout, wout, n):
    """Independent half-row and full-row slot writes in controller tile order (PK-B-01/02)."""
    m = hout * wout
    mt_cnt, nt_cnt = cdiv(m, 8), n // 8
    out = []
    for mt in range(mt_cnt):
        for nt in range(nt_cnt):
            for i in range(0, 8, 2):
                r0 = 8 * mt + i
                if r0 >= m:
                    continue
                oh, ow0 = divmod(r0, wout)
                py, px = oh // 2, ow0 // 2
                slot = py & 1
                waddr = px * nt_cnt + nt
                is_odd = oh & 1
                b = bytearray(8)
                for j in range(8):
                    c = 8 * nt + j
                    if is_odd == 0:
                        v = max(int(y[r0, c]), int(y[r0 + 1, c]))
                    else:
                        r_even0 = (2 * py) * wout + 2 * px
                        v = max(int(y[r_even0, c]), int(y[r_even0 + 1, c]),
                                int(y[r0, c]), int(y[r0 + 1, c]))
                    b[j] = v & 0xFF
                out.append((slot, waddr, is_odd, int.from_bytes(b, "little")))
    return out


# ----------------------------------------------------------------------------- operand synthesis
def direct_conv(x, wt, j):
    """Direct 3x3 convolution without im2col."""
    xp = np.zeros((j.wg_h + 2 * j.wg_pad, j.wg_w + 2 * j.wg_pad, j.wg_cin), dtype=np.int64)
    xp[j.wg_pad:j.wg_pad + j.wg_h, j.wg_pad:j.wg_pad + j.wg_w] = x
    w4 = wt.astype(np.int64).reshape(3, 3, j.wg_cin, j.n)
    acc = np.zeros((j.wg_hout, j.wg_wout, j.n), dtype=np.int64)
    for kh in range(3):
        for kw in range(3):
            acc += np.tensordot(xp[kh:kh + j.wg_hout, kw:kw + j.wg_wout], w4[kh, kw], axes=([2], [0]))
    return acc.reshape(j.m, j.n)


def packed_a_from_mat(amat, j):
    """ABI 1.0 Packed-A from logical A[M, K]."""
    ap = np.zeros((j.mt * 8, j.q * 64), dtype=np.int8)
    ap[:j.m, :j.eff_k] = amat
    out = bytearray()
    for mt in range(j.mt):
        nt_loop = 1 if j.a_bcast else j.nt
        for _ in range(nt_loop):
            for q in range(j.q):
                out += ap[8 * mt:8 * mt + 8, 64 * q:64 * q + 64].T.tobytes()
    return bytes(out)


def packed_b_from_mat(bmat, j):
    """ABI 1.0 Packed-B from logical B[K, N]."""
    bp = np.zeros((j.q * 64, j.nt * 8), dtype=np.int8)
    bp[:j.eff_k, :j.n] = bmat
    out = bytearray()
    for _ in range(j.mt):
        for nt in range(j.nt):
            for q in range(j.q):
                out += bp[64 * q:64 * q + 64, 8 * nt:8 * nt + 8].tobytes()
    return bytes(out)


def _target_y_pattern(j, rng):
    """Build directed target INT8 matrix Y[M, N] for non-WG directed PK patterns."""
    m, n = j.m, j.n
    hout, wout = j.hout, j.wout
    y = np.zeros((hout, wout, n), dtype=np.int8)
    if j.data in ("win00", "win01", "win10", "win11"):
        dy_m, dx_m = int(j.data[3]), int(j.data[4])
        for py in range(hout // 2):
            for px in range(wout // 2):
                for c in range(n):
                    if j.vgu_relu:
                        base = int((py * 13 + px * 7 + c * 3) % 60) + 1
                        vals = [base, base + 5, base + 10, base + 15]
                    else:
                        base = -120 + int((py * 11 + px * 5 + c * 3) % 80)
                        vals = [base, base + 4, base + 8, base + 12]
                    non_max = vals[:3]
                    k = 0
                    for dy in (0, 1):
                        for dx in (0, 1):
                            if (dy, dx) == (dy_m, dx_m):
                                y[2 * py + dy, 2 * px + dx, c] = np.int8(vals[3])
                            else:
                                y[2 * py + dy, 2 * px + dx, c] = np.int8(non_max[k])
                                k += 1
        return y.reshape(m, n)
    if j.data == "all_neg128":
        y[:] = np.int8(-128)
        return y.reshape(m, n)
    if j.data == "all_equal":
        for py in range(hout // 2):
            for px in range(wout // 2):
                for c in range(n):
                    v = -128 + ((py * 17 + px * 9 + c * 5) % 256)
                    if j.vgu_relu and v < 0:
                        v = (v & 0x7F)
                    y[2 * py:2 * py + 2, 2 * px:2 * px + 2, c] = np.int8(v)
        return y.reshape(m, n)
    if j.data == "signed_traps":
        quads = [
            (-128, -1, 0, 127), (-128, -64, -2, -1), (-1, 1, -128, 0),
            (-127, 126, -128, -2), (0, -1, -2, -3), (-50, -100, -10, -128),
            (127, -128, 127, -1), (-128, -128, -128, -127),
        ]
        for py in range(hout // 2):
            for px in range(wout // 2):
                for c in range(n):
                    q = quads[(py * 7 + px * 3 + c) % len(quads)]
                    rot = (py + px + c) % 4
                    q = q[rot:] + q[:rot]
                    y[2 * py, 2 * px, c] = np.int8(q[0])
                    y[2 * py, 2 * px + 1, c] = np.int8(q[1])
                    y[2 * py + 1, 2 * px, c] = np.int8(q[2])
                    y[2 * py + 1, 2 * px + 1, c] = np.int8(q[3])
        return y.reshape(m, n)
    if j.data == "ramp":
        for oh in range(hout):
            for ow in range(wout):
                for c in range(n):
                    v = ((oh * 29 + ow * 7 + c * 3 + 1) % 255) - 127
                    if j.vgu_relu and v < 0:
                        v = abs(v) % 128
                    y[oh, ow, c] = np.int8(v)
        return y.reshape(m, n)
    return None


def make_operands(j, rng, shared):
    """Synthesize (a_mat_or_x, b_mat, acc, bias, m0, sh) for a legal job."""
    if j.wg_en:
        if j.data == "complement":
            x = (~shared["last_wg_x"]).astype(np.int8)
            wt = shared["last_wg_wt"]
        else:
            shape = (j.wg_h, j.wg_w, j.wg_cin)
            if j.data == "ramp":
                iy, ix, ic = np.indices(shape)
                x = (((iy * 23 + ix * 7 + ic * 3 + 1) % 255) - 127).astype(np.int8)
            else:
                x = rng.integers(-128, 128, shape, dtype=np.int16).astype(np.int8)
            wt = rng.integers(-127, 128, (9 * j.wg_cin, j.n), dtype=np.int16).astype(np.int8)
        shared["last_wg_x"], shared["last_wg_wt"] = x, wt
        acc = direct_conv(x, wt, j)
        bias = rng.integers(-1500, 1500, j.n, dtype=np.int64)
        m0 = rng.integers(1 << 30, 1 << 31, j.n, dtype=np.int64)
        sh = rng.integers(36, 43, j.n, dtype=np.int64)
        return x, wt, acc, bias, m0, sh

    # Legacy fixed MNIST mode (PP-01..PP-05): keep |acc + bias| < 65,535 so PP-02 16-bit clamp
    # is exact and non-zero outputs span the 5,440-byte output tile array.
    if j.cnn_int8 and not j.vgu_en:
        amat = rng.integers(-50, 60, (j.m, j.eff_k), dtype=np.int16).astype(np.int8)
        bmat = rng.integers(-50, 60, (j.eff_k, j.n), dtype=np.int16).astype(np.int8)
        acc = amat.astype(np.int64) @ bmat.astype(np.int64)
        assert int(np.max(np.abs(acc + MNIST_FIXED_BIAS))) < 65535
        return amat, bmat, acc, MNIST_FIXED_BIAS, MNIST_FIXED_M0, MNIST_FIXED_SHIFT

    if j.data == "complement":
        amat = (~shared["last_a"]).astype(np.int8)
        bmat = shared["last_b"]
        bias, m0, sh = shared["last_vgu"]
        acc = amat.astype(np.int64) @ bmat.astype(np.int64)
        return amat, bmat, acc, bias, m0, sh

    if j.data == "rounding_ties":
        assert j.eff_k >= j.n
        amat = np.zeros((j.m, j.eff_k), dtype=np.int8)
        bmat = np.zeros((j.eff_k, j.n), dtype=np.int8)
        bias = np.zeros(j.n, dtype=np.int64)
        m0 = np.full(j.n, 1 << 30, dtype=np.int64)
        sh = np.full(j.n, 31, dtype=np.int64)
        for c in range(j.n):
            bmat[c, c] = 1
            if c % 4 == 0:
                bias[c] = 1 if (c % 8 == 0) else -1
                amat[:, c] = rng.integers(-60, 61, j.m, dtype=np.int16).astype(np.int8) * 2
            elif c % 4 == 1:
                sh[c] = 32
                bias[c] = 2
                amat[:, c] = (rng.integers(-30, 31, j.m, dtype=np.int16) * 4).astype(np.int8)
            elif c % 4 == 2:
                m0[c] = (1 << 31) - 1
                bias[c] = -1
                amat[:, c] = rng.integers(-64, 64, j.m, dtype=np.int16).astype(np.int8)
            else:
                sh[c] = 62 if (c == j.n - 1) else 40
                m0[c] = (1 << 30) + c * 1024
                bias[c] = (1 << (int(sh[c]) - 31)) if sh[c] <= 40 else (1 << 29)
                amat[:, c] = rng.integers(-128, 128, j.m, dtype=np.int16).astype(np.int8)
        acc = amat.astype(np.int64) @ bmat.astype(np.int64)
        shared["last_a"], shared["last_b"], shared["last_vgu"] = amat, bmat, (bias, m0, sh)
        return amat, bmat, acc, bias, m0, sh

    target_y = _target_y_pattern(j, rng)
    if target_y is not None and j.vgu_en and j.eff_k >= j.n:
        amat = np.zeros((j.m, j.eff_k), dtype=np.int8)
        bmat = np.zeros((j.eff_k, j.n), dtype=np.int8)
        amat[:, :j.n] = target_y
        for c in range(j.n):
            bmat[c, c] = 2
        bias = np.zeros(j.n, dtype=np.int64)
        m0 = np.full(j.n, 1 << 30, dtype=np.int64)
        sh = np.full(j.n, 31, dtype=np.int64)
        acc = amat.astype(np.int64) @ bmat.astype(np.int64)
        shared["last_a"], shared["last_b"], shared["last_vgu"] = amat, bmat, (bias, m0, sh)
        return amat, bmat, acc, bias, m0, sh

    amat = rng.integers(-128, 128, (j.m, j.eff_k), dtype=np.int16).astype(np.int8)
    bmat = rng.integers(-127, 128, (j.eff_k, j.n), dtype=np.int16).astype(np.int8)
    acc = amat.astype(np.int64) @ bmat.astype(np.int64)
    bias = rng.integers(-1200, 1200, j.n, dtype=np.int64)
    m0 = rng.integers(1 << 30, 1 << 31, j.n, dtype=np.int64)
    sh = rng.integers(34, 41, j.n, dtype=np.int64)
    shared["last_a"], shared["last_b"], shared["last_vgu"] = amat, bmat, (bias, m0, sh)
    return amat, bmat, acc, bias, m0, sh


# ----------------------------------------------------------------------------- DDR image + guard check
class Writer:
    def __init__(self, path):
        self.path, self.lines = path, []

    def add(self, s):
        self.lines.append(s)

    def close(self):
        data = ("\n".join(self.lines) + "\n").encode("utf-8")
        self.path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()


def ddr_words(regions, post_c_guard=0, c_region=None):
    """Reserve every rounded live allocation BEFORE placing surrounding guards."""
    ddr = {}
    live_ranges = []
    for base, payload, suffix in regions:
        end = base + rnd8(len(payload))
        live_ranges.append((base, end))
        for offset in range(0, len(payload), 8):
            addr = base + offset
            if addr in ddr:
                raise ValueError(f"overlapping live DDR payload at 0x{addr:08x}")
            beat = payload[offset:offset + 8].ljust(8, bytes([suffix]))
            ddr[addr] = int.from_bytes(beat, "little")

    guard_val = int.from_bytes(bytes([POISON_GUARD]) * 8, "little")
    guard_addrs = set()

    def try_guard(addr):
        if addr < 0 or addr >= (1 << 64):
            return
        if addr in ddr:
            return
        for lo, hi in live_ranges:
            if lo <= addr < hi:
                return
        ddr[addr] = guard_val
        guard_addrs.add(addr)

    for base, payload, _ in regions:
        end = base + rnd8(len(payload))
        for addr in range(base - GUARD, base, 8):
            try_guard(addr)
        for addr in range(end, end + GUARD, 8):
            try_guard(addr)

    if post_c_guard > 0 and c_region is not None:
        c_base, c_len = c_region
        c_end = c_base + rnd8(c_len)
        for addr in range(c_end, min(c_end + post_c_guard, APER_LAST + 1), 8):
            try_guard(addr)

    return ddr, sorted(guard_addrs), live_ranges


def check_ddr_and_guards(path, regions, guard_addrs, live_ranges):
    """Decode emitted ddr.txt and verify live bytes and strict guard non-overlap."""
    with path.open(encoding="utf-8") as stream:
        words = {int(addr, 16): bytes.fromhex(val)[::-1]
                 for addr, val in (line.split() for line in stream if line.strip())}

    for base, payload, suffix in regions:
        end = base + rnd8(len(payload))
        for addr in range(base, end, 8):
            off = addr - base
            valid = payload[off:off + 8]
            expected = valid + bytes([suffix]) * (8 - len(valid))
            observed = words.get(addr)
            if observed != expected:
                actual = observed.hex() if observed is not None else "missing"
                raise ValueError(f"{path.parent.name} live DDR 0x{addr:08x}: "
                                 f"expected {expected.hex()}, found {actual}")

    guard_bytes = bytes([POISON_GUARD]) * 8
    for gaddr in guard_addrs:
        for lo, hi in live_ranges:
            if lo <= gaddr < hi:
                raise ValueError(f"{path.parent.name} guard overlap: guard 0x{gaddr:08x} "
                                 f"falls inside live span [0x{lo:08x}, 0x{hi:08x})")
        observed = words.get(gaddr)
        if observed != guard_bytes:
            actual = observed.hex() if observed is not None else "missing"
            raise ValueError(f"{path.parent.name} guard 0x{gaddr:08x}: "
                             f"expected {guard_bytes.hex()}, found {actual}")


# ----------------------------------------------------------------------------- coverage bins
def peak_live_slots(hout: int, wout: int) -> int:
    """PK-B-02. A tile owns eight consecutive positions in row-major order."""
    # An interior pool-row boundary is 2*py*wout. A tile that crosses it
    # writes the next pair's even row before the previous pair can emit.
    # Legal widths are even, so py=1 splits a tile iff wout == 2 mod 4.
    return 2 if hout >= 4 and wout % 4 == 2 else 1


def coverage_bins(j, cmds):
    """Bins a job witnesses when it passes cleanly (runtime bins are gated on observed events in TB)."""
    b = {
        f"pk_{j.pk_en}",
        f"wg_{j.wg_en}",
        f"opts_trim{j.trim_k}_pipe{j.dma_pipe}",
        f"out_{'vgu' if j.vgu_en else 'fixed' if j.cnn_int8 else 'raw'}",
    }
    if j.vgu_en:
        b.add(f"act_{'relu' if j.vgu_relu else 'none'}")
    if j.use_retained_staging:
        b.add("retained_staging_consumed")
    if not j.pk_en:
        if j.stage_pk_geom not in (None, 0):
            b.add("pk_off_nonzero_staged_geom")
        return b

    b.add(f"n_{j.n}")
    b.add(f"nt_{j.nt}")
    b.add(f"mmod8_{j.m % 8}")
    if j.wout == 8:
        b.add("wout_eq8")
    if j.wout == 128:
        b.add("wout_eq128")
    if j.hout == 2:
        b.add("hout_eq2")
    if j.m == MAX_M:
        b.add("m_eq1024")
    if j.mt * j.nt * (3 * j.q + 2) == MAX_ACTIONS:
        b.add("max_actions_65536")
    if (j.wout % 8) != 0:
        b.add("straddle_tiles")
    else:
        b.add("non_straddle_tiles")
    b.add(f"peak_slots_{peak_live_slots(j.hout, j.wout)}")
    if j.wp * j.nt == 256:
        b.add("slot_full_256")
    row_bytes = j.wp * j.n
    if row_bytes == CMD_MAX:
        b.add("row_bytes_eq512")
    elif row_bytes > CMD_MAX:
        b.add("row_bytes_gt512")
    else:
        b.add("row_bytes_lt512")
    if len(cmds) > j.hp:
        b.add("multi_cmd_row")
    if (j.c_base & 0xFFF) == 0xFF8:
        b.add("c_base_0xff8")
    for _, _, caddr, nb in cmds:
        if ((caddr + nb) & 0xFFF) == 0:
            b.add("row_ends_at_4k")
        if (caddr >> 12) != ((caddr + nb - 1) >> 12):
            b.add("row_crosses_4k")
    if j.c_base + j.c_span - 1 == APER_LAST:
        b.add("c_at_aper_end")
    if j.data in ("win00", "win01", "win10", "win11", "all_neg128",
                  "all_equal", "signed_traps", "rounding_ties", "ramp", "complement"):
        b.add(f"data_{j.data}")
    if j.delay_final_b > 0:
        b.add("delayed_final_b")
    if j.bresp_err_aw > 0:
        b.add("bresp_error")
    if j.abort_after_aw > 0 or j.abort_after_cyc > 0 or j.abort_phase > 0:
        b.add("soft_reset_abort")
        if j.abort_phase == 2:
            b.add("abort_phase_collect")
        elif j.abort_phase == 3:
            b.add("abort_phase_emit")
    if j.abort_bus_cond == 1:
        b.add("abort_bus_mid_rmw")
    elif j.abort_bus_cond == 2:
        b.add("abort_bus_aw_stall")
    elif j.abort_bus_cond == 3:
        b.add("abort_bus_w_stall")
    elif j.abort_bus_cond == 4:
        b.add("abort_bus_b_wait")
    if j.iso_abort_cyc > 0 or j.iso_abort_bus > 0:
        b.add("iso_abort")
    if j.restage_after_cyc > 0 or j.restage_phase > 0:
        b.add("mid_job_restage")
        if j.restage_phase == 2:
            b.add("restage_phase_collect")
        elif j.restage_phase == 3:
            b.add("restage_phase_emit")
    b.add(f"pk_wg{j.wg_en}_d2{int(j.trim_k and j.dma_pipe)}")
    return b


# ----------------------------------------------------------------------------- emission
def emit_job(j, outdir, check, shared):
    rng = np.random.default_rng(j.seed)
    err, pk_reason, wg_reason = expected_error(j)
    d = outdir / j.name
    d.mkdir(parents=True, exist_ok=True)
    legal = err == 0

    regions, digests = [], {}
    cexp, cmds, col_words, slot_writes, emit_rds = [], [], [], [], []
    cov = set()
    pooled_digest = ""
    bias = m0 = sh = None

    if legal:
        a_or_x, bmat, acc, bias, m0, sh = make_operands(j, rng, shared)
        if j.wg_en:
            regions.append((j.a_base, a_or_x.tobytes(), POISON_SUFFIX))
            if check:
                wg_g = WgGeometry(j.wg_h, j.wg_w, j.wg_cin, j.wg_pad, j.n)
                ref_a = wg_reference_span(a_or_x, wg_g)
                amat_ref = np.frombuffer(ref_a, np.int8).reshape(j.mt, j.nt, j.q, 64, 8)[:, 0]
                amat_ref = amat_ref.transpose(0, 3, 1, 2).reshape(j.mt * 8, j.q * 64)[:j.m, :j.eff_k].astype(np.int64)
                assert np.array_equal(amat_ref @ bmat.astype(np.int64), acc), f"WG conv mismatch in {j.name}"
        else:
            regions.append((j.a_base, packed_a_from_mat(a_or_x, j), 0))
        regions.append((j.b_base, packed_b_from_mat(bmat, j), 0))
        regions.append((j.c_base, bytes([POISON_C]) * j.c_span, 0))

        if j.vgu_en:
            y8 = vgu_requant(acc, bias, m0, sh, j.vgu_relu)
            col_words = scalar_collector_words(y8, j.m, j.n)
            if j.pk_en:
                pooled_bytes = scalar_pool_nhwc(y8, j.hout, j.wout, j.n)
                pooled_digest = hashlib.sha256(pooled_bytes).hexdigest()
                cmds = scalar_row_commands(j.c_base, j.hout, j.wout, j.n)
                slot_writes = scalar_slot_writes(y8, j.hout, j.wout, j.n)
                emit_rds = scalar_emit_reads(pooled_bytes, j.hout, j.wout, j.n)
                if check:
                    pg = PoolGeometry(j.hout, j.wout, j.n, j.pk_op)
                    assert not golden_reject_reasons(pg, m=j.m, vgu_en=True, cnn_int8=False), j.name
                    ref_p = reference_pool(y8.reshape(j.hout, j.wout, j.n), pg).tobytes()
                    assert pooled_bytes == ref_p, f"reference_pool mismatch in {j.name}"
                    p_acc = scalar_pool_int32(acc, j.hout, j.wout, j.n)
                    y_from_pacc = vgu_requant(p_acc, bias, m0, sh, j.vgu_relu).tobytes()
                    assert pooled_bytes == y_from_pacc, f"PK-O-01 monotonicity mismatch in {j.name}"
                    assert sum(nb for _, _, _, nb in cmds) == j.c_span, j.name
                    assert len(emit_rds) == j.hp * j.wp * j.nt, j.name
                assert len(pooled_bytes) == j.c_span
                for off in range(0, j.c_span, 8):
                    cexp.append((j.c_base + off, int.from_bytes(pooled_bytes[off:off + 8], "little"), 0xFF))
            else:
                cbytes = bytearray(j.c_span)
                for mt, nt, i, _, word in col_words:
                    t = mt * j.nt + nt
                    cbytes[t * 64 + 8 * i:t * 64 + 8 * i + 8] = word.to_bytes(8, "little")
                for off in range(0, j.c_span, 8):
                    cexp.append((j.c_base + off, int.from_bytes(cbytes[off:off + 8], "little"), 0xFF))
        elif j.cnn_int8:
            # Exact PP-01..PP-05 fixed MNIST INT8 output (all 5,440 bytes verified, mask=0xFF)
            y8 = vgu_requant(acc, bias, m0, sh, relu=1)
            col_words = scalar_collector_words(y8, j.m, j.n)
            cbytes = bytearray(j.c_span)
            for mt, nt, i, _, word in col_words:
                t = mt * j.nt + nt
                cbytes[t * 64 + 8 * i:t * 64 + 8 * i + 8] = word.to_bytes(8, "little")
            assert any(b != 0 for b in cbytes), f"fixed MNIST output unexpectedly all-zero in {j.name}"
            for off in range(0, j.c_span, 8):
                cexp.append((j.c_base + off, int.from_bytes(cbytes[off:off + 8], "little"), 0xFF))
        else:
            accp = np.zeros((j.mt * 8, j.nt * 8), dtype=np.int64)
            accp[:j.m, :j.n] = acc
            cbytes = bytearray()
            for mt in range(j.mt):
                for nt in range(j.nt):
                    cbytes += accp[8 * mt:8 * mt + 8, 8 * nt:8 * nt + 8].astype("<i4").tobytes()
            for off in range(0, j.c_span, 8):
                cexp.append((j.c_base + off, int.from_bytes(cbytes[off:off + 8], "little"), 0xFF))

        cov |= coverage_bins(j, cmds)
    else:
        if check and j.pk_en:
            pg = PoolGeometry(j.hout, j.wout, j.n, j.pk_op)
            gr = golden_reject_reasons(pg, m=j.m, vgu_en=bool(j.vgu_en), cnn_int8=bool(j.cnn_int8))
            reason_map = {"mode": PK_R_MODE, "op": PK_R_OP, "geometry": PK_R_GEOM,
                          "m_mismatch": PK_R_MMIS, "channels": PK_R_CHAN}
            if pk_reason != PK_R_CLEAR:
                assert gr and reason_map.get(gr[0]) == pk_reason, (j.name, gr, pk_reason)
            elif j.m > MAX_M or j.n < 1:
                # Confirmed d79c4fe: golden.py tags M>1024 and N=0 as "abi" (PK_STS=0)
                assert gr == ["abi"], (j.name, gr)
        # Provide known-valid VGU coefficients on every VGU reject job so stale/reset M0=0/S=0
        # can never introduce an unintended extra VGU-Q-13 rejection cause.
        if j.vgu_en:
            bias = np.zeros(VGU_MAX_N, dtype=np.int64)
            m0 = np.full(VGU_MAX_N, 1 << 30, dtype=np.int64)
            sh = np.full(VGU_MAX_N, 31, dtype=np.int64)
        regions.append((A_DEF, bytes([0x11]) * 64, 0))
        cov.add(f"err_code_{err}")
        cov.add(f"pk_reason_{pk_reason}")
        if j.wg_en and wg_reason:
            cov.add(f"wg_reason_{wg_reason}")

    if j.name.startswith("cross_pk"):
        cov.add(j.name)

    ddr, guard_addrs, live_ranges = ddr_words(
        regions,
        post_c_guard=GUARD_C_POST if legal else 0,
        c_region=(j.c_base, j.c_span) if legal else None,
    )

    pk_geom_word = (j.stage_pk_geom if j.stage_pk_geom is not None
                    else pack_pk_geom(j.wout, j.hout, j.pk_op))
    wg_geom_word = (j.stage_wg_geom if j.stage_wg_geom is not None
                    else pack_wg_geom(j.wg_w, j.wg_h, j.wg_cin, j.wg_pad))

    exp_actions = (j.mt * j.nt * (3 * j.q + 2)) if legal else 0
    exp_b_bytes = (j.mt * j.nt * sum(j.vk(q) for q in range(j.q)) * 8 if j.trim_k else j.b_span) if legal else 0
    exp_a_bytes = 0
    if legal and j.wg_en:
        # WG-F-01 aligns each row independently. An unaligned row boundary
        # shares a beat between its two transfers. WG never rereads for K/N.
        row_bytes = j.wg_w * j.wg_cin
        exp_a_bytes = sum(rnd8((row + 1) * row_bytes) - 8 * (row * row_bytes // 8)
                          for row in range(j.wg_h))
    elif legal:
        # PROFILE.md: A broadcast reduces the address span. Each N tile
        # still transfers its own Packed-A chunk.
        a_tile_bytes = (sum(j.vk(q) for q in range(j.q)) * 8 if j.trim_k else j.q * 512)
        exp_a_bytes = j.mt * j.nt * a_tile_bytes
    exp_peak_slots = peak_live_slots(j.hout, j.wout) if (legal and j.pk_en) else 0

    w = Writer(d / "job.txt")
    vals = dict(
        pk_geom=pk_geom_word,
        wg_geom=wg_geom_word,
        hout=j.hout, wout=j.wout, hp=j.hp, wp=j.wp,
        m=j.m, n=j.n, k=j.eff_k, mt=j.mt, nt=j.nt, q=j.q,
        pk_en=j.pk_en, pk_op=j.pk_op, vgu_en=j.vgu_en, vgu_relu=j.vgu_relu,
        cnn_int8=j.cnn_int8, wg_en=j.wg_en, trim_k=j.trim_k, dma_pipe=j.dma_pipe,
        a_bcast=j.a_bcast,
        a_base=j.a_base, b_base=j.b_base, c_base=j.c_base,
        a_span=j.a_span, b_span=j.b_span, c_span=j.c_span,
        exp_err=err, exp_pk_reason=pk_reason, exp_wg_reason=wg_reason,
        exp_actions=exp_actions,
        exp_a_bytes=exp_a_bytes,
        exp_b_bytes=exp_b_bytes,
        exp_c_bytes=j.c_span if legal else 0,
        exp_row_bytes=(j.wp * j.n) if (legal and j.pk_en) else 0,
        exp_cmds_per_row=cdiv(j.wp * j.n, CMD_MAX) if (legal and j.pk_en) else 0,
        exp_cmds=len(cmds),
        exp_col_words=len(col_words),
        exp_slot_writes=len(slot_writes),
        exp_emit_rds=len(emit_rds),
        exp_guards=len(guard_addrs),
        exp_peak_slots=exp_peak_slots,
        n_cexp=len(cexp),
        abort_after_aw=j.abort_after_aw,
        abort_after_cyc=j.abort_after_cyc,
        abort_phase=j.abort_phase,
        abort_bus_cond=j.abort_bus_cond,
        iso_abort_cyc=j.iso_abort_cyc,
        iso_abort_bus=j.iso_abort_bus,
        restage_after_cyc=j.restage_after_cyc,
        restage_phase=j.restage_phase,
        restage_pk_geom=j.restage_pk_geom,
        restage_ctrl=j.restage_ctrl,
        use_retained_staging=j.use_retained_staging,
        direct_overlap=j.direct_overlap,
        leave_reject_sticky=j.leave_reject_sticky,
        prove_start_clear=j.prove_start_clear,
        bresp_err_aw=j.bresp_err_aw,
        delay_final_b=j.delay_final_b,
    )
    for k_name, v in vals.items():
        w.add(f"{k_name} {v & 0xFFFFFFFFFFFFFFFF:x}")
    if j.idle_recover:
        w.add("idle_recover 1")
    if j.quiesce_coeff:
        w.add("quiesce_coeff 1")
    if j.cmp_with:
        w.add(f"cmp_with {shared['index'][j.cmp_with]:x}")
    if j.vgu_en and bias is not None:
        n_emit = j.n if legal else VGU_MAX_N
        for c in range(n_emit):
            w.add(f"vgu_coef {c:x} {int(bias[c]) & 0xFFFFFFFF:x} {int(m0[c]):x} {int(sh[c]):x}")
    for b_name in sorted(cov):
        w.add(f"cov {b_name}")
    w.add("end 0")
    digests["job"] = w.close()

    w = Writer(d / "ddr.txt")
    for addr in sorted(ddr):
        w.add(f"{addr:x} {ddr[addr]:016x}")
    digests["ddr"] = w.close()
    if check:
        check_ddr_and_guards(d / "ddr.txt", regions, guard_addrs, live_ranges)

    w = Writer(d / "guards.txt")
    for gaddr in guard_addrs:
        w.add(f"{gaddr:x}")
    digests["guards"] = w.close()

    w = Writer(d / "exp_c.txt")
    for addr, val, msk in cexp:
        w.add(f"{addr:x} {val:016x} {msk:02x}")
    digests["exp_c"] = w.close()

    w = Writer(d / "exp_cmd.txt")
    for tile_emit, py, addr, nb in cmds:
        w.add(f"{tile_emit:x} {py:x} {addr:x} {nb:x}")
    digests["exp_cmd"] = w.close()

    w = Writer(d / "exp_col.txt")
    for mt, nt, lane_i, is_pad, word in col_words:
        w.add(f"{mt:x} {nt:x} {lane_i:x} {is_pad:x} {word:016x}")
    digests["exp_col"] = w.close()

    w = Writer(d / "exp_buf.txt")
    for slot, waddr, is_odd, word in slot_writes:
        w.add(f"{slot:x} {waddr:x} {is_odd:x} {word:016x}")
    digests["exp_buf"] = w.close()

    w = Writer(d / "exp_emit_rd.txt")
    for py, slot, waddr, word in emit_rds:
        w.add(f"{py:x} {slot:x} {waddr:x} {word:016x}")
    digests["exp_emit_rd"] = w.close()

    return dict(
        name=j.name,
        geometry=[j.hout, j.wout, j.n, j.pk_op],
        gemm=[j.m, j.n, j.eff_k],
        options=dict(pk_en=j.pk_en, vgu_en=j.vgu_en, vgu_relu=j.vgu_relu,
                     cnn_int8=j.cnn_int8, wg_en=j.wg_en, trim_k=j.trim_k,
                     dma_pipe=j.dma_pipe, a_bcast=j.a_bcast),
        seed=j.seed,
        data=j.data,
        exp_err=err,
        exp_pk_reason=pk_reason,
        exp_wg_reason=wg_reason,
        c_span=j.c_span,
        cmds=len(cmds),
        guard_words=len(guard_addrs),
        pooled_sha256=pooled_digest,
        files=digests,
        cov=sorted(cov),
        req=j.req,
        note=j.note,
    )


# ----------------------------------------------------------------------------- campaigns
def build_campaign(kind, master_seed):
    jobs = []

    def add(**kw):
        jobs.append(Job(**kw))
        return jobs[-1]

    seed = iter(range(master_seed, master_seed + 100000))

    # 1. Core C-D2 envelope & boundary shapes (PK=1, WG=0), RELU and NONE, all N in {8,16,24,32}
    envelope = [
        ("env_min_2x8_n8_relu",      2,   8,  8, 32, 1, "ramp",         "minimum Hout=2, Wout=8, N=8, RELU"),
        ("env_min_2x8_n8_none",      2,   8,  8, 32, 0, "signed_traps", "minimum Hout=2, Wout=8, N=8, NONE signed traps"),
        ("env_w128_h2_n8_none",      2, 128,  8, 32, 0, "random",       "Wout=128 max, Hout=2 min, N=8, row=512B exact"),
        ("env_w128_h8_n32_full",     8, 128, 32, 32, 0, "random",       "M=1024 max, Wout=128, N=32, slot full 256 words, 4x512B cmds"),
        ("env_h128_w8_n16_maxm",   128,   8, 16, 32, 1, "random",       "M=1024 max, Hout=128, Wout=8, N=16, 64 pooled rows"),
        ("env_cifar_p1_32x32_n16",  32,  32, 16, 32, 1, "random",       "CIFAR pool1 shape 32x32x16 RELU"),
        ("env_cifar_p2_16x16_n32",  16,  16, 32, 32, 1, "random",       "CIFAR pool2 shape 16x16x32 RELU"),
        ("env_strad_4x12_n24_none",  4,  12, 24, 32, 0, "signed_traps", "straddling Wout=12, N=24 (NT=3), peak 2 slots, NONE"),
        ("env_strad_6x10_n32_mt4",   6,  10, 32, 32, 0, "random",       "straddling Wout=10, M=60 (M mod 8=4), N=32 (NT=4), peak 2 slots"),
        ("env_mnist_26x26_n8_mt4",  26,  26,  8, 32, 0, "random",       "MNIST generic shape 26x26x8, M=676 (M mod 8=4), straddle, NT=1"),
        ("env_multicmd_4x40_n32",    4,  40, 32, 32, 1, "random",       "multi-cmd row 640 B (512+128 B), Wout=40, N=32"),
        ("env_strad_multicmd_4x36",  4,  36, 32, 32, 0, "random",       "straddling + multi-cmd 576 B (512+64 B), Wout=36, N=32"),
        ("env_exact512_4x64_n16",    4,  64, 16, 32, 1, "random",       "row bytes exactly 512 B, Wout=64, N=16"),
    ]
    if kind == "smoke":
        sel = {0, 1, 2, 3, 5, 6, 7, 8, 9, 10}
        envelope = [e for i, e in enumerate(envelope) if i in sel]
    for nm, ho, wo, n, k, relu, data, note in envelope:
        add(name=nm, hout=ho, wout=wo, n=n, k=k, vgu_relu=relu, data=data, seed=next(seed), note=note,
            req=["PK-T-01", "PK-T-02", "PK-T-03", "PK-O-01", "PK-O-02", "PK-B-01", "PK-B-02",
                 "PK-B-03", "PK-B-04", "PK-L-01", "PK-F-01", "PK-F-02", "PK-F-03"])

    # 2. Directed numeric & window-position witnesses (PK-T-02, PK-O-01/02)
    for pos in ("win00", "win01", "win10", "win11"):
        for relu in (1, 0):
            add(name=f"dir_{pos}_{'relu' if relu else 'none'}", hout=4, wout=12, n=16, k=32,
                vgu_relu=relu, data=pos, seed=next(seed),
                note=f"single max at {pos} ({'RELU' if relu else 'NONE'})",
                req=["PK-T-02", "PK-O-01", "PK-O-02"])
    add(name="dir_all_neg128_none", hout=4, wout=10, n=24, k=32, vgu_relu=0, data="all_neg128",
        seed=next(seed), note="-128 identity everywhere in NONE mode, straddle",
        req=["PK-T-02", "PK-O-02"])
    add(name="dir_all_equal_none", hout=6, wout=10, n=16, k=32, vgu_relu=0, data="all_equal",
        seed=next(seed), note="all-equal windows (ties) in NONE mode, M mod 8=4",
        req=["PK-T-02", "PK-O-02", "PK-B-03"])
    add(name="dir_rounding_ties_none", hout=4, wout=12, n=16, k=32, vgu_relu=0, data="rounding_ties",
        seed=next(seed), note="exact +/-0.5 ulp ties verifying pool o requant = requant o pool",
        req=["PK-O-01", "PK-O-02"])
    add(name="dir_rounding_ties_relu", hout=4, wout=12, n=16, k=32, vgu_relu=1, data="rounding_ties",
        seed=next(seed), note="exact +/-0.5 ulp ties in RELU mode",
        req=["PK-O-01"])

    # 3. PK with WG on/off and D2 (trim_k, dma_pipe) on/off — paired identical seeds
    s_d2 = next(seed)
    add(name="pk_wg0_d2off", hout=6, wout=10, n=24, k=48, wg_en=0, trim_k=0, dma_pipe=0,
        vgu_relu=0, seed=s_d2, note="PK + WG=0 + D2=off, K=48 tail, M mod 8=4, straddle",
        req=["PK-T-03", "PK-F-02"])
    add(name="pk_wg0_d2on", hout=6, wout=10, n=24, k=48, wg_en=0, trim_k=1, dma_pipe=1,
        vgu_relu=0, seed=s_d2, cmp_with="pk_wg0_d2off",
        note="PK + WG=0 + D2=on, C identical to D2=off",
        req=["PK-T-03", "PK-F-02"])
    add(name="pk_wg0_trim1_pipe0", hout=4, wout=12, n=16, k=70, wg_en=0, trim_k=1, dma_pipe=0,
        vgu_relu=0, seed=next(seed), note="PK + trim_k=1, dma_pipe=0, Q=2", req=["PK-T-03", "PK-F-02"])
    add(name="pk_wg0_trim0_pipe1", hout=4, wout=12, n=16, k=70, wg_en=0, trim_k=0, dma_pipe=1,
        vgu_relu=1, seed=next(seed), note="PK + trim_k=0, dma_pipe=1, Q=2", req=["PK-T-03", "PK-F-02"])

    wg_cases = [
        ("wg_strad_4x12_n24",  4, 12,  8, 1, 24, 0, "WG SAME + PK straddle 4x12x24 NONE"),
        ("wg_valid_4x10_n8",   6, 12,  4, 0,  8, 0, "WG VALID -> 4x10x8 straddle NONE"),
        ("wg_cifar_p2_16x16", 16, 16, 16, 1, 32, 1, "WG SAME + PK CIFAR pool2 16x16x32 RELU"),
    ]
    if kind == "full":
        wg_cases.append(("wg_cifar_p1_32x32", 32, 32, 16, 1, 16, 1, "WG SAME + PK CIFAR pool1 32x32x16 RELU"))
        wg_cases.append(("wg_mnist_26x26",    28, 28,  1, 0,  8, 0, "WG VALID + PK MNIST 26x26x8 NONE"))
    for nm, wh, ww, wcin, wpad, n, relu, note in wg_cases:
        ho = wh + 2 * wpad - 2
        wo = ww + 2 * wpad - 2
        ps = next(seed)
        add(name=f"{nm}_d2off", hout=ho, wout=wo, n=n, wg_en=1, wg_h=wh, wg_w=ww, wg_cin=wcin,
            wg_pad=wpad, trim_k=0, dma_pipe=0, vgu_relu=relu, seed=ps, note=f"{note} (D2 off)",
            req=["PK-T-01", "PK-T-03", "PK-L-02", "PK-F-02"])
        add(name=f"{nm}_d2on", hout=ho, wout=wo, n=n, wg_en=1, wg_h=wh, wg_w=ww, wg_cin=wcin,
            wg_pad=wpad, trim_k=1, dma_pipe=1, vgu_relu=relu, seed=ps, cmp_with=f"{nm}_d2off",
            note=f"{note} (D2 on, byte-identical to D2 off)",
            req=["PK-T-01", "PK-T-03", "PK-L-02", "PK-F-02"])

    # 4. Address / 4 KiB page / aperture / adjacency boundary witnesses (PK-F-01, PK-V-02)
    add(name="addr_c_0xff8", hout=4, wout=16, n=16, k=32, c_base=0x1080_0FF8, vgu_relu=0,
        seed=next(seed), note="C_BASE at 0x...FF8; first row crosses 4 KiB page",
        req=["PK-F-01"])
    add(name="addr_row_ends_4k", hout=4, wout=32, n=16, k=32, c_base=0x1080_0F00, vgu_relu=1,
        seed=next(seed), note="row 0 (256 B) ends exactly at 0x1080_1000 (4 KiB boundary)",
        req=["PK-F-01"])
    sz_c = (4 * 16 * 16) // 4
    add(name="addr_c_aper_last", hout=4, wout=16, n=16, k=32, c_base=APER_LAST + 1 - sz_c,
        vgu_relu=0, seed=next(seed),
        note="pooled C ends at APER_LAST (VGU tile span would exceed aperture)",
        req=["PK-V-02", "PK-F-01"])
    b_adj = Job(name="tmp", hout=4, wout=16, n=16, k=32).b_span
    add(name="addr_c_after_b_adj", hout=4, wout=16, n=16, k=32, b_base=B_DEF, c_base=B_DEF + b_adj,
        vgu_relu=0, seed=next(seed),
        note="C immediately after B (legal adjacency; guards must not overlap live spans)",
        req=["PK-V-02"])
    add(name="addr_c_before_b_pooled_fit", hout=4, wout=16, n=16, k=32, b_base=B_DEF, c_base=B_DEF - sz_c,
        vgu_relu=0, seed=next(seed),
        note="pooled C ends right before B (VGU tile span would overlap B)",
        req=["PK-V-02"])

    # 5. PK disabled (pk_en=0), consecutive mode alternation & exact+differential fixed MNIST (PK-L-03)
    add(name="pk_off_vgu_badgeom", hout=4, wout=12, n=16, k=32, pk_en=0, vgu_en=1, vgu_relu=0,
        stage_pk_geom=0x0003_FFFF, seed=next(seed),
        note="PK off, VGU NONE with invalid staged PK_GEOM", req=["PK-L-03"])
    add(name="pk_on_between", hout=4, wout=12, n=16, k=32, pk_en=1, vgu_en=1, vgu_relu=0,
        seed=next(seed), note="VGU+PK in VGU->VGU+PK->VGU->rawFC sequence", req=["PK-L-03"])
    add(name="pk_off_vgu_after", hout=4, wout=12, n=16, k=32, pk_en=0, vgu_en=1, vgu_relu=1,
        stage_pk_geom=pack_pk_geom(12, 4, 0), seed=next(seed),
        note="VGU RELU after VGU+PK with legal staged PK_GEOM", req=["PK-L-03"])
    add(name="pk_off_raw_fc", hout=1, wout=1, n=10, k=64, gemm_m=1, pk_en=0, vgu_en=0,
        stage_pk_geom=0x0003_FFFF, seed=next(seed),
        note="raw INT32 FC-like job (1x10x64) with pk_en=0 unaffected", req=["PK-T-04", "PK-L-03"])
    s_mn = next(seed)
    add(name="pk_off_fixed_mnist_ref", hout=26, wout=26, n=8, k=9, gemm_m=676, pk_en=0, vgu_en=0,
        cnn_int8=1, stage_pk_geom=0, seed=s_mn,
        note="legacy fixed MNIST exact 5,440 B reference (zero staged PK_GEOM)", req=["PK-L-03"])
    add(name="pk_off_fixed_mnist_badgeom", hout=26, wout=26, n=8, k=9, gemm_m=676, pk_en=0, vgu_en=0,
        cnn_int8=1, stage_pk_geom=0x0003_FFFF, seed=s_mn, cmp_with="pk_off_fixed_mnist_ref",
        note="legacy fixed MNIST with invalid staged PK_GEOM (exact + diff match)", req=["PK-L-03"])

    # 6. Full-campaign extra shapes
    if kind == "full":
        extra_shapes = [
            (2,  10,  8, 32, 0), (2,  14, 16, 32, 1), (2,  18, 24, 32, 0), (2,  22, 32, 32, 1),
            (4,  14,  8, 64, 0), (4,  20, 16, 64, 1), (4,  26, 24, 40, 0), (4,  30, 32, 72, 1),
            (6,  12,  8, 32, 1), (6,  14, 16, 32, 0), (6,  22, 24, 32, 1), (6,  34, 32, 32, 0),
            (8,  10,  8, 32, 0), (8,  24, 24, 32, 0), (8,  64, 32, 32, 1), (8, 126,  8, 32, 0),
            (10, 10, 16, 32, 0), (10, 20, 32, 32, 1), (12, 14, 24, 32, 0), (14, 18, 16, 32, 1),
            (16, 64, 16, 32, 0), (32, 32,  8, 32, 0), (32, 32, 24, 32, 1), (32, 32, 32, 32, 0),
        ]
        for idx, (ho, wo, n, k, relu) in enumerate(extra_shapes):
            add(name=f"sweep_{idx:02d}_{ho}x{wo}_n{n}", hout=ho, wout=wo, n=n, k=k,
                vgu_relu=relu, trim_k=idx % 2, dma_pipe=(idx // 2) % 2, seed=next(seed),
                note=f"full sweep {ho}x{wo}x{n}", req=["PK-T-03", "PK-B-02", "PK-F-01"])
        # Exact 65,536-action legal ABI endpoint (unique PK pair: MT=128, NT=4, Q=42 -> 512*128=65,536)
        add(name="env_max_actions_65536", hout=8, wout=128, n=32, k=2688, a_bcast=1,
            dma_pipe=1, vgu_relu=0, a_base=0x1001_0000, b_base=0x1030_0000, c_base=0x10F0_0000,
            seed=next(seed),
            note="exact 65,536-action legal ABI endpoint (MT=128, NT=4, Q=42, a_bcast=1)",
            req=["PK-T-03", "PK-F-02"])

    # 7. Delayed final B, BRESP error, phase-targeted restage + retained-staging consume, abort/reset
    add(name="final_b_delayed", hout=4, wout=16, n=16, k=32, vgu_relu=0, delay_final_b=40,
        seed=next(seed), note="stall final pooled row B response 40 cycles (PK-F-03)",
        req=["PK-F-03"])
    add(name="bresp_slverr", hout=4, wout=16, n=16, k=32, vgu_relu=0, bresp_err_aw=1,
        seed=next(seed), note="inject BRESP=SLVERR on burst seq_id 1 -> ERROR, no DONE (PK-F-03)",
        req=["PK-F-03", "PK-R-02"])
    add(name="after_bresp_err", hout=4, wout=16, n=16, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="clean recovery job at same C address after BRESP error",
        req=["PK-R-02"])

    # Phase-targeted mid-job restaging (collection and emission) + next-START consumption (PK-I-01/02)
    add(name="restage_val", hout=4, wout=16, n=16, k=64, vgu_relu=0,
        restage_phase=2,
        restage_pk_geom=pack_pk_geom(8, 2, 0),
        restage_ctrl=pack_ext_ctrl(pk_en=1, vgu_en=1, vgu_relu=0),
        seed=next(seed),
        note="restage PK_GEOM/EXT_CTRL + coeff-protect + busy START in collection (validation exclusion per Gate C) (PK-I-01/02)",
        req=["PK-I-01", "PK-I-02"])
    add(name="restage_val_consume", hout=2, wout=8, n=8, k=32, pk_en=1, vgu_en=1, vgu_relu=0,
        use_retained_staging=1, seed=next(seed),
        note="next START consumes retained PK_GEOM/EXT_CTRL from restage_val without rewriting them",
        req=["PK-I-02"])

    add(name="restage_collect", hout=6, wout=16, n=16, k=64, vgu_relu=0,
        restage_phase=2,
        restage_pk_geom=pack_pk_geom(12, 4, 0),
        restage_ctrl=pack_ext_ctrl(pk_en=1, vgu_en=1, vgu_relu=1),
        seed=next(seed),
        note="restage PK_GEOM/EXT_CTRL + coeff-protect + busy START in collection phase (PK-I-01/02)",
        req=["PK-I-01", "PK-I-02"])
    add(name="restage_collect_consume", hout=4, wout=12, n=16, k=32, pk_en=1, vgu_en=1, vgu_relu=1,
        use_retained_staging=1, seed=next(seed),
        note="next START consumes retained PK_GEOM/EXT_CTRL from restage_collect",
        req=["PK-I-02"])

    add(name="restage_emit", hout=8, wout=32, n=16, k=32, vgu_relu=0,
        restage_phase=3,
        restage_pk_geom=0x0003_FFFF,
        restage_ctrl=pack_ext_ctrl(pk_en=0, vgu_en=1, vgu_relu=1),
        seed=next(seed),
        note="restage invalid PK_GEOM + pk_en=0 + coeff-protect + busy START in emission phase (PK-I-01/02)",
        req=["PK-I-01", "PK-I-02"])
    add(name="restage_emit_consume", hout=4, wout=12, n=16, k=32, pk_en=0, vgu_en=1, vgu_relu=1,
        stage_pk_geom=0x0003_FFFF, use_retained_staging=1, seed=next(seed),
        note="next START consumes retained pk_en=0 + invalid PK_GEOM from restage_emit (PK-I-02, PK-L-03)",
        req=["PK-I-02", "PK-L-03"])

    add(name="b2b_pat_a", hout=4, wout=12, n=24, k=32, vgu_relu=0, data="signed_traps",
        seed=next(seed), note="back-to-back job A at C_DEF (straddling 2 slots)",
        req=["PK-R-02"])
    add(name="b2b_pat_b_comp", hout=4, wout=12, n=24, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="back-to-back complement at same C_DEF (no stale slot data)",
        req=["PK-R-02"])
    add(name="abort_mid_collect", hout=8, wout=16, n=16, k=64, vgu_relu=0, abort_phase=2,
        seed=next(seed), note="soft reset during collection/RMW phase (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_collect", hout=8, wout=16, n=16, k=64, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after collection abort",
        req=["PK-R-02"])
    add(name="abort_mid_emit", hout=8, wout=32, n=16, k=32, vgu_relu=0, abort_phase=3, abort_after_aw=1,
        seed=next(seed), note="soft reset during observed EMIT phase after 1st pooled row AW (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_emit", hout=8, wout=32, n=16, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after emission abort",
        req=["PK-R-02"])
    add(name="abort_emit_aw_stall", hout=8, wout=32, n=16, k=32, vgu_relu=0, abort_phase=3, abort_bus_cond=2,
        seed=next(seed), note="soft reset while pooled AW offer is stalled (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_aw_stall", hout=8, wout=32, n=16, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after stalled-AW abort",
        req=["PK-R-02"])
    add(name="abort_emit_w_stall", hout=8, wout=32, n=16, k=32, vgu_relu=0, abort_phase=3, abort_bus_cond=3,
        seed=next(seed), note="soft reset while pooled W offer is stalled (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_w_stall", hout=8, wout=32, n=16, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after stalled-W abort",
        req=["PK-R-02"])
    add(name="abort_emit_b_wait", hout=8, wout=32, n=16, k=32, vgu_relu=0, abort_phase=3, abort_bus_cond=4,
        seed=next(seed), note="soft reset while waiting for pooled B response (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_b_wait", hout=8, wout=32, n=16, k=32, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after B-wait abort",
        req=["PK-R-02"])
    add(name="abort_iso_mid", hout=6, wout=16, n=16, k=64, vgu_relu=0, iso_abort_bus=1, abort_bus_cond=1,
        seed=next(seed), note="isolation supervisor abort during mid-RMW vertical stage (PK-R-01/02)",
        req=["PK-R-01", "PK-R-02"])
    add(name="after_abort_iso", hout=6, wout=16, n=16, k=64, vgu_relu=0, data="complement",
        seed=next(seed), note="complement job at same C address after isolation abort",
        req=["PK-R-02"])

    # 8. Rejected descriptors covering PK-T-04, PK-V-01 (reasons 1..5 + priorities), PK-V-02 + e130f5a
    #    plus literal SPEC readings (pending lead): M>1024 matching Hout*Wout, N=0 alone, simultaneous WG+PK.
    rejects = [
        # Reason 1: mode
        ("rej_mode_raw",           dict(hout=4, wout=8, n=8, vgu_en=0, cnn_int8=0)),
        ("rej_mode_fixed_mnist",   dict(hout=26, wout=26, n=8, k=9, vgu_en=0, cnn_int8=1)),
        ("rej_mode_dual_vgu_fix",  dict(hout=4, wout=8, n=8, vgu_en=1, cnn_int8=1)),
        # Reason 2: op
        ("rej_op_1",               dict(hout=4, wout=8, n=8, pk_op=1)),
        ("rej_op_2",               dict(hout=4, wout=8, n=8, pk_op=2)),
        ("rej_op_3",               dict(hout=4, wout=8, n=8, pk_op=3)),
        # Reason 3: geometry
        ("rej_geom_hout0",         dict(hout=0, wout=8, n=8, gemm_m=16)),
        ("rej_geom_hout1",         dict(hout=1, wout=8, n=8, gemm_m=8)),
        ("rej_geom_hout_odd",      dict(hout=3, wout=8, n=8)),
        ("rej_geom_wout6",         dict(hout=4, wout=6, n=8)),
        ("rej_geom_wout7_odd",     dict(hout=4, wout=7, n=8)),
        ("rej_geom_wout9_odd",     dict(hout=4, wout=9, n=8)),
        ("rej_geom_wout130",       dict(hout=4, wout=130, n=8)),
        ("rej_geom_hout255",       dict(hout=255, wout=8, n=8, gemm_m=1024)),
        # Reason 4: M mismatch
        ("rej_mmis_low",           dict(hout=4, wout=8, n=8, gemm_m=30)),
        ("rej_mmis_high",          dict(hout=4, wout=8, n=8, gemm_m=36)),
        ("rej_mmis_wide_34x34",    dict(hout=34, wout=34, n=8, gemm_m=1024)),
        # Reason 5: channels
        ("rej_chan_n1",            dict(hout=4, wout=8, n=1)),
        ("rej_chan_n10",           dict(hout=4, wout=8, n=10)),
        ("rej_chan_n33",           dict(hout=4, wout=8, n=33)),
        ("rej_chan_n40",           dict(hout=4, wout=8, n=40)),
        # C-D7 priority conflicts
        ("rej_prio_1_over_2345",   dict(hout=3, wout=6, n=10, gemm_m=99, pk_op=2, vgu_en=0)),
        ("rej_prio_2_over_345",    dict(hout=3, wout=6, n=10, gemm_m=99, pk_op=1)),
        ("rej_prio_3_over_45",     dict(hout=4, wout=6, n=10, gemm_m=99)),
        ("rej_prio_4_over_5",      dict(hout=4, wout=8, n=10, gemm_m=40)),
        ("rej_prio_pk5_over_aln",  dict(hout=4, wout=8, n=10, c_base=C_DEF + 4)),
        ("rej_prio_pk3_over_aper", dict(hout=4, wout=6, n=8, c_base=0x0800_0000)),
        # Confirmed Gate C literal SPEC readings (d79c4fe): M>1024 matching Hout*Wout, N=0 alone, simultaneous WG+PK
        ("rej_abi_m_over_1024",    dict(hout=34, wout=34, n=8, gemm_m=1156,
                                        note="confirmed d79c4fe: M>1024 & Hout*Wout=M -> code 1, PK_STS 0")),
        ("rej_abi_n0_pk_ok",       dict(hout=4, wout=8, n=0, gemm_m=32,
                                        note="confirmed d79c4fe: N=0 alone -> code 1, PK_STS 0")),
        ("rej_both_wg_and_pk_bad", dict(hout=4, wout=6, n=8, wg_en=1, wg_h=4, wg_w=7, wg_cin=8, wg_pad=1,
                                        gemm_m=24, gemm_k=72,
                                        note="confirmed d79c4fe: bad WG & bad PK -> code 1, PK_STS 3, WG_STS 1")),
        ("rej_abi_actions_over_65536", dict(hout=16, wout=64, n=32, k=2752,
                                            note="ABI action count 67,072 > 65,536 -> code 1, PK_STS 0")),
        ("rej_bad_k_pk_ok",        dict(hout=4, wout=8, n=8, k=4097)),
        ("rej_wg_bad_pk_ok",       dict(hout=4, wout=8, n=8, wg_en=1, wg_h=4, wg_w=7, wg_cin=8, wg_pad=1, gemm_m=32, gemm_k=72)),
        # PK-V-01 reason recorded even when inherited code-1 cause coexists (e130f5a)
        ("rej_prio_pk3_over_badk", dict(hout=4, wout=6, n=8, k=4097)),
        ("rej_prio_pk5_over_badk", dict(hout=4, wout=8, n=10, k=0)),
        # Range errors (PK-V-02)
        ("rej_align_a",            dict(hout=4, wout=8, n=8, a_base=A_DEF + 4)),
        ("rej_align_b",            dict(hout=4, wout=8, n=8, b_base=B_DEF + 4)),
        ("rej_align_c",            dict(hout=4, wout=8, n=8, c_base=C_DEF + 4)),
        ("rej_wrap_c",             dict(hout=4, wout=8, n=8, c_base=0xFFFF_FFFF_FFFF_FFF8)),
        ("rej_overlap_ca_packed",  dict(hout=4, wout=16, n=16, c_base=A_DEF + 64)),
        ("rej_overlap_ca_wg",      dict(hout=4, wout=12, n=16, wg_en=1, wg_h=4, wg_w=12, wg_cin=8, wg_pad=1, c_base=A_DEF + 64)),
        ("rej_overlap_cb",         dict(hout=4, wout=16, n=16, c_base=B_DEF + 64)),
        ("rej_aper_c_one_beat",    dict(hout=4, wout=16, n=16, c_base=APER_LAST + 1 - sz_c + 8)),
        ("rej_aper_c_low",         dict(hout=4, wout=16, n=16, c_base=0x0800_0000)),
        ("rej_aper_c_hi32",        dict(hout=4, wout=16, n=16, c_base=0x1_1080_0000)),
        # Mixed address-fault priority (e130f5a)
        ("rej_prio_aln_a_wrap_a",  dict(hout=4, wout=8, n=8, a_base=0xFFFF_FFFF_FFFF_FFFC)),
        ("rej_prio_wrap_a_aln_c",  dict(hout=4, wout=8, n=8, a_base=0xFFFF_FFFF_FFFF_FFF8, c_base=C_DEF + 4)),
        ("rej_prio_wrap_b_aln_c",  dict(hout=4, wout=8, n=8, b_base=0xFFFF_FFFF_FFFF_FFF8, c_base=C_DEF + 4)),
        ("rej_prio_aln_over_wrap", dict(hout=4, wout=8, n=8, a_base=A_DEF + 4, c_base=0xFFFF_FFFF_FFFF_FFF8)),
        ("rej_prio_ovl_over_aper", dict(hout=4, wout=16, n=16, b_base=0x0800_0000, c_base=0x0800_0000)),
    ]
    for nm, kw in rejects:
        kw.setdefault("note", "rejected START")
        add(name=nm, seed=next(seed), req=["PK-T-04", "PK-V-01", "PK-V-02"], **kw)

    add(name="pp_coincident_edge", hout=8, wout=32, n=32, k=72, pk_en=1,
        vgu_relu=0, trim_k=1, dma_pipe=1, direct_overlap=1, seed=next(seed),
        req=["PK-F-02"])
    add(name="abort_emit_multicmd", hout=4, wout=40, n=32, k=32, vgu_relu=0,
        abort_after_aw=1, abort_phase=3, seed=next(seed), req=["PK-R-01"])
    add(name="after_abort_multicmd", hout=4, wout=40, n=32, k=32, vgu_relu=0,
        data="all_neg128", seed=next(seed), req=["PK-R-02"])
    add(name="start_clear_reject", hout=4, wout=8, n=8, pk_op=1,
        leave_reject_sticky=1, seed=next(seed), req=["PK-I-02"])
    add(name="start_clear_success", hout=4, wout=8, n=8, k=32, vgu_relu=0,
        prove_start_clear=1, seed=next(seed), req=["PK-I-02"])

    # PK-T-03/PK-V-01: one firmware-independent fixture for each joint
    # setting. PK with VGU disabled must reject before any DMA.
    cross_seed = next(seed)
    for pk in (0, 1):
        for wg in (0, 1):
            for vgu in (0, 1):
                for d2 in (0, 1):
                    name = f"cross_pk{pk}_wg{wg}_vgu{vgu}_d2{d2}"
                    add(name=name, hout=4, wout=10, n=16, k=72,
                        pk_en=pk, wg_en=wg, vgu_en=vgu, vgu_relu=0,
                        wg_h=4, wg_w=10, wg_cin=8, trim_k=d2, dma_pipe=d2,
                        seed=cross_seed, cmp_with=name[:-1]+"0" if d2 and (not pk or vgu) else "",
                        req=["PK-T-03", "PK-V-01", "PK-F-02"])

    add(name="idle_recover_dirty_hold", hout=2, wout=8, n=8, k=32,
        vgu_relu=0, data="all_neg128", idle_recover=1, seed=next(seed),
        req=["PK-R-02"])

    # Wrong width or channel predicates could accept these descriptor fields.
    add(name="rej_chan_n12", hout=4, wout=8, n=12, seed=next(seed),
        req=["PK-T-04", "PK-V-01"])
    add(name="rej_pk_m_widen_12", hout=66, wout=64, gemm_m=128, n=8, seed=next(seed),
        req=["PK-V-01"])
    add(name="rej_pk_m_widen_16", hout=16, wout=8, gemm_m=65664, n=8, seed=next(seed),
        req=["PK-V-01"])
    add(name="bresp_slverr_nonfinal_cmd", hout=4, wout=40, n=32, k=32,
        bresp_err_aw=1, seed=next(seed), req=["PK-F-03"])
    # The pooled span ends exactly below B. The strictly larger disabled-VGU
    # C span overlaps B even while the staged pool geometry is nonzero.
    add(name="pk_off_staged_range_overlap", hout=4, wout=8, n=8, k=32,
        pk_en=0, vgu_en=1, b_base=B_DEF, c_base=B_DEF - 64, seed=next(seed),
        req=["PK-L-03", "PK-V-02"])
    add(name="lock_coeff_during_quiesce", hout=8, wout=32, n=16, k=32,
        abort_phase=3, abort_bus_cond=4, quiesce_coeff=1, seed=next(seed),
        req=["PK-I-01", "PK-R-01"])

    return jobs


# ----------------------------------------------------------------------------- built-in negative self-checks
def self_test_negative_controls(tmp_dir):
    """Prove oracle checker catches guard overlap, unsigned-max, e130f5a & literal SPEC rules."""
    regions = [(0x1001_0000, bytes([0x11]) * 64, 0), (0x1001_0040, bytes([0x22]) * 64, 0)]
    ddr, gaddrs, live = ddr_words(regions)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p = tmp_dir / "_neg_ddr.txt"
    w = Writer(p)
    for a in sorted(ddr):
        w.add(f"{a:x} {ddr[a]:016x}")
    w.close()
    check_ddr_and_guards(p, regions, gaddrs, live)

    caught_overlap = False
    try:
        check_ddr_and_guards(p, regions, gaddrs + [0x1001_0040], live)
    except ValueError:
        caught_overlap = True
    assert caught_overlap, "negative self-test failed: guard overlap was not rejected"

    bad_ddr = dict(ddr)
    bad_ddr[gaddrs[0]] = 0xDEAD_BEEF_DEAD_BEEF
    w = Writer(p)
    for a in sorted(bad_ddr):
        w.add(f"{a:x} {bad_ddr[a]:016x}")
    w.close()
    caught_corrupt = False
    try:
        check_ddr_and_guards(p, regions, gaddrs, live)
    except ValueError:
        caught_corrupt = True
    assert caught_corrupt, "negative self-test failed: corrupted guard word was not rejected"
    p.unlink()

    y_neg = np.array([[-128, -1, 0, 127, -2, -10, -50, -100]] * 32, dtype=np.int8)
    y_neg[0, 0] = -1
    y_neg[1, 0] = 0
    signed_out = scalar_pool_nhwc(y_neg, 4, 8, 8)
    unsigned_out = y_neg.view(np.uint8).reshape(2, 2, 4, 2, 8).max(axis=(1, 3)).tobytes()
    assert signed_out != unsigned_out, "negative self-test failed: unsigned mutant matched signed oracle"

    # e130f5a + literal SPEC checks
    assert expected_error(Job(name="_t1", hout=4, wout=8, n=8,
                              a_base=0xFFFF_FFFF_FFFF_FFF8, c_base=C_DEF + 4)) == (ERR_WRAP, PK_R_CLEAR, WG_R_CLEAR)
    assert expected_error(Job(name="_t2", hout=4, wout=8, n=8,
                              b_base=0xFFFF_FFFF_FFFF_FFF8, c_base=C_DEF + 4)) == (ERR_WRAP, PK_R_CLEAR, WG_R_CLEAR)
    assert expected_error(Job(name="_t3", hout=4, wout=8, n=8,
                              a_base=0xFFFF_FFFF_FFFF_FFFC)) == (ERR_ALIGN, PK_R_CLEAR, WG_R_CLEAR)
    assert expected_error(Job(name="_t4", hout=4, wout=6, n=8, k=4097)) == (ERR_GEOM, PK_R_GEOM, WG_R_CLEAR)
    assert expected_error(Job(name="_t5", hout=4, wout=8, n=10, k=0)) == (ERR_GEOM, PK_R_CHAN, WG_R_CLEAR)
    assert expected_error(Job(name="_t6", hout=4, wout=8, n=8, k=4097)) == (ERR_GEOM, PK_R_CLEAR, WG_R_CLEAR)
    # Literal SPEC readings pending lead
    assert expected_error(Job(name="_t7", hout=34, wout=34, n=8, gemm_m=1156)) == (ERR_GEOM, PK_R_CLEAR, WG_R_CLEAR)
    assert expected_error(Job(name="_t8", hout=4, wout=8, n=0, gemm_m=32)) == (ERR_GEOM, PK_R_CLEAR, WG_R_CLEAR)
    assert expected_error(Job(name="_t9", hout=4, wout=6, n=8, wg_en=1, wg_h=4, wg_w=7,
                              wg_cin=8, wg_pad=1, gemm_m=24, gemm_k=72)) == (ERR_GEOM, PK_R_GEOM, WG_R_EMPTY)


def run(out, kind, check, master_seed=20261202):
    outdir = Path(out) / kind
    outdir.mkdir(parents=True, exist_ok=True)
    if check:
        self_test_negative_controls(outdir)
    jobs = build_campaign(kind, master_seed)
    shared, manifest = {"index": {}}, []
    for idx, j in enumerate(jobs):
        rec = emit_job(j, outdir, check, shared)
        shared["index"][j.name] = idx
        manifest.append(rec)

    camp = Writer(outdir / "campaign.txt")
    for j in jobs:
        camp.add(j.name)
    camp_digest = camp.close()

    bins = sorted(set(b for r in manifest for b in r["cov"]) |
                  {"pp_read_a_pass", "pp_read_b_pass", "pp_coincident",
                   "abort_multicmd", "pk_sts_clear_on_start"})
    rb = Writer(outdir / "required_bins.txt")
    for b in bins:
        rb.add(b)
    bins_digest = rb.close()

    agg = hashlib.sha256(
        "".join(json.dumps(r["files"], sort_keys=True) for r in manifest).encode("utf-8")
    ).hexdigest()
    pooled_agg = hashlib.sha256(
        "".join(r["pooled_sha256"] for r in manifest if r["pooled_sha256"]).encode("utf-8")
    ).hexdigest()

    summary = dict(
        campaign=kind,
        master_seed=master_seed,
        jobs=len(jobs),
        legal_jobs=sum(r["exp_err"] == 0 for r in manifest),
        rejected_jobs=sum(r["exp_err"] != 0 for r in manifest),
        campaign_sha256=camp_digest,
        required_bins_sha256=bins_digest,
        required_bins=len(bins),
        aggregate_sha256=agg,
        pooled_aggregate_sha256=pooled_agg,
        python=sys.version.split()[0],
        numpy=np.__version__,
        records=manifest,
    )
    (outdir / "manifest.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--campaign", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    s = run(args.out, args.campaign, args.check)
    print(f"{s['campaign']}: {s['jobs']} jobs ({s['legal_jobs']} legal, {s['rejected_jobs']} rejected), "
          f"{s['required_bins']} bins, aggregate {s['aggregate_sha256']}")
