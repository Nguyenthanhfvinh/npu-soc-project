# Phase C3 Part 1 — R2 Review Remediation & Addendum Report

- **Branch:** `Nguyenthanhfvinh/up-c3-dv`
- **Base commit (R1):** `ceeb70a`
- **Merged spec confirmation:** `d79c4fe` (`Nguyenthanhfvinh/up-c1-spec`, merged as `e21b666`)
- **R2 remediation commits:** `e21b666`, `3449842`, `fa41229`, `2a6ec81`, `2e8ebd4` (plus this report commit)
- **Clean-room compliance:** The C2 RTL branch (`Nguyenthanhfvinh/up-c2-rtl`) and its worktree were never opened, read, diffed, or copied. No reviewer harness or code (`dv_review/*`) was imported or copied. All checks, vectors, and test-only negative controls derive solely from the approved specification documents listed in [ORACLE_MANIFEST.md](../dv/ORACLE_MANIFEST.md).

---

## 1. Summary of Closed R2 Findings & Addendum Items

| Item | Scope | Status | Commits |
|---|---|---|---|
| **H1** | Mandatory action count, semantic `(idx, tile, kind)` sequence, continuous multi-command row ownership (`P66`), and `WRITE_C` correlation (`P70`) | **CLOSED** | `fa41229`, `2e8ebd4` |
| **H2** | Removed `obs_phase == 0` fallback, strict handshake-time abort phase, bus-state abort witnesses (`mid_rmw`, `aw_stall`, `w_stall`, `b_wait`), isolation `CHK_ISO_NO_DONE`, observed `peak_slots_1` | **CLOSED** | `3449842`, `fa41229`, `2e8ebd4` |
| **M3** | Sample `obs_phase` AT actual AXI-Lite write handshakes (`X_PK_GEOM`, `X_CTRL`, `X_BIAS`, busy `START`), before/after `REJECT_STATUS` sticky check (`CHK_BUSY_REJECT_STICKY`) | **CLOSED** | `fa41229`, `2e8ebd4` |
| **M5** | Verify `campaign.txt` and `required_bins.txt` directly against `ORACLE_MANIFEST.md` published digests, rehash before each simulator, per-section (`[CSR checks]` + every `[job <idx>]`) stub diagnostic attribution | **CLOSED** | `2a6ec81`, `2e8ebd4` |
| **Lead `d79c4fe`** | Merged lead confirmation of the three literal validation readings (`M > 1024`, `N = 0` alone, simultaneous bad WG + bad PK), dropped "pending" marks, cross-checked against `golden.reject_reasons()`, refrozen digests | **CLOSED** | `e21b666`, `3449842` |
| **Addendum (1)** | Frozen legal job at exact 65,536-action ABI endpoint (`env_max_actions_65536` in `full`) + over-limit reject (`rej_abi_actions_over_65536` in `smoke` & `full`) | **CLOSED** | `3449842`, `2a6ec81` |
| **Addendum (2)** | Always-on mandatory `P71 P_B_READY_ON_VALID` & `P72 P_R_READY_ON_VALID` (73 assertions total) with READY-drop negative controls; `P22`/`P45` active with antecedent exemption marked **pending the lead** | **CLOSED** (P22/P45 exemption pending lead) | `fa41229`, `2a6ec81`, `2e8ebd4` |
| **Addendum (3)** | Non-vacuous per-job `LAST_DMA_WR` check against `obs_wr_pend` (`CHK_WR_PEND_OBS`, `CHK_LAST_DMA_WR_EXACT`) and HP0 busy lower bound (`CHK_WR_PEND_VS_HP0`) | **CLOSED** | `fa41229`, `2e8ebd4` |

*(The 7 findings already marked CLOSED in R2 — H3, H4, M1, M2, M4, M6, M7 — remain intact and re-verified by `test_run_dv.py` and `test_high_controls.py`.)*

---

## 2. Pre-Fix Probe Reproductions (`ceeb70a`) vs Post-Fix Detection & Independent Variants

Every reviewer probe was reproduced on `ceeb70a` BEFORE implementing fixes, then re-tested after fixing alongside independent fault-injection variants in [test_run_dv.py](../dv/tests/test_run_dv.py) and [test_high_controls.py](../dv/tests/test_high_controls.py).

