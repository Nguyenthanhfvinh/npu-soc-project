#include "zedboard_npu_driver.h"
#include <stdarg.h>

#ifdef ZEDBOARD_HOST_EMULATION
/* =========================================================================
 * Host Emulation Backend (for instant PC/WSL bit-exact self-verification)
 * ========================================================================= */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "mnist_trained_data.h"

static uint8_t  g_sim_ddr[16 * 1024 * 1024] __attribute__((aligned(64)));
static bool     g_fused;
bool zb_npu_has_cnn_int8(void) { return true; }
/* VGU v1 emulation: EXT_CTRL bits 5/6 and the 32-channel coefficient tables of m_zed_ctrl_csr. */
static bool     g_vgu_hw = true;
static bool     g_vgu_en, g_vgu_relu;
/* WG v1 emulation: EXT_CTRL bit 7 and 0x2600..0x2608 registers. */
static bool     g_wg_hw = true;
static bool     g_wg_en = false;
static uint32_t g_wg_geom_sim = 0u;
static uint32_t g_wg_sts_sim = 0u;
static uint32_t g_ext_ctrl_sim;
static int32_t  g_vgu_bias[ZB_VGU_MAX_CHANNELS];
static uint32_t g_vgu_m0[ZB_VGU_MAX_CHANNELS];
static uint8_t  g_vgu_shift[ZB_VGU_MAX_CHANNELS];
bool zb_npu_has_vgu(void) { return g_vgu_hw; }
bool zb_npu_has_wg(void) { return g_wg_hw; }
uint32_t zb_npu_wg_version(void) { return g_wg_hw ? ZB_WG_CAP_V1 : 0u; }
void zb_host_set_vgu_present(bool present) {
    g_vgu_hw = present;
    if (!present) {
        g_vgu_en = g_vgu_relu = false;
        g_ext_ctrl_sim &= ~(ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU);
    }
}
void zb_host_set_wg_present(bool present) {
    g_wg_hw = present;
    if (!present) {
        g_wg_en = false;
        g_wg_geom_sim = 0u;
        g_wg_sts_sim = 0u;
        g_ext_ctrl_sim &= ~ZB_EXT_WG_EN;
    }
}
int zb_npu_set_wg_geom(uint32_t w, uint32_t h, uint32_t cin, uint32_t pad) {
    if (!g_wg_hw) return -95;
    if (w > 255u || h > 255u || cin > 255u || pad > 1u) return -22;
    g_wg_geom_sim = ZB_WG_PACK_GEOM(w, h, cin, pad);
    return 0;
}
int zb_npu_read_wg_geom(uint32_t *geom) {
    if (!geom) return -22;
    if (!g_wg_hw) return -95;
    *geom = g_wg_geom_sim;
    return 0;
}
int zb_npu_read_wg_status(uint32_t *reason) {
    if (!reason) return -22;
    if (!g_wg_hw) return -95;
    *reason = g_wg_sts_sim & 3u;
    return 0;
}
/* PK v1 emulation: EXT_CTRL bit 8 and 0x2700..0x2708 registers. */
static bool     g_pk_hw = true;
static bool     g_pk_en = false;
static uint32_t g_pk_geom_sim = 0u;
static uint32_t g_pk_sts_sim = 0u;
bool zb_npu_has_pk(void) { return g_pk_hw; }
uint32_t zb_npu_pk_cap(void) { return g_pk_hw ? ZB_PK_CAP_V1 : 0u; }
void zb_host_set_pk_present(bool present) {
    g_pk_hw = present;
    if (!present) {
        g_pk_en = false;
        g_pk_geom_sim = 0u;
        g_pk_sts_sim = 0u;
        g_ext_ctrl_sim &= ~ZB_EXT_PK_EN;
    }
}
int zb_npu_set_pk_geom(uint32_t wout, uint32_t hout, uint32_t op) {
    if (!g_pk_hw) return -95;
    if (wout > 255u || hout > 255u || op > 3u) return -22;
    g_pk_geom_sim = ZB_PK_PACK_GEOM(wout, hout, op);
    return 0;
}
int zb_npu_read_pk_geom(uint32_t *geom) {
    if (!geom) return -22;
    if (!g_pk_hw) return -95;
    *geom = g_pk_geom_sim;
    return 0;
}
int zb_npu_read_pk_status(uint32_t *reason) {
    if (!reason) return -22;
    if (!g_pk_hw) return -95;
    *reason = g_pk_sts_sim & 7u;
    return 0;
}
/* PK-V-01: first failing reason in priority order. */
static uint32_t pk_reject_reason(uint32_t m, uint32_t n) {
    uint32_t wout = g_pk_geom_sim & 0xFFu, hout = (g_pk_geom_sim >> 8) & 0xFFu;
    if (!g_vgu_en || (g_ext_ctrl_sim & ZB_EXT_CNN_INT8)) return ZB_PK_STS_MODE;
    if ((g_pk_geom_sim >> 16) & 3u) return ZB_PK_STS_OP;
    if ((wout & 1u) || (hout & 1u) || hout < 2u || wout < 8u || wout > 128u) return ZB_PK_STS_GEOM;
    if (hout * wout != m) return ZB_PK_STS_M_MISMATCH;
    if ((n & 7u) || n > 32u) return ZB_PK_STS_CHANNELS;
    return ZB_PK_STS_CLEAR;
}
void zb_npu_write_barrier(void) {
    __sync_synchronize();
}
static bool     g_a_bcast = false;
static bool     g_use_irq_sim = false;
static uint32_t g_irq_cnt_sim = 0;
static struct zb_npu_perf g_perf;

void *zb_phys_ptr(uint32_t phys_addr) {
    if (phys_addr < ZB_DMA_WINDOW_FIRST || phys_addr > ZB_DMA_WINDOW_LAST) {
        fprintf(stderr, "Bad DMA phys addr: 0x%08x\n", phys_addr);
        abort();
    }
    return &g_sim_ddr[phys_addr - ZB_DMA_WINDOW_FIRST];
}

volatile struct zb_jtag_mailbox *zb_mailbox(void) {
    return (volatile struct zb_jtag_mailbox *)zb_phys_ptr(ZB_JTAG_MAILBOX_ADDR);
}

void zb_platform_early_init(void) {
    memset((void *)zb_mailbox(), 0, sizeof(struct zb_jtag_mailbox));
    zb_mailbox()->magic = ZB_JTAG_MAILBOX_MAGIC;
    zb_mailbox()->state = 1u;
}

int zb_npu_init(bool use_gic_irq) {
    g_use_irq_sim = use_gic_irq;
    if (!use_gic_irq) {
        memset(&g_perf, 0, sizeof(g_perf));
        g_perf.pl_clk_hz = 100000000u;
        g_irq_cnt_sim = 0;
    }
    const char *no_vgu = getenv("ZB_HOST_NO_VGU");
    zb_host_set_vgu_present(!(no_vgu && no_vgu[0] == '1'));
    const char *no_wg = getenv("ZB_HOST_NO_WG");
    zb_host_set_wg_present(!(no_wg && no_wg[0] == '1'));
    const char *no_pk = getenv("ZB_HOST_NO_PK");
    zb_host_set_pk_present(!(no_pk && no_pk[0] == '1'));
    g_a_bcast = false;
    g_fused = false;
    g_vgu_en = g_vgu_relu = false;
    g_wg_en = false;
    g_wg_geom_sim = 0u;
    g_wg_sts_sim = 0u;
    g_pk_en = false;
    g_pk_geom_sim = 0u;
    g_pk_sts_sim = 0u;
    g_ext_ctrl_sim = 0u;
    return 0;
}

