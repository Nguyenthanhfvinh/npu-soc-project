# Phase B System Qualification Report (VERIFICATION.md Step 4)

**Status:** PASS (simulation and host qualification complete; physical board gates remain **NOT_RUN** for final bring-up).
**Date:** 2026-12-02
**Base Revision:** `610ea9d` (integrated B2 window-generator RTL at `94e31ee`, CSR debug-JSON fix, Gate B approved 2026-12-01, B3 Part 1).
**Scope:** Simulation and host system-level qualification of the direct 3x3 window generator (WG) across all four matched configurations (`D2 off/on` x `WG off/on`) in both `raw` and `VGU` dispatch paths where WG applies, plus 100-image MNIST regression (`raw` and `fused`, `WG off` and `WG on`), simulated PL cycle/HP0 traffic profiling (`B-D11`), and modeled conv-prep analysis. No RTL or firmware source files were modified; no board, JTAG, or bitstream loads were executed.

---

## 1. Executive Summary

| Qualification Area | Scope | Tool / Backend | Result |
|---|---|---|---|
| **Chained CIFAR-10 RTL (100 diagnostic images)** | All 4 matched cells (`D2 off/on` x `WG off/on`) x `{raw, vgu}` x 5 layers (`conv1..conv4 + fc10`) = **4,000 RTL jobs** | Verilator 5.032 (`--assert`, `wg_sysqual_tb` + `vgu_bus_properties` + `npu_assertions.sv`) | **PASS** — 15/15 raw boundaries, 11/11 VGU logical boundaries, 4/4 physical `packed_c8` spans, logits and argmax byte-exact vs frozen manifest across all 4 cells |
| **Chained CIFAR-10 RTL 4-State + SVA Check** | All 4 matched cells x `{raw, vgu}` x 3 images (`0-2`) x 5 layers = **120 RTL jobs** | QuestaSim 10.7c (4-state + SVA) | **PASS** — 0 errors, 0 SVA failures, identical cross-cell digests |
| **CIFAR-10 Host Firmware (1,000 board + 100 diag images)** | All 8 cells (`{raw, vgu}` x `{D2 off, on}` x `{WG off, on}`) | Host `gcc 16.1.0` (`cifar10-host.exe`), ARM `arm-xilinx-eabi-gcc 13.3.0` build verified | **PASS** — `771/1,000` correct in every cell, identical `board.logits.bin` and `board.argmax.bin` digests across all 8 cells; 4/4 `packed_c8` spans match RTL byte-for-byte |
| **VGU Host Self-Test & Negative Checks** | Host `vgutest`, DMA policy suite, `ZB_HOST_NO_WG=1` refusal | `vgutest-host.exe`, `test_dma_policy.py` | **PASS** — `82/0` host self-test (78/0 ARM split deferred to bring-up), DMA policy pass, `ZB_HOST_NO_WG=1` exits `16` (`ST_NO_WG`) |
| **MNIST Regression (100 built-in images)** | Legacy check, untouched `zedboard_mnist_app`, `zedboard_demo --host` (`raw`, `fused`), host WG harness (8 modes), chained RTL (8 modes = **1,600 RTL jobs**) | Host `gcc 16.1.0` + Verilator 5.032 | **PASS** — MLP `99/100`, CNN `97/100`, 0 mismatches across all raw/fused and WG off/on cells |
| **Simulated PL Cycles & B-D11 HP0 Traffic** | 44 full-shape jobs (CIFAR + MNIST) x 2 AXI models (`ideal`, `stalled`) = **88 RTL jobs** | Verilator 5.032 + A1 calibrated ARM model | **PASS (simulated)** — `993.0 KiB/image` saved on D2-off pair (`>= 900 KiB`), `743.0 KiB/image` saved on D2-on pair (`>= 743 KiB`), zero HP0 expansion writes; modeled conv-prep `-98.44%` |
| **Physical Board Latency, P95, Conv-Prep Wall-Clock, 78/0 ARM Self-Test** | ZedBoard hardware bring-up (`A2.md`, `VERIFICATION.md` step 5) | Hardware / JTAG | **NOT_RUN** — deferred to separately authorized final bring-up |

---

## 2. Provenance and Frozen Inputs

- **Frozen CIFAR-10 reference manifest** (`p3/05_cifar10_vgu/reports/goldens.json`): regenerated cleanly via `p3/05_cifar10_vgu/verify.py` (Float `7,707/10,000`, INT8 `7,714/10,000`, 24 evaluation files, 15 diagnostic boundaries) and verified SHA-256 identical to `goldens.json` (`581bd4da31b8ba2270d6f04cc8e7c48c69735522b6ec054aa88e3a45d74726b5`).
- **Frozen CIFAR-10 INT8 checkpoint** (`p3/05_cifar10_vgu/artifacts/int8.npz`): SHA-256 `ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2`.
- **Firmware source digests** (untouched from base `610ea9d`):
  - `cifar10` benchmark firmware sources: `311dbc9b2a122b92ec68a5c7c49626d9672f160676a592c7d1eed75a75b14876`
  - `vgutest` self-test firmware sources: `e511b1799cbb66f1641258f3637230c5b170ba65fbbaf576153992e210f3890d`
