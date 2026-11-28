/* Host check of the Tensor Move Engine helpers (gcc -DZEDBOARD_HOST_EMULATION):
 * every helper's descriptors are executed by the byte-exact walk model and compared against a naive
 * C implementation of the operator. The RTL itself is checked against the same walk semantics in
 * sim/zedboard_subsys_tb.sv (run_tme_tests). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "zedboard_npu_driver.h"
#include "zedboard_tensor_mover.h"

#define SRC_BASE UINT32_C(0x10100000)
#define SRC2_BASE UINT32_C(0x10300000)
#define DST_BASE UINT32_C(0x10500000)

static uint8_t ref[4u << 20];
static int fails = 0;

static uint8_t *P(uint32_t a) { return (uint8_t *)zb_phys_ptr(a); }
static void fill(uint32_t a, uint32_t n) { for (uint32_t i = 0; i < n; ++i) P(a)[i] = (uint8_t)rand(); }
static void check(const char *tag, int rc, uint32_t dst, uint32_t n) {
    if (rc != 0) { printf("FAIL %-28s rc=%d\n", tag, rc); ++fails; return; }
    if (memcmp(P(dst), ref, n) != 0) {
        for (uint32_t i = 0; i < n; ++i)
            if (P(dst)[i] != ref[i]) { printf("FAIL %-28s byte %u: %02x != %02x\n", tag, i, P(dst)[i], ref[i]); break; }
        ++fails; return;
    }
    printf("PASS %-28s %u bytes\n", tag, n);
}

int main(void) {
    srand(2026);
    /* Reshape / flatten copy, including a size with no 64 KiB factorisation (2 * 65537) */
    uint32_t sizes[] = {1, 1000, 70000, 131074};
    for (unsigned t = 0; t < 4; ++t) {
        uint32_t n = sizes[t];
        fill(SRC_BASE + 3, n);
        memcpy(ref, P(SRC_BASE + 3), n);
        char tag[40]; snprintf(tag, sizeof tag, "copy %u", n);
        check(tag, zb_tme_copy(DST_BASE + 5, SRC_BASE + 3, n), DST_BASE + 5, n);
    }
    /* Concat along C: three INT8 tensors 7x9 with 3, 5, 8 channels -> 16 channels; and INT32 */
    for (uint32_t elem = 1; elem <= 4; elem *= 4) {
        uint32_t H = 7, W = 9, cs[3] = {3, 5, 8}, CT = 16, off = 0;
        memset(ref, 0, H * W * CT * elem);
        memset(P(DST_BASE), 0, H * W * CT * elem);
        int rc = 0;
        for (int i = 0; i < 3; ++i) {
            uint32_t sa = SRC_BASE + (uint32_t)i * 0x10000u;
            fill(sa, H * W * cs[i] * elem);
            for (uint32_t p = 0; p < H * W; ++p)
                memcpy(&ref[(p * CT + off) * elem], P(sa) + p * cs[i] * elem, cs[i] * elem);
            rc |= zb_tme_concat_c(DST_BASE, CT, off, sa, H, W, cs[i], elem);
            off += cs[i];
        }
        check(elem == 1 ? "concat C int8" : "concat C int32", rc, DST_BASE, H * W * CT * elem);
    }
    /* Concat along H */
    {
        uint32_t W = 5, C = 3;
        fill(SRC_BASE, 4 * W * C); fill(SRC2_BASE, 6 * W * C);
        memcpy(ref, P(SRC_BASE), 4 * W * C); memcpy(ref + 4 * W * C, P(SRC2_BASE), 6 * W * C);
        int rc = zb_tme_concat_h(DST_BASE, 0, SRC_BASE, 4, W, C, 1);
        rc |= zb_tme_concat_h(DST_BASE, 4, SRC2_BASE, 6, W, C, 1);
        check("concat H int8", rc, DST_BASE, 10 * W * C);
    }
    /* Slice */
    {
        uint32_t H = 10, W = 12, C = 16, e = 2, n = 0;
        fill(SRC_BASE, H * W * C * e);
        for (uint32_t y = 2; y < 8; ++y) for (uint32_t x = 3; x < 10; ++x) for (uint32_t c = 4; c < 12; ++c)
            for (uint32_t b = 0; b < e; ++b) ref[n++] = P(SRC_BASE)[((y * W + x) * C + c) * e + b];
        check("slice int16", zb_tme_slice_hwc(DST_BASE, SRC_BASE, H, W, C, 2, 8, 3, 10, 4, 12, e), DST_BASE, n);
    }
    /* Upsample nearest: 13x13x8 x2 (MNIST CNN map) and 5x4x3 by (fy=3, fx=2) INT32 */
    {
        uint32_t cfg[2][6] = {{13, 13, 8, 2, 2, 1}, {5, 4, 3, 3, 2, 4}};
        for (int t = 0; t < 2; ++t) {
            uint32_t H = cfg[t][0], W = cfg[t][1], C = cfg[t][2], fy = cfg[t][3], fx = cfg[t][4], e = cfg[t][5], n = 0;
            fill(SRC_BASE, H * W * C * e);
            for (uint32_t y = 0; y < H * fy; ++y) for (uint32_t x = 0; x < W * fx; ++x)
                for (uint32_t b = 0; b < C * e; ++b) ref[n++] = P(SRC_BASE)[((y / fy) * W + x / fx) * C * e + b];
            check(t ? "upsample 3x2 int32" : "upsample 2x 13x13x8",
                  zb_tme_upsample_hwc(DST_BASE, SRC_BASE, H, W, C, fy, fx, e), DST_BASE, n);
        }
    }
    /* Transpose */
    {
        uint32_t cfg[3][3] = {{13, 21, 1}, {9, 11, 4}, {300, 400, 1}};
        for (int t = 0; t < 3; ++t) {
            uint32_t R = cfg[t][0], Cc = cfg[t][1], e = cfg[t][2];
            fill(SRC_BASE, R * Cc * e);
            for (uint32_t r = 0; r < R; ++r) for (uint32_t c = 0; c < Cc; ++c)
                memcpy(&ref[(c * R + r) * e], P(SRC_BASE) + (r * Cc + c) * e, e);
            char tag[40]; snprintf(tag, sizeof tag, "transpose %ux%u e%u", R, Cc, e);
            check(tag, zb_tme_transpose2d(DST_BASE, SRC_BASE, R, Cc, e), DST_BASE, R * Cc * e);
        }
    }
    /* Permute: NCHW -> NHWC and every permutation of a small 4-D tensor */
    for (int t = 0; t < 25; ++t) {
        uint32_t d[4] = {2, 3, 4, 5}, p[4] = {0, 2, 3, 1}, e = (t % 3) + 1;
        if (t > 0) {   /* all 24 permutations of {0,1,2,3} via Lehmer code t-1 */
            uint32_t pool[4] = {0, 1, 2, 3}, code = (uint32_t)(t - 1);
            for (int i = 0; i < 4; ++i) {
                uint32_t f = (i == 0) ? 6 : (i == 1) ? 2 : 1, idx = code / f;
                code %= f;
                p[i] = pool[idx];
                for (uint32_t j = idx; j < 3u - (uint32_t)i; ++j) pool[j] = pool[j + 1];
            }
        }
        uint32_t tot = d[0] * d[1] * d[2] * d[3];
        fill(SRC_BASE, tot * e);
        uint32_t n = 0, idx[4];
        for (idx[0] = 0; idx[0] < d[p[0]]; ++idx[0]) for (idx[1] = 0; idx[1] < d[p[1]]; ++idx[1])
        for (idx[2] = 0; idx[2] < d[p[2]]; ++idx[2]) for (idx[3] = 0; idx[3] < d[p[3]]; ++idx[3]) {
            uint32_t si[4];
            for (int i = 0; i < 4; ++i) si[p[i]] = idx[i];
            uint32_t off = ((si[0] * d[1] + si[1]) * d[2] + si[2]) * d[3] + si[3];
            for (uint32_t b = 0; b < e; ++b) ref[n++] = P(SRC_BASE)[off * e + b];
        }
        char tag[40]; snprintf(tag, sizeof tag, "permute {%u%u%u%u} e%u", p[0], p[1], p[2], p[3], e);
        check(tag, zb_tme_permute4(DST_BASE, SRC_BASE, d, p, e), DST_BASE, n);
    }
    /* Error codes from the same validation as the hardware */
    {
        struct zb_tme_walk s = {SRC_BASE, 10, {1, 1, 1, 1}, {0, 0, 0, 0}};
        struct zb_tme_walk d = {DST_BASE, 12, {1, 1, 1, 1}, {0, 0, 0, 0}};
        int rc1 = zb_tme_run(&s, &d, 0);
        d.run = 10; d.addr = ZB_DMA_WINDOW_LAST - 4;
        int rc2 = zb_tme_run(&s, &d, 0);
        s.cnt[2] = 0;
        int rc3 = zb_tme_run(&s, &d, 0);
        /* 16 * 32768^4 = 2^64: must be rejected as too big, not wrap to 0 bytes */
        struct zb_tme_walk big = {SRC_BASE, 16, {32768, 32768, 32768, 32768}, {0, 0, 0, 0}};
        int rc4 = zb_tme_run(&big, &big, 0);
        /* wait() without a started job, and a second wait() after a completed one */
        int rc5 = zb_tme_wait(0);
        struct zb_tme_walk cs = {SRC_BASE, 64, {1, 1, 1, 1}, {0, 0, 0, 0}};
        struct zb_tme_walk cd = {DST_BASE, 64, {1, 1, 1, 1}, {0, 0, 0, 0}};
        int rc6 = zb_tme_run(&cs, &cd, 0);
        int rc7 = zb_tme_wait(0);
        if (rc1 != -ZB_TME_E_SIZE || rc2 != -ZB_TME_E_RANGE || rc3 != -ZB_TME_E_DESC || rc4 != -ZB_TME_E_BIG ||
            rc5 != -ZB_TME_E_ARG || rc6 != 0 || rc7 != -ZB_TME_E_ARG) {
            printf("FAIL error codes %d %d %d %d %d %d %d\n", rc1, rc2, rc3, rc4, rc5, rc6, rc7); ++fails;
        } else printf("PASS error codes (size, range, desc, 2^64 overflow -> big, wait without job)\n");
    }
    printf(fails ? "TME HOST CHECK: FAIL (%d)\n" : "TME HOST CHECK: PASS\n", fails);
    return fails ? 1 : 0;
}
