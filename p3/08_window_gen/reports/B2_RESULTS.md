# Phase B2 Results: Production RTL and Firmware for Direct 3x3 Window Generator (WG)

**Branch:** `Nguyenthanhfvinh/up-b2-rtl` (base `a586fde`, Gate B approved 2026-12-01)
**Final RTL commit verified in simulation and Vivado 2025.1:** `94e31ee`
**Scope:** Production WG RTL (`fpga/zedboard/rtl/`), regenerated CSR (`m_zed_ctrl_csr.sv` from `WG_B1_PROPOSAL`), driver and CIFAR-10 firmware (`fpga/zedboard/sw/`, `p3/05_cifar10_vgu/raw_baseline/`), B2 self-checks, and fresh Vivado 2025.1 full-SoC 100 MHz implementation.

---

## 1. Commit Summary and Affected Files

| Commit | Summary |
|---|---|
| `bb5a551` | Add Phase B2 affected-file plan (`p3/08_window_gen/B2_PLAN.md`). |
| `dc8967e` | Regenerate `m_zed_ctrl_csr.sv` verbatim from `WG_B1_PROPOSAL`; implement `npu_window_linebuf.sv`, `npu_window_gen.sv`, and integrate WG into `npu_csr.sv`, `npu_controller.sv`, `npu_top.sv`, `npu_platform_wrapper.sv`, `zedboard_npu_subsys.sv`, and ZedBoard build/sim filelists. |
| `dc66f0d` | Add WG v1 idle probe, geometry API, and host emulation to `zedboard_npu_driver.{h,c}`; add selectable WG dispatch (`WG_OFF`/`WG_ON`, `ST_NO_WG`) to `p3/05_cifar10_vgu/raw_baseline/baseline.c` and `run.py`. |
| `8fae964` | Refactor `npu_window_linebuf.sv` and `npu_window_gen.sv` to use a single shared 64-bit write port with 3-bit bank select across the 8 LUTRAM banks (`~4,032` LUT reduction). |
| `a876ce1` | Pipeline WG `ST_PREP1 -> ST_PREP2` and registered line-buffer write port (`lb_w*_q`); decouple `tm_reg_valid` from `ctrl_sel`. |
| `4b8e64f` | Split WG geometry validation across `VAL_WG1`/`VAL_WG2`, track `sc_ci_rem_q` in slow scatter, and register `ctrl_req_q` before `u_zed_ctrl`. |
| `94e31ee` | Compute `c_last_off` in `VAL1` from registered `tiles_v1_q` (eliminates final `-0.090 ns` CSR path and saves 21 FFs). |

**CSR Regeneration:** `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` was regenerated verbatim from sheet `WG_B1_PROPOSAL` of `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` using the external `CSR_Generation.py` v3.4 tool (`--project NPU_ZedBoard --author 'Vinh (user)'`) without modifying the external generator tool.

---

## 2. Gate B Decision Compliance (B-D1..B-D12)