- **Built firmware binaries** (fresh builds in out-of-repo `<out>/host_fw/`):
  - `cifar10-host.exe` (`gcc 16.1.0`): `0247c45fea883640415d160c4e9ffe012841c5337664918032bcaf2682972661`
  - `vgutest-host.exe` (`gcc 16.1.0`): `f38bdf9b412eac855547d19a965bd6e820da8af0be5d6880e7b886210521a92c`
  - `cifar10.elf` (`arm-xilinx-eabi-gcc 13.3.0`, `_zb_jtag_done = 0x100228`): `878d7ad475e4c311d30984289812bca71468dd96734d3b951fcd5a4d0f559989`
  - `vgutest.elf` (`arm-xilinx-eabi-gcc 13.3.0`, `_zb_jtag_done = 0x100228`): `28bf21d270bfbbb10fdf2dd3ffebf8ebb9e8b652148c9ca3d6564feeb1ee8484`
- **Tools:** Python 3.12.10 (Windows) / 3.14.4 (WSL), Verilator 5.032, QuestaSim-64 10.7c, MSYS2 GCC 16.1.0, Vitis 2025.1 `arm-xilinx-eabi-gcc 13.3.0`.
- **Qualification scripts added** (under `p3/08_window_gen/sysqual/`, zero RTL or shipping firmware edits):
  - `p3/08_window_gen/sysqual/wg_sysqual_tb.sv`
  - `p3/08_window_gen/sysqual/run_cifar_chain.py`
  - `p3/08_window_gen/sysqual/run_host_fw.py`
  - `p3/08_window_gen/sysqual/mnist_wg_host_test.c`
  - `p3/08_window_gen/sysqual/run_mnist_reg.py`
  - `p3/08_window_gen/sysqual/run_perf_estimate.py`

---

## 3. Chained CIFAR-10 RTL Qualification (100 Diagnostic Images x 4 Matched Cells)

Per `VERIFICATION.md` step 4, only the frozen input pixels (`diagnostic.input.bin`) enter each chain, and every completed layer boundary is verified byte-for-byte against the frozen manifest before feeding the next layer (`conv1 -> conv2 -> pool1 -> conv3 -> conv4 -> pool2 -> flatten -> fc10 -> logits -> argmax`). Shipping bypass cells (`WG off`) were verified first before evaluating the corresponding `WG on` candidates.

Every RTL job executed through `zedboard_npu_subsys_v` over AXI4-Lite + S_AXI_HP0 with live `vgu_bus_properties`, `npu_assertions.sv`, idle WG capability probe (`wg_cap == 0x01`, `wg_sts == 0x00`), `wg_geom` write/readback (`0x2600`), `EXT_CTRL` readback (`0x2000`), logical action count verification (`MT * NT * (3Q + 2)` per `WG-C-03`), zero HP0 expansion writes (`AW` strictly within `[C_BASE, C_BASE + span)`), accepted R beat byte accounting (`r_beat_bytes == bytes_a + bytes_b`), and 4 KiB C-span guard bands poisoned with `0xA5`.

### 3.1 Matched Cell Results

| Cell | Role | Conv `EXT_CTRL` (Raw / VGU) | `fc10` `EXT_CTRL` | Verilator 5.032 (100 imgs x 2 modes) | QuestaSim 10.7c 4-State + SVA (3 imgs x 2 modes) | Cross-Cell Digest Parity |
|---|---|---|---|---|---|---|
| `d2off_wgoff` | Bypass control (D2-off) | `0x00` / `0x60` | `0x00` | **PASS** (1,000 jobs, 118.8 s) | **PASS** (30 jobs, 0 errors, 0 SVA fails) | Exact match |
| `d2off_wgon` | WG candidate (D2-off) | `0x80` / `0xe0` | `0x00` | **PASS** (1,000 jobs, 107.5 s) | **PASS** (30 jobs, 0 errors, 0 SVA fails) | Exact match |
| `d2on_wgoff` | Bypass control (D2-on) | `0x0c` / `0x6c` | `0x0c` | **PASS** (1,000 jobs, 117.2 s) | **PASS** (30 jobs, 0 errors, 0 SVA fails) | Exact match |
| `d2on_wgon` | WG candidate (D2-on, shipping) | `0x8c` / `0xec` | `0x0c` | **PASS** (1,000 jobs, 112.0 s) | **PASS** (30 jobs, 0 errors, 0 SVA fails) | Exact match |

### 3.2 Byte-Exact Boundary and Physical Packed C Span Digests (All 100 Diagnostic Images)

