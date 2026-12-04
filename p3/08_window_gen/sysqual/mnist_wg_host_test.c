/* Host emulation regression for 100 built-in MNIST images across raw/fused x WG off/on.
 * Exercises the shipping zedboard_npu_driver.c ABI on the legal 28x28x1 VALID conv1 shape
 * (M=676, N=8, K=9, pad=0) and FC (1x10x1352, WG off), checking bit-exact logits, argmax,
 * C guard bands, and padded rows (676..679 == 0) against the scalar CPU reference. */
#include "zedboard_npu_driver.h"
#include "mnist_trained_data.h"
#include <stdio.h>
#include <string.h>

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
    for (uint32_t j = 1; j < 10u; ++j)
        if (logits[j] > logits[best]) best = j;
    return best;
}

static void run_cnn_cpu(const int8_t img[784], int32_t logits_out[10], uint32_t *pred_out) {
    int8_t cols[676 * 9];
    int8_t act1[676 * 8];
    int8_t pool[13 * 13 * 8];
    uint32_t idx = 0;
    for (uint32_t y = 0; y < 26u; ++y)
        for (uint32_t x = 0; x < 26u; ++x)
            for (uint32_t r = 0; r < 3u; ++r)
                for (uint32_t s = 0; s < 3u; ++s)
                    cols[idx++] = img[(y + r) * 28u + (x + s)];

    for (uint32_t i = 0; i < 676u; ++i) {
        for (uint32_t c = 0; c < 8u; ++c) {
            int32_t acc = 0;
            for (uint32_t p = 0; p < 9u; ++p)
                acc += (int32_t)cols[i * 9u + p] * (int32_t)CNN_CONV_W_KN[p * 8u + c];
            act1[i * 8u + c] = requant_relu_elem(acc, CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S);
        }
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

    for (uint32_t j = 0; j < 10u; ++j) {
        int32_t acc = 0;
        for (uint32_t p = 0; p < 1352u; ++p)
            acc += (int32_t)pool[p] * (int32_t)CNN_FC_W[p * 10u + j];
        logits_out[j] = acc + CNN_FC_B[j];
    }
    *pred_out = argmax10(logits_out);
}

static int run_cnn_mode(const int8_t img[784], bool fused, bool wg_on, uint32_t dma_opts,
                        int32_t logits_out[10], uint32_t *pred_out) {
    uint8_t *a_bytes = (uint8_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    uint64_t *a_dma  = (uint64_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    uint8_t *c_bytes = (uint8_t *)zb_phys_ptr(ZB_DMA_C_BUF);
    const uint32_t span = fused ? (85u * 64u) : (85u * 256u);
    const uint32_t guard = 256u;

    uint32_t conv_opts = dma_opts | (fused ? ZB_EXT_CNN_INT8 : 0u) | (wg_on ? ZB_EXT_WG_EN : 0u);
    if (wg_on) {
        int grc = zb_npu_set_wg_geom(28u, 28u, 1u, 0u); /* 28x28x1 VALID -> 26x26 */
        if (grc != 0) return grc;
    }
    uint32_t got_ext = zb_npu_set_ext(true, conv_opts, false);
    if (got_ext != (1u | conv_opts)) return -30;

    if (wg_on) {
        memcpy(a_bytes, img, 784u);
        zb_npu_write_barrier();
    } else {
        for (uint32_t mi = 0; mi < 85u; ++mi) {
            uint64_t w[9] = {0};
            uint32_t lim = (mi == 84u) ? 4u : 8u;
            uint32_t out_idx = mi * 8u;
            uint32_t y = out_idx / 26u, x = out_idx - y * 26u;
            for (uint32_t lane = 0; lane < lim; ++lane) {
                const int8_t *p0 = &img[y * 28u + x];
                uint32_t sh = lane * 8u;
                w[0] |= (uint64_t)(uint8_t)p0[0]  << sh;
                w[1] |= (uint64_t)(uint8_t)p0[1]  << sh;
                w[2] |= (uint64_t)(uint8_t)p0[2]  << sh;
                w[3] |= (uint64_t)(uint8_t)p0[28] << sh;
                w[4] |= (uint64_t)(uint8_t)p0[29] << sh;
                w[5] |= (uint64_t)(uint8_t)p0[30] << sh;
                w[6] |= (uint64_t)(uint8_t)p0[56] << sh;
                w[7] |= (uint64_t)(uint8_t)p0[57] << sh;
                w[8] |= (uint64_t)(uint8_t)p0[58] << sh;
                if (++x == 26u) { x = 0; ++y; }
            }
            uint64_t *tp = &a_dma[mi * 64u];
            for (uint32_t k = 0; k < 9u; ++k) tp[k] = w[k];
        }
    }

    memset(c_bytes, 0x5Au, span);
    memset(c_bytes + span, 0xA5u, guard);
    int rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W1_BUF, ZB_DMA_C_BUF, 676u, 8u, 9u);
    if (rc != 0) return rc;
    for (uint32_t i = 0; i < guard; ++i)
        if (c_bytes[span + i] != 0xA5u) return -31;

    uint64_t fc_a[1352];
    if (fused) {
        const uint8_t *p = c_bytes;
        for (uint32_t r = 676u; r < 680u; ++r)
            for (uint32_t c = 0; c < 8u; ++c)
                if (p[r * 8u + c] != 0u) return -32;
        uint32_t idx = 0;
        for (uint32_t y = 0; y < 26u; y += 2u)
            for (uint32_t x = 0; x < 26u; x += 2u)
                for (uint32_t c = 0; c < 8u; ++c) {
                    const uint8_t *q = &p[(y * 26u + x) * 8u + c];
                    uint8_t m = q[0] > q[8] ? q[0] : q[8];
                    if (q[26u * 8u] > m) m = q[26u * 8u];
                    if (q[27u * 8u] > m) m = q[27u * 8u];
                    fc_a[idx++] = m;
                }
    } else {
        const int32_t *raw = (const int32_t *)c_bytes;
        for (uint32_t r = 676u; r < 680u; ++r)
            for (uint32_t c = 0; c < 8u; ++c)
                if (raw[r * 8u + c] != 0) return -32;
        uint32_t idx = 0;
        for (uint32_t y = 0; y < 13u; ++y)
            for (uint32_t x = 0; x < 13u; ++x)
                for (uint32_t c = 0; c < 8u; ++c) {
                    int32_t v00 = raw[((2u * y) * 26u + (2u * x)) * 8u + c];
                    int32_t v01 = raw[((2u * y) * 26u + (2u * x + 1u)) * 8u + c];
                    int32_t v10 = raw[((2u * y + 1u) * 26u + (2u * x)) * 8u + c];
                    int32_t v11 = raw[((2u * y + 1u) * 26u + (2u * x + 1u)) * 8u + c];
                    int32_t m = v00;
                    if (v01 > m) m = v01;
                    if (v10 > m) m = v10;
                    if (v11 > m) m = v11;
                    fc_a[idx++] = (uint64_t)(uint8_t)requant_relu_elem(m, CNN_CONV_B[c], CNN_REQ_M0, CNN_REQ_S);
                }
    }

    /* FC layer: WG off, raw INT32, A-broadcast on. */
    got_ext = zb_npu_set_ext(true, dma_opts, false);
    if (got_ext != (1u | dma_opts)) return -33;
    memcpy(a_dma, fc_a, 1352u * sizeof(uint64_t));
    rc = zb_npu_run_gemm(ZB_DMA_A_BUF, ZB_DMA_CNN_W2_BUF, ZB_DMA_C_BUF, 1u, 10u, 1352u);
    if (rc != 0) return rc;

    const int32_t *fc_c = (const int32_t *)c_bytes;
    for (uint32_t j = 0; j < 8u; ++j)  logits_out[j] = fc_c[j] + CNN_FC_B[j];
    for (uint32_t j = 8; j < 10u; ++j) logits_out[j] = fc_c[64u + (j - 8u)] + CNN_FC_B[j];
    *pred_out = argmax10(logits_out);
    return 0;
}

int main(void) {
    zb_platform_early_init();
    if (zb_npu_init(false) != 0 || !zb_npu_has_wg() || !zb_npu_has_cnn_int8()) {
        fprintf(stderr, "init/capability failure\n");
        return 1;
    }
    uint8_t *cnn_w1_dst = (uint8_t *)zb_phys_ptr(ZB_DMA_CNN_W1_BUF);
    for (uint32_t mi = 0; mi < 85u; ++mi)
        memcpy(cnn_w1_dst + mi * 512u, CNN_CONV_TILE_PACKED, 512u);
    memcpy(zb_phys_ptr(ZB_DMA_CNN_W2_BUF), CNN_FC_PACKED, sizeof(CNN_FC_PACKED));

    const uint32_t dma_sets[2] = { 0u, ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE };
    const char *dma_names[2] = { "d2off", "d2on" };

    for (int d = 0; d < 2; ++d) {
        for (int fused = 0; fused < 2; ++fused) {
            for (int wg = 0; wg < 2; ++wg) {
                uint32_t correct = 0, mismatches = 0;
                for (uint32_t i = 0; i < MNIST_NUM_IMAGES; ++i) {
                    const int8_t *img = &MNIST_VAL_IMAGES[i * 784u];
                    int32_t l_cpu[10], l_npu[10];
                    uint32_t p_cpu = 0, p_npu = 0;
                    run_cnn_cpu(img, l_cpu, &p_cpu);
                    int rc = run_cnn_mode(img, fused != 0, wg != 0, dma_sets[d], l_npu, &p_npu);
                    if (rc != 0 || p_cpu != p_npu || memcmp(l_cpu, l_npu, sizeof(l_cpu)) != 0) {
                        fprintf(stderr, "FAIL %s %s wg=%d img=%u rc=%d\n",
                                dma_names[d], fused ? "fused" : "raw", wg, i, rc);
                        ++mismatches;
                    }
                    if (p_npu == MNIST_VAL_LABELS[i]) ++correct;
                }
                printf("MNIST_HOST %s %s wg=%s correct=%u/100 mismatches=%u\n",
                       dma_names[d], fused ? "fused" : "raw", wg ? "on" : "off", correct, mismatches);
                if (mismatches != 0 || correct != 97u) return 2;
            }
        }
    }
    printf("PASS mnist_wg_host_test: 8 modes x 100 images, 97/100 CNN, 0 mismatches\n");
    return 0;
}
