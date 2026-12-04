# Phase E Integration Plan (`Nguyenthanhfvinh/up-e-int`)

**Status:** Phase E closed on the lead decision of 2026-12-04; summary in `E_SUMMARY.md`. Gate 4 of C is approved and C3 is merged (Section 6.3). Regression results are in `REGRESSION.md` (steps 2-7); Verilator reruns were skipped by lead decision because the RTL equals `4da1d20`. The C2 route of `4da1d20` is accepted as implementation evidence; the final route, endpoint queries and BIT/XSA/`ps7_init` digests are deferred to immediately before board bring-up (`VIVADO_FINAL.md`).
**Board Policy:** **Board bring-up is last; no board is connected or available, and no bitstream load or JTAG access is authorized.** All physical board measurements remain **NOT_RUN** pending explicit per-load lead authorization. No new simulation, synthesis, or board results are claimed or invented in this document.

---

## 1. Branch Inventory, Ancestry, Merge Record, and Invariant Proofs

### 1.1 Integrated Branches (Merged into `Nguyenthanhfvinh/up-e-int`)

Branch `Nguyenthanhfvinh/up-e-int` was created from `Nguyenthanhfvinh/up-b3-p2` (`53e91de`, Gate 4 approved for Phase B window generator). All six source branches share merge-base `610ea9d` (`Merge window generator independent verification part 1 (B3)`).

| Order | Branch | Tip SHA | Full SHA | Relationship / Ancestry | Files Changed vs `610ea9d` | Merge Commit on `up-e-int` |
|---:|---|---|---|---|---:|---|
| Base | `Nguyenthanhfvinh/up-b3-p2` | `53e91de` | `53e91deadffd44bef7869e45433a40fc8613c575` | Base branch (B3 Part 2 R5 + Gate 4 decisions) | 29 | — |
| 1 | `Nguyenthanhfvinh/up-c2-rtl` | `01c732b` | `01c732bd0a288074df22bc891269470013ab4cf7` | Ancestor of `up-c-sysqual`; carries C2 RTL pin `4da1d20` and firmware `b60ff17` | 27 | `07a7992` |
| 2 | `Nguyenthanhfvinh/up-b-sysqual` | `3696f36` | `3696f36d9c530191edf14c93e0d5da1d3cdf1c77` | Ancestor of `up-c-sysqual`; Phase B system qualification | 7 | `579f489` |
| 3 | `Nguyenthanhfvinh/up-c-sysqual` | `617c5c9` | `617c5c9b60c47790a25678e4eb747e6c378975c7` | Descendant of `up-c2-rtl` and `up-b-sysqual`; Phase C system qualification | 44 | `0dbc8e0` |
| 4 | `Nguyenthanhfvinh/up-a2-prep` | `3e673f7` | `3e673f7f40e2bdd51d185ae28448c391e5db544b` | Ancestor of `up-p304-scrub`; 44-file unsealed path scrub (`60db7dd`) + A2 WG bring-up prep | 47 | `0f02fdd` |
| 5 | `Nguyenthanhfvinh/up-p304-scrub` | `aed5257` | `aed5257ac6da83952183930b6ca0d4442a432923` | Descendant of `up-a2-prep`; portable path scrub and reseal of `p3/04_trained_workloads/` | 54 | `aed2561` |
| 6 | `Nguyenthanhfvinh/up-c3-p2-fix2` | `2ba0d4d` | `2ba0d4df645e2df23dd8014ddff9208fd19369af` | C3 DV fix tip, Gate 4 of C approved (evidence `1387b49`, RTL `4da1d20`); after Gate 4 | 51 vs `up-e-int` | `49f28e6` |
| 7 | `Nguyenthanhfvinh/up-c3-audit3` | `ef894cb` | `ef894cb07b302a824ab44b526c82336221da3ba7` | C3 audit reports; not an ancestor of `2ba0d4d` | 4 vs `up-e-int` | `1f25363` |

**C3 branches:** held until Gate 4 of C, then merged as rows 6 and 7 on 2026-12-04 (Section 6.3). The other `up-c3-*` branches are ancestors of those two tips.

### 1.2 Pre-Merge Conflict Analysis (`git merge-tree`)

Pairwise `git merge-tree --write-tree --name-only --messages` checks across all target branches against `up-b3-p2` and across branch families (`up-c-sysqual` vs `up-p304-scrub`) exited `0` with **zero conflicts**. File-set intersection across the three independent branch families (`up-b3-p2`, `up-c2-rtl`/`up-b-sysqual`/`up-c-sysqual`, `up-a2-prep`/`up-p304-scrub`) was **empty (0 overlapping files)**. Every merge executed cleanly with `--no-ff --no-commit`, was inspected before commit, and required zero manual conflict edits.

### 1.3 Post-Merge Invariant Proofs (at `aed2561`)

1. **NPU RTL equals C2 pin `4da1d20`:**
   - `git diff --name-status 4da1d20 aed2561 -- fpga/zedboard/rtl/ rtl/ fpga/zedboard/ip/` returned **empty (0 differing RTL files)**.
   - Across the entire repository, `git diff --name-only 4da1d20 aed2561 -- '*.sv' '*.v'` lists only 8 non-RTL verification/testbench files (`p3/08_window_gen/dv/{adapter/wg_dut_adapter,formal/hp0_ready_formal,stub/wg_dut_stub,tb/wg_props,tb/wg_tb_top}.sv`, `p3/08_window_gen/sysqual/wg_sysqual_tb.sv`, and `p3/09_pool_pack/sysqual/{pk_sysqual_tb,pk_sysqual_xcheck}.sv`).
2. **B3 DV files equal `53e91de`:**
   - `git diff --stat 53e91de aed2561 -- p3/08_window_gen/dv p3/08_window_gen/GATE4_DECISIONS.md p3/08_window_gen/reports/B3*` returned **empty (0 differing files)**.
   - The only changes under `p3/08_window_gen/` relative to `53e91de` are the added `p3/08_window_gen/sysqual/*` and `p3/08_window_gen/reports/B_SYSQUAL.md` (from `up-b-sysqual`) and the 2-line unsealed path scrub in `p3/08_window_gen/reports/B2_RESULTS.md` (from `up-a2-prep` commit `60db7dd`).
3. **Sealed files under `p3/` unchanged other than the `p3/04` scrub:**

