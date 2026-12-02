#ifndef ZEDBOARD_NPU_DRIVER_H
#define ZEDBOARD_NPU_DRIVER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* =========================================================================
 * ZedBoard Zynq-7020 Memory Map (M_AXI_GP0 @ 0x43C0_0000, S_AXI_HP0 @ DDR3)
 * ========================================================================= */
#define ZB_NPU_BASE_ADDR          UINT32_C(0x43C00000)
#define ZB_NPU_CSR_BASE           (ZB_NPU_BASE_ADDR + UINT32_C(0x0000))
#define ZB_NPU_ISO_BASE           (ZB_NPU_BASE_ADDR + UINT32_C(0x1000))
#define ZB_NPU_EXT_BASE           (ZB_NPU_BASE_ADDR + UINT32_C(0x2000))

/* Uncached 16 MiB DDR3 carve-out dedicated to S_AXI_HP0 64-bit NPU DMA */
#define ZB_DMA_WINDOW_FIRST       UINT32_C(0x10000000)
#define ZB_DMA_WINDOW_LAST        UINT32_C(0x10FFFFFF)

/* Static sub-allocations inside the 16 MiB DMA window (64-byte aligned, non-overlapping) */
#define ZB_DMA_A_BUF              UINT32_C(0x10000000) /* 4 MiB for packed A */
#define ZB_DMA_B_SCRATCH          UINT32_C(0x10400000) /* 4 MiB for benchmark packed B */
#define ZB_DMA_C_BUF              UINT32_C(0x10800000) /* 2 MiB for packed C */
#define ZB_DMA_MLP_W1_BUF         UINT32_C(0x10A00000) /* 86,528 B pre-packed */
#define ZB_DMA_MLP_W2_BUF         UINT32_C(0x10A20000) /*  2,048 B pre-packed */
#define ZB_DMA_CNN_W1_BUF         UINT32_C(0x10A30000) /* 43,520 B pre-packed (85 tiles x 512 B) */
#define ZB_DMA_CNN_W2_BUF         UINT32_C(0x10A50000) /* 22,528 B pre-packed */

/* Non-cacheable JTAG status mailbox in top 256 B of the 16 MiB window (0x10FF_FF00) */
#define ZB_JTAG_MAILBOX_ADDR      UINT32_C(0x10FFFF00)
#define ZB_JTAG_MAILBOX_MAGIC     UINT32_C(0x5A424D42) /* "ZBMB" */

struct zb_jtag_mailbox {
    uint32_t magic;
    uint32_t state;         /* 1=RUNNING, 2=PASS, 3=FAIL, 0xDEAD=CPU_EXCEPTION */
    uint32_t stage;         /* 1=INIT, 2=GEMM_SWEEP, 3=MNIST_100, 4=GIC_IRQ, 5=DONE */
    uint32_t progress;      /* 0..100 image index (or exception vector id on fault) */
    uint32_t mlp_ok;
    uint32_t cnn_ok;
    uint32_t mismatches;
    uint32_t irq_count;
    uint32_t gemm256_cyc;
    uint32_t mlp_turbo_us;
    uint32_t cnn_turbo_us;
    uint32_t fault_pc;
    uint32_t fault_fsr;
    uint32_t fault_far;
};

/* ABI 1.0 CSR Offsets (0x0000) */
#define NPU_REG_ID                UINT32_C(0x00)
#define NPU_REG_CONTROL           UINT32_C(0x04)
#define NPU_REG_STATUS            UINT32_C(0x08)
#define NPU_REG_IRQ_ENABLE        UINT32_C(0x0C)
#define NPU_REG_IRQ_STATUS        UINT32_C(0x10)
#define NPU_REG_ERROR_CODE        UINT32_C(0x14)
#define NPU_REG_REJECT_STATUS     UINT32_C(0x18)
#define NPU_REG_ABI_VERSION       UINT32_C(0x1C)
#define NPU_REG_A_LO              UINT32_C(0x20)
#define NPU_REG_A_HI              UINT32_C(0x24)
#define NPU_REG_B_LO              UINT32_C(0x28)
#define NPU_REG_B_HI              UINT32_C(0x2C)
#define NPU_REG_C_LO              UINT32_C(0x30)
#define NPU_REG_C_HI              UINT32_C(0x34)
#define NPU_REG_M                 UINT32_C(0x38)
#define NPU_REG_N                 UINT32_C(0x3C)
#define NPU_REG_K                 UINT32_C(0x40)
#define NPU_REG_ACTION_INDEX      UINT32_C(0x44)
#define NPU_REG_ACTION_COUNT      UINT32_C(0x48)
#define NPU_REG_JOBS_COMPLETED    UINT32_C(0x4C)

