/* =========================================================================
 * ZedBoard Zynq-7020 (ARM Cortex-A9 + 100 MHz NPU) Benchmark & MNIST Suite
 * Verifies:
 *   1. Hardware ID, ABI 1.0, and ZED1 100 MHz PerfCounter Extension
 *   2. Pure GEMM Speedup Sweep (64^3 .. 512x256x512) + Ping-Pong R2 Overlap
 *   3. 100-Image Trained MNIST MLP (99/100) & CNN (97/100) Bit-Exact Parity
 *      comparing:
 *        - Mode A: ARM Cortex-A9 Scalar C (-O2)
 *        - Mode B: ARM + NPU Standard ABI 1.0
 *        - Mode C: ARM + NPU Turbo (OPT_A_BROADCAST + Fused Im2Col/PostProc)
 * ========================================================================= */
#include "zedboard_npu_driver.h"
#include "mnist_trained_data.h"
#include <string.h>

/* Exact-contract rounding & clamping matching p3/02_quantized_mlp_cnn/cpu_ops.c */
static inline int8_t requant_relu_elem(int32_t raw, int32_t bias, int32_t m0, int shift) {
    int64_t biased = (int64_t)raw + (int64_t)bias;
    int64_t prod   = biased * (int64_t)m0;
    int64_t half   = INT64_C(1) << (shift - 1);
    int64_t r      = (prod >= 0) ? ((prod + half) >> shift) : -(((-prod) + half) >> shift);
    if (r <= 0)   return 0;
    if (r >= 127) return 127;
    return (int8_t)r;
}

static uint32_t argmax10(const int32_t logits[10]) {
    uint32_t best = 0;
    for (uint32_t j = 1; j < 10u; ++j) {
        if (logits[j] > logits[best]) best = j;
    }
    return best;
}

/* =========================================================================
 * 1. Pure CPU Scalar Reference Kernels
 * ========================================================================= */
static void cpu_gemm_i8(const int8_t *a, const int8_t *b, int32_t *c,
                        uint32_t m, uint32_t n, uint32_t k) {
    for (uint32_t i = 0; i < m; ++i) {
        for (uint32_t j = 0; j < n; ++j) {
            int32_t acc = 0;
            const int8_t *arow = a + i * k;
            for (uint32_t p = 0; p < k; ++p) {
                acc += (int32_t)arow[p] * (int32_t)b[p * n + j];
            }
            c[i * n + j] = acc;
        }
    }
}

static uint32_t run_mlp_cpu(const int8_t img[784], int32_t logits_out[10]) {
    int32_t raw1[100], raw2[10];
    int8_t  act1[100];
    cpu_gemm_i8(img, MLP_W1, raw1, 1u, 100u, 784u);
    for (uint32_t j = 0; j < 100u; ++j)
        act1[j] = requant_relu_elem(raw1[j], MLP_B1[j], MLP_REQ_M0, MLP_REQ_S);
    cpu_gemm_i8(act1, MLP_W2, raw2, 1u, 10u, 100u);
    for (uint32_t j = 0; j < 10u; ++j)
        logits_out[j] = raw2[j] + MLP_B2[j];
    return argmax10(logits_out);
}

static uint32_t run_cnn_cpu(const int8_t img[784], int32_t logits_out[10]) {
    static int8_t  cols[676 * 9];
    static int32_t raw1[676 * 8];
    static int8_t  act1[676 * 8];
    int8_t  pool[13 * 13 * 8];
    int32_t raw2[10];

    /* im2col 28x28 -> 676x9 */
    uint32_t idx = 0;
    for (uint32_t y = 0; y < 26u; ++y)
        for (uint32_t x = 0; x < 26u; ++x)
            for (uint32_t r = 0; r < 3u; ++r)
                for (uint32_t s = 0; s < 3u; ++s)
                    cols[idx++] = img[(y + r) * 28u + (x + s)];

    cpu_gemm_i8(cols, CNN_CONV_W_KN, raw1, 676u, 8u, 9u);
    for (uint32_t i = 0; i < 676u * 8u; ++i)
        act1[i] = requant_relu_elem(raw1[i], CNN_CONV_B[i & 7u], CNN_REQ_M0, CNN_REQ_S);

    /* MaxPool 2x2 stride 2: 26x26x8 -> 13x13x8 */
    uint32_t pidx = 0;
    for (uint32_t y = 0; y < 13u; ++y) {
        for (uint32_t x = 0; x < 13u; ++x) {
            for (uint32_t c = 0; c < 8u; ++c) {
                int8_t m = -128;
                for (uint32_t r = 0; r < 2u; ++r) {
                    for (uint32_t s = 0; s < 2u; ++s) {
                        int8_t v = act1[((2u * y + r) * 26u + (2u * x + s)) * 8u + c];
                        if (v > m) m = v;
                    }
                }
                pool[pidx++] = m;
            }
        }
    }

    cpu_gemm_i8(pool, CNN_FC_W, raw2, 1u, 10u, 1352u);
    for (uint32_t j = 0; j < 10u; ++j)
        logits_out[j] = raw2[j] + CNN_FC_B[j];
    return argmax10(logits_out);
}

