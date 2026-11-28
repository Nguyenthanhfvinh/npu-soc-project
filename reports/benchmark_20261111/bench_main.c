#include "npu_hal.h"
#include "cpu_ops.h"
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint64_t kind;
    uint64_t m, n, k;
    uint64_t fault;
    uint64_t input, w1, w2, bias1, bias2, mult, shift;
    uint64_t expected[16];
} parameters;

static const parameters *const p = (const parameters *)UINT64_C(0x80100000);
static volatile uint64_t *const mail = (volatile uint64_t *)UINT64_C(0x807ff000);
static volatile uint64_t *const perf = (volatile uint64_t *)UINT64_C(0x807cf000);
static struct npu_hal hal;
static volatile uint64_t irq_seen, claim_count, complete_count;
static volatile int irq_result;
static uint64_t compares;

#define NOINIT __attribute__((section(".noinit")))
static int32_t raw1[16384] NOINIT, cpu_raw1[16384] NOINIT;
static int32_t biased[5408] NOINIT, rounded[5408] NOINIT, raw2[256] NOINIT, cpu_raw2[256] NOINIT, logits[10] NOINIT;
static int8_t quant[5408] NOINIT, relu_out[5408] NOINIT, pool[1352] NOINIT, cols[6084] NOINIT, weights[72] NOINIT;
static uint32_t prediction, cpu_prediction, fast_prediction;

typedef uint64_t alias_word __attribute__((may_alias));

static inline uint64_t rdcycle(void) {
    uint64_t v;
    __asm__ volatile("csrr %0, mcycle" : "=r"(v));
    return v;
}

/* Phase boundary: drain CPU stores (including dirty D-cache lines that CVA6 writes back on
 * FENCE) before reading mcycle, so that every phase pays for the memory traffic it created
 * instead of pushing it into the next phase (in particular into the HAL FENCE before START). */
static inline uint64_t rdcycle_fenced(void) {
    __asm__ volatile("fence iorw, iorw" ::: "memory");
    return rdcycle();
}

static inline uint64_t rdinstret(void) {
    uint64_t v;
    __asm__ volatile("csrr %0, minstret" : "=r"(v));
    return v;
}

void *memcpy(void *d, const void *s, size_t n) {
    unsigned char *a = d;
    const unsigned char *b = s;
    for (size_t i = 0; i < n; i++) a[i] = b[i];
    return d;
}

void *memset(void *d, int c, size_t n) {
    unsigned char *a = d;
    for (size_t i = 0; i < n; i++) a[i] = (unsigned char)c;
    return d;
}

void *memmove(void *d, const void *s, size_t n) {
    unsigned char *a = d;
    const unsigned char *b = s;
    if (a < b) for (size_t i = 0; i < n; i++) a[i] = b[i];
    else while (n) { --n; a[n] = b[n]; }
    return d;
}

static void finish(uint64_t code) {
    mail[1] = compares;
    mail[2] = claim_count;
    mail[3] = complete_count;
    mail[4] = prediction;
    npu_hal_fence();
    mail[0] = code;
    for (;;) __asm__ volatile("wfi");
}

static void must(int ok, uint64_t code) {
    if (!ok) finish(UINT64_C(0xbad00000) + code);
}

static void check_eq(unsigned id, const void *a_ptr, const void *b_ptr, size_t n) {
    const uint8_t *a = a_ptr, *b = b_ptr;
    size_t i = 0;
    if ((((uintptr_t)a | (uintptr_t)b) & 7u) == 0) {
        for (; i + 8 <= n; i += 8)
            if (*(const alias_word *)(a + i) != *(const alias_word *)(b + i))
                finish(UINT64_C(0xbad10000) + id);
    }
    for (; i < n; i++)
        if (a[i] != b[i]) finish(UINT64_C(0xbad10000) + id);
    ++compares;
}

void machine_trap(void) {
    uint64_t cause;
    __asm__ volatile("csrr %0, mcause" : "=r"(cause));
    must(cause == (UINT64_C(1) << 63) + 11, 1);
    volatile uint32_t *claim = (volatile uint32_t *)UINT64_C(0x04200004);
    uint32_t source = *claim;
    must(source == 58, 2);
    ++claim_count;
    irq_result = npu_hal_irq(&hal);
    if (irq_result == NPU_EBUSY) *(volatile uint32_t *)UINT64_C(0x0301000c) = 0;
    npu_hal_fence();
    __asm__ volatile("nop; nop; nop; nop");
    *claim = source;
    ++complete_count;
    ++irq_seen;
}

