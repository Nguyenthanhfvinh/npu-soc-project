# C3 Part 1 review remediation and refreeze

Follow-up on `Nguyenthanhfvinh/up-c3-dv` addressing all 4 High and 7 Medium findings from the independent review of `48e1b92` (`ed979ae:p3/09_pool_pack/reports/C3_REVIEW.md`). Still Part 1 (no C2 RTL opened, inspected, or bound; inert compile-only stub never counts as RTL evidence). All commits include local git notes.

## Finding-by-finding disposition

### High findings

| # | Requirement / scope | Disposition and fix | Negative control proof (`test_high_controls.py`) |
|---|---|---|---|
| H1 | `PK-B-04`, `PK-F-01`, `PK-F-02`: command-level observation, `exp_cmd.txt` checking, burst/command boundary, oversized command split, reordering, tile overlap | **FIXED.** Added `obs_cmd_{valid,tile,addr,bytes}`, `obs_emit_tile`, `obs_action_{step,idx}`, `obs_tile_idx`, and level `obs_write_c_silent` ports (`pk_dut_stub.sv`, `pk_props.sv`, `pk_tb_top.sv`). `pk_tb_top.sv` now loads `exp_cmd.txt`, compares every command's tile/address/size (`CHK_CMD_{TILE,ADDR,SIZE,BYTES,COUNT}`), maps every accepted AXI AW burst strictly inside its expected command interval (`CHK_AW_CMD_BOUNDARY`), and enforces `P_CMD_MAX512` (P65), `P_NO_TILE_OVERLAP` (P66), `P_ACTION_MONOTONIC` (P67), and level `P_SILENT_WC_NO_AW` (P62). | `test_high1_*` proves: `burst_cross_cmd` -> `CHK_AW_CMD_BOUNDARY`; `oversize_cmd` (640 B split into 5 legal 128 B AW bursts) -> `P_CMD_MAX512` + `CHK_CMD_BYTES`; `reorder_cmd` -> `CHK_CMD_ADDR`; `tile_overlap` -> `P_NO_TILE_OVERLAP`; `action_reorder` -> `P_ACTION_MONOTONIC`. |
| H2 | `PK-B-02`, `PK-F-03`, `PK-I-02`, `PK-R-01/02`: observed-event coverage, mandatory trigger firing, BRESP burst identity | **FIXED.** Runtime bins (`soft_reset_abort`, `abort_phase_{collect,emit}`, `iso_abort`, `mid_job_restage`, `restage_phase_{val,collect,emit}`, `retained_staging_consumed`, `bresp_error`, `delayed_final_b`, `peak_slots_2`) are now credited **only** from observed runtime flags in `pk_tb_top.sv`, never from descriptor tags alone. Any configured abort/isolation/restage/BRESP/delayed-B/peak-2-slots condition that fails to occur fails the job (`CHK_*_NOT_TRIGGERED` / `CHK_*_NOT_OBSERVED`). AXI write queue tracks 1-based burst `seq_id` so SLVERR B targets the exact completing burst (`wq[0].seq_id == bresp_err_target`), and `bresp_err_sent` is set only when the SLVERR B handshake occurs. Fixed per-word slot ownership tracking in `pk_props.sv` (`P_SLOT_NO_OVERWRITE`) to avoid false positives on multi-NT straddling tiles while tracking `slot_peak2_seen`. | `test_high2_*` proves: `late_abort` -> `CHK_ABORT_NOT_TRIGGERED` + `COV_MISS soft_reset_abort`; `no_peak2` -> `CHK_PEAK_SLOTS_2_NOT_OBSERVED` + `COV_MISS peak_slots_2`; `skip_bresp_err` -> `CHK_BRESP_ERR_NOT_INJECTED`. |
| H3 | `PK-T-01`, `PK-B-02..04`, `PK-V-02`: mandatory per-job observation counts, scratch-write reject quietness, emission-read sequencing | **FIXED.** Removed zero-skipping on per-job observation counts: every legal VGU/fixed job now requires `col_idx == exp_col.size()` (`CHK_COL_COUNT`), and every legal PK job requires `buf_idx == exp_buf.size()` (`CHK_BUF_COUNT`), `emit_cnt == hp` (`CHK_EMIT_COUNT`), `cmd_idx == exp_cmd.size()` (`CHK_CMD_COUNT`), and `emit_rd_idx == exp_emit_rd.size()` (`CHK_EMIT_RD_COUNT`). Added `exp_emit_rd.txt` + `obs_buf_r{e,slot,addr,data}` (`CHK_EMIT_RD_{SEQ,DATA}`, `P_EMIT_RD_KNOWN` P69) and `obs_scratch_we` (`P_REJECT_NO_SCRATCH` P68 + `CHK_REJECT_QUIET`). | `test_high3_*` proves: `drop_col` -> `CHK_COL_COUNT`; `drop_buf` -> `CHK_BUF_COUNT`; `drop_emit` -> `CHK_EMIT_COUNT` + `CHK_CMD_COUNT` + `CHK_EMIT_RD_COUNT`; `bad_emit_rd` -> `CHK_EMIT_RD_SEQ` + `CHK_EMIT_RD_DATA`; `reject_scratch` -> `P_REJECT_NO_SCRATCH` + `CHK_REJECT_QUIET`. |
| H4 | `PK-L-03`: `pk_off_fixed_mnist` output byte verification | **FIXED.** Computed exact `PP-01..PP-05` fixed MNIST output across all 5,440 bytes (`mask = 0xFF`, non-zero verified) with `|acc + bias| < 65,535`, removed the `cnn_int8` byte-count exemption in `pk_tb_top.sv`, and paired `pk_off_fixed_mnist_ref` (`PK_GEOM = 0`) with `pk_off_fixed_mnist_badgeom` (`PK_GEOM = 0x0003_FFFF`, `cmp_with`). | `test_high4_*` proves: `corrupt_mnist` -> `CHK_C_DATA` + `COV_MISS out_fixed`; `short_mnist` -> `CHK_C_BYTES` + `COV_MISS out_fixed`. |