| Decision | Requirement | B2 Implementation Status |
|---|---|---|
| B-D1 | Row commands on existing HP0 DMA | PASS: `npu_window_gen` borrows `npu_axi_dma` exclusively during logical `READ_A`, issuing <=512 B 8-byte-aligned row commands. |
| B-D2 | 8 LUTRAM banks x 4 rows x 16 words | PASS: `npu_window_linebuf` infers 8 banks x 8 byte lanes x `64x8` (`RAM64M x 3`) = `768` LUTRAMs (`96`/bank), `0` RAMB36. |
| B-D3 | Any integer `Cin` within row capacity | PASS: `Cin % 8 == 0` streams at 1 beat/cycle; all `Cin % 8 != 0` scatter through `64x64` distributed-RAM `cmd_buf` (`86` LUTRAMs). Verified `Cin` in `{1, 3, 7, 8, 9, 13, 16, 31, 32, 128}`. |
| B-D4 | `Wout >= 8`, VALID/SAME, 3x3/s1/d1 | PASS: Validated in `VAL_WG1`/`VAL_WG2` (`WG-T-03`). |
| B-D5 | Two gather cycles on row-straddling M tiles | PASS: `ST_GEN` executes pass 0 / pass 1 merge in `partial_word_q` when `straddle_q == 1`. Verified on MNIST (`26x26` VALID) and irregular widths (`Cin=9`, `Cin=13`, `Cin=31`, `W=128`). |
| B-D6 | Row refill counted inside logical `READ_A`; separate physical read events | PASS: `action_count`, `action_index`, `stage_valid`/`accept`, and `a_valid_q` preserved; `LAST_RD` and `LAST_OVERLAP` credit physical HP0 `rd_pend_w`; `mon_wg_row_dma_o` exported on `npu_top`. |
| B-D7 | Core `ERROR_CODE = 1` + prioritized `wg_sts.reason` | PASS: `reason = 1` (zero/narrow), `2` (row capacity), `3` (M/K mismatch), `0` (non-geometry errors / cleared on START, reset, recovery). |
| B-D8 | Stage compact NHWC in uncached DMA A | PASS: `stage_compact_input()` in `baseline.c` copies NHWC into `ZB_DMA_A_BUF`, zeros the rounded suffix, and issues `zb_npu_write_barrier()` under `t->prep`. |
| B-D9 | `A_BASE` as compact source in WG mode; idle enable-bit probe before `wg_cap` | PASS: Implemented in `zedboard_npu_driver.c` with save/restore of existing extension bits; `wg_geom` at `0x2600`, `wg_cap` at `0x2604` (`0x01`), `wg_sts` at `0x2608`. |
| B-D10 | Registered WG-only validation stage | PASS: `VAL_WG1 -> VAL_WG2 -> VAL1 -> VAL2` when `wg_en_i == 1`; bypass (`wg_en_i == 0`) stays `IDLE -> VAL1 -> VAL2` with `+0.757 ns` slack on `csr/a_o -> csr/phase_q`. |
| B-D11 | Matched D2-off (`>=900 KiB/img`) and D2-on (`>=743 KiB/img`) pairs | PASS (simulation & host): Exact HP0 A-read savings are `993.0 KiB/image` (D2-off) and `743.0 KiB/image` (D2-on); firmware supports both pairs orthogonally. Board latency gates deferred to hardware bring-up. |
| B-D12 | B-only ceilings over routed VGU (`+3,000 LUT`, `+1,300 FF`, `+1 RAMB36`, `+2 DSP`), 100 MHz, `WNS/WHS >= 0`, `DRC = 0` | PASS: `+2,246 LUT`, `+852 FF`, `+0 RAMB36`, `+1 DSP`, `WNS = +0.124 ns`, `WHS = +0.065 ns`, `DRC = 0`, bitstream & XSA generated. |

---

## 3. Lint, Compile, and Self-Check Verification (on Final RTL `94e31ee`)

### 3.1 Lint and Compile
- **Verilator 5.032 (`--lint-only -Wall +define+SYNTHESIS`)**:
  - `npu_window_linebuf.sv` + `npu_window_gen.sv` (`--top-module npu_window_gen`): **PASS, 0 warnings, 0 errors**.
  - `npu_csr.sv` (`--top-module npu_csr`): **PASS, 0 warnings, 0 errors**.
  - Full `zedboard_npu_subsys` filelist: **0 errors, 0 warnings in WG/CSR/subsys files** (only pre-existing style notices in untouched legacy files).
- **QuestaSim 10.7c (`vlog -sv -timescale 1ns/1ps`)**:
  - Canonical ZedBoard filelist (`fpga/zedboard/rtl/*.sv`, `zedboard_npu_subsys_v.v`, `p4/assertions/npu_assertions.sv`): **PASS, 0 errors**.

### 3.2 WG Unit Handshake, Single-Bank, CSR, Reject, Abort, and `golden.py` Byte-Exactness
All self-check testbenches were kept outside the repository in `<scratch>` (not committed, leaving independent B3 verification clean).

