/* Sequential raw INT32 GEMMs. The only runtime inputs are signed NHWC pixels. */
#include "zedboard_npu_driver.h"
#include <string.h>
#ifdef ZEDBOARD_HOST_EMULATION
#include <stdio.h>
#endif

struct layer {
    unsigned hw, cin, n, k, m, pool;
    const int8_t *weight;
    const int32_t *bias;
    const uint32_t *m0;
    const uint8_t *shift;
    uint32_t b_addr;
};
#include "model.h"

struct stages { uint64_t prep, gemm, post, pool; };
struct sample {
    int32_t logits[CLASS_COUNT];
    uint32_t prediction, reserved;
    struct stages layer[JOB_COUNT];
    uint64_t e2e;
};
struct header {
    uint32_t magic, count, pl_hz, options;
    uint64_t load_ticks;
};

static int8_t activation[2][MAX_ACT];
static int32_t logical_acc[MAX_ACT];
static uint8_t *cursor;

static void emit(const void *data, size_t size) {
    memcpy(cursor, data, size);
    cursor += size;
}

static unsigned groups8(unsigned n) { return (n + 7) / 8; }
static unsigned padded_k(unsigned k) { return (k + 63) & ~63u; }

/* One resident tile stream per layer, including repeats across spatial row tiles. */
static void pack_weights(const struct layer *l) {
    unsigned stride = padded_k(l->k) * 8;
    unsigned row_size = groups8(l->n) * stride;
    int8_t *b = zb_phys_ptr(l->b_addr);
    memset(b, 0, row_size);
    for (unsigned n = 0; n < l->n; ++n) {
        int8_t *lane = b + n / 8 * stride + n % 8;
        for (unsigned k = 0; k < l->k; ++k) {
            lane[k*8] = l->weight[l->m0 ? n*l->k + k : k*l->n + n];
        }
    }
    for (unsigned mt = 1; mt < groups8(l->m); ++mt)
        memcpy(b + mt*row_size, b, row_size);
}

/* Form one spatial tile in cached memory. Replicate it to each output-channel tile. */
static int8_t tile_a[MAX_PAD_K * 8];
static void pack_input(const struct layer *l, const int8_t *x) {
    unsigned stride = padded_k(l->k) * 8;
    int8_t *a = zb_phys_ptr(ZB_DMA_A_BUF);
    for (unsigned row = 0; row < l->m; row += 8) {
        memset(tile_a, 0, stride);
        for (unsigned lane = 0; lane < 8 && row+lane < l->m; ++lane) {
            if (!l->m0) {
                for (unsigned k = 0; k < l->k; ++k) tile_a[k*8 + lane] = x[k];
                continue;
            }
            int y = (int)((row+lane)/l->hw), col = (int)((row+lane)%l->hw);
            for (int dy = -1; dy <= 1; ++dy) {
                for (int dx = -1; dx <= 1; ++dx) {
                    if ((unsigned)(y+dy) >= l->hw || (unsigned)(col+dx) >= l->hw) continue;
                    const int8_t *pixel = x + ((y+dy)*l->hw + col+dx)*l->cin;
                    unsigned k = ((dy+1)*3 + dx+1)*l->cin;
                    for (unsigned c = 0; c < l->cin; ++c)
                        tile_a[(k+c)*8 + lane] = pixel[c];
                }
            }
        }
        for (unsigned nt = 0; nt < groups8(l->n); ++nt) {
            memcpy(a, tile_a, stride);
            a += stride;
        }
    }
}

static int8_t requant_relu(int32_t acc, const struct layer *l, unsigned n) {
    int64_t biased = (int64_t)acc + l->bias[n];
    if (biased <= 0) return 0;
    unsigned shift = l->shift[n];
    uint64_t rounded = ((uint64_t)biased*l->m0[n] + (UINT64_C(1) << (shift-1))) >> shift;
    return rounded > 127 ? 127 : (int8_t)rounded;
}

static void pool2(const struct layer *l, const int8_t *x, int8_t *out) {
    for (unsigned y = 0; y < l->hw; y += 2)
        for (unsigned col = 0; col < l->hw; col += 2)
            for (unsigned n = 0; n < l->n; ++n) {
                const int8_t *p = x + (y*l->hw + col)*l->n + n;
                int8_t v = p[0] > p[l->n] ? p[0] : p[l->n];
                p += l->hw*l->n;
                if (p[0] > v) v = p[0];
                if (p[l->n] > v) v = p[l->n];
                *out++ = v;
            }
}