### Medium findings

| # | Scope | Disposition and fix |
|---|---|---|
| M1 | Known-valid VGU coefficients on VGU reject jobs | **FIXED.** `pk_oracle.py` emits 32 known-valid coefficient slots (`bias=0`, `M0=0x4000_0000`, `S=31`) in `job.txt` for every VGU-enabled reject job, and `pk_tb_top.sv` programs all 32 slots whenever `vgu_en == 1` (legal or rejected). |
| M2 | AXI4-Lite AW/W/AR stalls, skewed AW/W, and antecedent exclusion proofs | **FIXED.** Added `csr_wr_skewed` (AW-before-W and W-before-AW), `csr_stall_aw_w_on_b`, and `csr_stall_ar_on_r` in `csr_checks()`. **All 20 AXI4-Lite properties (including P8 `P_AXIL_AW_STABLE`, P9 `P_AXIL_W_STABLE`, P10 `P_AXIL_AR_STABLE`) are now mandatory on every run** and verified exercised (`ante > 0, fail = 0`) even on stub runs. Only HP0 `P22` (`P_B_STABLE`) and `P45` (`P_R_STABLE`) remain exempted, backed by explicit architectural proofs from `npu_axi_isolation.sv:41-50` and `npu_axi_dma.sv:84` in [COVERAGE.md](../dv/COVERAGE.md). |
| M3 | Busy coeff response/readback, next START consuming retained staging, all 3 phases | **FIXED.** `pk_tb_top.sv` checks `r_coeff` and `r_busy` separately, reads back `X_BIAS` after completion (`CHK_BUSY_COEFF_PROTECT`), and adds `use_retained_staging` so the next job runs START without rewriting `PK_GEOM`/`EXT_CTRL`. Added three phase-targeted restage + consume pairs: `restage_{val,collect,emit}` -> `restage_{val,collect,emit}_consume` (`obs_phase` 1, 2, 3). |
| M4 | Guard check detecting mislabelled overlapping guards & verifying count | **FIXED.** `pk_oracle.py` emits explicit `guards.txt` and `exp_guards` per job. `pk_tb_top.sv` loads `guard_q` directly from `guards.txt`, checks `guard_q.size() == exp_guards` (`CHK_GUARD_COUNT`), checks `!addr_in_live()` (`FIXTURE_GUARD_OVERLAP`), and checks `0x5A` init (`CHK_GUARD_INIT`) and post-job integrity (`CHK_GUARD`). Proven by `test_medium4_mislabelled_overlapping_guard_in_guards_txt`. |
| M5 | Targeted stub signature & execution-time on-disk fixture rehashing | **FIXED.** `run_dv.py` now runs `verify_fixtures_on_disk()` before launching any simulator, rehashing every fixture file on disk (`job.txt`, `ddr.txt`, `guards.txt`, `exp_c.txt`, `exp_cmd.txt`, `exp_col.txt`, `exp_buf.txt`, `exp_emit_rd.txt`, `campaign.txt`, `required_bins.txt`) and recomputing the aggregate SHA-256 against `ORACLE_MANIFEST.md`. Stub mode now requires all 10 targeted diagnostic tokens + `P8..P10` exercised (`STUB_SIGNATURE_MISS` otherwise). Proven in `test_run_dv.py`. |
| M6 | Complete mutation plan (`PK-T-01`, `PK-T-04`, `PK-L-02`, `PK-S-01..03`, `PK-P-01`, observable M08/M13) | **FIXED.** Updated [MUTATION_PLAN.md](../dv/MUTATION_PLAN.md) with M09 (`PK-T-01`), M19 (`PK-T-04`), M23 (`PK-L-02`), M24 (`PK-P-01`), firmware/driver layer S01–S04 (`PK-S-01..03`), observable M08 (`obs_col_*` + non-monotone rounding/truncation), and directly observable M13 (`P_CMD_MAX512` + `CHK_CMD_BYTES` + `CHK_AW_CMD_BOUNDARY`, proven by `oversize_cmd` negative control). |
| M7 | Incident window (11:25–11:29) & timestamped clean-build Questa rerun | **FIXED.** Historic unverified no-overlap claim from `C3_PART1.md` is superseded and not repeated. `run_dv.py` now records ISO-8601 local `start_time` and `end_time` on every compile and simulation. All QuestaSim and Verilator evidence below ran sequentially (one job at a time, Verilator `-j 1`) from clean build directories between **12:05:17 and 12:07:54** local time on 2026-12-02. |