| Manifest / Checksum File | Verified at `53e91de` | Verified at `aed2561` | Newly Broken by Merge | Notes |
|---|---:|---:|---:|---|
| `p3/01_golden_model_vectors/SHA256SUMS.txt` | 191/191 OK | 191/191 OK | 0 | Untouched |
| `p3/01_golden_model_vectors/vectors/SHA256SUMS.txt` | 162/162 OK | 162/162 OK | 0 | Untouched |
| `p3/02_quantized_mlp_cnn/artifacts/SHA256SUMS.txt` | 56/56 OK | 56/56 OK | 0 | Untouched |
| `p3/02_quantized_mlp_cnn/SHA256SUMS.txt` | 100 OK / 8 fail | 100 OK / 8 fail | 0 | Same 8 pre-existing mismatches; note `60db7dd` (`up-a2-prep`) path-scrubbed 4 of those already-mismatched report files (`blocked_baseline/{P201_optimized_WinError4551.txt,P205_failed_regression.json,nested_P205_invocation.txt}`, `data_only_checks.json`) |
| `p3/03_systemc_tlm_vp/SHA256SUMS.txt` | 35 OK / 3 fail | 35 OK / 3 fail | 0 | Untouched; 3 pre-existing mismatches unchanged |
| `p3/04_trained_workloads/artifacts/SHA256SUMS.txt` | 7/7 OK | 7/7 OK | 0 | Untouched |
| `p3/04_trained_workloads/SHA256SUMS.txt` | 21/21 OK | 21/21 OK | 0 | Resealed by `aed5257` (`up-p304-scrub`) |
| `p3/08_window_gen/dv/ORACLE_MANIFEST.md` | 9/9 OK | 8/9 OK | 1 expected | All 8 frozen B3 spec/oracle/fixture files match; 9th entry (`fpga/zedboard/spec/zedboard_postproc_csr.xlsx`) now carries the C2 `PK_C1_PROPOSAL` sheet added by `up-c2-rtl` |

4. **CSR JSON, workbook, RTL, and header versions agree textually:**

| Layer / Domain | Sources Checked | Verified Values & Alignment |
|---|---|---|
| Core ABI 1.0 JSON | `p2/01_register_abi_interfaces/spec/npu_csr_abi.json`, `ip_package/npu_v1.0/sw/spec/npu_csr_abi.json` (byte-identical) | `name = NPU_V0`, `abi_version = 65536 (0x00010000)`, `ID = 0x4E505530 ("NPU0")`, `CAPABILITIES = 0x0000000F`, 25 registers at `0x00..0x60` |
| Core ABI 1.0 Headers & RTL | `p2/01_register_abi_interfaces/include/npu_csr.h`, `ip_package/npu_v1.0/sw/include/npu_csr.h` (byte-identical), `fpga/zedboard/sw/zedboard_npu_driver.h`, `fpga/zedboard/rtl/npu_csr.sv` | All agree on `ID = 0x4E505530`, `ABI_VERSION = 0x00010000`, `CAPABILITIES = 0x0000000F`, limits (`1024/256/4096/65536`), and all register offsets (`zedboard_npu_driver.h` defines offsets `0x00..0x48` plus `NPU_ID_EXPECTED`, `NPU_ABI_EXPECTED`, `ZB_EXT_ID_EXPECTED`) |
| ZED1 Extension CSR Workbook, Generated RTL, Subsystem Wrapper & Driver Header | `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` (sheet `PK_C1_PROPOSAL`), `fpga/zedboard/rtl/m_zed_ctrl_csr.sv`, `fpga/zedboard/rtl/zedboard_npu_subsys.sv`, `fpga/zedboard/sw/zedboard_npu_driver.h` | All agree on `EXT_ID = 0x5A454431 ("ZED1")`; `zed_ctrl` (`0x000`) bits `[8:0]` (`a_broadcast=0`, `perf_clear=1`, `trim_k=2`, `dma_pipe=3`, `cnn_int8=4`, `vgu_en=5`, `vgu_relu=6`, `wg_en=7`, `pk_en=8`); VGU tables `0x400/0x480/0x500` (32 entries each); WG `0x600/0x604/0x608` (`wg_cap = 0x00000001`, `wg_sts` `0..3`); PK `0x700/0x704/0x708` (`pk_cap = 0x00208001` = max_channels `32`, max_wout `128`, version `1`, `pk_sts` `0..5`) |

---

## 2. Phase E Regression Matrix (Planned — NOT_RUN on `up-e-int`)

Run **serially** (or at most `--workers 2` for Verilator leaf jobs when no other simulator or Vivado job is active), using a git-ignored build/temp root on `D:` (e.g., `obj/phase_e/` with `TEMP`/`TMP` directed there). Time estimates below are engineering estimates extrapolated from prior recorded runs on this host and are **not** measured Phase E runs.

