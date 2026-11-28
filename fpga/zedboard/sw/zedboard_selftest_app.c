/* =========================================================================
 * ZedBoard NPU robustness self-test (separate ELF, not part of the hashed regression image)
 *
 *   G0  sanity            IDs, capability registers, DMA window, EXT option probe
 *   G1  illegal MMIO      every rejected AXI-Lite access must return SLVERR (-> ARM data abort,
 *                         caught here) and must not change NPU state
 *   G2  job validation    ERROR_CODE 1/2/3/4/9 for bad dims / action budget / alignment /
 *                         64-bit overflow / buffer overlap / outside the DMA window; no job runs
 *   G3  busy behaviour    START while BUSY/DONE rejected, config writes while BUSY -> SLVERR,
 *                         EXT_CTRL changes while BUSY do not affect the running job
 *   G4  soft reset        idle / DONE / mid-job (4 points x 3 engine modes) -> IDLE, HP0 drained,
 *                         next job bit-exact
 *   G5  isolation         idle and mid-job ISOLATE -> ACK -> (SOFT_RESET blocked, START rejected)
 *                         -> RECOVER -> RELEASE, next job bit-exact
 *   G6  size limits       M=1024, N=256, K=4096, exactly 65 536 actions, odd shapes, v1 + v2 modes
 *   G7  random fuzz       random shapes / engine modes / unaligned (8 B) B and C bases
 *   G8  extreme values    K=4096 with -128/127 operands (int32 accumulator range)
 *   G9  GIC interrupt     IRQ completion, IRQ error reporting, IRQ after all the above
 *
 * Mailbox (0x10FF_FF00): state 2=PASS 3=FAIL, stage = group, progress = tests run,
 *   mlp_ok = passed, cnn_ok = total planned (0 until the end), mismatches = failed,
 *   irq_count = GIC IRQs, gemm256_cyc = SLVERR aborts caught.
 * ========================================================================= */
#include "zedboard_npu_driver.h"
#include <string.h>

#define CSR(o) (ZB_NPU_CSR_BASE + (uint32_t)(o))
#define ISO(o) (ZB_NPU_ISO_BASE + (uint32_t)(o))
#define EXT(o) (ZB_NPU_EXT_BASE + (uint32_t)(o))

#define ISO_CTRL    0x00u
#define ISO_STATUS  0x04u
#define ISO_EPOCH   0x08u
#define ISO_READS   0x0Cu
#define ISO_WRITES  0x10u

#define ST_IDLE     16u
#define ST_BUSY     1u
#define ST_DONE     2u
#define ST_ERROR    4u
#define ST_QUIESCE  9u
#define ST_TIMEOUT  0xFFFFFFFFu

#define TICKS_PER_MS UINT64_C(333333)
#define DMA_USABLE_END UINT32_C(0x10FF0000) /* keep clear of the JTAG mailbox page */

static inline uint32_t st_rd32(uint32_t a) { return *(volatile const uint32_t *)(uintptr_t)a; }
static inline void st_wr32(uint32_t a, uint32_t v) { *(volatile uint32_t *)(uintptr_t)a = v; }
static inline void st_barrier(void) { __asm__ __volatile__("dsb sy\n\tisb sy" ::: "memory"); }

/* -------------------------------------------------------------------------
 * Data-abort capture for expected AXI SLVERR responses
 * ------------------------------------------------------------------------- */
volatile uint32_t st_abort_expect = 0u;
volatile uint32_t st_abort_count = 0u;
volatile uint32_t st_abort_last_fsr = 0u;

#ifdef __arm__
extern void zb_c_fault_handler(uint32_t exc_type, uint32_t fault_pc);
extern char st_vector_table[];

/* Called from st_dabt (abort mode) with the banked LR. Returns the address to resume at. */
uint32_t st_dabt_c(uint32_t lr) {
    uint32_t dfsr;
    __asm__ __volatile__("mrc p15, 0, %0, c5, c0, 0" : "=r"(dfsr));
    uint32_t fs = (dfsr & 0xFu) | ((dfsr >> 6) & 0x10u);
    if (st_abort_expect && (fs == 0x08u || fs == 0x16u)) {
        st_abort_count = st_abort_count + 1u;
        st_abort_last_fsr = dfsr;
        /* precise (sync) external abort: skip the faulting load; imprecise: resume where interrupted */
        return (fs == 0x08u) ? (lr - 4u) : (lr - 8u);
    }
    zb_c_fault_handler(4u, lr - 8u);
    return lr - 8u;
}

/* Own vector table: every entry except Data Abort forwards to the boot_a9.S table. */
__asm__(
    "    .section .text.st_vectors, \"ax\"\n"
    "    .align 5\n"
    "    .global st_vector_table\n"
    "st_vector_table:\n"
    "    b   _vector_table + 0x00\n"
    "    b   _vector_table + 0x04\n"
    "    b   _vector_table + 0x08\n"
    "    b   _vector_table + 0x0C\n"
    "    b   st_dabt\n"
    "    nop\n"
    "    b   _vector_table + 0x18\n"
    "    b   _vector_table + 0x1C\n"
    "st_dabt:\n"
    "    push {r0-r3, r12, lr}\n"
    "    mov  r0, lr\n"
    "    bl   st_dabt_c\n"
    "    str  r0, [sp, #20]\n"
    "    pop  {r0-r3, r12, lr}\n"
    "    movs pc, lr\n"
    "    .text\n");

static void st_install_vectors(void) {
    __asm__ __volatile__("mcr p15, 0, %0, c12, c0, 0\n\tisb sy\n\tcpsie a\n\tisb sy"
                         :: "r"(st_vector_table) : "memory");
}
#else
static void st_install_vectors(void) {}
#endif

static uint32_t expect_begin(void) {
    uint32_t b = st_abort_count;
    st_abort_expect = 1u;
    return b;
}
static uint32_t expect_end(uint32_t before) {
    for (uint32_t i = 0; i < 64u && st_abort_count == before; ++i) {
        st_barrier();
        (void)st_rd32(CSR(NPU_REG_ID));
    }
    for (uint32_t i = 0; i < 16u; ++i) st_barrier();
    st_abort_expect = 0u;
    return st_abort_count - before;
}
/* returns the number of aborts the access raised (1 = SLVERR seen) */
static uint32_t wr_err(uint32_t a, uint32_t v) { uint32_t b = expect_begin(); st_wr32(a, v); return expect_end(b); }
static uint32_t rd_err(uint32_t a) { uint32_t b = expect_begin(); (void)st_rd32(a); return expect_end(b); }
#ifdef __arm__
static uint32_t wr8_err(uint32_t a, uint8_t v) {
    uint32_t b = expect_begin();
    *(volatile uint8_t *)a = v;
    return expect_end(b);
}
#endif

/* -------------------------------------------------------------------------
 * Result bookkeeping
 * ------------------------------------------------------------------------- */
static uint32_t g_pass = 0u, g_fail = 0u;

static void st_result(int ok, const char *name) {
    if (ok) ++g_pass; else ++g_fail;
    zb_uart_printf("  [%s] %s\n", ok ? "PASS" : "FAIL", name);
    volatile struct zb_jtag_mailbox *mb = zb_mailbox();
    mb->progress = g_pass + g_fail;
    mb->mlp_ok = g_pass;
    mb->mismatches = g_fail;
    mb->gemm256_cyc = st_abort_count;
}
static void st_group(uint32_t id, const char *title) {
    zb_mailbox()->stage = id;
    zb_uart_printf("\n=== G%u %s ===\n", id, title);
}