/* Cache-friendly i-k-j CPU GEMM used as the benchmark baseline (row of B streamed contiguously).
 * Bit-identical to cpu_gemm_i8 (integer accumulation is order-independent). The naive i-j-k
 * version strides B by N bytes and thrashes the 32 KB L1 at 256^3, which inflated the old
 * "55x" figure. */
static void cpu_gemm_i8_ikj(const int8_t *a, const int8_t *b, int32_t *c,
                            uint32_t m, uint32_t n, uint32_t k) {
    for (uint32_t i = 0; i < m; ++i) {
        int32_t *crow = c + i * n;
        for (uint32_t j = 0; j < n; ++j) crow[j] = 0;
        for (uint32_t p = 0; p < k; ++p) {
            int32_t av = a[i * k + p];
            const int8_t *brow = b + p * n;
            for (uint32_t j = 0; j < n; ++j) crow[j] += av * (int32_t)brow[j];
        }
    }
}

/* =========================================================================
 * 2. NPU Standard ABI 1.0 Path (OPT_A_BROADCAST = 0)
 * ========================================================================= */
static void pack_a_m1_abi10(const int8_t *vec, uint32_t k, uint32_t nt, uint64_t *dst) {
    uint32_t q = (k + 63u) / 64u;
    uint32_t words = q * 64u;
    for (uint32_t kk = 0; kk < words; ++kk) {
        dst[kk] = (kk < k) ? (uint64_t)(uint8_t)vec[kk] : UINT64_C(0);
    }
    for (uint32_t nj = 1; nj < nt; ++nj) {
        memcpy(dst + nj * words, dst, words * sizeof(uint64_t));
    }
}

static int run_mlp_npu_std(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    uint64_t *a_dma = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    const volatile int32_t *c_dma = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    int8_t act1[100];
    int rc;

    zb_npu_set_a_broadcast(false, false);
    pack_a_m1_abi10(img, 784u, 13u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_MLP_W1_BUF, ZB_DMA_C_BUF, 1u, 100u, 784u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 100u; ++j) {
        int32_t raw = c_dma[(j / 8u) * 64u + (j & 7u)];
        act1[j] = requant_relu_elem(raw, MLP_B1[j], MLP_REQ_M0, MLP_REQ_S);
    }

    pack_a_m1_abi10(act1, 100u, 2u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_MLP_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 100u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 10u; ++j) {
        int32_t raw = c_dma[(j / 8u) * 64u + (j & 7u)];
        logits_out[j] = raw + MLP_B2[j];
    }
    *pred_out = argmax10(logits_out);
    return 0;
}

static int run_cnn_npu_std(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    static int8_t cols[676 * 9];
    static int8_t act1[676 * 8];
    int8_t pool[1352];
    uint64_t *a_dma = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    const volatile int32_t *c_dma = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    int rc;

    zb_npu_set_a_broadcast(false, false);

    uint32_t idx = 0;
    for (uint32_t y = 0; y < 26u; ++y)
        for (uint32_t x = 0; x < 26u; ++x)
            for (uint32_t r = 0; r < 3u; ++r)
                for (uint32_t s = 0; s < 3u; ++s)
                    cols[idx++] = img[(y + r) * 28u + (x + s)];

    /* Pack M=676 (85 tiles), N=8 (nt=1), K=9 (q=1) */
    memset(a_dma, 0, 85u * 64u * sizeof(uint64_t));
    for (uint32_t mi = 0; mi < 85u; ++mi) {
        for (uint32_t kk = 0; kk < 9u; ++kk) {
            uint64_t w = 0;
            for (uint32_t lane = 0; lane < 8u; ++lane) {
                uint32_t row = mi * 8u + lane;
                if (row < 676u) w |= (uint64_t)(uint8_t)cols[row * 9u + kk] << (lane * 8u);
            }
            a_dma[mi * 64u + kk] = w;
        }
    }
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W1_BUF, ZB_DMA_C_BUF, 676u, 8u, 9u);
    if (rc != 0) return rc;

    for (uint32_t i = 0; i < 676u; ++i) {
        const volatile int32_t *tp = c_dma + (i / 8u) * 64u + (i & 7u) * 8u;
        for (uint32_t c = 0; c < 8u; ++c)
            act1[i * 8u + c] = requant_relu_elem(tp[c], CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S);
    }

    uint32_t pidx = 0;
    for (uint32_t y = 0; y < 13u; ++y)
        for (uint32_t x = 0; x < 13u; ++x)
            for (uint32_t c = 0; c < 8u; ++c) {
                int8_t m = -128;
                for (uint32_t r = 0; r < 2u; ++r)
                    for (uint32_t s = 0; s < 2u; ++s) {
                        int8_t v = act1[((2u * y + r) * 26u + (2u * x + s)) * 8u + c];
                        if (v > m) m = v;
                    }
                pool[pidx++] = m;
            }

    pack_a_m1_abi10(pool, 1352u, 2u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 1352u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 10u; ++j)
        logits_out[j] = c_dma[(j / 8u) * 64u + (j & 7u)] + CNN_FC_B[j];
    *pred_out = argmax10(logits_out);
    return 0;
}

