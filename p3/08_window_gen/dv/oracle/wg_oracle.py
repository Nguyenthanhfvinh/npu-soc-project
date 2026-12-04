"""B3 independent oracle for the direct 3x3 window generator.

  python -B p3/08_window_gen/dv/oracle/wg_oracle.py <out_dir> [--campaign smoke|full] [--check]

Builds every job of a campaign from SPEC.md alone and writes simulator vectors plus a JSON
manifest of SHA-256 digests. The expected values come from three constructions that share no
code:

  scalar_awords()  WG-A-01..03 transcribed literally: nested loops over (mt, nt, q, u, lane).
  golden.reference_span()  the B1 definition (NumPy im2col + ABI 1.0 Packed-A). Only this
                   function of golden.py is used; generate(), LineBuffer and the cycle model are
                   never imported, so bank placement is not part of the oracle.
  direct_conv()    the convolution sum itself, without im2col, for the expected C.

--check asserts that scalar_awords() equals reference_span() for every legal job (every
consumed byte) and that the direct convolution equals A.B on the im2col matrix.

Per job directory (<out_dir>/<campaign>/<job>/):
  job.txt     key/value job description read by the testbench (hex values)
  ddr.txt     "<byte address> <64-bit word>" initial memory image incl. guards and poison
  exp_a.txt   "<tag> <64-bit word>" expected scratch-A commits in order (WG jobs only)
              tag = mt<<20 | nt<<13 | q<<6 | u, bit 31 = tile straddles two output rows
  exp_c.txt   "<byte address> <64-bit word> <8-bit byte mask>" expected C span after DONE
  exp_src.txt "<byte address>" expected multiset of compact-source beats (WG jobs only)
Campaign files: <out_dir>/<campaign>/campaign.txt (job order) and required_bins.txt.
"""
import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WG = HERE.parents[1]
sys.path.insert(0, str(WG))
from golden import Geometry, reference_span  # noqa: E402  (definition only)

# Subsystem aperture used by the testbench (zedboard_npu_subsys defaults, DMA_ADDR_BITS=32).
APER_FIRST, APER_LAST = 0x1000_0000, 0x10FF_FFFF
A_DEF, B_DEF, C_DEF = 0x1001_0000, 0x1040_0000, 0x1080_0000
GUARD = 64                       # poisoned bytes before and after every region
POISON_GUARD = 0x5A
POISON_SUFFIX = 0xA5             # bytes between H*W*Cin and the rounded source end
POISON_C = 0xC3

# Core ERROR_CODE values (SPEC WG-V-02) and wg_sts.reason (CSR workbook WG_B1_PROPOSAL).
ERR_GEOM, ERR_ALIGN, ERR_WRAP, ERR_OVERLAP, ERR_REGION = 1, 2, 3, 4, 9
R_CLEAR, R_EMPTY, R_ROWCAP, R_MISMATCH = 0, 1, 2, 3