#define NPU_ID_EXPECTED           UINT32_C(0x4E505530) /* "NPU0" */
#define NPU_ABI_EXPECTED          UINT32_C(0x00010000) /* v1.0   */
#define ZB_EXT_ID_EXPECTED        UINT32_C(0x5A454431) /* "ZED1" */

#define NPU_CTRL_START            UINT32_C(1)
#define NPU_CTRL_SOFT_RESET       UINT32_C(2)
#define NPU_STATUS_BUSY           UINT32_C(1)
#define NPU_STATUS_DONE           UINT32_C(2)
#define NPU_STATUS_ERROR          UINT32_C(4)
#define NPU_STATUS_QUIESCE        UINT32_C(9)
#define NPU_STATUS_IDLE           UINT32_C(16)

/* ZedBoard Extension & PL Performance Counter Offsets (0x2000) */
#define ZB_EXT_CTRL               UINT32_C(0x00) /* bit0 OPT_A_BROADCAST, bit1 PERF_CLEAR, bit2 OPT_TRIM_K, bit3 OPT_DMA_PIPE */
#define ZB_EXT_CNN_INT8           UINT32_C(0x10) /* bit4: legacy fixed MNIST 676x8x9 packed INT8 mode */
#define ZB_EXT_VGU_EN             UINT32_C(0x20) /* bit5: programmable VGU packed INT8 output (VGU v1)  */
#define ZB_EXT_VGU_RELU           UINT32_C(0x40) /* bit6: 1 = RELU [0,127], 0 = NONE [-128,127]        */
#define ZB_EXT_WG_EN              UINT32_C(0x80) /* bit7: direct 3x3 NHWC window generator for A (v1)  */
#define ZB_EXT_PK_EN              UINT32_C(0x100) /* bit8: 2x2 max-pool + compact NHWC output of a VGU job (v1) */
/* VGU v1 coefficient tables (offsets from ZB_NPU_EXT_BASE), one 32-bit word per output channel.
   The active job snapshots them at START; channel c of a job reads slot c (c < N <= 32). */
#define ZB_VGU_MAX_CHANNELS       UINT32_C(32)
#define ZB_EXT_VGU_BIAS_BASE      UINT32_C(0x400) /* 32 x INT32  (0x400..0x47C) */
#define ZB_EXT_VGU_M0_BASE        UINT32_C(0x480) /* 32 x UINT32 (0x480..0x4FC), M0 in [2^30, 2^31-1] */
#define ZB_EXT_VGU_SHIFT_BASE     UINT32_C(0x500) /* 32 x UINT8  (0x500..0x57C), S in [31, 62] */
/* Window generator v1 extension registers (offsets from ZB_NPU_EXT_BASE, sheet WG_B1_PROPOSAL). */
#define ZB_EXT_WG_GEOM            UINT32_C(0x600) /* [7:0] w, [15:8] h, [23:16] cin, [24] pad */
#define ZB_EXT_WG_CAP             UINT32_C(0x604) /* [7:0] version (0x01 = dense NHWC v1)     */
#define ZB_EXT_WG_STS             UINT32_C(0x608) /* [1:0] first geometry reject reason       */
#define ZB_WG_CAP_V1              UINT32_C(1)
#define ZB_WG_STS_CLEAR           UINT32_C(0)
#define ZB_WG_STS_EMPTY_OR_NARROW UINT32_C(1)
#define ZB_WG_STS_ROW_CAP         UINT32_C(2)
#define ZB_WG_STS_MK_MISMATCH     UINT32_C(3)
#define ZB_WG_PACK_GEOM(w, h, cin, pad) \
    (((uint32_t)(w) & 0xFFu) | (((uint32_t)(h) & 0xFFu) << 8) | \
     (((uint32_t)(cin) & 0xFFu) << 16) | (((uint32_t)(pad) & 1u) << 24))