| Item | Pre-Fix Reproduction on `ceeb70a` | Post-Fix Reviewer Probe Detection | Independent Own Variant(s) Verified |
|---|---|---|---|
| **H1** | Dropping the final `obs_action_step` pulse on `env_min_2x8_n8_relu` (`0..exp_actions-2` while CSR reported `exp_actions`) produced `C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0` (**SURVIVED**). | `drop_final_act` on `env_min_2x8_n8_relu` -> **FAIL** (`CHK_ACTION_COUNT`). | (1) `wrong_act_kind` (swap `COLLECT` -> `WRITE_C` on `env_min_2x8_n8_relu`) -> **FAIL** (`SVA_FAIL P_ACTION_MONOTONIC`, `CHK_ACTION_SEQ`).<br>(2) `gap_overlap` (advance `obs_tile_idx` in inter-command gap between cmd 0 B and cmd 1 on `env_multicmd_4x40_n32`) -> **FAIL** (`SVA_FAIL P_NO_TILE_OVERLAP`).<br>(3) `wr_outside_write_c` (drop `obs_write_c_active` during cmd/AW on `env_multicmd_4x40_n32`) -> **FAIL** (`SVA_FAIL P_WR_IN_WRITE_C`). |
| **H2** | `pk_tb_top.sv:948` fell back to descriptor `kv["abort_phase"]` whenever `obs_phase == 0`; `iso_aborted` lacked `CHK_ISO_NO_DONE`; `peak_slots_1` was not runtime-gated; bus-state abort cases were absent. | `abort_emit_phase0` (`obs_phase=0` during `abort_mid_emit`) -> **FAIL** (`CHK_ABORT_WRONG_PHASE`, `COV_MISS abort_phase_emit`). | (1) `iso_done_leak` (assert `R_IRQ_ST[0]=1` during `abort_iso_mid`) -> **FAIL** (`CHK_ISO_NO_DONE`, `COV_MISS iso_abort`).<br>(2) `no_peak1` (no live row-buffer slot observed on non-straddling `env_min_2x8_n8_relu`) -> **FAIL** (`CHK_PEAK_SLOTS_1_NOT_OBSERVED`, `COV_MISS peak_slots_1`).<br>(3) Bus-state abort cases (`abort_emit_{aw_stall,w_stall,b_wait}` + complements, `abort_iso_mid` with observed `mid_rmw`) added and runtime-gated. |
| **M3** | `pk_tb_top.sv` did not sample `obs_phase` at the actual AXI-Lite write handshakes and only checked `R_REJECT != 0` after busy START (allowing pre-existing sticky `R_REJECT=1` to pass). | `sticky_reject` (`r_reject=1` before busy START on `restage_collect`) -> **FAIL** (`CHK_BUSY_REJECT_STICKY`). | `restage_wrong_phase` (`obs_phase` leaves target phase `2` before `X_PK_GEOM` handshake lands on `restage_collect`) -> **FAIL** (`CHK_RESTAGE_PHASE_PK_GEOM`, `COV_MISS restage_phase_collect`). |
| **M5** | Reordering `campaign.txt` and updating `manifest["campaign_sha256"]` to match while diverging from `ORACLE_MANIFEST.md` returned `ok=True` (**SURVIVED**). Flat substring stub check could pass even if job 1 dropped diagnostics. | `test_execution_time_fixture_rehashing_catches_tamper`: tampered `campaign.txt` + matching `manifest.json` -> **REJECTED** (`campaign.txt SHA-256 mismatch vs ORACLE_MANIFEST.md`). | (1) Tampered `required_bins.txt` + matching `manifest.json` -> **REJECTED** (`required_bins.txt SHA-256 mismatch vs ORACLE_MANIFEST.md`).<br>(2) Pre-simulator tamper between `gen_vectors()` and simulator launch -> `run_dv.main()` exits `1` with `FIXTURE_HASH_MISMATCH` without compiling/launching simulator.<br>(3) `stub_per_job_miss` (CSR + job 0 complete, job 1 omits `CHK_C_BYTES`) -> `STUB_SIGNATURE_MISS` (wrapper exit `1`). |
| **Addendum (2)** | `P22`/`P45` had unbacked antecedent exemptions without always-on `bready`/`rready` assertions. | `drop_bready` -> **FAIL** (`SVA_FAIL P_B_READY_ON_VALID`); `drop_rready` -> **FAIL** (`SVA_FAIL P_R_READY_ON_VALID`). | Clean legal baselines confirm `P_B_READY_ON_VALID` and `P_R_READY_ON_VALID` both exercise with `ante > 0, fail = 0`. `P22`/`P45` remain active; exemption marked **pending the lead**. |
| **Addendum (3)** | Disconnected `obs_wr_pend=0` with bogus `LAST_DMA_WR=1` on `env_min_2x8_n8_relu` produced `C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0` (**SURVIVED**). | `disconn_wr_pend` (`obs_wr_pend=0`, `LAST_DMA_WR=1`) -> **FAIL** (`CHK_WR_PEND_OBS`, `CHK_LAST_DMA_WR_EXACT`, `CHK_WR_PEND_VS_HP0`). | `short_wr_pend` (`obs_wr_pend=1` for 1 cycle, `LAST_DMA_WR=1` matching CSR but `< hp0_wr_busy_cyc`) -> **FAIL** (`CHK_WR_PEND_VS_HP0`). |

