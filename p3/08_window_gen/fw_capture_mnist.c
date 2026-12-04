/* Host harness: capture the MNIST convolution Packed-A exactly as the unmodified firmware
 * builds it, for the 100 built-in images of mnist_trained_data.h.
 *
 * zedboard_mnist_app.c is compiled into this file with its main() renamed and its GEMM
 * submission redirected to capture_gemm(), which copies the A span of the first (convolution)
 * job and fails the call so the inference stops there. Two firmware paths are captured:
 *   turbo   run_cnn_turbo_mode(): the production path, writes words 0..8 of each tile only
 *   std     run_cnn_npu_std():    ABI 1.0 path, memsets the span and writes words 0..8
 * The A window is poisoned with 0xA5 before every call; OUT receives, per image, the 784 input
 * bytes, the turbo span and the std span (85 tiles x 512 B each). */
#include "zedboard_npu_driver.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MNIST_SPAN (85u * 512u)
static uint8_t g_capture[MNIST_SPAN];
static int g_captured;

int capture_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                 uint32_t m, uint32_t n, uint32_t k);
#define zb_npu_run_gemm capture_gemm
#define main mnist_regression_main
#include "zedboard_mnist_app.c"
#undef main
#undef zb_npu_run_gemm

int capture_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                 uint32_t m, uint32_t n, uint32_t k) {
    (void)b_phys; (void)c_phys;
    if (m != 676u || n != 8u || k != 9u) return -1;
    memcpy(g_capture, zb_phys_ptr(a_phys), MNIST_SPAN);
    g_captured = 1;
    return -1;
}

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s OUT\n", argv[0]);
        return 1;
    }
    zb_platform_early_init();
    if (zb_npu_init(false)) return 2;
    FILE *out = fopen(argv[1], "wb");
    if (!out) return 3;
    for (unsigned i = 0; i < MNIST_NUM_IMAGES; ++i) {
        const int8_t *img = &MNIST_VAL_IMAGES[i * 784u];
        int32_t logits[10];
        uint32_t pred;
        if (fwrite(img, 1, 784u, out) != 784u) return 5;
        for (int path = 0; path < 2; ++path) {
            memset(zb_phys_ptr(ZB_DMA_A_BUF), 0xA5, MNIST_SPAN);
            g_captured = 0;
            if (path == 0) (void)run_cnn_turbo_mode(img, logits, &pred, false, NULL);
            else (void)run_cnn_npu_std(img, logits, &pred);
            if (!g_captured) return 4;
            if (fwrite(g_capture, 1, MNIST_SPAN, out) != MNIST_SPAN) return 5;
        }
    }
    if (fclose(out)) return 5;
    fprintf(stderr, "images=%u\n", (unsigned)MNIST_NUM_IMAGES);
    return 0;
}