void zb_npu_read_ident(uint32_t *npu_id, uint32_t *abi_version, uint32_t *ext_id) {
    if (npu_id) *npu_id = NPU_ID_EXPECTED;
    if (abi_version) *abi_version = NPU_ABI_EXPECTED;
    if (ext_id) *ext_id = ZB_EXT_ID_EXPECTED;
}

int zb_npu_load_vgu_params(const int32_t *bias, const uint32_t *m0,
                           const uint8_t *shift, uint32_t channels) {
    if (!bias || !m0 || !shift || channels == 0u || channels > ZB_VGU_MAX_CHANNELS) return -22;
    if (!g_vgu_hw) return -95;
    for (uint32_t c = 0; c < channels; ++c) {
        g_vgu_bias[c] = bias[c];
        g_vgu_m0[c] = m0[c];
        g_vgu_shift[c] = shift[c];   /* register field [7:0] */
    }
    return 0;
}

int zb_npu_read_vgu_params(int32_t *bias, uint32_t *m0, uint8_t *shift, uint32_t channels) {
    if (!bias || !m0 || !shift || channels == 0u || channels > ZB_VGU_MAX_CHANNELS) return -22;
    if (!g_vgu_hw) return -95;
    for (uint32_t c = 0; c < channels; ++c) {
        bias[c] = g_vgu_bias[c];
        m0[c] = g_vgu_m0[c];
        shift[c] = g_vgu_shift[c];
    }
    return 0;
}

/* VGU-Q-05..10: exact acc + bias, exact 64-bit product, round half away from zero, one clamp. */
static uint8_t vgu_requant(int32_t acc, uint32_t c, bool relu) {
    int64_t sum = (int64_t)acc + g_vgu_bias[c];
    int64_t p = sum * (int64_t)g_vgu_m0[c];
    unsigned s = g_vgu_shift[c];
    int64_t half = INT64_C(1) << (s - 1u);
    int64_t r = p >= 0 ? (p + half) >> s : -((-p + half) >> s);
    int64_t lo = relu ? 0 : -128;
    if (r < lo) r = lo;
    if (r > 127) r = 127;
    return (uint8_t)(int8_t)r;
}

uint32_t zb_npu_irq_count(void) { return g_irq_cnt_sim; }
void zb_npu_test_set_irq_line(bool enabled) { (void)enabled; } /* no GIC in host emulation */

static uint32_t g_turbo_opts_sim = ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE;
uint32_t zb_npu_dma_opts_supported(void) { return ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE; }
void zb_npu_set_turbo_dma_opts(uint32_t opts) { g_turbo_opts_sim = opts & zb_npu_dma_opts_supported(); }
uint32_t zb_npu_turbo_dma_opts(void) { return g_turbo_opts_sim; }
uint32_t zb_npu_set_ext(bool a_broadcast, uint32_t dma_opts, bool clear_perf) {
    uint32_t vgu_bits = g_vgu_hw ? (dma_opts & (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU)) : 0u;
    uint32_t wg_bits  = g_wg_hw ? (dma_opts & ZB_EXT_WG_EN) : 0u;
    uint32_t pk_bits  = g_pk_hw ? (dma_opts & ZB_EXT_PK_EN) : 0u;
    g_a_bcast = a_broadcast;
    g_fused = (dma_opts & ZB_EXT_CNN_INT8) != 0u;
    g_vgu_en = (vgu_bits & ZB_EXT_VGU_EN) != 0u;
    g_vgu_relu = (vgu_bits & ZB_EXT_VGU_RELU) != 0u;
    g_wg_en = (wg_bits & ZB_EXT_WG_EN) != 0u;
    g_pk_en = pk_bits != 0u;
    if (clear_perf) {
        uint32_t hz = g_perf.pl_clk_hz;
        memset(&g_perf, 0, sizeof(g_perf));
        g_perf.pl_clk_hz = hz;
    }
    /* PERF_CLEAR (bit1) is write-only and reads back as 0. */
    g_ext_ctrl_sim = (a_broadcast ? 1u : 0u) |
                     (dma_opts & (zb_npu_dma_opts_supported() | ZB_EXT_CNN_INT8)) | vgu_bits | wg_bits | pk_bits;
    return g_ext_ctrl_sim;
}

uint32_t zb_npu_read_ext_ctrl(void) { return g_ext_ctrl_sim; }

void zb_npu_set_a_broadcast(bool enable, bool clear_perf) {
    (void)zb_npu_set_ext(enable, 0u, clear_perf);
}

