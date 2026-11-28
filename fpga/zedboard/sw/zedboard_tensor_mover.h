#ifndef ZEDBOARD_TENSOR_MOVER_H
#define ZEDBOARD_TENSOR_MOVER_H
/* Tensor Move Engine (TME, rtl/npu_tensor_mover.sv) at ZB_NPU_EXT_BASE + 0x100.
 *
 * DDR -> DDR byte-granular gather/scatter DMA for the layout operators the GEMM engine does not do:
 * Concat / Slice, nearest-neighbour Upsample, Transpose / Permute, Reshape / Flatten (copy).
 *
 * A job is two walks over one byte stream. Each walk is
 *     for i4 < cnt[3], i3 < cnt[2], i2 < cnt[1], i1 < cnt[0]:
 *         run contiguous bytes at addr + i1*str[0] + i2*str[1] + i3*str[2] + i4*str[3]
 * The source walk's bytes, in that order, are written to the destination walk's bytes, in its order.
 * run and every cnt are 1..65535, strides are signed bytes (0 = repeat), both walks must cover the
 * same byte count (<= 16 MiB), and every byte must lie in the 16 MiB DMA window. Any alignment works;
 * long contiguous runs are fastest (bursts of up to 128 bytes), element-sized runs (transpose) cost
 * one AXI read burst per element.
 *
 * Bitstream support: only bitstreams that contain the TME decode 0x2100..0x21FF. On an older bitstream
 * that range answers SLVERR, which the Cortex-A9 takes as a data abort, so call these functions only
 * with a matching bitstream. Nothing else in the driver touches the TME.
 *
 * The TME and the NPU share the S_AXI_HP0 master. A TME job may be started while a GEMM runs; the
 * hardware serialises bus ownership (the TME takes the bus when the NPU has nothing in flight and
 * keeps it until its job retires). Results are only guaranteed when the two jobs touch disjoint memory.
 */
#include <stdbool.h>
#include <stdint.h>

#define ZB_TME_BASE_OFF        UINT32_C(0x100)        /* inside ZB_NPU_EXT_BASE */
#define ZB_TME_ID              UINT32_C(0x00)
#define ZB_TME_CTRL            UINT32_C(0x04)         /* W: bit0 START, bit1 ABORT; RW: bit2 IRQ_EN */
#define ZB_TME_STATUS          UINT32_C(0x08)         /* bit0 BUSY, bit1 DONE (W1C), bit2 ERROR (W1C), [15:8] code */
#define ZB_TME_CYCLES          UINT32_C(0x0C)         /* PL cycles of the last job */
#define ZB_TME_TOTAL           UINT32_C(0x10)         /* bytes of the last validated job */
#define ZB_TME_CAPS            UINT32_C(0x14)         /* [15:0] FIFO bytes, [19:16] reads, [23:20] writes, [31:24] dims */
#define ZB_TME_SRC             UINT32_C(0x20)         /* ADDR, RUN, CNT1, STR1 .. CNT4, STR4 */
#define ZB_TME_DST             UINT32_C(0x50)

#define ZB_TME_ID_EXPECTED     UINT32_C(0x544D4531)   /* "TME1" */
#define ZB_TME_CTRL_START      UINT32_C(1)
#define ZB_TME_CTRL_ABORT      UINT32_C(2)
#define ZB_TME_CTRL_IRQ_EN     UINT32_C(4)

/* Error codes (STATUS[15:8]); zb_tme_run() returns their negative. */
#define ZB_TME_E_DESC          1   /* run / count zero or > 65535 */
#define ZB_TME_E_SIZE          2   /* source and destination byte counts differ */
#define ZB_TME_E_BIG           3   /* more than 16 MiB */
#define ZB_TME_E_RANGE         4   /* a burst would leave the DMA window (checked before it is issued) */
#define ZB_TME_E_RRESP         5
#define ZB_TME_E_BRESP         6
#define ZB_TME_E_PROTO         7
#define ZB_TME_E_ABORT         8
#define ZB_TME_E_TIMEOUT       110 /* software: no completion within 2 s, job aborted */
#define ZB_TME_E_ARG           22  /* software: shape does not fit the descriptor limits */

struct zb_tme_walk {
    uint32_t addr;
    uint32_t run;
    uint32_t cnt[4];
    int32_t  str[4];
};

bool zb_tme_present(void);   /* reads TME_ID: see the bitstream note above */

/* Route TME completion to IRQ_F2P[0] (needs zb_npu_init(true)). The shared handler acknowledges the TME
 * and never reports it as a GEMM completion; zb_tme_wait() works the same with or without it. */
void zb_tme_set_irq(bool enable);

/* Run one job and wait for it (polling, 2 s timeout). Returns 0 or -code. cycles may be NULL.
 * zb_tme_wait() returns 0 only for a job that reported DONE; without a started job it returns
 * -ZB_TME_E_ARG (same on hardware and in host emulation). */
int zb_tme_run(const struct zb_tme_walk *src, const struct zb_tme_walk *dst, uint32_t *cycles);
/* Non-blocking pair: start, then wait. */
int zb_tme_start(const struct zb_tme_walk *src, const struct zb_tme_walk *dst);
int zb_tme_wait(uint32_t *cycles);

/* ---- operator helpers (all tensors dense, row-major; HWC = channels innermost; elem = bytes) ---- */
/* Reshape / Flatten when the byte order changes buffer: dst[0..bytes) = src[0..bytes). */
int zb_tme_copy(uint32_t dst, uint32_t src, uint32_t bytes);
/* Concat along C: write src (h x w x src_c) into channels [c_off, c_off + src_c) of dst (h x w x dst_c).
 * Call once per input tensor. */
int zb_tme_concat_c(uint32_t dst, uint32_t dst_c, uint32_t c_off,
                    uint32_t src, uint32_t h, uint32_t w, uint32_t src_c, uint32_t elem);
/* Concat along H (or any outer axis): a plain copy to dst + row offset; provided for symmetry. */
int zb_tme_concat_h(uint32_t dst, uint32_t h_off, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                    uint32_t elem);
/* Slice src (h x w x c) to [h0,h1) x [w0,w1) x [c0,c1), dense output. */
int zb_tme_slice_hwc(uint32_t dst, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                     uint32_t h0, uint32_t h1, uint32_t w0, uint32_t w1, uint32_t c0, uint32_t c1,
                     uint32_t elem);
/* Nearest-neighbour upsample by integer factors: dst (h*fy x w*fx x c). */
int zb_tme_upsample_hwc(uint32_t dst, uint32_t src, uint32_t h, uint32_t w, uint32_t c,
                        uint32_t fy, uint32_t fx, uint32_t elem);
/* 2-D transpose: dst (cols x rows) = src (rows x cols)^T. */
int zb_tme_transpose2d(uint32_t dst, uint32_t src, uint32_t rows, uint32_t cols, uint32_t elem);
/* General permutation of up to 4 axes: dst axis i = src axis perm[i]; dims are the source shape
 * (outermost first). Unused leading axes have dim 1. Example NCHW -> NHWC: perm = {0, 2, 3, 1}. */
int zb_tme_permute4(uint32_t dst, uint32_t src, const uint32_t dims[4], const uint32_t perm[4],
                    uint32_t elem);

#endif /* ZEDBOARD_TENSOR_MOVER_H */
