/* =========================================================================
 * ZedBoard NPU Interactive Inference Demo (JTAG transport)
 *
 * Firmware loop:
 *   1. zb_demo_sync() is a hardware-breakpoint rendezvous. XSDB halts Cortex-A9 #0 there,
 *      writes a request (images + control block) into the non-cacheable DMA window,
 *      then resumes the core. XSDB only touches memory while the core is halted.
 *   2. The firmware runs MNIST MLP and/or CNN with the NPU (Turbo path) and, optionally,
 *      the CPU reference for bit-exact comparison, and writes per-image results.
 *   3. Back to zb_demo_sync(); XSDB reads results and posts the next request.
 *
 * The inference kernels are reused unchanged from zedboard_mnist_app.c (included below with
 * its main() renamed), so the hashed regression sources stay byte-identical.
 * ========================================================================= */
#define main zb_regression_main
#include "zedboard_mnist_app.c"
#undef main

#include "zedboard_demo_protocol.h"

#ifdef ZEDBOARD_HOST_EMULATION
#include <stdio.h>
#include <stdlib.h>
static int    g_host_argc;
static char **g_host_argv;
static int    g_host_calls;
#endif

static volatile struct zb_demo_ctl *demo_ctl(void) {
    return (volatile struct zb_demo_ctl *)zb_phys_ptr(ZB_DEMO_CTL_ADDR);
}
static volatile struct zb_demo_result *demo_results(void) {
    return (volatile struct zb_demo_result *)zb_phys_ptr(ZB_DEMO_RES_ADDR);
}

/* -------------------------------------------------------------------------
 * Rendezvous point. On the board XSDB places a HW breakpoint on this symbol.
 * noipa + asm memory clobber: the call can never be removed or reordered.
 * ------------------------------------------------------------------------- */
#ifndef ZEDBOARD_HOST_EMULATION
__attribute__((noinline, noipa, used)) void zb_demo_sync(void) {
    __asm__ __volatile__("dsb sy\n\tisb sy" ::: "memory");
}
#else
/* Host harness: emulates what demo_server.tcl does over JTAG.
 *   zb_demo_host <images.bin|builtin:START> <count> <flags> <out_results.bin> [out_ctl.bin] */
void zb_demo_sync(void) {
    volatile struct zb_demo_ctl *ctl = demo_ctl();
    ++g_host_calls;
    if (g_host_calls == 1) {
        if (g_host_argc < 5) {
            fprintf(stderr, "usage: %s <images.bin|builtin:START> <count> <flags> <out.bin> [ctl.bin]\n",
                    g_host_argv[0]);
            exit(2);
        }
        const char *src = g_host_argv[1];
        uint32_t count  = (uint32_t)strtoul(g_host_argv[2], NULL, 0);
        uint32_t flags  = (uint32_t)strtoul(g_host_argv[3], NULL, 0);
        if (strncmp(src, "builtin:", 8) == 0) {
            ctl->cmd = ZB_DEMO_CMD_RUN_BUILTIN;
            ctl->builtin_start = (uint32_t)strtoul(src + 8, NULL, 0);
        } else {
            FILE *f = fopen(src, "rb");
            if (!f) { perror(src); exit(2); }
            size_t want = (size_t)count * 784u;
            if (count > ZB_DEMO_MAX_IMAGES || fread(zb_phys_ptr(ZB_DEMO_IMG_ADDR), 1, want, f) != want) {
                fprintf(stderr, "short/oversized image file\n"); exit(2);
            }
            fclose(f);
            ctl->cmd = ZB_DEMO_CMD_RUN_IMAGES;
        }
        ctl->count = count;
        ctl->flags = flags;
        ctl->seq   = 1u;
    } else if (g_host_calls == 2) {
        FILE *f = fopen(g_host_argv[4], "wb");
        if (!f) { perror(g_host_argv[4]); exit(2); }
        fwrite((const void *)demo_results(), sizeof(struct zb_demo_result), ctl->processed, f);
        fclose(f);
        if (g_host_argc > 5) {
            f = fopen(g_host_argv[5], "wb");
            if (!f) { perror(g_host_argv[5]); exit(2); }
            fwrite((const void *)ctl, sizeof(struct zb_demo_ctl), 1, f);
            fclose(f);
        }
        ctl->cmd = ZB_DEMO_CMD_QUIT;
        ctl->seq = 2u;
    }
}
#endif

