# Phase C System Qualification Report (Simulation and Host Only)

**Status:** PASS (simulation and host system qualification complete; physical board gates remain **NOT_RUN** pending separately authorized bring-up).
**Date:** 2026-12-02
**Base Revisions:** `Nguyenthanhfvinh/up-c2-rtl` at `01c732b` (C2 RTL pinned at `4da1d20`, firmware `b60ff17`, approved Gate C `GATE_C_DECISIONS.md` 2026-12-02), merged with `Nguyenthanhfvinh/up-b-sysqual` at `3696f36` (merge commit `899fcec`).
**Integrity Check:** Zero RTL or firmware source files were modified (`git diff 4da1d20 -- fpga/zedboard/rtl` is empty; `git diff 01c732b -- fpga/zedboard/sw p3/05_cifar10_vgu` is empty). No board, JTAG, or bitstream loads were executed.

---

## 1. Executive Summary

| Qualification Area | Scope | Tool / Backend | Result |
|---|---|---|---|
| **Runner Negative Controls** | 3 mandatory failure modes (`nonzero_exit`, `missing_marker`, `assertion_failure`) x 2 simulators = **6 negative controls** | Verilator 5.032 + QuestaSim 10.7c (`sim_common.py`) | **PASS (6/6 rejected as expected)** — zero false passes |
| **Chained CIFAR-10 RTL — Shipping Cell** | Frozen 100 diagnostic images (`0-99`), `conv1..conv4 + fc10`, VGU + WG on + D2 on, C off vs C on = **1,000 RTL jobs** | Verilator 5.032 (`--assert`, `pk_sysqual_tb` + `pk_bus_properties` + `vgu_bus_properties` + `npu_assertions`) | **PASS** — byte-exact `pool1.out`, `pool2.out`, DDR conv boundaries, `flatten`, `fc10.acc`, `logits`, `argmax` vs frozen manifest |
| **Chained CIFAR-10 RTL — D2-off & WG-off** | Frozen 20 diagnostic images (`0-19`), C off vs C on in D2-off (`d2off_wgon_*`) and WG-off (`d2on_wgoff_*`) = **400 RTL jobs** | Verilator 5.032 | **PASS** — byte-exact across all 4 cells, identical common digests |
| **Chained CIFAR-10 RTL — 4-State SVA + X-Check** | All 6 cells x 3 images (`0-2`, ideal = 90 jobs) + shipping C off/on x 2 images (`0-1`, stalled = 20 jobs) = **110 RTL jobs** | QuestaSim 10.7c (`SVA_TOTAL=177`, `pk_sysqual_xcheck`) | **PASS** — `SVA_FAILS=0`, `0 X/Z` events over `7,759,445` checked cycles |
| **Single-Bank (`ENABLE_PINGPONG=0`) with PK On** | C2 `NOT_RUN` closed: 3 PK-on cells x 3 images ideal (45 jobs) + shipping PK-on x 2 images stalled (10 jobs) = **55 RTL jobs** | QuestaSim 10.7c (`defparam ENABLE_PINGPONG=0`, `AB_WORDS=64`, SVA + X-check) | **PASS** — byte-exact, `0` compute/DMA overlap cycles, `SVA_FAILS=0`, `0 X/Z` over `4,936,770` cycles |
| **CIFAR-10 Host Firmware (Host Emulation of NPU)** | 1,000 board + 100 diagnostic images x 9 cells (`VGU` C off/on across D2/WG + raw shipping), fresh host + ARM builds, `vgutest` 82/0, PK refusal, unsupported-shape fallback | Host `gcc 16.1.0` (`-DZEDBOARD_HOST_EMULATION`, software NPU emulation), ARM `arm-xilinx-eabi-gcc 13.3.0` build verified | **PASS** — `771/1,000` correct in every cell, identical 1,000-image logits/argmax, `82/0` host self-test, `ZB_HOST_NO_PK=1` exits `18` (`ST_NO_PK`), fallback verified |
| **MNIST Regression (`pk_en=0`)** | `verify_trained --check`, `zedboard_mnist_app` (host), `zedboard_demo --host` (`raw`/`fused`), `mnist_wg_host_test` (8 modes), chained RTL 100 imgs x 8 modes Verilator (1,600 jobs) + QuestaSim SVA/X-check (16 jobs) with nonzero staged `PK_GEOM` | Host `gcc 16.1.0` + Verilator 5.032 + QuestaSim 10.7c | **PASS** — MLP `99/100`, CNN `97/100`, 0 mismatches, cycle counts identical to Phase B (`PK-L-03` invariant) |
| **Simulated PL Cycles, HP0 Bytes & Modeled ARM** | Full-shape `conv1..conv4 + fc10` (image 0), C off vs on across shipping, D2-off, WG-off x `{ideal, stalled}` = **40 RTL jobs** + A1/C1 ARM model | Verilator 5.032 + A1/C1 calibrated work model | **PASS (simulated)** — exact **`-18,432 B/image`** HP0 saved, `0` slower layers, shipping PL `-5,808` ideal / `-7,950` stalled cycles; modeled e2e `-8.86%` (stalled) |
| **Board Latency, P95, ARM Time & 78/0 ARM Self-Test** | ZedBoard hardware bring-up (`PK-P-01`, `C-D10`, `A2`) | Hardware / JTAG | **NOT_RUN** — deferred to separately authorized bring-up |

Total RTL jobs executed and verified: **3,221 RTL jobs** (`3,040` Verilator + `181` QuestaSim with `177` active SVA assertions, `0` SVA failures, and `0` X/Z events over **`12,853,227`** checked QuestaSim cycles).

---

## 2. Provenance, Oracles, and Qualification Scripts