| Domain | Runner / Entry Point | Simulator / Backend | Expected Scope & Counts | Est. Wall Time | Integration Notes |
|---|---|---|---|---:|---|
| **Legacy MNIST** | `python -B p3/04_trained_workloads/verify_trained.py --check` | Host Python | 100 examples/model (MLP 99/100, CNN 97/100), 3 backends, normal/`-O`, 0 skips | ~5 s | Verifies resealed `p3/04` records |
| **Legacy MNIST + Core P4 + Subsys** | `wsl ZB_SIM_OUT=<out>/zb_reg python3 fpga/zedboard/sim/run_regression.py` | WSL Verilator 5.032 + host `gcc` | 20 P4 golden + 21 CSR + 9 directed + VAL1/VAL2 iso + `zedboard_subsys_tb` + 100-img MNIST C parity (MLP 99/100, CNN 97/100) + TME host check | ~2–4 min | Exercises `pk_en=0`, `wg_en=0` regression on `4da1d20` |
| **Legacy Subsys 4-State + SVA + X-Check** | `vsim -c -do "do questa.do; quit -f"` in `fpga/zedboard/sim/questa` (`ZB_SIM_OUT=<out>/qs_subsys`) | QuestaSim 10.7c | `zedboard_subsys_tb` + Gate 3b VGU (66 accept / 9 reject) + TME + `SVA_TOTAL=191`, `SVA_FAILS=0`, `0 X/Z` over ~702k cyc | ~1–2 min | Confirms 4-state cleanliness on integrated RTL |
| **Legacy MNIST Chained RTL (`pk_en=0`)** | `python -B p3/09_pool_pack/sysqual/run_mnist_reg.py <out>/mnist --questa-subset 2` | Host `gcc` + Verilator 5.032 + QuestaSim 10.7c | Host raw/fused + 8-mode WG harness + 1,600 Verilator RTL jobs (100 imgs x 8 modes, nonzero `PK_GEOM`) + 16 QuestaSim jobs; MLP 99/100, CNN 97/100, 0 mismatches | ~2–3 min | Confirms `PK-L-03` invariance & exact B2 cycle parity |
| **D2 (`TRIM_K` + `DMA_PIPE`)** | `python -B p3/05_cifar10_vgu/qual/test_dma_policy.py` | Host Python + `gcc` | 4 driver capability profiles (absent, TRIM_K-only, DMA_PIPE-only, pair) in raw + VGU | ~10 s | Backward-compatibility policy check |
| **D2 Layer & Chain Cosim** | `p3/05_cifar10_vgu/qual/layer_cosim.py` (`--dma-options off` and `on`) + `chain_cosim.py` | Verilator 5.032 + QuestaSim 10.7c | Verilator 900 jobs/run (`off`/`on`) + 1,000-job chain (`on`); QuestaSim 100 VGU + 10 raw = 540 jobs (`on`) | ~12–18 min | Re-confirms `wg_en=0, pk_en=0` D2 cycle drops (`-22.90%` VGU / `-26.62%` raw) |
| **D2 GEMM Trace** | `python -B p3/07_gemm_trace/run_trace.py <ref> <out>/trace_nom` (+ `--stall`) | QuestaSim 10.7c | 27 jobs x 2 AXI models (nominal + stalled), 0 errors, exact burst/byte reconciliation | ~3–5 min | Verifies `vgu_layer_tb` + `gemm_trace` on `4da1d20` |
| **B3 (WG Independent DV)** | Phase E wrapper over `p3/08_window_gen/dv/run_dv.py` + `run_r5.py` + `formal/check_hp0.py` (see note) | Verilator 5.032 + QuestaSim 10.7c + Yosys/SymbiYosys | 48 matrix cells (7,536 jobs, PP=0/1 x BP=0/1 x 3 seeds x smoke/full) + 168 directed + 22 neg controls + 40 R4 supp + 3-offer `premature_b` + formal HP0 check | ~45–70 min | **Important:** `p3/08_window_gen/dv/run_subsystem.py:16,23` hard-checks `git diff --exit-code 94e31ee -- fpga/zedboard/rtl`. Do **not** edit frozen B3 files; run via a Phase E wrapper supplying the `4da1d20` filelist (including `npu_pool_pack.sv`) to `wg_dut_adapter.sv` |
| **C3 (PK Independent DV, post-Gate-4)** | `python -B p3/09_pool_pack/dv/adapter/run_qualification.py` + `tests/{test_run_dv,test_high_controls,test_qualification}.py` + `adapter/ready_controls.py` | Verilator 5.032 + QuestaSim 10.7c | 48 matrix cells (137 smoke / 168 full-shard jobs, PP=0/1 x BP=0/1 x 3 seeds) + 6 isolated `env_max_actions_65536` endpoints + 4 `env_min_2x8_n8_relu` fault replays + Questa peer suite (13+ tests) + READY controls | ~50–85 min | Pinned to `4da1d20`; C3 merged after Gate 4 (Section 6.3); evidence at `1387b49`, Gate 4 record at `2ba0d4d` |
| **SoC / CIFAR-10 System Evaluation** | `p3/09_pool_pack/sysqual/run_neg_controls.py --sim both` | Verilator 5.032 + QuestaSim 10.7c | 6 fail-closed runner negative controls (3 failure classes x 2 sims) | ~1–2 min | Must pass 6/6 before trusting sysqual logs |
| **SoC / CIFAR-10 Chained RTL (PK + WG + VGU)** | `p3/09_pool_pack/sysqual/run_cifar_chain.py` (shipping 100 imgs, aux 20 imgs, Questa all-6 ideal + shipping stalled + `--single-bank` ideal/stalled) | Verilator 5.032 + QuestaSim 10.7c | 1,000 shipping + 400 aux Verilator jobs; 110 dual-bank + 55 single-bank QuestaSim jobs (177 SVA, 0 X/Z) | ~12–20 min | Verifies byte-exact `pool1.out`, `pool2.out`, `conv1`/`conv3`, `logits`, `argmax` |
| **SoC / CIFAR-10 Raw+WG Chained RTL** | `p3/08_window_gen/sysqual/run_cifar_chain.py` (`--images 0-99` Verilator; `--sim questa --images 0-2`) | Verilator 5.032 + QuestaSim 10.7c | 4,000 Verilator jobs (4 matched cells x raw/VGU) + 120 Questa jobs | ~12–18 min | Only runner covering `raw + WG` 100-img chains on `4da1d20` |
| **SoC / CIFAR-10 Host Firmware & Perf Model** | `p3/09_pool_pack/sysqual/run_host_fw.py` + `run_perf_estimate.py --sim verilator` | Host `gcc` (`-DZEDBOARD_HOST_EMULATION`) + ARM `arm-none-eabi-gcc` + Verilator 5.032 | 9 cells x (1,000 board + 100 diag) host imgs (771/1,000), 82/0 host `vgutest`, ARM ELF builds, `ST_NO_PK` refusal, 17/17 `pk_fallback_host_test`, `baseline.c` fallback, 40 full-shape RTL jobs (`-18,432 B/img` exact, 0 slower layers) | ~2–3 min | Confirms host emulation & ARM ELF provenance; board timings remain NOT_RUN |

---

## 3. Uncovered Interactions Between WG, PK, VGU, Ping-Pong, TME, and CSR

Code-level inspection of the integrated RTL (`4da1d20`) against B3 (`p3/08_window_gen/dv/`), C3 (`up-c3-audit3:p3/09_pool_pack/dv/`), `B_SYSQUAL`, and `C_SYSQUAL` identifies **nine concrete cross-block interactions** that no current test covers:

1. **WG Slow-Scatter (`Cin % 8 != 0`) + PK (`pk_en=1`) + Ping-Pong Overlap (`Q >= 2`, `ENABLE_PINGPONG=1`) + 2-Slot PK Occupancy (`live_q == 2'b11`):**
   - *RTL mechanism:* When `wg_en=1` and `Cin % 8 != 0`, `npu_window_gen` buffers incoming row beats in `cmd_buf` (`fpga/zedboard/rtl/npu_window_gen.sv:106`) and scatters one bank per cycle (`ST_SLOW_LOAD`/`ST_SLOW_SCATTER`, `npu_window_gen.sv:61-62, 199-209`) while `ENABLE_PINGPONG=1` overlaps `READ_A(q+1)` (`wr_bank`) with background `COMPUTE(q)` (`rd_bank`) (`fpga/zedboard/rtl/npu_top.sv:112-114, 175-177`; `fpga/zedboard/rtl/npu_controller.sv:62-65, 124-131`). Simultaneously, straddling `Wout % 8 != 0` drives two live slots in `npu_pool_pack` (`fpga/zedboard/rtl/npu_pool_pack.sv:76, 136-137, 177`).
   - *Gap:* In `C_SYSQUAL`, all WG+PK jobs are CIFAR `conv2`/`conv4` (`Cin in {16, 32}`, fast path, non-straddling, 1-slot). In C3 (`pk_oracle.py:1140-1158`), the only slow-scatter WG+PK cases (`wg_valid_4x10_n8` `Cin=4 -> K=36`, `wg_mnist_26x26` `Cin=1 -> K=9`) both have `Q=1`, so `bg_launch` never fires! A shape such as `H=12, W=12, Cin=13, pad=0` (`Hout=10, Wout=10, M=100, K=117 -> Q=2, N=24, vgu_relu=0`) exercises slow-scatter + straddle + `Q=2` ping-pong + 2-slot PK + M-tail padding (`npu_pool_pack.sv:47`) + `NT=3` stride (`npu_pool_pack.sv:59`) in one job.