/* Cycle-faithful behavioural model of our ZedBoard NPU packed layout (both ABI 1.0 & A-Broadcast) */
int zb_npu_run_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                    uint32_t m, uint32_t n, uint32_t k) {
    uint32_t mt = (m + 7u) / 8u;
    uint32_t nt = (n + 7u) / 8u;
    uint32_t q  = (k + 63u) / 64u;
    uint32_t a_tiles = g_a_bcast ? mt : (mt * nt);
    uint64_t a_span  = (uint64_t)a_tiles * q * 512u;
    uint64_t b_span  = (uint64_t)mt * nt * q * 512u;
    uint32_t wg_w = 0u, wg_h = 0u, wg_cin = 0u, wg_pad = 0u, wg_wout = 0u;
    g_wg_sts_sim = ZB_WG_STS_CLEAR;
    g_pk_sts_sim = ZB_PK_STS_CLEAR;
    /* Host-only fault injection: ZB_HOST_FAIL_JOB=<n> rejects the n-th job (1-based) as
     * DMA_ADDRESS_RANGE so callers can exercise their job-error handling. */
    static long fail_job = -1, job_index;
    if (fail_job < 0) {
        const char *env = getenv("ZB_HOST_FAIL_JOB");
        fail_job = env ? strtol(env, NULL, 10) : 0;
    }
    if (++job_index == fail_job) return -9;
    bool packed = g_fused || g_vgu_en;
    uint64_t c_span  = mt * nt * (packed ? UINT64_C(64) : UINT64_C(256));
    if (g_pk_en) {
        g_pk_sts_sim = pk_reject_reason(m, n);
        if (g_pk_sts_sim != ZB_PK_STS_CLEAR) return -1;
        c_span = (uint64_t)m * n / 4u;
    }
    if (g_wg_en) {
        wg_w   = g_wg_geom_sim & 0xFFu;
        wg_h   = (g_wg_geom_sim >> 8) & 0xFFu;
        wg_cin = (g_wg_geom_sim >> 16) & 0xFFu;
        wg_pad = (g_wg_geom_sim >> 24) & 1u;
        if (wg_h == 0u || wg_w == 0u || wg_cin == 0u ||
            (wg_pad ? (wg_h < 1u || wg_w < 8u) : (wg_h < 3u || wg_w < 10u))) {
            g_wg_sts_sim = ZB_WG_STS_EMPTY_OR_NARROW;
            return -1;
        }
        uint32_t wg_hout = wg_pad ? wg_h : (wg_h - 2u);
        wg_wout = wg_pad ? wg_w : (wg_w - 2u);
        if (((wg_w + 7u) / 8u) * ((wg_cin + 7u) / 8u) > 16u) {
            g_wg_sts_sim = ZB_WG_STS_ROW_CAP;
            return -1;
        }
        if (m != wg_hout * wg_wout || k != 9u * wg_cin) {
            g_wg_sts_sim = ZB_WG_STS_MK_MISMATCH;
            return -1;
        }
        a_span = (((uint64_t)wg_h * wg_w * wg_cin) + 7u) & ~UINT64_C(7);
    }
    if (g_fused && (m != 676u || n != 8u || k != 9u)) return -1;
    /* VGU-Q-13 / A-04: rejected in VAL1, before any DMA (ERROR_CODE 1 = BAD_DIM). */
    if (g_vgu_en) {
        if (g_fused || n > ZB_VGU_MAX_CHANNELS) return -1;
        for (uint32_t c = 0; c < n; ++c) {
            if (g_vgu_m0[c] < ZB_VGU_M0_MIN || g_vgu_m0[c] > ZB_VGU_M0_MAX ||
                g_vgu_shift[c] < ZB_VGU_SHIFT_MIN || g_vgu_shift[c] > ZB_VGU_SHIFT_MAX) return -1;
        }
    }

    /* Exact CSR overlap & window validation matching npu_csr.sv */
    if (m == 0 || m > 1024u || n == 0 || n > 256u || k == 0 || k > 4096u) return -1;
    if ((a_phys & 7u) || (b_phys & 7u) || (c_phys & 7u)) return -2;
    if ((a_phys <= b_phys + b_span - 1u && b_phys <= a_phys + a_span - 1u) ||
        (a_phys <= c_phys + c_span - 1u && c_phys <= a_phys + a_span - 1u) ||
        (b_phys <= c_phys + c_span - 1u && c_phys <= b_phys + b_span - 1u)) return -4;
    if (a_phys < ZB_DMA_WINDOW_FIRST || a_phys + a_span - 1u > ZB_DMA_WINDOW_LAST ||
        b_phys < ZB_DMA_WINDOW_FIRST || b_phys + b_span - 1u > ZB_DMA_WINDOW_LAST ||
        c_phys < ZB_DMA_WINDOW_FIRST || c_phys + c_span - 1u > ZB_DMA_WINDOW_LAST) return -9;

    const int8_t *a_buf = (const int8_t *)zb_phys_ptr(a_phys);
    const int8_t *b_buf = (const int8_t *)zb_phys_ptr(b_phys);
    int32_t      *c_buf = (int32_t *)zb_phys_ptr(c_phys);

    for (uint32_t mi = 0; mi < mt; ++mi) {
        for (uint32_t nj = 0; nj < nt; ++nj) {
            uint32_t tile = mi * nt + nj;
            int32_t acc[8][8] = {{0}};
            for (uint32_t c = 0; c < q; ++c) {
                uint32_t a_slot = g_a_bcast ? (mi * q + c) : (tile * q + c);
                uint32_t b_slot = tile * q + c;
                const int8_t *ap = a_buf + a_slot * 512u;
                const int8_t *bp = b_buf + b_slot * 512u;
                uint32_t valid_k = (k - c * 64u < 64u) ? (k - c * 64u) : 64u;
                for (uint32_t kk = 0; kk < valid_k; ++kk) {
                    uint32_t k_idx = c * 64u + kk;
                    uint32_t tap = g_wg_en ? (k_idx / wg_cin) : 0u;
                    uint32_t ci  = g_wg_en ? (k_idx % wg_cin) : 0u;
                    int32_t  kh  = (int32_t)(tap / 3u);
                    int32_t  kw  = (int32_t)(tap % 3u);
                    for (uint32_t r = 0; r < 8u; ++r) {
                        uint32_t row = mi * 8u + r;
                        if (row >= m) continue;
                        int32_t av;
                        if (g_wg_en) {
                            int32_t oh = (int32_t)(row / wg_wout);
                            int32_t ow = (int32_t)(row % wg_wout);
                            int32_t iy = oh + kh - (int32_t)wg_pad;
                            int32_t ix = ow + kw - (int32_t)wg_pad;
                            av = (iy >= 0 && iy < (int32_t)wg_h && ix >= 0 && ix < (int32_t)wg_w)
                                     ? (int32_t)a_buf[((uint32_t)iy * wg_w + (uint32_t)ix) * wg_cin + ci]
                                     : 0;
                        } else {
                            av = ap[kk * 8u + r];
                        }
                        for (uint32_t col = 0; col < 8u; ++col) {
                            if (nj * 8u + col >= n) continue;
                            int32_t bv = bp[kk * 8u + col];
                            acc[r][col] += av * bv;
                        }
                    }
                }
            }
            if (g_pk_en) {
                /* PK-T-02 / PK-L-01: 2x2 signed maximum in dense NHWC; padded rows are never used. */
                uint32_t wout = g_pk_geom_sim & 0xFFu;
                for (uint32_t r = 0; r < 8u && mi * 8u + r < m; ++r) {
                    uint32_t oh = (mi * 8u + r) / wout, ow = (mi * 8u + r) % wout;
                    for (uint32_t col = 0; col < 8u; ++col) {
                        uint32_t ch = nj * 8u + col;
                        int8_t v = (int8_t)vgu_requant(acc[r][col], ch, g_vgu_relu);
                        int8_t *p = (int8_t *)c_buf + ((oh / 2u) * (wout / 2u) + ow / 2u) * n + ch;
                        if (!((oh | ow) & 1u) || v > *p) *p = v;
                    }
                }
            } else if (g_vgu_en) {
                /* VGU-L-07 tile-packed 64 B; padded rows and columns are exactly 0 (VGU-T-03). */
                uint8_t *out = (uint8_t *)c_buf + tile * 64u;
                for (uint32_t r = 0; r < 8u; ++r) {
                    for (uint32_t col = 0; col < 8u; ++col) {
                        uint32_t ch = nj * 8u + col;
                        bool pad = mi * 8u + r >= m || ch >= n;
                        out[r*8u + col] = pad ? 0u : vgu_requant(acc[r][col], ch, g_vgu_relu);
                    }
                }
            } else if (g_fused) {
                uint8_t *packed = (uint8_t *)c_buf + tile * 64u;
                for (uint32_t r = 0; r < 8u; ++r) {
                    for (uint32_t col = 0; col < 8u; ++col) {
                        int64_t x = ((int64_t)acc[r][col] + CNN_CONV_B[col]) * CNN_REQ_M0;
                        int64_t y = x > 0 ? (x + (INT64_C(1) << (CNN_REQ_S-1))) >> CNN_REQ_S : 0;
                        packed[r*8u + col] = mi*8u+r < m ? (uint8_t)(y > 127 ? 127 : y) : 0;
                    }
                }
            } else {
                memcpy(c_buf + tile * 64u, acc, sizeof(acc));
            }
        }
    }

    uint32_t tiles = mt * nt;
    uint32_t comp = tiles * q * 80u;
    uint32_t rd   = tiles * q * 136u;
    uint32_t ovl  = (q > 1u) ? (tiles * (q - 1u) * 76u) : 0u;
    uint32_t tot  = rd + comp - ovl + tiles * 68u;
    g_perf.last_total_cyc   = tot;
    g_perf.last_comp_cyc    = comp;
    g_perf.last_dma_rd_cyc  = rd;
    g_perf.last_dma_wr_cyc  = tiles * (packed ? 9u : 36u);
    g_perf.last_overlap_cyc = ovl;
    g_perf.sum_total_cyc   += tot;
    g_perf.sum_comp_cyc    += comp;
    g_perf.sum_dma_rd_cyc  += rd;
    g_perf.sum_overlap_cyc += ovl;
    if (g_use_irq_sim) ++g_irq_cnt_sim;
    return 0;
}

