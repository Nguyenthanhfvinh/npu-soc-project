/* Sequential CIFAR-10 CNN dispatch, one NPU GEMM job per layer, in one of two modes:
 *   raw (G): every job returns tile-major INT32; ARM applies bias, requantization and ReLU.
 *   vgu (V): layers marked for the VGU return tile-packed INT8 (VGU-L-07) from the inline VGU;
 *            the remaining layers (fc10) stay raw INT32. ARM pools and re-packs in both modes.
 * Both modes use the same build, model, input order, buffers and GEMM options. The only
 * runtime inputs are signed NHWC pixels, the pass type, the mode and the DMA option policy. */
#include "zedboard_npu_driver.h"
#include <string.h>
#ifdef ZEDBOARD_HOST_EMULATION
#include <stdio.h>
#endif

struct layer {
    unsigned hw, cin, n, k, m, pool, vgu, relu;
    const int8_t *weight;
    const int32_t *bias;
    const uint32_t *m0;
    const uint8_t *shift;
    uint32_t b_addr;
};
#include "model.h"

enum { MODE_RAW = 0, MODE_VGU = 1 };
enum { DMA_AUTO = 0, DMA_OFF = 2, DMA_ON = 4 };
enum { WG_OFF = 0, WG_ON = 8 };
enum { PK_OFF = 0, PK_ON = 16 };
#define DMA_PAIR (ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE)
/* Run status, reported in the control block (board) or the exit code (host). */
enum {
    ST_OK = 0,
    ST_BAD_CONTROL = 2,    /* unknown pass/mode request */
    ST_NPU_INIT = 4,       /* NPU/ABI/ZED1 identity mismatch */
    ST_EXT_STATE = 5,      /* EXT_CTRL not idle after init, or PL clock not 100 MHz */
    ST_JOB = 6,            /* the NPU rejected or failed a job; detail = driver code */
    ST_SIZE = 7,           /* result size differs from the declared record layout */
    ST_NO_VGU = 9,         /* vgu mode requested on a bitstream without the VGU capability */
    ST_BAD_PARAMS = 10,    /* model coefficients outside the VGU contract (VGU-Q-07/13) */
    ST_PARAM_LOAD = 11,    /* coefficient table write failed; detail = driver code */
    ST_MODE_READBACK = 12, /* EXT_CTRL readback differs from the selected job mode */
    ST_PARAM_READBACK = 13,/* coefficient table readback differs (diagnostic pass) */
    ST_DMA_GUARD = 14,     /* a DMA write landed outside the declared C span (diagnostic pass) */
    ST_NO_DMA_PAIR = 15,   /* explicit on request requires both capability bits */
    ST_NO_WG = 16,         /* WG explicitly requested on a bitstream without WG v1 capability */
    ST_WG_GEOM = 17,       /* WG geometry write or readback failed; detail = driver code */
    ST_NO_PK = 18,         /* PK explicitly requested on a bitstream without PK v1 capability */
    ST_PK_GEOM = 19,       /* PK geometry write or readback failed; detail = driver code */
};

struct stages { uint64_t cfg, prep, gemm, post, pool; };
struct sample {
    int32_t logits[CLASS_COUNT];
    uint32_t prediction, reserved;
    struct stages layer[JOB_COUNT];
    uint64_t e2e;
};
/* Run record header: model, mode, firmware and bitstream identity (VGU-M-06/07). */
struct header {
    uint32_t magic, count, pl_hz, options;  /* EXT_CTRL DMA bits read back before the first job */
    uint64_t load_ticks;
    uint32_t mode, caps;                    /* caps: bit0 VGU, bit1 CNN_INT8, [3:2] DMA opts */
    uint32_t npu_id, abi, ext_id, jobs;
    uint32_t job_ext[MAX_JOBS];             /* EXT_CTRL readback of each job's mode (image 0) */
    uint8_t model_sha256[32];
    uint8_t firmware_sha256[32];
};

static int8_t activation[2][MAX_ACT];
static int32_t logical_acc[MAX_ACT];
static uint8_t *cursor;
static struct header h;
static unsigned g_mode;
static unsigned g_wg;
static unsigned g_pk;
static uint32_t g_detail;

static void emit(const void *data, size_t size) {
    memcpy(cursor, data, size);
    cursor += size;
}