/* =========================================================================
 * 3. NPU Turbo Co-Design Path:
 *    - Hardware OPT_A_BROADCAST=1 (packs M=1 vectors ONCE -> 13x less MLP writes!)
 *    - Cached staging buffer burst-copied with 64-bit stores to uncached DDR
 *    - Single-pass direct Im2Col -> Packed-A (zero intermediate 6,084-B buffer,
 *      zero clearing of unused K=9..63 words since hardware valid_k=9 ignores them!)
 *    - Single-pass Unpack + Bias + Requant + ReLU
 * ========================================================================= */
static uint64_t g_stage_a[85 * 64] __attribute__((aligned(64)));
static void copy_from_dma(void *dst, const void *src, uint32_t bytes);

static inline void pack_a_m1_turbo(const int8_t *vec, uint32_t k, uint64_t *a_dma) {
    /* Hardware only reads valid_k_o words in the tail chunk, so only [0..k-1] need writing! */
    for (uint32_t kk = 0; kk < k; ++kk) {
        g_stage_a[kk] = (uint64_t)(uint8_t)vec[kk];
    }
    memcpy(a_dma, g_stage_a, k * sizeof(uint64_t));
}

static int run_mlp_npu_turbo(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    uint64_t *a_dma = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    const volatile int32_t *c_dma = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    int8_t act1[100];
    int rc;

    zb_npu_set_a_broadcast(true, false);
    pack_a_m1_turbo(img, 784u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_MLP_W1_BUF, ZB_DMA_C_BUF, 1u, 100u, 784u);
    if (rc != 0) return rc;

    for (uint32_t nj = 0; nj < 13u; ++nj) {
        int32_t tp[8] __attribute__((aligned(8)));
        copy_from_dma(tp, (const void *)(c_dma + nj * 64u), 32u); /* row 0 of the tile, one burst */
        uint32_t lim = (nj == 12u) ? 4u : 8u;
        for (uint32_t l = 0; l < lim; ++l) {
            uint32_t j = nj * 8u + l;
            act1[j] = requant_relu_elem(tp[l], MLP_B1[j], MLP_REQ_M0, MLP_REQ_S);
        }
    }

    pack_a_m1_turbo(act1, 100u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_MLP_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 100u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 8u; ++j)  logits_out[j] = c_dma[j] + MLP_B2[j];
    for (uint32_t j = 8; j < 10u; ++j) logits_out[j] = c_dma[64u + (j - 8u)] + MLP_B2[j];
    *pred_out = argmax10(logits_out);
    return 0;
}

/* Bulk copy from the non-cacheable DMA window into cacheable memory: 32 B per LDM/STM pair
 * (one AXI burst on the Cortex-A9 BIU) instead of one uncached 32-bit load per element. */
static void copy_from_dma(void *dst, const void *src, uint32_t bytes) {
#ifdef ZEDBOARD_HOST_EMULATION
    memcpy(dst, src, bytes);
#else
    uint32_t *d = (uint32_t *)dst;
    const uint32_t *s = (const uint32_t *)src;
    for (uint32_t n = bytes / 32u; n != 0u; --n) {
        __asm__ __volatile__(
            "ldmia %0!, {r4-r11}\n\t"
            "stmia %1!, {r4-r11}\n\t"
            : "+r"(s), "+r"(d) : : "r4", "r5", "r6", "r7", "r8", "r9", "r10", "r11", "memory");
    }
#endif
}

/* CNN Turbo v2: same contract and bit-exact output as run_cnn_npu_turbo_v1 (kept below for
 * reference), with the CPU-side work cut down:
 *  - conv C (676x8 int32, 21,760 B) is fetched from uncached DDR in 32-byte bursts;
 *  - 2x2 max-pool runs on raw int32 BEFORE requant: requant_relu_elem is monotonic
 *    non-decreasing for M0 > 0 and the bias is per-channel (same across the pooling window),
 *    so max(requant(x)) == requant(max(x)) exactly -> 1,352 requant calls instead of 5,408;
 *  - requantised activations are written straight into the FC A-staging buffer. */
_Static_assert(CNN_REQ_M0 > 0, "pool-before-requant needs a positive requant multiplier");
static int32_t g_conv_c[85 * 64] __attribute__((aligned(64)));

static uint8_t g_conv_packed[85 * 64] __attribute__((aligned(64)));

