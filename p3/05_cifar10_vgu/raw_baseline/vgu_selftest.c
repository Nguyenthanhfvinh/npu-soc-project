/* Directed VGU dispatch self-test through the driver ABI (host emulation or ZedBoard).
 * Checks channel order over all 32 coefficient slots, M/N partial tiles and padded lanes,
 * RAW -> VGU -> RAW configuration transitions, rejection before DMA of out-of-contract
 * parameters, argument checks and (host only) the unsupported-capability path.
 * Expected bytes come from artifacts/directed.json (VGU-P-05), not from this file. */
#include "zedboard_npu_driver.h"
#include "directed.h"
#include <string.h>
#ifdef ZEDBOARD_HOST_EMULATION
#include <stdio.h>
#endif

#define A_PHYS ZB_DMA_A_BUF
#define B_PHYS ZB_DMA_B_SCRATCH
#define C_PHYS ZB_DMA_C_BUF
#define C_WATCH 65536u   /* bytes of C watched for stray writes */
#define POISON 0x5Au
#define VGU_RELU_BITS (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU)

static unsigned checks, failures, first_failure;

static void expect(int ok, const char *name) {
    ++checks;
    if (ok) return;
    if (!failures) first_failure = checks;
    ++failures;
#ifdef ZEDBOARD_HOST_EMULATION
    printf("FAIL %u: %s\n", checks, name);
#else
    zb_uart_printf("FAIL %u: %s\n", checks, name);
#endif
}

static unsigned groups(unsigned v, unsigned g) { return (v + g - 1) / g; }

/* HAS 6.6 packing of row-major A[m][k] and B[k][n]; A is replicated across N tiles. */
static void pack(unsigned m, unsigned n, unsigned k, const int8_t *a, const int8_t *b) {
    unsigned mt = groups(m, 8), nt = groups(n, 8), q = groups(k, 64);
    int8_t *pa = zb_phys_ptr(A_PHYS), *pb = zb_phys_ptr(B_PHYS);
    memset(pa, 0, mt*nt*q*512u);
    memset(pb, 0, mt*nt*q*512u);
    for (unsigned t = 0; t < mt*nt; ++t)
        for (unsigned c = 0; c < q; ++c)
            for (unsigned u = 0; u < 64 && c*64 + u < k; ++u)
                for (unsigned i = 0; i < 8; ++i) {
                    unsigned row = t / nt * 8 + i, col = t % nt * 8 + i, kk = c*64 + u;
                    if (row < m) pa[(t*q + c)*512 + 8*u + i] = a[row*k + kk];
                    if (col < n) pb[(t*q + c)*512 + 8*u + i] = b[kk*n + col];
                }
}

static void poison(void) { memset(zb_phys_ptr(C_PHYS), POISON, C_WATCH); }
static int untouched_from(unsigned offset) {
    const uint8_t *c = zb_phys_ptr(C_PHYS);
    for (unsigned i = offset; i < C_WATCH; ++i) if (c[i] != POISON) return 0;
    return 1;
}
static int run(unsigned m, unsigned n, unsigned k) {
    return zb_npu_run_gemm(A_PHYS, B_PHYS, C_PHYS, m, n, k);
}
static int set_mode(uint32_t bits) { return zb_npu_set_ext(false, bits, false) == bits; }

/* VGU-P-05 10x17 sequence: A = I(10), B = acc, so C = acc exactly; jobs RAW, VGU_RELU, RAW. */
static int8_t mat_a[16*64], mat_b[64*32];
static void test_sequence(void) {
    memset(mat_a, 0, sizeof(mat_a));
    for (unsigned r = 0; r < SEQ_M; ++r) mat_a[r*SEQ_M + r] = 1;
    pack(SEQ_M, SEQ_N, SEQ_M, mat_a, seq_acc);
    expect(zb_npu_load_vgu_params(seq_bias, seq_m0, seq_shift, SEQ_N) == 0, "sequence: load params");
    for (unsigned j = 0; j < SEQ_JOBS; ++j) {
        expect(set_mode(seq_mode[j]), "sequence: EXT_CTRL mode readback");
        poison();
        expect(run(SEQ_M, SEQ_N, SEQ_M) == 0, "sequence: job accepted");
        expect(memcmp(zb_phys_ptr(C_PHYS), seq_expected[j], seq_bytes[j]) == 0,
               "sequence: C span bytes incl. padded lanes (directed.json)");
        expect(untouched_from(seq_bytes[j]), "sequence: no write beyond C span");
    }
}