1. **Single-bank handshake & SVA test (`ENABLE_PINGPONG=0` on `npu_top`, QuestaSim 10.7c + `npu_assertions.sv`)**:
   - `4x10x13` SAME, `Q=2`, `NT=2`, slow-path `Cin=13` scatter + straddling M tiles: **PASS** (`400/400` INT32 exact, `0` SVA failures).
2. **Subsystem WG smoke & `golden.py` check (`zedboard_npu_subsys`, Verilator ideal, Verilator `--stall`, and QuestaSim 4-state `--stall`)**:
   - CSR probe, `wg_cap == 0x01`, RO protection on `wg_cap`/`wg_sts`, byte-enable `WSTRB` handling, unmapped `0x260C` `SLVERR`: **PASS**.
   - **11/11 rejection priority checks**: `zero_h_and_misal` (`err=1, reason=1`), `narrow_w7_same` (`1,1`), `narrow_w9_valid` (`1,1`), `empty_h2_valid` (`1,1`), `row_cap_32x33` (`1,2`), `mk_mismatch_m` (`1,3`), `mk_mismatch_k` (`1,3`), `bad_n0_clear_rsn` (`1,0`), `misalign_a` (`2,0`), `overlap_suffix` (`4,0`), `oob_region` (`9,0`): **PASS**.
   - Mid-WG `SOFT_RESET` abort -> clean return to `IDLE(16)` with zero stuck DMA/state: **PASS**.
   - **15/15 WG jobs byte-exact against `p3/08_window_gen/golden.py`** across all 3 simulation runs (**206,379 committed `a_ram` 64-bit words per run**, identical across Verilator ideal, Verilator stall, and QuestaSim 4-state stall, plus exact VGU/raw C output spans):

| Job | Shape `(H,W,Cin,pad)` | Mode (`EXT_CTRL`) | Committed `a_ram` Words | HP0 `rd_a` (B) | HP0 `rd_b` (B) | HP0 `wr_c` (B) | Total Cyc (ideal / stall) | Golden Match |
|---|---|---|---:|---:|---:|---:|---:|---|
| `conv1_d2off` | `32x32x3` SAME | VGU+WG D2-off (`0xe0`) | 6,912 | 3,072 | 131,072 | 16,384 | 61,952 / 81,632 | EXACT |
| `conv2_d2off` | `32x32x16` SAME | VGU+WG D2-off (`0xe0`) | 36,864 | 16,384 | 393,216 | 16,384 | 132,864 / 189,841 | EXACT |
| `conv3_d2off` | `16x16x16` SAME | VGU+WG D2-off (`0xe0`) | 18,432 | 4,096 | 196,608 | 8,192 | 65,824 / 93,608 | EXACT |
| `conv4_d2off` | `16x16x32` SAME | VGU+WG D2-off (`0xe0`) | 36,864 | 8,192 | 327,680 | 8,192 | 108,672 / 154,925 | EXACT |
| `conv1_d2on` | `32x32x3` SAME | VGU+WG D2-on (`0xec`) | 6,912 | 3,072 | 55,296 | 16,384 | 46,592 / 53,273 | EXACT |
| `conv2_d2on` | `32x32x16` SAME | VGU+WG D2-on (`0xec`) | 36,864 | 16,384 | 294,912 | 16,384 | 119,776 / 134,259 | EXACT |
| `conv3_d2on` | `16x16x16` SAME | VGU+WG D2-on (`0xec`) | 18,432 | 4,096 | 147,456 | 8,192 | 59,376 / 66,622 | EXACT |
| `conv4_d2on` | `16x16x32` SAME | VGU+WG D2-on (`0xec`) | 36,864 | 8,192 | 294,912 | 8,192 | 97,776 / 112,850 | EXACT |
| `mnist_valid_raw` | `28x28x1` VALID | RAW+WG D2-on (`0x8c`) | 765 | 896 | 6,120 | 21,760 | 15,768 / 18,704 | EXACT |
| `cin9_strad_same` | `4x13x9` SAME | RAW+WG D2-on (`0x8c`) | 1,134 | 480 | 9,072 | 3,584 | 5,867 / 6,472 | EXACT |
| `cin13_valid` | `6x11x13` VALID | RAW+WG D2-on (`0x8c`) | 1,170 | 904 | 9,360 | 2,560 | 5,608 / 6,313 | EXACT |
| `cin31_same_d2off` | `4x16x31` SAME | RAW+WG D2-off (`0x80`) | 2,232 | 1,984 | 20,480 | 2,048 | 8,372 / 11,513 | EXACT |
| `cin128_1x8_same` | `1x8x128` SAME | RAW+WG D2-on (`0x8c`) | 1,152 | 1,024 | 9,216 | 256 | 2,854 / 3,374 | EXACT |
| `w128_3x128x8_val` | `3x128x8` VALID | RAW+WG D2-on (`0x8c`) | 1,152 | 3,072 | 9,216 | 4,096 | 6,196 / 6,922 | EXACT |
| `cin7_vk63_same` | `4x10x7` SAME | RAW+WG D2-on (`0x8c`) | 630 | 280 | 5,040 | 2,560 | 3,853 / 4,294 | EXACT |