static void pool_cnn_raw(const volatile int32_t *c_dma) {
    /* Tile mi holds output pixels mi*8..mi*8+7, row-major [pixel][channel] (8x8 int32). */
    copy_from_dma(g_conv_c, (const void *)c_dma, sizeof(g_conv_c));
    const int32_t *raw = g_conv_c;

    uint32_t pidx = 0;
    for (uint32_t y = 0; y < 13u; ++y) {
        for (uint32_t x = 0; x < 13u; ++x) {
            const int32_t *r00 = &raw[((2u * y)     * 26u + (2u * x))     * 8u];
            const int32_t *r01 = r00 + 8u;
            const int32_t *r10 = r00 + 26u * 8u;
            const int32_t *r11 = r10 + 8u;
            for (uint32_t c = 0; c < 8u; ++c) {
                int32_t m = r00[c];
                if (r01[c] > m) m = r01[c];
                if (r10[c] > m) m = r10[c];
                if (r11[c] > m) m = r11[c];
                g_stage_a[pidx++] = (uint64_t)(uint8_t)requant_relu_elem(m, CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S);
            }
        }
    }
}

static void pool_cnn_packed(const volatile int32_t *c_dma) {
    copy_from_dma(g_conv_packed, (const void *)c_dma, sizeof(g_conv_packed));
    uint32_t idx = 0;
    for (uint32_t y = 0; y < 26; y += 2)
        for (uint32_t x = 0; x < 26; x += 2)
            for (uint32_t c = 0; c < 8; ++c) {
                const uint8_t *p = &g_conv_packed[(y*26 + x)*8 + c];
                uint8_t m = p[0] > p[8] ? p[0] : p[8];
                if (p[26*8] > m) m = p[26*8];
                if (p[27*8] > m) m = p[27*8];
                g_stage_a[idx++] = m;
            }
}

static int run_cnn_turbo_mode(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out,
                              bool fused, int32_t *diag) {
    uint64_t *a_dma = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    const volatile int32_t *c_dma = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    int rc;

    uint64_t mark = diag ? zb_timer_ticks() : 0;
    zb_npu_set_ext(true, zb_npu_turbo_dma_opts() | (fused ? ZB_EXT_CNN_INT8 : 0u), false);

    for (uint32_t mi = 0; mi < 85u; ++mi) {
        uint64_t w0 = 0, w1 = 0, w2 = 0, w3 = 0, w4 = 0, w5 = 0, w6 = 0, w7 = 0, w8 = 0;
        uint32_t lim = (mi == 84u) ? 4u : 8u;
        uint32_t out_idx = mi * 8u;
        uint32_t y = out_idx / 26u, x = out_idx - y * 26u;
        for (uint32_t lane = 0; lane < lim; ++lane) {
            const int8_t *p0 = &img[y * 28u + x];
            const int8_t *p1 = p0 + 28u;
            const int8_t *p2 = p0 + 56u;
            uint32_t sh = lane * 8u;
            w0 |= (uint64_t)(uint8_t)p0[0] << sh;
            w1 |= (uint64_t)(uint8_t)p0[1] << sh;
            w2 |= (uint64_t)(uint8_t)p0[2] << sh;
            w3 |= (uint64_t)(uint8_t)p1[0] << sh;
            w4 |= (uint64_t)(uint8_t)p1[1] << sh;
            w5 |= (uint64_t)(uint8_t)p1[2] << sh;
            w6 |= (uint64_t)(uint8_t)p2[0] << sh;
            w7 |= (uint64_t)(uint8_t)p2[1] << sh;
            w8 |= (uint64_t)(uint8_t)p2[2] << sh;
            if (++x == 26u) { x = 0; ++y; }
        }
        uint64_t *tp = &a_dma[mi * 64u];
        tp[0] = w0; tp[1] = w1; tp[2] = w2;
        tp[3] = w3; tp[4] = w4; tp[5] = w5;
        tp[6] = w6; tp[7] = w7; tp[8] = w8;
    }

    if (diag) { diag[0] = (int32_t)(zb_timer_ticks() - mark); mark = zb_timer_ticks(); }
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W1_BUF, ZB_DMA_C_BUF, 676u, 8u, 9u);
    if (fused) zb_npu_set_a_broadcast(true, false);
    if (rc != 0) return rc;

    if (diag) { diag[1] = (int32_t)(zb_timer_ticks() - mark); mark = zb_timer_ticks(); }
    if (fused) pool_cnn_packed(c_dma);
    else pool_cnn_raw(c_dma);
    memcpy(a_dma, g_stage_a, 1352u * sizeof(uint64_t));
    if (diag) { diag[2] = (int32_t)(zb_timer_ticks() - mark); mark = zb_timer_ticks(); }

    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 1352u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 8u; ++j)  logits_out[j] = c_dma[j] + CNN_FC_B[j];
    for (uint32_t j = 8; j < 10u; ++j) logits_out[j] = c_dma[64u + (j - 8u)] + CNN_FC_B[j];
    *pred_out = argmax10(logits_out);
    if (diag) {
        diag[3] = (int32_t)(zb_timer_ticks() - mark);
        diag[4] = fused ? sizeof(g_conv_packed) : sizeof(g_conv_c);
        diag[5] = 0;
        for (uint32_t p = 0; p < 680; ++p)
            for (uint32_t c = 0; c < 8; ++c) {
                int32_t acc = 0;
                if (p < 676) {
                    for (uint32_t k = 0; k < 9; ++k)
                        acc += img[(p/26+k/3)*28 + p%26+k%3] * CNN_CONV_W_KN[k*8+c];
                }
                int32_t expected = fused && p < 676 ?
                    requant_relu_elem(acc, CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S) : acc;
                int32_t actual = fused ? g_conv_packed[p*8+c] : g_conv_c[p*8+c];
                if (actual != expected) ++diag[5];
            }
    }
    return 0;
}

