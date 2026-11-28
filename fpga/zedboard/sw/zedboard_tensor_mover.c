/* Tensor Move Engine driver + operator helpers. See zedboard_tensor_mover.h for the programming model.
 * With -DZEDBOARD_HOST_EMULATION the job is executed by a byte-exact C model of the hardware walk
 * (same validation order and error codes) on the emulated DMA window. */
#include "zedboard_tensor_mover.h"
#include "zedboard_npu_driver.h"

#define TME_MAX_FIELD  UINT32_C(65535)
#define TME_MAX_BYTES  UINT64_C(0x1000000)

/* Byte count of a walk, saturated just above the 16 MiB limit after every multiplication (as the RTL
 * does): five fields of up to 65535 can otherwise wrap a uint64_t, e.g. 16 * 32768^4 = 2^64 -> 0. */
static uint64_t walk_bytes(const struct zb_tme_walk *w) {
    uint64_t t = w->run;
    for (int k = 0; k < 4; ++k) {
        t *= w->cnt[k];                       /* t <= 2^24 + 1 and cnt < 2^16: no overflow here */
        if (t > TME_MAX_BYTES) t = TME_MAX_BYTES + 1u;
    }
    return t;
}

static int walk_check(const struct zb_tme_walk *w) {
    if (w->run == 0u || w->run > TME_MAX_FIELD) return -ZB_TME_E_DESC;
    for (int k = 0; k < 4; ++k)
        if (w->cnt[k] == 0u || w->cnt[k] > TME_MAX_FIELD) return -ZB_TME_E_DESC;
    return 0;
}

static int validate(const struct zb_tme_walk *src, const struct zb_tme_walk *dst) {
    int rc = walk_check(src);
    if (rc == 0) rc = walk_check(dst);
    if (rc) return rc;
    uint64_t ts = walk_bytes(src), td = walk_bytes(dst);
    if (ts > TME_MAX_BYTES) return -ZB_TME_E_BIG;
    if (ts != td) return -ZB_TME_E_SIZE;
    return 0;
}

#ifdef ZEDBOARD_HOST_EMULATION
/* ------------------------------------------------------------------ host model */
struct walk_it { const struct zb_tme_walk *w; uint32_t i[4]; uint32_t off; bool done; };

static uint32_t it_addr(const struct walk_it *it) {
    uint32_t a = it->w->addr;
    for (int k = 0; k < 4; ++k) a += it->i[k] * (uint32_t)it->w->str[k];
    return a + it->off;
}
static void it_next(struct walk_it *it) {
    if (++it->off < it->w->run) return;
    it->off = 0;
    for (int k = 0; k < 4; ++k) {
        if (++it->i[k] < it->w->cnt[k]) return;
        it->i[k] = 0;
    }
    it->done = true;
}
static bool in_window(uint32_t a) { return a >= ZB_DMA_WINDOW_FIRST && a <= ZB_DMA_WINDOW_LAST; }

static int g_pending = 1;   /* 1 = no job, 0 = done, <0 = error */
static uint32_t g_cycles;

int zb_tme_start(const struct zb_tme_walk *src, const struct zb_tme_walk *dst) {
    int rc = validate(src, dst);
    if (rc) { g_pending = rc; return 0; }
    /* Range check before any write, like the hardware's first out-of-window burst (no partial copy
     * is modelled: callers must not rely on partial results after an error). */
    struct walk_it s = {src, {0}, 0, false}, d = {dst, {0}, 0, false};
    for (; !s.done; it_next(&s)) if (!in_window(it_addr(&s))) { g_pending = -ZB_TME_E_RANGE; return 0; }
    for (; !d.done; it_next(&d)) if (!in_window(it_addr(&d))) { g_pending = -ZB_TME_E_RANGE; return 0; }
    struct walk_it rs = {src, {0}, 0, false}, wd = {dst, {0}, 0, false};
    uint64_t n = 0;
    while (!rs.done) {
        *(uint8_t *)zb_phys_ptr(it_addr(&wd)) = *(const uint8_t *)zb_phys_ptr(it_addr(&rs));
        it_next(&rs); it_next(&wd); ++n;
    }
    g_cycles = (uint32_t)n;
    g_pending = 0;
    return 0;
}

int zb_tme_wait(uint32_t *cycles) {
    int rc = g_pending;
    g_pending = 1;
    if (rc == 1) return -ZB_TME_E_ARG;
    if (cycles) *cycles = g_cycles;
    return rc;
}