void zb_npu_read_perf(struct zb_npu_perf *out) { *out = g_perf; }
int zb_npu_profile_gemm(uint32_t a, uint32_t b, uint32_t c,
                        uint32_t m, uint32_t n, uint32_t k, uint64_t *ticks) {
    if (!ticks || g_use_irq_sim) return -22;
    uint64_t start = zb_timer_ticks();
    int rc = zb_npu_run_gemm(a, b, c, m, n, k);
    *ticks = zb_timer_ticks() - start;
    return rc;
}
bool zb_npu_drain_hp0(void) { return true; }
void zb_npu_set_aux_irq_handler(void (*handler)(void)) { (void)handler; } /* no IRQs in host emulation */

uint64_t zb_timer_ticks(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * UINT64_C(333333333) + (uint64_t)ts.tv_nsec / 3u;
}

uint64_t zb_ticks_to_us_x100(uint64_t ticks) {
    return (ticks * UINT64_C(300)) / UINT64_C(1000);
}

void zb_uart_puts(const char *s) { fputs(s, stdout); }
void zb_uart_flush(void) { fflush(stdout); }

void zb_uart_printf(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
}

#else
/* =========================================================================
 * Hardware-Hardened ZedBoard Zynq-7020 Bare-Metal ARM Cortex-A9 Driver
 * Direct hardware support for:
 *   - Zynq PS UART1      @ 0xE0001000 (MIO 48..49, 50 MHz refclk -> 115200 8N1)
 *   - Zynq S_AXI_HP0 AFI @ 0xF8008000 (Write-FIFO commit drain verification)
 *   - ARM Global Timer   @ 0xF8F00200 (PERIPHCLK = CPU_3x2x = 333.333 MHz)
 *   - ARM ScuGIC         @ 0xF8F00100 / 0xF8F01000 (IRQ_F2P[0] = ID 61, High-Level)
 *   - PL NPU Subsystem   @ 0x43C00000 (ABI 1.0 + Isolation + ZED1 PerfCounters)
 * ========================================================================= */

/* Zynq PS UART1 Registers (UG585 Appendix B.33) */
#define ZYNQ_UART1_BASE           UINT32_C(0xE0001000)
#define ZYNQ_UART_CR_OFFSET       UINT32_C(0x00)
#define ZYNQ_UART_MR_OFFSET       UINT32_C(0x04)
#define ZYNQ_UART_IDR_OFFSET      UINT32_C(0x0C)
#define ZYNQ_UART_ISR_OFFSET      UINT32_C(0x14)
#define ZYNQ_UART_BAUDGEN_OFFSET  UINT32_C(0x18)
#define ZYNQ_UART_SR_OFFSET       UINT32_C(0x2C)
#define ZYNQ_UART_FIFO_OFFSET     UINT32_C(0x30)
#define ZYNQ_UART_BAUDDIV_OFFSET  UINT32_C(0x34)
#define ZYNQ_UART_SR_TXEMPTY      UINT32_C(1u << 3)
#define ZYNQ_UART_SR_TXFULL       UINT32_C(1u << 4)
#define ZYNQ_UART_SR_TACTIVE      UINT32_C(1u << 11)

/* Zynq S_AXI_HP0 AFI Write FIFO & Outstanding Write Command Registers (UG585 Appendix B.3, axi_hp0 @ 0xF8008000):
 * - Offset 0x20 (AFI_WRDATAFIFO_LEVEL): bits [7:0] = current 64-bit occupancy of the HP0 Write Data FIFO
 * - Offset 0x24 (AFI_WRDEBUG):          bits [4:1] = OutWriteCommands in flight between AFI and SAM/DDRI
 * Note: Offset 0x1C is AFI_WRQOS (static QoS), NOT write buffer occupancy!
 * Reading AFI registers requires SLCR.FPGA_RST_CTRL (0xF8000240) bit [0] (FPGA0_OUT_RST) == 0.
 */
#define ZYNQ_SLCR_FPGA_RST_CTRL       UINT32_C(0xF8000240)
#define ZYNQ_AFI_HP0_WRDATAFIFO_LEVEL UINT32_C(0xF8008020)
#define ZYNQ_AFI_HP0_WRDEBUG          UINT32_C(0xF8008024)

/* ARM Cortex-A9 MPCore Global Timer & ScuGIC */
#define ARM_GTIMER_BASE           UINT32_C(0xF8F00200)
#define ARM_GTIMER_CNT_LO         UINT32_C(0x00)
#define ARM_GTIMER_CNT_HI         UINT32_C(0x04)
#define ARM_GTIMER_CTRL           UINT32_C(0x08)
#define ARM_GTIMER_ISR            UINT32_C(0x0C)   /* bit0 event flag, write 1 to clear */
#define ARM_GTIMER_CMP_LO         UINT32_C(0x10)
#define ARM_GTIMER_CMP_HI         UINT32_C(0x14)
#define ARM_GTIMER_CTRL_COMP_EN   UINT32_C(1u << 1)
#define ARM_GTIMER_CTRL_IRQ_EN    UINT32_C(1u << 2)
#define ARM_GTIMER_CTRL_AUTO_INC  UINT32_C(1u << 3)
#define ARM_GTIMER_IRQ_ID         UINT32_C(27)     /* Global Timer PPI, banked per CPU */

#define ARM_GICC_BASE             UINT32_C(0xF8F00100)
#define ARM_GICD_BASE             UINT32_C(0xF8F01000)
#define ZYNQ_NPU_IRQ_ID           UINT32_C(61)

/* 2.0 second hardware job timeout at 333.333 MHz PERIPHCLK */
#define ZB_JOB_TIMEOUT_TICKS      UINT64_C(666666666)

static volatile bool     g_use_irq      = false;
static volatile bool     g_irq_fired    = false;
static volatile uint32_t g_irq_err_code = 0u;
static volatile uint32_t g_irq_count    = 0u;
static volatile bool     g_irq_timeout  = false;   /* set by the Global Timer wake-up IRQ (ID 27) */

static inline void mmio_wr32(uint32_t addr, uint32_t val) {
    *(volatile uint32_t *)(uintptr_t)addr = val;
}
static inline uint32_t mmio_rd32(uint32_t addr) {
    return *(volatile const uint32_t *)(uintptr_t)addr;
}
static inline void arm_dsb(void) {
    __asm__ __volatile__("dsb sy" ::: "memory");
}

volatile struct zb_jtag_mailbox *zb_mailbox(void) {
    return (volatile struct zb_jtag_mailbox *)(uintptr_t)ZB_JTAG_MAILBOX_ADDR;
}

/* Explicit UART1 initialization for JTAG bare-metal boot without FSBL:
 * ZedBoard preset sets PCW_UART_PERIPHERAL_FREQMHZ = 50.000 MHz on MIO 48..49:
 * Baud = 50,000,000 / (62 * (6 + 1)) = 115,207.37 Hz (+0.006% error), 8N1.
 */