- **Frozen CIFAR-10 reference manifest** (`p3/05_cifar10_vgu/reports/goldens.json`): SHA-256 `581bd4da31b8ba2270d6f04cc8e7c48c69735522b6ec054aa88e3a45d74726b5`. All 24 frozen binary tensors (`diagnostic.*`, `board.*`, `host.*`) verified SHA-256 identical to the manifest prior to execution.
- **Frozen CIFAR-10 INT8 checkpoint** (`p3/05_cifar10_vgu/artifacts/int8.npz`): SHA-256 `ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2`.
- **Oracle independence (`VERIFICATION.md`):** Neither `golden.py` nor `cost_model.py` is used as the expected-value oracle. Chained RTL and host checks compare directly against the frozen manifest tensors and independently recompute `2x2` signed maximums over frozen `conv2.out`/`conv4.out` and compact NHWC layout (`PK-T-02`, `PK-L-01`).
- **Firmware source digests** (untouched at `b60ff17`):
  - `cifar10` benchmark sources (`baseline.c` + driver/boot/ld): `21c16cd83ee79ebf5f2b6392cafe370a0b2fb7da331b7ab45f1accd56d214a8c`
  - `vgutest` self-test sources (`vgu_selftest.c` + driver/boot/ld): `5881c4cdb0edf60ef87cc9232dec8431bcfbc18a16c4ea5261b1009fc85564ec`
- **Fresh firmware builds** (`-Wall -Wextra -Werror`, compiled into git-ignored `obj/c_sysqual/host_fw/`):
  - `cifar10-host.exe` (`gcc 16.1.0`): `30e2fc1e740888397dfadd030a00515bff4d3257e0cd865a9af41e1001337c46`
  - `vgutest-host.exe` (`gcc 16.1.0`): `14119e974c2d4983f17c126a119a84ef90ed94be1ed4dcc3e7862b1e9628d626`
  - `cifar10.elf` (`arm-xilinx-eabi-gcc 13.3.0`, `_zb_jtag_done = 0x100228`): `ac7466fbd722d84b8a09a74bfb315d2d1eed4ac139fcd6e1c1647a94647420eb`
  - `vgutest.elf` (`arm-xilinx-eabi-gcc 13.3.0`, `_zb_jtag_done = 0x100228`): `e3c40deda84715c0e9fd8ff7c4d4226bb949351095eb9194cfb35a46a1a97627`
- **Tools:** Python 3.12 (Windows), Verilator 5.032 (`5.032-1` via WSL), QuestaSim-64 10.7c, MSYS2 GCC 16.1.0, Vitis 2025.1 `arm-xilinx-eabi-gcc 13.3.0`.
- **Qualification scripts added** (under `p3/09_pool_pack/sysqual/`):
  - `p3/09_pool_pack/sysqual/pk_sysqual_tb.sv` (subsystem testbench + `pk_bus_properties` SVA checker)
  - `p3/09_pool_pack/sysqual/pk_sysqual_xcheck.sv` (QuestaSim 4-state X/Z monitor including `u_pool_pack`)
  - `p3/09_pool_pack/sysqual/sim_common.py` (shared compiler/runner with strict failure detection and <=2 job cap)
  - `p3/09_pool_pack/sysqual/run_neg_controls.py` (negative-control verification harness)
  - `p3/09_pool_pack/sysqual/run_cifar_chain.py` (chained CIFAR-10 RTL runner, dual-bank and single-bank)
  - `p3/09_pool_pack/sysqual/pk_fallback_host_test.c` (driver PK rejection, absent-PK, and ARM fallback harness)
  - `p3/09_pool_pack/sysqual/run_host_fw.py` (host firmware, 82/0 self-test, refusal, and `baseline.c` fallback runner)
  - `p3/09_pool_pack/sysqual/run_mnist_reg.py` (MNIST raw/fused host + chained RTL regression with `pk_en=0`)
  - `p3/09_pool_pack/sysqual/run_perf_estimate.py` (simulated PL cycle/HP0 traffic profiler + modeled ARM)

---

## 3. Runner Negative Controls (Fail-Closed Verification)

`sim_common.check_sim_log()` rejects every simulation run with a nonzero exit code, missing `PASS pk_sysqual_tb:` / Questa SVA / XCHECK marker, or any SVA/runtime assertion error. Each failure class was verified with a live negative control on both Verilator 5.032 and QuestaSim 10.7c (`obj/c_sysqual/neg_controls/neg_controls.json`):

| Negative Control | Trigger Plusarg | Expected Failure Class | Verilator 5.032 | QuestaSim 10.7c | Cited Logs |
|---|---|---|---|---|---|
| Nonzero simulator exit | `+NEG_FATAL` (`$fatal`) | `nonzero_exit` | **PASS** (rejected as `nonzero_exit`) | **PASS** (rejected as `nonzero_exit`) | `obj/c_sysqual/neg_controls/{verilator,questa}/neg_nonzero_exit.log` |
| Missing result marker | `+NEG_NO_MARKER` (clean `$finish`, no `PASS` line) | `missing_marker` | **PASS** (rejected as `missing_marker`) | **PASS** (rejected as `missing_marker`) | `obj/c_sysqual/neg_controls/{verilator,questa}/neg_missing_marker.log` |
| Assertion failure | `+NEG_ASSERT` (SVA fails while still printing `PASS` and finishing) | `assertion_failure` | **PASS** (rejected as `assertion_failure`) | **PASS** (rejected as `assertion_failure`, `SVA_FAILS=1`) | `obj/c_sysqual/neg_controls/{verilator,questa}/neg_assertion_failure.log` |

---

## 4. Chained CIFAR-10 RTL Qualification

Only frozen `diagnostic.input.bin` enters each chain. Every completed layer boundary is checked byte-for-byte against the frozen manifest before feeding the next layer (`conv1 -> conv2 -> pool1 -> conv3 -> conv4 -> pool2 -> flatten -> fc10 -> logits -> argmax`). When `pk_en=1` (on `conv2` and `conv4`), the physical DDR C span is `pool1.out` (`4,096 B`) or `pool2.out` (`2,048 B`) directly in compact dense NHWC order (`PK-L-01`/`PK-L-02`) and feeds `conv3` or `flatten -> fc10` directly without unpack or software pooling.