---

## 3. Refrozen Oracle Digests & Exact 65,536-Action ABI Endpoint

Updated source digests after merging `d79c4fe` (`e21b666`) are published in [ORACLE_MANIFEST.md](../dv/ORACLE_MANIFEST.md):
- `p3/09_pool_pack/GATE_C_DECISIONS.md`: `b1b14cf7d94f3e1c0a823615091d7e4b01f4a32fb4a47056bfc47811f63586aa`
- `p3/09_pool_pack/golden.py`: `de8a94bc6d4bed4e56dcdfec8264c707d9e0ba79dd6a533790963573f5cb61b6`

**Exact 65,536-action legal endpoint (`env_max_actions_65536` in `full`):**
- Legal PK requires `MT*NT*(3*Q+2) = 65,536 = 2^16`. Because `3*Q+2` must be a power of two congruent to `2 mod 3`, `Q = 42` (`3*Q+2 = 128`, `K = 64*Q = 2688`) and `MT*NT = 512` (`Hout = 8, Wout = 128, M = 1024, N = 32, MT = 128, NT = 4, a_bcast = 1`) is the unique legal PK endpoint.
- Spans fit comfortably in the 16 MiB aperture (`a_span = 2,752,512 B`, `b_span = 11,010,048 B`, `c_span = 8,192 B`; `exp_actions = 65,536`).
- Complement reject `rej_abi_actions_over_65536` (`Q = 43`, `67,072 > 65,536`, `code = 1, PK_STS = 0`) is included in both `smoke` and `full`.

| Campaign | Jobs (legal / rej) | Required Bins | Vector Aggregate SHA-256 | `campaign.txt` SHA-256 | `required_bins.txt` SHA-256 |
|---|---:|---:|---|---|---|
| `smoke` | 116 (66 / 50) | 82 | `b51fbe5b402b243696ced57378a3df9e84ad62fdee6fbb4912c064a421af30ac` | `506ad9c2d20b8c07ec2165f6e18191ee958efac40e831f014e38728f73a9b18f` | `f79cadb4f6f4dd05b838fd02fc7bac003acd83cc41a1d4b8172777c570eb2f2a` |
| `full` | 148 (98 / 50) | 83 | `c9da3af059237e9996fadec577d718cbfa7ebc4edcab346febb7876df8f1a73e` | `012a6057d4c7f9e99aedea03c077af8793de44d6df852432bedfd77f1e92d107` | `8bd1ca2a2d2033a4cec6ce06df170ac2dce24621ec74e65e95ec99609f369407` |

---

## 4. Part 2 Observation Contract (`module pk_dut`)

The Part 2 RTL adapter MUST bind every `obs_*` output port of `module pk_dut` (declared in [pk_dut_stub.sv](../dv/stub/pk_dut_stub.sv), sampled by [pk_tb_top.sv](../dv/tb/pk_tb_top.sv) and [pk_props.sv](../dv/tb/pk_props.sv)). All observation signals are synchronous to **`posedge aclk`**, active-high (`1'b1`), and reset to `0` when `!aresetn`. Leaving any port undriven or tied to `0` fails unconditionally with the diagnostics listed below.