bool zb_tme_present(void) { return true; }
void zb_tme_set_irq(bool enable) { (void)enable; }   /* host model completes synchronously */

#else
/* ------------------------------------------------------------------ hardware */
#define TME_REG(off)          (ZB_NPU_EXT_BASE + ZB_TME_BASE_OFF + (off))
#define TME_TIMEOUT_TICKS     UINT64_C(666666666)   /* 2 s of the 333.33 MHz ARM Global Timer */

static inline void tme_wr(uint32_t off, uint32_t v) { *(volatile uint32_t *)(uintptr_t)TME_REG(off) = v; }
static inline uint32_t tme_rd(uint32_t off) { return *(volatile const uint32_t *)(uintptr_t)TME_REG(off); }

bool zb_tme_present(void) { return tme_rd(ZB_TME_ID) == ZB_TME_ID_EXPECTED; }

/* IRQ mode: the shared SPI 61 handler (zedboard_npu_driver.c) calls tme_isr(), which latches and
 * clears DONE/ERROR so the level interrupt drops; zb_tme_wait() then reads the latched status.
 * CTRL.IRQ_EN is rewritten by every CTRL write, so START/ABORT carry g_ctrl_irq. */
static volatile uint32_t g_tme_latched = 0u;
static uint32_t g_ctrl_irq = 0u;

static void tme_isr(void) {
    uint32_t st = tme_rd(ZB_TME_STATUS);
    if (st & 6u) {
        g_tme_latched = st;
        tme_wr(ZB_TME_STATUS, 6u);
        (void)tme_rd(ZB_TME_STATUS);          /* flush the posted W1C before EOI */
    }
}

void zb_tme_set_irq(bool enable) {
    if (enable) {
        zb_npu_set_aux_irq_handler(tme_isr);
        g_ctrl_irq = ZB_TME_CTRL_IRQ_EN;
    } else {
        g_ctrl_irq = 0u;
    }
    tme_wr(ZB_TME_CTRL, g_ctrl_irq);          /* no START/ABORT bit: only updates IRQ_EN */
    if (!enable) zb_npu_set_aux_irq_handler(0);
}

static void write_walk(uint32_t base, const struct zb_tme_walk *w) {
    tme_wr(base + 0x0u, w->addr);
    tme_wr(base + 0x4u, w->run);
    for (uint32_t k = 0; k < 4u; ++k) {
        tme_wr(base + 0x8u + 8u * k, w->cnt[k]);
        tme_wr(base + 0xCu + 8u * k, (uint32_t)w->str[k]);
    }
}

int zb_tme_start(const struct zb_tme_walk *src, const struct zb_tme_walk *dst) {
    int rc = validate(src, dst);                                /* same checks/codes as the RTL */
    if (rc) return rc;
    if (tme_rd(ZB_TME_STATUS) & 1u) return -ZB_TME_E_ARG;      /* previous job still running */
    tme_wr(ZB_TME_STATUS, 6u);                                  /* clear DONE / ERROR */
    g_tme_latched = 0u;
    write_walk(ZB_TME_SRC, src);
    write_walk(ZB_TME_DST, dst);
    __asm__ __volatile__("dsb sy" ::: "memory");                /* CPU-written source data is in DDR */
    tme_wr(ZB_TME_CTRL, ZB_TME_CTRL_START | g_ctrl_irq);
    return 0;
}

/* Mask IRQs on this core (the SPI 61 handler runs here) and restore the previous I bit afterwards. */
static inline uint32_t irq_save(void) {
    uint32_t cpsr;
    __asm__ __volatile__("mrs %0, cpsr\n\tcpsid i" : "=r"(cpsr) :: "memory");
    return cpsr;
}
static inline void irq_restore(uint32_t cpsr) {
    __asm__ __volatile__("msr cpsr_c, %0" :: "r"(cpsr) : "memory");
}