Every RTL job executed over AXI4-Lite + S_AXI_HP0 through `zedboard_npu_subsys_v` with:
- Startup identity + idle WG probe + idle PK probe (`EXT_CTRL` bit 8 write/read/restore preserving `0x0c`, `PK_CAP == 0x0020_8001`, `PK_STS == 0` per `PK-I-01`).
- Per-job `WG_GEOM` (`0x2600`), `PK_GEOM` (`0x2700`), and `EXT_CTRL` (`0x2000`) write/readback, plus post-job `STATUS == DONE(2)`, `WG_STS == 0`, `PK_STS == 0`, `PK_CAP == 0x0020_8001`, and `EXT_CTRL` readback.
- Exact logical action count `ACTION_INDEX == ACTION_COUNT == MT * NT * (3Q + 2)` (`PK-F-02`), exact C span bytes (`M * N / 4` when `pk_en=1`), exact accepted R beat bytes (`bytes_a + bytes_b`), zero AW outside `[C_BASE, C_BASE + span)`, and intact 4 KiB `0xA5` output guard band.
- Live SVA checkers: `npu_assertions.sv`, `vgu_bus_properties` (when `pk_en=0`), and `pk_bus_properties` (when `pk_en=1`, checking `PK-F-01` alignment/burst/4 KiB split/ascending address/WSTRB/WLAST, `PK-F-03` B-before-DONE, and AXI4 AW/W hold under backpressure).

### 4.1 Dual-Bank (`ENABLE_PINGPONG=1`) Chained RTL Matrix

| Cell | Config (`D2`, `WG`, `C`) | `EXT_CTRL` (`conv1..4`, `fc10`) | Verilator 5.032 (Images / Jobs / Wall) | QuestaSim 10.7c SVA + X-Check (Images / Jobs / AXI) | Questa SVA / X-Check | Result |
|---|---|---|---|---|---|---|
| `d2on_wgon_pkoff` | Shipping control (`on`, `on`, `off`) | `0xec, 0xec, 0xec, 0xec, 0xc` | 100 imgs (`0-99`) / 500 jobs / 67.2 s | 3 imgs (`0-2`) ideal (15 jobs) + 2 imgs (`0-1`) stall (10 jobs) | 177 SVA, 0 fails; 0 X/Z (`1,781,290` cyc) | **PASS** |
| `d2on_wgon_pkon` | Shipping candidate (`on`, `on`, `on`) | `0xec, 0x1ec, 0xec, 0x1ec, 0xc` | 100 imgs (`0-99`) / 500 jobs / 64.6 s | 3 imgs (`0-2`) ideal (15 jobs) + 2 imgs (`0-1`) stall (10 jobs) | 177 SVA, 0 fails; 0 X/Z (`1,747,467` cyc) | **PASS** |
| `d2off_wgon_pkoff` | D2-off control (`off`, `on`, `off`) | `0xe0, 0xe0, 0xe0, 0xe0, 0x0` | 20 imgs (`0-19`) / 100 jobs / 15.5 s | 3 imgs (`0-2`) ideal (15 jobs) | 177 SVA, 0 fails; 0 X/Z (`1,151,794` cyc) | **PASS** |
| `d2off_wgon_pkon` | D2-off candidate (`off`, `on`, `on`) | `0xe0, 0x1e0, 0xe0, 0x1e0, 0x0` | 20 imgs (`0-19`) / 100 jobs / 15.0 s | 3 imgs (`0-2`) ideal (15 jobs) | 177 SVA, 0 fails; 0 X/Z (`1,122,652` cyc) | **PASS** |
| `d2on_wgoff_pkoff` | WG-off control (`on`, `off`, `off`) | `0x6c, 0x6c, 0x6c, 0x6c, 0xc` | 20 imgs (`0-19`) / 100 jobs / 14.6 s | 3 imgs (`0-2`) ideal (15 jobs) | 177 SVA, 0 fails; 0 X/Z (`986,782` cyc) | **PASS** |
| `d2on_wgoff_pkon` | WG-off candidate (`on`, `off`, `on`) | `0x6c, 0x16c, 0x6c, 0x16c, 0xc` | 20 imgs (`0-19`) / 100 jobs / 13.9 s | 3 imgs (`0-2`) ideal (15 jobs) | 177 SVA, 0 fails; 0 X/Z (`969,460` cyc) | **PASS** |

Cited summaries: `obj/c_sysqual/cifar_ship_100_vl/chain_sysqual.json`, `obj/c_sysqual/cifar_aux_20_vl/chain_sysqual.json`, `obj/c_sysqual/cifar_all6_qs/chain_sysqual.json`, `obj/c_sysqual/cifar_ship_stall_qs/chain_sysqual.json`.

### 4.2 Byte-Exact 100-Image Shipping Digests (C off vs C on)

All common boundaries and physical DDR spans match byte-for-byte between C off, C on, the frozen manifest (`goldens.json`), and host firmware emulation:

| Boundary / Physical DDR Span | Present in DDR (C off / C on) | Total Bytes (100 imgs) | SHA-256 Digest | Status |
|---|---|---:|---|---|
| `input` | Input / Input | 307,200 | `b70c6fddd53b38e39d0229b681873c21fb3830d7228f92941ce1455a9b13ab78` | EXACT |
| `conv1.packed_c8` (physical) | DDR / DDR | 1,638,400 | `6f63a1942830e96c6009c852e1d5d951c64b07900981f6ab4cd2042d0a566429` | EXACT (RTL == FW) |
| `conv1.out` | Unpacked / Unpacked | 1,638,400 | `b1981f3b481ea2ab4c3857c45f8fd47991951d847cb4a608ab3b2e9877669167` | EXACT |
| `conv2.packed_c8` (physical) | DDR / omitted (`pk_en=1`) | 1,638,400 | `49fd72a2b27c6fd17f096c03ddfa9d2535071b1ab50c9f2163b9a01b9a8d9eca` | EXACT (C off) |
| `conv2.out` | Unpacked / omitted (`pk_en=1`) | 1,638,400 | `7dac7f562dc16d5f9245d96b9e5740ab09afb47c1da346c1229ae245dc73953d` | EXACT (C off) |
| `pool1.out` (compact NHWC) | Pooled in SW / **Direct DDR C span** | 409,600 | `da069f17f4db6891e3338f1a13d6d5483346cea98db6a0fe53d85db150de21d6` | EXACT (C off == C on == FW) |
| `conv3.packed_c8` (physical) | DDR / DDR | 819,200 | `053a8310125a7805e3b7b2c9368874bcf6ebcbeaf283f3ef823126b65537502d` | EXACT (RTL == FW) |
| `conv3.out` | Unpacked / Unpacked | 819,200 | `7db9e95f4f6a9ee0c8c6f756fd2940b06f2de901fb441266ff9a65e7f552e875` | EXACT |
| `conv4.packed_c8` (physical) | DDR / omitted (`pk_en=1`) | 819,200 | `e56a6d8be329031404957d54786307d21dd437276be78c85647d99b927154d92` | EXACT (C off) |
| `conv4.out` | Unpacked / omitted (`pk_en=1`) | 819,200 | `c83d27f0dbc24a6808f7e43312c31b37b9129a88ada69238c773cb0d38ac6bcb` | EXACT (C off) |
| `pool2.out` (compact NHWC) | Pooled in SW / **Direct DDR C span** | 204,800 | `637b83d73282d86511a0f5d6ae7fa81a58ddc384c61e3fa61f1659108ba1ef09` | EXACT (C off == C on == FW) |
| `flatten` | View / View (identical to `pool2.out`) | 204,800 | `637b83d73282d86511a0f5d6ae7fa81a58ddc384c61e3fa61f1659108ba1ef09` | EXACT |
| `fc10.acc` | DDR / DDR | 4,000 | `f934a49d4fc5b66166cc017c83d09d7ff075b35d60163b3e98b69b682b1c5371` | EXACT |
| `logits` | Output / Output | 4,000 | `ea430dc9991ca6c25cabc0ec905796a1ececae30a5928a761cb3664b31db5704` | EXACT |
| `argmax` | Output / Output | 100 | `a73ea44590b8dd06e4489aa87d901979bc7a85daf0755d6c692ee6d31d80a76d` | EXACT |

---

## 5. Single-Bank (`ENABLE_PINGPONG=0`) with PK On

C2 left `ENABLE_PINGPONG=0` with PK on as `NOT_RUN`. Because `npu_platform_wrapper` instantiates `npu_top` without forwarding `ENABLE_PINGPONG`, `pk_sysqual_tb.sv` overrides `dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG = 1'b0` in QuestaSim 10.7c via `+define+PK_SINGLE_BANK` (`defparam`), leaving RTL completely untouched. At runtime, the testbench verifies `ENABLE_PINGPONG == 0`, `AB_WORDS == 64`, and zero compute/DMA overlap cycles (`ol_a == 0 && ol_b == 0 && last_ovl_q == 0`), alongside `npu_controller`'s single-bank SVA and 4-state X-checks (`obj/c_sysqual/cifar_sb_ideal_qs/chain_sysqual.json`, `obj/c_sysqual/cifar_sb_stall_qs/chain_sysqual.json`):

| Single-Bank Cell (`ENABLE_PINGPONG=0`) | AXI Model | Images / Jobs | Image-0 PL Cycles (`conv1..4`, `fc10` / Total) | Overlap Cyc | C Bytes (`conv2` / `conv4`) | SVA / X-Check | Result |
|---|---|---:|---|---:|---|---|---|
| `d2on_wgon_pkon` | Ideal | 3 (`0-2`) / 15 | `46,592 + 147,904 + 75,376 + 136,928 + 14,368` = **421,168** | 0 | 4,096 / 2,048 | 177 SVA, 0 fails; 0 X/Z (`1,275,784` cyc) | **PASS** |
| `d2off_wgon_pkon` | Ideal | 3 (`0-2`) / 15 | `61,952 + 168,352 + 86,816 + 147,408 + 15,640` = **480,168** | 0 | 4,096 / 2,048 | 177 SVA, 0 fails; 0 X/Z (`1,452,784` cyc) | **PASS** |
| `d2on_wgoff_pkon` | Ideal | 3 (`0-2`) / 15 | `44,032 + 144,864 + 74,368 + 135,152 + 14,368` = **412,784** | 0 | 4,096 / 2,048 | 177 SVA, 0 fails; 0 X/Z (`1,250,440` cyc) | **PASS** |
| `d2on_wgon_pkon` | Stalled | 2 (`0-1`) / 10 | `53,808 + 165,875 + 85,122 + 152,296 + 17,596` = **474,697** | 0 | 4,096 / 2,048 | 177 SVA, 0 fails; 0 X/Z (`957,762` cyc) | **PASS** |

All 55 single-bank PK-on RTL jobs produced byte-exact `pool1.out`, `pool2.out`, `conv1`/`conv3` spans, `flatten`, `fc10.acc`, `logits`, and `argmax`, with exact action counts and zero guard violations.

---

## 6. CIFAR-10 Host Firmware Qualification (Host Emulation of the NPU)

> **IMPORTANT — Host NPU Emulation:** All host binaries below are compiled with `-DZEDBOARD_HOST_EMULATION`, where the host CPU **emulates the NPU hardware in software** inside `fpga/zedboard/sw/zedboard_npu_driver.c`. ARM bare-metal ELFs (`cifar10.elf`, `vgutest.elf`) were freshly built with `-Wall -Wextra -Werror` and link-checked (`_zb_jtag_done = 0x100228`), while physical ZedBoard execution remains **NOT_RUN**.

### 6.1 1,000-Image + 100-Diagnostic Cell Matrix (`obj/c_sysqual/host_fw/host_fw_sysqual.json`)