/* Pool/pack v1 extension registers (offsets from ZB_NPU_EXT_BASE, sheet PK_C1_PROPOSAL). */
#define ZB_EXT_PK_GEOM            UINT32_C(0x700) /* [7:0] wout, [15:8] hout, [17:16] op (0 = max 2x2/s2) */
#define ZB_EXT_PK_CAP             UINT32_C(0x704) /* [7:0] version, [15:8] max wout, [23:16] max channels */
#define ZB_EXT_PK_STS             UINT32_C(0x708) /* [2:0] first pool reject reason       */
#define ZB_PK_CAP_V1              UINT32_C(0x00208001)
#define ZB_PK_OP_MAX2X2           UINT32_C(0)
#define ZB_PK_STS_CLEAR           UINT32_C(0)
#define ZB_PK_STS_MODE            UINT32_C(1)
#define ZB_PK_STS_OP              UINT32_C(2)
#define ZB_PK_STS_GEOM            UINT32_C(3)
#define ZB_PK_STS_M_MISMATCH      UINT32_C(4)
#define ZB_PK_STS_CHANNELS        UINT32_C(5)
#define ZB_PK_PACK_GEOM(wout, hout, op) \
    (((uint32_t)(wout) & 0xFFu) | (((uint32_t)(hout) & 0xFFu) << 8) | (((uint32_t)(op) & 3u) << 16))
#define ZB_VGU_M0_MIN             UINT32_C(0x40000000)
#define ZB_VGU_M0_MAX             UINT32_C(0x7FFFFFFF)
#define ZB_VGU_SHIFT_MIN          31u
#define ZB_VGU_SHIFT_MAX          62u
#define ZB_EXT_OPT_TRIM_K         UINT32_C(0x4)  /* A/B chunk reads fetch only valid_k words      (v2 bitstream) */
#define ZB_EXT_OPT_DMA_PIPE       UINT32_C(0x8)  /* up to 4 read bursts in flight + 1 beat/cycle C store (v2) */
#define ZB_EXT_ID                 UINT32_C(0x04)
#define ZB_PERF_LAST_TOTAL        UINT32_C(0x08)
#define ZB_PERF_LAST_COMP         UINT32_C(0x0C)
#define ZB_PERF_LAST_DMA_RD       UINT32_C(0x10)
#define ZB_PERF_LAST_DMA_WR       UINT32_C(0x14)
#define ZB_PERF_LAST_OVERLAP      UINT32_C(0x18)
#define ZB_PERF_SUM_TOTAL_LO      UINT32_C(0x1C)
#define ZB_PERF_SUM_TOTAL_HI      UINT32_C(0x20)
#define ZB_PERF_SUM_COMP          UINT32_C(0x24)
#define ZB_PERF_SUM_DMA_RD        UINT32_C(0x28)
#define ZB_PERF_SUM_OVERLAP       UINT32_C(0x2C)
#define ZB_PERF_CLK_HZ            UINT32_C(0x30)

struct zb_npu_perf {
    uint32_t last_total_cyc;
    uint32_t last_comp_cyc;
    uint32_t last_dma_rd_cyc;
    uint32_t last_dma_wr_cyc;
    uint32_t last_overlap_cyc;
    uint64_t sum_total_cyc;
    uint32_t sum_comp_cyc;
    uint32_t sum_dma_rd_cyc;
    uint32_t sum_overlap_cyc;
    uint32_t pl_clk_hz;
};

void     zb_platform_early_init(void);
int      zb_npu_init(bool use_gic_irq);
void     zb_npu_set_a_broadcast(bool enable, bool clear_perf); /* Turbo: enable=true also applies the DMA opts */
/* Writes EXT_CTRL and returns its readback. dma_opts may carry ZB_EXT_OPT_*, ZB_EXT_CNN_INT8,
   ZB_EXT_VGU_EN and ZB_EXT_VGU_RELU; bits the loaded bitstream does not implement are dropped. */