/* All 32 slots and four N tiles, M tail: acc = 2r, bias = 2c, M0/2^S = 1/2 -> y = r + c (RELU)
 * and y = r + c - 16 (NONE, bias = 2(c - 16)). Rows 13..15 of the last row tile are padded. */
static void test_channel_order(void) {
    enum { M = 13, N = 32, K = 1 };
    int32_t bias[N];
    uint32_t m0[N];
    uint8_t shift[N];
    for (unsigned r = 0; r < M; ++r) mat_a[r] = (int8_t)r;
    for (unsigned c = 0; c < N; ++c) mat_b[c] = 2;
    pack(M, N, K, mat_a, mat_b);
    for (int relu = 1; relu >= 0; --relu) {
        for (unsigned c = 0; c < N; ++c) {
            bias[c] = relu ? 2*(int32_t)c : 2*((int32_t)c - 16);
            m0[c] = UINT32_C(1) << 30;
            shift[c] = 31;
        }
        expect(zb_npu_load_vgu_params(bias, m0, shift, N) == 0, "channels: load 32 slots");
        int32_t rb[N]; uint32_t rm[N]; uint8_t rs[N];
        expect(zb_npu_read_vgu_params(rb, rm, rs, N) == 0 && !memcmp(rb, bias, sizeof(rb)) &&
               !memcmp(rm, m0, sizeof(rm)) && !memcmp(rs, shift, sizeof(rs)), "channels: readback");
        expect(set_mode(relu ? VGU_RELU_BITS : ZB_EXT_VGU_EN), "channels: mode readback");
        poison();
        expect(run(M, N, K) == 0, "channels: job accepted");
        const int8_t *c8 = zb_phys_ptr(C_PHYS);
        int ok = 1;
        for (unsigned row = 0; row < 16; ++row)
            for (unsigned c = 0; c < N; ++c) {
                int want = row < M ? (int)(row + c) - (relu ? 0 : 16) : 0;
                ok &= c8[(row/8*4 + c/8)*64 + row%8*8 + c%8] == want;
            }
        expect(ok, relu ? "channels: RELU tile bytes, slot c -> channel c"
                        : "channels: NONE tile bytes, slot c -> channel c");
        expect(untouched_from(2*4*64), "channels: no write beyond C span");
    }
}

/* VGU-P-05 scalar cases as one M=1, N=17 job: acc + bias is split into a GEMM part over 64 K
 * lanes and an INT32 bias (only the sum enters the VGU), covering INT32 extrema, ties at
 * S = 31/33/62, both saturation edges, the ReLU edge and M0 = 2^30 / 2^31-1. */