static void setup_irq(void) {
    *(volatile uint32_t *)UINT64_C(0x040000e8) = 1;
    *(volatile uint32_t *)UINT64_C(0x04002004) = UINT32_C(1) << 26;
    *(volatile uint32_t *)UINT64_C(0x04200000) = 0;
    *(volatile uint32_t *)UINT64_C(0x0301000c) = 3;
    __asm__ volatile("csrs mie, %0" :: "r"(UINT64_C(1) << 11));
    __asm__ volatile("csrsi mstatus, 8");
}

static void wait_irq(void) {
    while (!irq_seen) {
        __asm__ volatile("csrci mstatus, 8");
        if (!irq_seen) __asm__ volatile("wfi");
        __asm__ volatile("csrsi mstatus, 8");
    }
}

static void cpu_gemm(unsigned m, unsigned n, unsigned k, const int8_t *a, const int8_t *b, int32_t *c) {
    for (unsigned i = 0; i < m; i++) {
        const int8_t *a_row = a + i * k;
        int32_t *c_row = c + i * n;
        for (unsigned j = 0; j < n; j++) c_row[j] = 0;
        for (unsigned kk = 0; kk < k; kk++) {
            int32_t av = (int32_t)a_row[kk];
            const int8_t *b_row = b + kk * n;
            for (unsigned j = 0; j < n; j++) {
                c_row[j] += av * (int32_t)b_row[j];
            }
        }
    }
}

/* Baseline byte-by-byte pack_a */
static void pack_a(unsigned m, unsigned n, unsigned k, const int8_t *a, volatile uint64_t *packed) {
    unsigned nt = (n + 7) / 8, q = (k + 63) / 64;
    for (unsigned mi = 0; mi < (m + 7) / 8; mi++) {
        unsigned base = mi * nt * q * 64, words = q * 64;
        for (unsigned kk = 0; kk < words; kk++) {
            uint64_t word = 0;
            if (kk < k) {
                if (m == 1) word = (uint8_t)a[kk];
                else for (unsigned lane = 0; lane < 8; lane++)
                    if (mi * 8 + lane < m)
                        word |= (uint64_t)(uint8_t)a[(mi * 8 + lane) * k + kk] << (lane * 8);
            }
            packed[base + kk] = word;
        }
        for (unsigned nj = 1; nj < nt; nj++)
            for (unsigned kk = 0; kk < words; kk++)
                packed[base + nj * words + kk] = packed[base + kk];
    }
}