All four matched cells produced identical SHA-256 digests on every logical boundary (matching `p3/05_cifar10_vgu/reports/goldens.json`) and on all four physical VGU-L-07 packed C spans (matching host firmware emulation byte-for-byte, with all padded lanes verified `0`):

| Boundary / Physical Span | Paths Checked | Total Bytes (100 imgs) | SHA-256 Digest | Match vs Manifest / FW |
|---|---|---:|---|---|
| `input` | Raw, VGU (all 4 cells) | 307,200 | `b70c6fddd53b38e39d0229b681873c21fb3830d7228f92941ce1455a9b13ab78` | EXACT |
| `conv1.acc` | Raw (all 4 cells) | 6,553,600 | `9b6f929bf8ae44a3104dc512efb2b81c27255d0e2ef4ed28d72f88e738c90865` | EXACT |
| `conv1.packed_c8` (physical) | VGU RTL + Host FW (all 4 cells) | 1,638,400 | `6f63a1942830e96c6009c852e1d5d951c64b07900981f6ab4cd2042d0a566429` | EXACT (RTL == FW) |
| `conv1.out` | Raw, VGU (all 4 cells) | 1,638,400 | `b1981f3b481ea2ab4c3857c45f8fd47991951d847cb4a608ab3b2e9877669167` | EXACT |
| `conv2.acc` | Raw (all 4 cells) | 6,553,600 | `47854bede4e3870d80a7030491e697b038c43e46aa3bb5d2d6da13403173f513` | EXACT |
| `conv2.packed_c8` (physical) | VGU RTL + Host FW (all 4 cells) | 1,638,400 | `49fd72a2b27c6fd17f096c03ddfa9d2535071b1ab50c9f2163b9a01b9a8d9eca` | EXACT (RTL == FW) |
| `conv2.out` | Raw, VGU (all 4 cells) | 1,638,400 | `7dac7f562dc16d5f9245d96b9e5740ab09afb47c1da346c1229ae245dc73953d` | EXACT |
| `pool1.out` | Raw, VGU (all 4 cells) | 409,600 | `da069f17f4db6891e3338f1a13d6d5483346cea98db6a0fe53d85db150de21d6` | EXACT |
| `conv3.acc` | Raw (all 4 cells) | 3,276,800 | `e71dd56d1de70990d32c4b0e51da9cdf0bf3bfca8942a1550c58a50b7c079796` | EXACT |
| `conv3.packed_c8` (physical) | VGU RTL + Host FW (all 4 cells) | 819,200 | `053a8310125a7805e3b7b2c9368874bcf6ebcbeaf283f3ef823126b65537502d` | EXACT (RTL == FW) |
| `conv3.out` | Raw, VGU (all 4 cells) | 819,200 | `7db9e95f4f6a9ee0c8c6f756fd2940b06f2de901fb441266ff9a65e7f552e875` | EXACT |
| `conv4.acc` | Raw (all 4 cells) | 3,276,800 | `ce328a12288f3c4a86c6f7ceb3656862c4939322d6bd98a92255acd558d40f8c` | EXACT |
| `conv4.packed_c8` (physical) | VGU RTL + Host FW (all 4 cells) | 819,200 | `e56a6d8be329031404957d54786307d21dd437276be78c85647d99b927154d92` | EXACT (RTL == FW) |
| `conv4.out` | Raw, VGU (all 4 cells) | 819,200 | `c83d27f0dbc24a6808f7e43312c31b37b9129a88ada69238c773cb0d38ac6bcb` | EXACT |
| `pool2.out` | Raw, VGU (all 4 cells) | 204,800 | `637b83d73282d86511a0f5d6ae7fa81a58ddc384c61e3fa61f1659108ba1ef09` | EXACT |
| `flatten` | Raw, VGU (all 4 cells) | 204,800 | `637b83d73282d86511a0f5d6ae7fa81a58ddc384c61e3fa61f1659108ba1ef09` | EXACT |
| `fc10.acc` | Raw, VGU (all 4 cells) | 4,000 | `f934a49d4fc5b66166cc017c83d09d7ff075b35d60163b3e98b69b682b1c5371` | EXACT |
| `logits` | Raw, VGU (all 4 cells) | 4,000 | `ea430dc9991ca6c25cabc0ec905796a1ececae30a5928a761cb3664b31db5704` | EXACT |
| `argmax` | Raw, VGU (all 4 cells) | 100 | `a73ea44590b8dd06e4489aa87d901979bc7a85daf0755d6c692ee6d31d80a76d` | EXACT |

---

## 4. CIFAR-10 Host Firmware Qualification (1,000 Images) and Self-Test

The shipping firmware (`p3/05_cifar10_vgu/raw_baseline/baseline.c` + `fpga/zedboard/sw/zedboard_npu_driver.c`) was compiled cleanly with `-Wall -Wextra -Werror` for both host emulation and ARM Cortex-A9 bare-metal targets, and executed through `p3/05_cifar10_vgu/raw_baseline/run.py` across all 8 cells (`{raw, vgu}` x `{D2 off, on}` x `{WG off, on}`).