/* -------------------------------------------------------------------------
 * Low-level NPU helpers
 * ------------------------------------------------------------------------- */
static uint32_t st_status(void) { return st_rd32(CSR(NPU_REG_STATUS)); }

static uint32_t wait_not_busy(uint32_t ms) {
    uint64_t dl = zb_timer_ticks() + (uint64_t)ms * TICKS_PER_MS;
    for (;;) {
        uint32_t s = st_status();
        if (s != ST_BUSY) return s;
        if (zb_timer_ticks() > dl) return ST_TIMEOUT;
    }
}
static uint32_t wait_status(uint32_t want, uint32_t ms) {
    uint64_t dl = zb_timer_ticks() + (uint64_t)ms * TICKS_PER_MS;
    for (;;) {
        uint32_t s = st_status();
        if (s == want) return s;
        if (zb_timer_ticks() > dl) return s;
    }
}
/* Hard return to IDLE (used to contain the damage after a failed check) */
static void force_idle(void) {
    if ((st_rd32(ISO(ISO_STATUS)) & 7u) != 0u) {
        (void)wr_err(ISO(ISO_CTRL), 2u);
        (void)wr_err(ISO(ISO_CTRL), 4u);
    }
    st_wr32(CSR(NPU_REG_IRQ_STATUS), 3u);
    st_wr32(CSR(NPU_REG_REJECT_STATUS), 1u);
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_SOFT_RESET);
    st_barrier();
    (void)wait_status(ST_IDLE, 50u);
}
static void cfg_job(uint32_t a_lo, uint32_t a_hi, uint32_t b_lo, uint32_t b_hi,
                    uint32_t c_lo, uint32_t c_hi, uint32_t m, uint32_t n, uint32_t k) {
    st_wr32(CSR(NPU_REG_A_LO), a_lo); st_wr32(CSR(NPU_REG_A_HI), a_hi);
    st_wr32(CSR(NPU_REG_B_LO), b_lo); st_wr32(CSR(NPU_REG_B_HI), b_hi);
    st_wr32(CSR(NPU_REG_C_LO), c_lo); st_wr32(CSR(NPU_REG_C_HI), c_hi);
    st_wr32(CSR(NPU_REG_M), m); st_wr32(CSR(NPU_REG_N), n); st_wr32(CSR(NPU_REG_K), k);
}
static void st_start(void) {
    st_barrier();
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_START);
    st_barrier();
}
static int afi_hp0_drained(void) {
    uint64_t dl = zb_timer_ticks() + 2u * TICKS_PER_MS;
    for (;;) {
        if ((st_rd32(UINT32_C(0xF8008020)) & 0xFFu) == 0u && (st_rd32(UINT32_C(0xF8008024)) & 0x1Eu) == 0u) return 1;
        if (zb_timer_ticks() > dl) return 0;
    }
}

/* -------------------------------------------------------------------------
 * GEMM shape harness: CPU reference + ABI 1.0 / A-broadcast packing in the DMA window
 * ------------------------------------------------------------------------- */
static int8_t  g_a[1024u * 4096u];
static int8_t  g_b[4096u * 256u];
static int32_t g_ref[1024u * 256u];

static struct {
    uint32_t m, n, k, mt, nt, q;
    uint32_t a_abi, a_bc, b, c;    /* 0 = layout not prepared */
    uint32_t b_span, c_span;
    int      ok;                   /* layout fits */
} g_s;

static uint32_t g_rng = 0x2026C0DEu;
static uint32_t st_rnd(void) {
    uint32_t x = g_rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    g_rng = x;
    return x;
}

#define FILL_RANDOM 0u
#define FILL_MIN_MIN 1u   /* A=-128, B=-128 */
#define FILL_MIN_MAX 2u   /* A=-128, B=+127 */

static void cpu_ref(void) {
    uint32_t m = g_s.m, n = g_s.n, k = g_s.k;
    for (uint32_t i = 0; i < m; ++i) {
        int32_t *cr = g_ref + i * n;
        for (uint32_t j = 0; j < n; ++j) cr[j] = 0;
        for (uint32_t p = 0; p < k; ++p) {
            int32_t av = g_a[i * k + p];
            const int8_t *br = g_b + p * n;
            for (uint32_t j = 0; j < n; ++j) cr[j] += av * (int32_t)br[j];
        }
    }
}

static uint32_t align4k(uint32_t x) { return (x + 4095u) & ~4095u; }

static uint64_t a_word(uint32_t mi, uint32_t gk) {
    uint64_t w = 0;
    if (gk >= g_s.k) return 0;
    for (uint32_t l = 0; l < 8u; ++l) {
        uint32_t r = mi * 8u + l;
        if (r < g_s.m) w |= (uint64_t)(uint8_t)g_a[r * g_s.k + gk] << (8u * l);
    }
    return w;
}
static uint64_t b_word(uint32_t nj, uint32_t gk) {
    uint64_t w = 0;
    if (gk >= g_s.k) return 0;
    for (uint32_t l = 0; l < 8u; ++l) {
        uint32_t c = nj * 8u + l;
        if (c < g_s.n) w |= (uint64_t)(uint8_t)g_b[gk * g_s.n + c] << (8u * l);
    }
    return w;
}

/* Prepare one shape. need_abi / need_bc select which A layouts are packed. b_off / c_off are
 * 8-byte aligned offsets (< 4 KiB) applied to the B and C bases to exercise 4 KiB page splits. */
static int shape_prepare(uint32_t m, uint32_t n, uint32_t k, uint32_t fill,
                         int need_abi, int need_bc, uint32_t b_off, uint32_t c_off) {
    g_s.m = m; g_s.n = n; g_s.k = k;
    g_s.mt = (m + 7u) / 8u; g_s.nt = (n + 7u) / 8u; g_s.q = (k + 63u) / 64u;
    uint32_t abi_span = g_s.mt * g_s.nt * g_s.q * 512u;
    uint32_t bc_span  = g_s.mt * g_s.q * 512u;
    g_s.b_span = g_s.mt * g_s.nt * g_s.q * 512u;
    g_s.c_span = g_s.mt * g_s.nt * 256u;

    uint32_t cur = ZB_DMA_WINDOW_FIRST;
    g_s.a_abi = 0; g_s.a_bc = 0;
    if (need_abi) { g_s.a_abi = cur; cur = align4k(cur + abi_span); }
    if (need_bc)  { g_s.a_bc  = cur; cur = align4k(cur + bc_span); }
    g_s.b = cur + (b_off & 0xFF8u);
    cur = align4k(g_s.b + g_s.b_span);
    g_s.c = cur + (c_off & 0xFF8u);
    g_s.ok = (g_s.c + g_s.c_span + 256u) <= DMA_USABLE_END;
    if (!g_s.ok) return 0;

    for (uint32_t i = 0; i < m * k; ++i) {
        g_a[i] = (fill == FILL_RANDOM) ? (int8_t)(st_rnd() & 0xFFu) : (int8_t)-128;
    }
    for (uint32_t i = 0; i < k * n; ++i) {
        g_b[i] = (fill == FILL_RANDOM) ? (int8_t)(st_rnd() & 0xFFu)
               : (fill == FILL_MIN_MIN) ? (int8_t)-128 : (int8_t)127;
    }
    cpu_ref();

    uint32_t words = g_s.q * 64u;
    if (g_s.a_abi) {
        volatile uint64_t *ap = (volatile uint64_t *)zb_phys_ptr(g_s.a_abi);
        for (uint32_t mi = 0; mi < g_s.mt; ++mi)
            for (uint32_t w = 0; w < words; ++w) {
                uint64_t v = a_word(mi, w);
                for (uint32_t nj = 0; nj < g_s.nt; ++nj) ap[(mi * g_s.nt + nj) * words + w] = v;
            }
    }
    if (g_s.a_bc) {
        volatile uint64_t *ap = (volatile uint64_t *)zb_phys_ptr(g_s.a_bc);
        for (uint32_t mi = 0; mi < g_s.mt; ++mi)
            for (uint32_t w = 0; w < words; ++w) ap[mi * words + w] = a_word(mi, w);
    }
    volatile uint64_t *bp = (volatile uint64_t *)zb_phys_ptr(g_s.b);
    for (uint32_t nj = 0; nj < g_s.nt; ++nj)
        for (uint32_t w = 0; w < words; ++w) {
            uint64_t v = b_word(nj, w);
            for (uint32_t mi = 0; mi < g_s.mt; ++mi) bp[(mi * g_s.nt + nj) * words + w] = v;
        }
    st_barrier();
    return 1;
}