static unsigned groups8(unsigned n) { return (n + 7) / 8; }
static unsigned padded_k(unsigned k) { return (k + 63) & ~63u; }
static int use_vgu(const struct layer *l) { return g_mode == MODE_VGU && l->vgu; }
/* WG-S-01: software geometry check for dense 3x3/s1/d1 SAME convolutions; FC stays bypassed. */
static int use_wg(const struct layer *l) {
    return g_wg && l->m0 && l->hw >= 8u && l->hw <= 128u && l->cin >= 1u && l->cin <= 128u &&
           groups8(l->hw) * groups8(l->cin) <= 16u &&
           l->m == l->hw * l->hw && l->k == 9u * l->cin;
}
/* PK-S-01: pooled VGU layers inside the PK-T-03 envelope; everything else keeps the ARM path. */
static int use_pk(const struct layer *l) {
    return g_pk && use_vgu(l) && l->pool && l->hw >= 8u && l->hw <= 128u && !(l->hw & 1u) &&
           l->m == l->hw * l->hw && l->m <= 1024u && l->n >= 8u && l->n <= 32u && !(l->n & 7u);
}
static uint32_t job_mode_bits(const struct layer *l) {
    uint32_t bits = use_vgu(l) ? (ZB_EXT_VGU_EN | (l->relu ? ZB_EXT_VGU_RELU : 0u)) : 0u;
    if (use_wg(l)) bits |= ZB_EXT_WG_EN;
    if (use_pk(l)) bits |= ZB_EXT_PK_EN;
    return bits;
}
static uint32_t c_span(const struct layer *l) {
    if (use_pk(l)) return l->m * l->n / 4u;
    return groups8(l->m) * groups8(l->n) * (use_vgu(l) ? 64u : 256u);
}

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