| Host Emulation Cell | `job_ext_ctrl` Readback (`conv1..4`, `fc10`) | Diag / Board Images | Correct | 1,000-Image Logits & Argmax | Result |
|---|---|---:|---:|---|---|
| `vgu_d2on_wgon_pkoff` | `0xec, 0xec, 0xec, 0xec, 0xc` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2on_wgon_pkon` | `0xec, 0x1ec, 0xec, 0x1ec, 0xc` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgon_pkoff` | `0xe0, 0xe0, 0xe0, 0xe0, 0x0` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgon_pkon` | `0xe0, 0x1e0, 0xe0, 0x1e0, 0x0` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2on_wgoff_pkoff` | `0x6c, 0x6c, 0x6c, 0x6c, 0xc` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2on_wgoff_pkon` | `0x6c, 0x16c, 0x6c, 0x16c, 0xc` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgoff_pkoff` | `0x60, 0x60, 0x60, 0x60, 0x0` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgoff_pkon` | `0x60, 0x160, 0x60, 0x160, 0x0` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `raw_d2on_wgon_pkoff` | `0x8c, 0x8c, 0x8c, 0x8c, 0xc` | 100 / 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |

- **1,000-image `board.logits.bin` SHA-256** (identical across all 9 cells): `ce0e33067e806237fb09270dad97895cae939cc87e2544b8ebb7be78912e3ab7`
- **1,000-image `board.argmax.bin` SHA-256** (identical across all 9 cells): `d299d7854dcbedbf98f2500163c3a4a65372e36fcf2afa3d512f8ea41418766a`
- **RTL vs Host FW cross-check:** `d2on_wgon_pkoff` and `d2on_wgon_pkon` match RTL byte-for-byte on all exported spans (`conv1.packed_c8`, `conv3.packed_c8`, `pool1.out`, `pool2.out`, `flatten`, `logits`, `argmax`).

### 6.2 Self-Test, PK Refusal, and Unsupported-Shape Fallback

- **Host VGU self-test (`vgutest-host.exe`):** **`82 checks, 0 failures`** (`82/0`, host emulation; ARM `78/0` split is **NOT_RUN**).
- **DMA policy backward-compatibility (`test_dma_policy.py`):** **PASS**.
- **PK absent refusal (`PK-S-01`):**
  - `ZB_HOST_NO_PK=1` with `vgu ... on wg_on pk_on`: **PASS** — exits `18` (`ST_NO_PK`), writes no output file (`obj/c_sysqual/host_fw/logs/no_pk_refusal.log`).
  - `ZB_HOST_NO_PK=1` with `vgu ... on wg_on pk_off`: **PASS** — exits `0` (`ST_OK`).
  - `raw` mode with `pk_on`: **PASS** — exits `2` (`ST_BAD_CONTROL`), writes no output file.
- **Driver PK rejection & ARM fallback harness (`pk_fallback_host_test.c`):** **PASS (17/17 checks)** (`obj/c_sysqual/host_fw/logs/run_pk_fallback_host_test.log`):
  - All 5 `PK_STS` rejection reasons (`1=MODE` for `vgu_en=0` and `cnn_int8=1`, `2=OP` for `op=1`, `3=GEOM` for `wout=6`, `wout=130`, odd `hout=9`, odd `wout=9`, `4=M_MISMATCH`, `5=CHANNELS` for `N=10` and `N=40`).
  - Unsupported pooled shapes (`6x6x16`, odd `9x10x8`, `8x8x10`) and absent PK (`zb_host_set_pk_present(false)`, API `-95`, `EXT_CTRL` bit 8 dropped) cleanly fall back to `pk_en=0` VGU + ARM pool with byte-exact parity.
  - Legal PK emulation checked on `16x16x16` RELU, signed `NONE` activation (`16x16x8` with negative `-128..-1` values, `PK-O-02`), and straddling M-tail `26x26x8` (`M=676`, `PK-B-03`).
- **Untouched shipping `baseline.c` unsupported-shape fallback check:** Compiled unmodified `p3/05_cifar10_vgu/raw_baseline/baseline.c` against a synthetic 3-layer `model.h` (`layer0: 12x12x16 pool=1` legal for PK, `layer1: 6x6x12 pool=1` unsupported `hw<8` and `N%8!=0`, `layer2: fc 1x4x108`). Observed `job_ext`: `pk_off = ['0x6c', '0x6c', '0xc']`, `pk_on = ['0x16c', '0x6c', '0xc']` — confirming `baseline.c`'s `use_pk()` enables PK on the legal layer, clears `pk_en` and falls back to ARM `unpack_c8 + pool2` on the unsupported shape, and produces identical logits (`cdb5abb32d5fc97cd6a2ca750401035a02d1a6faf02206060ffc5241b9699f9e`) across 10/10 samples.

---

## 7. MNIST Regression (`pk_en=0`, Raw and Fused Unchanged)

Legacy MNIST raw and fused regressions were verified with `pk_en=0` (and nonzero staged `PK_GEOM = 0x1a1a` on all RTL jobs to confirm `PK-L-03` invariance; `obj/c_sysqual/mnist/mnist_sysqual.json`):

| Suite | Scope | Accuracy / Parity | Result |
|---|---|---|---|
| `p3/04_trained_workloads/verify_trained.py --check` | 100 examples/model, 3 backends, normal/`-O` | MLP `99/100`, CNN `97/100`, 0 mismatches | **PASS** |
| `fpga/zedboard/sw/zedboard_mnist_app.c` (host emulation) | GEMM sweep + 100 built-in MLP/CNN (Std + Turbo) + IRQ sim | MLP `99/100`, CNN `97/100`, 0 mismatches | **PASS** |
| `zedboard_demo.py --host --cnn-output {raw, fused}` | 100 built-in images, `pk_en=0` | MLP `99/100`, CNN `97/100`, 100/100 bit-exact | **PASS** |
| `p3/08_window_gen/sysqual/mnist_wg_host_test.c` | 100 built-in CNN images x 8 modes (`{raw,fused}` x `{D2}` x `{WG}`), `pk_en=0` | CNN `97/100`, 0 mismatches | **PASS** |
| Chained MNIST RTL (Verilator 5.032, `pk_sysqual_tb`) | 100 built-in CNN images x 8 modes = **1,600 RTL jobs**, `pk_en=0`, `PK_GEOM=0x1a1a` | CNN `97/100`, 100/100 exact, identical logits (`9fa2adaf...`) and argmax (`58ba92c3...`) | **PASS** |
| Chained MNIST RTL (QuestaSim 10.7c SVA + X-check) | 2 images x 4 D2-on modes (`{raw,fused}` x `{wgoff,wgon}`) = **16 RTL jobs** | 2/2 exact, 177 SVA / 0 fails, 0 X/Z (`157,012` cyc) | **PASS** |

Exact MNIST RTL cycle counts (ideal AXI) match Phase B `B_SYSQUAL.md` to the single clock on every mode: `raw_d2off_wgoff` `30,260`, `fused_d2off_wgoff` `22,100`, `raw_d2off_wgon` `26,308`, `fused_d2off_wgon` `18,148`, `raw_d2on_wgoff` `14,280`, `fused_d2on_wgoff` `10,030`, `raw_d2on_wgon` `15,768`, `fused_d2on_wgon` `11,518`, `fc` `7,304` (D2-off) / `6,280` (D2-on).

---

## 8. Simulated PL Cycles, HP0 Bytes, and Modeled ARM Time (Simulation & Model Only)

> **IMPORTANT — Simulation and Modeling Scope Only:** All PL cycle counts below are **simulated at 100 MHz** in Verilator 5.032 (`pk_sysqual_tb.sv`) under synthetic `ideal` (`RD_LAT=1`, no stalls) and `stalled` (`RD_LAT=16`, qualification LFSR AR/R/AW/W stalls, `b_delay=6`) AXI models (`obj/c_sysqual/perf/perf_sysqual.json`). All ARM unpack/pool/copy and end-to-end latency numbers are **MODELED** from the A1/C1 calibrated Cortex-A9 work equations (`p3/06_upgrade_profile/estimate.py`, `p3/09_pool_pack/cost_model.py`). Physical board mean latency, board P95 latency, and board ARM wall-clock remain **NOT_RUN**.

### 8.1 Per-Layer Simulated PL Cycles and HP0 Bytes (C off vs C on)

| Cell | Layer | Ideal PL Cyc (Off -> On, Delta) | Stalled PL Cyc (Off -> On, Delta) | `LAST_DMA_WR` Id / St (Off -> On) | HP0 A (B) | HP0 B (B) | HP0 C (Off -> On, B) | AW Bursts (Off -> On) | Slower? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Shipping (`d2on_wgon`)** | `conv1` | `46,592 -> 46,592` (`+0`) | `53,808 -> 53,808` (`+0`) | `2,560->2,560` / `4,449->4,449` | 3,072 | 55,296 | `16,384 -> 16,384` | `256 -> 256` | No |
| **Shipping (`d2on_wgon`)** | `conv2` | `119,776 -> 115,904` (`-3,872`) | `134,755 -> 129,292` (`-5,463`) | `2,560->576` / `4,435->859` | 16,384 | 294,912 | `16,384 -> 4,096` (`-12,288`) | `256 -> 32` | No |
| **Shipping (`d2on_wgon`)** | `conv3` | `59,376 -> 59,376` (`+0`) | `66,745 -> 66,745` (`+0`) | `1,280->1,280` / `2,233->2,233` | 4,096 | 147,456 | `8,192 -> 8,192` | `128 -> 128` | No |
| **Shipping (`d2on_wgon`)** | `conv4` | `97,776 -> 95,840` (`-1,936`) | `112,943 -> 110,456` (`-2,487`) | `1,280->288` / `2,230->422` | 8,192 | 294,912 | `8,192 -> 2,048` (`-6,144`) | `128 -> 16` | No |
| **Shipping (`d2on_wgon`)** | `fc10` | `9,284 -> 9,284` (`+0`) | `12,458 -> 12,458` (`+0`) | `72->72` / `106->106` | 32,768 | 32,768 | `512 -> 512` | `4 -> 4` | No |
| **Shipping Total** | **All 5** | **`332,804 -> 326,996` (`-5,808`, `-58.08 us`)** | **`380,709 -> 372,759` (`-7,950`, `-79.50 us`)** | — | **64,512** | **825,344** | **`49,664 -> 31,232` (`-18,432 B`)** | **`772 -> 436`** | **None** |
| D2-off (`d2off_wgon`) | `conv1` | `61,952 -> 61,952` (`+0`) | `82,159 -> 82,159` (`+0`) | `2,560->2,560` / `4,444->4,444` | 3,072 | 131,072 | `16,384 -> 16,384` | `256 -> 256` | No |
| D2-off (`d2off_wgon`) | `conv2` | `132,864 -> 126,368` (`-6,496`) | `190,373 -> 182,065` (`-8,308`) | `2,560->576` / `4,469->850` | 16,384 | 393,216 | `16,384 -> 4,096` (`-12,288`) | `256 -> 32` | No |
| D2-off (`d2off_wgon`) | `conv3` | `65,824 -> 65,824` (`+0`) | `94,032 -> 94,032` (`+0`) | `1,280->1,280` / `2,235->2,235` | 4,096 | 196,608 | `8,192 -> 8,192` | `128 -> 128` | No |
| D2-off (`d2off_wgon`) | `conv4` | `108,672 -> 105,424` (`-3,248`) | `155,093 -> 151,203` (`-3,890`) | `1,280->288` / `2,215->424` | 8,192 | 327,680 | `8,192 -> 2,048` (`-6,144`) | `128 -> 16` | No |
| D2-off (`d2off_wgon`) | `fc10` | `10,556 -> 10,556` (`+0`) | `19,412 -> 19,412` (`+0`) | `72->72` / `110->110` | 32,768 | 32,768 | `512 -> 512` | `4 -> 4` | No |
| **D2-off Total** | **All 5** | **`379,868 -> 370,124` (`-9,744`, `-97.44 us`)** | **`541,069 -> 528,871` (`-12,198`, `-121.98 us`)** | — | **64,512** | **1,081,344** | **`49,664 -> 31,232` (`-18,432 B`)** | **`772 -> 436`** | **None** |
| WG-off (`d2on_wgoff`) | `conv1` | `44,032 -> 44,032` (`+0`) | `55,668 -> 55,668` (`+0`) | `2,560->2,560` / `4,471->4,471` | 55,296 | 55,296 | `16,384 -> 16,384` | `256 -> 256` | No |
| WG-off (`d2on_wgoff`) | `conv2` | `116,992 -> 113,120` (`-3,872`) | `143,702 -> 138,205` (`-5,497`) | `2,560->576` / `4,451->863` | 294,912 | 294,912 | `16,384 -> 4,096` (`-12,288`) | `256 -> 32` | No |
| WG-off (`d2on_wgoff`) | `conv3` | `58,496 -> 58,496` (`+0`) | `71,805 -> 71,805` (`+0`) | `1,280->1,280` / `2,223->2,223` | 147,456 | 147,456 | `8,192 -> 8,192` | `128 -> 128` | No |
| WG-off (`d2on_wgoff`) | `conv4` | `96,128 -> 94,192` (`-1,936`) | `125,790 -> 123,311` (`-2,479`) | `1,280->288` / `2,209->426` | 294,912 | 294,912 | `8,192 -> 2,048` (`-6,144`) | `128 -> 16` | No |
| WG-off (`d2on_wgoff`) | `fc10` | `9,284 -> 9,284` (`+0`) | `12,458 -> 12,458` (`+0`) | `72->72` / `106->106` | 32,768 | 32,768 | `512 -> 512` | `4 -> 4` | No |
| **WG-off Total** | **All 5** | **`324,932 -> 319,124` (`-5,808`, `-58.08 us`)** | **`409,423 -> 401,447` (`-7,976`, `-79.76 us`)** | — | **825,344** | **825,344** | **`49,664 -> 31,232` (`-18,432 B`)** | **`772 -> 436`** | **None** |

Key checks:
- **Exact `-18,432 B/image` HP0 traffic reduction:** Verified exact across all 3 cells and both AXI models (`939,520 -> 921,088 B` in shipping, `1,195,520 -> 1,177,088 B` in D2-off, `1,700,352 -> 1,681,920 B` in WG-off; `conv2` `-12,288 B`, `conv4` `-6,144 B`, A and B reads unchanged).
- **Slower layers:** **None (`0` layers got slower)** across all 3 cells and both AXI models. Both pooled layers (`conv2`, `conv4`) get faster by eliminating 224 and 112 tile write bursts respectively; non-pooled layers (`conv1`, `conv3`, `fc10`) have `0` cycle change.

### 8.2 Modeled ARM Time and Combined End-to-End Estimate (MODEL — NOT Board Wall-Clock)

Using the calibrated A1/C1 Cortex-A9 work model (`u=4, q=8, scale=0.005103 us/unit`, central parameters):

| Metric (Simulated PL @ 100 MHz + **Modeled** ARM) | Control (C off) | Candidate (C on) | Modeled / Sim Change | Gate C Target (Board) | Board Status |
|---|---:|---:|---|---|---|
| HP0 bytes/image (shipping `d2on_wgon`, simulated) | `939,520 B` | `921,088 B` | **`-18,432 B` (exact)** | `>= 18,432 B` saved | Structural (sim verified) |
| **Modeled** pooled-layer ARM unpack + pool (`conv2`, `conv4`) | `329.22 us` | `6.70 us` (added `PK_GEOM` + `pool2` copy) | **`-97.97%`** (sweep `-96.92%` to `-98.66%`) | `>= 75%` reduction | **NOT_RUN** |
| **Modeled** shipping e2e (stalled PL + central ARM) | `4,539.59 us` (`3,807.09 PL + 732.50 ARM`) | `4,137.57 us` (`3,727.59 PL + 409.98 ARM`) | **`-402.02 us` (`-8.86%`, `1.097x`)** | `>= 2%` e2e reduction | **NOT_RUN** |
| **Modeled** shipping e2e (ideal PL + central ARM) | `4,060.54 us` (`3,328.04 PL + 732.50 ARM`) | `3,679.94 us` (`3,269.96 PL + 409.98 ARM`) | **`-380.60 us` (`-9.37%`, `1.103x`)** | `>= 2%` e2e reduction | **NOT_RUN** |
| **Modeled** D2-off e2e (stalled PL + central ARM, info only) | `6,143.19 us` (`5,410.69 PL + 732.50 ARM`) | `5,698.69 us` (`5,288.71 PL + 409.98 ARM`) | **`-444.50 us` (`-7.24%`, `1.078x`)** | Info only (`C-D10`) | **NOT_RUN** |
| Board P95 latency (`P95(candidate) <= P95(control)`) | — | — | — | `P95 <= control` | **NOT_RUN** |

---

## 9. Findings, NOT_RUN Items, and Open Items

### 9.1 Findings
- **Zero RTL defects and zero firmware defects** were observed across all **3,221 RTL jobs** (Verilator + QuestaSim, dual-bank and single-bank, ideal and stalled AXI, CIFAR-10 and MNIST) and all **9,900 CIFAR-10 host-emulation inferences**, **1,300 MNIST host inferences**, `82/0` host self-test, PK refusal checks, and unsupported-shape fallback checks.
- **Closed C2 `NOT_RUN` (`ENABLE_PINGPONG=0` with PK on):** Verified across 55 QuestaSim RTL jobs (ideal and stalled AXI, 3 cells) with zero overlap cycles, `0` SVA failures, and `0` X/Z events.
- **Note on `ENABLE_PINGPONG=0` tooling (informational, no RTL defect):** Because `npu_platform_wrapper` does not expose `ENABLE_PINGPONG` as a top-level parameter of `zedboard_npu_subsys_v`, overriding it without editing RTL requires multi-dot `defparam` (`dut.u_impl.u_npu_wrapper.core.ENABLE_PINGPONG = 1'b0`), which QuestaSim 10.7c supports natively while Verilator 5.032 rejects (`Unsupported: defparam with more than one dot`). Single-bank qualification therefore ran in QuestaSim 10.7c with full 4-state SVA and X-checks.
- **Note on QuestaSim `$fatal` exit behavior (resolved in sysqual runner):** Under `vsim -c -onfinish stop`, `$fatal` halts `run -all` with `[runStatus -full] = "break simulation_stop unknown"` rather than returning a nonzero shell status if a macro ends with `quit -code 0`. `sim_common.py` inspects `runStatus -full` in its `.do` macro and forces `quit -code 2` on any non-`$finish` stop, proven by the QuestaSim `nonzero_exit` negative control.