static void copy_from_uncached(int8_t *dst, const volatile int8_t *src, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) dst[i] = src[i];
}

static uint32_t perf_total_lo(void) {
    struct zb_npu_perf pf;
    zb_npu_read_perf(&pf);
    return (uint32_t)pf.sum_total_cyc;
}

static uint32_t process_request(volatile struct zb_demo_ctl *ctl) {
    static int8_t img[784] __attribute__((aligned(8)));
    const uint32_t cmd   = ctl->cmd;
    const uint32_t count = ctl->count;
    const uint32_t flags = ctl->flags;
    const uint32_t start = ctl->builtin_start;
    const bool do_mlp = (flags & ZB_DEMO_F_MLP) != 0u;
    const bool do_cnn = (flags & ZB_DEMO_F_CNN) != 0u;
    const bool do_cpu = (flags & ZB_DEMO_F_CPU_REF) != 0u;
    const bool std_path = (flags & ZB_DEMO_F_NPU_STD) != 0u;

    const bool diag = (flags & ZB_DEMO_F_DIAG) != 0;
    const bool require_fused = (flags & ZB_DEMO_F_FUSED) != 0;
    const bool raw = (flags & ZB_DEMO_F_RAW) != 0;
    ctl->cnn_fused = do_cnn && !std_path && !raw && zb_npu_has_cnn_int8();
    ctl->processed = 0u;
    ctl->npu_rc    = 0u;
    if (require_fused && !ctl->cnn_fused) return 4u;
    if (diag && (!do_cnn || do_mlp || std_path)) return ZB_DEMO_ST_BAD_CMD;
    if (cmd != ZB_DEMO_CMD_RUN_IMAGES && cmd != ZB_DEMO_CMD_RUN_BUILTIN) return ZB_DEMO_ST_BAD_CMD;
    if (count == 0u || count > ZB_DEMO_MAX_IMAGES) return ZB_DEMO_ST_BAD_COUNT;
    if (cmd == ZB_DEMO_CMD_RUN_BUILTIN && (start >= MNIST_NUM_IMAGES || count > MNIST_NUM_IMAGES - start))
        return ZB_DEMO_ST_BAD_COUNT;

    volatile struct zb_demo_result *res = demo_results();
    const volatile int8_t *img_src = (const volatile int8_t *)zb_phys_ptr(ZB_DEMO_IMG_ADDR);

    for (uint32_t i = 0; i < count; ++i) {
        uint32_t label = 0xFFu;
        if (cmd == ZB_DEMO_CMD_RUN_BUILTIN) {
            memcpy(img, &MNIST_VAL_IMAGES[(start + i) * 784u], 784u);
            label = MNIST_VAL_LABELS[start + i];
        } else {
            copy_from_uncached(img, img_src + (size_t)i * 784u, 784u);
        }

        struct zb_demo_result r;
        memset(&r, 0, sizeof(r));
        r.label = label;
        r.mlp_pred = r.cnn_pred = r.mlp_cpu_pred = r.cnn_cpu_pred = 0xFFu;

        int32_t ref[10];
        uint32_t pred = 0;
        int rc;

        if (do_mlp) {
            uint32_t c0 = perf_total_lo();
            uint64_t t0 = zb_timer_ticks();
            rc = std_path ? run_mlp_npu_std(img, r.mlp_logits, &pred)
                          : run_mlp_npu_turbo(img, r.mlp_logits, &pred);
            uint64_t t1 = zb_timer_ticks();
            r.mlp_pl_cyc    = perf_total_lo() - c0;
            r.mlp_npu_ticks = (uint32_t)(t1 - t0);
            if (rc != 0) { ctl->npu_rc = (uint32_t)rc; ctl->processed = i; return ZB_DEMO_ST_NPU_ERROR; }
            r.mlp_pred = pred;
            r.flags |= ZB_DEMO_R_MLP_RAN;
            if (do_cpu) {
                t0 = zb_timer_ticks();
                r.mlp_cpu_pred = run_mlp_cpu(img, ref);
                t1 = zb_timer_ticks();
                r.mlp_cpu_ticks = (uint32_t)(t1 - t0);
                if (memcmp(ref, r.mlp_logits, sizeof(ref)) == 0 && r.mlp_cpu_pred == r.mlp_pred)
                    r.flags |= ZB_DEMO_R_MLP_MATCH;
            }
        }
        if (do_cnn) {
            uint32_t c0 = perf_total_lo();
            uint64_t t0 = zb_timer_ticks();
            rc = std_path ? run_cnn_npu_std(img, r.cnn_logits, &pred)
                          : run_cnn_turbo_mode(img, r.cnn_logits, &pred, ctl->cnn_fused,
                                               diag ? r.mlp_logits : NULL);
            uint64_t t1 = zb_timer_ticks();
            r.cnn_pl_cyc    = perf_total_lo() - c0;
            r.cnn_npu_ticks = (uint32_t)(t1 - t0);
            if (rc != 0) { ctl->npu_rc = (uint32_t)rc; ctl->processed = i; return ZB_DEMO_ST_NPU_ERROR; }
            r.cnn_pred = pred;
            r.flags |= ZB_DEMO_R_CNN_RAN;
            if (do_cpu) {
                t0 = zb_timer_ticks();
                r.cnn_cpu_pred = run_cnn_cpu(img, ref);
                t1 = zb_timer_ticks();
                r.cnn_cpu_ticks = (uint32_t)(t1 - t0);
                if (memcmp(ref, r.cnn_logits, sizeof(ref)) == 0 && r.cnn_cpu_pred == r.cnn_pred)
                    r.flags |= ZB_DEMO_R_CNN_MATCH;
            }
        }
        if (do_cpu) r.flags |= ZB_DEMO_R_CPU_RAN;

        /* word-wise store into the uncached result slot */
        const uint32_t *src_w = (const uint32_t *)&r;
        volatile uint32_t *dst_w = (volatile uint32_t *)&res[i];
        for (uint32_t w = 0; w < sizeof(r) / 4u; ++w) dst_w[w] = src_w[w];

        ctl->processed = i + 1u;
        zb_mailbox()->progress = i + 1u;
    }
    return ZB_DEMO_ST_OK;
}

