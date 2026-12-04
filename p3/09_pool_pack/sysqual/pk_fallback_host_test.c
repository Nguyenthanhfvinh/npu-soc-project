/* Host emulation test for Phase C pool/pack (PK):
 *   1. Capability probe, PK absent refusal (-95) and automatic ARM fallback (PK-I-01, PK-S-01).
 *   2. Every PK-T-04 / PK-V-01 rejection reason (1..5) in the host-emulated driver.
 *   3. Software fallback (pk_en=0 VGU + ARM unpack/pool) for unsupported pooled shapes
 *      (Wout=6 < 8, odd 10x9, N=10 non-multiple-of-8) matching independent CPU reference.
 *   4. Legal PK shapes: CIFAR-like 16x16x16 RELU, NONE activation with negative values (-128..-1,
 *      signed max check PK-O-02), and straddling M-tail 26x26x8 (M=676, PK-B-03).
 *
 * NOTE: Compiled with -DZEDBOARD_HOST_EMULATION; the host emulates the NPU in software. */
#include "zedboard_npu_driver.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned groups8(unsigned n) { return (n + 7u) / 8u; }
static unsigned padded_k(unsigned k) { return (k + 63u) & ~63u; }

/* Pack an M x K matrix A and K x N identity-like matrix B into ABI 1.0 tile layout. */
static void pack_ab_abi10(const int8_t *a_mat, const int8_t *b_mat,
                          unsigned m, unsigned n, unsigned k) {
    unsigned mt = groups8(m), nt = groups8(n), kp = padded_k(k);
    uint8_t *a_dst = (uint8_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    uint8_t *b_dst = (uint8_t *)zb_phys_ptr(ZB_DMA_B_SCRATCH);
    size_t a_bytes = (size_t)mt * nt * kp * 8u;
    size_t b_bytes = (size_t)mt * nt * kp * 8u;
    memset(a_dst, 0, a_bytes);
    memset(b_dst, 0, b_bytes);

    for (unsigned mi = 0; mi < mt; ++mi) {
        for (unsigned ni = 0; ni < nt; ++ni) {
            size_t tile_off = ((size_t)mi * nt + ni) * kp * 8u;
            for (unsigned kk = 0; kk < k; ++kk) {
                for (unsigned r = 0; r < 8u; ++r) {
                    unsigned gr = mi * 8u + r;
                    if (gr < m) a_dst[tile_off + kk * 8u + r] = (uint8_t)a_mat[gr * k + kk];
                }
                for (unsigned c = 0; c < 8u; ++c) {
                    unsigned gc = ni * 8u + c;
                    if (gc < n) b_dst[tile_off + kk * 8u + c] = (uint8_t)b_mat[kk * n + gc];
                }
            }
        }
    }
}

static int8_t ref_requant(int32_t acc, int32_t bias, uint32_t m0, uint8_t shift, int relu) {
    int64_t biased = (int64_t)acc + (int64_t)bias;
    int64_t prod   = biased * (int64_t)m0;
    uint64_t mag   = (prod < 0) ? (uint64_t)(-prod) : (uint64_t)prod;
    uint64_t half  = UINT64_C(1) << (shift - 1u);
    uint64_t rmag  = (mag + half) >> shift;
    int64_t r      = (prod < 0) ? -(int64_t)rmag : (int64_t)rmag;
    int lo = relu ? 0 : -128;
    if (r < lo) return (int8_t)lo;
    if (r > 127) return 127;
    return (int8_t)r;
}

static void unpack_vgu_c8(const uint8_t *c_buf, unsigned m, unsigned n, int8_t *out) {
    unsigned mt = groups8(m), nt = groups8(n);
    for (unsigned mi = 0; mi < mt; ++mi) {
        for (unsigned ni = 0; ni < nt; ++ni) {
            const uint8_t *tile = c_buf + ((size_t)mi * nt + ni) * 64u;
            for (unsigned r = 0; r < 8u && mi * 8u + r < m; ++r) {
                for (unsigned c = 0; c < 8u && ni * 8u + c < n; ++c) {
                    out[(mi * 8u + r) * n + (ni * 8u + c)] = (int8_t)tile[r * 8u + c];
                }
            }
        }
    }
}

static void arm_maxpool2x2(const int8_t *x, unsigned hout, unsigned wout, unsigned n, int8_t *out) {
    unsigned hp = hout / 2u, wp = wout / 2u;
    for (unsigned py = 0; py < hp; ++py) {
        for (unsigned px = 0; px < wp; ++px) {
            for (unsigned c = 0; c < n; ++c) {
                int8_t v = -128;
                for (unsigned dy = 0; dy < 2u; ++dy) {
                    for (unsigned dx = 0; dx < 2u; ++dx) {
                        int8_t s = x[((2u * py + dy) * wout + (2u * px + dx)) * n + c];
                        if (s > v) v = s;
                    }
                }
                out[(py * wp + px) * n + c] = v;
            }
        }
    }
}

/* PK-T-03 eligibility check (mirrors baseline.c use_pk for rectangular Hout x Wout). */
static int pk_shape_supported(unsigned hout, unsigned wout, unsigned n, int vgu_en, int cnn_int8, unsigned op) {
    unsigned m = hout * wout;
    return zb_npu_has_pk() && vgu_en && !cnn_int8 && op == 0u &&
           !(hout & 1u) && !(wout & 1u) && hout >= 2u && wout >= 8u && wout <= 128u &&
           m <= 1024u && n >= 8u && n <= 32u && !(n & 7u);
}

static int run_pooled_check(const char *tag, unsigned hout, unsigned wout, unsigned n,
                            int relu, int expect_hw_pk, int signed_neg_pattern) {
    unsigned m = hout * wout;
    unsigned k = n;
    int8_t *a_mat = (int8_t *)calloc((size_t)m * k, 1);
    int8_t *b_mat = (int8_t *)calloc((size_t)k * n, 1);
    int8_t *ref_y = (int8_t *)calloc((size_t)m * n, 1);
    int8_t *ref_p = (int8_t *)calloc((size_t)(hout / 2u) * (wout / 2u) * n, 1);
    int8_t *got_p = (int8_t *)calloc((size_t)(hout / 2u) * (wout / 2u) * n, 1);
    int32_t bias[32];
    uint32_t m0[32];
    uint8_t shift[32];
    if (!a_mat || !b_mat || !ref_y || !ref_p || !got_p) return -1;

    /* Identity B (1 on diagonal) with M0=2^30, S=30? No, S in [31,62]: use B diag=2, M0=2^30, S=31 -> scale=1.0! */
    for (unsigned c = 0; c < n; ++c) {
        b_mat[c * n + c] = 2;
        bias[c] = signed_neg_pattern ? -40 : ((int32_t)(c % 5u) - 2);
        m0[c] = ZB_VGU_M0_MIN; /* 2^30 */
        shift[c] = 31u;        /* (2*a + bias)*2^30 / 2^31 = a + bias/2 */
    }
    for (unsigned r = 0; r < m; ++r) {
        for (unsigned c = 0; c < k; ++c) {
            int val;
            if (signed_neg_pattern) {
                /* Mix negative values (-128..-1) and occasional positives so unsigned compare would fail. */
                val = -90 + (int)((r * 17u + c * 13u) % 95u);
                if ((r % 7u) == 0u && (c % 3u) == 0u) val = -128;
            } else {
                val = (int)((r * 11u + c * 7u) % 120u) - 30;
            }
            a_mat[r * k + c] = (int8_t)val;
        }
    }

    for (unsigned r = 0; r < m; ++r) {
        for (unsigned c = 0; c < n; ++c) {
            int32_t acc = (int32_t)a_mat[r * k + c] * 2;
            ref_y[r * n + c] = ref_requant(acc, bias[c], m0[c], shift[c], relu);
        }
    }
    arm_maxpool2x2(ref_y, hout, wout, n, ref_p);

    pack_ab_abi10(a_mat, b_mat, m, n, k);
    if (zb_npu_load_vgu_params(bias, m0, shift, n) != 0) return -2;

    int use_hw = pk_shape_supported(hout, wout, n, 1, 0, 0u);
    if (use_hw != expect_hw_pk) {
        fprintf(stderr, "FAIL %s: use_hw=%d expected %d\n", tag, use_hw, expect_hw_pk);
        return -3;
    }

    uint32_t opts = ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE | ZB_EXT_VGU_EN |
                    (relu ? ZB_EXT_VGU_RELU : 0u) | (use_hw ? ZB_EXT_PK_EN : 0u);
    if (use_hw) {
        if (zb_npu_set_pk_geom(wout, hout, ZB_PK_OP_MAX2X2) != 0) return -4;
    }
    uint32_t rb = zb_npu_set_ext(false, opts, false);
    if (rb != opts) {
        fprintf(stderr, "FAIL %s: EXT_CTRL readback 0x%x != 0x%x\n", tag, rb, opts);
        return -5;
    }

    size_t span = use_hw ? ((size_t)m * n / 4u) : ((size_t)groups8(m) * groups8(n) * 64u);
    uint8_t *c_buf = (uint8_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    memset(c_buf, 0x5Au, span);
    memset(c_buf + span, 0xA5u, 4096u);

    int rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, m, n, k);
    if (rc != 0) {
        fprintf(stderr, "FAIL %s: zb_npu_run_gemm rc=%d\n", tag, rc);
        return -6;
    }
    for (size_t i = 0; i < 4096u; ++i) {
        if (c_buf[span + i] != 0xA5u) {
            fprintf(stderr, "FAIL %s: C guard clobbered at +%zu\n", tag, i);
            return -7;
        }
    }

    size_t pool_bytes = (size_t)(hout / 2u) * (wout / 2u) * n;
    if (use_hw) {
        memcpy(got_p, c_buf, pool_bytes);
    } else {
        int8_t *unpacked = (int8_t *)calloc((size_t)m * n, 1);
        unpack_vgu_c8(c_buf, m, n, unpacked);
        arm_maxpool2x2(unpacked, hout, wout, n, got_p);
        free(unpacked);
    }

    if (memcmp(got_p, ref_p, pool_bytes) != 0) {
        fprintf(stderr, "FAIL %s: pooled output mismatch (use_hw=%d)\n", tag, use_hw);
        return -8;
    }

    printf("PASS %s: %ux%ux%u relu=%d path=%s bytes=%zu\n",
           tag, hout, wout, n, relu, use_hw ? "PK_HW_EMU" : "ARM_FALLBACK", pool_bytes);

    free(a_mat); free(b_mat); free(ref_y); free(ref_p); free(got_p);
    return 0;
}

static int expect_pk_reject(const char *tag, uint32_t ext_opts, uint32_t wout, uint32_t hout,
                            uint32_t op, uint32_t m, uint32_t n, uint32_t k, uint32_t exp_sts) {
    int32_t bias[32] = {0};
    uint32_t m0[32];
    uint8_t shift[32];
    for (unsigned c = 0; c < 32u; ++c) { m0[c] = ZB_VGU_M0_MIN; shift[c] = 31u; }
    (void)zb_npu_load_vgu_params(bias, m0, shift, (n > 32u) ? 32u : n);
    if (zb_npu_set_pk_geom(wout, hout, op) != 0) return -1;
    (void)zb_npu_set_ext(false, ext_opts | ZB_EXT_PK_EN, false);
    int rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_B_SCRATCH, ZB_DMA_C_BUF, m, n, k);
    uint32_t sts = 0xFFu;
    if (zb_npu_read_pk_status(&sts) != 0) return -2;
    if (rc == 0 || sts != exp_sts) {
        fprintf(stderr, "FAIL reject %s: rc=%d sts=%u exp_sts=%u\n", tag, rc, sts, exp_sts);
        return -3;
    }
    printf("PASS reject %s: rc=%d PK_STS=%u\n", tag, rc, sts);
    return 0;
}