/* Direction 1A: Optimized 64-bit cached staging + broadcast pack_a_fast */
static uint64_t stage_buf[4096] NOINIT;
static void pack_a_fast(unsigned m, unsigned n, unsigned k, const int8_t * restrict a, volatile uint64_t * restrict packed) {
    unsigned mt = (m + 7) >> 3, nt = (n + 7) >> 3, q = (k + 63) >> 6;
    unsigned words = q << 6;
    if (m == 1) {
        for (unsigned kk = 0; kk < k; kk++) {
            stage_buf[kk] = (uint64_t)(uint8_t)a[kk];
        }
        for (unsigned kk = k; kk < words; kk++) {
            stage_buf[kk] = 0;
        }
        for (unsigned nj = 0; nj < nt; nj++) {
            volatile uint64_t * restrict dst = packed + nj * words;
            for (unsigned kk = 0; kk < words; kk += 4) {
                dst[kk]     = stage_buf[kk];
                dst[kk + 1] = stage_buf[kk + 1];
                dst[kk + 2] = stage_buf[kk + 2];
                dst[kk + 3] = stage_buf[kk + 3];
            }
        }
        return;
    }
    for (unsigned mi = 0; mi < mt; mi++) {
        unsigned row_base = mi << 3;
        unsigned valid_lanes = (row_base + 8 <= m) ? 8 : (m - row_base);
        if (valid_lanes == 8) {
            const int8_t *r0 = a + (row_base + 0) * k;
            const int8_t *r1 = a + (row_base + 1) * k;
            const int8_t *r2 = a + (row_base + 2) * k;
            const int8_t *r3 = a + (row_base + 3) * k;
            const int8_t *r4 = a + (row_base + 4) * k;
            const int8_t *r5 = a + (row_base + 5) * k;
            const int8_t *r6 = a + (row_base + 6) * k;
            const int8_t *r7 = a + (row_base + 7) * k;
            for (unsigned kk = 0; kk < k; kk++) {
                stage_buf[kk] = ((uint64_t)(uint8_t)r0[kk])
                              | ((uint64_t)(uint8_t)r1[kk] << 8)
                              | ((uint64_t)(uint8_t)r2[kk] << 16)
                              | ((uint64_t)(uint8_t)r3[kk] << 24)
                              | ((uint64_t)(uint8_t)r4[kk] << 32)
                              | ((uint64_t)(uint8_t)r5[kk] << 40)
                              | ((uint64_t)(uint8_t)r6[kk] << 48)
                              | ((uint64_t)(uint8_t)r7[kk] << 56);
            }
        } else {
            for (unsigned kk = 0; kk < k; kk++) {
                uint64_t w = 0;
                for (unsigned lane = 0; lane < valid_lanes; lane++) {
                    w |= (uint64_t)(uint8_t)a[(row_base + lane) * k + kk] << (lane * 8);
                }
                stage_buf[kk] = w;
            }
        }
        for (unsigned kk = k; kk < words; kk++) {
            stage_buf[kk] = 0;
        }
        unsigned base = mi * nt * words;
        for (unsigned nj = 0; nj < nt; nj++) {
            volatile uint64_t * restrict dst = packed + base + nj * words;
            for (unsigned kk = 0; kk < words; kk += 4) {
                dst[kk]     = stage_buf[kk];
                dst[kk + 1] = stage_buf[kk + 1];
                dst[kk + 2] = stage_buf[kk + 2];
                dst[kk + 3] = stage_buf[kk + 3];
            }
        }
    }
}

/* Direction 1B: Direct fused im2col + tile packing for 3x3 single-channel conv (k=9, n=8 -> nt=1, q=1) */
static void im2col_pack_conv3x3_s1(const int8_t * restrict img, unsigned h, unsigned w, volatile uint64_t * restrict packed) {
    unsigned oh = h - 2, ow = w - 2;
    unsigned total_patches = oh * ow;
    unsigned mt = (total_patches + 7) >> 3;
    for (unsigned mi = 0; mi < mt; mi++) {
        unsigned p_base = mi << 3;
        unsigned valid = (p_base + 8 <= total_patches) ? 8 : (total_patches - p_base);
        const int8_t *patch_ptr[8];
        for (unsigned lane = 0; lane < valid; lane++) {
            unsigned idx = p_base + lane;
            unsigned py = idx / ow, px = idx % ow;
            patch_ptr[lane] = img + py * w + px;
        }
        uint64_t wbuf[9] = {0, 0, 0, 0, 0, 0, 0, 0, 0};
        for (unsigned lane = 0; lane < valid; lane++) {
            const int8_t *p0 = patch_ptr[lane];
            const int8_t *p1 = p0 + w;
            const int8_t *p2 = p1 + w;
            unsigned sh = lane * 8;
            wbuf[0] |= (uint64_t)(uint8_t)p0[0] << sh;
            wbuf[1] |= (uint64_t)(uint8_t)p0[1] << sh;
            wbuf[2] |= (uint64_t)(uint8_t)p0[2] << sh;
            wbuf[3] |= (uint64_t)(uint8_t)p1[0] << sh;
            wbuf[4] |= (uint64_t)(uint8_t)p1[1] << sh;
            wbuf[5] |= (uint64_t)(uint8_t)p1[2] << sh;
            wbuf[6] |= (uint64_t)(uint8_t)p2[0] << sh;
            wbuf[7] |= (uint64_t)(uint8_t)p2[1] << sh;
            wbuf[8] |= (uint64_t)(uint8_t)p2[2] << sh;
        }
        volatile uint64_t * restrict dst = packed + (mi << 6);
        for (unsigned kk = 0; kk < 9; kk++) dst[kk] = wbuf[kk];
        for (unsigned kk = 9; kk < 64; kk++) dst[kk] = 0;
    }
}