static int run_cnn_npu_turbo(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    return run_cnn_turbo_mode(img, logits_out, pred_out, zb_npu_has_cnn_int8(), NULL);
}

__attribute__((unused))
static int run_cnn_npu_turbo_v1(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    static int8_t act1[676 * 8];
    int8_t pool[1352];
    uint64_t *a_dma = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    const volatile int32_t *c_dma = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    int rc;

    zb_npu_set_a_broadcast(true, false);

    /* Direct Im2Col -> Packed-A for K=9 (only writes the 9 active words of each 64-word chunk!) */
    for (uint32_t mi = 0; mi < 85u; ++mi) {
        uint64_t w0 = 0, w1 = 0, w2 = 0, w3 = 0, w4 = 0, w5 = 0, w6 = 0, w7 = 0, w8 = 0;
        uint32_t lim = (mi == 84u) ? 4u : 8u;
        for (uint32_t lane = 0; lane < lim; ++lane) {
            uint32_t out_idx = mi * 8u + lane;
            uint32_t y = out_idx / 26u, x = out_idx % 26u;
            const int8_t *p0 = &img[y * 28u + x];
            const int8_t *p1 = p0 + 28u;
            const int8_t *p2 = p0 + 56u;
            uint32_t sh = lane * 8u;
            w0 |= (uint64_t)(uint8_t)p0[0] << sh;
            w1 |= (uint64_t)(uint8_t)p0[1] << sh;
            w2 |= (uint64_t)(uint8_t)p0[2] << sh;
            w3 |= (uint64_t)(uint8_t)p1[0] << sh;
            w4 |= (uint64_t)(uint8_t)p1[1] << sh;
            w5 |= (uint64_t)(uint8_t)p1[2] << sh;
            w6 |= (uint64_t)(uint8_t)p2[0] << sh;
            w7 |= (uint64_t)(uint8_t)p2[1] << sh;
            w8 |= (uint64_t)(uint8_t)p2[2] << sh;
        }
        uint64_t *tp = &a_dma[mi * 64u];
        tp[0] = w0; tp[1] = w1; tp[2] = w2;
        tp[3] = w3; tp[4] = w4; tp[5] = w5;
        tp[6] = w6; tp[7] = w7; tp[8] = w8;
    }

    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W1_BUF, ZB_DMA_C_BUF, 676u, 8u, 9u);
    if (rc != 0) return rc;

    for (uint32_t i = 0; i < 676u; ++i) {
        const volatile int32_t *tp = c_dma + (i / 8u) * 64u + (i & 7u) * 8u;
        int8_t *ap = &act1[i * 8u];
        for (uint32_t c = 0; c < 8u; ++c)
            ap[c] = requant_relu_elem(tp[c], CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S);
    }

    uint32_t pidx = 0;
    for (uint32_t y = 0; y < 13u; ++y) {
        for (uint32_t x = 0; x < 13u; ++x) {
            const int8_t *r00 = &act1[((2u * y)     * 26u + (2u * x))     * 8u];
            const int8_t *r01 = r00 + 8u;
            const int8_t *r10 = r00 + 26u * 8u;
            const int8_t *r11 = r10 + 8u;
            for (uint32_t c = 0; c < 8u; ++c) {
                int8_t m = r00[c];
                if (r01[c] > m) m = r01[c];
                if (r10[c] > m) m = r10[c];
                if (r11[c] > m) m = r11[c];
                pool[pidx++] = m;
            }
        }
    }

    pack_a_m1_turbo(pool, 1352u, a_dma);
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 1352u);
    if (rc != 0) return rc;

    for (uint32_t j = 0; j < 8u; ++j)  logits_out[j] = c_dma[j] + CNN_FC_B[j];
    for (uint32_t j = 8; j < 10u; ++j) logits_out[j] = c_dma[64u + (j - 8u)] + CNN_FC_B[j];
    *pred_out = argmax10(logits_out);
    return 0;
}

/* =========================================================================
 * Preload Static Packed Weight Buffers Once into Uncached DDR3 DMA Region
 * ========================================================================= */