### 9.2 NOT_RUN Items (Deferred to Separately Authorized Physical Board Bring-Up)
1. Physical ZedBoard mean end-to-end latency on the matched shipping pair (`>= 2%` reduction gate, `PK-P-01` / `C-D10`).
2. Physical ZedBoard P95 latency (`P95(candidate) <= P95(control)`, `PK-P-01` / `C-D10`).
3. Physical ZedBoard pooled-layer ARM unpack + pool wall-clock timing (`>= 75%` reduction gate, `PK-P-01` / `C-D10`).
4. Physical ARM `78/0` VGU self-test execution on ZedBoard (paired with the `82/0` host emulation pass above).
5. Physical ZedBoard 10,000-image MNIST regression (`A2`).
6. Dedicated bypass/PK endpoint timing query on the final C2 routed Vivado checkpoint (carried over as `NOT_RUN` from `p3/09_pool_pack/reports/C2_RESULTS.md`).

### 9.3 Open Items
1. **Human sign-off for final bring-up (`VERIFICATION.md` §C3 step 4):** Human review of this system qualification report alongside C2 (`p3/09_pool_pack/reports/C2_RESULTS.md`) and independent C3 DV/review deliverables before authorizing physical board bring-up.
2. **C2 plan review notes O1, O4, O5, O6** (carried over from `C2_RESULTS.md` §7: RAMB output register choice, `WRITE_C` monitor counters, copy timer charging in `baseline.c`, diagnostic record layout omitting unpooled tensors when `pk_en=1`).
3. **Stale reject labels in `p3/09_pool_pack/reports/golden_summary.json`** (carried over from `C2_RESULTS.md` §7; not cited or used as an oracle here).
4. **Optional parameter plumbing:** If single-bank (`ENABLE_PINGPONG=0`) simulation is ever desired in Verilator without `defparam`, propagating `ENABLE_PINGPONG` through `npu_platform_wrapper` and `zedboard_npu_subsys` would require a separate RTL change outside this qualification scope.