### Literal SPEC readings and OPEN-03

- **Literal SPEC vectors added (marked pending lead confirmation):**
  - `rej_abi_m_over_1024` (`Hout=34, Wout=34, M=1156, N=8`): `ERROR_CODE = 1, PK_STS = 0`.
  - `rej_abi_n0_pk_ok` (`Hout=4, Wout=8, M=32, N=0`): `ERROR_CODE = 1, PK_STS = 0` (`pk_oracle.py` updated to literal `(N % 8) != 0 or N > 32`).
  - `rej_both_wg_and_pk_bad` (`wg_en=1` bad WG `W=7` + `pk_en=1` bad PK `Wout=6`): `ERROR_CODE = 1, PK_STS = 3, WG_STS = 1`.
- **OPEN-03 (`LAST_DMA_WR`):** Kept explicitly **OPEN** (not claimed verified in Part 1). `pk_tb_top.sv` checks `LAST_DMA_WR > 0` when C writes occur and `LAST_DMA_WR == wr_pend_obs_cyc` once the Part 2 adapter binds `obs_wr_pend` to the exact specified write-pending reference.

## Refrozen manifest digests

Updated [ORACLE_MANIFEST.md](../dv/ORACLE_MANIFEST.md) (Python 3.12.10, NumPy 2.5.4, master seed `20261202`):