2. **WG `RRESP != 0` / WG-Phase Abort During Ping-Pong `bg_busy_q == 1` (`DRAIN`) With a Live Half-Pooled PK Row (`live_q != 0`), Followed by Non-Reset `IRQ_CLEAR` -> Successor WG+PK Job:**
   - *RTL mechanism:* During `ENABLE_PINGPONG=1`, an HP0 `RRESP != 0` error or abort on WG's `READ_A(q+1)` while `bg_busy_q == 1` moves `npu_controller` into `DRAIN` (`fpga/zedboard/rtl/npu_controller.sv:135-137`) until `compute_done_i` retires it via `job_error_o` (for `RRESP != 0`) or `reset_ack_o` (for abort) (`npu_controller.sv:91-93, 185`). On `job_error_o`, `reset_ack` is **not** asserted, so neither `u_window_gen.sync_clear_i` (`fpga/zedboard/rtl/npu_top.sv:152`) nor `u_pool_pack.sync_clear_i` (`fpga/zedboard/rtl/npu_top.sv:187`) pulses until the next `job_start_i` (`csr_start`). Both `u_window_gen` (`slot_valid_q`, `next_fetch_y_q`) and `u_pool_pack` (`live_q`, `pend_q`, `ow_q`, `oh_q`, `row_ram`) retain mid-job state across `ERROR -> IRQ_CLEAR -> IDLE`.
   - *Gap:* B3 tests WG `RRESP` without PK; C3 injects `BRESP` errors only (`pk_oracle.py` has 0 `rresp` fault cases) and never triggers a WG-side `RRESP` during `DRAIN` with a live PK half-row followed by `IRQ_CLEAR` (without soft reset) and a successor WG+PK job.

3. **Combined `wg_en=1` + `pk_en=1` + `vgu_en=1` + `a_broadcast=1` (`EXT_CTRL = 0x1e1` / `0x1ed`) With `NT > 1` (`N in {16, 24, 32}`):**
   - *RTL mechanism:* `npu_csr.sv:98, 165` computes `a_tiles_w = m_tiles_w` when `a_broadcast_i=1` while selecting `wg_a_last_off_q` when `wg_en_o=1`; `npu_controller.sv:168` rewinds `a_cur_q` across `n_tile_q = 0..NT-1`; `npu_window_gen` tracks `prev_mt_q` vs `mt_i` independently; and `npu_pool_pack.sv:120-124` rewinds `(ow_q, oh_q)` to `(org_ow_q, org_oh_q)` across `n_tile_i < NT-1`.
   - *Gap:* `a_broadcast=1` is zero in all CIFAR jobs (`B_SYSQUAL`, `C_SYSQUAL`) and has 0 occurrences in C3 (`pk_oracle.py`, `pk_tb_top.sv`). MNIST sets `a_broadcast=1` only with `pk_en=0` and `NT=1`.

4. **Tensor Move Engine (`u_tensor_mover`, `0x2100`) HP0 Contention During Combined WG + PK + Ping-Pong Jobs:**
   - *RTL mechanism:* `zedboard_npu_subsys.sv:154-175` grants HP0 to `u_tensor_mover` (`tm_owner_q <= 1`) whenever `tm_req && !rd_pend_w && !wr_pend_w`. In a WG+PK job, new idle-bus windows exist between multi-command WG row refills (`ST_CMD_WAIT -> ST_SLOW_SCATTER -> ST_CMD_ISSUE`), between WG `ST_GEN` and `READ_B`, and between consecutive 512 B DMA commands of a multi-command PK row emission (`npu_pool_pack.sv:145-156`, e.g., `Wout=128, N=32` = 4 commands/row). A concurrent TME job can take `tm_owner_q` mid-row and stall `arready_i`/`awready_i`/`wready_i` across the shared `dma_dest_q` mux (`npu_top.sv:69, 100-116, 221-225`).
   - *Gap:* B3 tests TME contention only with `pk_en=0`; C3 (`pk_oracle.py`, `pk_tb_top.sv`) and `C_SYSQUAL` never start TME (`0x2100`).

5. **Mid-Validation Isolation (`isolate_i`) and `SOFT_RESET` During Shared `VAL_WG1`/`VAL_WG2` on Combined WG + PK + VGU Jobs, Plus Simultaneous Multi-Block Faults and `STATUS == 9` VGU Coefficient Lock:**
   - *RTL mechanism:* `npu_csr.sv:294, 298-305, 353, 397-436` shares the 2-cycle `VAL_WG1 -> VAL_WG2` states whenever `wg_en_i || pk_en_i`. During `VAL_WG1`/`VAL_WG2`, `status_word == 1` (`npu_csr.sv:204`), `iso_seen_q` latches `isolate_i` (`npu_csr.sv:353`), and `VAL2` latches both `wg_sts_reason_o` and `pk_sts_reason_o` (`npu_csr.sv:429-432`). Meanwhile `zedboard_npu_subsys.sv:114` gates VGU coefficient writes (`0x2400..0x257C`) via `ctrl_busy_lock = ... && ((status_w == 32'd1) || (status_w == 32'd9))`.
   - *Gap:* No test lands `isolate_i` or `SOFT_RESET` specifically on `VAL_WG1`/`VAL_WG2` of a combined WG+PK+VGU job (valid or invalid), tests simultaneous invalid WG geometry + invalid PK geometry + invalid active VGU coefficient (`vgu_m0`/`vgu_shift`) + address overlap in one job, or writes VGU coefficients while `status_w == 9` (`QUIESCE`/`HOLD`, also noted in C3 audit).

6. **Ping-Pong Coincident Edge (`bg_pending_q`) Triggered by Local WG Line-Buffer `READ_A(q+1)` Hit on a WG + PK Job:**
   - *RTL mechanism:* In `npu_controller.sv:85-87, 106`, `bg_pending_q <= bg_event && fg_advance` defers background `COMPUTE(q)` retirement by 1 cycle when foreground finishes on the exact same clock. With `wg_en=1` and `Q >= 2`, all needed rows are already resident after `q=0`, so `READ_A(q+1)` completes purely from `u_linebuf` with zero HP0 reads and can tie `compute_done_i` while `u_pool_pack` holds a half-pooled row from the preceding tile.
   - *Gap:* C3's `pp_coincident_edge` uses Packed-A (`wg_en=0`) and throttles HP0 `R` beats; no test forces a zero-HP0 WG `READ_A(q+1)` completion to coincide with `compute_done_i` under `pk_en=1`.

7. **Abort / Isolation During the 2–3 Cycle `pipe_busy_w` Stall Between `COLLECT` Completion and `WRITE_C` Acceptance (`npu_pool_pack.sv:79, 92`, `npu_collector.sv:50`):**
   - *RTL mechanism:* `npu_collector.sv:50` asserts `done_o` on the same edge as the final `row_write` (`row_i == 7`), which simultaneously launches `s1_q -> s2_q -> s3_q` in `npu_pool_pack.sv:128-137`. When `npu_controller` offers `WRITE_C` (`stage_valid_i=1`) on the next cycle, `npu_pool_pack.sv:92` holds `stage_ready_o = 0` for 2–3 cycles until `!pipe_busy_w`.
   - *Gap:* No WG+PK+VGU test injects `SOFT_RESET` or `isolate_i` specifically during those `OFFER (kind=4, stage_ready_o=0, pipe_busy_w=1)` stall cycles to confirm clean `row_ram` / `pend_q` / `live_q` teardown and immediate successor parity.