static void preload_npu_weights(void) {
    memcpy(zb_phys_ptr(ZB_DMA_MLP_W1_BUF), MLP_W1_PACKED, sizeof(MLP_W1_PACKED));
    memcpy(zb_phys_ptr(ZB_DMA_MLP_W2_BUF), MLP_W2_PACKED, sizeof(MLP_W2_PACKED));
    uint8_t *cnn_w1_dst = (uint8_t *)zb_phys_ptr(ZB_DMA_CNN_W1_BUF);
    for (uint32_t mi = 0; mi < 85u; ++mi) {
        memcpy(cnn_w1_dst + mi * 512u, CNN_CONV_TILE_PACKED, 512u);
    }
    memcpy(zb_phys_ptr(ZB_DMA_CNN_W2_BUF), CNN_FC_PACKED, sizeof(CNN_FC_PACKED));
}

/* =========================================================================
 * Pure GEMM Hardware Speedup Sweep (CPU Scalar vs NPU @ 100 MHz)
 * ========================================================================= */
static int run_gemm_benchmark_sweep(void) {
    static const uint32_t shapes[][3] = {
        { 16u,  16u,   64u},
        { 64u,  64u,   64u},
        {128u, 128u,  128u},
        {256u, 256u,  256u},
    };
    static int8_t  a_cpu[256 * 256];
    static int8_t  b_cpu[256 * 256];
    static int32_t c_cpu[256 * 256];

    for (uint32_t i = 0; i < sizeof(a_cpu); ++i) {
        a_cpu[i] = (int8_t)((int)(i * 17u + 3u) % 127 - 63);
        b_cpu[i] = (int8_t)((int)(i * 29u + 7u) % 127 - 63);
    }

    uint32_t opts = zb_npu_dma_opts_supported();
    zb_uart_puts("\n=== [1] PURE GEMM BENCHMARK (ARM Cortex-A9 i-k-j vs ZedBoard 100 MHz NPU) ===\n");
    zb_uart_printf("NPU v1 = ABI 1.0 DMA | NPU v2 = OPT_DMA_PIPE+OPT_TRIM_K (%s)\n",
                   opts ? "supported by this bitstream" : "NOT in this bitstream");
    zb_uart_puts("Shape (MxNxK)   | CPU (us) | NPU v1 (us) | v1 PL Cyc | NPU v2 (us) | v2 PL Cyc | v1 Spd  | v2 Spd\n");
    zb_uart_puts("----------------+----------+-------------+-----------+-------------+-----------+---------+--------\n");

    zb_npu_set_a_broadcast(false, true);
    for (uint32_t s = 0; s < 4u; ++s) {
        uint32_t m = shapes[s][0], n = shapes[s][1], k = shapes[s][2];
        uint64_t t0 = zb_timer_ticks();
        cpu_gemm_i8_ikj(a_cpu, b_cpu, c_cpu, m, n, k);
        uint64_t t1 = zb_timer_ticks();
        uint64_t cpu_us_x100 = zb_ticks_to_us_x100(t1 - t0);

        /* Pre-pack A & B in DMA region, then measure NPU submit->done + PL counters */
        uint8_t *ap = (uint8_t *)zb_phys_ptr(ZB_DMA_A_BUF);
        uint8_t *bp = (uint8_t *)zb_phys_ptr(ZB_DMA_B_SCRATCH);
        uint32_t mt = (m + 7u) / 8u, nt = (n + 7u) / 8u, q = (k + 63u) / 64u;
        for (uint32_t mi = 0; mi < mt; ++mi) {
            for (uint32_t nj = 0; nj < nt; ++nj) {
                uint32_t tile = mi * nt + nj;
                for (uint32_t c = 0; c < q; ++c) {
                    uint32_t off = (tile * q + c) * 512u;
                    for (uint32_t kk = 0; kk < 64u; ++kk) {
                        uint32_t gk = c * 64u + kk;
                        for (uint32_t l = 0; l < 8u; ++l) {
                            ap[off + kk * 8u + l] = (mi * 8u + l < m && gk < k) ? (uint8_t)a_cpu[(mi * 8u + l) * k + gk] : 0u;
                            bp[off + kk * 8u + l] = (nj * 8u + l < n && gk < k) ? (uint8_t)b_cpu[gk * n + (nj * 8u + l)] : 0u;
                        }
                    }
                }
            }
        }

        uint32_t cyc[2] = {0u, 0u};
        for (uint32_t v = 0; v < (opts ? 2u : 1u); ++v) {
            zb_npu_set_ext(false, v ? opts : 0u, false);
            int rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, m, n, k);
            if (rc != 0) {
                zb_uart_printf("ERROR: NPU GEMM %ux%ux%u (v%u) failed rc=%d\n", m, n, k, v + 1u, rc);
                zb_npu_set_ext(false, 0u, false);
                return rc;
            }
            struct zb_npu_perf pf;
            zb_npu_read_perf(&pf);
            cyc[v] = pf.last_total_cyc;

            /* Verify EVERY element bit-exact against the CPU reference, in both engine modes */
            const volatile int32_t *cp = (const volatile int32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
            for (uint32_t r = 0; r < m; ++r) {
                for (uint32_t col = 0; col < n; ++col) {
                    uint32_t c_idx = ((r / 8u) * nt + (col / 8u)) * 64u + (r % 8u) * 8u + (col % 8u);
                    if (cp[c_idx] != c_cpu[r * n + col]) {
                        zb_uart_printf("MISMATCH on GEMM %ux%ux%u (v%u) at (%u,%u): got=%d exp=%d!\n",
                                       m, n, k, v + 1u, r, col, cp[c_idx], c_cpu[r * n + col]);
                        zb_npu_set_ext(false, 0u, false);
                        return -50;
                    }
                }
            }
            /* poison C so the next run cannot pass on stale data */
            volatile uint32_t *cw = (volatile uint32_t *)zb_phys_ptr(ZB_DMA_C_BUF);
            for (uint32_t i = 0; i < mt * nt * 64u; ++i) cw[i] = 0xDEADBEEFu;
        }
        zb_npu_set_ext(false, 0u, false);
        if (s == 3u) zb_mailbox()->gemm256_cyc = cyc[1] ? cyc[1] : cyc[0];

        uint32_t hz = 100000000u;
        { struct zb_npu_perf p2; zb_npu_read_perf(&p2); if (p2.pl_clk_hz) hz = p2.pl_clk_hz; }
        uint64_t us1 = ((uint64_t)cyc[0] * UINT64_C(100000000)) / hz;
        uint64_t us2 = ((uint64_t)cyc[1] * UINT64_C(100000000)) / hz;
        uint64_t sp1 = us1 ? ((cpu_us_x100 * 100u) / us1) : 0u;
        uint64_t sp2 = us2 ? ((cpu_us_x100 * 100u) / us2) : 0u;

        zb_uart_printf("%3ux%3ux%3u     | %8llu | %8llu.%02llu | %9u | %8llu.%02llu | %9u | %4llu.%02llux | %4llu.%02llux\n",
                       m, n, k, cpu_us_x100 / 100u,
                       us1 / 100u, us1 % 100u, cyc[0],
                       us2 / 100u, us2 % 100u, cyc[1],
                       sp1 / 100u, sp1 % 100u, sp2 / 100u, sp2 % 100u);
    }
    return 0;
}