static void c_poison(void) {
    volatile uint32_t *cp = (volatile uint32_t *)zb_phys_ptr(g_s.c);
    for (uint32_t i = 0; i < g_s.c_span / 4u; ++i) cp[i] = 0xDEADBEEFu;
    for (uint32_t i = 0; i < 64u; ++i) cp[g_s.c_span / 4u + i] = 0x5A5AA5A5u ^ i;
    st_barrier();
}
static int canary_ok(void) {
    volatile const uint32_t *cp = (volatile const uint32_t *)zb_phys_ptr(g_s.c);
    for (uint32_t i = 0; i < 64u; ++i)
        if (cp[g_s.c_span / 4u + i] != (0x5A5AA5A5u ^ i)) return 0;
    return 1;
}
/* returns the number of mismatching elements (0 = bit-exact) */
static uint32_t c_check(uint32_t *first_r, uint32_t *first_c) {
    volatile const int32_t *cp = (volatile const int32_t *)zb_phys_ptr(g_s.c);
    uint32_t bad = 0;
    for (uint32_t r = 0; r < g_s.m; ++r)
        for (uint32_t c = 0; c < g_s.n; ++c) {
            uint32_t idx = ((r / 8u) * g_s.nt + (c / 8u)) * 64u + (r % 8u) * 8u + (c % 8u);
            if (cp[idx] != g_ref[r * g_s.n + c]) {
                if (bad == 0u && first_r) { *first_r = r; *first_c = c; }
                ++bad;
            }
        }
    return bad;
}

/* opts = EXT_CTRL value: bit0 A_BROADCAST, bit2 TRIM_K, bit3 DMA_PIPE */
static uint32_t a_for(uint32_t opts) { return (opts & 1u) ? g_s.a_bc : g_s.a_abi; }
static void set_mode(uint32_t opts) { zb_npu_set_ext((opts & 1u) != 0u, opts & 0xCu, false); }

static void shape_start(uint32_t opts) {
    set_mode(opts);
    cfg_job(a_for(opts), 0, g_s.b, 0, g_s.c, 0, g_s.m, g_s.n, g_s.k);
    st_start();
}

/* Run the prepared shape in one engine mode, check bit-exact + canary. Prints one result line. */
static int shape_run(uint32_t opts, const char *tag) {
    char name[96];
    {
        /* tiny formatter: "<tag> MxNxK opts=0xO" */
        uint32_t vals[4] = {g_s.m, g_s.n, g_s.k, opts};
        const char *seps[4] = {" ", "x", "x", " opts=0x"};
        uint32_t p = 0;
        for (const char *t = tag; *t && p < 60u; ++t) name[p++] = *t;
        for (uint32_t f = 0; f < 4u; ++f) {
            for (const char *t = seps[f]; *t; ++t) name[p++] = *t;
            char d[12]; uint32_t nd = 0, v = vals[f], base = (f == 3u) ? 16u : 10u;
            do { uint32_t r = v % base; d[nd++] = (char)(r < 10u ? '0' + r : 'A' + r - 10u); v /= base; } while (v);
            while (nd) name[p++] = d[--nd];
        }
        name[p] = '\0';
    }
    if (!g_s.ok || a_for(opts) == 0u) {
        zb_uart_printf("        layout does not fit the DMA window\n");
        st_result(0, name);
        return 0;
    }
    c_poison();
    set_mode(opts);
    uint64_t t0 = zb_timer_ticks();
    int rc = zb_npu_run_gemm(a_for(opts), g_s.b, g_s.c, g_s.m, g_s.n, g_s.k);
    uint64_t t1 = zb_timer_ticks();
    struct zb_npu_perf pf;
    zb_npu_read_perf(&pf);
    uint32_t r0 = 0, c0 = 0;
    uint32_t bad = (rc == 0) ? c_check(&r0, &c0) : 0xFFFFFFFFu;
    int can = canary_ok();
    int ok = (rc == 0) && bad == 0u && can && st_status() == ST_IDLE;
    if (!ok) {
        zb_uart_printf("        rc=%d mismatches=%u (first %u,%u) canary=%s status=%u\n",
                       rc, bad, r0, c0, can ? "ok" : "OVERWRITTEN", st_status());
        force_idle();
    } else {
        zb_uart_printf("        %u PL cycles, %llu us wall\n", pf.last_total_cyc,
                       zb_ticks_to_us_x100(t1 - t0) / 100u);
    }
    st_result(ok, name);
    set_mode(0);
    return ok;
}

/* -------------------------------------------------------------------------
 * G0 sanity
 * ------------------------------------------------------------------------- */
static void g0_sanity(void) {
    st_group(0, "Sanity: IDs, capability registers, DMA window");
    st_result(st_rd32(CSR(NPU_REG_ID)) == NPU_ID_EXPECTED && st_rd32(CSR(NPU_REG_ABI_VERSION)) == NPU_ABI_EXPECTED &&
           st_rd32(EXT(ZB_EXT_ID)) == ZB_EXT_ID_EXPECTED, "ID NPU0 / ABI 1.0 / ZED1");
    uint32_t c0 = st_rd32(CSR(0x50)), c1 = st_rd32(CSR(0x54)), c2 = st_rd32(CSR(0x58)), c3 = st_rd32(CSR(0x5C)), c4 = st_rd32(CSR(0x60));
    zb_uart_printf("        caps=%u max_m=%u max_n=%u max_k=%u max_actions=%u\n", c0, c1, c2, c3, c4);
    st_result(c0 == 15u && c1 == 1024u && c2 == 256u && c3 == 4096u && c4 == 65536u, "capability registers 0x50..0x60");
    uint32_t f = st_rd32(EXT(0x34)), l = st_rd32(EXT(0x38));
    st_result(f == ZB_DMA_WINDOW_FIRST && l == ZB_DMA_WINDOW_LAST, "EXT DMA window = 0x1000_0000..0x10FF_FFFF");
    st_result(st_status() == ST_IDLE && st_rd32(ISO(ISO_STATUS)) == 0u, "NPU IDLE, isolation released");
    zb_uart_printf("        bitstream DMA options: 0x%x (%s)\n", zb_npu_dma_opts_supported(),
                   zb_npu_dma_opts_supported() == 0xCu ? "v2: TRIM_K + DMA_PIPE" : "v1");
    st_result(1, "EXT option probe");
}

/* -------------------------------------------------------------------------
 * G1 illegal MMIO accesses -> SLVERR, no side effects
 * ------------------------------------------------------------------------- */
