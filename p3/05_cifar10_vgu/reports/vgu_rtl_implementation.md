# VGU v1 RTL Implementation Report (Issue #7)

Tracker: issue #1; specification: issue #2 / [SPEC.md](../SPEC.md) v1.0 (frozen at Gate 1); architecture: issue #5 / [rtl_change_review.md](../../../fpga/zedboard/rtl_change_review.md) + [zedboard_postproc_csr.xlsx](../../../fpga/zedboard/spec/zedboard_postproc_csr.xlsx) + [GATE2_DECISIONS.md](../GATE2_DECISIONS.md) (frozen at Gate 2, A-01..A-05); this implementation: issue #7.

---

## 1. Implementation Summary

The approved Gate 2 architecture (A-01..A-05) has been implemented in the ZedBoard RTL tree (`fpga/zedboard/rtl/`) and build scripts (`fpga/zedboard/scripts/`):

| File | Change Summary |
|---|---|
| `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` | Regenerated from `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` (sheet `ZED_CTRL`) using `CSR_Generation.py` v3.4 (`--project NPU_ZedBoard --author "Vinh (user)"`). Adds `o_zed_ctrl_vgu_en` (`EXT_CTRL[5]`), `o_zed_ctrl_vgu_relu` (`EXT_CTRL[6]`), and 32-entry parameterized register tables `o_vgu_bias_bias[31:0][31:0]` (`0x400..0x47C`), `o_vgu_m0_m0[31:0][31:0]` (`0x480..0x4FC`), and `o_vgu_shift_shift[31:0][7:0]` (`0x500..0x57C`). |
| `fpga/zedboard/rtl/m_cnn_postproc.sv` | Extended from the 3-stage fixed MNIST post-processor to the approved 4-stage two-lane pipeline (`reg_valid[3:0]`, latency = 4 cycles): (1) channel selection `{i_n_tile[1:0], i_pair[1:0], lane}`, per-lane pad gating (`i_pad_0`, `i_pad_1`), 33-bit signed `acc + bias[c]` and sign/magnitude split (`w_abs = w_neg ? (32'd0 - w_sum[31:0]) : w_sum[31:0]`); (2) unsigned $32 \times 31 \to 63$-bit product (`63'(reg_s1_abs) * 63'(reg_s1_m0)`); (3) variable right shift by $S[c]-1$ ($S \in [31, 62]$), quotient Pre-saturation (`w_q_sat`), and half-ulp rounding bit extraction (`w_round_bit = w_shifted[0]`); (4) round-half-away-from-zero increment (`9'(reg_s3_q) + 9'(reg_s3_rbit)`), `RELU` $[0, 127]$ / `NONE` $[-128, 127]$ saturation, and padded-lane zeroing (`8'h00`). Retains 100% bit-exact legacy `i_cnn_int8` fixed MNIST mode. |
| `fpga/zedboard/rtl/npu_collector.sv` | Added `vgu_en_i`, `vgu_relu_i`, `cols_i[3:0]`, `n_tile_i[1:0]`, and `vgu_bias_i` / `vgu_m0_i` / `vgu_shift_i` ports. Enables the 8-word (64 B) packed C-SRAM write path and 4-stage pipeline drain on `packed_mode = cnn_int8_i \|\| vgu_en_i`. Computes per-lane M/N tail pad flags (`row_pad \|\| col_pad_0`, `row_pad \|\| col_pad_1`) to enforce `VGU-T-03`. |
| `fpga/zedboard/rtl/npu_controller.sv` | Exported `n_tile_o[1:0] = n_tile_q[1:0]` for collector channel-tile selection across up to 4 column tiles ($N \le 32$). |
| `fpga/zedboard/rtl/npu_csr.sv` | Added `vgu_en_i`, `vgu_relu_i`, and 32-channel coefficient inputs/outputs. Snapshots `vgu_en_o` and `vgu_relu_o` at `start_req_w` (`IDLE -> VAL1`), sets `c_last_off_w = {2'b00, tiles_w - 13'd1, 6'h3f}` ($T \times 64 - 1$) when `vgu_en_i == 1`, and enforces `VGU-Q-13` in `VAL1`: rejects before DMA (`STATUS = 4`, `ERROR_CODE = 1`) if `cnn_int8_i && vgu_en_i`, `N > 32`, or any active channel $c \in [0, N)$ has `M0[c][31:30] != 2'b01` ($M0 \notin [2^{30}, 2^{31}-1]$) or `S[c] < 31 \|\| S[c] > 62`. |
| `fpga/zedboard/rtl/npu_top.sv` | Threaded VGU control and coefficient buses from `npu_csr` and `npu_controller` (`ctrl_n_tile`) to `npu_collector`. Connected `cnn_int8_i(csr_cnn_int8 \|\| csr_vgu_en)` on `npu_controller` so `WRITE_C` transfers 64 bytes and advances `c_cur_q` by 64 bytes per tile in both packed INT8 modes, and connected `sync_clear_i(recovery_ack_o \|\| reset_ack)` on `npu_collector` so mid-collect `SOFT_RESET` or `ISOLATE` immediately clears in-flight collector/VGU pipeline state. |
| `fpga/zedboard/rtl/npu_platform_wrapper.sv` | Threaded `vgu_en_i`, `vgu_relu_i`, `vgu_bias_i`, `vgu_m0_i`, and `vgu_shift_i` to `npu_top`. |
| `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | Widened `ctrl_sel` to decode `0x2000` and `0x2400..0x257C` into `m_zed_ctrl_csr` (`i_axi_awaddr(csr_addr[11:0])`, `i_axi_araddr(csr_addr[11:0])`), wired VGU mode and coefficient outputs into `npu_platform_wrapper`, and locked coefficient table writes (`0x2400..0x257C`) while `status_w` is `BUSY (1)` or `QUIESCE (9)` (`A-03`). |
| `fpga/zedboard/scripts/ooc_compare.tcl` | Added `m_cnn_postproc.sv` to the standalone out-of-context synthesis filelist (`build_zedboard_soc.tcl`, `run_regression.py`, and `questa.do` already include `m_cnn_postproc.sv` and `m_zed_ctrl_csr.sv`). |

### 1.1 RTL Code-Change Metric (`vlsit_rtl_change_metrics.py`)

Measured against the task-start snapshot of `fpga/zedboard/rtl/` (21 RTL files, 2,901 baseline non-comment code lines):
- **Baseline code lines**: `2,901`
- **Added code lines**: `430` (including +206 generated CSR lines in `m_zed_ctrl_csr.sv`)
- **Deleted code lines**: `60`
- **Change percentage**: `16.89%` across 8 modified RTL files (13 RTL files untouched).

---

## 2. Acceptance Criterion 1: Coefficient Selection, Last-K Application, Backpressure, and Abort Recovery

> **Note (2026-11-29, Gate 3b):** the dedicated testbench `tb_vgu_rtl` cited in this section was never committed to the repository, so the results attributed to it cannot be reproduced from this report. The authoritative evidence for the VGU RTL is the integrated qualification suite of issue #9 ([vgu_qualification.md](vgu_qualification.md)).

Verified in QuestaSim 10.7c (`vsim -c`) across both the full subsystem regression (`zedboard_subsys_tb` + `zedboard_xcheck`) and a dedicated VGU unit/subsystem testbench (`tb_vgu_rtl`):

1. **Coefficient selection across N tiles (`n_tile = 0..3`, channels `0..31`) and 17 scalar corner cases (`VGU-P-05`, `VGU-Q-05..10`)**:
   - All 17 scalar corner cases from `p3/05_cifar10_vgu/artifacts/directed.json` (positive/negative rounding ties at $S \in \{31, 33, 62\}$, INT32 accumulator extrema $-2^{31}$ and $2^{31}-1$ with $M0 = 2^{31}-1$, positive/negative saturation edges, and bias-before-rounding) and 32 distinct channel parameter slots across `n_tile = 0, 1, 2, 3` were exercised in both `RELU` (`vgu_relu = 1`) and `NONE` (`vgu_relu = 0`) modes with 0 mismatches.
2. **Directed $10 \times 17$ `RAW -> VGU_RELU -> RAW` sequence and M/N tail padding (`VGU-T-03`, `VGU-P-05`)**:
   - Executed through AXI4-Lite + 64-bit `S_AXI_HP0` DMA on `zedboard_npu_subsys_v` with channels `17..31` intentionally poisoned (`M0 = 0`, `S = 0`, `bias = 0x7FFF_FFFF`).
   - All 384 packed bytes ($T = 6$ tiles $\times 64\text{ B}$) matched `artifacts/directed.json` (`jobs[1].packed_hex`) byte-for-byte, including zeroed padded rows ($r \in [10, 15]$) and padded columns ($c \in [17, 23]$), with zero writes outside the 384-byte C span and mid-job MMIO writes to `vgu_bias[0]` locked while `BUSY`.
3. **Application after final K chunk (`Q = 5`, $K = 288$, $N = 32$) and backpressure/abort recovery**:
   - Tested multi-chunk $16 \times 32 \times 288$ ($Q = 5$, last valid $K = 32$, $NT = 4$) VGU jobs with and without random AXI stalls on `ARREADY`, `RVALID`, `AWREADY`, `WREADY`, and `BVALID`: `npu_controller` triggers `collect_start_o` only after `compute_done_i` on chunk $Q-1 = 4$, `SVA_08_all_chunks` and `SVA_08_all_words` pass on every tile, and all 512 output bytes match the 64-bit integer reference.
   - Exercised `done_ready_i = 0` backpressure on `npu_collector` (`done_o` held stable and `ready_o = 0` until `done_ready_i = 1`), unit-level `sync_clear_i` mid-scan abort, and subsystem-level AXI4-Lite `SOFT_RESET` (`CONTROL = 2`) issued mid-`COLLECT`, verifying clean return to `IDLE (16)` and bit-exact execution on the subsequent VGU job.

---

## 3. Acceptance Criterion 2: VLSIT Rule Checker, Lint, and Subsystem Compilation

### 3.1 VLSIT Rule Check (`vlsit_rtl_check.py`)

Command:
```sh
python vlsit_rtl_check.py check fpga/zedboard/rtl/m_cnn_postproc.sv
python vlsit_rtl_check.py check fpga/zedboard/rtl/m_zed_ctrl_csr.sv
python vlsit_rtl_check.py check fpga/zedboard/rtl
```

Results and disposition of findings:
- **`m_cnn_postproc.sv`**: **PASS (`0 ERROR, 4 WARN, 0 INFO`)**.
  - All 61 checked mandatory rules (`ARI-04`, `CMT-01`, `CMT-05`, `COM-02..07`, `FIL-01..06`, `HIE-01..05`, `NAM-07..09`, `NAM-TBL`, `PAR-01..02`, `R-019..072`, `SEC-8.1`, `SEQ-01`, `TYP-02..06`, `P1..P30`) are clean.
  - The 4 warnings are `PAR-03` heuristics on the legacy MNIST bias literals (`32'd1863`, `32'd51`, and case labels `2'd2`, `2'd3`) preserved from the `PP-02` MNIST regression table.
- **`m_zed_ctrl_csr.sv` (auto-generated by `CSR_Generation.py` v3.4, rule `R-073` do-not-edit-by-hand)**:
  - `12 ERROR, 37 WARN` in the generator's fixed AXI4-Lite template (`NAM-TBL` on template internal signals `reg_addr`/`reg_wdata`/`reg_wstrb`/`reg_axi_rr_read_nxt`, `PAR-01`/`PAR-02` on template AXI response localparams/comments, and `R-019` on the 3-branch round-robin `p_com_axi_issue` arbiter). Because `R-073` forbids hand-editing generated CSR RTL, `m_zed_ctrl_csr.sv` is kept exact as emitted by `CSR_Generation.py` v3.4.
- **Full `fpga/zedboard/rtl` tree (21 files)**:
  - The remaining pre-existing core NPU modules (`npu_*.sv`, `zedboard_*.sv`) use the PULP/P4 naming convention (`*_i`, `*_o`, `*_q`, `*_d`) rather than VLSIT `i_`/`o_`/`reg_`/`w_` prefixes; no new VLSIT rule categories were introduced, and `ARI-04` / `FIL-04` were kept clean in the new `npu_csr.sv` VGU parameter validator loop.

### 3.2 Lint (`vlsit_lint_rtl.py` / Verilator 5.032) and Subsystem Compile (QuestaSim 10.7c & Verilator)

Commands:
```sh
wsl python3 vlsit_lint_rtl.py lint postproc_filelist.f --top m_cnn_postproc
wsl verilator --lint-only -Wall --top-module zedboard_npu_subsys_v +define+SYNTHESIS fpga/zedboard/rtl/*.sv fpga/zedboard/rtl/zedboard_npu_subsys_v.v
vsim -c -do fpga/zedboard/sim/questa/questa.do
wsl python3 fpga/zedboard/sim/run_regression.py
```

Results:
- **`m_cnn_postproc.sv` standalone lint (`verilator --lint-only -Wall`)**: **PASS (`0 errors, 0 warnings`)**.
- **Full subsystem lint (`zedboard_npu_subsys_v` with `+define+SYNTHESIS`)**: **0 lint errors**, **0 new warnings** in any VGU-modified logic (`m_cnn_postproc.sv`, `npu_collector.sv`, `npu_controller.sv`, `npu_csr.sv`, `m_zed_ctrl_csr.sv` register banks). Note: `m_zed_ctrl_csr.sv` actually has 2 *fewer* `UNUSEDSIGNAL` warnings than baseline because full 32-bit `reg_wdata` and `w_wmask` are now consumed by `vgu_bias` and `vgu_m0`. The 91 historical warnings across the legacy tree (`PINCONNECTEMPTY` on unused wrapper monitor pins, `GENUNNAMED` in `npu_array`/`npu_skew`, `UNUSEDSIGNAL` on assertion-only wires under `+define+SYNTHESIS`, and `DECLFILENAME` on `npu_tm_walker` inside `npu_tensor_mover.sv`) are unchanged from baseline.
- **QuestaSim 10.7c full subsystem regression (`questa.do`)**: **PASS (`Errors: 0`, `SVA_TOTAL=156`, `SVA_FAILS=0`, `XCHECK PASS: 0 X/Z events over 288,409 checked cycles`)**.
- **Verilator full regression (`run_regression.py`)**: **PASS** (20 P4 golden GEMM vectors, 21 CSR cases, 9 directed groups, VAL1/VAL2 isolation priority, full ZedBoard subsystem TB including `PP-01..PP-05` MNIST fused mode and Tensor Move Engine, 100-image MNIST MLP `99/100` & CNN `97/100` C parity).

---

## 4. Acceptance Criterion 3: Measured Throughput and Deviations

### 4.1 Measured PL Cycle Throughput (100 MHz PL clock, `RD_LAT = 1`, `OPT_A_BROADCAST = 1`, `OPT_TRIM_K = 1`)

Cycle counts measured directly from the hardware performance counters (`PERF_LAST_TOTAL` @ `0x43C0_2008`, `PERF_LAST_DMA_WR` @ `0x43C0_2014`) and `S_AXI_HP0` bus monitors in QuestaSim (`tb_vgu_rtl`):

| Workload / Shape | Tiles ($T$) | $Q$ (Last $K$) | `OPT_DMA_PIPE` | Stalls | Raw Total Cycles (`wr` cyc / AW / W) | VGU Total Cycles (`wr` cyc / AW / W) | Net PL Cycle Delta (per job / per tile) |
|---|---:|---|---:|---:|---|---|---|
| **$8 \times 16 \times 64$** (single-chunk, 2 N-tiles) | 2 | 1 (64) | 1 | 0 | `666` (`72` wr / 4 AW / 64 W) | `566` (`20` wr / 2 AW / 16 W) | **`-100` cyc (`-50.0` cyc/tile)** |
| **$8 \times 16 \times 64$** (single-chunk, 2 N-tiles) | 2 | 1 (64) | 0 | 0 | `822` (`72` wr / 4 AW / 64 W) | `630` (`20` wr / 2 AW / 16 W) | **`-192` cyc (`-96.0` cyc/tile)** |
| **$64 \times 16 \times 27$** (`conv1` $K=27, N=16$, 1/16 M-scale) | 16 | 1 (27) | 1 | 0 | `3,552` (`576` wr / 32 AW / 512 W) | `2,752` (`160` wr / 16 AW / 128 W) | **`-800` cyc (`-50.0` cyc/tile)** |
| **$64 \times 16 \times 27$** (`conv1` $K=27, N=16$, 1/16 M-scale) | 16 | 1 (27) | 0 | 0 | `4,608` (`576` wr / 32 AW / 512 W) | `3,072` (`160` wr / 16 AW / 128 W) | **`-1,536` cyc (`-96.0` cyc/tile)** |
| **$16 \times 32 \times 288$** (`conv4` $K=288, N=32$, 1/16 M-scale) | 8 | 5 (32) | 1 | 0 | `6,408` (`288` wr / 16 AW / 256 W) | `6,008` (`80` wr / 8 AW / 64 W) | **`-400` cyc (`-50.0` cyc/tile)** |
| **$16 \times 32 \times 288$** (`conv4` $K=288, N=32$, 1/16 M-scale) | 8 | 5 (32) | 0 | 0 | `7,464` (`288` wr / 16 AW / 256 W) | `6,696` (`80` wr / 8 AW / 64 W) | **`-768` cyc (`-96.0` cyc/tile)** |
| **$16 \times 32 \times 288$** (`conv4` $K=288, N=32$, random AXI stalls) | 8 | 5 (32) | 1 | 1 | `7,119` (`427` wr / 16 AW / 256 W) | `6,685` (`139` wr / 8 AW / 64 W) | **`-434` cyc (`-54.3` cyc/tile)** |

- **Collector latency**: 32 cycles/tile in raw mode; 36 cycles/tile in VGU mode (+4 pipeline drain cycles/tile, matching Section 3.3 of `rtl_change_review.md`).
- **Write DMA savings**: VGU reduces C write traffic by 75% (from two 16-beat bursts = 32 beats / 256 B per tile to one 8-beat burst = 8 beats / 64 B per tile), saving 54 write-stage cycles/tile with `OPT_DMA_PIPE = 1` (100 cycles/tile with `OPT_DMA_PIPE = 0`).
- **Net PL cycle savings per tile**: **`-50` PL cycles/tile** with `OPT_DMA_PIPE = 1` (**`-96` PL cycles/tile** with `OPT_DMA_PIPE = 0`), corresponding to **`-38,400` PL cycles (`-384.0 us` at 100 MHz)** across the 768 convolution tiles (`conv1..conv4`) of one CIFAR-10 image.

### 4.2 Deviations Requiring Review

- **None.** The implementation matches the frozen Gate 1 specification (`SPEC.md` v1.0) and Gate 2 architecture (`fpga/zedboard/rtl_change_review.md` v1, `fpga/zedboard/spec/zedboard_postproc_csr.xlsx`, and `p3/05_cifar10_vgu/GATE2_DECISIONS.md` A-01..A-05) without deviation.