/* Direction 1C: Fast 64-bit word unpack_c_fast and Single-Pass Fused Unpack + Bias + Requant + ReLU */
static void unpack_c_fast(unsigned m, unsigned n, const volatile uint64_t * restrict c_packed64, int32_t * restrict out) {
    unsigned nt = (n + 7) >> 3;
    if (m == 1) {
        for (unsigned nj = 0; nj < nt; nj++) {
            const volatile uint64_t *tile = c_packed64 + (nj << 5);
            unsigned col_base = nj << 3;
            for (unsigned p2 = 0; p2 < 4; p2++) {
                unsigned c0 = col_base + (p2 << 1);
                if (c0 < n) {
                    uint64_t w64 = tile[p2];
                    out[c0] = (int32_t)(uint32_t)w64;
                    if (c0 + 1 < n) out[c0 + 1] = (int32_t)(uint32_t)(w64 >> 32);
                }
            }
        }
        return;
    }
    for (unsigned i = 0; i < m; i++) {
        unsigned mi = i >> 3, r_in = i & 7;
        int32_t * restrict out_row = out + i * n;
        for (unsigned nj = 0; nj < nt; nj++) {
            const volatile uint64_t *tile_row = c_packed64 + ((mi * nt + nj) << 5) + (r_in << 2);
            unsigned col_base = nj << 3;
            if (col_base + 8 <= n) {
                uint64_t w0 = tile_row[0], w1 = tile_row[1], w2 = tile_row[2], w3 = tile_row[3];
                out_row[col_base + 0] = (int32_t)(uint32_t)w0;
                out_row[col_base + 1] = (int32_t)(uint32_t)(w0 >> 32);
                out_row[col_base + 2] = (int32_t)(uint32_t)w1;
                out_row[col_base + 3] = (int32_t)(uint32_t)(w1 >> 32);
                out_row[col_base + 4] = (int32_t)(uint32_t)w2;
                out_row[col_base + 5] = (int32_t)(uint32_t)(w2 >> 32);
                out_row[col_base + 6] = (int32_t)(uint32_t)w3;
                out_row[col_base + 7] = (int32_t)(uint32_t)(w3 >> 32);
            } else {
                for (unsigned p2 = 0; p2 < 4; p2++) {
                    unsigned c0 = col_base + (p2 << 1);
                    if (c0 < n) {
                        uint64_t w64 = tile_row[p2];
                        out_row[c0] = (int32_t)(uint32_t)w64;
                        if (c0 + 1 < n) out_row[c0 + 1] = (int32_t)(uint32_t)(w64 >> 32);
                    }
                }
            }
        }
    }
}

static inline int8_t fused_post_elem(int32_t raw_val, int32_t bias_val, int32_t mult, int shift) {
    int64_t sum = (int64_t)raw_val + (int64_t)bias_val;
    int64_t prod = sum * (int64_t)mult;
    int64_t half = INT64_C(1) << (shift - 1);
    int64_t r = prod >= 0 ? (prod + half) >> shift : -((-prod + half) >> shift);
    if (r <= 0) return 0; /* fused ReLU */
    return r > 127 ? INT8_C(127) : (int8_t)r;
}

static void unpack_fused_bias_requant_relu(
    unsigned m, unsigned n,
    const volatile uint64_t * restrict c_packed64,
    const int32_t * restrict bias,
    int32_t mult, int shift,
    int8_t * restrict out_relu
) {
    unsigned nt = (n + 7) >> 3;
    for (unsigned i = 0; i < m; i++) {
        unsigned mi = i >> 3, r_in = i & 7;
        int8_t * restrict row_out = out_relu + i * n;
        for (unsigned nj = 0; nj < nt; nj++) {
            const volatile uint64_t *tile_row = c_packed64 + ((mi * nt + nj) << 5) + (r_in << 2);
            unsigned col_base = nj << 3;
            for (unsigned p2 = 0; p2 < 4; p2++) {
                unsigned c0 = col_base + (p2 << 1);
                if (c0 < n) {
                    uint64_t w64 = tile_row[p2];
                    int32_t v0 = (int32_t)(uint32_t)w64;
                    row_out[c0] = fused_post_elem(v0, bias[c0], mult, shift);
                    if (c0 + 1 < n) {
                        int32_t v1 = (int32_t)(uint32_t)(w64 >> 32);
                        row_out[c0 + 1] = fused_post_elem(v1, bias[c0 + 1], mult, shift);
                    }
                }
            }
        }
    }
}