**Measured HP0 A-read traffic savings on CIFAR-10 conv1..conv4 (B-D11):**
- **D2-off pair**: legacy Packed-A `1,048,576 B` -> WG compact A `31,744 B` = **`1,016,832 B` (`993.0 KiB/image`)** saved (criterion `>= 900 KiB/image` -> **PASS**).
- **D2-on pair**: legacy trimmed Packed-A `792,576 B` -> WG compact A `31,744 B` = **`760,832 B` (`743.0 KiB/image`)** saved (criterion `>= 743 KiB/image` -> **PASS**).

### 3.3 Existing Regressions with WG Disabled (Bypass Parity, `WG-C-01`)
| Suite | Command | Result |
|---|---|---|
| QuestaSim full subsystem + SVA + X-check | `vsim -c -do "do questa.do; quit -f"` in `fpga/zedboard/sim/questa` | **PASS**: `zedboard_subsys_tb` + Gate 3b VGU (66 accepted, 9 rejected) + TME + isolation; `SVA_TOTAL=180`, `SVA_FAILS=0`; `XCHECK PASS: 0 X/Z events over 702058 checked cycles`. |
| Verilator full regression (WSL) | `ZB_SIM_OUT=<build>/b2_final_reg_94e31ee python3 fpga/zedboard/sim/run_regression.py` | **PASS**: 20 P4 golden, 21 CSR, 9 directed, VAL1/VAL2 isolation, `zedboard_subsys_tb` + Gate 3b, 100-img MNIST MLP (99/100) & CNN (97/100) 0 mismatches, TME host test. |
| QuestaSim CIFAR-10 VGU qualification | `python p3/05_cifar10_vgu/qual/layer_cosim.py <ref> <out> --images 0-9 --raw-images 0-1 --sim questa --dma-options on` | **PASS**: 58/58 jobs, VGU layers 40/40, fc10 logits 10/10, argmax 10/10 (`73 s`). |
| Legacy MNIST trained verification | `python p3/04_trained_workloads/verify_trained.py --check` | **PASS**: `TRAINED PASS: MNIST 100 examples/model, three exact backends, normal/-O, zero skips`. |

### 3.4 Firmware Builds and Host Verification (`dc66f0d`, unchanged through `94e31ee`)
- **4 firmware builds compiled cleanly** (host gcc + ARM Cortex-A9 `arm-none-eabi-gcc` from Vivado/Vitis 2025.1):
  - `cifar10-host.exe`, `cifar10.elf` (with `p3/05_cifar10_vgu/raw_baseline/baseline.c` + `zedboard_npu_driver.c`)
  - `vgutest-host.exe`, `vgutest.elf`