int main(void) {
    zb_platform_early_init();
    if (zb_npu_init(false) != 0) { fprintf(stderr, "zb_npu_init failed\n"); return 1; }
    if (!zb_npu_has_pk() || zb_npu_pk_cap() != ZB_PK_CAP_V1) {
        fprintf(stderr, "PK capability missing: has=%d cap=0x%08x\n", zb_npu_has_pk(), zb_npu_pk_cap());
        return 2;
    }

    /* 1. Legal PK hardware emulation shapes (including signed NONE and straddling M-tail). */
    if (run_pooled_check("legal_16x16x16_relu", 16, 16, 16, 1, 1, 0) != 0) return 10;
    if (run_pooled_check("legal_16x16x8_none_signed", 16, 16, 8, 0, 1, 1) != 0) return 11;
    if (run_pooled_check("legal_26x26x8_straddle", 26, 26, 8, 1, 1, 0) != 0) return 12;

    /* 2. All PK-T-04 / PK-V-01 rejection reasons (1..5). */
    if (expect_pk_reject("raw_vgu_off", 0u, 16, 16, 0, 256, 16, 16, ZB_PK_STS_MODE) != 0) return 20;
    if (expect_pk_reject("cnn_int8_mode", ZB_EXT_CNN_INT8, 26, 26, 0, 676, 8, 9, ZB_PK_STS_MODE) != 0) return 21;
    if (expect_pk_reject("reserved_op1", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 16, 16, 1, 256, 16, 16, ZB_PK_STS_OP) != 0) return 22;
    if (expect_pk_reject("wout_lt8", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 6, 6, 0, 36, 16, 16, ZB_PK_STS_GEOM) != 0) return 23;
    if (expect_pk_reject("wout_gt128", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 130, 2, 0, 260, 8, 8, ZB_PK_STS_GEOM) != 0) return 24;
    if (expect_pk_reject("odd_hout", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 10, 9, 0, 90, 8, 8, ZB_PK_STS_GEOM) != 0) return 25;
    if (expect_pk_reject("odd_wout", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 9, 10, 0, 90, 8, 8, ZB_PK_STS_GEOM) != 0) return 26;
    if (expect_pk_reject("m_mismatch", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 16, 16, 0, 128, 16, 16, ZB_PK_STS_M_MISMATCH) != 0) return 27;
    if (expect_pk_reject("n_not_mult8", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 8, 8, 0, 64, 10, 10, ZB_PK_STS_CHANNELS) != 0) return 28;
    if (expect_pk_reject("n_gt32", ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU, 8, 8, 0, 64, 40, 8, ZB_PK_STS_CHANNELS) != 0) return 29;

    /* 3. Unsupported pooled shapes lowered cleanly to pk_en=0 VGU + ARM pool fallback. */
    if (run_pooled_check("fallback_wout6", 6, 6, 16, 1, 0, 0) != 0) return 30;
    if (run_pooled_check("fallback_odd_10x9", 9, 10, 8, 1, 0, 0) != 0) return 31;
    if (run_pooled_check("fallback_n10", 8, 8, 10, 1, 0, 0) != 0) return 32;

    /* 4. PK absent: API returns -95, EXT_CTRL drops bit 8, automatic fallback succeeds. */
    zb_host_set_pk_present(false);
    uint32_t tmp = 0;
    if (zb_npu_has_pk() || zb_npu_pk_cap() != 0u ||
        zb_npu_set_pk_geom(16, 16, 0) != -95 ||
        zb_npu_read_pk_geom(&tmp) != -95 ||
        zb_npu_read_pk_status(&tmp) != -95) {
        fprintf(stderr, "FAIL PK absent API behavior\n");
        return 40;
    }
    uint32_t rb = zb_npu_set_ext(false, ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU | ZB_EXT_PK_EN, false);
    if (rb != (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU)) {
        fprintf(stderr, "FAIL PK absent EXT_CTRL did not drop bit 8: 0x%x\n", rb);
        return 41;
    }
    if (run_pooled_check("fallback_pk_absent", 16, 16, 16, 1, 0, 0) != 0) return 42;

    printf("PASS pk_fallback_host_test: 17 checks, 0 failures (host emulation of NPU)\n");
    return 0;
}