static void g1_illegal_mmio(void) {
    st_group(1, "Illegal MMIO accesses (expect AXI SLVERR -> data abort, no state change)");
    st_result(wr_err(CSR(NPU_REG_IRQ_ENABLE), 0u) == 0u && rd_err(CSR(NPU_REG_STATUS)) == 0u,
           "control: legal write/read raise no abort");

    struct { uint32_t addr, val; const char *name; } w[] = {
        {CSR(NPU_REG_CONTROL), 3u, "W CONTROL=3 (undefined command)"},
        {CSR(NPU_REG_IRQ_ENABLE), 4u, "W IRQ_ENABLE=4 (reserved bit)"},
        {CSR(NPU_REG_IRQ_STATUS), 4u, "W IRQ_STATUS=4 (reserved bit)"},
        {CSR(NPU_REG_REJECT_STATUS), 2u, "W REJECT_STATUS=2 (reserved bit)"},
        {CSR(NPU_REG_ID), 0u, "W ID (read-only)"},
        {CSR(NPU_REG_STATUS), 16u, "W STATUS (read-only)"},
        {CSR(NPU_REG_ERROR_CODE), 0u, "W ERROR_CODE (read-only)"},
        {CSR(NPU_REG_ABI_VERSION), 0u, "W ABI_VERSION (read-only)"},
        {CSR(NPU_REG_JOBS_COMPLETED), 0u, "W JOBS_COMPLETED (read-only)"},
        {CSR(0x54), 0u, "W MAX_M capability (read-only)"},
        {CSR(0x100), 0u, "W CSR offset 0x100 (unmapped)"},
        {EXT(ZB_EXT_ID), 0u, "W EXT_ID (read-only)"},
        {EXT(ZB_PERF_LAST_TOTAL), 0u, "W EXT perf counter (read-only)"},
        {ISO(ISO_CTRL), 0u, "W ISO_CTRL=0 (not a command)"},
        {ISO(ISO_CTRL), 3u, "W ISO_CTRL=3 (not a command)"},
        {ISO(ISO_CTRL), 2u, "W ISO_CTRL=RECOVER while not isolated"},
        {ISO(ISO_CTRL), 4u, "W ISO_CTRL=RELEASE while not recovered"},
        {ISO(ISO_STATUS), 0u, "W ISO_STATUS (read-only)"},
    };
    for (uint32_t i = 0; i < sizeof(w) / sizeof(w[0]); ++i) {
        uint32_t n = wr_err(w[i].addr, w[i].val);
        if (n != 1u) zb_uart_printf("        aborts=%u\n", n);
        st_result(n == 1u, w[i].name);
    }
    uint32_t r[] = {CSR(0x64), CSR(0xFFC), ISO(0x14), ISO(0x100), EXT(0x3C), EXT(0xFFC),
                    ZB_NPU_BASE_ADDR + 0x3000u, ZB_NPU_BASE_ADDR + 0xFFFCu};
    const char *rn[] = {"R CSR 0x064 (past last register)", "R CSR 0xFFC", "R ISO 0x014", "R ISO 0x100",
                        "R EXT 0x03C", "R EXT 0xFFC", "R 0x3000 (unmapped page)", "R 0xFFFC (unmapped page)"};
    for (uint32_t i = 0; i < sizeof(r) / sizeof(r[0]); ++i) {
        uint32_t n = rd_err(r[i]);
        if (n != 1u) zb_uart_printf("        aborts=%u\n", n);
        st_result(n == 1u, rn[i]);
    }
#ifdef __arm__
    st_wr32(CSR(NPU_REG_M), 0x11223344u);
    uint32_t n8 = wr8_err(CSR(NPU_REG_M), 0x55u);
    uint32_t m_after = st_rd32(CSR(NPU_REG_M));
    zb_uart_printf("        aborts=%u M=0x%08x\n", n8, m_after);
    st_result(n8 == 1u && m_after == 0x11223344u, "W byte-strobe to M register (WSTRB != 0xF) rejected, M unchanged");
    st_wr32(CSR(NPU_REG_M), 0u);
#endif
    /* nothing may have changed */
    uint32_t st = st_status(), iso = st_rd32(ISO(ISO_STATUS)), ie = st_rd32(CSR(NPU_REG_IRQ_ENABLE));
    uint32_t id = st_rd32(CSR(NPU_REG_ID)), rej = st_rd32(CSR(NPU_REG_REJECT_STATUS)), ip = st_rd32(CSR(NPU_REG_IRQ_STATUS));
    zb_uart_printf("        status=%u iso=0x%x irq_en=0x%x irq_st=0x%x reject=0x%x\n", st, iso, ie, ip, rej);
    st_result(st == ST_IDLE && iso == 0u && ie == 0u && id == NPU_ID_EXPECTED && rej == 0u && ip == 0u,
           "state unchanged after all rejected accesses");
    st_wr32(CSR(NPU_REG_M), 77u);
    st_result(st_rd32(CSR(NPU_REG_M)) == 77u && wr_err(CSR(NPU_REG_M), 0u) == 0u, "CSR still writable afterwards");
}

/* -------------------------------------------------------------------------
 * G2 job validation (ERROR_CODE)
 * ------------------------------------------------------------------------- */
#define VA 0x10000000u
#define VB 0x10100000u
#define VC 0x10800000u

static void validation_case(const char *name, uint32_t a_lo, uint32_t a_hi, uint32_t b_lo, uint32_t b_hi,
                            uint32_t c_lo, uint32_t c_hi, uint32_t m, uint32_t n, uint32_t k, uint32_t exp) {
    volatile uint32_t *canary = (volatile uint32_t *)zb_phys_ptr(VC);
    for (uint32_t i = 0; i < 1024u; ++i) canary[i] = 0xC0FFEE00u + i;
    st_barrier();
    uint32_t jobs0 = st_rd32(CSR(NPU_REG_JOBS_COMPLETED));
    cfg_job(a_lo, a_hi, b_lo, b_hi, c_lo, c_hi, m, n, k);
    st_start();
    uint32_t s = wait_not_busy(20u);
    uint32_t err = st_rd32(CSR(NPU_REG_ERROR_CODE));
    uint32_t ip = st_rd32(CSR(NPU_REG_IRQ_STATUS));
    uint32_t jobs1 = st_rd32(CSR(NPU_REG_JOBS_COMPLETED));
    st_wr32(CSR(NPU_REG_IRQ_STATUS), 2u);
    st_barrier();
    uint32_t s2 = st_status(), err2 = st_rd32(CSR(NPU_REG_ERROR_CODE));
    int untouched = 1;
    for (uint32_t i = 0; i < 1024u; ++i) if (canary[i] != 0xC0FFEE00u + i) { untouched = 0; break; }
    int ok = s == ST_ERROR && err == exp && (ip & 2u) && jobs1 == jobs0 && s2 == ST_IDLE && err2 == 0u && untouched;
    zb_uart_printf("        status=%u ERROR_CODE=%u (exp %u) irq=0x%x jobs %u->%u after W1C: status=%u err=%u%s\n",
                   s, err, exp, ip, jobs0, jobs1, s2, err2, untouched ? "" : " MEMORY WRITTEN");
    if (!ok) force_idle();
    st_result(ok, name);
}

