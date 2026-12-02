/* Host harness: run the unmodified CIFAR firmware post-processing and dump its bytes.
 *
 * baseline.c is compiled into this file with its main() renamed, so every byte comes from the
 * firmware's own functions (ZEDBOARD_HOST_EMULATION, shared DMA window of the host driver).
 *
 *   fw_capture_pool post J IN OUT       IN = records of the VGU-L-07 C span of frozen job J;
 *                                       copies each into the C buffer, runs unpack_c8() then
 *                                       pool2() and appends the pooled NHWC tensor to OUT
 *   fw_capture_pool pool HW N IN OUT    generic square pool2() on NHWC records of HW*HW*N bytes
 *   fw_capture_pool stage J IN OUT      stage_compact_input() of job J (WG source staging);
 *                                       appends the rounded A span plus a 64-byte guard
 *   fw_capture_pool fcpack IN OUT       pack_input() of the FC job on flatten records; appends
 *                                       the Packed-A span plus a 64-byte guard
 *
 * The destination window is poisoned with 0xA5 before each call so unwritten bytes are visible. */
#define main cifar_baseline_main
#include "baseline.c"
#undef main

#include <stdio.h>
#include <stdlib.h>

#define GUARD 64u

static int loop(const char *in_path, const char *out_path, size_t in_bytes,
                size_t (*fn)(const int8_t *, uint8_t *, void *), void *ctx, size_t out_max) {
    FILE *in = fopen(in_path, "rb"), *out = fopen(out_path, "wb");
    if (!in || !out) return 3;
    int8_t *x = malloc(in_bytes);
    uint8_t *y = malloc(out_max);
    unsigned count = 0;
    while (fread(x, 1, in_bytes, in) == in_bytes) {
        size_t n = fn(x, y, ctx);
        if (!n || fwrite(y, 1, n, out) != n) return 4;
        ++count;
    }
    free(x);
    free(y);
    fclose(in);
    if (fclose(out)) return 4;
    fprintf(stderr, "records=%u\n", count);
    return count ? 0 : 5;
}

static size_t do_post(const int8_t *span, uint8_t *y, void *ctx) {
    const struct layer *l = ctx;
    memcpy(zb_phys_ptr(ZB_DMA_C_BUF), span, groups8(l->m) * groups8(l->n) * 64u);
    unpack_c8(l, activation[0]);
    pool2(l, activation[0], activation[1]);
    memcpy(y, activation[1], l->m * l->n / 4u);
    return l->m * l->n / 4u;
}

static size_t do_pool(const int8_t *x, uint8_t *y, void *ctx) {
    const struct layer *l = ctx;
    pool2(l, x, (int8_t *)y);
    return l->m * l->n / 4u;
}

static size_t do_stage(const int8_t *x, uint8_t *y, void *ctx) {
    const struct layer *l = ctx;
    size_t bytes = ((size_t)l->hw * l->hw * l->cin + 7u) & ~(size_t)7u;
    memset(zb_phys_ptr(ZB_DMA_A_BUF), 0xA5, bytes + GUARD);
    stage_compact_input(l, x);
    memcpy(y, zb_phys_ptr(ZB_DMA_A_BUF), bytes + GUARD);
    return bytes + GUARD;
}

static size_t do_fcpack(const int8_t *x, uint8_t *y, void *ctx) {
    const struct layer *l = ctx;
    size_t span = (size_t)groups8(l->m) * groups8(l->n) * padded_k(l->k) * 8u;
    memset(zb_phys_ptr(ZB_DMA_A_BUF), 0xA5, span + GUARD);
    pack_input(l, x);
    memcpy(y, zb_phys_ptr(ZB_DMA_A_BUF), span + GUARD);
    return span + GUARD;
}

int main(int argc, char **argv) {
    if (argc == 5 && !strcmp(argv[1], "post")) {
        unsigned j = (unsigned)atoi(argv[2]);
        if (j >= JOB_COUNT || !layers[j].pool || !layers[j].vgu) return 2;
        const struct layer *l = &layers[j];
        return loop(argv[3], argv[4], groups8(l->m) * groups8(l->n) * 64u, do_post,
                    (void *)l, l->m * l->n);
    }
    if (argc == 6 && !strcmp(argv[1], "pool")) {
        struct layer l = {0};
        l.hw = (unsigned)atoi(argv[2]);
        l.n = (unsigned)atoi(argv[3]);
        l.m = l.hw * l.hw;
        if (!l.hw || l.hw % 2 || !l.n) return 2;
        return loop(argv[4], argv[5], (size_t)l.m * l.n, do_pool, &l, (size_t)l.m * l.n);
    }
    if (argc == 5 && !strcmp(argv[1], "stage")) {
        unsigned j = (unsigned)atoi(argv[2]);
        if (j >= JOB_COUNT || !layers[j].m0) return 2;
        const struct layer *l = &layers[j];
        size_t bytes = (size_t)l->hw * l->hw * l->cin;
        return loop(argv[3], argv[4], bytes, do_stage, (void *)l, bytes + 8u + GUARD);
    }
    if (argc == 4 && !strcmp(argv[1], "fcpack")) {
        const struct layer *l = &layers[JOB_COUNT - 1];
        if (l->m0) return 2;
        size_t span = (size_t)groups8(l->m) * groups8(l->n) * padded_k(l->k) * 8u;
        return loop(argv[2], argv[3], l->k, do_fcpack, (void *)l, span + GUARD);
    }
    fprintf(stderr, "usage: %s post J IN OUT | pool HW N IN OUT | stage J IN OUT | fcpack IN OUT\n",
            argv[0]);
    return 1;
}