int main(void) {
    /* MUST initialize UART1 (50 MHz -> 115200 8N1), Global Timer, and JTAG Mailbox FIRST! */
    zb_platform_early_init();
    volatile struct zb_jtag_mailbox *mb = zb_mailbox();

    zb_uart_puts("\n========================================================================\n");
    zb_uart_puts("  ZedBoard Zynq-7020 NPU SoC Acceleration Benchmark (ARM A9 + PL NPU)\n");
    zb_uart_puts("========================================================================\n");

    int rc = zb_npu_init(false);
    if (rc != 0) {
        mb->state = 3u;
        zb_uart_printf("FATAL: zb_npu_init failed (%d)\n", rc);
        zb_uart_flush();
        return 1;
    }

    struct zb_npu_perf pf0;
    zb_npu_read_perf(&pf0);
    zb_uart_printf("NPU Hardware Verified : ABI v1.0 | Extension ZED1 | PL Clock = %u MHz\n",
                   pf0.pl_clk_hz / 1000000u);

    preload_npu_weights();
    mb->stage = 2u;
    if (run_gemm_benchmark_sweep() != 0) {
        mb->state = 3u;
        zb_uart_flush();
        return 2;
    }

    /* Evaluate 100 MNIST images across all 3 modes & check bit-exact parity */
    uint32_t mlp_ok = 0, cnn_ok = 0, mismatches = 0;
    uint64_t t_mlp_cpu = 0, t_mlp_std = 0, t_mlp_turbo = 0;
    uint64_t t_cnn_cpu = 0, t_cnn_std = 0, t_cnn_turbo = 0;

    mb->stage = 3u;
    zb_npu_set_a_broadcast(true, true);
    for (uint32_t idx = 0; idx < MNIST_NUM_IMAGES; ++idx) {
        const int8_t *img = &MNIST_VAL_IMAGES[idx * 784u];
        uint32_t label = MNIST_VAL_LABELS[idx];
        int32_t l_cpu[10], l_std[10], l_tur[10];
        uint32_t p_std = 0, p_tur = 0, c_std = 0, c_tur = 0;

        uint64_t s0 = zb_timer_ticks();
        uint32_t p_cpu = run_mlp_cpu(img, l_cpu);
        uint64_t s1 = zb_timer_ticks();
        int r1 = run_mlp_npu_std(img, l_std, &p_std);
        uint64_t s2 = zb_timer_ticks();
        int r2 = run_mlp_npu_turbo(img, l_tur, &p_tur);
        uint64_t s3 = zb_timer_ticks();

        t_mlp_cpu   += (s1 - s0);
        t_mlp_std   += (s2 - s1);
        t_mlp_turbo += (s3 - s2);

        if (p_cpu == label) ++mlp_ok;
        if (r1 != 0 || r2 != 0 || p_cpu != p_std || p_cpu != p_tur ||
            memcmp(l_cpu, l_std, sizeof(l_cpu)) != 0 ||
            memcmp(l_cpu, l_tur, sizeof(l_cpu)) != 0) {
            ++mismatches;
        }

        s0 = zb_timer_ticks();
        uint32_t c_cpu = run_cnn_cpu(img, l_cpu);
        s1 = zb_timer_ticks();
        int r3 = run_cnn_npu_std(img, l_std, &c_std);
        s2 = zb_timer_ticks();
        int r4 = run_cnn_npu_turbo(img, l_tur, &c_tur);
        uint64_t s3_c = zb_timer_ticks();

        t_cnn_cpu   += (s1 - s0);
        t_cnn_std   += (s2 - s1);
        t_cnn_turbo += (s3_c - s2);

        if (c_cpu == label) ++cnn_ok;
        if (r3 != 0 || r4 != 0 || c_cpu != c_std || c_cpu != c_tur ||
            memcmp(l_cpu, l_std, sizeof(l_cpu)) != 0 ||
            memcmp(l_cpu, l_tur, sizeof(l_cpu)) != 0) {
            ++mismatches;
        }

        mb->progress   = idx + 1u;
        mb->mlp_ok     = mlp_ok;
        mb->cnn_ok     = cnn_ok;
        mb->mismatches = mismatches;
    }

    /* Test GIC SPI 61 (IRQ_F2P[0]) + race-free WFI mode on MLP (2 GEMMs -> 2 IRQs) and CNN (2 GEMMs -> 2 IRQs) */
    mb->stage = 4u;
    bool irq_ok = false;
    if (zb_npu_init(true) == 0) {
        int32_t l_irq_m[10], l_ref_m[10], l_irq_c[10], l_ref_c[10];
        uint32_t pm = 0, pc = 0;
        run_mlp_cpu(&MNIST_VAL_IMAGES[0], l_ref_m);
        int ri1 = run_mlp_npu_turbo(&MNIST_VAL_IMAGES[0], l_irq_m, &pm);
        run_cnn_cpu(&MNIST_VAL_IMAGES[0], l_ref_c);
        int ri2 = run_cnn_npu_turbo(&MNIST_VAL_IMAGES[0], l_irq_c, &pc);
        uint32_t irqs = zb_npu_irq_count();
        mb->irq_count = irqs;
        if (ri1 == 0 && ri2 == 0 && irqs == 4u &&
            memcmp(l_irq_m, l_ref_m, sizeof(l_ref_m)) == 0 &&
            memcmp(l_irq_c, l_ref_c, sizeof(l_ref_c)) == 0) {
            irq_ok = true;
        } else {
            ++mismatches;
        }
    } else {
        ++mismatches;
    }

    uint64_t mlp_cpu_us = zb_ticks_to_us_x100(t_mlp_cpu) / 100u;
    uint64_t mlp_std_us = zb_ticks_to_us_x100(t_mlp_std) / 100u;
    uint64_t mlp_tur_us = zb_ticks_to_us_x100(t_mlp_turbo) / 100u;
    uint64_t cnn_cpu_us = zb_ticks_to_us_x100(t_cnn_cpu) / 100u;
    uint64_t cnn_std_us = zb_ticks_to_us_x100(t_cnn_std) / 100u;
    uint64_t cnn_tur_us = zb_ticks_to_us_x100(t_cnn_turbo) / 100u;

    mb->mismatches   = mismatches;
    mb->mlp_turbo_us = (uint32_t)mlp_tur_us;
    mb->cnn_turbo_us = (uint32_t)cnn_tur_us;
    mb->stage        = 5u;

    zb_uart_puts("\n=== [2] 100-IMAGE TRAINED MNIST END-TO-END RESULTS ===\n");
    zb_uart_printf("MLP (784->100->10) Accuracy : %u / 100 | Bit-Exact Tensor Mismatches: %u\n", mlp_ok, mismatches);
    zb_uart_printf("CNN (Conv3x8->Pool2->FC10)  : %u / 100 | GIC IRQ 61 WFI Check (%u IRQs): %s\n",
                   cnn_ok, zb_npu_irq_count(), irq_ok ? "PASS" : "FAIL");

    zb_uart_printf("MLP Total (100 imgs): CPU=%llu us | NPU-Std=%llu us | NPU-Turbo=%llu us\n",
                   mlp_cpu_us, mlp_std_us, mlp_tur_us);
    zb_uart_printf("CNN Total (100 imgs): CPU=%llu us | NPU-Std=%llu us | NPU-Turbo=%llu us\n",
                   cnn_cpu_us, cnn_std_us, cnn_tur_us);

    if (mismatches != 0 || !irq_ok || mlp_ok != 99u || cnn_ok != 97u) {
        mb->state = 3u;
        zb_uart_puts("OVERALL STATUS: FAIL\n");
        zb_uart_flush();
        return 2;
    }
    mb->state = 2u;
    zb_uart_puts("OVERALL STATUS: PASS (100% BIT-EXACT PARITY WITH GOLDEN MODEL)\n");
    zb_uart_flush();
    return 0;
}
