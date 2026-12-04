/* Host harness: run the unmodified CIFAR firmware pack_input() and dump the Packed-A span.
 *
 * baseline.c is compiled into this file with its main() renamed, so the bytes come from the
 * firmware's own code path (ZEDBOARD_HOST_EMULATION, shared DMA window of the host driver).
 *
 *   fw_capture_cifar layer J IN OUT        frozen layer J of model.h, IN = count*input bytes
 *   fw_capture_cifar shape HW CIN N IN OUT  generic 3x3/s1/p1 shape through the same function
 *
 * Every input record is packed independently; the span of each is appended to OUT. The A
 * window is poisoned with 0xA5 before each call so unwritten bytes would be visible. */
#define main cifar_baseline_main
#include "baseline.c"
#undef main

#include <stdio.h>
#include <stdlib.h>

static int run(const struct layer *l, const char *in_path, const char *out_path) {
    size_t in_bytes = (size_t)l->m * l->cin;
    size_t span = (size_t)groups8(l->m) * groups8(l->n) * padded_k(l->k) * 8u;
    if (padded_k(l->k) > MAX_PAD_K || span > 4u * 1024u * 1024u) return 2;
    FILE *in = fopen(in_path, "rb"), *out = fopen(out_path, "wb");
    if (!in || !out) return 3;
    int8_t *x = malloc(in_bytes);
    unsigned count = 0;
    while (fread(x, 1, in_bytes, in) == in_bytes) {
        memset(zb_phys_ptr(ZB_DMA_A_BUF), 0xA5, span + 64);
        pack_input(l, x);
        if (fwrite(zb_phys_ptr(ZB_DMA_A_BUF), 1, span + 64, out) != span + 64) return 4;
        ++count;
    }
    free(x);
    fclose(in);
    if (fclose(out)) return 4;
    fprintf(stderr, "records=%u span=%u\n", count, (unsigned)span);
    return count ? 0 : 5;
}

int main(int argc, char **argv) {
    static const uint32_t m0_dummy = 0x40000000u;  /* selects the convolution branch */
    if (argc == 5 && !strcmp(argv[1], "layer")) {
        unsigned j = (unsigned)atoi(argv[2]);
        if (j >= JOB_COUNT || !layers[j].m0) return 2;
        return run(&layers[j], argv[3], argv[4]);
    }
    if (argc == 7 && !strcmp(argv[1], "shape")) {
        struct layer l = {0};
        l.hw = (unsigned)atoi(argv[2]);
        l.cin = (unsigned)atoi(argv[3]);
        l.n = (unsigned)atoi(argv[4]);
        l.k = 9 * l.cin;
        l.m = l.hw * l.hw;
        l.m0 = &m0_dummy;
        return run(&l, argv[5], argv[6]);
    }
    fprintf(stderr, "usage: %s layer J IN OUT | shape HW CIN N IN OUT\n", argv[0]);
    return 1;
}