8. **12-Bit Modular Span-Wrap Edge (`M=1024, N=32` -> `pk_c_last_q = 8191`, `npu_csr.sv:157, 412`) Combined With WG Compact-A Tight Adjacency:**
   - *RTL mechanism:* `npu_csr.sv:157` relies on 12-bit wrap `12'(1024 * 4) = 0`, then `{0, 1'b0} - 13'd1 = 13'd8191` (`8,192 B` span) while `wg_a_last_off_q` (`npu_csr.sv:143, 165`) computes the compact rounded WG source span.
   - *Gap:* No test combines `32x32xCin SAME` (`M=1024, N=32, wg_en=1, pk_en=1`) with `C_BASE` placed immediately after the compact WG A span (inside the legacy Packed-A span) or ending at `DMA_LAST = 0x10FF_FFFF` (where unpooled VGU C would fail aperture check).

9. **Asymmetric Idle-Phase Clear (`npu_csr.sv:361-363`) Across Back-to-Back Mixed Mode Transitions:**
   - *RTL mechanism:* Commit `4da1d20` clears `pk_en_o`, `pk_wout_o`, `pk_hout_q`, `pk_op_q`, `pk_row_words_o` whenever `phase_q == IDLE` (`npu_csr.sv:361-363`), whereas `wg_en_o`, `wg_*_o`, `vgu_en_o`, `vgu_relu_o`, and `cnn_int8_o` remain latched until the next `start_req_w` (`npu_csr.sv:366-386`).
   - *Gap:* No directed sequence exercises `WG+PK+VGU job (or fault) -> IDLE -> WG-off/PK-off VGU job -> WG-on/PK-off raw job -> legacy fixed MNIST job` in one continuous simulation confirming zero leakage of captured `wg_*`/`vgu_*`/`pk_*` outputs or `mon_wg_row_dma_o` (`npu_top.sv:98`) across transitions, and confirming `LAST_OVERLAP` (`zedboard_npu_subsys.sv:409`) only credits `comp_active_w && rd_pend_w` (excluding local WG `ST_GEN` overlap).

**Lead decision 2026-12-03 (reviewer: Vinh Thanh Nguyen - lead): items 1-9 are ACCEPTED AS KNOWN LIMITATIONS.** No directed integration testbench is added in Phase E. The interactions are not verified (NOT_RUN) and no result may claim that they are. The final report lists them as limitations. Gaps were identified by reading code, not by a failing test. Note on item 5: the VGU coefficient write at `status_w == 9` is a C3 case at `bad7e44`, merged with C3 after Gate 4 of C; the rest of item 5 stays open.

---

## 4. Vivado 2025.1 Final Run List (Deferred to immediately before board bring-up)

**Lead decision 2026-12-04 (reviewer: Vinh Thanh Nguyen - lead):** the C2 route of `4da1d20` (`C2_RESULTS.md` Section 5: 22,999 LUT, 16,640 FF, 4 RAMB36, 14 DSP, WNS +0.170 ns, WHS +0.024 ns, 0 failing endpoints, DRC 0) is accepted as the implementation evidence for the integrated RTL, which is byte-identical. Runs 1 and 2 below and the BIT/XSA/`ps7_init` digests are DEFERRED to immediately before board bring-up (A2 needs them). Four attempts of run 1 failed in block design on intermittent "couldn't read file" errors for installed Vivado files; the cause is unproven (Defender on-access scanning suspected) and is an open host issue. Record: `VIVADO_FINAL.md`.

Run **solo** (no concurrent simulator jobs, to avoid the low-memory Vivado failures observed in `C2_RESULTS.md` §5) from a fresh git-ignored directory on drive `D` (e.g., `<out>/phase_e_vivado/<timestamp>`) with `TEMP`/`TMP` on drive `D`.

### 4.1 Runs, Projects, and Constraints