static void test_scalars(void) {
    enum { N = SCALAR_COUNT, K = 64 };
    int32_t bias[N];
    uint32_t m0[N];
    uint8_t shift[N];
    memset(mat_a, 0, sizeof(mat_a));
    memset(mat_b, 0, sizeof(mat_b));
    for (unsigned k = 0; k < K; ++k) mat_a[k] = 1;
    for (unsigned c = 0; c < N; ++c) {
        int64_t target = scalars[c].acc + scalars[c].bias;
        int64_t part = target > 64*127 ? 64*127 : target < -64*128 ? -64*128 : target, rem = part;
        for (unsigned k = 0; k < K; ++k) {
            int64_t v = rem > 127 ? 127 : rem < -128 ? -128 : rem;
            mat_b[k*N + c] = (int8_t)v;
            rem -= v;
        }
        bias[c] = (int32_t)(target - part);
        m0[c] = scalars[c].m0;
        shift[c] = scalars[c].shift;
    }
    pack(1, N, K, mat_a, mat_b);
    expect(zb_npu_load_vgu_params(bias, m0, shift, N) == 0, "scalars: load params");
    for (int relu = 1; relu >= 0; --relu) {
        expect(set_mode(relu ? VGU_RELU_BITS : ZB_EXT_VGU_EN), "scalars: mode readback");
        poison();
        expect(run(1, N, K) == 0, "scalars: job accepted");
        const int8_t *c8 = zb_phys_ptr(C_PHYS);
        int ok = 1;
        for (unsigned t = 0; t < 3; ++t)
            for (unsigned i = 0; i < 8; ++i)
                for (unsigned j = 0; j < 8; ++j) {
                    unsigned c = t*8 + j;
                    int want = i == 0 && c < N ? (relu ? scalars[c].relu : scalars[c].none) : 0;
                    ok &= c8[t*64 + i*8 + j] == want;
                }
        expect(ok, relu ? "scalars: RELU results and padded lanes" : "scalars: NONE results and padded lanes");
        expect(untouched_from(3*64), "scalars: no write beyond C span");
    }
}

/* VGU-Q-13 / A-04: out-of-contract jobs are rejected (BAD_DIM) with zero DMA writes, and the
 * next legal job still runs. Slots at c >= N are not validated. */
static void reject_case(uint32_t bits, unsigned n, const char *name) {
    expect(set_mode(bits), "reject: mode readback");
    poison();
    expect(run(SEQ_M, n, SEQ_M) == -1, name);
    expect(untouched_from(0), "reject: zero C writes");
}
static void test_rejections(void) {
    int32_t bias[32];
    uint32_t m0[32];
    uint8_t shift[32];
    static const struct { unsigned slot; uint32_t m0; uint8_t shift; const char *name; } bad[] = {
        {0, 0x3FFFFFFFu, 31, "reject: M0 = 2^30 - 1"},
        {16, 0x80000000u, 31, "reject: M0 = 2^31 (last active channel)"},
        {5, 0u, 40, "reject: M0 = 0"},
        {9, 0x40000000u, 30, "reject: S = 30"},
        {3, 0x40000000u, 63, "reject: S = 63"},
    };
    memset(mat_a, 0, sizeof(mat_a));
    for (unsigned r = 0; r < SEQ_M; ++r) mat_a[r*SEQ_M + r] = 1;
    pack(SEQ_M, 32, SEQ_M, mat_a, mat_b);   /* B content is irrelevant here */
    for (unsigned i = 0; i < sizeof(bad)/sizeof(bad[0]); ++i) {
        memcpy(bias, seq_bias, sizeof(seq_bias));
        memcpy(m0, seq_m0, sizeof(seq_m0));
        memcpy(shift, seq_shift, sizeof(seq_shift));
        m0[bad[i].slot] = bad[i].m0;
        shift[bad[i].slot] = bad[i].shift;
        expect(zb_npu_load_vgu_params(bias, m0, shift, SEQ_N) == 0, "reject: load params");
        reject_case(VGU_RELU_BITS, SEQ_N, bad[i].name);
    }
    /* Legal again; an invalid slot outside [0, N) must be ignored. */
    for (unsigned c = 0; c < 32; ++c) { bias[c] = 0; m0[c] = 0; shift[c] = 0; }
    memcpy(bias, seq_bias, sizeof(seq_bias));
    memcpy(m0, seq_m0, sizeof(seq_m0));
    memcpy(shift, seq_shift, sizeof(seq_shift));
    expect(zb_npu_load_vgu_params(bias, m0, shift, 32) == 0, "reject: load 32 slots");
    expect(set_mode(VGU_RELU_BITS), "reject: mode readback");
    expect(run(SEQ_M, SEQ_N, SEQ_M) == 0, "accept: invalid slots at c >= N are ignored");
    reject_case(VGU_RELU_BITS, 18, "reject: invalid slot 17 once N = 18");
    for (unsigned c = SEQ_N; c < 32; ++c) { m0[c] = 0x40000000u; shift[c] = 31; }
    expect(zb_npu_load_vgu_params(bias, m0, shift, 32) == 0, "reject: load 32 valid slots");
    reject_case(VGU_RELU_BITS, 33, "reject: N = 33 with VGU");
    if (zb_npu_has_cnn_int8())
        reject_case(VGU_RELU_BITS | ZB_EXT_CNN_INT8, SEQ_N, "reject: CNN_INT8 and VGU_EN together");
    expect(set_mode(0), "recover: raw mode readback");
    poison();
    expect(run(SEQ_M, SEQ_N, SEQ_M) == 0, "recover: raw job after rejections");
    expect(untouched_from(6*256), "recover: raw C span is 256 B per tile");
}