uint32_t zb_npu_set_ext(bool a_broadcast, uint32_t dma_opts, bool clear_perf);
uint32_t zb_npu_read_ext_ctrl(void);
/* NPU_ID, ABI_VERSION and EXT_ID readback of the loaded bitstream. */
void     zb_npu_read_ident(uint32_t *npu_id, uint32_t *abi_version, uint32_t *ext_id);
bool     zb_npu_has_cnn_int8(void);
/* VGU v1 capability (EXT_CTRL bits 5 and 6 implemented), probed by zb_npu_init(). */
bool     zb_npu_has_vgu(void);
/* Direct 3x3 window generator v1 capability (probed via idle EXT_CTRL bit 7 + WG_CAP). */
bool     zb_npu_has_wg(void);
uint32_t zb_npu_wg_version(void);
/* Stage and verify wg_geom (returns 0, -22 on out-of-range fields, -95 if WG absent, -5 on readback mismatch). */
int      zb_npu_set_wg_geom(uint32_t w, uint32_t h, uint32_t cin, uint32_t pad);
int      zb_npu_read_wg_geom(uint32_t *geom);
int      zb_npu_read_wg_status(uint32_t *reason);
/* Pool/pack v1 capability (probed via idle EXT_CTRL bit 8 + PK_CAP); pk_cap returns 0 when absent. */
bool     zb_npu_has_pk(void);
uint32_t zb_npu_pk_cap(void);
/* Stage and verify pk_geom (returns 0, -22 on out-of-range fields, -95 if PK absent, -5 on readback mismatch). */
int      zb_npu_set_pk_geom(uint32_t wout, uint32_t hout, uint32_t op);
int      zb_npu_read_pk_geom(uint32_t *geom);
int      zb_npu_read_pk_status(uint32_t *reason);
/* Full data write barrier before handing staged uncached DDR buffers to the NPU. */
void     zb_npu_write_barrier(void);
/* Write bias/M0/shift for channels 0..channels-1 into the VGU tables. Values are not range
   checked here: the NPU rejects out-of-contract M0/S for c < N at START (ERROR_CODE 1), and
   callers validate their model at load time. Returns 0, -22 for bad arguments, or -95 when the
   bitstream has no VGU (the table addresses would answer SLVERR). Must not be called while BUSY. */
int      zb_npu_load_vgu_params(const int32_t *bias, const uint32_t *m0,
                                const uint8_t *shift, uint32_t channels);
/* Read the tables back (diagnostics / channel-order checks). Same return codes. */
int      zb_npu_read_vgu_params(int32_t *bias, uint32_t *m0, uint8_t *shift, uint32_t channels);
uint32_t zb_npu_dma_opts_supported(void);    /* ZB_EXT_OPT_* bits implemented by the loaded bitstream */
void     zb_npu_set_turbo_dma_opts(uint32_t opts); /* default: all supported */
uint32_t zb_npu_turbo_dma_opts(void);
int      zb_npu_run_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                         uint32_t m, uint32_t n, uint32_t k);
/* Polling submission with elapsed START-to-DONE timer ticks on success. */
int      zb_npu_profile_gemm(uint32_t a_phys, uint32_t b_phys, uint32_t c_phys,
                             uint32_t m, uint32_t n, uint32_t k, uint64_t *ticks);
void     zb_npu_read_perf(struct zb_npu_perf *out);
/* Wait until every PL write accepted by S_AXI_HP0 has left the AFI FIFOs (UG585 B.3), then DSB+ISB.
   Used after any PL DMA writer (GEMM C store, Tensor Move Engine). false = timeout / PL in reset. */
bool     zb_npu_drain_hp0(void);
/* IRQ_F2P[0] (GIC SPI 61) is shared: NPU IRQ OR Tensor Move Engine IRQ. A second source registers its
   handler here; the ISR calls it first and only treats the interrupt as a GEMM completion when the NPU
   IRQ_STATUS is non-zero. NULL removes the handler. */
void     zb_npu_set_aux_irq_handler(void (*handler)(void));
uint32_t zb_npu_irq_count(void);
/* Test hook: gate GIC SPI 61 at the distributor to emulate a lost NPU interrupt.
 * Re-enabling clears any stale distributor pending state first. */
void     zb_npu_test_set_irq_line(bool enabled);
uint64_t zb_timer_ticks(void);
uint64_t zb_ticks_to_us_x100(uint64_t ticks);
void     zb_uart_puts(const char *s);
void     zb_uart_printf(const char *fmt, ...);
void     zb_uart_flush(void);

volatile struct zb_jtag_mailbox *zb_mailbox(void);

#ifdef ZEDBOARD_HOST_EMULATION
void    *zb_phys_ptr(uint32_t phys_addr);
/* Host-only: emulate a bitstream with or without VGU / WG (also ZB_HOST_NO_VGU=1 / ZB_HOST_NO_WG=1). */
void     zb_host_set_vgu_present(bool present);
void     zb_host_set_wg_present(bool present);
void     zb_host_set_pk_present(bool present);   /* also ZB_HOST_NO_PK=1 */
#else
static inline void *zb_phys_ptr(uint32_t phys_addr) { return (void *)(uintptr_t)phys_addr; }
#endif

#endif /* ZEDBOARD_NPU_DRIVER_H */