- **`vgutest-host.exe`**: **PASS 82/82**.
- **`p3/05_cifar10_vgu/raw_baseline/test_dma_policy.py`**: **PASS** (100% backward compatible when WG is off).
- **CIFAR-10 host emulation (100 diagnostic + 1,000 board images, 771/1,000 accuracy, 0 mismatches vs `<ref>`)**:
  - `vgu dma_off wg_off` — **PASS** (control D2-off)
  - `vgu dma_off wg_on` — **PASS** (candidate D2-off, identical logits & predictions)
  - `vgu dma_on wg_off` — **PASS** (control D2-on)
  - `vgu dma_on wg_on` — **PASS** (candidate D2-on, identical logits & predictions)
  - `raw dma_on wg_on` — **PASS** (raw INT32 + WG path)
  - `ZB_HOST_NO_WG=1` + `vgu dma_on wg_on` — **PASS** (cleanly fails with exit code `16` = `ST_NO_WG`).

---

## 4. Vivado 2025.1 Full-SoC 100 MHz Implementation Results (`94e31ee`)

Build directory: `<build>/b2_wg_soc_100mhz_v5/hardware/` (out of git; bitstreams and XSA kept in git-ignored `fpga/zedboard/build/`).
Command: `vivado.bat -mode batch -nojournal -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <build>/b2_wg_soc_100mhz_v5`.
Status: **`PASS_BITSTREAM_AND_XSA_READY`** (bitstream `zedboard_soc_wrapper.bit` and `zedboard_soc_wrapper.xsa` generated cleanly without post-route phys_opt).

### 4.1 Routed Utilization vs VGU Baseline and B-D12 Ceilings

| Metric | Routed VGU Baseline | B2 Routed (`94e31ee`) | Delta vs VGU | B-D12 Ceiling | Margin / Status |
|---|---:|---:|---:|---:|---|
| Slice LUTs (total) | 19,936 | **22,182** | **+2,246** | <= +3,000 (<= 22,936) | **PASS (+754 LUT margin)** |
| - LUT as Logic | — | 21,153 | — | — | 39.76% of xc7z020 |
| - LUT as Distributed RAM | — | 960 | — | — | 768 `u_linebuf` + 86 `cmd_buf` + 96 TME + 10 HP0 IC |
| - LUT as Shift Register | — | 69 | — | — | — |
| Slice Registers (FF) | 15,415 | **16,267** | **+852** | <= +1,300 (<= 16,715) | **PASS (+448 FF margin)** |
| Register as Latch | 0 | **0** | 0 | 0 | **PASS** |
| RAMB36E1 | 3 | **3** | **+0** | <= +1 (<= 4) | **PASS (+1 BRAM margin)** |
| DSP48E1 | 13 | **14** | **+1** | <= +2 (<= 15) | **PASS (+1 DSP margin)** |
| WNS @ 100 MHz | +0.012 ns | **+0.124 ns** | +0.112 ns | >= 0.000 ns | **PASS (0 / 52,860 failing)** |
| WHS @ 100 MHz | >= 0 | **+0.065 ns** | — | >= 0.000 ns | **PASS (0 / 52,860 failing)** |
| WPWS @ 100 MHz | >= 0 | **+3.750 ns** | — | >= 0.000 ns | **PASS (0 / 17,320 failing)** |
| DRC Errors | 0 | **0** | 0 | 0 | **PASS** |

### 4.2 Hierarchical Utilization Breakdown (WG Modules)

| Instance | Module | Total LUTs | Logic LUTs | LUTRAMs | FFs | RAMB36 | DSP |
|---|---|---:|---:|---:|---:|---:|---:|
| `core/u_window_gen` | `npu_window_gen` (incl. `u_linebuf`) | 2,044 | 1,190 | 854 | 726 | 0 | 0 |
| - `(u_window_gen)` | `npu_window_gen` (logic + `cmd_buf`) | 1,044 | 958 | 86 | 726 | 0 | 0 |
| - `u_linebuf` | `npu_window_linebuf` | 1,000 | 232 | 768 | 0 | 0 | 0 |
| `core/csr` | `npu_csr` | 1,903 | 1,903 | 0 | 1,030 | 0 | 4 |
| `u_zed_ctrl` | `m_zed_ctrl_csr` | 3,669 | 3,669 | 0 | 2,619 | 0 | 0 |