int zb_tme_wait(uint32_t *cycles) {
    uint64_t deadline = zb_timer_ticks() + TME_TIMEOUT_TICKS;
    uint32_t st;
    for (;;) {
        /* Take the outcome exactly once: reading STATUS, acknowledging it and consuming the value the
         * ISR may have latched happen with the handler masked, so it can neither latch the same
         * completion again after we cleared g_tme_latched nor clear STATUS between our read and W1C.
         * The RTL only publishes DONE/ERROR (and raises the IRQ) once the job has retired. */
        uint32_t f = irq_save();
        st = tme_rd(ZB_TME_STATUS);
        if ((st & 1u) == 0u) {
            if (st & 6u) {
                tme_wr(ZB_TME_STATUS, 6u);
                (void)tme_rd(ZB_TME_STATUS);    /* the W1C has reached the PL: IRQ line is low */
            } else {
                st = g_tme_latched;              /* the ISR already took DONE/ERROR */
            }
            g_tme_latched = 0u;
            irq_restore(f);
            break;
        }
        irq_restore(f);
        if (zb_timer_ticks() > deadline) {
            tme_wr(ZB_TME_CTRL, ZB_TME_CTRL_ABORT | g_ctrl_irq);
            for (uint32_t spin = 0; spin < 100000u && (tme_rd(ZB_TME_STATUS) & 1u); ++spin) { }
            f = irq_save();
            tme_wr(ZB_TME_STATUS, 6u);
            (void)tme_rd(ZB_TME_STATUS);
            g_tme_latched = 0u;
            irq_restore(f);
            return -ZB_TME_E_TIMEOUT;
        }
    }
    if ((st & 6u) == 0u) return -ZB_TME_E_ARG;  /* no job was started (or it was already waited for) */
    if (cycles) *cycles = tme_rd(ZB_TME_CYCLES);
    if (st & 4u) return -(int)((st >> 8) & 0xFFu);
    if (!zb_npu_drain_hp0()) return -111;
    return 0;
}
#endif

int zb_tme_run(const struct zb_tme_walk *src, const struct zb_tme_walk *dst, uint32_t *cycles) {
    int rc = zb_tme_start(src, dst);
    return rc ? rc : zb_tme_wait(cycles);
}

/* ------------------------------------------------------------------ operator helpers */
static void walk_init(struct zb_tme_walk *w, uint32_t addr, uint32_t run) {
    w->addr = addr; w->run = run;
    for (int k = 0; k < 4; ++k) { w->cnt[k] = 1u; w->str[k] = 0; }
}
static void walk_dim(struct zb_tme_walk *w, int k, uint32_t cnt, int32_t str) { w->cnt[k] = cnt; w->str[k] = str; }

/* Dense destination of `total` bytes as one long run (or run x cnt when > 64 KiB). */
static int walk_dense(struct zb_tme_walk *w, uint32_t addr, uint64_t total) {
    walk_init(w, addr, 1u);
    if (total == 0u || total > TME_MAX_BYTES) return -ZB_TME_E_ARG;
    if (total <= TME_MAX_FIELD) { w->run = (uint32_t)total; return 0; }
    for (uint32_t r = TME_MAX_FIELD; r >= 256u; --r)
        if (total % r == 0u && total / r <= TME_MAX_FIELD) {
            w->run = r; walk_dim(w, 0, (uint32_t)(total / r), (int32_t)r);
            return 0;
        }
    return -ZB_TME_E_ARG;
}

static bool fits(uint64_t v) { return v >= 1u && v <= TME_MAX_FIELD; }

int zb_tme_copy(uint32_t dst, uint32_t src, uint32_t bytes) {
    struct zb_tme_walk s, d;
    uint32_t done = 0;
    if (bytes == 0u) return 0;
    if (walk_dense(&s, src, bytes) == 0) {
        walk_dense(&d, dst, bytes);
        return zb_tme_run(&s, &d, 0);
    }
    /* Size without a usable factorisation: 32 KiB blocks + tail. */
    if (bytes >= 32768u) {
        uint32_t blocks = bytes / 32768u;
        walk_init(&s, src, 32768u); walk_dim(&s, 0, blocks, 32768);
        walk_init(&d, dst, 32768u); walk_dim(&d, 0, blocks, 32768);
        int rc = zb_tme_run(&s, &d, 0);
        if (rc) return rc;
        done = blocks * 32768u;
    }
    if (done == bytes) return 0;
    walk_init(&s, src + done, bytes - done);
    walk_init(&d, dst + done, bytes - done);
    return zb_tme_run(&s, &d, 0);
}

int zb_tme_concat_c(uint32_t dst, uint32_t dst_c, uint32_t c_off,
                    uint32_t src, uint32_t h, uint32_t w, uint32_t src_c, uint32_t elem) {
    uint64_t run = (uint64_t)src_c * elem;
    if (!fits(run) || !fits(w) || !fits(h) || c_off + src_c > dst_c) return -ZB_TME_E_ARG;
    struct zb_tme_walk s, d;
    if (walk_dense(&s, src, run * w * h)) return -ZB_TME_E_ARG;
    walk_init(&d, dst + c_off * elem, (uint32_t)run);
    walk_dim(&d, 0, w, (int32_t)(dst_c * elem));
    walk_dim(&d, 1, h, (int32_t)(w * dst_c * elem));
    return zb_tme_run(&s, &d, 0);
}