/* VGU-Q-07/13: reject out-of-contract coefficients at model load, never clamp them. */
static int check_vgu_params(const struct layer *l) {
    if (!l->m0 || l->n > ZB_VGU_MAX_CHANNELS) return -1;
    for (unsigned c = 0; c < l->n; ++c) {
        int32_t b = l->bias[c];
        if (l->m0[c] < ZB_VGU_M0_MIN || l->m0[c] > ZB_VGU_M0_MAX ||
            l->shift[c] < ZB_VGU_SHIFT_MIN || l->shift[c] > ZB_VGU_SHIFT_MAX ||
            b > (1 << 30) || b < -(1 << 30)) return -1;
    }
    return 0;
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

/* B-D8 / WG-S-02: stage compact dense NHWC activation into uncached DMA A with zeroed suffix and barrier. */
static void stage_compact_input(const struct layer *l, const int8_t *x) {
    uint32_t bytes = l->hw * l->hw * l->cin;
    uint8_t *dst = (uint8_t *)zb_phys_ptr(ZB_DMA_A_BUF);
    memcpy(dst, x, bytes);
    if (bytes & 7u) memset(dst + bytes, 0, 8u - (bytes & 7u));
    zb_npu_write_barrier();
}

/* C-D9: bulk copy of a pooled tensor from uncached C (64-bit reads, size a multiple of 8). */
static void copy_pooled(int8_t *out, uint32_t bytes) {
    const volatile uint64_t *c = zb_phys_ptr(ZB_DMA_C_BUF);
    for (uint32_t i = 0; i < bytes; i += 8u) {
        uint64_t word = c[i / 8u];
        memcpy(out + i, &word, 8);
    }
}

static int8_t requant_relu(int32_t acc, const struct layer *l, unsigned n) {
    int64_t biased = (int64_t)acc + l->bias[n];
    if (biased <= 0) return 0;
    unsigned shift = l->shift[n];
    uint64_t rounded = ((uint64_t)biased*l->m0[n] + (UINT64_C(1) << (shift-1))) >> shift;
    return rounded > 127 ? 127 : (int8_t)rounded;
}

/* VGU-L-07 -> NHWC: packed_C8[t*64 + 8*i + j] = Y[8*mt+i][8*nt+j]. One 64-bit read per tile row
 * from the uncached C buffer; padded rows and columns are never consumed (VGU-T-03). */
static void unpack_c8(const struct layer *l, int8_t *out) {
    const uint64_t *c = zb_phys_ptr(ZB_DMA_C_BUF);
    unsigned nt = groups8(l->n);
    for (unsigned mt = 0; mt < groups8(l->m); ++mt) {
        unsigned rows = l->m - mt*8 < 8 ? l->m - mt*8 : 8;
        for (unsigned t = 0; t < nt; ++t, c += 8) {
            unsigned cols = l->n - t*8 < 8 ? l->n - t*8 : 8;
            int8_t *dst = out + mt*8*l->n + t*8;
            for (unsigned i = 0; i < rows; ++i, dst += l->n) {
                uint64_t word = ((const volatile uint64_t *)c)[i];
                if (cols == 8) memcpy(dst, &word, 8);
                else for (unsigned j = 0; j < cols; ++j) dst[j] = (int8_t)(word >> 8*j);
            }
        }
    }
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

/* Per-job mode selection: coefficient tables for VGU jobs, then EXT_CTRL with readback.
 * Raw jobs write the same register, so both modes cross the same CSR boundary. */
static int configure(const struct layer *l, int diagnostic, uint32_t *readback) {
    if (use_vgu(l)) {
        int rc = zb_npu_load_vgu_params(l->bias, l->m0, l->shift, l->n);
        if (rc) { g_detail = (uint32_t)rc; return ST_PARAM_LOAD; }
        if (diagnostic) {
            int32_t bias[ZB_VGU_MAX_CHANNELS];
            uint32_t m0[ZB_VGU_MAX_CHANNELS];
            uint8_t shift[ZB_VGU_MAX_CHANNELS];
            rc = zb_npu_read_vgu_params(bias, m0, shift, l->n);
            if (rc) { g_detail = (uint32_t)rc; return ST_PARAM_LOAD; }
            for (unsigned c = 0; c < l->n; ++c)
                if (bias[c] != l->bias[c] || m0[c] != l->m0[c] || shift[c] != l->shift[c]) {
                    g_detail = c;
                    return ST_PARAM_READBACK;
                }
        }
    }
    if (use_wg(l)) {
        int rc = zb_npu_set_wg_geom(l->hw, l->hw, l->cin, 1u);
        if (rc) { g_detail = (uint32_t)rc; return ST_WG_GEOM; }
    }
    if (use_pk(l)) {
        int rc = zb_npu_set_pk_geom(l->hw, l->hw, ZB_PK_OP_MAX2X2);
        if (rc) { g_detail = (uint32_t)rc; return ST_PK_GEOM; }
    }
    uint32_t want = h.options | job_mode_bits(l);
    uint32_t got = zb_npu_set_ext(false, want, false);
    if (got != want) { g_detail = got; return ST_MODE_READBACK; }
    if (readback) *readback = got;
    return ST_OK;
}

/* Diagnostic pass only: poison the C span and a guard band behind it before the job and check
 * the guard afterwards (VGU-P-03). Poisoned span bytes the NPU fails to write show up in the
 * exported span, which the host compares byte for byte. */
#define C_POISON 0x5Au
#define C_GUARD  0xA5u
static void poison_c(const struct layer *l) {
    uint8_t *c = zb_phys_ptr(ZB_DMA_C_BUF);
    memset(c, C_POISON, c_span(l));
    memset(c + c_span(l), C_GUARD, C_GUARD_BYTES);
}
static int guard_ok(const struct layer *l) {
    const uint8_t *g = (const uint8_t *)zb_phys_ptr(ZB_DMA_C_BUF) + c_span(l);
    for (unsigned i = 0; i < C_GUARD_BYTES; ++i)
        if (g[i] != C_GUARD) { g_detail = c_span(l) + i; return 0; }
    return 1;
}

static int infer(const int8_t *input, int diagnostic, int first) {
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
        int rc = configure(l, diagnostic, first ? &h.job_ext[j] : NULL);
        if (rc) return rc;
        t->cfg = zb_timer_ticks() - mark;
        mark = zb_timer_ticks();
        if (use_wg(l)) stage_compact_input(l, x);
        else pack_input(l, x);
        t->prep = zb_timer_ticks() - mark;
        if (diagnostic) poison_c(l);
        rc = zb_npu_profile_gemm(ZB_DMA_A_BUF, l->b_addr, ZB_DMA_C_BUF,
                                 l->m, l->n, l->k, &t->gemm);
        if (rc) { g_detail = (uint32_t)rc; return ST_JOB; }
        if (diagnostic && !guard_ok(l)) return ST_DMA_GUARD;
        mark = zb_timer_ticks();
        int8_t *out = activation[bank];
        if (use_pk(l)) {
            /* The C span is already the pooled NHWC tensor: no unpack, no ARM pool. */
        } else if (use_vgu(l)) {
            unpack_c8(l, out);
        } else {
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
        }
        uint64_t end = zb_timer_ticks();
        t->post = end - mark;
        if (!l->m0) s.e2e = end - begin;
        if (use_pk(l)) {
            /* PK-S-02: a WG consumer stages straight from C inside its prep timer (C-D8); any other
             * consumer (FC, non-WG conv) gets a cached copy charged to this layer's pool timer. */
            x = (const int8_t *)c;
            if (j + 1 == JOB_COUNT || !use_wg(&layers[j + 1])) {
                mark = zb_timer_ticks();
                copy_pooled(out, c_span(l));
                t->pool = zb_timer_ticks() - mark;
                x = out;
                bank ^= 1;
            }
            if (diagnostic) emit((const void *)c, c_span(l));
            continue;
        }
        if (diagnostic) {
            /* Raw jobs export the logical INT32 accumulator, VGU jobs the whole packed C span. */
            if (use_vgu(l)) emit(c, c_span(l));
            else emit(logical_acc, l->m*l->n*sizeof(int32_t));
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
    if (g_wg || g_pk) (void)zb_npu_set_ext(false, h.options, false);
    if (!diagnostic) emit(&s, sizeof(s));
    return ST_OK;
}

/* Prepare the identity header, validate the requested mode and load the model once. */
static int setup(unsigned count, unsigned request, uint8_t *output) {
    unsigned policy = request & ~(1u | WG_ON | PK_ON);
    if (policy != DMA_AUTO && policy != DMA_OFF && policy != DMA_ON) return ST_BAD_CONTROL;
    g_mode = request & 1u;
    g_wg   = (request & WG_ON) != 0u;
    g_pk   = (request & PK_ON) != 0u;
    if (g_pk && g_mode != MODE_VGU) return ST_BAD_CONTROL;   /* pooling needs the INT8 VGU output */
    zb_platform_early_init();
    if (zb_npu_init(false)) return ST_NPU_INIT;
    struct zb_npu_perf perf;
    memset(&h, 0, sizeof(h));
    h.magic = RUN_MAGIC;
    h.count = count;
    h.mode = g_mode;
    h.jobs = JOB_COUNT;
    zb_npu_read_perf(&perf);
    h.pl_hz = perf.pl_clk_hz;
    h.caps = (zb_npu_has_vgu() ? 1u : 0u) | (zb_npu_has_cnn_int8() ? 2u : 0u) |
             zb_npu_dma_opts_supported();
    bool has_pair = (h.caps & DMA_PAIR) == DMA_PAIR;
    if (policy == DMA_ON && !has_pair) { g_detail = h.caps; return ST_NO_DMA_PAIR; }
    if (g_wg && !zb_npu_has_wg()) { g_detail = zb_npu_wg_version(); return ST_NO_WG; }
    if (g_pk && !zb_npu_has_pk()) { g_detail = zb_npu_pk_cap(); return ST_NO_PK; }
    uint32_t selected = has_pair && policy != DMA_OFF ? DMA_PAIR : 0u;
    h.options = zb_npu_set_ext(false, selected, true);
    zb_npu_read_ident(&h.npu_id, &h.abi, &h.ext_id);
    memcpy(h.model_sha256, model_sha256, sizeof(h.model_sha256));
    memcpy(h.firmware_sha256, firmware_sha256, sizeof(h.firmware_sha256));
    if (h.options != selected || h.pl_hz != 100000000) { g_detail = h.options; return ST_EXT_STATE; }
    if (g_mode == MODE_VGU) {
        if (!zb_npu_has_vgu()) { g_detail = h.caps; return ST_NO_VGU; }
        for (unsigned j = 0; j < JOB_COUNT; ++j)
            if (layers[j].vgu && check_vgu_params(&layers[j])) { g_detail = j; return ST_BAD_PARAMS; }
    }
    uint64_t start = zb_timer_ticks();
    for (unsigned j = 0; j < JOB_COUNT; ++j) pack_weights(&layers[j]);
    h.load_ticks = zb_timer_ticks() - start;
    cursor = output;
    emit(&h, sizeof(h));
    return ST_OK;
}

/* Diagnostic record: a PK job has no unpooled tensor, so its packed span and convN.out are absent. */
static size_t diag_bytes(void) {
    size_t n = g_mode ? DIAG_BYTES_VGU : DIAG_BYTES_RAW;
    for (unsigned j = 0; j < JOB_COUNT; ++j) {
        const struct layer *l = &layers[j];
        if (use_pk(l)) n -= groups8(l->m) * groups8(l->n) * 64u + l->m * l->n;
    }
    return n;
}

static int run_all(const int8_t *inputs, unsigned count, int diagnostic, uint8_t *output,
                   uint32_t *image) {
    for (unsigned i = 0; i < count; ++i) {
        *image = i;
        int rc = infer(inputs + i*INPUT_BYTES, diagnostic, i == 0);
        if (rc) {
            zb_mailbox()->mismatches = g_detail;
            return rc;
        }
        zb_mailbox()->progress = i + 1;
    }
    /* job_ext is known only after image 0; rewrite the header in place. */
    memcpy(output, &h, sizeof(h));
    size_t size = cursor - output;
    if (size != sizeof(h) + count*(diagnostic ? diag_bytes() : sizeof(struct sample))) return ST_SIZE;
    return ST_OK;
}

/* Cached input and output ranges are disjoint from the ELF and DMA window. */
#define INPUT_BASE  UINT32_C(0x04000000)
#define OUTPUT_BASE UINT32_C(0x05000000)
#ifdef ZEDBOARD_HOST_EMULATION
static int8_t input_data[BOARD_COUNT * INPUT_BYTES];
static uint8_t result[sizeof(struct header) + DIAG_COUNT * DIAG_BYTES_RAW +
                      BOARD_COUNT * sizeof(struct sample)];
int main(int argc, char **argv) {
    if ((argc < 5 || argc > 8) || (strcmp(argv[1], "diagnostic") && strcmp(argv[1], "board")) ||
        (strcmp(argv[2], "raw") && strcmp(argv[2], "vgu"))) {
        fprintf(stderr, "usage: %s diagnostic|board raw|vgu INPUT OUTPUT [auto|on|off [wg_off|wg_on [pk_off|pk_on]]]\n", argv[0]);
        return ST_BAD_CONTROL;
    }
    int diagnostic = !strcmp(argv[1], "diagnostic");
    unsigned mode = strcmp(argv[2], "vgu") ? MODE_RAW : MODE_VGU;
    unsigned policy = DMA_AUTO;
    unsigned wg = WG_OFF, pk = PK_OFF;
    if (argc >= 6) {
        if (!strcmp(argv[5], "off")) policy = DMA_OFF;
        else if (!strcmp(argv[5], "on")) policy = DMA_ON;
        else if (strcmp(argv[5], "auto")) return ST_BAD_CONTROL;
    }
    if (argc == 8) {
        if (!strcmp(argv[7], "pk_on")) pk = PK_ON;
        else if (strcmp(argv[7], "pk_off")) return ST_BAD_CONTROL;
    }
    if (argc >= 7) {
        if (!strcmp(argv[6], "wg_on")) wg = WG_ON;
        else if (strcmp(argv[6], "wg_off")) return ST_BAD_CONTROL;
    }
    unsigned count = diagnostic ? DIAG_COUNT : BOARD_COUNT;
    FILE *file = fopen(argv[3], "rb");
    if (!file || fread(input_data, INPUT_BYTES, count, file) != count || fgetc(file) != EOF)
        return 3;
    fclose(file);
    uint32_t image = 0;
    int rc = setup(count, mode | policy | wg | pk, result);
    if (!rc) rc = run_all(input_data, count, diagnostic, result, &image);
    if (rc) {
        fprintf(stderr, "status=%d detail=0x%08x image=%u\n", rc, (unsigned)g_detail, (unsigned)image);
        return rc;
    }
    size_t size = cursor - result;
    file = fopen(argv[4], "wb");
    if (!file || fwrite(result, 1, size, file) != size || fclose(file)) return 8;
    fprintf(stderr, "status=0 bytes=%u\n", (unsigned)size);
    return 0;
}
#else
/* Control block written by the debugger before launch:
 *   [0] magic in, [1] diagnostic flag in, [2] result bytes out, [3] mode | DMA policy in,
 *   [4] status out, [5] detail out, [6] image index out. */
int main(void) {
    volatile uint32_t *ctl = (volatile uint32_t *)CONTROL_BASE;
    ctl[2] = 0;
    ctl[4] = ST_BAD_CONTROL;
    ctl[5] = 0;
    ctl[6] = 0;
    if (ctl[0] != RUN_MAGIC || ctl[1] > 1) return ST_BAD_CONTROL;
    int diagnostic = (int)ctl[1];
    unsigned count = diagnostic ? DIAG_COUNT : BOARD_COUNT;
    uint8_t *output = (uint8_t *)OUTPUT_BASE;
    uint32_t image = 0;
    int rc = setup(count, ctl[3], output);
    if (!rc) rc = run_all((const int8_t *)INPUT_BASE, count, diagnostic, output, &image);
    ctl[5] = g_detail;
    ctl[6] = image;
    if (rc) {
        ctl[4] = (uint32_t)rc;
        __asm__ volatile("dsb sy" ::: "memory");
        return rc;
    }
    size_t size = cursor - output;
    /* Export cached results to the debugger after the last measurement (L2 disabled). */
    for (uintptr_t addr = OUTPUT_BASE; addr < OUTPUT_BASE + size; addr += 32)
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 1" :: "r"(addr) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    ctl[4] = ST_OK;
    ctl[2] = size;
    __asm__ volatile("dsb sy" ::: "memory");
    return 0;
}
#endif