static void zb_uart1_hw_init(void) {
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_IDR_OFFSET, 0xFFFFFFFFu);
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_CR_OFFSET, 0x00000128u); /* STOPBRK | TXDIS | RXDIS */
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_MR_OFFSET, 0x00000020u); /* Normal, 8-bit, No parity, 1 stop */
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_BAUDGEN_OFFSET, 62u);
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_BAUDDIV_OFFSET, 6u);
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_CR_OFFSET, 0x0000012Bu); /* Assert TXRST | RXRST */
    for (uint32_t spin = 0; spin < 100000u; ++spin) {
        if ((mmio_rd32(ZYNQ_UART1_BASE + ZYNQ_UART_CR_OFFSET) & 0x03u) == 0u) break;
    }
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_ISR_OFFSET, 0xFFFFFFFFu);
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_CR_OFFSET, 0x00000114u); /* STOPBRK | TXEN | RXEN */
    arm_dsb();
}

void zb_platform_early_init(void) {
    /* Start ARM Global Timer (333.333 MHz) and initialize UART1 + JTAG Mailbox */
    mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL, 1u);
    zb_uart1_hw_init();

    volatile uint32_t *mb_words = (volatile uint32_t *)(uintptr_t)ZB_JTAG_MAILBOX_ADDR;
    for (uint32_t i = 0; i < sizeof(struct zb_jtag_mailbox) / sizeof(uint32_t); ++i) {
        mb_words[i] = 0u;
    }
    zb_mailbox()->magic = ZB_JTAG_MAILBOX_MAGIC;
    zb_mailbox()->state = 1u;
    zb_mailbox()->stage = 1u;
    arm_dsb();
}

/* Wait until S_AXI_HP0 Write Data FIFO (0xF8008020[7:0]) AND in-flight AFI->SAM/DDRI write
 * commands (0xF8008024[4:1] OutWriteCommands) have completely drained to 0, then issue DSB+ISB
 * so Cortex-A9 cannot hoist subsequent Normal Non-Cacheable DDR3 loads ahead of this Strongly-Ordered check.
 */
static bool drain_hp0_wbufs(void) {
    arm_dsb();
    if ((mmio_rd32(ZYNQ_SLCR_FPGA_RST_CTRL) & 1u) != 0u) {
        return false;
    }
    uint64_t deadline = zb_timer_ticks() + ZB_JOB_TIMEOUT_TICKS;
    for (;;) {
        uint32_t fifo_lvl = mmio_rd32(ZYNQ_AFI_HP0_WRDATAFIFO_LEVEL) & 0xFFu;
        uint32_t out_cmds = mmio_rd32(ZYNQ_AFI_HP0_WRDEBUG) & 0x1Eu;
        if (fifo_lvl == 0u && out_cmds == 0u) {
            __asm__ __volatile__("dsb sy\n\tisb sy" ::: "memory");
            return true;
        }
        if (zb_timer_ticks() > deadline) {
            return false;
        }
    }
}

bool zb_npu_drain_hp0(void) { return drain_hp0_wbufs(); }

static void (*volatile g_aux_irq_handler)(void) = 0;
void zb_npu_set_aux_irq_handler(void (*handler)(void)) {
    g_aux_irq_handler = handler;
    arm_dsb();
}

/* IRQ handler invoked from 8-byte aligned _irq_trampoline in boot_a9.S */
void zb_c_irq_handler(void) {
    uint32_t iar = mmio_rd32(ARM_GICC_BASE + 0x0Cu);
    uint32_t irq_id = iar & 0x3FFu;
    if (irq_id == ZYNQ_NPU_IRQ_ID) {
        /* SPI 61 is shared with the Tensor Move Engine: let its handler acknowledge its own source. */
        void (*aux)(void) = g_aux_irq_handler;
        if (aux) aux();
        uint32_t pend = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS);
        if (pend != 0u) {
            /* Capture ERROR_CODE BEFORE W1C clearing IRQ_STATUS (since W1C resets err_q to 0!) */
            if (pend & 2u) {
                g_irq_err_code = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ERROR_CODE);
                if (g_irq_err_code == 0u) g_irq_err_code = 99u;
            }
            mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS, pend);
            g_irq_count = g_irq_count + 1u;
            g_irq_fired = true;   /* only a real NPU completion wakes zb_npu_run_gemm() */
        }
        (void)mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS); /* Flush AXI GP0 posted write before EOIR */
        arm_dsb();
    } else if (irq_id == ARM_GTIMER_IRQ_ID) {
        /* Job deadline reached while waiting in WFI: disarm the comparator and report timeout. */
        uint32_t ctrl = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL);
        mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL, ctrl & ~(ARM_GTIMER_CTRL_COMP_EN | ARM_GTIMER_CTRL_IRQ_EN));
        mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_ISR, 1u);
        arm_dsb();
        g_irq_timeout = true;
    }
    if (irq_id < 1020u) {
        mmio_wr32(ARM_GICC_BASE + 0x10u, iar); /* EOIR */
        arm_dsb();
    }
}

/* Diagnostic CPU Exception Reporter invoked from boot_a9.S fault vectors */
void zb_c_fault_handler(uint32_t exc_type, uint32_t fault_pc) {
    uint32_t dfsr = 0, dfar = 0, ifsr = 0, ifar = 0;
    __asm__ __volatile__("mrc p15, 0, %0, c5, c0, 0" : "=r"(dfsr));
    __asm__ __volatile__("mrc p15, 0, %0, c6, c0, 0" : "=r"(dfar));
    __asm__ __volatile__("mrc p15, 0, %0, c5, c0, 1" : "=r"(ifsr));
    __asm__ __volatile__("mrc p15, 0, %0, c6, c0, 2" : "=r"(ifar));

    volatile struct zb_jtag_mailbox *mb = zb_mailbox();
    mb->magic     = ZB_JTAG_MAILBOX_MAGIC;
    mb->state     = 0xDEADu;
    mb->progress  = exc_type;
    mb->fault_pc  = fault_pc;
    mb->fault_fsr = (exc_type == 3u) ? ifsr : dfsr;
    mb->fault_far = (exc_type == 3u) ? ifar : dfar;
    arm_dsb();

    zb_uart1_hw_init();
    zb_uart_printf("\n!!! CPU EXCEPTION (type=%u) at PC=0x%08x | DFSR=0x%08x DFAR=0x%08x | IFSR=0x%08x IFAR=0x%08x !!!\n",
                   exc_type, fault_pc, dfsr, dfar, ifsr, ifar);
    zb_uart_flush();
    extern void _zb_jtag_done(void);
    _zb_jtag_done();
    for (;;) {
        __asm__ __volatile__("wfe");
    }
}