static void g2_validation(void) {
    st_group(2, "Job validation (bad jobs must end in ERROR with the right code, no DMA)");
    zb_npu_set_ext(false, 0u, false);
    validation_case("M=0 -> 1",       VA, 0, VB, 0, VC, 0, 0, 8, 64, 1);
    validation_case("N=0 -> 1",       VA, 0, VB, 0, VC, 0, 8, 0, 64, 1);
    validation_case("K=0 -> 1",       VA, 0, VB, 0, VC, 0, 8, 8, 0, 1);
    validation_case("M=1025 -> 1",    VA, 0, VB, 0, VC, 0, 1025, 8, 64, 1);
    validation_case("N=257 -> 1",     VA, 0, VB, 0, VC, 0, 8, 257, 64, 1);
    validation_case("K=4097 -> 1",    VA, 0, VB, 0, VC, 0, 8, 8, 4097, 1);
    validation_case("512x256x641: 71 680 actions > 65 536 -> 1", VA, 0, VB, 0, VC, 0, 512, 256, 641, 1);
    validation_case("A not 8-byte aligned -> 2", VA + 4u, 0, VB, 0, VC, 0, 8, 8, 64, 2);
    validation_case("B not 8-byte aligned -> 2", VA, 0, VB + 4u, 0, VC, 0, 8, 8, 64, 2);
    validation_case("C not 8-byte aligned -> 2", VA, 0, VB, 0, VC + 4u, 0, 8, 8, 64, 2);
    validation_case("A + span overflows 64 bits -> 3", 0xFFFFFE08u, 0xFFFFFFFFu, VB, 0, VC, 0, 8, 8, 64, 3);
    validation_case("A == B (overlap) -> 4",   VA, 0, VA, 0, VC, 0, 8, 8, 64, 4);
    validation_case("A/C overlap -> 4",        VA, 0, VB, 0, VA + 0x100u, 0, 8, 8, 64, 4);
    validation_case("B/C overlap -> 4",        VA, 0, VB, 0, VB + 0x1F8u, 0, 8, 8, 64, 4);
    validation_case("A below DMA window -> 9", 0x0FFFF000u, 0, VB, 0, VC, 0, 8, 8, 64, 9);
    validation_case("C crosses top of DMA window -> 9", VA, 0, VB, 0, 0x10FFFF80u, 0, 8, 8, 64, 9);
    validation_case("B above 4 GiB (B_HI=1) -> 9", VA, 0, VB, 1, VC, 0, 8, 8, 64, 9);
    validation_case("A in OCM/code (0x0010_0000) -> 9", 0x00100000u, 0, VB, 0, VC, 0, 8, 8, 64, 9);

    /* A span depends on A_BROADCAST: 16x64x64 -> ABI span 8 KiB, broadcast span 1 KiB */
    validation_case("B 1 KiB after A, ABI 1.0 (A span 8 KiB) -> 4", VA, 0, VA + 0x400u, 0, VC, 0, 16, 64, 64, 4);
    zb_npu_set_ext(true, 0u, false);
    cfg_job(VA, 0, VA + 0x400u, 0, VC, 0, 16, 64, 64);
    st_start();
    uint32_t s = wait_not_busy(20u);
    st_wr32(CSR(NPU_REG_IRQ_STATUS), 3u);
    zb_npu_set_ext(false, 0u, false);
    zb_uart_printf("        status=%u ERROR_CODE=%u\n", s, st_rd32(CSR(NPU_REG_ERROR_CODE)));
    st_result(s == ST_DONE && st_status() == ST_IDLE, "same buffers with A_BROADCAST (A span 1 KiB) -> accepted, DONE");
}

/* -------------------------------------------------------------------------
 * G3 behaviour while BUSY / DONE
 * ------------------------------------------------------------------------- */
static void g3_busy(void) {
    st_group(3, "Behaviour while BUSY / DONE (256x256x256, ~10-16 ms job)");
    if (!shape_prepare(256, 256, 256, FILL_RANDOM, 1, 0, 0, 0)) { st_result(0, "prepare 256^3"); return; }

    /* START while BUSY -> REJECT_STATUS, job unaffected */
    c_poison();
    shape_start(0);
    uint32_t s_busy = st_status();
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_START);
    st_barrier();
    uint32_t rej = st_rd32(CSR(NPU_REG_REJECT_STATUS));
    /* config writes while BUSY must be refused (SLVERR) and not change the snapshot or the registers */
    uint32_t e_m = wr_err(CSR(NPU_REG_M), 8u);
    uint32_t e_a = wr_err(CSR(NPU_REG_A_LO), VB);
    uint32_t e_k = wr_err(CSR(NPU_REG_K), 64u);
    uint32_t m_rb = st_rd32(CSR(NPU_REG_M)), a_rb = st_rd32(CSR(NPU_REG_A_LO)), k_rb = st_rd32(CSR(NPU_REG_K));
    /* EXT options changed mid-job must not affect the running job (latched at START) */
    zb_npu_set_ext(true, 0xCu, false);
    uint32_t s = wait_status(ST_DONE, 2000u);
    /* START while DONE (before W1C) -> rejected too */
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_START);
    st_barrier();
    uint32_t s_after_start = st_status();
    uint32_t rej2 = st_rd32(CSR(NPU_REG_REJECT_STATUS));
    st_wr32(CSR(NPU_REG_IRQ_STATUS), 1u);
    st_barrier();
    uint32_t s_idle = st_status();
    zb_npu_set_ext(false, 0u, false);
    uint32_t r0 = 0, c0 = 0, bad = c_check(&r0, &c0);

    zb_uart_printf("        status at start=%u, REJECT after 2nd START=0x%x\n", s_busy, rej);
    st_result(s_busy == ST_BUSY && rej == 1u, "START while BUSY -> REJECT_STATUS=1");
    zb_uart_printf("        SLVERR M/A_LO/K = %u/%u/%u, readback M=%u A_LO=0x%08x K=%u\n", e_m, e_a, e_k, m_rb, a_rb, k_rb);
    st_result(e_m == 1u && e_a == 1u && e_k == 1u && m_rb == 256u && a_rb == g_s.a_abi && k_rb == 256u,
           "config writes while BUSY -> SLVERR, registers unchanged");
    st_result(s == ST_DONE && s_after_start == ST_DONE && rej2 == 1u, "START while DONE -> rejected, stays DONE");
    st_result(s_idle == ST_IDLE, "W1C DONE -> IDLE");
    zb_uart_printf("        mismatches=%u canary=%s\n", bad, canary_ok() ? "ok" : "OVERWRITTEN");
    st_result(bad == 0u && canary_ok(), "job result bit-exact despite rejected START / config writes / EXT change");
    st_wr32(CSR(NPU_REG_REJECT_STATUS), 1u);
    st_barrier();
    st_result(st_rd32(CSR(NPU_REG_REJECT_STATUS)) == 0u, "REJECT_STATUS W1C");
}

/* -------------------------------------------------------------------------
 * Abort helpers for G4/G5 on a 128x128x512 job (6 656 actions)
 * ------------------------------------------------------------------------- */
static const uint32_t k_modes[3] = {0x0u, 0xCu, 0xDu};

/* ACTION_COUNT the CSR computes for the prepared shape: tiles * (3 * chunks + 2) */
static uint32_t action_count(void) { return g_s.mt * g_s.nt * (3u * g_s.q + 2u); }

/* start the prepared shape and wait until ACTION_INDEX >= target (or the job leaves BUSY);
 * target 0 returns immediately after the START write */
static uint32_t start_and_wait_index(uint32_t opts, uint32_t target) {
    c_poison();
    shape_start(opts);
    if (target == 0u) return 0u;
    uint32_t idx = 0;
    uint64_t dl = zb_timer_ticks() + 500u * TICKS_PER_MS;
    for (;;) {
        idx = st_rd32(CSR(NPU_REG_ACTION_INDEX));
        if (idx >= target || st_status() != ST_BUSY || zb_timer_ticks() > dl) break;
    }
    return idx;
}

