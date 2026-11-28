// Verilator driver for tb/npu_r2_tb.sv:
//  1. APB bridge: ID read, legal write + read-back, illegal write and unmapped read -> PSLVERR.
//  2. AXI4-Lite bridge: AW+W handshake, BRESP OKAY/SLVERR, AR/R read-back, AW without W waits.
//  3. Post-processing unit: 8 000 random lanes compared bit-exactly with the CPU reference
//     (npu_bias -> npu_requant -> npu_relu of sw/src/cpu_ops.c) over its legal input domain.
//  4. MIG status bridge: per-bit synchronisers, in-flight count, overflow/underflow fault.
// Checks are always active (independent of NDEBUG); any failure returns exit code 1.
#include "Vnpu_r2_tb.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <iostream>

extern "C" {
#include "cpu_ops.h"
}

static int g_failures = 0;
#define CHECK(cond)                                                               \
    do {                                                                          \
        if (!(cond)) {                                                            \
            std::fprintf(stderr, "CHECK failed %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            ++g_failures;                                                         \
        }                                                                         \
    } while (0)

static uint64_t g_lcg = 0x243F6A8885A308D3ULL;
static uint32_t rnd32() {
    g_lcg = g_lcg * 6364136223846793005ULL + 1442695040888963407ULL;
    return (uint32_t)(g_lcg >> 32);
}
static int64_t rnd_range(int64_t lo, int64_t hi) {  // inclusive
    uint64_t span = (uint64_t)(hi - lo) + 1;
    uint64_t r = ((uint64_t)rnd32() << 32) | rnd32();
    return lo + (int64_t)(r % span);
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    Vnpu_r2_tb tb;
    auto tick = [&]() {
        tb.clk_i = 0;
        tb.eval();
        tb.clk_i = 1;
        tb.eval();
    };

    tb.rst_ni = 0;
    tb.paddr_i = 0; tb.psel_i = 0; tb.penable_i = 0; tb.pwrite_i = 0; tb.pwdata_i = 0; tb.pstrb_i = 0xf;
    tb.s_axil_awaddr_i = 0; tb.s_axil_awvalid_i = 0; tb.s_axil_wdata_i = 0; tb.s_axil_wstrb_i = 0xf;
    tb.s_axil_wvalid_i = 0; tb.s_axil_bready_i = 0; tb.s_axil_araddr_i = 0; tb.s_axil_arvalid_i = 0;
    tb.s_axil_rready_i = 0;
    tb.post_en_i = 1; tb.relu_en_i = 0; tb.mult_i = 1073741824; tb.shift_i = 31;
    tb.in_valid_i = 0; tb.in_addr_i = 0; tb.in_data_i = 0;
    tb.npu_aw_fire_i = 0; tb.npu_b_fire_i = 0; tb.fence_idle_i = 1; tb.fence_commit_valid_i = 0;
    tb.mig_init_calib_complete_i = 0; tb.mig_app_rdy_i = 0; tb.mig_app_wdf_rdy_i = 0;
    for (int i = 0; i < 8; i++) tb.tile_bias_i[i] = 0;
    for (int i = 0; i < 4; i++) tick();
    tb.rst_ni = 1;
    tick();

    // ---------------------------------------------------------------- 1. APB bridge
    auto apb = [&](bool write, uint16_t addr, uint32_t wdata, uint32_t *rdata, bool *slverr) {
        tb.paddr_i = addr; tb.pwrite_i = write; tb.pwdata_i = wdata; tb.pstrb_i = 0xf;
        tb.psel_i = 1; tb.penable_i = 0;
        tick();                                  // setup phase
        tb.penable_i = 1;
        tb.eval();                               // access phase, combinational response
        CHECK(tb.pready_o == 1);
        if (rdata) *rdata = tb.prdata_o;
        if (slverr) *slverr = tb.pslverr_o;
        tick();                                  // transfer completes on this edge
        tb.psel_i = 0; tb.penable_i = 0;
        tb.eval();
    };
    uint32_t rd = 0;
    bool err = false;
    apb(false, 0x000, 0, &rd, &err);
    CHECK(rd == 0x4E505530 && !err);              // ID "NPU0"
    apb(true, 0x038, 5, nullptr, &err);
    CHECK(!err);                                  // M = 5 accepted in IDLE
    apb(false, 0x038, 0, &rd, &err);
    CHECK(rd == 5 && !err);
    apb(true, 0x004, 7, nullptr, &err);
    CHECK(err);                                   // CONTROL value 7 is illegal
    apb(false, 0x200, 0, &rd, &err);
    CHECK(err);                                   // unmapped offset

    // ---------------------------------------------------------------- 2. AXI4-Lite bridge
    auto axil_write = [&](uint16_t addr, uint32_t data) -> unsigned {
        tb.s_axil_awaddr_i = addr; tb.s_axil_awvalid_i = 1;
        tb.s_axil_wdata_i = data; tb.s_axil_wstrb_i = 0xf; tb.s_axil_wvalid_i = 1;
        tb.eval();
        CHECK(tb.s_axil_awready_o == 1 && tb.s_axil_wready_o == 1);
        tick();
        tb.s_axil_awvalid_i = 0; tb.s_axil_wvalid_i = 0;
        tb.eval();
        CHECK(tb.s_axil_bvalid_o == 1);
        unsigned resp = tb.s_axil_bresp_o;
        tb.s_axil_bready_i = 1;
        tick();
        tb.s_axil_bready_i = 0;
        tb.eval();
        CHECK(tb.s_axil_bvalid_o == 0);
        return resp;
    };
    auto axil_read = [&](uint16_t addr, unsigned *resp) -> uint32_t {
        tb.s_axil_araddr_i = addr; tb.s_axil_arvalid_i = 1;
        tb.eval();
        CHECK(tb.s_axil_arready_o == 1);
        tick();
        tb.s_axil_arvalid_i = 0;
        tb.eval();
        CHECK(tb.s_axil_rvalid_o == 1);
        uint32_t data = tb.s_axil_rdata_o;
        *resp = tb.s_axil_rresp_o;
        tb.s_axil_rready_i = 1;
        tick();
        tb.s_axil_rready_i = 0;
        tb.eval();
        CHECK(tb.s_axil_rvalid_o == 0);
        return data;
    };
    unsigned resp = 9;
    CHECK(axil_read(0x000, &resp) == 0x4E505530 && resp == 0);
    CHECK(axil_write(0x03C, 7) == 0);             // N = 7
    CHECK(axil_read(0x03C, &resp) == 7 && resp == 0);
    CHECK(axil_write(0x000, 1) == 2);             // ID is read-only -> SLVERR
    axil_read(0x300, &resp);
    CHECK(resp == 2);                             // unmapped -> SLVERR
    tb.s_axil_awaddr_i = 0x040; tb.s_axil_awvalid_i = 1; tb.s_axil_wvalid_i = 0;
    tb.eval();
    CHECK(tb.s_axil_awready_o == 0);              // AW alone waits for W
    tick();
    CHECK(tb.s_axil_bvalid_o == 0);
    tb.s_axil_awvalid_i = 0;
    tb.eval();

    // ---------------------------------------------------------------- 3. Post-processing parity
    // Legal domain of the CPU reference: |raw| <= 66 584 576, |bias| <= 2^30, |raw+bias| <= SUM_BOUND,
    // multiplier in [2^30, 2^31-1], shift in [31, 62].
    int lanes_checked = 0;
    for (int vec = 0; vec < 125; vec++) {
        int32_t mult = (int32_t)rnd_range(INT64_C(1073741824), INT64_C(2147483647));
        int shift = (int)rnd_range(31, 62);
        bool relu = (vec & 1) != 0;
        int32_t bias[8];
        for (int c = 0; c < 8; c++) {
            bias[c] = (int32_t)rnd_range(-(INT64_C(1) << 26), INT64_C(1) << 26);
            tb.tile_bias_i[c] = (uint32_t)bias[c];
        }
        tb.mult_i = mult; tb.shift_i = shift; tb.relu_en_i = relu; tb.post_en_i = 1;
        for (int beat = 0; beat < 32; beat++) {
            int32_t raw[2];
            for (int l = 0; l < 2; l++) {
                // Mix full-range values with values near the rounding/saturation knee.
                if (rnd32() & 1) raw[l] = (int32_t)rnd_range(-66584576, 66584576);
                else raw[l] = (int32_t)rnd_range(-4096, 4096);
            }
            tb.in_valid_i = 1; tb.in_addr_i = beat;
            tb.in_data_i = ((uint64_t)(uint32_t)raw[1] << 32) | (uint64_t)(uint32_t)raw[0];
            tick();
            CHECK(tb.out_valid_o == 1 && tb.out_addr_o == (unsigned)beat);
            for (int l = 0; l < 2; l++) {
                int col = (beat & 3) * 2 + l;
                int32_t sum, rounded;
                int8_t q, expected;
                CHECK(npu_bias(&raw[l], 1, 1, &bias[col], &sum) == 0);
                CHECK(npu_requant(&sum, 1, mult, shift, &rounded, &q) == 0);
                expected = q;
                if (relu) CHECK(npu_relu(&q, 1, &expected) == 0);
                int8_t got = (int8_t)((tb.out_data_int8_o >> (8 * l)) & 0xFF);
                if (got != expected) {
                    std::fprintf(stderr, "postproc mismatch raw=%d bias=%d mult=%d shift=%d relu=%d: got %d expected %d\n",
                                 raw[l], bias[col], mult, shift, relu, got, expected);
                    ++g_failures;
                }
                ++lanes_checked;
            }
        }
    }
    tb.in_valid_i = 0;
    tb.post_en_i = 0;                             // bypass mode returns the raw INT32 pair
    tb.in_valid_i = 1; tb.in_addr_i = 3; tb.in_data_i = 0x89ABCDEF01234567ULL;
    tick();
    CHECK(tb.out_data_int32_o == 0x89ABCDEF01234567ULL);
    tb.in_valid_i = 0;
    tick();

    // ---------------------------------------------------------------- 4. MIG status bridge
    CHECK(tb.ddr_idle_qualified_o == 0);          // not calibrated yet
    tb.mig_init_calib_complete_i = 1;
    tb.mig_app_rdy_i = 1;
    tb.mig_app_wdf_rdy_i = 0;
    tick();
    CHECK(tb.mig_calibrated_sync_o == 0);         // two-stage synchroniser latency
    tick();
    CHECK(tb.mig_calibrated_sync_o == 1 && tb.ddr_idle_qualified_o == 1);
    CHECK(tb.ddr_commit_ready_o == 0);            // app_wdf_rdy still low
    tb.mig_app_wdf_rdy_i = 1;
    tick(); tick();
    CHECK(tb.ddr_commit_ready_o == 1);
    tb.npu_aw_fire_i = 1; tick(); tb.npu_aw_fire_i = 0;
    CHECK(tb.inflight_writes_o == 1 && tb.ddr_idle_qualified_o == 0);
    tb.npu_b_fire_i = 1; tick(); tb.npu_b_fire_i = 0;
    CHECK(tb.inflight_writes_o == 0 && tb.ddr_idle_qualified_o == 1 && tb.mig_fault_o == 0);
    tb.fence_commit_valid_i = 1; tb.eval();
    CHECK(tb.ddr_idle_qualified_o == 0);          // fence still committing
    tb.fence_commit_valid_i = 0; tb.eval();
    // Overflow: 17 AW handshakes with MAX_INFLIGHT_BURSTS = 16 must latch a fault, and draining all
    // B responses afterwards must not produce a (false) idle qualification.
    tb.npu_aw_fire_i = 1;
    for (int i = 0; i < 17; i++) tick();
    tb.npu_aw_fire_i = 0;
    CHECK(tb.inflight_writes_o == 16 && tb.mig_fault_o == 1);
    tb.npu_b_fire_i = 1;
    for (int i = 0; i < 16; i++) tick();
    tb.npu_b_fire_i = 0;
    tb.eval();
    CHECK(tb.inflight_writes_o == 0 && tb.ddr_idle_qualified_o == 0);
    // Underflow after reset: B without AW is a fault.
    tb.rst_ni = 0; tick(); tb.rst_ni = 1; tick(); tick(); tick();
    CHECK(tb.mig_fault_o == 0 && tb.ddr_idle_qualified_o == 1);
    tb.npu_b_fire_i = 1; tick(); tb.npu_b_fire_i = 0;
    tb.eval();
    CHECK(tb.mig_fault_o == 1 && tb.ddr_idle_qualified_o == 0);

    if (g_failures != 0) {
        std::cout << "FAIL npu_r2_tb: " << g_failures << " check(s) failed" << std::endl;
        return 1;
    }
    std::cout << "PASS npu_r2_tb: APB + AXI4-Lite bridges, post-processing ("
              << lanes_checked << " lanes bit-exact vs cpu_ops.c), MIG status bridge" << std::endl;
    return 0;
}