static void gic_enable_npu_irq(void) {
    __asm__ __volatile__("cpsid i" ::: "memory");
    mmio_wr32(ARM_GICD_BASE + 0x000u, 0u);
    mmio_wr32(ARM_GICC_BASE + 0x000u, 0u);

    /* Clear any stale NPU pending interrupt before enabling GIC SPI 61 */
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS, 3u);
    (void)mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS);

    /* Configure ID 61 in GICD_ICFGR3 (0xC0C, bits [27:26] = 0b01 Active-HIGH level-sensitive) */
    uint32_t icfgr_reg   = ARM_GICD_BASE + 0xC00u + ((ZYNQ_NPU_IRQ_ID / 16u) * 4u);
    uint32_t icfgr_shift = (ZYNQ_NPU_IRQ_ID % 16u) * 2u;
    uint32_t icfgr_val   = mmio_rd32(icfgr_reg) & ~(3u << icfgr_shift);
    mmio_wr32(icfgr_reg, icfgr_val | (1u << icfgr_shift));

    /* Clear any stale GIC distributor pending state in ICPENDR1 */
    mmio_wr32(ARM_GICD_BASE + 0x284u, UINT32_C(1) << (ZYNQ_NPU_IRQ_ID - 32u));

    /* Priority = 0xA0, Target = CPU0 (0x01) for ID 61 */
    uint32_t ipriority_reg = ARM_GICD_BASE + 0x400u + (ZYNQ_NPU_IRQ_ID & ~3u);
    uint32_t shift = (ZYNQ_NPU_IRQ_ID & 3u) * 8u;
    mmio_wr32(ipriority_reg, (mmio_rd32(ipriority_reg) & ~(0xFFu << shift)) | (0xA0u << shift));

    uint32_t itargets_reg = ARM_GICD_BASE + 0x800u + (ZYNQ_NPU_IRQ_ID & ~3u);
    mmio_wr32(itargets_reg, (mmio_rd32(itargets_reg) & ~(0xFFu << shift)) | (0x01u << shift));

    /* Enable ID 61 in ISENABLER1 (61 / 32 = 1, bit 29) */
    mmio_wr32(ARM_GICD_BASE + 0x104u, UINT32_C(1) << (ZYNQ_NPU_IRQ_ID - 32u));

    /* Global Timer PPI 27 = job-timeout wake-up source for the WFI wait (banked, CPU0 only).
     * Comparator stays disarmed until zb_npu_run_gemm() arms it. */
    {
        uint32_t ctrl = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL);
        mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL,
                  ctrl & ~(ARM_GTIMER_CTRL_COMP_EN | ARM_GTIMER_CTRL_IRQ_EN | ARM_GTIMER_CTRL_AUTO_INC));
        mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_ISR, 1u);
        uint32_t gt_prio_reg = ARM_GICD_BASE + 0x400u + (ARM_GTIMER_IRQ_ID & ~3u);
        uint32_t gt_shift    = (ARM_GTIMER_IRQ_ID & 3u) * 8u;
        mmio_wr32(gt_prio_reg, (mmio_rd32(gt_prio_reg) & ~(0xFFu << gt_shift)) | (0xA0u << gt_shift));
        mmio_wr32(ARM_GICD_BASE + 0x180u, UINT32_C(1) << ARM_GTIMER_IRQ_ID); /* ICENABLER0: clear stale */
        mmio_wr32(ARM_GICD_BASE + 0x280u, UINT32_C(1) << ARM_GTIMER_IRQ_ID); /* ICPENDR0 */
        mmio_wr32(ARM_GICD_BASE + 0x100u, UINT32_C(1) << ARM_GTIMER_IRQ_ID); /* ISENABLER0 */
    }

    mmio_wr32(ARM_GICC_BASE + 0x004u, 0xF0u); /* PMR */
    mmio_wr32(ARM_GICD_BASE + 0x000u, 1u);
    mmio_wr32(ARM_GICC_BASE + 0x000u, 1u);
    arm_dsb();
    __asm__ __volatile__("cpsie i\n\tisb sy" ::: "memory");
}

uint32_t zb_npu_irq_count(void) { return g_irq_count; }

void zb_npu_test_set_irq_line(bool enabled) {
    const uint32_t bit = UINT32_C(1) << (ZYNQ_NPU_IRQ_ID - 32u);
    if (enabled) {
        mmio_wr32(ARM_GICD_BASE + 0x284u, bit); /* ICPENDR1: drop stale pending state */
        mmio_wr32(ARM_GICD_BASE + 0x104u, bit); /* ISENABLER1 */
    } else {
        mmio_wr32(ARM_GICD_BASE + 0x184u, bit); /* ICENABLER1 */
    }
    arm_dsb();
}

static bool g_cnn_int8_hw;
bool zb_npu_has_cnn_int8(void) { return g_cnn_int8_hw; }
static bool g_vgu_hw;
bool zb_npu_has_vgu(void) { return g_vgu_hw; }
static bool g_wg_hw;
static uint32_t g_wg_ver;
bool zb_npu_has_wg(void) { return g_wg_hw; }
uint32_t zb_npu_wg_version(void) { return g_wg_ver; }
void zb_npu_write_barrier(void) { arm_dsb(); }
static uint32_t g_pk_cap;               /* PK_CAP of a supported pool/pack unit, else 0 */
bool zb_npu_has_pk(void) { return g_pk_cap == ZB_PK_CAP_V1; }
uint32_t zb_npu_pk_cap(void) { return g_pk_cap; }
/* PK-I-01: idle enable-bit probe with every other option preserved; PK_CAP only if it sticks. */
static void pk_probe(void) {
    uint32_t saved = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, saved | ZB_EXT_PK_EN);
    uint32_t probed = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, saved);
    arm_dsb();
    g_pk_cap = (probed & ZB_EXT_PK_EN) ? mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_PK_CAP) : 0u;
}
static uint32_t g_dma_opts_hw = 0u;     /* ZB_EXT_OPT_* implemented by the bitstream (probed) */
static uint32_t g_turbo_dma_opts = 0u;  /* ZB_EXT_OPT_* applied on the Turbo path */

int zb_npu_init(bool use_gic_irq) {
    /* Ensure ARM Global Timer is enabled */
    mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL, 1u);

    /* Verify hardware IDs across M_AXI_GP0 */
    if (mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ID) != NPU_ID_EXPECTED) return -1;
    if (mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ABI_VERSION) != NPU_ABI_EXPECTED) return -2;
    if (mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_ID) != ZB_EXT_ID_EXPECTED) return -3;

    /* Cleanly return NPU CSR state machine to IDLE if a prior run left DONE/ERROR/BUSY */
    uint32_t st = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_STATUS);
    if (st != NPU_STATUS_IDLE) {
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS, 3u);
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_REJECT_STATUS, 1u);
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_CONTROL, NPU_CTRL_SOFT_RESET);
        arm_dsb();
        for (uint32_t spin = 0; spin < 10000u; ++spin) {
            if (mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_STATUS) == NPU_STATUS_IDLE) break;
        }
    }

    g_use_irq = use_gic_irq;
    if (use_gic_irq) {
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_ENABLE, 3u);
        gic_enable_npu_irq();
    } else {
        __asm__ __volatile__("cpsid i" ::: "memory");
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_ENABLE, 0u);
        arm_dsb();
    }
    /* Feature probe: unimplemented EXT_CTRL bits are reserved and read back as 0 (v1 bitstream:
     * bits 2/3; pre-VGU bitstream: bits 5/6; pre-WG bitstream: bit 7). Save/restore existing
     * extension bits around probing; read WG_CAP only if the WG enable bit probes writable (B-D9). */
    uint32_t saved_ext = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE | ZB_EXT_CNN_INT8 |
                                            ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU);
    uint32_t probed = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    g_cnn_int8_hw = (probed & ZB_EXT_CNN_INT8) != 0u;
    g_vgu_hw = (probed & (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU)) == (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU);
    g_dma_opts_hw = probed & (ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, saved_ext | ZB_EXT_WG_EN);
    uint32_t wg_probed = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, saved_ext);
    arm_dsb();
    if ((wg_probed & ZB_EXT_WG_EN) != 0u) {
        g_wg_ver = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_WG_CAP) & 0xFFu;
        g_wg_hw  = (g_wg_ver == ZB_WG_CAP_V1);
    } else {
        g_wg_ver = 0u;
        g_wg_hw  = false;
    }
    pk_probe();
    if (!use_gic_irq) g_turbo_dma_opts = g_dma_opts_hw;
    zb_npu_set_a_broadcast(false, !use_gic_irq);
    return 0;
}