static void submit_npu(unsigned m, unsigned n, unsigned k, uint64_t a_addr, uint64_t b_addr, uint64_t c_addr) {
    struct npu_job j = {a_addr, b_addr, c_addr, m, n, k};
    irq_seen = 0;
    setup_irq();
    must(npu_hal_submit(&hal, &j) == 0, 3);
    wait_irq();
    must(irq_result == 0, 4);
}

static void unpack_c(unsigned m, unsigned n, const volatile int32_t *c_packed, int32_t *out) {
    unsigned nt = (n + 7) / 8;
    for (unsigned i = 0; i < m; i++)
        for (unsigned j = 0; j < n; j++)
            out[i * n + j] = c_packed[((i / 8) * nt + j / 8) * 64 + (i % 8) * 8 + j % 8];
}

static void benchmark_gemm_kernel(void) {
    unsigned m = (unsigned)p->m, n = (unsigned)p->n, k = (unsigned)p->k;
    const int8_t *a = (const int8_t *)(uintptr_t)p->input;
    const int8_t *b = (const int8_t *)(uintptr_t)p->w1;
    volatile uint64_t *packed_a = (volatile uint64_t *)UINT64_C(0x80400000);
    volatile int32_t *packed_c = (volatile int32_t *)UINT64_C(0x807c0000);
    volatile uint64_t *packed_c64 = (volatile uint64_t *)UINT64_C(0x807c0000);

    // 1. Measure baseline NPU path
    uint64_t c0 = rdcycle_fenced(), i0 = rdinstret();
    pack_a(m, n, k, a, packed_a);
    uint64_t c1 = rdcycle_fenced(), i1 = rdinstret();
    submit_npu(m, n, k, UINT64_C(0x80400000), UINT64_C(0x80600000), UINT64_C(0x807c0000));
    uint64_t c2 = rdcycle_fenced(), i2 = rdinstret();
    unpack_c(m, n, packed_c, raw1);
    uint64_t c3 = rdcycle_fenced(), i3 = rdinstret();

    // 2. Measure Direction-1 Optimized NPU path (pack_a_fast + NPU + unpack_c_fast)
    uint64_t f0 = rdcycle_fenced(), fi0 = rdinstret();
    pack_a_fast(m, n, k, a, packed_a);
    uint64_t f1 = rdcycle_fenced();
    submit_npu(m, n, k, UINT64_C(0x80400000), UINT64_C(0x80600000), UINT64_C(0x807c0000));
    uint64_t f2 = rdcycle_fenced();
    unpack_c_fast(m, n, packed_c64, cpu_raw1);
    uint64_t f3 = rdcycle_fenced(), fi3 = rdinstret();

    // Verify fast path matches baseline NPU path bit-for-bit
    check_eq(2, raw1, cpu_raw1, (size_t)m * n * sizeof(int32_t));

    // 3. Measure CPU-only GEMM path on cached memory
    uint64_t c4 = rdcycle_fenced(), i4 = rdinstret();
    cpu_gemm(m, n, k, a, b, cpu_raw1);
    uint64_t c5 = rdcycle(), i5 = rdinstret();

    // Verify exact bit-for-bit equality between CPU-only and NPU
    check_eq(0, raw1, cpu_raw1, (size_t)m * n * sizeof(int32_t));
    if (p->expected[0]) {
        check_eq(1, raw1, (const void *)(uintptr_t)p->expected[0], (size_t)m * n * sizeof(int32_t));
    }

    perf[0] = c1 - c0;   // baseline pack_a_cycles
    perf[1] = c2 - c1;   // npu_hw_cycles
    perf[2] = c3 - c2;   // baseline unpack_c_cycles
    perf[3] = c3 - c0;   // baseline npu_total_e2e_cycles
    perf[4] = c5 - c4;   // cpu_only_cycles
    perf[5] = i1 - i0;   // pack_a_instret
    perf[6] = i2 - i1;   // npu_hw_instret
    perf[7] = i3 - i2;   // unpack_c_instret
    perf[8] = i3 - i0;   // npu_total_instret
    perf[9] = i5 - i4;   // cpu_only_instret
    perf[10] = f1 - f0;  // fast_pack_a_cycles
    perf[11] = f3 - f2;  // fast_unpack_c_cycles
    perf[12] = f3 - f0;  // fast_npu_e2e_cycles
    perf[13] = fi3 - fi0;// fast_npu_e2e_instret
    perf[14] = f2 - f1;  // fast_npu_hw_cycles (second submit, same job)
}