### 4.3 Per-Bank RAM Inference Report
From Vivado 2025.1 synthesis mapping and routed `.dcp`:
- **Line buffer (`u_window_gen/u_linebuf`)**: Every bank `gen_bank[0]` through `gen_bank[7]` inferred identically as **8 byte lanes x (`64 x 8` simple-dual-port distributed RAM, `RAM64M x 3` per lane)** = **`24 RAM64M` = `96 LUTRAM` per bank**, totaling **`768 LUTRAM`**, **`0 RAMB36`**, **`0 FFs`**.
- **Slow-scatter command buffer (`u_window_gen/cmd_buf`)**: Inferred as `64 x 64` distributed RAM (`RAM64M x 21` + `RAM64X1D x 1` = **`86 LUTRAM`**, **`0 RAMB36`**).
- **Block RAMs (`3 RAMB36` total, unchanged from VGU baseline)**: `a_ram` (1 `RAMB36`), `b_ram` (1 `RAMB36`), `c_ram` (1 `RAMB36`).

### 4.4 Critical Paths and Bypass Timing (`B-D10`)
- **Whole-SoC worst setup path**: `u_tensor_mover/r_a1_q_reg[2]/C -> u_tensor_mover/r_win_ok_q_reg/D`, slack **`+0.124 ns`** (pre-existing TME path).
- **Baseline critical bypass path (`csr/a_o -> csr/phase_q`, `+0.012 ns` in VGU baseline)**: `csr/a_o_reg[3]/C -> csr/phase_q_reg[2]/D`, slack **`+0.757 ns`** (protected by `B-D10` WG-only validation stages and moving `c_last_off` into `VAL1`).
- **CSR `VAL2` bypass path (`csr/*_v2_q -> csr/phase_q`)**: `csr/a_sum_v2_q_reg[2]/C -> csr/phase_q_reg[2]/D`, slack **`+0.685 ns`**.
- **Worst internal `u_window_gen` path**: `u_window_gen/kw_q_reg[1]/C -> u_window_gen/s1_bank_bytes_q_reg[6][5]/D`, slack **`+0.459 ns`**.

---

## 5. NOT_RUN Items
- **Hardware / board / JTAG execution**: Out of scope for B2 (deferred to final board bring-up per Gate B). Board latency/P95/conv-prep measurements (`B-D11`) are NOT_RUN.
- **Independent B3 verification suite (`VERIFICATION.md`)**: Owned by the separate B3 worker from `SPEC.md` only; intentionally not authored in B2.

---

## 6. OPEN Items
1. **Internal shared line-buffer write port for `Cin < 8` (informational, no `SPEC.md` deviation)**: `npu_window_linebuf` uses a single registered 64-bit write port with 3-bit bank select instead of 8 parallel write ports (saving `~4,032 LUT` to stay well inside B-D12). Fast streaming (`1 beat/cycle`) covers all `Cin % 8 == 0` (`conv2`/`conv3`/`conv4`), while all `Cin % 8 != 0` (including `Cin < 8` such as CIFAR `conv1` with `Cin = 3`) use the `64x64` `cmd_buf` + 1-bank-per-cycle scatter. Observable `SPEC.md` behavior is 100% compliant; relative to the `ARCHITECTURE.md` fast-path formula for `Cin <= 8`, CIFAR `conv1` adds `+1,628` PL cycles (`+16.3 us` at 100 MHz, ~0.11% of a CIFAR-10 image).
2. **Registered `u_zed_ctrl` request stage (`ctrl_req_q`, informational, no `SPEC.md` deviation)**: `zedboard_npu_subsys.sv` registers `ctrl_req_q` (1 wait-state cycle on AXI4-Lite accesses to `0x2000`, `0x2400..0x257C`, `0x2600..0x2608`) to close 100 MHz timing on the VGU coefficient register-enable cone. Fully AXI4-Lite compliant with zero register/ABI change.