uint32_t zb_npu_dma_opts_supported(void) { return g_dma_opts_hw; }
void zb_npu_set_turbo_dma_opts(uint32_t opts) { g_turbo_dma_opts = opts & g_dma_opts_hw; }
uint32_t zb_npu_turbo_dma_opts(void) { return g_turbo_dma_opts; }

uint32_t zb_npu_set_ext(bool a_broadcast, uint32_t dma_opts, bool clear_perf) {
    uint32_t v = (a_broadcast ? 1u : 0u) | (clear_perf ? 2u : 0u) |
                 (dma_opts & g_dma_opts_hw) | (g_cnn_int8_hw ? dma_opts & ZB_EXT_CNN_INT8 : 0u) |
                 (g_vgu_hw ? dma_opts & (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU) : 0u) |
                 (g_wg_hw ? dma_opts & ZB_EXT_WG_EN : 0u) |
                 (zb_npu_has_pk() ? dma_opts & ZB_EXT_PK_EN : 0u);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL, v);
    uint32_t readback = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL);
    arm_dsb();
    return readback;
}

int zb_npu_set_wg_geom(uint32_t w, uint32_t h, uint32_t cin, uint32_t pad) {
    if (!g_wg_hw) return -95;
    if (w > 255u || h > 255u || cin > 255u || pad > 1u) return -22;
    uint32_t val = ZB_WG_PACK_GEOM(w, h, cin, pad);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_WG_GEOM, val);
    uint32_t rb = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_WG_GEOM);
    arm_dsb();
    return (rb == val) ? 0 : -5;
}

int zb_npu_read_wg_geom(uint32_t *geom) {
    if (!geom) return -22;
    if (!g_wg_hw) return -95;
    *geom = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_WG_GEOM);
    return 0;
}

int zb_npu_read_wg_status(uint32_t *reason) {
    if (!reason) return -22;
    if (!g_wg_hw) return -95;
    *reason = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_WG_STS) & 3u;
    return 0;
}

int zb_npu_set_pk_geom(uint32_t wout, uint32_t hout, uint32_t op) {
    if (!zb_npu_has_pk()) return -95;
    if (wout > 255u || hout > 255u || op > 3u) return -22;
    uint32_t val = ZB_PK_PACK_GEOM(wout, hout, op);
    mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_PK_GEOM, val);
    uint32_t rb = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_PK_GEOM);
    arm_dsb();
    return (rb == val) ? 0 : -5;
}

int zb_npu_read_pk_geom(uint32_t *geom) {
    if (!geom) return -22;
    if (!zb_npu_has_pk()) return -95;
    *geom = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_PK_GEOM);
    return 0;
}

int zb_npu_read_pk_status(uint32_t *reason) {
    if (!reason) return -22;
    if (!zb_npu_has_pk()) return -95;
    *reason = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_PK_STS) & 7u;
    return 0;
}

uint32_t zb_npu_read_ext_ctrl(void) { return mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_CTRL); }

void zb_npu_read_ident(uint32_t *npu_id, uint32_t *abi_version, uint32_t *ext_id) {
    if (npu_id) *npu_id = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ID);
    if (abi_version) *abi_version = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ABI_VERSION);
    if (ext_id) *ext_id = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_ID);
}

int zb_npu_load_vgu_params(const int32_t *bias, const uint32_t *m0,
                           const uint8_t *shift, uint32_t channels) {
    if (!bias || !m0 || !shift || channels == 0u || channels > ZB_VGU_MAX_CHANNELS) return -22;
    if (!g_vgu_hw) return -95;   /* a pre-VGU bitstream answers SLVERR on 0x2400..0x257C */
    for (uint32_t c = 0; c < channels; ++c) {
        mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_BIAS_BASE + 4u*c, (uint32_t)bias[c]);
        mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_M0_BASE + 4u*c, m0[c]);
        mmio_wr32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_SHIFT_BASE + 4u*c, shift[c]);
    }
    arm_dsb();
    return 0;
}

int zb_npu_read_vgu_params(int32_t *bias, uint32_t *m0, uint8_t *shift, uint32_t channels) {
    if (!bias || !m0 || !shift || channels == 0u || channels > ZB_VGU_MAX_CHANNELS) return -22;
    if (!g_vgu_hw) return -95;
    for (uint32_t c = 0; c < channels; ++c) {
        bias[c] = (int32_t)mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_BIAS_BASE + 4u*c);
        m0[c] = mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_M0_BASE + 4u*c);
        shift[c] = (uint8_t)mmio_rd32(ZB_NPU_EXT_BASE + ZB_EXT_VGU_SHIFT_BASE + 4u*c);
    }
    return 0;
}

void zb_npu_set_a_broadcast(bool enable, bool clear_perf) {
    /* Standard ABI 1.0 path (enable=false) never uses the v2 DMA options. */
    (void)zb_npu_set_ext(enable, enable ? g_turbo_dma_opts : 0u, clear_perf);
}

static int submit_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                       uint32_t m, uint32_t n, uint32_t k, uint64_t *ticks) {
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_A_LO, a_phys);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_A_HI, 0u);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_B_LO, b_phys);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_B_HI, 0u);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_C_LO, c_phys);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_C_HI, 0u);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_M, m);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_N, n);
    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_K, k);

    if (g_use_irq) {
        /* Race-free ARMv7-A WFI synchronization:
         * Mask CPSR.I BEFORE firing START; WFI wakes immediately whenever GIC asserts nIRQ
         * even while CPSR.I=1, then briefly unmask across ISB to execute zb_c_irq_handler. */
        __asm__ __volatile__("cpsid i" ::: "memory");
        g_irq_fired    = false;
        g_irq_timeout  = false;
        g_irq_err_code = 0u;
        /* Arm the Global Timer comparator as a WFI wake-up at the job deadline, so a lost
         * NPU interrupt ends in -110 instead of an endless WFI (V0 driver timeout requirement). */
        const uint64_t deadline = zb_timer_ticks() + ZB_JOB_TIMEOUT_TICKS;
        {
            uint32_t ctrl = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL) &
                            ~(ARM_GTIMER_CTRL_COMP_EN | ARM_GTIMER_CTRL_IRQ_EN | ARM_GTIMER_CTRL_AUTO_INC);
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL, ctrl);
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_ISR, 1u);
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CMP_LO, (uint32_t)deadline);
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CMP_HI, (uint32_t)(deadline >> 32));
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL,
                      ctrl | ARM_GTIMER_CTRL_COMP_EN | ARM_GTIMER_CTRL_IRQ_EN);
        }
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_ENABLE, 3u);
        arm_dsb();
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_CONTROL, NPU_CTRL_START);
        arm_dsb();

        while (!g_irq_fired && !g_irq_timeout && zb_timer_ticks() <= deadline) {
            __asm__ __volatile__(
                "dsb sy\n\t"
                "wfi\n\t"
                "cpsie i\n\t"
                "isb sy\n\t"
                "cpsid i\n\t"
                ::: "memory"
            );
        }
        {
            uint32_t ctrl = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL);
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_CTRL,
                      ctrl & ~(ARM_GTIMER_CTRL_COMP_EN | ARM_GTIMER_CTRL_IRQ_EN));
            mmio_wr32(ARM_GTIMER_BASE + ARM_GTIMER_ISR, 1u);
            arm_dsb();
        }
        __asm__ __volatile__("cpsie i\n\tisb sy" ::: "memory");
        if (!g_irq_fired) {
            return -110; /* Hardware timeout: no NPU interrupt within ZB_JOB_TIMEOUT_TICKS */
        }
        if (g_irq_err_code != 0u) return -(int)g_irq_err_code;
        if (!drain_hp0_wbufs()) return -111;
        return 0;
    } else {
        /* Drain Cortex-A9 store buffer to Non-Cacheable DDR3 before firing NPU DMA */
        arm_dsb();
        uint64_t start = ticks ? zb_timer_ticks() : 0;
        mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_CONTROL, NPU_CTRL_START);
        arm_dsb();

        uint64_t deadline = zb_timer_ticks() + ZB_JOB_TIMEOUT_TICKS;
        for (;;) {
            uint32_t st = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_STATUS);
            if (st & NPU_STATUS_DONE) {
                if (ticks) *ticks = zb_timer_ticks() - start;
                mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS, 1u);
                if (!drain_hp0_wbufs()) return -111;
                return 0;
            }
            if (st & NPU_STATUS_ERROR) {
                uint32_t err = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_ERROR_CODE);
                mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_IRQ_STATUS, 2u);
                arm_dsb();
                return -(int)(err ? err : 99u);
            }
            if ((st & NPU_STATUS_BUSY) == 0u) {
                uint32_t rej = mmio_rd32(ZB_NPU_CSR_BASE + NPU_REG_REJECT_STATUS);
                if (rej != 0u) {
                    mmio_wr32(ZB_NPU_CSR_BASE + NPU_REG_REJECT_STATUS, rej);
                    arm_dsb();
                    return -16; /* EBUSY reject */
                }
            }
            if (zb_timer_ticks() > deadline) {
                return -110; /* Hardware timeout */
            }
        }
    }
}