---

## 10. Reproduction Commands

Run from the repository root with a verified CIFAR-10 reference export `<ref>` (matching `p3/05_cifar10_vgu/reports/goldens.json`) and a git-ignored output directory `<out>` (e.g., `obj/c_sysqual`), with `TEMP`/`TMP` set inside `<out>`:

```powershell
# 1. Negative controls (nonzero exit, missing marker, assertion failure) on Verilator + QuestaSim
python -B p3/09_pool_pack/sysqual/run_neg_controls.py <out>/neg_controls --sim both

# 2. Chained CIFAR-10 RTL — shipping cell (100 diagnostic images, C off/on = 1,000 jobs)
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_ship_100_vl --sim verilator --images 0-99 --cells d2on_wgon_pkoff,d2on_wgon_pkon --workers 2

# 3. Chained CIFAR-10 RTL — D2-off & WG-off cells (20 diagnostic images = 400 jobs)
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_aux_20_vl --sim verilator --images 0-19 --cells d2off_wgon_pkoff,d2off_wgon_pkon,d2on_wgoff_pkoff,d2on_wgoff_pkon --workers 2

# 4. QuestaSim 10.7c 4-state + SVA + X-check subset (all 6 cells ideal + shipping stalled)
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_all6_qs --sim questa --images 0-2 --cells d2on_wgon_pkoff,d2on_wgon_pkon,d2off_wgon_pkoff,d2off_wgon_pkon,d2on_wgoff_pkoff,d2on_wgoff_pkon
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_ship_stall_qs --sim questa --stall --images 0-1 --cells d2on_wgon_pkoff,d2on_wgon_pkon

# 5. Single-bank (ENABLE_PINGPONG=0) with PK on in QuestaSim (ideal 3 cells + stalled shipping)
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_sb_ideal_qs --sim questa --single-bank --images 0-2 --cells d2on_wgon_pkon,d2off_wgon_pkon,d2on_wgoff_pkon
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py <ref> <out>/cifar_sb_stall_qs --sim questa --single-bank --stall --images 0-1 --cells d2on_wgon_pkon

# 6. Host firmware (1,000 images x 9 cells, ARM builds, 82/0 self-test, PK refusal, fallback, RTL xcheck)
python -B p3/09_pool_pack/sysqual/run_host_fw.py <ref> <out>/host_fw --chain-summary <out>/cifar_ship_100_vl/chain_sysqual.json

# 7. MNIST raw and fused regressions with pk_en=0 (host + 1,600 Verilator jobs + 16 QuestaSim jobs)
python -B p3/09_pool_pack/sysqual/run_mnist_reg.py <out>/mnist --questa-subset 2

# 8. Simulated PL cycles, HP0 traffic (-18,432 B/image), and modeled ARM estimate (ideal + stalled)
python -B p3/09_pool_pack/sysqual/run_perf_estimate.py <ref> <out>/perf --sim verilator
```