static void benchmark_network(void) {
    const int8_t *x = (const int8_t *)(uintptr_t)p->input;
    int cnn = (p->kind == 11);
    unsigned count = cnn ? 5408 : 100, rows = cnn ? 676 : 1, channels = cnn ? 8 : 100;
    unsigned k1 = cnn ? 9 : 784, k2 = cnn ? 1352 : 100;
    volatile uint64_t *packed_a = (volatile uint64_t *)UINT64_C(0x80400000);
    volatile int32_t *packed_c = (volatile int32_t *)UINT64_C(0x807c0000);
    volatile uint64_t *packed_c64 = (volatile uint64_t *)UINT64_C(0x807c0000);

    // --- 1. Baseline NPU Accelerated Inference ---
    uint64_t t0 = rdcycle_fenced(), ins0 = rdinstret();
    if (cnn) {
        must(npu_im2col(x, 784, 28, 28, 1, 3, 3, cols, 6084) == 0, 10);
    }
    uint64_t t1 = rdcycle_fenced();

    const int8_t *in1 = cnn ? cols : x;
    pack_a(rows, channels, k1, in1, packed_a);
    uint64_t t2 = rdcycle_fenced();
    submit_npu(rows, channels, k1, UINT64_C(0x80400000), UINT64_C(0x80600000), UINT64_C(0x807c0000));
    uint64_t t3 = rdcycle_fenced();
    unpack_c(rows, channels, packed_c, raw1);
    uint64_t t4 = rdcycle_fenced();

    must(npu_bias(raw1, rows, channels, (const int32_t *)(uintptr_t)p->bias1, biased) == 0, 12);
    must(npu_requant(biased, count, (int32_t)p->mult, (int)p->shift, rounded, quant) == 0, 13);
    must(npu_relu(quant, count, relu_out) == 0, 14);
    if (cnn) {
        must(npu_pool2(relu_out, 5408, 26, 26, 8, pool, 1352) == 0, 15);
    }
    uint64_t t5 = rdcycle_fenced();

    const int8_t *in2 = cnn ? pool : relu_out;
    pack_a(1, 10, k2, in2, packed_a);
    uint64_t t6 = rdcycle_fenced();
    submit_npu(1, 10, k2, UINT64_C(0x80400000), UINT64_C(0x80640000), UINT64_C(0x807c0000));
    uint64_t t7 = rdcycle_fenced();
    unpack_c(1, 10, packed_c, raw2);
    uint64_t t8 = rdcycle_fenced();

    must(npu_bias(raw2, 1, 10, (const int32_t *)(uintptr_t)p->bias2, logits) == 0, 16);
    must(npu_argmax(logits, 1, 10, &prediction) == 0, 17);
    uint64_t t9 = rdcycle_fenced(), ins1 = rdinstret();

    // --- 2. Direction-1 Optimized NPU Inference (Fused im2col+pack, pack_a_fast, fused unpack+bias+requant+relu) ---
    uint64_t f0 = rdcycle_fenced(), fins0 = rdinstret();
    if (cnn) {
        im2col_pack_conv3x3_s1(x, 28, 28, packed_a);
    } else {
        pack_a_fast(rows, channels, k1, x, packed_a);
    }
    uint64_t f1 = rdcycle_fenced();
    submit_npu(rows, channels, k1, UINT64_C(0x80400000), UINT64_C(0x80600000), UINT64_C(0x807c0000));
    uint64_t f2 = rdcycle_fenced();
    unpack_fused_bias_requant_relu(rows, channels, packed_c64, (const int32_t *)(uintptr_t)p->bias1, (int32_t)p->mult, (int)p->shift, quant);
    if (cnn) {
        must(npu_pool2(quant, 5408, 26, 26, 8, pool, 1352) == 0, 15);
    }
    uint64_t f3 = rdcycle_fenced();
    pack_a_fast(1, 10, k2, cnn ? pool : quant, packed_a);
    uint64_t f4 = rdcycle_fenced();
    submit_npu(1, 10, k2, UINT64_C(0x80400000), UINT64_C(0x80640000), UINT64_C(0x807c0000));
    uint64_t f5 = rdcycle_fenced();
    unpack_c_fast(1, 10, packed_c64, cpu_raw2);
    must(npu_bias(cpu_raw2, 1, 10, (const int32_t *)(uintptr_t)p->bias2, logits) == 0, 16);
    must(npu_argmax(logits, 1, 10, &fast_prediction) == 0, 17);
    uint64_t f6 = rdcycle_fenced(), fins1 = rdinstret();

    // Verify fast path intermediate activations & prediction match baseline NPU bit-for-bit
    check_eq(3, quant, relu_out, count * sizeof(int8_t));
    check_eq(4, cpu_raw2, raw2, 10 * sizeof(int32_t));
    must(fast_prediction == prediction, 19);

    // --- 3. CPU-Only Inference (using cpu_gemm instead of NPU) ---
    uint64_t c0 = rdcycle_fenced(), cins0 = rdinstret();
    const int8_t *w1_mat = (const int8_t *)(uintptr_t)p->w1;
    if (cnn) {
        must(npu_im2col(x, 784, 28, 28, 1, 3, 3, cols, 6084) == 0, 10);
        must(npu_weight_matrix((const int8_t *)(uintptr_t)p->w1, 72, 8, 3, 3, 1, weights) == 0, 11);
        w1_mat = weights;
    }
    uint64_t c1 = rdcycle();
    cpu_gemm(rows, channels, k1, cnn ? cols : x, w1_mat, cpu_raw1);
    uint64_t c2 = rdcycle();
    must(npu_bias(cpu_raw1, rows, channels, (const int32_t *)(uintptr_t)p->bias1, biased) == 0, 12);
    must(npu_requant(biased, count, (int32_t)p->mult, (int)p->shift, rounded, quant) == 0, 13);
    must(npu_relu(quant, count, relu_out) == 0, 14);
    if (cnn) {
        must(npu_pool2(relu_out, 5408, 26, 26, 8, pool, 1352) == 0, 15);
    }
    uint64_t c3 = rdcycle();
    cpu_gemm(1, 10, k2, cnn ? pool : relu_out, (const int8_t *)(uintptr_t)p->w2, cpu_raw2);
    uint64_t c4 = rdcycle();
    must(npu_bias(cpu_raw2, 1, 10, (const int32_t *)(uintptr_t)p->bias2, logits) == 0, 16);
    must(npu_argmax(logits, 1, 10, &cpu_prediction) == 0, 17);
    uint64_t c5 = rdcycle(), cins1 = rdinstret();

    // Verify exact parity between CPU-only and NPU-accelerated inference
    check_eq(0, raw1, cpu_raw1, count * sizeof(int32_t));
    check_eq(1, raw2, cpu_raw2, 10 * sizeof(int32_t));
    must(prediction == cpu_prediction, 18);

    perf[0] = t9 - t0; // baseline npu_net_total_cycles
    perf[1] = (t3 - t2) + (t7 - t6); // npu_hw_gemm_cycles
    perf[2] = (t4 - t1) + (t8 - t5); // baseline npu_pack_hw_unpack_cycles
    perf[3] = (t1 - t0) + (t5 - t4) + (t9 - t8); // baseline npu_cpu_non_gemm_cycles
    perf[4] = c5 - c0; // cpu_net_total_cycles
    perf[5] = (c2 - c1) + (c4 - c3); // cpu_gemm_cycles
    perf[6] = (c1 - c0) + (c3 - c2) + (c5 - c4); // cpu_non_gemm_cycles
    perf[7] = ins1 - ins0; // baseline npu_net_instret
    perf[8] = cins1 - cins0; // cpu_net_instret
    perf[9] = f6 - f0; // fast_npu_net_total_cycles
    perf[10] = (f1 - f0) + (f4 - f3); // fast_pack_cycles (includes fused im2col for CNN)
    perf[11] = (f3 - f2) + (f6 - f5); // fast_post_and_pool_cycles
    perf[12] = fins1 - fins0; // fast_npu_net_instret
    perf[13] = (f2 - f1) + (f5 - f4); // fast_npu_hw_gemm_cycles
}

int main(void) {
    for (unsigned i = 0; i < 16; i++) perf[i] = 0;   /* no stale words in the result dump */
    must(npu_hal_init(&hal, 0) == 0, 20);
    if (p->kind == 10 || p->kind == 11) {
        benchmark_network();
    } else {
        benchmark_gemm_kernel();
    }
    finish(UINT64_C(0x600d0000));
    return 0;
}