int zb_npu_run_gemm(uint32_t a, uint32_t b, uint32_t c,
                    uint32_t m, uint32_t n, uint32_t k) {
    return submit_gemm(a, b, c, m, n, k, NULL);
}

int zb_npu_profile_gemm(uint32_t a, uint32_t b, uint32_t c,
                        uint32_t m, uint32_t n, uint32_t k, uint64_t *ticks) {
    if (!ticks || g_use_irq) return -22;
    return submit_gemm(a, b, c, m, n, k, ticks);
}

void zb_npu_read_perf(struct zb_npu_perf *out) {
    out->last_total_cyc   = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_LAST_TOTAL);
    out->last_comp_cyc    = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_LAST_COMP);
    out->last_dma_rd_cyc  = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_LAST_DMA_RD);
    out->last_dma_wr_cyc  = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_LAST_DMA_WR);
    out->last_overlap_cyc = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_LAST_OVERLAP);
    uint32_t lo           = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_SUM_TOTAL_LO);
    uint32_t hi           = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_SUM_TOTAL_HI);
    out->sum_total_cyc    = ((uint64_t)hi << 32) | lo;
    out->sum_comp_cyc     = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_SUM_COMP);
    out->sum_dma_rd_cyc   = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_SUM_DMA_RD);
    out->sum_overlap_cyc  = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_SUM_OVERLAP);
    out->pl_clk_hz        = mmio_rd32(ZB_NPU_EXT_BASE + ZB_PERF_CLK_HZ);
}

uint64_t zb_timer_ticks(void) {
    uint32_t hi1, lo, hi2;
    do {
        hi1 = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CNT_HI);
        lo  = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CNT_LO);
        hi2 = mmio_rd32(ARM_GTIMER_BASE + ARM_GTIMER_CNT_HI);
    } while (hi1 != hi2);
    return ((uint64_t)hi1 << 32) | lo;
}

/* Zynq Cortex-A9 @ 666.666 MHz -> Global Timer runs at PERIPHCLK = 333.333 MHz */
uint64_t zb_ticks_to_us_x100(uint64_t ticks) {
    return (ticks * UINT64_C(300)) / UINT64_C(1000);
}

static void uart_putc(char c) {
    if (c == '\n') uart_putc('\r');
    for (uint32_t spin = 0; spin < 1000000u; ++spin) {
        if ((mmio_rd32(ZYNQ_UART1_BASE + ZYNQ_UART_SR_OFFSET) & ZYNQ_UART_SR_TXFULL) == 0u) break;
    }
    mmio_wr32(ZYNQ_UART1_BASE + ZYNQ_UART_FIFO_OFFSET, (uint32_t)(uint8_t)c);
}

void zb_uart_puts(const char *s) {
    while (*s) uart_putc(*s++);
}

void zb_uart_flush(void) {
    for (uint32_t spin = 0; spin < 2000000u; ++spin) {
        uint32_t sr = mmio_rd32(ZYNQ_UART1_BASE + ZYNQ_UART_SR_OFFSET);
        if ((sr & ZYNQ_UART_SR_TXEMPTY) != 0u && (sr & ZYNQ_UART_SR_TACTIVE) == 0u) break;
    }
}

static void uart_put_u64(uint64_t v, unsigned base, int width) {
    char buf[24];
    int n = 0;
    if (v == 0) buf[n++] = '0';
    else {
        while (v > 0) {
            unsigned d = (unsigned)(v % base);
            buf[n++] = (char)(d < 10 ? ('0' + d) : ('a' + d - 10));
            v /= base;
        }
    }
    while (n < width) buf[n++] = (base == 16) ? '0' : ' ';
    while (n--) uart_putc(buf[n]);
}

void zb_uart_printf(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    while (*fmt) {
        if (*fmt != '%') { uart_putc(*fmt++); continue; }
        ++fmt;
        char pad = ' ';
        if (*fmt == '0') { pad = '0'; ++fmt; }
        int width = 0;
        while (*fmt >= '0' && *fmt <= '9') { width = width * 10 + (*fmt - '0'); ++fmt; }
        int is_ll = 0;
        if (*fmt == 'l' && *(fmt + 1) == 'l') { is_ll = 1; fmt += 2; }
        else if (*fmt == 'l') { ++fmt; }
        char sp = *fmt ? *fmt++ : '\0';
        switch (sp) {
            case 's': { const char *s = va_arg(ap, const char *); zb_uart_puts(s ? s : "(null)"); break; }
            case 'd': {
                int64_t v = is_ll ? va_arg(ap, int64_t) : (int64_t)va_arg(ap, int);
                if (v < 0) { uart_putc('-'); v = -v; }
                char buf[24]; int n = 0; uint64_t uv = (uint64_t)v;
                if (uv == 0) buf[n++] = '0';
                else while (uv > 0) { buf[n++] = (char)('0' + (uv % 10u)); uv /= 10u; }
                while (n < width) buf[n++] = pad;
                while (n--) uart_putc(buf[n]);
                break;
            }
            case 'u': {
                uint64_t v = is_ll ? va_arg(ap, uint64_t) : (uint64_t)va_arg(ap, unsigned);
                char buf[24]; int n = 0;
                if (v == 0) buf[n++] = '0';
                else while (v > 0) { buf[n++] = (char)('0' + (v % 10u)); v /= 10u; }
                while (n < width) buf[n++] = pad;
                while (n--) uart_putc(buf[n]);
                break;
            }
            case 'x': {
                uint64_t v = is_ll ? va_arg(ap, uint64_t) : (uint64_t)va_arg(ap, unsigned);
                uart_put_u64(v, 16, width);
                break;
            }
            case '%': uart_putc('%'); break;
            default:  uart_putc(sp);  break;
        }
    }
    va_end(ap);
}
#endif