static void test_arguments(void) {
    int32_t bias[33] = {0};
    uint32_t m0[33] = {0};
    uint8_t shift[33] = {0};
    expect(zb_npu_load_vgu_params(bias, m0, shift, 0) == -22, "args: zero channels");
    expect(zb_npu_load_vgu_params(bias, m0, shift, 33) == -22, "args: 33 channels");
    expect(zb_npu_load_vgu_params(NULL, m0, shift, 1) == -22, "args: null bias");
    expect(zb_npu_read_vgu_params(bias, m0, NULL, 1) == -22, "args: null readback");
}

#ifdef ZEDBOARD_HOST_EMULATION
/* An older bitstream: bits 5/6 read back 0 and the tables are never touched. */
static void test_no_vgu(void) {
    zb_host_set_vgu_present(false);
    expect(!zb_npu_has_vgu(), "no-vgu: capability reported absent");
    expect(zb_npu_load_vgu_params(seq_bias, seq_m0, seq_shift, SEQ_N) == -95, "no-vgu: load refused");
    expect(zb_npu_set_ext(false, VGU_RELU_BITS, false) == 0, "no-vgu: VGU bits read back 0");
    zb_host_set_vgu_present(true);
    expect(zb_npu_has_vgu(), "no-vgu: capability restored");
}
#endif

static void run_all(void) {
    expect(zb_npu_init(false) == 0, "init");
    uint32_t id, abi, ext;
    zb_npu_read_ident(&id, &abi, &ext);
    expect(id == NPU_ID_EXPECTED && abi == NPU_ABI_EXPECTED && ext == ZB_EXT_ID_EXPECTED, "identity");
    expect(zb_npu_read_ext_ctrl() == 0, "idle EXT_CTRL");
    expect(zb_npu_has_vgu(), "VGU capability present");
    if (failures) return;   /* never touch the VGU tables of a bitstream without them */
    test_arguments();
    test_sequence();
    test_channel_order();
    test_scalars();
    test_rejections();
#ifdef ZEDBOARD_HOST_EMULATION
    test_no_vgu();
#endif
    (void)zb_npu_set_ext(false, 0, false);
}

#ifdef ZEDBOARD_HOST_EMULATION
int main(void) {
    zb_platform_early_init();
    run_all();
    printf("vgu selftest: %u checks, %u failures\n", checks, failures);
    return failures ? 1 : 0;
}
#else
/* Control block: [0] magic in, [2] checks out, [4] failures out, [5] first failing check. */
int main(void) {
    volatile uint32_t *ctl = (volatile uint32_t *)CONTROL_BASE;
    if (ctl[0] != TEST_MAGIC) return 2;
    zb_platform_early_init();
    run_all();
    ctl[4] = failures;
    ctl[5] = first_failure;
    ctl[2] = checks;
    zb_mailbox()->mismatches = failures;
    zb_mailbox()->progress = checks;
    zb_mailbox()->state = failures ? 3u : 2u;
    zb_uart_printf("vgu selftest: %u checks, %u failures\n", checks, failures);
    __asm__ volatile("dsb sy" ::: "memory");
    return failures ? 1 : 0;
}
#endif