| Run | Script & Arguments | Top / Part / Clock | Constraints | Purpose |
|---|---|---|---|---|
| **1. Final Full-SoC 100 MHz Route** (mandatory) | `vivado.bat -mode batch -nojournal -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <out>/soc_100mhz` | `zedboard_soc_wrapper` (`processing_system7_0` + `zedboard_npu_subsys_v`), `xc7z020clg484-1`, `FCLK_CLK0 = 100.0 MHz` | `fpga/zedboard/constraints/zedboard.xdc` + PS7 auto-generated `clk_fpga_0` 10.0 ns constraint | Produce final integrated routed checkpoint, utilization/timing/DRC reports, `.bit`, and `.xsa` (stored out of git) |
| **2. Post-Route Endpoint Timing Query** (closes C2 `NOT_RUN` #1) | Batch Tcl against `<out>/soc_100mhz/hardware/zedboard_soc_routed.dcp` (`open_checkpoint`, `report_timing` to specific endpoints) | Routed `zedboard_soc_wrapper` DCP | Embedded in DCP | Measure exact routed slack on: `collector -> hmax_q`, `csr/a_o -> csr/phase_q` (`B-D10` bypass), `VAL2 -> phase_q`, `into c_sum_v2_q`, `csr/pk_sts_reason_o`, `csr/wg_sts_reason_o`, the PK/bypass endpoints named in `p3/09_pool_pack/GATE4_DECISIONS.md` (Gate 4 of C assigns these queries to this run), and `u_pool_pack/row_ram` RAMB36E1 primitive attributes (`SDP`, `72-bit`, `DOA_REG=0`) + `u_window_gen/u_linebuf` LUTRAM count (`768` + `86` `cmd_buf`) |
| **3. Optional Standalone OOC 100 MHz Reference** | `vivado.bat -mode batch -nojournal -source fpga/zedboard/scripts/ooc_compare.tcl` (redirect output out of git if run) | `npu_platform_wrapper` (`SRAM_TECH=0`), `xc7z020clg484-1`, `100.0 MHz` | `reports/zedboard_feasibility/constraints.xdc` (1.0 ns I/O budget) | Optional apples-to-apples standalone NPU OOC delta vs historical feasibility baseline |

### 4.2 Expected Reports & Provenance Artifacts (Full-SoC Run)

From `fpga/zedboard/scripts/build_zedboard_soc.tcl:179-229`:
- `hardware/synth_utilization_hier.txt`
- `hardware/utilization_summary.txt`
- `hardware/routed_utilization_hier.txt`
- `hardware/timing_summary.txt`
- `hardware/setup_paths.txt` (top 20 worst setup paths)
- `hardware/route_status.txt`
- `hardware/drc.txt`
- `hardware/implementation.json`
- `hardware/zedboard_soc_routed.dcp` (out of git)
- `hardware/zedboard_soc_wrapper.bit` & `hardware/zedboard_soc_wrapper.xsa` (out of git; record SHA-256 of `.bit`, `.xsa`, and extracted `ps7_init.tcl` into the Phase E sign-off record for `A2.md` staging — **do not load onto any board**).

### 4.3 Resource, Timing, and DRC Thresholds (From Approved Specs)

| Metric | Pre-VGU Fresh Baseline (Gate 2 Am. 1) | Routed VGU Baseline (Gate 3b) | Routed B2 (`94e31ee`) & `B-D12` Limit | `C-D11` Limit (over Routed B2) | C2 Recorded Reference (`4da1d20`, `C2_RESULTS.md`) | Phase E Pass Criterion |
|---|---:|---:|---:|---:|---:|---|
| **Slice LUTs** | 15,559 | 19,936 (`+4,377` approved) | 22,182 (`+2,246`, lim `<= +3,000`) | `<= +1,000` (`<= 23,182`) | 22,999 (`+817`) | `<= 23,182` (`<= +1,000` over B2) |
| **Slice Registers (FF)** | 12,560 | 15,415 (`+2,855` approved) | 16,267 (`+852`, lim `<= +1,300`) | `<= +700` (`<= 16,967`) | 16,640 (`+373`) | `<= 16,967` (`<= +700` over B2) |
| **RAMB36E1** | 3 | 3 (`+0`) | 3 (`+0`, lim `<= +1`) | `<= +1` (`<= 4`) | 4 (`+1`) | `<= 4` (confirm `row_ram` = 1 `RAMB36E1` SDP) |
| **DSP48E1** | 9 | 13 (`+4`) | 14 (`+1`, lim `<= +2`) | `<= +1` (`<= 15`) | 14 (`+0`) | `<= 15` (`<= +1` over B2) |
| **WNS @ 100 MHz** | `>= 0` | `+0.012 ns` | `+0.124 ns` | `>= 0.000 ns` | `+0.170 ns` | `>= 0.000 ns`, 0 failing endpoints |
| **WHS @ 100 MHz** | `>= 0` | `+0.024 ns` | `+0.065 ns` | `>= 0.000 ns` | `+0.024 ns` | `>= 0.000 ns`, 0 failing endpoints |
| **DRC Errors / Latches / Routing Errors** | `0 / 0 / 0` | `0 / 0 / 0` | `0 / 0 / 0` | `0 / 0 / 0` | `0 / 0 / 0` | `0 / 0 / 0` |

---

## 5. `p3/06_upgrade_profile/A2.md` Additions Needed for Phase C (PK) Cells

`p3/06_upgrade_profile/A2.md` currently holds only a placeholder (`### Phase C (placeholder)`, lines 174–176) and excludes Phase C from its 23-load authorization count. Once C3 passes Gate 4 and the final integrated bitstream is signed off, update `A2.md`, `p3/06_upgrade_profile/diagnostic.tcl`, and add `p3/06_upgrade_profile/pk_pair.py` (mirroring `wg_pair.py`) as follows — **all board executions remain NOT_RUN and unauthorized until explicit Gate 5 sign-off**:

1. **Single-BIT / Single-ELF Provenance Update (`A2.md` §"Before connecting a board"):**
   - Replace `WG_QUALIFIED_HARDWARE` / `WG_*_SHA256` with the signed-off integrated B+C (`4da1d20` / `b60ff17`) handoff digests (`BC_BIT_SHA256`, `BC_XSA_SHA256`, `BC_FIRMWARE_SHA256`).
   - Update expected firmware source digests from base `610ea9d` (`311dbc9b...`) to integrated `b60ff17`: `cifar10` benchmark sources `21c16cd83ee79ebf5f2b6392cafe370a0b2fb7da331b7ab45f1accd56d214a8c`, `vgutest` sources `5881c4cdb0edf60ef87cc9232dec8431bcfbc18a16c4ea5261b1009fc85564ec`.
   - Model provenance (`ee39c15b...8896b2`) and self-test gate (`78/0` ARM + `82/0` host) stay unchanged.

2. **Phase C Control Word, CLI Invocation, and Expected `EXT_CTRL` Readbacks:**
   - Firmware (`p3/05_cifar10_vgu/raw_baseline/baseline.c:26`) and runner (`run.py:24`) already implement `--pk off|on` using control word bit 4 (`PK_ON = 16`, `VGU` mode only; `raw + pk_on` exits `2`, absent PK exits `18` `ST_NO_PK`).
   - Reuse the already-captured WG-on cells (`vgu-on-wg`, request `13`; `vgu-off-wg`, request `11`) as the matched C-off controls on the exact same bitstream and ELF (`C-D10`):

| New Cell | Role (`C-D10`) | `run.py` Flags | Control Word | `EXT_CTRL` (`conv1, conv2, conv3, conv4, fc10`) | `PK_GEOM` (`conv2` / `conv4`) |
|---|---|---|---:|---|---|
| `vgu-on-wg-pk` | **Shipping C candidate (gated)** vs `vgu-on-wg` | `--mode vgu --dma-options on --wg on --pk on` | `29` (`1\|4\|8\|16`) | `0xec, 0x1ec, 0xec, 0x1ec, 0x0c` | `0x00002020` / `0x00001010` |
| `vgu-off-wg-pk` | D2-off C candidate (info only) vs `vgu-off-wg` | `--mode vgu --dma-options off --wg on --pk on` | `27` (`1\|2\|8\|16`) | `0xe0, 0x1e0, 0xe0, 0x1e0, 0x00` | `0x00002020` / `0x00001010` |
| `vgu-on-pk` *(optional)* | C-only (WG off, info only) vs `vgu-on` | `--mode vgu --dma-options on --wg off --pk on` | `21` (`1\|4\|16`) | `0x6c, 0x16c, 0x6c, 0x16c, 0x0c` | `0x00002020` / `0x00001010` |

3. **Authorization JTAG Load Table Delta (`A2.md` §"Authorization count"):**
   - Gated shipping C cell (`vgu-on-wg-pk`, diagnostic + timed): **+2 loads**.
   - Shipping C PL counter pass (`diagnostic.tcl`, request `29`): **+1 load**.
   - Subtotal for shipping C only (gated `C-D10`): **+3 loads** (23 -> **26 loads**).
   - Adding the informational D2-off C cell (`vgu-off-wg-pk`, +2) and its PL counter pass (+1): **+3 loads** (total **29 loads**).
   - Adding optional C-only WG-off cell (`vgu-on-pk`, +2) + PL counter pass (+1): **+3 loads** (total **32 loads**); optional reverse-order shipping C drift repeat adds **+4 loads**.

4. **`diagnostic.tcl` Extensions (`p3/06_upgrade_profile/diagnostic.tcl`):**
   - Extend allowed `request` values (line 55) to include `27` (`vgu-off-wg-pk`), `29` (`vgu-on-wg-pk`), and optionally `21` (`vgu-on-pk`) / `19` (`vgu-off-pk`).
   - Decode `set pk [expr {($request & 16) != 0}]`; require `EXT_CTRL` bit 8 (`0x100`) on `conv2` and `conv4` only (and `0` on `conv1`, `conv3`, `fc10`).
   - After `conv2` and `conv4` when `$pk` is set, read and verify `PK_GEOM` (`0x43c02700`: `0x00002020` for `conv2`, `0x00001010` for `conv4`), `PK_CAP` (`0x43c02704 == 0x00208001`), and `PK_STS` (`0x43c02708 & 7 == 0`), and print `LAST_TOTAL..LAST_OVERLAP` (expecting lower `LAST_WR` on `conv2`/`conv4`).

5. **Host Pair Checker (`p3/06_upgrade_profile/pk_pair.py`) and `C-D10` / `PK-P-01` Acceptance Gates:**
   - Mirror `wg_pair.py` invariants: identical `backend`, `mode == "vgu"`, `executable_sha256`, `firmware_sha256`, `model_sha256`, `bitstream_sha256`, `xsa_sha256`, `dma_policy`, `gemm_options`, WG bits per job, `1,000` images in identical order, identical `board.logits.bin` & `board.argmax.bin`, and `771/1,000` correct.
   - Check `job_ext_ctrl`: `PK_EN` (`0x100`) off on all 5 jobs of control, on for `conv2`/`conv4` only on candidate, all other bits identical.
   - Diagnostic parity check (`C2_RESULTS.md` O6): because `--pk on` omits `conv2.{packed_c8,out}` and `conv4.{packed_c8,out}` from DDR (`run.py:126-127`), compare all common diagnostic boundaries (`input`, `conv1.{packed_c8,out}`, `pool1.out`, `conv3.{packed_c8,out}`, `pool2.out`, `flatten`, `fc10.acc`, `logits`, `argmax`) byte-for-byte.
   - Gated criteria on the shipping pair (`D2=on, WG=on`, `C-D10`):
     - Mean end-to-end latency reduction `>= 2%` (`candidate <= 0.98 * control`).
     - Pooled-layer ARM unpack + pool time (`conv2.post + conv2.pool + conv4.post + conv4.pool`) reduction `>= 75%` (`candidate <= 0.25 * control`; note `C2_RESULTS.md` O5 regarding where the 2,048 B `pool2` uncached-to-cached copy is charged in `baseline.c` stage timers — confirm with lead before gating).
     - `P95(candidate) <= P95(control)`.
     - HP0 write traffic saving `= 18,432 B/image` (structural, confirmed by RTL trace since no PL byte counter exists).

---

## 6. Post-Gate-4 Merge Order for C3 Branches

### 6.1 Active C3 Branch Topology (Observed Read-Only at Prep Time)

| Branch | Tip SHA | Ancestor / Merge Relationship | Scope |
|---|---|---|---|
| `Nguyenthanhfvinh/up-c3-dv` | `bf13463` | Ancestor of `up-c3-p2` | C3 Part 1 independent oracle, stub, TB, SVA, R2 remediation |
| `Nguyenthanhfvinh/up-c3-review` | `a6c2c92` | Merged into `up-c3-p2` via `c57d9e6` | Independent review oracle, checklist, R1–R3 review reports |
| `Nguyenthanhfvinh/up-c3-p2` | `51d7e06` | Descendant of `up-c3-dv`, `up-c3-review`, `4da1d20` | Part 2 production RTL binding & initial qualification |
| `Nguyenthanhfvinh/up-c3-p2-fix` | `a2c2010` | Descendant of `up-c3-p2` | Clarifies ping-pong retirement order (`SPEC.md` 2 lines, `GATE_C_DECISIONS.md` 4 lines) |
| `Nguyenthanhfvinh/up-c3-p2-fix2` | `bad7e44` | Descendant of `up-c3-p2-fix` | Closes audit B1–B3 (independent P76 reset/recovery clear, extra mutants, broadcast read count) |
| `Nguyenthanhfvinh/up-c3-audit` | `1053f99` | Merged into `up-c3-audit2` | First independent C3 audit report (`C3_AUDIT.md`) |
| `Nguyenthanhfvinh/up-c3-audit2` | `2fea5f8` | Merged into `up-c3-audit3` | Second independent C3 audit report (`C3_AUDIT2.md`) |
| `Nguyenthanhfvinh/up-c3-audit3` | `a30bf76` | Merges `up-c3-audit2` + `up-c3-p2-fix2` | Current superset of all C3 DV, review, and audit branches (still in progress until Gate 4) |

Dry-run `git merge-tree --write-tree HEAD Nguyenthanhfvinh/up-c3-p2-fix2` and `git merge-tree --write-tree HEAD Nguyenthanhfvinh/up-c3-audit3` both exit `0` (zero conflicts) against `up-e-int`.

### 6.2 Ordered Post-Gate-4 Integration Procedure

1. **Gate 4 sign-off prerequisite:** Wait until the project lead records Gate 4 approval for Phase C (e.g., `p3/09_pool_pack/GATE4_DECISIONS.md`) on the final C3 branch tip and all C3 workers are idle.
2. **Dry-run conflict check:** Run `git merge-tree --write-tree --name-only --messages Nguyenthanhfvinh/up-e-int <final-c3-tip>` and verify zero conflicts in RTL, firmware, CSR, testbenches, or golden data.
3. **Merge order into `Nguyenthanhfvinh/up-e-int` (`--no-ff --no-commit`, inspect before commit):**
   - **Step 3a:** If the final C3 DV fix branch and the final audit/Gate-4 decision branch remain separate tips, merge the **C3 DV fix tip** first (bringing in `p3/09_pool_pack/dv/`, `dv_review/`, `reports/C3_PART*`, `reports/C3_REVIEW*`, `reports/C3_P76_FIX.md`, plus the `a2c2010` clarifications to `SPEC.md` and `GATE_C_DECISIONS.md`).
   - **Step 3b:** Merge the **final C3 audit + Gate 4 decision tip** second (bringing in `reports/C3_AUDIT*.md` and `GATE4_DECISIONS.md`). (If the final Gate-4-approved branch is already a single superset descendant like `up-c3-audit3`, a single `--no-ff` merge suffices.)
4. **Mandatory post-C3-merge invariant checks:**
   - `git diff 4da1d20 HEAD -- fpga/zedboard/rtl/` must remain **empty** (0 RTL changes).
   - `git diff 53e91de HEAD -- p3/08_window_gen/dv/` must remain **empty** (0 B3 DV changes).
   - Confirm `p3/09_pool_pack/reports/C2_RESULTS.md`, `p3/09_pool_pack/C2_PLAN.md`, `p3/09_pool_pack/reports/C_SYSQUAL.md`, and `p3/09_pool_pack/sysqual/*` are intact (recall `up-c3-p2-fix2` branched at `4da1d20`, prior to `01c732b` and `617c5c9`; 3-way merge preserves them, and this check confirms it).
   - Verify the 2-line `SPEC.md` and 4-line `GATE_C_DECISIONS.md` clarifications from `a2c2010` merged cleanly without altering earlier rows.
5. **Execute Phase E verification & final Vivado build:** Run Section 2 regression matrix (Section 3 gaps are accepted limitations, not run) and Section 4 Vivado 100 MHz SoC build + endpoint timing query on the post-C3-merge commit. Board bring-up (`A2.md`, Section 5) remains strictly deferred until separate Gate 5 authorization.

### 6.3 Integration record (2026-12-04)

Gate 4 of C was approved on `Nguyenthanhfvinh/up-c3-p2-fix2` at `2ba0d4d` (evidence at `1387b49`, production RTL `4da1d20`). Both tips were dry-run with `git merge-tree` (exit 0, no conflicts) and merged into `up-e-int` with `--no-ff --no-commit`, inspected, then committed:

| Step | Tip | Merge commit | Files |
|---|---|---|---|
| 3a | `up-c3-p2-fix2` `2ba0d4d` | `49f28e6` | 49 added, 2 modified, all under `p3/09_pool_pack/` (`dv/`, `dv_review/`, `reports/` including `gate4/`, `GATE4_DECISIONS.md`, `SPEC.md`, `GATE_C_DECISIONS.md`) |
| 3b | `up-c3-audit3` `ef894cb` | `1f25363` | 4 added: `reports/C3_AUDIT.md`, `C3_AUDIT2.md`, `C3_AUDIT3.md`, `C3_AUDIT3_STATIC.md` |

`ef894cb` does not contain `2ba0d4d`, so both merges were needed. The second merge only added the audit reports.

Step 4 checks at `1f25363`:

* `git diff 4da1d20 HEAD -- fpga/zedboard/rtl/ rtl/ fpga/zedboard/ip/` is empty.
* `git diff 53e91de HEAD -- p3/08_window_gen/dv p3/08_window_gen/GATE4_DECISIONS.md p3/08_window_gen/reports/B3*` is empty.
* `git diff b60ff17 HEAD -- fpga/zedboard/sw` is empty.
* Against the pre-merge commit `b4cea76`: `C2_RESULTS.md`, `C2_PLAN.md`, `C_SYSQUAL.md` and `p3/09_pool_pack/sysqual/` are unchanged, and no file outside `p3/09_pool_pack/` changed.
* `SPEC.md` changes only the PK-F-02 row. `GATE_C_DECISIONS.md` adds four rows (HP0 P22/P45, PK-F-02 ping-pong order, PK-I-02 staging, PK-F-02 coincident launch) after the existing rows, without altering them. This is the `a2c2010` clarification plus the later `2ba0d4d` additions. Both files equal `2ba0d4d`.
* `p3/09_pool_pack/dv/` and `dv_review/` equal `1387b49`. Between `1387b49` and `2ba0d4d` only `GATE4_DECISIONS.md` changed (approval).
* Hygiene scan of the 55 newly merged files: no AI-tool names, co-author or generator trailers, and no absolute local paths (drive letters, WSL mounts, user home folders). No file was edited.

The PK/bypass endpoint query listed under open items in `GATE4_DECISIONS.md` belongs to the Vivado run (Section 4.1 run 2). The other Phase E item there, merging the two system reports pinned at `617c5c9` (`B_SYSQUAL.md`, `C_SYSQUAL.md`), is already done: `617c5c9` is row 3 and both reports equal it.

---

## 7. Merged Tracked Tree Hygiene Scan (Read-Only, No Edits Performed)

The merged tracked tree at `aed2561` was scanned read-only for tool/assistant identifiers, co-author trailers, and absolute local machine paths outside sealed `SHA256SUMS.txt` files:

- **Assistant / tool / co-author identifiers:** **0 matches** across all tracked files. (Seven matches of a common word for a UI pointer / buffer index in `asic/corner_models.py`, `demos/mnist_app/app.py`, `fpga/zedboard/sw/demo/web/index.html`, `p1/03_scratchpad_dma/`, `p3/05_cifar10_vgu/raw_baseline/baseline.c`, and `p3/08_window_gen/reports/B3_PART2.md` are ordinary code/UI/prose nouns. External CSR generator template headers in `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` and `m_cnn_postproc.sv` retain their upstream generator comment fields.)
- **Absolute local machine paths in active Phase A–D directories (`p3/05`–`p3/09`):**
  - **1 unsealed local path** found: `p3/08_window_gen/reports/B1_CHECKS.md` line 33 (external CSR generator script path under WSL mount, not scrubbed by `60db7dd`).
  - Standard vendor toolchain install defaults (Vivado/Vitis/QuestaSim/MSYS2) appear in `p3/05_cifar10_vgu/GATE3_DECISIONS.md:44`, `p3/05_cifar10_vgu/raw_baseline/build.py:194`, `p3/05_cifar10_vgu/raw_baseline/evidence/{build.json,vgu_fw/build-*.json}`, and `p3/06_upgrade_profile/A2.md:35,36,67`.
- **Absolute local machine paths in `p3/01`–`p3/04`:** **0 unsealed files** (all hits under `p3/01`–`p3/03` are inside sealed `SHA256SUMS.txt` entries; `p3/04` is clean after `up-p304-scrub`).
- **Absolute local machine paths in unsealed `fpga/zedboard/` and `tools/` files:**
  - `fpga/zedboard/sim/questa/transcript` (lines 2–4, pre-Phase-B checkout path)
  - `fpga/zedboard/reports/ooc_100mhz/{drc,routed_utilization,setup_paths,synth_utilization,timing}.txt` (5 files, line 6)
  - `fpga/zedboard/reports/soc_100mhz/{drc,routed_utilization_hier,setup_paths,synth_utilization_hier,timing_summary,utilization_summary}.txt` (6 files, line 6)
  - `fpga/zedboard/reports/board_run/*/{xsdb.log,xsdb_demo.log,program_zedboard_fclk.tcl}` (16 historical Nov-2026 board-run artifacts)
  - `fpga/zedboard/sw/demo/zedboard_demo.py:118` (Windows `SystemRoot` fallback) and `tools/soc_milestone/run_vivado.py:6` (WSL Windows shell launcher)
- **Absolute local machine paths in unsealed historical archives:** `PROJECT_STATUS_AUDIT.json` (1), `asic/reports/` (109), `demos/mnist_app/` (640), `demos/npu_speedup/` (54), `demos/vivado_estimate/` (2), and `reports/` (`WSL_P3_02_RESULT.md` 1, `benchmark_20261111` 10, `cnn_int8_postprocess` 34, `csr_width_20261021` 50, `pingpong_20261115` 36, `project_completion_20261030` 580 unsealed + 498 sealed, `project_review_20261030` 7, `r1_baseline_20261115` 1, `soc_boot_20261018` 468, `zedboard_feasibility` 12).