def cdiv(a, b):
    return -(-a // b)


def rnd8(x):
    return (x + 7) & ~7


# ----------------------------------------------------------------------------- job model
@dataclass
class Job:
    name: str
    h: int
    w: int
    cin: int
    pad: int
    n: int
    wg_en: int = 1
    trim_k: int = 0
    dma_pipe: int = 0
    a_bcast: int = 0
    vgu_en: int = 0
    vgu_relu: int = 1
    cnn_int8: int = 0
    seed: int = 1
    a_base: int = A_DEF
    b_base: int = B_DEF
    c_base: int = C_DEF
    gemm_m: int = None           # programmed GEMM dims; default = WG-equivalent
    gemm_k: int = None
    data: str = "random"         # random | ramp | impulse<tap> | extremes | complement
    abort_after: int = 0         # soft reset after this many scratch-A commits (0 = none)
    restage_after: int = 0       # busy START + staging rewrite after this many commits
    cmp_with: str = ""           # C bytes must equal those of this earlier job
    stage_geom: int = None       # wg_geom value written before START (default: the geometry)
    note: str = ""
    fault_mode: int = 0
    reset_phase: int = 0
    tme_overlap: int = 0
    isolate_probe: int = 0
    abort_delay: int = 0
    req: list = field(default_factory=list)

    # derived geometry (WG-T-02)
    @property
    def hout(self): return self.h + 2*self.pad - 2
    @property
    def wout(self): return self.w + 2*self.pad - 2
    @property
    def m(self): return self.gemm_m if self.gemm_m is not None else max(self.hout, 0)*max(self.wout, 0)
    @property
    def k(self): return self.gemm_k if self.gemm_k is not None else 9*self.cin
    @property
    def mt(self): return cdiv(self.m, 8)
    @property
    def nt(self): return cdiv(self.n, 8)
    @property
    def q(self): return cdiv(self.k, 64)
    def vk(self, q): return min(64, self.k - 64*q)
    @property
    def src_bytes(self): return self.h*self.w*self.cin
    @property
    def c_span(self):
        if self.cnn_int8 and not self.vgu_en:
            return 5440          # legacy fixed MNIST span (shipping npu_csr), compared differentially
        return self.mt*self.nt*(64 if self.vgu_en else 256)
    @property
    def b_span(self): return self.mt*self.nt*self.q*512
    @property
    def a_span(self):
        if self.wg_en:
            return rnd8(self.src_bytes)
        return (self.mt if self.a_bcast else self.mt*self.nt)*self.q*512


def expected_error(j):
    """(ERROR_CODE, wg_sts.reason) of SPEC WG-V-01/02 for the job, (0, 0) when legal.

    WG-V-02 checks geometry first, then alignment (2) before wrap (3) within each
    operand in A, B, C order, then overlap (4) and aperture/region (9). The geometry reason takes
    the first applicable cause: zero dimension / Hout<1 / Wout<8, then row capacity, then GEMM
    M/K mismatch. ABI limit failures with a matching geometry are code 1 with reason clear
    (conservative reading, OPEN-02 in reports/B3_PART1.md).
    """
    reason = R_CLEAR
    if j.wg_en:
        if j.h == 0 or j.w == 0 or j.cin == 0 or j.hout < 1 or j.wout < 8:
            reason = R_EMPTY
        elif cdiv(j.w, 8)*cdiv(j.cin, 8) > 16:
            reason = R_ROWCAP
        elif j.m != j.hout*j.wout or j.k != 9*j.cin:
            reason = R_MISMATCH
    abi_bad = not (1 <= j.m <= 1024 and 1 <= j.n <= 256 and 1 <= j.k <= 4096)
    abi_bad |= j.mt*j.nt*(3*j.q + 2) > 65536
    vgu_bad = j.vgu_en and (j.n > 32 or j.cnn_int8)
    fixed_bad = j.cnn_int8 and not j.vgu_en and (j.m, j.n, j.k) != (676, 8, 9)
    if reason or abi_bad or vgu_bad or fixed_bad:
        return ERR_GEOM, reason
    spans = [(j.a_base, j.a_span), (j.b_base, j.b_span), (j.c_base, j.c_span)]
    for base, size in spans:
        if base % 8:
            return ERR_ALIGN, R_CLEAR
        if base + size - 1 >= 1 << 64:
            return ERR_WRAP, R_CLEAR
    for x in range(3):
        for y in range(x + 1, 3):
            (b0, s0), (b1, s1) = spans[x], spans[y]
            if b0 <= b1 + s1 - 1 and b1 <= b0 + s0 - 1:
                return ERR_OVERLAP, R_CLEAR
    for base, size in spans:
        if base < APER_FIRST or base + size - 1 > APER_LAST:
            return ERR_REGION, R_CLEAR
    return 0, R_CLEAR


# ----------------------------------------------------------------------------- data
def make_input(j, rng):
    shape = (j.h, j.w, j.cin)
    if j.data == "ramp":
        y, x, c = np.indices(shape)
        return ((y*31 + x*7 + c*3 + 1) % 255 - 127).astype(np.int8)
    if j.data.startswith("impulse"):
        x = np.zeros(shape, np.int8)
        x[j.h//2, j.w//2, j.cin - 1] = -128
        x[0, 0, 0] = 127
        return x
    if j.data == "extremes":
        vals = np.array([0, -128, -1, 127, 1, -127], np.int8)
        return vals[rng.integers(0, len(vals), shape)]
    return rng.integers(-128, 128, shape, dtype=np.int16).astype(np.int8)


def make_weights(j, rng):
    """B[k][n] with k = (kh*3+kw)*Cin + c, weights in [-127,127] (VGU-Q-03)."""
    if j.data.startswith("impulse") and j.data != "impulse":
        tap = int(j.data[len("impulse"):])
        wt = np.zeros((9*j.cin, j.n), np.int8)
        for n in range(j.n):
            wt[tap*j.cin + (n % j.cin), n] = 1 + (n % 3)
        return wt
    return rng.integers(-127, 128, (9*j.cin, j.n), dtype=np.int16).astype(np.int8)


def scalar_awords(x, j):
    """WG-A-01/02 literally. Returns list of (tag, 8 bytes) in commit order."""
    out = []
    for mt in range(j.mt):
        rows = [divmod(8*mt + i, j.wout) for i in range(8)]
        straddle = rows[0][0] != rows[min(7, j.m - 1 - 8*mt)][0]
        for nt in range(j.nt):
            for q in range(j.q):
                for u in range(j.vk(q)):
                    k = 64*q + u
                    c, tap = k % j.cin, k // j.cin
                    kh, kw = tap // 3, tap % 3
                    word = bytearray(8)
                    for i in range(8):
                        r = 8*mt + i
                        if r >= j.m:
                            continue
                        oh, ow = rows[i]
                        iy, ix = oh + kh - j.pad, ow + kw - j.pad
                        if 0 <= iy < j.h and 0 <= ix < j.w:
                            word[i] = int(x[iy, ix, c]) & 0xFF
                    tag = (straddle << 31) | (mt << 20) | (nt << 13) | (q << 6) | u
                    out.append((tag, bytes(word)))
    return out


def direct_conv(x, wt, j):
    """acc[oh,ow,n] = sum_{kh,kw,c} x[oh+kh-P, ow+kw-P, c] * B[(3kh+kw)Cin+c, n]."""
    xp = np.zeros((j.h + 2*j.pad, j.w + 2*j.pad, j.cin), np.int64)
    xp[j.pad:j.pad + j.h, j.pad:j.pad + j.w] = x
    w4 = wt.astype(np.int64).reshape(3, 3, j.cin, j.n)
    acc = np.zeros((j.hout, j.wout, j.n), np.int64)
    for kh in range(3):
        for kw in range(3):
            acc += np.tensordot(xp[kh:kh + j.hout, kw:kw + j.wout], w4[kh, kw], axes=([2], [0]))
    return acc.reshape(j.m, j.n)


def vgu_coeffs(j, rng):
    bias = rng.integers(-2000, 2000, j.n)
    m0 = rng.integers(1 << 30, 1 << 31, j.n)
    sh = rng.integers(36, 44, j.n)
    return bias, m0, sh


def requant(acc, bias, m0, sh, relu):
    """VGU-Q-08..10 with Python integers (round half away from zero, saturate once)."""
    y = np.zeros(acc.shape, np.int64)
    for r in range(acc.shape[0]):
        for n in range(acc.shape[1]):
            p = (int(acc[r, n]) + int(bias[n]))*int(m0[n])
            half = 1 << (int(sh[n]) - 1)
            v = (p + half) >> int(sh[n]) if p >= 0 else -((-p + half) >> int(sh[n]))
            y[r, n] = min(127, max(0 if relu else -128, v))
    return y


def packed_b(wt, j):
    """ABI 1.0 Packed-B: packed_B[(t*Q+q)*512 + 8u + jj] = B[64q+u][8nt+jj] (zero padded)."""
    bp = np.zeros((j.q*64, j.nt*8), np.int8)
    bp[:9*j.cin, :j.n] = wt
    out = bytearray()
    for mt in range(j.mt):
        for nt in range(j.nt):
            for q in range(j.q):
                out += bp[64*q:64*q + 64, 8*nt:8*nt + 8].tobytes()
    return bytes(out)


# ----------------------------------------------------------------------------- emission
class Writer:
    def __init__(self, path):
        self.path, self.lines = path, []

    def add(self, s):
        self.lines.append(s)

    def close(self):
        data = ("\n".join(self.lines) + "\n").encode()
        self.path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()


def ddr_words(regions):
    """Publish all rounded operand allocations before adding surrounding guard words."""
    ddr = {}
    for base, payload, suffix in regions:
        for offset in range(0, len(payload), 8):
            addr = base + offset
            if addr in ddr:
                raise ValueError(f"overlapping DDR payload at 0x{addr:x}")
            beat = payload[offset:offset + 8].ljust(8, bytes([suffix]))
            ddr[addr] = int.from_bytes(beat, "little")

    guard = int.from_bytes(bytes([POISON_GUARD])*8, "little")
    for base, payload, _ in regions:
        end = base + rnd8(len(payload))
        for addr in range(base - GUARD, base, 8):
            ddr.setdefault(addr, guard)
        for addr in range(end, end + GUARD, 8):
            ddr.setdefault(addr, guard)
    return ddr


def check_ddr(path, regions):
    """Decode the emitted memory image and compare every live byte, including alignment tails."""
    with path.open(encoding="utf-8") as stream:
        words = {int(addr, 16): bytes.fromhex(value)[::-1]
                 for addr, value in (line.split() for line in stream if line.strip())}
    for base, payload, suffix in regions:
        end = base + rnd8(len(payload))
        for addr in range(base, end, 8):
            offset = addr - base
            valid = payload[offset:offset + 8]
            expected = valid + bytes([suffix])*(8 - len(valid))
            observed = words.get(addr)
            if expected != observed:
                actual = observed.hex() if observed is not None else "missing"
                raise ValueError(f"{path.parent.name} DDR 0x{addr:08x}: "
                                 f"expected {expected.hex()}, found {actual}")


def emit_job(j, outdir, check, shared):
    rng = np.random.default_rng(j.seed)
    err, reason = expected_error(j)
    d = outdir/j.name
    d.mkdir(parents=True, exist_ok=True)
    legal_geom = err == 0
    # data: complement jobs reuse the previous job's tensor, inverted, at the same address
    if j.data == "complement":
        x = (~shared["last_x"]).astype(np.int8)
        wt = shared["last_wt"]
    else:
        x = make_input(j, rng) if j.h and j.w and j.cin else np.zeros((0,), np.int8)
        wt = make_weights(j, rng) if j.cin and j.n else np.zeros((0,), np.int8)
    if x.size and wt.size:
        shared["last_x"], shared["last_wt"] = x, wt
    regions, digests = [], {}
    aw, srcb, cexp, cov = [], [], [], set()
    acc = None
    if legal_geom:
        g = Geometry(j.h, j.w, j.cin, j.pad, j.n)
        ref = reference_span(x, g)                        # definition (B1)
        aw = scalar_awords(x, j) if j.wg_en else []
        if check and j.wg_en:                                        # every consumed byte agrees
            for tag, word in aw:
                mt, nt, q, u = (tag >> 20) & 0x7FF, (tag >> 13) & 0x7F, (tag >> 6) & 0x7F, tag & 0x3F
                off = ((mt*j.nt + nt)*j.q + q)*512 + 8*u
                assert ref[off:off + 8] == word, (j.name, mt, nt, q, u)
        acc = direct_conv(x, wt, j)
        if check:                                        # convolution == im2col GEMM
            amat = np.frombuffer(ref, np.int8).reshape(j.mt, j.nt, j.q, 64, 8)[:, 0]
            amat = amat.transpose(0, 3, 1, 2).reshape(j.mt*8, j.q*64)[:j.m, :j.k].astype(np.int64)
            assert np.array_equal(amat @ wt.astype(np.int64), acc), j.name
        if j.wg_en:
            regions.append((j.a_base, x.tobytes(), POISON_SUFFIX))
            for y in range(j.h):                       # WG-F-01 rounded row spans
                s, e = j.a_base + y*j.w*j.cin, j.a_base + (y + 1)*j.w*j.cin
                srcb += list(range(s & ~7, rnd8(e), 8))
        else:
            span = ref if not j.a_bcast else b"".join(
                ref[((mt*j.nt)*j.q)*512:((mt*j.nt)*j.q + j.q)*512] for mt in range(j.mt))
            regions.append((j.a_base, span, 0))
        regions.append((j.b_base, packed_b(wt, j), 0))
        # expected C
        if j.vgu_en:
            bias, m0, sh = vgu_coeffs(j, rng)
            shared["vgu"] = (bias, m0, sh)
            y8 = requant(acc, bias, m0, sh, j.vgu_relu)
            cbytes, cmask = bytearray(j.c_span), bytearray(j.c_span)
            for t in range(j.mt*j.nt):
                mt, nt = divmod(t, j.nt)
                for i in range(8):
                    for jj in range(8):
                        r, n = 8*mt + i, 8*nt + jj
                        if r < j.m and n < j.n:
                            cbytes[t*64 + 8*i + jj] = int(y8[r, n]) & 0xFF
                            cmask[t*64 + 8*i + jj] = 1
        elif j.cnn_int8:
            cbytes, cmask = bytearray(j.c_span), bytearray(j.c_span)   # differential only
        else:
            accp = np.zeros((j.mt*8, j.nt*8), np.int64)
            accp[:j.m, :j.n] = acc
            cbytes = bytearray()
            for t in range(j.mt*j.nt):
                mt, nt = divmod(t, j.nt)
                cbytes += accp[8*mt:8*mt + 8, 8*nt:8*nt + 8].astype("<i4").tobytes()
            cmask = bytearray([1])*len(cbytes)
        regions.append((j.c_base, bytes([POISON_C])*j.c_span, 0))
        for i in range(0, j.c_span, 8):
            m = 0 if j.cnn_int8 else sum(cmask[i + b] << b for b in range(8))
            cexp.append((j.c_base + i, int.from_bytes(cbytes[i:i + 8], "little"), m))
        cov |= coverage_bins(j, aw)
    else:
        # nothing may be read or written; still give the regions recognisable content
        if x.size:
            regions.append((j.a_base & ~7, x.tobytes()[:4096], 0))
        cov.add(f"err_code_{err}")
        cov.add(f"reason_{reason}")
    # files
    w = Writer(d/"job.txt")
    geom = j.stage_geom if j.stage_geom is not None else         ((j.pad & 1) << 24) | ((j.cin & 0xFF) << 16) | ((j.h & 0xFF) << 8) | (j.w & 0xFF)
    vals = dict(stage_geom=geom, h=j.h, w=j.w, cin=j.cin, pad=j.pad, n=j.n, m=j.m, k=j.k, wg_en=j.wg_en,
                trim_k=j.trim_k, dma_pipe=j.dma_pipe, a_bcast=j.a_bcast, vgu_en=j.vgu_en,
                vgu_relu=j.vgu_relu, cnn_int8=j.cnn_int8, a_base=j.a_base, b_base=j.b_base,
                c_base=j.c_base, a_span=j.a_span, b_span=j.b_span, c_span=j.c_span,
                exp_err=err, exp_reason=reason,
                exp_actions=(j.mt*j.nt*(3*j.q + 2)) if legal_geom else 0,
                exp_awords=len(aw), exp_src_bytes=8*len(srcb),
                exp_b_bytes=(j.mt*j.nt*sum(j.vk(q) for q in range(j.q))*8 if j.trim_k else j.b_span)
                if legal_geom else 0,
                exp_a_legacy_bytes=0 if (j.wg_en or not legal_geom) else
                ((j.mt if j.a_bcast else j.mt*j.nt)*sum(j.vk(q) for q in range(j.q))*8
                 if j.trim_k else j.a_span),
                exp_c_bytes=j.c_span if legal_geom else 0,
                abort_after=j.abort_after, restage_after=j.restage_after,
                n_cexp=len(cexp))
    for kk, v in vals.items():
        w.add(f"{kk} {v & 0xFFFFFFFFFFFFFFFF:x}")
    if j.fault_mode:
        w.add(f"fault_mode {j.fault_mode:x}")
    if j.reset_phase:
        w.add(f"reset_phase {j.reset_phase:x}")
    if j.isolate_probe:
        w.add("isolate_probe 1")
    if j.abort_delay:
        w.add(f"abort_delay {j.abort_delay:x}")
    if j.tme_overlap:
        w.add(f"tme_overlap {j.tme_overlap:x}")
    if j.cmp_with:
        w.add(f"cmp_with {shared['index'][j.cmp_with]:x}")
    if j.vgu_en:
        if legal_geom:
            bias, m0, sh = shared["vgu"]
            for n in range(j.n):
                w.add(f"vgu_coef {n:x} {int(bias[n]) & 0xFFFFFFFF:x} {int(m0[n]):x} {int(sh[n]):x}")
        else:
            # Valid coefficients isolate the intended descriptor rejection.
            for n in range(min(j.n, 32)):
                w.add(f"vgu_coef {n:x} 0 40000000 1f")
    for b in sorted(cov):
        w.add(f"cov {b}")
    w.add("end 0")
    digests["job"] = w.close()
    ddr = ddr_words(regions)
    w = Writer(d/"ddr.txt")
    for a in sorted(ddr):
        w.add(f"{a:x} {ddr[a]:016x}")
    digests["ddr"] = w.close()
    if check:
        check_ddr(d/"ddr.txt", regions)
    w = Writer(d/"exp_a.txt")
    for tag, word in aw:
        w.add(f"{tag:08x} {int.from_bytes(word, 'little'):016x}")
    digests["exp_a"] = w.close()
    w = Writer(d/"exp_c.txt")
    for a, v, m in cexp:
        w.add(f"{a:x} {v:016x} {m:02x}")
    digests["exp_c"] = w.close()
    w = Writer(d/"exp_src.txt")
    for a in srcb:
        w.add(f"{a:x}")
    digests["exp_src"] = w.close()
    # span digest of the normalized Packed-A (whole-span digest, secondary evidence only)
    span_digest = hashlib.sha256(reference_span(x, Geometry(j.h, j.w, j.cin, j.pad, j.n))).hexdigest() \
        if legal_geom else ""
    return dict(name=j.name, geometry=[j.h, j.w, j.cin, j.pad, j.n], gemm=[j.m, j.n, j.k],
                options=dict(wg_en=j.wg_en, trim_k=j.trim_k, dma_pipe=j.dma_pipe, a_bcast=j.a_bcast,
                             vgu_en=j.vgu_en, cnn_int8=j.cnn_int8),
                seed=j.seed, data=j.data, exp_err=err, exp_reason=reason, awords=len(aw),
                src_bytes=8*len(srcb), packed_a_sha256=span_digest, files=digests,
                cov=sorted(cov), req=j.req, note=j.note)


def coverage_bins(j, aw):
    """Bins a job witnesses when it passes (credited by the TB only on a clean job)."""
    b = {f"pad_{j.pad}", f"mmod8_{j.m % 8}", f"nmod8_{j.n % 8}",
         f"nt_{'1' if j.nt == 1 else 'gt1'}", f"opts_trim{j.trim_k}_pipe{j.dma_pipe}",
         f"bcast_{j.a_bcast}", f"wg_{j.wg_en}", f"out_{'vgu' if j.vgu_en else 'fixed' if j.cnn_int8 else 'raw'}"}
    if not j.wg_en:
        return b
    b.add(f"rowcap_{cdiv(j.w, 8)*cdiv(j.cin, 8)}" if cdiv(j.w, 8)*cdiv(j.cin, 8) >= 15 else "rowcap_lt15")
    b.add(f"cin_{j.cin}")
    if j.wout == 8: b.add("wout_eq8")
    if j.hout == 1: b.add("hout_eq1")
    if j.w == 128: b.add("w_eq128")
    if j.q > 1: b.add("q_gt1")
    for q in range(j.q):
        b.add(f"vk_{j.vk(q)}")
        b.add(f"chunk_parity_{q % 2}")
    for tag, _ in aw:
        u = tag & 0x3F
        k = 64*((tag >> 6) & 0x7F) + u
        if k in (0, 63, 64, j.k - 1): b.add(f"k_{'last' if k == j.k - 1 else k}")
        if tag >> 31: b.add("straddle")
    rb = j.w*j.cin
    for y in range(j.h):
        b.add(f"row_phase_{(j.a_base + y*rb) % 8}")
        s, e = j.a_base + y*rb, j.a_base + (y + 1)*rb
        if (s >> 12) != ((e - 1) >> 12): b.add("row_crosses_4k")
    if rb == 8: b.add("row_bytes_eq8")
    if rb == 512: b.add("row_bytes_eq512")
    if rb > 512: b.add("row_bytes_gt512")
    if j.src_bytes % 8: b.add("src_suffix_nonzero")
    if (j.a_base + rnd8(j.src_bytes)) & 0xFFF == 0xFF8 or (j.a_base & 0xFFF) == 0xFF8: b.add("base_0xff8")
    if j.data == "extremes": b.add("data_extremes")
    if j.data.startswith("impulse") and j.data != "impulse": b.add(f"impulse_tap_{j.data[7:]}")
    return b


# ----------------------------------------------------------------------------- campaigns
def legal_geometries():
    """Named legal WG geometries (h, w, cin, pad, n, note, data)."""
    g = [
        (32, 32, 3, 1, 16, "CIFAR conv1 shape", "random"),
        (16, 16, 16, 1, 32, "CIFAR conv3 shape", "random"),
        (28, 28, 1, 0, 8, "MNIST VALID, Wout=26, 19 straddling tiles", "random"),
        (5, 10, 5, 0, 8, "VALID Wout=8 boundary", "ramp"),
        (4, 8, 6, 1, 13, "SAME Wout=8 boundary", "ramp"),
        (3, 12, 4, 0, 7, "VALID smallest height Hout=1", "random"),
        (1, 64, 16, 1, 8, "SAME H=1, row capacity exactly 16 words", "random"),
        (2, 40, 24, 1, 8, "row capacity 15 words", "random"),
        (1, 128, 8, 1, 3, "W=128 maximum", "random"),
        (2, 8, 128, 1, 9, "Cin=128 maximum, row capacity 16", "random"),
        (32, 32, 1, 1, 1, "M=1024 maximum, N=1", "random"),
        (3, 9, 3, 1, 8, "row bytes 27, nonzero rounded suffix", "random"),
        (6, 11, 13, 1, 10, "Cin=13 irregular, row phases", "extremes"),
        (5, 10, 7, 0, 5, "Cin=7 VALID, vk=63", "random"),
        (3, 8, 57, 1, 8, "Cin=57, vk=1", "random"),
        (4, 13, 31, 1, 17, "Cin=31, straddle, N tail", "random"),
        (8, 64, 1, 1, 2, "row bytes 64 (8 B per beat boundary)", "random"),
        (2, 8, 1, 1, 8, "row bytes 8 (single beat rows)", "random"),
        (3, 32, 16, 0, 4, "row bytes 512 exactly", "random"),
        (3, 40, 13, 1, 4, "row bytes 520 > 512", "random"),
    ]
    for tap in range(9):
        g.append((5, 9, 3, 1, 9, f"single impulse tap {tap}", f"impulse{tap}"))
    return g


def build_campaign(kind, master_seed):
    jobs = []

    def add(**kw):
        jobs.append(Job(**kw))
        return jobs[-1]

    seed = iter(range(master_seed, master_seed + 100000))
    geoms = legal_geometries()
    if kind == "smoke":
        geoms = [geoms[i] for i in (0, 2, 3, 12, 14, 11)]
    # D2 off/on (WG-C-02): every legal geometry under trim0/pipe0 and trim1/pipe1
    for idx, (h, w, cin, pad, n, note, data) in enumerate(geoms):
        pair_seed = next(seed)
        for tk, dp in ((0, 0), (1, 1)):
            add(name=f"g{idx:02d}_t{tk}p{dp}", h=h, w=w, cin=cin, pad=pad, n=n, trim_k=tk,
                dma_pipe=dp, seed=pair_seed, data=data, note=note,
                req=["WG-T-01", "WG-T-02", "WG-A-01", "WG-A-02", "WG-A-03", "WG-F-01", "WG-F-02",
                     "WG-C-02", "WG-C-03"])
    # option crosses and broadcast-ignored (WG-C-01/02)
    base = geoms[min(3, len(geoms) - 1)]
    for tk, dp, bc in ((1, 0, 0), (0, 1, 1), (1, 1, 1)):
        add(name=f"x_t{tk}p{dp}b{bc}", h=base[0], w=base[1], cin=base[2], pad=base[3], n=base[4],
            trim_k=tk, dma_pipe=dp, a_bcast=bc, seed=next(seed), note="option cross", req=["WG-C-01", "WG-C-02"])
    # Cin sweep (WG-T-03; every vk 1..64 has a witness because gcd(9,64)=1)
    sweep = range(1, 129) if kind == "full" else (1, 2, 7, 8, 9, 13, 57, 64, 65, 128)
    for cin in sweep:
        add(name=f"cin{cin:03d}", h=3, w=8, cin=cin, pad=1, n=8 if cin % 4 else 9,
            trim_k=cin % 2, dma_pipe=(cin // 2) % 2, seed=next(seed), note="Cin sweep",
            req=["WG-T-03", "WG-A-03"])
    for tail in range(8):
        add(name=f"tails{tail}", h=3, w=8 + tail, cin=3, pad=1, n=8 + tail,
            seed=next(seed), note="M/N tail residues", req=["WG-A-01", "WG-A-02", "WG-C-02"])
    # address phases: base at 0x...FF8 and rows crossing 4 KiB pages
    add(name="addr_ff8", h=6, w=11, cin=13, pad=1, n=8, a_base=0x1001_0FF8, seed=next(seed),
        note="A base 0x...FF8, rows cross 4 KiB", req=["WG-F-01", "WG-F-02"])
    add(name="addr_pages", h=8, w=128, cin=8, pad=1, n=8, a_base=0x1001_0F00, seed=next(seed), dma_pipe=1,
        note="1 KiB rows crossing pages", req=["WG-F-01", "WG-F-02"])
    # source at the last legal aligned beat of the aperture, and one beat beyond
    sz = rnd8(3*9*3)
    add(name="aper_last", h=3, w=9, cin=3, pad=1, n=8, a_base=APER_LAST + 1 - sz, seed=next(seed),
        note="source ends at the aperture's last beat", req=["WG-V-01"])
    add(name="aper_over", h=3, w=9, cin=3, pad=1, n=8, a_base=APER_LAST + 1 - sz + 8, seed=next(seed),
        note="one beat outside the aperture", req=["WG-V-01", "WG-V-02"])
    # B placed directly after the rounded source (legal) and overlapping the rounded suffix
    add(name="b_after_suffix", h=3, w=9, cin=3, pad=1, n=8, b_base=A_DEF + sz, seed=next(seed),
        note="B at A + round_up(HWC,8): legal", req=["WG-V-01"])
    add(name="b_in_suffix", h=3, w=9, cin=3, pad=1, n=8, b_base=A_DEF + sz - 8, seed=next(seed),
        note="B overlaps the rounded source suffix", req=["WG-V-01", "WG-V-02"])
    # B-D7 error / reason cases (WG-V-02)
    for nm, kw in (
        ("e_h0", dict(h=0, w=8, cin=3, pad=1)), ("e_w0", dict(h=4, w=0, cin=3, pad=1)),
        ("e_cin0", dict(h=4, w=8, cin=0, pad=1)), ("e_hout0", dict(h=2, w=12, cin=3, pad=0)),
        ("e_wout7_valid", dict(h=4, w=9, cin=3, pad=0)), ("e_wout7_same", dict(h=4, w=7, cin=3, pad=1)),
        ("e_rowcap17_w", dict(h=1, w=136, cin=1, pad=1)), ("e_rowcap17_c", dict(h=2, w=8, cin=129, pad=1)),
        ("e_rowcap_and_mismatch", dict(h=2, w=40, cin=32, pad=1, gemm_m=7)),
        ("e_empty_and_rowcap", dict(h=1, w=200, cin=1, pad=0)),
        ("e_mismatch_m", dict(h=4, w=8, cin=3, pad=1, gemm_m=31)),
        ("e_mismatch_k", dict(h=4, w=8, cin=3, pad=1, gemm_k=26)),
        ("e_m_over_1024", dict(h=33, w=32, cin=1, pad=1)),
        ("e_misalign_and_geom", dict(h=4, w=7, cin=3, pad=1, a_base=A_DEF + 4)),
        ("e_misalign_a", dict(h=4, w=8, cin=3, pad=1, a_base=A_DEF + 4)),
        ("e_misalign_c", dict(h=4, w=8, cin=3, pad=1, c_base=C_DEF + 4)),
        ("e_wrap_a", dict(h=4, w=8, cin=3, pad=1, a_base=0xFFFF_FFFF_FFFF_FFF8)),
        ("e_region_a_hi", dict(h=4, w=8, cin=3, pad=1, a_base=0x1_1001_0000)),
        ("e_region_low", dict(h=4, w=8, cin=3, pad=1, a_base=0x0800_0000)),
        ("e_geom_and_region", dict(h=4, w=8, cin=0, pad=1, a_base=0x0800_0000)),
        ("e_overlap_ac", dict(h=4, w=8, cin=3, pad=1, c_base=A_DEF + 64)),
        ("e_vgu_n33", dict(h=4, w=8, cin=3, pad=1, n=33, vgu_en=1)),
        ("e_vgu_and_fixed", dict(h=4, w=8, cin=3, pad=1, vgu_en=1, cnn_int8=1)),
        ("e_fixed_shape", dict(h=4, w=8, cin=3, pad=1, cnn_int8=1)),
    ):
        kw.setdefault("n", 8)
        add(name=nm, seed=next(seed), note="rejected START", req=["WG-V-01", "WG-V-02", "WG-I-02"], **kw)
    # disabled mode: legacy Packed-A with invalid staged geometry, RAW -> WG -> RAW (WG-C-01)
    add(name="legacy_raw", h=5, w=10, cin=5, pad=0, n=8, wg_en=0, seed=next(seed), stage_geom=0,
        note="WG disabled, legacy Packed-A, zero (invalid) staged geometry", req=["WG-C-01"])
    add(name="wg_between", h=5, w=10, cin=5, pad=0, n=8, seed=next(seed), note="RAW->WG->RAW",
        req=["WG-C-01", "WG-R-02"])
    add(name="legacy_raw_trim", h=5, w=10, cin=5, pad=0, n=8, wg_en=0, trim_k=1, dma_pipe=1,
        seed=next(seed), stage_geom=0x01FF_FFFF, note="WG disabled, D2 on", req=["WG-C-01", "WG-C-02"])
    # VGU output both relu settings, raw/VGU/raw
    add(name="vgu_relu", h=8, w=8, cin=16, pad=1, n=16, vgu_en=1, vgu_relu=1, seed=next(seed),
        note="VGU RELU", req=["WG-C-02"])
    add(name="vgu_none_d2", h=8, w=8, cin=13, pad=1, n=32, vgu_en=1, vgu_relu=0, trim_k=1, dma_pipe=1,
        seed=next(seed), note="VGU NONE, D2 on", req=["WG-C-02"])
    # fixed MNIST mode, WG off then on: differential C equality
    fs = next(seed)              # same seed: identical tensor and weights in both jobs
    add(name="fixed_legacy", h=28, w=28, cin=1, pad=0, n=8, wg_en=0, cnn_int8=1, seed=fs,
        note="fixed 676x8x9 legacy A", req=["WG-C-02"])
    add(name="fixed_wg", h=28, w=28, cin=1, pad=0, n=8, cnn_int8=1, seed=fs, cmp_with="fixed_legacy",
        c_base=C_DEF + 0x10000, note="fixed mode with WG: C equals the legacy job", req=["WG-C-02"])
    # back-to-back complementary patterns at the same address (WG-R-02)
    add(name="pat_a", h=6, w=11, cin=13, pad=1, n=8, seed=next(seed), note="pattern", req=["WG-R-02"])
    add(name="pat_a_inv", h=6, w=11, cin=13, pad=1, n=8, data="complement", seed=next(seed),
        note="complement at same address, back-to-back START", req=["WG-R-02"])
    # abort and busy restage (WG-R-01, WG-I-02)
    add(name="abort_mid", h=8, w=16, cin=13, pad=1, n=16, abort_after=200, seed=next(seed),
        note="soft reset after 200 commits", req=["WG-R-01", "WG-R-02"])
    add(name="after_abort", h=8, w=16, cin=13, pad=1, n=16, data="complement", seed=next(seed),
        note="same buffers after abort", req=["WG-R-02"])
    add(name="restage_busy", h=8, w=16, cin=13, pad=1, n=16, restage_after=100, seed=next(seed),
        note="staging rewrite + busy START mid-job", req=["WG-I-02"])
    return jobs


def run(out, kind, check, master_seed=20261201):
    outdir = Path(out)/kind
    outdir.mkdir(parents=True, exist_ok=True)
    jobs = build_campaign(kind, master_seed)
    shared, manifest = {"index": {}}, []
    for i, j in enumerate(jobs):
        rec = emit_job(j, outdir, check, shared)
        shared["index"][j.name] = i
        manifest.append(rec)
    camp = Writer(outdir/"campaign.txt")
    for j in jobs:
        camp.add(j.name)
    camp_digest = camp.close()
    # required bins: union of witnesses; exclusions are listed in COVERAGE.md
    bins = sorted(set(b for r in manifest for b in r["cov"]))
    rb = Writer(outdir/"required_bins.txt")
    for b in bins:
        rb.add(b)
    bins_digest = rb.close()
    agg = hashlib.sha256("".join(json.dumps(r["files"], sort_keys=True) for r in manifest).encode()).hexdigest()
    summary = dict(campaign=kind, master_seed=master_seed, jobs=len(jobs), campaign_sha256=camp_digest,
                   required_bins_sha256=bins_digest, required_bins=len(bins), aggregate_sha256=agg,
                   python=sys.version.split()[0], numpy=np.__version__, records=manifest)
    (outdir/"manifest.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--campaign", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    s = run(a.out, a.campaign, a.check)
    print(f"{s['campaign']}: {s['jobs']} jobs, {s['required_bins']} bins, aggregate {s['aggregate_sha256']}")