static int infer(const int8_t *input, int diagnostic) {
    struct sample s = {0};
    if (diagnostic) emit(input, INPUT_BYTES);
    unsigned bank = 0;
    const int8_t *x = input;
    const int32_t *c = zb_phys_ptr(ZB_DMA_C_BUF);
    uint64_t begin = zb_timer_ticks();
    for (unsigned j = 0; j < JOB_COUNT; ++j) {
        const struct layer *l = &layers[j];
        struct stages *t = &s.layer[j];
        if (diagnostic && !l->m0) emit(x, l->k);  /* NHWC flatten is a view. */
        uint64_t mark = zb_timer_ticks();
        pack_input(l, x);
        t->prep = zb_timer_ticks() - mark;
        int rc = zb_npu_profile_gemm(ZB_DMA_A_BUF, l->b_addr, ZB_DMA_C_BUF,
                                     l->m, l->n, l->k, &t->gemm);
        if (rc) return rc;
        mark = zb_timer_ticks();
        int8_t *out = activation[bank];
        for (unsigned row = 0; row < l->m; ++row) {
            for (unsigned n = 0; n < l->n; ++n) {
                unsigned tile = row/8 * groups8(l->n) + n/8;
                int32_t acc = c[tile*64 + row%8*8 + n%8];
                unsigned pos = row*l->n + n;
                if (diagnostic) logical_acc[pos] = acc;
                if (l->m0) out[pos] = requant_relu(acc, l, n);
                else {
                    s.logits[n] = (int32_t)((int64_t)acc + l->bias[n]);
                    if (s.logits[n] > s.logits[s.prediction]) s.prediction = n;
                }
            }
        }
        uint64_t end = zb_timer_ticks();
        t->post = end - mark;
        if (!l->m0) s.e2e = end - begin;
        if (diagnostic) {
            emit(logical_acc, l->m*l->n*sizeof(int32_t));
            if (l->m0) emit(out, l->m*l->n);
            else {
                emit(s.logits, sizeof(s.logits));
                uint8_t prediction = (uint8_t)s.prediction;
                emit(&prediction, 1);
            }
        }
        x = out;
        bank ^= 1;
        if (l->pool) {
            mark = zb_timer_ticks();
            pool2(l, x, activation[bank]);
            t->pool = zb_timer_ticks() - mark;
            x = activation[bank];
            bank ^= 1;
            if (diagnostic) emit(x, l->m*l->n/4);
        }
    }
    if (!diagnostic) emit(&s, sizeof(s));
    return 0;
}

/* Cached input and output ranges are disjoint from the ELF and DMA window. */
#define INPUT_BASE  UINT32_C(0x04000000)
#define OUTPUT_BASE UINT32_C(0x05000000)
#define CONTROL     UINT32_C(0x10fe0000)
#define MAGIC       UINT32_C(0x52415731)
#ifdef ZEDBOARD_HOST_EMULATION
static int8_t input_data[1000 * INPUT_BYTES];
static uint8_t result[sizeof(struct header) + 100 * DIAG_BYTES + 1000 * sizeof(struct sample)];
int main(int argc, char **argv) {
    if (argc != 4 || (strcmp(argv[1], "diagnostic") && strcmp(argv[1], "board"))) return 2;
    int diagnostic = !strcmp(argv[1], "diagnostic");
    unsigned count = diagnostic ? 100 : 1000;
    FILE *file = fopen(argv[2], "rb");
    if (!file || fread(input_data, INPUT_BYTES, count, file) != count || fgetc(file) != EOF)
        return 3;
    fclose(file);
    const int8_t *inputs = input_data;
    uint8_t *output = result;
#else
int main(void) {
    volatile uint32_t *ctl = (volatile uint32_t *)CONTROL;
    if (ctl[0] != MAGIC || ctl[1] > 1) return 2;
    int diagnostic = ctl[1];
    unsigned count = diagnostic ? 100 : 1000;
    const int8_t *inputs = (const int8_t *)INPUT_BASE;
    uint8_t *output = (uint8_t *)OUTPUT_BASE;
    ctl[2] = 0;
#endif
    zb_platform_early_init();
    if (zb_npu_init(false)) return 4;
    zb_npu_set_ext(false, 0, true);
    struct zb_npu_perf perf;
    zb_npu_read_perf(&perf);
    struct header h = {MAGIC, count, perf.pl_clk_hz, 0, 0};
#ifndef ZEDBOARD_HOST_EMULATION
    h.options = *(volatile uint32_t *)(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    if (h.options != 0 || h.pl_hz != 100000000) return 5;
#endif
    uint64_t start = zb_timer_ticks();
    for (unsigned j = 0; j < JOB_COUNT; ++j) pack_weights(&layers[j]);
    h.load_ticks = zb_timer_ticks() - start;
    cursor = output;
    emit(&h, sizeof(h));
    for (unsigned i = 0; i < count; ++i) {
        int rc = infer(inputs + i*INPUT_BYTES, diagnostic);
        if (rc) {
            zb_mailbox()->mismatches = (uint32_t)rc;
            return 6;
        }
        zb_mailbox()->progress = i + 1;
    }
    size_t size = cursor - output;
    if (size != sizeof(h) + count*(diagnostic ? DIAG_BYTES : sizeof(struct sample))) return 7;
#ifdef ZEDBOARD_HOST_EMULATION
    file = fopen(argv[3], "wb");
    if (!file || fwrite(output, 1, size, file) != size || fclose(file)) return 8;
#else
    /* Export cached results to the debugger after the last measurement (L2 disabled). */
    for (uintptr_t addr = OUTPUT_BASE; addr < OUTPUT_BASE + size; addr += 32)
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 1" :: "r"(addr) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    ctl[2] = size;
    __asm__ volatile("dsb sy" ::: "memory");
#endif
    return 0;
}