| Campaign | Jobs (legal / rejected) | Required bins | Vector aggregate SHA-256 (8 files/job, rehashed on disk) |
|---|---:|---:|---|
| smoke | 109 (60 / 49) | 78 | `a723ef71cfc41c3fc2e6f3ef5aa64ebc2ba70bc4486677de10dc85998146e471` |
| full | 140 (91 / 49) | 78 | `9b860fa0c4f749733ec24bd4dfffa9e9404238fba8625d633aa4d42dd234852e` |

## Clean-build verification evidence (sequential, one job at a time)

Executed against committed snapshot `37b3013` on 2026-12-02 (all timestamps local `+07:00`):

| Check | Command | Window (local `+07:00`) | Result |
|---|---|---|---|
| Runner & fixture-rehash negative controls | `python -B p3/09_pool_pack/dv/tests/test_run_dv.py -v` | `11:59:53 .. 12:00:11` | **PASS** (3/3 tests; 13x4 = 52/52 subprocess runs incl. `stub_signature_miss`; on-disk tamper of `exp_c.txt` & `guards.txt` rejected; oracle self-checks PASS). |
| High-1..4 & Medium-4 QuestaSim fault-injection controls | `python -B p3/09_pool_pack/dv/tests/test_high_controls.py -v` | `12:03:50 .. 12:04:49` | **PASS** (6/6 tests; 5 clean baselines PASS with P8..P10 exercised; all 16 injected High-1..4 & Medium-4 faults caught with targeted diagnostics and blocked bin credit). |
| Clean-build stub sanity (`smoke`, Questa + Verilator) | `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign smoke --build-dir <build>/clean_fixes_smoke --timeout 180` | Questa `12:05:17 .. 12:05:28`; Verilator `12:05:28 .. 12:06:35` | **PASS** (`SUMMARY dut=stub runs=8 unexpected=0`; on-disk rehash MATCH; both compilers OK; 8/8 `EXPECTED_STUB_FAIL` with targeted 10-token signature + P8..P10 exercised; identical counts `jobs=2 job_fail=3 sb_err=59 sva_fail=15 sva_unexercised=41/44 cov=0/78`). |
| Clean-build stub sanity (`full`, `addr_c_after_b_adj`, Questa + Verilator) | `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign full --stub-case addr_c_after_b_adj --build-dir <build>/clean_fixes_full --timeout 180` | Questa `12:06:45 .. 12:06:56`; Verilator `12:06:56 .. 12:07:54` | **PASS** (`SUMMARY dut=stub runs=8 unexpected=0`; on-disk rehash MATCH; both compilers OK; 8/8 `EXPECTED_STUB_FAIL`; identical counts `jobs=1 job_fail=2 sb_err=68 sva_fail=13 sva_unexercised=41/44 cov=0/78`). |

## NOT_RUN items and remaining open items

- **NOT_RUN (Part 2 and later gates):** Pinned C2 RTL adapter binding and simulation, 78/78 dynamic coverage and SVA antecedent closure on real RTL, Yosys + architectural mutation execution (>=85% per requirement), 100/1,000-image network and firmware driver qualification, Vivado 2025.1 100 MHz route against C-D11 ceilings, and C-D10 board/JTAG runs.
- **Remaining open items:**
  - `OPEN-01`: Lead confirmation of literal SPEC readings for `rej_abi_m_over_1024` (`code 1, PK_STS 0`) and `rej_abi_n0_pk_ok` (`code 1, PK_STS 0`).
  - `OPEN-02`: Lead confirmation of literal SPEC reading for `rej_both_wg_and_pk_bad` (`code 1, PK_STS 3, WG_STS 1`).
  - `OPEN-03`: Exact `LAST_DMA_WR` cycle reference (`obs_wr_pend` binding in Part 2; not claimed verified in Part 1).
  - `OPEN-04`: Part 2 adapter bindings for all `obs_*` ports and row-buffer RAM reset poisoning (`VERIFICATION.md`).