| Signal | Width | Timing / Polarity & Meaning | Sampling Edge | Required Count per Legal Job | Failure Diagnostic(s) When Missing / Undriven / Mismatched |
|---|---:|---|---|---|---|
| `obs_col_we` | 1 | 1-cycle active-high pulse on each committed collector packed row word | `posedge aclk` | `exp_col.size()` (`M*NT` for VGU/fixed jobs; `0` on reject) | `CHK_COL_COUNT`, `CHK_REJECT_QUIET`, `P_REJECT_NO_SCRATCH` (P68), `P_NO_TILE_OVERLAP` (P66) |
| `obs_col_mt` | 8 | M-tile index (`0..MT-1`) valid when `obs_col_we` | `posedge aclk` | Valid on every `obs_col_we` | `CHK_COL_COORD`, `P_NO_TILE_OVERLAP` (P66) |
| `obs_col_nt` | 3 | N-tile index (`0..NT-1`) valid when `obs_col_we` | `posedge aclk` | Valid on every `obs_col_we` | `CHK_COL_COORD`, `P_NO_TILE_OVERLAP` (P66) |
| `obs_col_lane` | 3 | Tile row lane (`0..7`) valid when `obs_col_we` | `posedge aclk` | Valid on every `obs_col_we` | `CHK_COL_COORD` |
| `obs_col_data` | 64 | 8 x INT8 packed collector word valid when `obs_col_we` | `posedge aclk` | Valid on every `obs_col_we` | `CHK_COL_DATA` |
| `obs_buf_we` | 1 | 1-cycle active-high pulse on each row-buffer slot write (`PK` only) | `posedge aclk` | `exp_buf.size()` (`Hout*Wp*NT` for PK jobs; `0` on reject) | `CHK_BUF_COUNT`, `CHK_PEAK_SLOTS_1_NOT_OBSERVED`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `P_BUF_WE_ACTIVE` (P59), `P_REJECT_NO_SCRATCH` (P68) |
| `obs_buf_slot` | 1 | Row-buffer slot (`py & 1`) valid when `obs_buf_we` | `posedge aclk` | Valid on every `obs_buf_we` | `CHK_BUF_ADDR`, `P_BUF_WE_KNOWN` (P58), `P_SLOT_NO_OVERWRITE` (P60), `CHK_PEAK_SLOTS_*` |
| `obs_buf_addr` | 8 | Word address `px*NT + nt` (`0..255`) valid when `obs_buf_we` | `posedge aclk` | Valid on every `obs_buf_we` | `CHK_BUF_ADDR`, `P_BUF_WE_KNOWN` (P58), `P_SLOT_NO_OVERWRITE` (P60) |
| `obs_buf_odd` | 1 | `0` = even-row write, `1` = odd-row `vmax8` writeback (also mid-RMW witness) | `posedge aclk` | Half of `exp_buf.size()` (`0` then `1`); triggers `abort_iso_mid` | `CHK_BUF_ADDR`, `P_SLOT_NO_OVERWRITE` (P60), `CHK_ABORT_BUS_COND_NOT_OBSERVED` |
| `obs_buf_data` | 64 | 8 x INT8 pooled word written to slot when `obs_buf_we` | `posedge aclk` | Valid on every `obs_buf_we` | `CHK_BUF_DATA`, `P_BUF_WE_KNOWN` (P58) |
| `obs_buf_re` | 1 | 1-cycle active-high pulse per row-buffer read beat during `WRITE_C` emission | `posedge aclk` | `exp_emit_rd.size()` (`Hp*Wp*NT` for PK jobs) | `CHK_EMIT_RD_COUNT`, `P_EMIT_RD_KNOWN` (P69) |
| `obs_buf_rslot` | 1 | Slot read during emission valid when `obs_buf_re` | `posedge aclk` | Valid on every `obs_buf_re` | `CHK_EMIT_RD_SEQ`, `P_EMIT_RD_KNOWN` (P69) |
| `obs_buf_raddr` | 8 | Sequential word address `0..Wp*NT-1` valid when `obs_buf_re` | `posedge aclk` | Valid on every `obs_buf_re` | `CHK_EMIT_RD_SEQ`, `P_EMIT_RD_KNOWN` (P69) |
| `obs_buf_rdata` | 64 | 64-bit word returned by row buffer valid when `obs_buf_re` | `posedge aclk` | Valid on every `obs_buf_re` | `CHK_EMIT_RD_DATA`, `P_EMIT_RD_KNOWN` (P69) |
| `obs_hold_valid` | 1 | Level: horizontal even-`ow` hold register occupied | `posedge aclk` | Must be `0` on every `obs_tile_end` (`PK` jobs) | `P_HOLD_EMPTY_END` (P57) |
| `obs_tile_end` | 1 | 1-cycle active-high pulse at tile collection end | `posedge aclk` | `MT*NT` per legal PK job (required SVA antecedent) | `SVA_UNEXERCISED` on `P_HOLD_EMPTY_END` (P57) |
| `obs_emit_start` | 1 | 1-cycle active-high pulse when `WRITE_C` begins emitting a completed pooled row | `posedge aclk` | `Hp = Hout/2` per legal PK job | `CHK_EMIT_COUNT`, `P_EMIT_LAST_NT` (P61), `P_NO_BUF_AT_DONE` (P63), `P_WR_IN_WRITE_C` (P70) |
| `obs_emit_slot` | 1 | Slot index (`py & 1`) being emitted when `obs_emit_start` | `posedge aclk` | Valid on every `obs_emit_start` | `P_NO_BUF_AT_DONE` (P63), `P_SLOT_NO_OVERWRITE` (P60) |
| `obs_emit_nt` | 3 | `nt` of completing tile when `obs_emit_start` (must equal `NT - 1`) | `posedge aclk` | Valid on every `obs_emit_start` | `P_EMIT_LAST_NT` (P61) |
| `obs_emit_tile` | 11 | Completing tile index `mt*NT + nt` when `obs_emit_start` | `posedge aclk` | Valid on every `obs_emit_start` | `CHK_EMIT_TILE`, `P_NO_TILE_OVERLAP` (P66), `P_WR_IN_WRITE_C` (P70) |
| `obs_cmd_valid` | 1 | 1-cycle active-high pulse when `WRITE_C` offers a pooled DMA write command | `posedge aclk` | `exp_cmd.size()` (`Hp * ceil(row_bytes/512)` for PK jobs; `0` on reject) | `CHK_CMD_COUNT`, `P_CMD_MAX512` (P65), `P_WR_IN_WRITE_C` (P70), `P_REJECT_NO_SCRATCH` (P68) |
| `obs_cmd_tile` | 11 | Tile index `mt*NT + nt` issuing the command when `obs_cmd_valid` | `posedge aclk` | Valid on every `obs_cmd_valid` | `CHK_CMD_TILE` |
| `obs_cmd_addr` | 32 | Command base byte address (8-byte aligned) when `obs_cmd_valid` | `posedge aclk` | Valid on every `obs_cmd_valid` | `CHK_CMD_ADDR`, `P_CMD_MAX512` (P65) |
| `obs_cmd_bytes` | 12 | Command byte length (`1..512`, 8-byte aligned; 12-bit wide to expose >512 B faults) | `posedge aclk` | Valid on every `obs_cmd_valid` | `CHK_CMD_BYTES`, `P_CMD_MAX512` (P65) |
| `obs_write_c_active` | 1 | Level: high across the entire active `WRITE_C` emission of a row (all commands + AW/W/B) | `posedge aclk` | High on every `obs_cmd_valid` and `awvalid` in legal PK jobs | `P_WR_IN_WRITE_C` (P70) |
| `obs_write_c_silent` | 1 | Level: high during silent `WRITE_C` actions (zero HP0 commands/AWs) | `posedge aclk` | `>= 1` cycle per legal PK job with non-emitting tiles | `P_SILENT_WC_NO_AW` (P62), `SVA_UNEXERCISED` |
| `obs_scratch_we` | 1 | Level/pulse: any internal scratchpad A/B/C write enable | `posedge aclk` | Must be `0` throughout every rejected job | `CHK_REJECT_QUIET`, `P_REJECT_NO_SCRATCH` (P68) |
| `obs_action_step` | 1 | 1-cycle active-high pulse on every logical action retirement | `posedge aclk` | Exactly `exp_actions = MT*NT*(3*Q+2)` (up to `65,536`); `0` on reject | `CHK_ACTION_COUNT`, `CHK_REJECT_QUIET`, `P_ACTION_MONOTONIC` (P67) |
| `obs_action_idx` | 17 | Zero-based retired action index `0..exp_actions-1` (17-bit safe for 65,536 endpoint) | `posedge aclk` | Monotonic `0..exp_actions-1` on `obs_action_step` | `P_ACTION_MONOTONIC` (P67), `CHK_ACTION_SEQ` |
| `obs_action_kind` | 3 | Retired action kind: `0=READ_A`, `1=READ_B`, `2=COMPUTE`, `3=COLLECT`, `4=WRITE_C` | `posedge aclk` | Exact `(3Q+2)` pattern per tile on `obs_action_step` | `P_ACTION_MONOTONIC` (P67), `CHK_ACTION_SEQ` |
| `obs_action_tile` | 11 | Tile index `mt*NT + nt` of retired action | `posedge aclk` | Exact tile outer order on `obs_action_step` | `P_ACTION_MONOTONIC` (P67), `CHK_ACTION_SEQ`, `P_NO_TILE_OVERLAP` (P66) |
| `obs_tile_idx` | 11 | Current controller tile index `mt*NT + nt` | `posedge aclk` | Must equal `row_emit_tile_q` continuously from `obs_emit_start` through final B of row | `P_NO_TILE_OVERLAP` (P66), `P_WR_IN_WRITE_C` (P70) |
| `obs_phase` | 2 | Active execution phase: `0=idle`, `1=validation`, `2=collect/compute`, `3=emit` | `posedge aclk` | Must reflect true phase at every AXI-Lite write handshake (no fallback!) | `CHK_ABORT_NOT_TRIGGERED`, `CHK_ABORT_WRONG_PHASE`, `CHK_RESTAGE_PHASE_*`, `CHK_ABORT_BUS_COND_NOT_OBSERVED`, `COV_MISS abort_phase_* / restage_phase_*` |
| `obs_wr_pend` | 1 | Level: internal write-pending indicator feeding `LAST_DMA_WR` counter | `posedge aclk` | Non-zero cycles (`>= hp0_wr_busy_cyc`) on every job with `exp_c_bytes > 0`; exact match to `X_LAST_WR` CSR | `CHK_WR_PEND_OBS`, `CHK_LAST_DMA_WR_EXACT`, `CHK_WR_PEND_VS_HP0` |
| `obs_done_pulse` | 1 | 1-cycle active-high pulse on job `DONE` assertion | `posedge aclk` | `1` per legal completed job | `P_DONE_AFTER_B` (P43), `P_NO_BUF_AT_DONE` (P63), `SVA_UNEXERCISED` |