int zb_tme_concat_h(uint32_t dst, uint32_t h_off, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                    uint32_t elem) {
    uint64_t row = (uint64_t)w * c * elem;
    if (row * (h_off + h) > TME_MAX_BYTES) return -ZB_TME_E_ARG;
    return zb_tme_copy(dst + (uint32_t)(row * h_off), src, (uint32_t)(row * h));
}

int zb_tme_slice_hwc(uint32_t dst, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                     uint32_t h0, uint32_t h1, uint32_t w0, uint32_t w1, uint32_t c0, uint32_t c1,
                     uint32_t elem) {
    if (h0 >= h1 || h1 > h || w0 >= w1 || w1 > w || c0 >= c1 || c1 > c) return -ZB_TME_E_ARG;
    uint64_t run = (uint64_t)(c1 - c0) * elem;
    if (!fits(run) || !fits(w1 - w0) || !fits(h1 - h0)) return -ZB_TME_E_ARG;
    struct zb_tme_walk s, d;
    walk_init(&s, src + ((h0 * w + w0) * c + c0) * elem, (uint32_t)run);
    walk_dim(&s, 0, w1 - w0, (int32_t)(c * elem));
    walk_dim(&s, 1, h1 - h0, (int32_t)(w * c * elem));
    if (walk_dense(&d, dst, run * (w1 - w0) * (h1 - h0))) return -ZB_TME_E_ARG;
    return zb_tme_run(&s, &d, 0);
}

int zb_tme_upsample_hwc(uint32_t dst, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                        uint32_t fy, uint32_t fx, uint32_t elem) {
    uint64_t run = (uint64_t)c * elem;
    if (!fits(run) || !fits(w) || !fits(h) || !fits(fx) || !fits(fy)) return -ZB_TME_E_ARG;
    struct zb_tme_walk s, d;
    walk_init(&s, src, (uint32_t)run);
    walk_dim(&s, 0, fx, 0);                         /* repeat each pixel fx times      */
    walk_dim(&s, 1, w, (int32_t)run);               /* along the row                   */
    walk_dim(&s, 2, fy, 0);                         /* repeat each row fy times        */
    walk_dim(&s, 3, h, (int32_t)(run * w));
    if (walk_dense(&d, dst, run * w * fx * h * fy)) return -ZB_TME_E_ARG;
    return zb_tme_run(&s, &d, 0);
}

int zb_tme_transpose2d(uint32_t dst, uint32_t src, uint32_t rows, uint32_t cols, uint32_t elem) {
    if (!fits(rows) || !fits(cols) || !fits(elem)) return -ZB_TME_E_ARG;
    struct zb_tme_walk s, d;
    walk_init(&s, src, elem);
    walk_dim(&s, 0, rows, (int32_t)(cols * elem));  /* walk down a source column ... */
    walk_dim(&s, 1, cols, (int32_t)elem);           /* ... for every column          */
    if (walk_dense(&d, dst, (uint64_t)rows * cols * elem)) return -ZB_TME_E_ARG;
    return zb_tme_run(&s, &d, 0);
}

int zb_tme_permute4(uint32_t dst, uint32_t src, const uint32_t dims[4], const uint32_t perm[4],
                    uint32_t elem) {
    uint64_t sstr[4], total = elem;
    unsigned seen = 0;
    for (int i = 3; i >= 0; --i) {
        if (!fits(dims[i]) || perm[i] > 3u) return -ZB_TME_E_ARG;
        sstr[i] = total;
        total *= dims[i];
        seen |= 1u << perm[i];
    }
    if (seen != 0xFu || !fits(elem) || total > TME_MAX_BYTES) return -ZB_TME_E_ARG;
    struct zb_tme_walk s, d;
    int k = 0;
    if (perm[3] == 3u && fits((uint64_t)dims[3] * elem)) {
        walk_init(&s, src, dims[3] * elem);         /* innermost axis kept: contiguous runs */
    } else {
        walk_init(&s, src, elem);
        walk_dim(&s, k++, dims[perm[3]], (int32_t)sstr[perm[3]]);
    }
    for (int i = 2; i >= 0; --i) walk_dim(&s, k++, dims[perm[i]], (int32_t)sstr[perm[i]]);
    if (walk_dense(&d, dst, total)) return -ZB_TME_E_ARG;
    return zb_tme_run(&s, &d, 0);
}