static int rerun_bitexact(uint32_t opts) {
    c_poison();
    set_mode(opts);
    int rc = zb_npu_run_gemm(a_for(opts), g_s.b, g_s.c, g_s.m, g_s.n, g_s.k);
    set_mode(0);
    uint32_t r0 = 0, c0 = 0;
    uint32_t bad = rc == 0 ? c_check(&r0, &c0) : 0xFFFFFFFFu;
    if (rc != 0 || bad != 0u) zb_uart_printf("        rerun rc=%d mismatches=%u\n", rc, bad);
    return rc == 0 && bad == 0u && canary_ok();
}

static void g4_soft_reset(void) {
    st_group(4, "Soft reset (idle, DONE, and mid-job at 4 points x 3 engine modes)");
    /* idle: clears configuration */
    cfg_job(VA, 0, VB, 0, VC, 0, 33, 44, 55);
    st_wr32(CSR(NPU_REG_IRQ_ENABLE), 3u);
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_SOFT_RESET);
    st_barrier();
    uint32_t s = st_status();
    uint32_t m = st_rd32(CSR(NPU_REG_M)), n = st_rd32(CSR(NPU_REG_N)), k = st_rd32(CSR(NPU_REG_K));
    uint32_t a = st_rd32(CSR(NPU_REG_A_LO)), ie = st_rd32(CSR(NPU_REG_IRQ_ENABLE));
    zb_uart_printf("        status=%u M=%u N=%u K=%u A=0x%x IRQ_EN=%u\n", s, m, n, k, a, ie);
    st_result(s == ST_IDLE && m == 0u && n == 0u && k == 0u && a == 0u && ie == 0u, "SOFT_RESET in IDLE clears configuration");

    if (!shape_prepare(128, 128, 512, FILL_RANDOM, 1, 1, 0x0F08u, 0x0EC0u)) { st_result(0, "prepare 128x128x512"); return; }

    /* DONE state */
    c_poison();
    shape_start(0);
    s = wait_status(ST_DONE, 500u);
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_SOFT_RESET);
    st_barrier();
    uint32_t s2 = st_status(), ip = st_rd32(CSR(NPU_REG_IRQ_STATUS));
    zb_uart_printf("        status before=%u after SOFT_RESET=%u IRQ_STATUS=0x%x\n", s, s2, ip);
    if (s != ST_DONE || s2 != ST_IDLE) force_idle();
    st_result(s == ST_DONE && s2 == ST_IDLE && ip == 0u, "SOFT_RESET in DONE -> IDLE, IRQ pending cleared");

    uint32_t count = action_count();
    for (uint32_t mi = 0; mi < 3u; ++mi) {
        uint32_t opts = k_modes[mi];
        uint32_t targets[4] = {0u, count / 4u, count / 2u, count - count / 16u};
        for (uint32_t ti = 0; ti < 4u; ++ti) {
            (void)start_and_wait_index(opts, targets[ti]);
            uint32_t idx = st_rd32(CSR(NPU_REG_ACTION_INDEX));
            uint32_t s_before = st_status();
            st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_SOFT_RESET);
            st_barrier();
            uint32_t s_end = wait_status(ST_IDLE, 50u);
            int drained = afi_hp0_drained();
            uint32_t m_rb = st_rd32(CSR(NPU_REG_M)), jobs = st_rd32(CSR(NPU_REG_JOBS_COMPLETED));
            uint32_t iso_r = st_rd32(ISO(ISO_READS)), iso_w = st_rd32(ISO(ISO_WRITES));
            int can = canary_ok();
            int rerun = (s_end == ST_IDLE) ? rerun_bitexact(opts) : 0;
            static const char *const nm[4] = {"right after START", "at 1/4", "at 1/2", "at 15/16"};
            zb_uart_printf("        mode 0x%x %s: abort at action %u/%u (status %u) -> status %u, HP0 %s, "
                           "M=%u jobs=%u outstanding r/w=%u/%u canary %s, rerun %s\n",
                           opts, nm[ti], idx, count, s_before, s_end, drained ? "drained" : "NOT drained",
                           m_rb, jobs, iso_r, iso_w, can ? "ok" : "OVERWRITTEN", rerun ? "bit-exact" : "FAILED");
            int ok = s_end == ST_IDLE && drained && m_rb == 0u && jobs == 0u && iso_r == 0u && iso_w == 0u && can && rerun;
            if (!ok) force_idle();
            static const char *const tn[3][4] = {
                {"soft reset mid-job, v1 engine, right after START", "soft reset mid-job, v1 engine, 1/4",
                 "soft reset mid-job, v1 engine, 1/2", "soft reset mid-job, v1 engine, 15/16"},
                {"soft reset mid-job, TRIM+PIPE, right after START", "soft reset mid-job, TRIM+PIPE, 1/4",
                 "soft reset mid-job, TRIM+PIPE, 1/2", "soft reset mid-job, TRIM+PIPE, 15/16"},
                {"soft reset mid-job, BCAST+TRIM+PIPE, right after START", "soft reset mid-job, BCAST+TRIM+PIPE, 1/4",
                 "soft reset mid-job, BCAST+TRIM+PIPE, 1/2", "soft reset mid-job, BCAST+TRIM+PIPE, 15/16"}};
            st_result(ok, tn[mi][ti]);
        }
    }
}

/* -------------------------------------------------------------------------
 * G5 isolation supervisor
 * ------------------------------------------------------------------------- */
static uint32_t wait_iso(uint32_t mask, uint32_t want, uint32_t ms) {
    uint64_t dl = zb_timer_ticks() + (uint64_t)ms * TICKS_PER_MS;
    for (;;) {
        uint32_t v = st_rd32(ISO(ISO_STATUS));
        if ((v & mask) == want || zb_timer_ticks() > dl) return v;
    }
}