---

## 5. Timestamped Clean-Build Verification Evidence

All commands were executed sequentially (strictly one simulator job at a time; Verilator C++ build with `-j 1`).

1. **Runner, Manifest & Oracle Negative Controls (`test_run_dv.py`):**
   - Command: `python -B p3/09_pool_pack/dv/tests/test_run_dv.py -v`
   - Result: `Ran 3 tests in 28.314s — OK` (14 runner scenarios including `stub_per_job_miss`, `exp_c.txt`/`guards.txt`/`campaign.txt`/`required_bins.txt` tamper vs `ORACLE_MANIFEST.md`, pre-simulator tamper `FIXTURE_HASH_MISMATCH`, and `pk_oracle.self_test_negative_controls()` including all `d79c4fe` confirmed rules).
2. **QuestaSim 10.7c Targeted Negative Controls (`test_high_controls.py`):**
   - Command: `python -B p3/09_pool_pack/dv/tests/test_high_controls.py -v`
   - Result: `Ran 8 tests in 77.380s — OK` (all 8 clean baselines with nonzero `P71`/`P72` and `P8..P10` antecedents, plus every R1 High-1..4/Medium-4 control and every R2 H1/H2/M3/READY-drop/LAST_DMA_WR reviewer probe and independent variant).
3. **Clean-Build `smoke` Stub Sanity (`questa` + `verilator` sequential):**
   - Command: `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign smoke --build-dir <build>/clean_r2_smoke --timeout 180`
   - Oracle rehash: `aggregate b51fbe5b402b243696ced57378a3df9e84ad62fdee6fbb4912c064a421af30ac MATCH (rehashed on disk)`
   - QuestaSim 10.7c compile `[2026-12-02T12:46:15+07:00 .. 2026-12-02T12:46:15+07:00]`: `OK` (`Errors: 0, Warnings: 0`)
   - QuestaSim 10.7c matrix `[2026-12-02T12:46:15+07:00 .. 2026-12-02T12:46:25+07:00]`: 4/4 `EXPECTED_STUB_FAIL exit=0` (`jobs=2 job_fail=3 sb_err=65 sva_fail=15 sva_unexercised=44/47 cov=0/82`)
   - WSL Verilator 5.032 compile (`-j 1`) `[2026-12-02T12:46:25+07:00 .. 2026-12-02T12:47:26+07:00]`: `OK`
   - WSL Verilator 5.032 matrix `[2026-12-02T12:47:26+07:00 .. 2026-12-02T12:47:28+07:00]`: 4/4 `EXPECTED_STUB_FAIL exit=0` (`jobs=2 job_fail=3 sb_err=65 sva_fail=15 sva_unexercised=44/47 cov=0/82`)
   - Summary: `SUMMARY dut=stub runs=8 unexpected=0` (exact integer parity across both simulators).
