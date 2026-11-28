/* Shared layout between the ZedBoard demo firmware and the PC side
 * (scripts/demo_server.tcl, sw/demo/zedboard_demo.py). All fields are little-endian 32-bit.
 * Everything lives inside the 16 MiB non-cacheable DMA window, outside every NPU buffer. */
#ifndef ZEDBOARD_DEMO_PROTOCOL_H
#define ZEDBOARD_DEMO_PROTOCOL_H

#include <stdint.h>

#define ZB_DEMO_CTL_ADDR      UINT32_C(0x10C00000) /* 64 B control block            */
#define ZB_DEMO_RES_ADDR      UINT32_C(0x10C01000) /* max_images x 128 B results    */
#define ZB_DEMO_IMG_ADDR      UINT32_C(0x10D00000) /* max_images x 784 B int8 input */
#define ZB_DEMO_MAX_IMAGES    UINT32_C(2048)       /* 1.53 MiB of images, 256 KiB results */

#define ZB_DEMO_MAGIC         UINT32_C(0x5A42444D) /* "ZBDM" */
#define ZB_DEMO_FW_VERSION    UINT32_C(0x00010001)

/* ctl.cmd (written by host) */
#define ZB_DEMO_CMD_NONE        0u
#define ZB_DEMO_CMD_RUN_IMAGES  1u  /* images at ZB_DEMO_IMG_ADDR */
#define ZB_DEMO_CMD_RUN_BUILTIN 2u  /* the 100 validation images compiled into firmware */
#define ZB_DEMO_CMD_QUIT        3u

/* ctl.flags */
#define ZB_DEMO_F_MLP      (1u << 0)
#define ZB_DEMO_F_CNN      (1u << 1)
#define ZB_DEMO_F_CPU_REF  (1u << 2)  /* also run the CPU reference and compare bit-exact */
#define ZB_DEMO_F_NPU_STD  (1u << 3)  /* ABI 1.0 standard path instead of Turbo (A broadcast) */

#define ZB_DEMO_F_RAW      (1u << 4)
#define ZB_DEMO_F_FUSED    (1u << 5)
#define ZB_DEMO_F_DIAG     (1u << 6)  /* CNN-only: mlp_logits[0..5] return stage ticks, bytes, errors */

/* ctl.status (written by firmware) */
#define ZB_DEMO_ST_OK         0u
#define ZB_DEMO_ST_BAD_CMD    1u
#define ZB_DEMO_ST_BAD_COUNT  2u
#define ZB_DEMO_ST_NPU_ERROR  3u

/* result.flags */
#define ZB_DEMO_R_MLP_MATCH  (1u << 0)
#define ZB_DEMO_R_CNN_MATCH  (1u << 1)
#define ZB_DEMO_R_MLP_RAN    (1u << 8)
#define ZB_DEMO_R_CNN_RAN    (1u << 9)
#define ZB_DEMO_R_CPU_RAN    (1u << 10)

struct zb_demo_ctl {                 /* 16 words = 64 B */
    uint32_t magic;          /* fw */
    uint32_t fw_version;     /* fw */
    uint32_t seq;            /* host: increment per request */
    uint32_t cmd;            /* host */
    uint32_t count;          /* host */
    uint32_t flags;          /* host */
    uint32_t builtin_start;  /* host */
    uint32_t done_seq;       /* fw: = seq when the request finished */
    uint32_t status;         /* fw */
    uint32_t npu_rc;         /* fw: driver return code on NPU error */
    uint32_t processed;      /* fw */
    uint32_t pl_clk_hz;      /* fw: PERF_CLK_HZ register (bitstream constant) */
    uint32_t max_images;     /* fw */
    uint32_t batch_us;       /* fw: wall time of the whole request */
    uint32_t dma_opts;       /* fw: ZB_EXT_OPT_* used on the Turbo path (0 on a v1 bitstream) */
    uint32_t cnn_fused; /* active convolution layout in this request */
};

struct zb_demo_result {              /* 32 words = 128 B */
    uint32_t label;          /* 0..9 for built-in images, 0xFF otherwise */
    uint32_t mlp_pred;       /* NPU prediction, 0xFF if not run */
    uint32_t cnn_pred;
    uint32_t mlp_cpu_pred;   /* CPU reference prediction, 0xFF if not run */
    uint32_t cnn_cpu_pred;
    uint32_t flags;          /* ZB_DEMO_R_* */
    uint32_t mlp_npu_ticks;  /* ARM global timer ticks (333.333 MHz), whole ARM+NPU path */
    uint32_t cnn_npu_ticks;
    uint32_t mlp_cpu_ticks;
    uint32_t cnn_cpu_ticks;
    uint32_t mlp_pl_cyc;     /* PL START->DONE cycles summed over the network's GEMMs */
    uint32_t cnn_pl_cyc;
    int32_t  mlp_logits[10]; /* NPU logits */
    int32_t  cnn_logits[10];
};

typedef char zb_demo_ctl_size_check[(sizeof(struct zb_demo_ctl) == 64) ? 1 : -1];
typedef char zb_demo_result_size_check[(sizeof(struct zb_demo_result) == 128) ? 1 : -1];

#endif /* ZEDBOARD_DEMO_PROTOCOL_H */