/* Full isolate -> recover -> release cycle. busy=1 when a job is running. Returns 1 when all checks pass. */
static int iso_cycle(int busy, uint32_t opts) {
    uint32_t ep0 = st_rd32(ISO(ISO_EPOCH));
    uint32_t e_req = wr_err(ISO(ISO_CTRL), 1u);
    uint32_t iso_ack = wait_iso(2u, 2u, 50u);
    uint32_t s_q = st_status();
    uint32_t ep1 = st_rd32(ISO(ISO_EPOCH));
    int ok = e_req == 0u && (iso_ack & 3u) == 3u && ep1 == ep0 + 1u;
    /* Busy job: the engine is aborted. If the abort retires while isolated (the stage in flight did
     * not need the fabric, e.g. COLLECT) the CSR is already IDLE; otherwise it holds QUIESCE until
     * RECOVER. Both are legal; any other state (BUSY/DONE/ERROR) is not. */
    int quiesced = (s_q == ST_QUIESCE);
    if (busy && s_q != ST_QUIESCE && s_q != ST_IDLE) ok = 0;
    if (!busy && s_q != ST_IDLE) ok = 0;
    zb_uart_printf("        isolate: SLVERR=%u ISO_STATUS=0x%x NPU status=%u (%s) epoch %u->%u\n", e_req, iso_ack, s_q,
                   quiesced ? "QUIESCE, held until RECOVER" : s_q == ST_IDLE ? "IDLE, abort already retired"
                   : s_q == ST_DONE ? "DONE: job finished before the isolation request" : "unexpected", ep0, ep1);

    /* SOFT_RESET must not bypass isolation; START must be rejected */
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_SOFT_RESET);
    st_barrier();
    uint32_t s_sr = st_status();
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_START);
    st_barrier();
    uint32_t rej = st_rd32(CSR(NPU_REG_REJECT_STATUS));
    uint32_t s_st = st_status();
    st_wr32(CSR(NPU_REG_REJECT_STATUS), 1u);
    if (quiesced && s_sr != ST_QUIESCE) ok = 0;   /* SOFT_RESET may not leave QUIESCE while isolated */
    if (rej != 1u || (quiesced && s_st != ST_QUIESCE)) ok = 0;
    zb_uart_printf("        while isolated: status after SOFT_RESET=%u, START -> REJECT=0x%x status=%u\n", s_sr, rej, s_st);

    uint32_t e_rel_early = wr_err(ISO(ISO_CTRL), 4u);
    uint32_t e_rec = wr_err(ISO(ISO_CTRL), 2u);
    uint32_t iso_rec = wait_iso(7u, 7u, 50u);
    uint32_t s_rec = wait_status(ST_IDLE, 50u);
    uint32_t rr = st_rd32(ISO(ISO_READS)), ww = st_rd32(ISO(ISO_WRITES));
    if (e_rel_early != 1u || e_rec != 0u || (iso_rec & 7u) != 7u || s_rec != ST_IDLE || rr != 0u || ww != 0u) ok = 0;
    zb_uart_printf("        RELEASE before RECOVER SLVERR=%u, RECOVER SLVERR=%u ISO_STATUS=0x%x status=%u outstanding r/w=%u/%u\n",
                   e_rel_early, e_rec, iso_rec, s_rec, rr, ww);

    /* still isolated (recovered, not released): a fully configured START is rejected */
    if (g_s.ok) cfg_job(a_for(opts), 0, g_s.b, 0, g_s.c, 0, g_s.m, g_s.n, g_s.k);
    uint32_t jobs0 = st_rd32(CSR(NPU_REG_JOBS_COMPLETED));
    st_wr32(CSR(NPU_REG_CONTROL), NPU_CTRL_START);
    st_barrier();
    uint32_t rej2 = st_rd32(CSR(NPU_REG_REJECT_STATUS)), s_pre = st_status(), jobs1 = st_rd32(CSR(NPU_REG_JOBS_COMPLETED));
    st_wr32(CSR(NPU_REG_REJECT_STATUS), 1u);
    if (rej2 != 1u || s_pre != ST_IDLE || jobs1 != jobs0) ok = 0;

    uint32_t e_rel = wr_err(ISO(ISO_CTRL), 4u);
    uint32_t iso_end = st_rd32(ISO(ISO_STATUS));
    uint32_t s_end = st_status();
    int drained = afi_hp0_drained();
    if (e_rel != 0u || iso_end != 0u || s_end != ST_IDLE || !drained) ok = 0;
    zb_uart_printf("        START before RELEASE -> REJECT=0x%x status=%u; RELEASE SLVERR=%u ISO_STATUS=0x%x status=%u HP0 %s\n",
                   rej2, s_pre, e_rel, iso_end, s_end, drained ? "drained" : "NOT drained");
    return ok;
}

static void g5_isolation(void) {
    st_group(5, "Isolation supervisor (ISOLATE -> ACK -> RECOVER -> RELEASE)");
    g_s.ok = 0;
    int ok = iso_cycle(0, 0u);
    if (!ok) force_idle();
    st_result(ok, "isolation cycle while IDLE");

    if (!shape_prepare(128, 128, 512, FILL_RANDOM, 1, 1, 0x0A08u, 0x0F80u)) { st_result(0, "prepare 128x128x512"); return; }
    uint32_t count = action_count();
    for (uint32_t mi = 0; mi < 3u; ++mi) {
        uint32_t opts = k_modes[mi];
        uint32_t targets[4] = {0u, count / 4u, count / 2u, (count * 3u) / 4u};
        for (uint32_t ti = 0; ti < 4u; ++ti) {
            (void)start_and_wait_index(opts, targets[ti]);
            uint32_t idx = st_rd32(CSR(NPU_REG_ACTION_INDEX));
            uint32_t s0 = st_status();
            /* No UART output between START and ISOLATE: one 115200-baud line (~4 ms) is longer than
             * the rest of a TRIM+PIPE job, which would finish before the isolation request. */
            int cyc = (s0 == ST_BUSY) ? iso_cycle(1, opts) : 0;
            zb_uart_printf("        ^ mode 0x%x: isolation requested at action %u/%u (status before %u)\n",
                           opts, idx, count, s0);
            int can = canary_ok();
            int rerun = cyc ? rerun_bitexact(opts) : 0;
            zb_uart_printf("        canary %s, rerun %s\n", can ? "ok" : "OVERWRITTEN",
                           !cyc ? "skipped (isolation cycle failed)" : rerun ? "bit-exact" : "FAILED");
            int ok2 = cyc && can && rerun;
            if (!ok2) force_idle();
            static const char *const nm[3][4] = {
                {"isolate mid-job, v1 engine, right after START", "isolate mid-job, v1 engine, 1/4",
                 "isolate mid-job, v1 engine, 1/2", "isolate mid-job, v1 engine, 3/4"},
                {"isolate mid-job, TRIM+PIPE, right after START", "isolate mid-job, TRIM+PIPE, 1/4",
                 "isolate mid-job, TRIM+PIPE, 1/2", "isolate mid-job, TRIM+PIPE, 3/4"},
                {"isolate mid-job, BCAST+TRIM+PIPE, right after START", "isolate mid-job, BCAST+TRIM+PIPE, 1/4",
                 "isolate mid-job, BCAST+TRIM+PIPE, 1/2", "isolate mid-job, BCAST+TRIM+PIPE, 3/4"}};
            st_result(ok2, nm[mi][ti]);
        }
    }
}

/* -------------------------------------------------------------------------
 * G6 size limits and odd shapes
 * ------------------------------------------------------------------------- */
static void run_shape_modes(uint32_t m, uint32_t n, uint32_t k, uint32_t fill, const uint32_t *modes, uint32_t nmodes,
                            uint32_t b_off, uint32_t c_off, const char *tag) {
    int need_abi = 0, need_bc = 0;
    for (uint32_t i = 0; i < nmodes; ++i) { if (modes[i] & 1u) need_bc = 1; else need_abi = 1; }
    uint64_t t0 = zb_timer_ticks();
    if (!shape_prepare(m, n, k, fill, need_abi, need_bc, b_off, c_off)) {
        zb_uart_printf("        %ux%ux%u does not fit the DMA window\n", m, n, k);
        st_result(0, tag);
        return;
    }
    uint64_t t1 = zb_timer_ticks();
    zb_uart_printf("        %ux%ux%u: CPU reference + packing %llu ms (B span %u B, C span %u B)\n",
                   m, n, k, zb_ticks_to_us_x100(t1 - t0) / 100000u, g_s.b_span, g_s.c_span);
    for (uint32_t i = 0; i < nmodes; ++i) (void)shape_run(modes[i], tag);
}