| Host Cell | `job_ext_ctrl` Readback (`conv1..4`, `fc10`) | Diag Images | Board Images | Correct | `board.logits.bin` & `board.argmax.bin` | Result |
|---|---|---:|---:|---:|---|---|
| `raw_d2off_wgoff` | `0x0, 0x0, 0x0, 0x0, 0x0` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgoff` | `0x60, 0x60, 0x60, 0x60, 0x0` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `raw_d2off_wgon` | `0x80, 0x80, 0x80, 0x80, 0x0` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2off_wgon` | `0xe0, 0xe0, 0xe0, 0xe0, 0x0` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `raw_d2on_wgoff` | `0xc, 0xc, 0xc, 0xc, 0xc` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2on_wgoff` | `0x6c, 0x6c, 0x6c, 0x6c, 0xc` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `raw_d2on_wgon` | `0x8c, 0x8c, 0x8c, 0x8c, 0xc` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |
| `vgu_d2on_wgon` | `0xec, 0xec, 0xec, 0xec, 0xc` | 100 | 1,000 | `771 / 1,000` | Identical to frozen manifest | **PASS** |

- **1,000-image `board.logits.bin` SHA-256** (identical across all 8 cells): `ce0e33067e806237fb09270dad97895cae939cc87e2544b8ebb7be78912e3ab7`
- **1,000-image `board.argmax.bin` SHA-256** (identical across all 8 cells): `d299d7854dcbedbf98f2500163c3a4a65372e36fcf2afa3d512f8ea41418766a`
- **Host VGU self-test (`vgutest-host.exe`)**: **`82 checks, 0 failures`** (`82/0`, per A1 decision record). The `78/0` ARM hardware split belongs to the final board bring-up (**NOT_RUN**).
- **DMA policy backward-compatibility (`p3/05_cifar10_vgu/qual/test_dma_policy.py`)**: **PASS** (absent, TRIM_K-only, and DMA_PIPE-only driver capability reports in raw and VGU dispatch).
- **Explicit WG refusal negative check (`ZB_HOST_NO_WG=1` + `wg_on`)**: **PASS** — cleanly exits with status `16` (`ST_NO_WG`) and writes no output file.

---

## 5. MNIST Regression (100 Built-In Images, Raw and Fused, WG Off and WG On)

The built-in MNIST CNN convolution (`28x28x1` VALID, `pad=0`, `M=676`, `N=8`, `K=9`, 19 row-straddling M tiles, 4 padded trailing rows) is a legal `WG-T-03` shape; FC (`1x10x1352`) and MLP stay WG-off. Both legacy WG-off regressions and WG-on raw/fused regressions were verified across all 100 built-in images:

### 5.1 Host Regressions

| Suite | Scope | Accuracy | Mismatches vs CPU | Result |
|---|---|---|---|---|
| `p3/04_trained_workloads/verify_trained.py --check` | 100 examples/model, 3 backends, normal/`-O`, zero skips | MLP 99/100, CNN 97/100 | 0 | **PASS** |
| `fpga/zedboard/sw/zedboard_mnist_app.c` (host) | Untouched shipping app: GEMM sweep + 100 built-in MLP/CNN (Std + Turbo) + IRQ sim | MLP 99/100, CNN 97/100 | 0 | **PASS** |
| `zedboard_demo.py --host --cnn-output raw` | 100 built-in images, WG off, raw conv output | MLP 99/100, CNN 97/100 | 0 (`100/100` bit-exact) | **PASS** |
| `zedboard_demo.py --host --cnn-output fused` | 100 built-in images, WG off, legacy fused INT8 output | MLP 99/100, CNN 97/100 | 0 (`100/100` bit-exact) | **PASS** |
| `p3/08_window_gen/sysqual/mnist_wg_host_test.c` | 100 built-in CNN images x 8 modes (`{raw, fused}` x `{D2 off, on}` x `{WG off, on}`), padded rows `676..679 == 0`, C guard | CNN 97/100 (all 8 modes) | 0 | **PASS** |

### 5.2 Chained MNIST RTL Regression (Verilator 5.032, 100 Built-In Images x 8 Modes = 1,600 Jobs)

All 8 chained RTL cells (`mnconv -> maxpool2 -> mnfc`, `A_BROADCAST=1` matching shipping MNIST turbo) produced identical logits (`9fa2adafa2d15cc02f93112a5178a415347186d2ca19c6cfa19ce25d285fc4fd`) and argmax (`58ba92c39ab34c6fdbea46185e11d4d7f35cc7a13f3dfeb3c5afa84f6958b85b`), `97/100` CNN accuracy, zero padded-lane errors, and exact conv span parity:

| MNIST RTL Cell | Conv `EXT_CTRL` | FC `EXT_CTRL` | Conv Ideal / Stalled Cyc | FC Ideal / Stalled Cyc | Conv A HP0 (B) | Total HP0/img (B) | Accuracy & Parity |
|---|---|---|---:|---:|---:|---:|---|
| `raw_d2off_wgoff` | `0x01` | `0x01` | 30,260 / 43,500 | 7,304 / 13,433 | 43,520 | 154,368 | **PASS** (97/100, 100/100 exact) |
| `raw_d2off_wgon` | `0x81` | `0x01` | 26,308 / 34,098 | 7,304 / 13,433 | 896 | 111,744 | **PASS** (97/100, 100/100 exact) |
| `fused_d2off_wgoff` | `0x11` | `0x01` | 22,100 / 34,482 | 7,304 / 13,433 | 43,520 | 138,048 | **PASS** (97/100, 100/100 exact) |
| `fused_d2off_wgon` | `0x91` | `0x01` | 18,148 / 25,153 | 7,304 / 13,433 | 896 | 95,424 | **PASS** (97/100, 100/100 exact) |
| `raw_d2on_wgoff` | `0x0d` | `0x0d` | 14,280 / 18,517 | 6,280 / 8,362 | 6,120 | 77,776 | **PASS** (97/100, 100/100 exact) |
| `raw_d2on_wgon` | `0x8d` | `0x0d` | 15,768 / 19,031 | 6,280 / 8,362 | 896 | 72,552 | **PASS** (97/100, 100/100 exact) |
| `fused_d2on_wgoff` | `0x1d` | `0x0d` | 10,030 / 13,442 | 6,280 / 8,362 | 6,120 | 61,456 | **PASS** (97/100, 100/100 exact) |
| `fused_d2on_wgon` | `0x9d` | `0x0d` | 11,518 / 13,968 | 6,280 / 8,362 | 896 | 56,232 | **PASS** (97/100, 100/100 exact) |

Note: `raw_d2on_wgoff` (`14,280 + 6,280 = 20,560` ideal cyc) and `fused_d2on_wgoff` (`10,030 + 6,280 = 16,310` ideal cyc) reproduce A1 `PROFILE.md` to the exact cycle. WG reduces MNIST conv A HP0 traffic from `6,120 B` (`D2-on`) or `43,520 B` (`D2-off`) to `896 B` (28 aligned 32-byte rows), saving `5,224 B` (`D2-on`) or `42,624 B` (`D2-off`) per image.

---

## 6. Simulated Performance Estimate and B-D11 HP0 Traffic (Simulation Only — NOT Board)

> **IMPORTANT — Simulation and Modeling Scope Only:** All cycle counts below are **simulated PL cycles at 100 MHz** measured in Verilator 5.032 (`wg_sysqual_tb.sv`) under two synthetic AXI memory models matching A1 (`p3/06_upgrade_profile/simulate.py`): `ideal` (`RD_LAT=1`, no stalls) and `stalled` (`RD_LAT=16`, qualification LFSR AR/R/AW/W stalls, `b_delay=6`). All ARM conv-prep and end-to-end latency figures are **modeled** from the A1 calibrated work equations (`p3/06_upgrade_profile/estimate.py`). Physical board mean latency, board P95 latency, and board conv-prep wall-clock remain **NOT_RUN** until final hardware bring-up.

### 6.1 Per-Image Simulated PL Cycles and HP0 Bytes (CIFAR-10: `conv1..conv4 + fc10`)

| Cell | Path | Ideal PL Cycles (`us` @ 100 MHz) | Stalled PL Cycles (`us` @ 100 MHz) | WG Row DMA Cyc (Ideal / Stalled) | HP0 A Read (B) | HP0 B Read (B) | HP0 C Write (B) | Total HP0 (B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `vgu_d2off_wgoff` | VGU control (D2-off) | 421,436 (4,214.36) | 720,441 (7,204.41) | 0 / 0 | 1,081,344 | 1,081,344 | 49,664 | 2,212,352 |
| `vgu_d2off_wgon` | VGU + WG (D2-off) | 379,868 (3,798.68) | 541,363 (5,413.63) | 4,736 / 9,154 | 64,512 | 1,081,344 | 49,664 | 1,195,520 |
| `vgu_d2on_wgoff` | VGU control (D2-on) | 324,932 (3,249.32) | 409,287 (4,092.87) | 0 / 0 | 825,344 | 825,344 | 49,664 | 1,700,352 |
| `vgu_d2on_wgon` | VGU + WG (D2-on, shipping) | 332,804 (3,328.04) | 381,029 (3,810.29) | 4,256 / 6,212 | 64,512 | 825,344 | 49,664 | 939,520 |
| `raw_d2off_wgoff` | Raw control (D2-off) | 495,164 (4,951.64) | 801,301 (8,013.01) | 0 / 0 | 1,081,344 | 1,081,344 | 197,120 | 2,359,808 |
| `raw_d2off_wgon` | Raw + WG (D2-off) | 453,596 (4,535.96) | 622,050 (6,220.50) | 4,736 / 9,116 | 64,512 | 1,081,344 | 197,120 | 1,342,976 |
| `raw_d2on_wgoff` | Raw control (D2-on) | 363,332 (3,633.32) | 455,227 (4,552.27) | 0 / 0 | 825,344 | 825,344 | 197,120 | 1,847,808 |
| `raw_d2on_wgon` | Raw + WG (D2-on) | 371,204 (3,712.04) | 427,019 (4,270.19) | 4,256 / 6,275 | 64,512 | 825,344 | 197,120 | 1,086,976 |

Observations:
- Bypass ideal totals (`421,436` VGU / `495,164` raw) match A1 `PROFILE.md` to the exact cycle.
- Under the `stalled` AXI model, WG reduces simulated PL cycles in **both** matched pairs: **`-179,078` cyc (`-24.86%`)** on VGU D2-off and **`-28,258` cyc (`-6.90%`)** on VGU D2-on. Under zero-stall `ideal` memory, D2-on WG adds `+7,872` cyc (`+2.42%`, `+78.7 us`) relative to D2-on trimmed DMA_PIPE because local window generation + `conv1` shared-port scatter take slightly longer than zero-wait-state DDR reads, while still eliminating `760,832 B` of HP0 reads and the ARM `pack_input` loops.
- Zero HP0 expansion writes occurred on any job (`WG-P-01`); every accepted `R` beat byte count equaled `bytes_a + bytes_b` exactly.

### 6.2 Per-Layer Simulated PL Cycles and HP0 Bytes (VGU Path, All 4 Cells)

| Layer (`M x N x K`) | Cell | Ideal PL Cyc | Stalled PL Cyc | WG Row DMA (Id / St) | HP0 A (B) | HP0 B (B) | HP0 C (B) | Total HP0 (B) | Actions |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `conv1` (`1024x16x27`) | `d2off_wgoff` | 71,168 | 108,589 | 0 / 0 | 131,072 | 131,072 | 16,384 | 278,528 | 1,280 |
| `conv1` (`1024x16x27`) | `d2off_wgon` | 61,952 | 82,114 | 480 / 1,023 | 3,072 | 131,072 | 16,384 | 150,528 | 1,280 |
| `conv1` (`1024x16x27`) | `d2on_wgoff` | 44,032 | 55,551 | 0 / 0 | 55,296 | 55,296 | 16,384 | 126,976 | 1,280 |
| `conv1` (`1024x16x27`) | `d2on_wgon` | 46,592 | 53,897 | 480 / 1,015 | 3,072 | 55,296 | 16,384 | 74,752 | 1,280 |
| `conv2` (`1024x16x144`) | `d2off_wgoff` | 148,736 | 257,179 | 0 / 0 | 393,216 | 393,216 | 16,384 | 802,816 | 2,816 |
| `conv2` (`1024x16x144`) | `d2off_wgon` | 132,864 | 190,438 | 2,432 / 4,640 | 16,384 | 393,216 | 16,384 | 425,984 | 2,816 |
| `conv2` (`1024x16x144`) | `d2on_wgoff` | 116,992 | 143,671 | 0 / 0 | 294,912 | 294,912 | 16,384 | 606,208 | 2,816 |
| `conv2` (`1024x16x144`) | `d2on_wgon` | 119,776 | 134,872 | 2,144 / 2,910 | 16,384 | 294,912 | 16,384 | 327,680 | 2,816 |
| `conv3` (`256x32x144`) | `d2off_wgoff` | 74,368 | 128,687 | 0 / 0 | 196,608 | 196,608 | 8,192 | 401,408 | 1,408 |
| `conv3` (`256x32x144`) | `d2off_wgon` | 65,824 | 94,079 | 608 / 1,158 | 4,096 | 196,608 | 8,192 | 208,896 | 1,408 |
| `conv3` (`256x32x144`) | `d2on_wgoff` | 58,496 | 71,799 | 0 / 0 | 147,456 | 147,456 | 8,192 | 303,104 | 1,408 |
| `conv3` (`256x32x144`) | `d2on_wgon` | 59,376 | 66,698 | 560 / 865 | 4,096 | 147,456 | 8,192 | 159,744 | 1,408 |
| `conv4` (`256x32x288`) | `d2off_wgoff` | 116,608 | 206,507 | 0 / 0 | 327,680 | 327,680 | 8,192 | 663,552 | 2,176 |
| `conv4` (`256x32x288`) | `d2off_wgon` | 108,672 | 155,253 | 1,216 / 2,333 | 8,192 | 327,680 | 8,192 | 344,064 | 2,176 |
| `conv4` (`256x32x288`) | `d2on_wgoff` | 96,128 | 125,858 | 0 / 0 | 294,912 | 294,912 | 8,192 | 598,016 | 2,176 |
| `conv4` (`256x32x288`) | `d2on_wgon` | 97,776 | 113,154 | 1,072 / 1,422 | 8,192 | 294,912 | 8,192 | 311,296 | 2,176 |
| `fc10` (`1x10x2048`) | `d2off` (WG off) | 10,556 | 19,479 | 0 / 0 | 32,768 | 32,768 | 512 | 66,048 | 196 |
| `fc10` (`1x10x2048`) | `d2on` (WG off) | 9,284 | 12,408 | 0 / 0 | 32,768 | 32,768 | 512 | 66,048 | 196 |

### 6.3 Per-Layer Simulated PL Cycles and HP0 Bytes (Raw Path, All 4 Cells)

| Layer | `d2off_wgoff` (Id / St cyc) | `d2off_wgon` (Id / St cyc) | `d2on_wgoff` (Id / St cyc) | `d2on_wgon` (Id / St cyc) | Raw C Write (B) |
|---|---:|---:|---:|---:|---:|
| `conv1` | 95,744 / 135,513 | 86,528 / 109,140 | 56,832 / 70,861 | 59,392 / 69,154 | 65,536 |
| `conv2` | 173,312 / 284,282 | 157,440 / 217,245 | 129,792 / 158,871 | 132,576 / 150,146 | 65,536 |
| `conv3` | 86,656 / 142,109 | 78,112 / 107,613 | 64,896 / 79,527 | 65,776 / 74,419 | 32,768 |
| `conv4` | 128,896 / 219,918 | 120,960 / 168,573 | 102,528 / 133,560 | 104,176 / 120,892 | 32,768 |
| `fc10` | 10,556 / 19,479 | 10,556 / 19,479 | 9,284 / 12,408 | 9,284 / 12,408 | 512 |
| **Total** | **495,164 / 801,301** | **453,596 / 622,050** | **363,332 / 455,227** | **371,204 / 427,019** | **197,120** |

### 6.4 Gate B-D11 Two-Control HP0 Traffic Verification (Simulated HP0 Transfers)

| Matched Pair | Control Total HP0 (B) | Candidate Total HP0 (B) | Control Conv+FC A (B) | Candidate Conv+FC A (B) | HP0 Bytes Saved | KiB/image Saved | % Total HP0 Saved | B-D11 Criterion | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| **VGU D2-off pair** | 2,212,352 | 1,195,520 | 1,081,344 | 64,512 | **1,016,832 B** | **993.0 KiB** | 45.96% | `>= 900 KiB` | **PASS (+93.0 KiB margin)** |
| **VGU D2-on pair (shipping)** | 1,700,352 | 939,520 | 825,344 | 64,512 | **760,832 B** | **743.0 KiB** | 44.75% | `>= 743 KiB` | **PASS (exact target)** |
| **Raw D2-off pair** | 2,359,808 | 1,342,976 | 1,081,344 | 64,512 | **1,016,832 B** | **993.0 KiB** | 43.09% | `>= 900 KiB` | **PASS (+93.0 KiB margin)** |
| **Raw D2-on pair** | 1,847,808 | 1,086,976 | 825,344 | 64,512 | **760,832 B** | **743.0 KiB** | 41.17% | `>= 743 KiB` | **PASS (exact target)** |

Note: Compact convolution A reads total `3,072 + 16,384 + 4,096 + 8,192 = 31,744 B`; `fc10` A read (`32,768 B`), all B reads, and all C writes are unchanged (`31,744 + 32,768 = 64,512 B` total A read).

### 6.5 Modeled Conv-Prep and Combined End-to-End Estimate (NOT Board Wall-Clock)

Using the calibrated A1 Cortex-A9 work model (`p3/06_upgrade_profile/estimate.py`, anchored to the historical 10,000-image ZedBoard MNIST CSV, central parameters `u=4, q=8, scale=0.005103 us/unit`):

| Metric (Modeled ARM + Simulated PL @ 100 MHz) | Control (`WG off`) | Candidate (`WG on`) | Modeled Change | Gate B Target (Board) | Board Status |
|---|---:|---:|---|---|---|
| Modeled conv prep (`conv1..conv4` sum, central) | `6,489.09 us` (`787.9 + 2,880.0 + 1,018.4 + 1,802.9`) | `101.25 us` (`9.8 + 52.3 + 13.1 + 26.1`) | **`-98.44%`** (sensitivity `-98.01%` to `-98.82%`, `54.1–163.2 us`) | `>= 70%` conv-prep reduction | **NOT_RUN** |
| Modeled extra WG config (`4 x wg_geom` write + readback) | `0.00 us` | `0.33 us` | `+0.33 us` | Included in total e2e | **NOT_RUN** |
| Modeled VGU D2-on e2e (stalled PL + central ARM) | `11,212.88 us` (`4,092.9 PL + 7,120.0 ARM`) | `4,542.79 us` (`3,810.3 PL + 732.5 ARM`) | **`-59.49%` (`2.47x`)** | `>= 15%` mean e2e reduction | **NOT_RUN** |
| Modeled VGU D2-on e2e (ideal PL + central ARM) | `10,369.33 us` (`3,249.3 PL + 7,120.0 ARM`) | `4,060.54 us` (`3,328.0 PL + 732.5 ARM`) | **`-60.84%` (`2.55x`)** | `>= 15%` mean e2e reduction | **NOT_RUN** |
| Modeled VGU D2-off e2e (stalled PL + central ARM) | `14,324.42 us` (`7,204.4 PL + 7,120.0 ARM`) | `6,146.13 us` (`5,413.6 PL + 732.5 ARM`) | **`-57.09%` (`2.33x`)** | Reported for two-control context | **NOT_RUN** |
| Board P95 latency (`P95(candidate) <= P95(control)`) | — | — | — | `P95 <= control` | **NOT_RUN** |

---

## 7. Findings, NOT_RUN Items, and Open Items

### 7.1 Findings
- **Zero RTL defects and zero firmware defects** were observed across all 5,808 RTL jobs (4,000 chained CIFAR Verilator + 120 chained CIFAR QuestaSim + 1,600 chained MNIST Verilator + 88 perf-profile Verilator) and all 8,800 CIFAR host inferences + 1,300 MNIST host inferences.
- **Note on legacy `p3/05_cifar10_vgu/qual/compare_firmware.py` (informational, no bug):** `compare_firmware.py` compares the `jobs.txt` `a_bytes` field against `build.json`'s static ABI 1.0 `a_bytes` allocation, which applies to `WG off` only. Under `WG on`, the NPU reads the compact NHWC source span (`3,072 / 16,384 / 4,096 / 8,192 B`) instead of the expanded ABI 1.0 span; `p3/08_window_gen/sysqual/run_host_fw.py` cross-checks the four physical `packed_c8` spans directly against `run_cifar_chain.py` without modifying legacy scripts.

### 7.2 NOT_RUN Items (Deferred to Separately Authorized Final Board Bring-Up)
1. Physical ZedBoard mean end-to-end latency on the D2-on matched pair (`>= 15%` reduction gate, `B-D11`).
2. Physical ZedBoard P95 latency (`P95(candidate) <= P95(control)`, `B-D11`).
3. Physical ZedBoard conv-prep wall-clock timing (`>= 70%` reduction gate, `B-D11`).
4. Physical ARM `78/0` VGU self-test execution on ZedBoard (paired with the `82/0` host pass recorded above).
5. Physical 10,000-image MNIST board regression (`A2.md`).

### 7.3 Open Items
1. **Gate 4 human sign-off:** Human review of this system qualification record alongside B2 (`p3/08_window_gen/reports/B2_RESULTS.md`) and B3 independent DV reports before authorizing Gate 5 final board bring-up.
2. **Final board bring-up (`A2.md` / `VERIFICATION.md` step 5):** Execute matched D2-off and D2-on pairs on the B2 bitstream (`94e31ee`) and WG-capable `cifar10.elf` once board access is authorized.

---

## 8. Reproduction Commands

Run from the repository root with a fresh out-of-repo directory `<out>` and a verified CIFAR-10 reference export `<ref>` (generated via `python -B p3/05_cifar10_vgu/verify.py <cifar-10-python.tar.gz> --out <ref>`):

```powershell
# 1. Simulated PL cycles, HP0 traffic (B-D11), and modeled conv-prep (ideal + stalled AXI)
python -B p3/08_window_gen/sysqual/run_perf_estimate.py <ref> <out>/perf

# 2. Chained CIFAR-10 RTL (100 diagnostic images x 4 matched cells x raw/VGU = 4,000 jobs)
python -B p3/08_window_gen/sysqual/run_cifar_chain.py <ref> <out>/cifar_chain_verilator --images 0-99 --workers 8

# 3. QuestaSim 10.7c 4-state + SVA chained CIFAR-10 spot-check (images 0-2 x 4 cells = 120 jobs)
python -B p3/08_window_gen/sysqual/run_cifar_chain.py <ref> <out>/cifar_chain_questa --sim questa --images 0-2

# 4. Host firmware (1,000 CIFAR images x 8 cells), ARM builds, 82/0 host self-test, RTL packed_c8 cross-check
python -B p3/08_window_gen/sysqual/run_host_fw.py <ref> <out>/host_fw --chain-summary <out>/cifar_chain_verilator/chain_sysqual.json

# 5. MNIST 100 built-in images regression (host raw/fused, WG off/on, and 8-mode chained RTL)
python -B p3/08_window_gen/sysqual/run_mnist_reg.py <out>/mnist
```