4. **Clean-Build `full` Stub Sanity (`addr_c_after_b_adj`, `questa` + `verilator` sequential):**
   - Command: `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign full --stub-case addr_c_after_b_adj --build-dir <build>/clean_r2_full --timeout 180`
   - Oracle rehash (148 jobs incl. `env_max_actions_65536`): `aggregate c9da3af059237e9996fadec577d718cbfa7ebc4edcab346febb7876df8f1a73e MATCH (rehashed on disk)`
   - QuestaSim 10.7c compile `[2026-12-02T12:47:55+07:00 .. 2026-12-02T12:47:55+07:00]`: `OK`
   - QuestaSim 10.7c matrix `[2026-12-02T12:47:55+07:00 .. 2026-12-02T12:48:05+07:00]`: 4/4 `EXPECTED_STUB_FAIL exit=0` (`jobs=1 job_fail=2 sb_err=71 sva_fail=13 sva_unexercised=44/47 cov=0/83`)
   - WSL Verilator 5.032 compile (`-j 1`) `[2026-12-02T12:48:06+07:00 .. 2026-12-02T12:49:08+07:00]`: `OK`
   - WSL Verilator 5.032 matrix `[2026-12-02T12:49:08+07:00 .. 2026-12-02T12:49:10+07:00]`: 4/4 `EXPECTED_STUB_FAIL exit=0` (`jobs=1 job_fail=2 sb_err=71 sva_fail=13 sva_unexercised=44/47 cov=0/83`)
   - Summary: `SUMMARY dut=stub runs=8 unexpected=0` (exact integer parity across both simulators).