static void g6_limits(void) {
    st_group(6, "Size limits and shapes that are not multiples of 8");
    static const uint32_t all4[4] = {0x0u, 0xCu, 0x1u, 0xDu};
    static const uint32_t bc2[2] = {0x1u, 0xDu};
    run_shape_modes(1, 1, 1, FILL_RANDOM, all4, 4, 0, 0, "smallest");
    run_shape_modes(7, 9, 63, FILL_RANDOM, all4, 4, 8, 16, "odd");
    run_shape_modes(9, 7, 65, FILL_RANDOM, all4, 4, 0xFF8, 0xFF8, "odd");
    run_shape_modes(13, 27, 300, FILL_RANDOM, all4, 4, 0x808, 0x0F0, "odd");
    run_shape_modes(33, 17, 129, FILL_RANDOM, all4, 4, 0x100, 0x7F8, "odd");
    run_shape_modes(1, 256, 1, FILL_RANDOM, all4, 4, 0, 0, "max N, K=1");
    run_shape_modes(1024, 8, 64, FILL_RANDOM, all4, 4, 0, 0, "max M");
    run_shape_modes(8, 256, 4096, FILL_RANDOM, all4, 4, 0, 0, "max N + max K");
    run_shape_modes(1024, 8, 4096, FILL_RANDOM, all4, 4, 0, 0, "max M + max K");
    run_shape_modes(1024, 256, 64, FILL_RANDOM, all4, 4, 0, 0, "max M + max N");
    run_shape_modes(1023, 255, 255, FILL_RANDOM, bc2, 2, 0x018, 0x028, "max-1 dims, 57 344 actions");
    run_shape_modes(512, 256, 640, FILL_RANDOM, bc2, 2, 0, 0, "exactly 65 536 actions");
}

/* -------------------------------------------------------------------------
 * G7 random fuzz, G8 extreme values
 * ------------------------------------------------------------------------- */
static void g7_fuzz(void) {
    st_group(7, "Random shapes, engine modes and unaligned B/C bases (40 jobs)");
    static const uint32_t modes[8] = {0x0u, 0x1u, 0x4u, 0x8u, 0xCu, 0x5u, 0x9u, 0xDu};
    g_rng = 0x5EED2026u;
    for (uint32_t i = 0; i < 40u; ++i) {
        uint32_t m = 1u + st_rnd() % 48u, n = 1u + st_rnd() % 48u, k = 1u + st_rnd() % 520u;
        uint32_t opts = modes[st_rnd() % 8u];
        uint32_t b_off = (st_rnd() % 512u) * 8u, c_off = (st_rnd() % 512u) * 8u;
        if (!shape_prepare(m, n, k, FILL_RANDOM, !(opts & 1u), (opts & 1u) != 0u, b_off, c_off)) {
            st_result(0, "fuzz layout");
            continue;
        }
        zb_uart_printf("        #%u B+0x%03x C+0x%03x\n", i, b_off, c_off);
        (void)shape_run(opts, "fuzz");
    }
}

static void g8_extremes(void) {
    st_group(8, "Extreme operand values (int32 accumulator range)");
    static const uint32_t all4[4] = {0x0u, 0xCu, 0x1u, 0xDu};
    run_shape_modes(8, 8, 4096, FILL_MIN_MIN, all4, 4, 0, 0, "A=-128 B=-128 (+67 108 864)");
    run_shape_modes(8, 8, 4096, FILL_MIN_MAX, all4, 4, 0, 0, "A=-128 B=+127 (-66 584 576)");
    zb_uart_printf("        reference C[0][0] = %d\n", g_ref[0]);
}

/* -------------------------------------------------------------------------
 * G9 interrupt path
 * ------------------------------------------------------------------------- */
static void g9_irq(void) {
    st_group(9, "GIC SPI 61 interrupt path (after all of the above)");
    int rc0 = zb_npu_init(true);
    uint32_t irq0 = zb_npu_irq_count();
    st_result(rc0 == 0, "zb_npu_init(use_gic_irq=true)");
    if (!shape_prepare(13, 27, 300, FILL_RANDOM, 1, 1, 0x40, 0x80)) { st_result(0, "prepare"); return; }
    (void)shape_run(0x0u, "IRQ completion");
    int rc = zb_npu_run_gemm(VA, VB, VC, 0, 8, 64);
    zb_uart_printf("        bad job via IRQ path: rc=%d (expect -1)\n", rc);
    st_result(rc == -1 && st_status() == ST_IDLE, "IRQ error reporting (M=0 -> ERROR_CODE 1 through the IRQ handler)");
    (void)shape_run(0xDu, "IRQ completion");
    uint32_t irqs = zb_npu_irq_count() - irq0;
    zb_mailbox()->irq_count = zb_npu_irq_count();
    zb_uart_printf("        IRQs handled: %u (expect 3)\n", irqs);
    st_result(irqs == 3u, "one IRQ per job (2 OK + 1 error)");

    /* Lost interrupt: gate SPI 61 at the GIC so the job finishes without an IRQ reaching the CPU.
     * The driver must give up after its 2 s job deadline (Global Timer wake-up) with -110
     * instead of sleeping in WFI forever. The finished job is then acknowledged by W1C. */
    zb_npu_test_set_irq_line(false);
    uint64_t t_lost = zb_timer_ticks();
    int rc_lost = zb_npu_run_gemm(VA, VB, VC, 13, 27, 300);
    uint64_t waited = zb_timer_ticks() - t_lost;
    uint32_t st_after = st_status();
    st_wr32(CSR(NPU_REG_IRQ_STATUS), 3u);
    (void)st_rd32(CSR(NPU_REG_IRQ_STATUS));
    zb_npu_test_set_irq_line(true);
    uint32_t waited_ms = (uint32_t)(zb_ticks_to_us_x100(waited) / 100000u);
    zb_uart_printf("        lost IRQ: rc=%d (expect -110) after %u ms, STATUS=%u (expect DONE)\n",
                   rc_lost, waited_ms, st_after);
    st_result(rc_lost == -110 && waited_ms >= 1900u && waited_ms <= 2500u &&
              st_after == ST_DONE && st_status() == ST_IDLE,
              "lost IRQ -> driver timeout -110 after ~2 s, no endless WFI");
}

/* ------------------------------------------------------------------------- */
int main(void) {
    zb_platform_early_init();
    volatile struct zb_jtag_mailbox *mb = zb_mailbox();
    st_install_vectors();

    zb_uart_puts("\n========================================================================\n");
    zb_uart_puts("  ZedBoard NPU robustness self-test (error paths, recovery, size limits)\n");
    zb_uart_puts("========================================================================\n");
    int rc = zb_npu_init(false);
    if (rc != 0) {
        zb_uart_printf("FATAL: zb_npu_init failed (%d)\n", rc);
        mb->state = 3u;
        zb_uart_flush();
        return 1;
    }
    uint64_t t0 = zb_timer_ticks();
    g0_sanity();
    g1_illegal_mmio();
    g2_validation();
    g3_busy();
    g4_soft_reset();
    g5_isolation();
    g6_limits();
    g7_fuzz();
    g8_extremes();
    g9_irq();
    uint64_t t1 = zb_timer_ticks();

    mb->cnn_ok = g_pass + g_fail;
    mb->gemm256_cyc = st_abort_count;
    zb_uart_printf("\n========================================================================\n");
    zb_uart_printf("SELFTEST SUMMARY: %u passed, %u failed, %u total | SLVERR aborts caught: %u | %llu ms\n",
                   g_pass, g_fail, g_pass + g_fail, st_abort_count, zb_ticks_to_us_x100(t1 - t0) / 100000u);
    zb_uart_printf("SELFTEST RESULT : %s\n", g_fail == 0u ? "PASS" : "FAIL");
    zb_uart_printf("========================================================================\n");
    mb->stage = 10u;
    mb->state = g_fail == 0u ? 2u : 3u;
    zb_uart_flush();
    return g_fail == 0u ? 0 : 2;
}