#ifdef ZEDBOARD_HOST_EMULATION
int main(int argc, char **argv) {
    g_host_argc = argc;
    g_host_argv = argv;
#else
int main(void) {
#endif
    zb_platform_early_init();
    volatile struct zb_jtag_mailbox *mb = zb_mailbox();
    volatile struct zb_demo_ctl *ctl = demo_ctl();

    zb_uart_puts("\n========================================================================\n");
    zb_uart_puts("  ZedBoard NPU Interactive Inference Demo (JTAG transport)\n");
    zb_uart_puts("========================================================================\n");

    int rc = zb_npu_init(false);
    if (rc != 0) {
        mb->state = 3u;
        zb_uart_printf("FATAL: zb_npu_init failed (%d)\n", rc);
        zb_uart_flush();
        return 1;
    }
    preload_npu_weights();

    struct zb_npu_perf pf0;
    zb_npu_read_perf(&pf0);

    volatile uint32_t *cw = (volatile uint32_t *)ctl;
    for (uint32_t w = 0; w < sizeof(struct zb_demo_ctl) / 4u; ++w) cw[w] = 0u;
    ctl->fw_version = ZB_DEMO_FW_VERSION;
    ctl->pl_clk_hz  = pf0.pl_clk_hz;
    ctl->max_images = ZB_DEMO_MAX_IMAGES;
    ctl->dma_opts   = zb_npu_turbo_dma_opts();
    ctl->magic      = ZB_DEMO_MAGIC;
    mb->stage = 6u;
    zb_uart_puts("Demo ready: waiting for requests at zb_demo_sync (XSDB)\n");
    zb_uart_flush();

    for (;;) {
        zb_demo_sync();                 /* XSDB: halt here, post request, resume */
        uint32_t seq = ctl->seq;
        if (ctl->cmd == ZB_DEMO_CMD_QUIT) break;
        if (seq == ctl->done_seq) continue;      /* resumed without a new request */

        uint64_t t0 = zb_timer_ticks();
        uint32_t st = process_request(ctl);
        uint64_t t1 = zb_timer_ticks();
        ctl->batch_us  = (uint32_t)(zb_ticks_to_us_x100(t1 - t0) / 100u);
        ctl->status    = st;
        ctl->done_seq  = seq;
        zb_uart_printf("req #%u: %u image(s), status=%u, %u us\n", seq, ctl->processed, st, ctl->batch_us);
    }

    mb->state = 2u;
    zb_uart_puts("Demo: QUIT received\n");
    zb_uart_flush();
    return 0;
}