---

## 6. NOT_RUN Items & Remaining Open Decisions

- **NOT_RUN in Part 1 (deferred to Part 2 / Part 3 by Gate C plan):**
  - Real pinned C2 RTL simulation (`--dut rtl`, `smoke` 116 jobs and `full` 148 jobs across ideal + 3 backpressure seeds in both QuestaSim 10.7c and WSL Verilator 5.032).
  - Part 2 RTL adapter binding of all `obs_*` ports in Section 4 (with row-buffer RAM reset poisoning).
  - Automated Yosys + M01..M24 RTL mutation campaign (`MUTATION_PLAN.md`, >= 85% kill score per requirement).
  - Bare-metal firmware/driver (`PK-S-01..03`), Vivado C-D11 ceilings, and ZedBoard C-D10 hardware parity (`PK-P-01`).
- **Remaining Open Item (1):**
  - **P22 (`P_B_STABLE`) / P45 (`P_R_STABLE`) antecedent exemption — pending lead sign-off:** Both properties remain active and checked in `pk_props.sv`, and are now backed by always-on mandatory `P71 P_B_READY_ON_VALID` and `P72 P_R_READY_ON_VALID` (proving `bready`/`rready` never drop while `bvalid`/`rvalid` is asserted during active jobs, verified with READY-drop negative controls). Formal exemption of `P22`/`P45` zero-antecedent counts awaits lead approval.
