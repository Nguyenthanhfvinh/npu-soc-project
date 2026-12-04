# Pool and pack mutation plan

Target: **>= 85% mutation kill score per signed-off PK requirement** (matching `VERIFICATION.md` §C3 campaign and gates).

## Execution protocol (Part 2, against pinned C2 RTL)

1. Establish a clean baseline pass on the unmodified pinned C2 RTL across both QuestaSim 10.7c and WSL Verilator 5.032 (ideal + 3 randomized backpressure seeds, every frozen `smoke` and `full` bin for the selected bank, 0 SVA failures, 0 unexercised required antecedents).
2. Inject one isolated mutation per build (automated Yosys/RTL mutant generation supplemented by the targeted architectural mutants below; no trivial/padded mutants).
3. Run the frozen `smoke` campaign (or `full` if a mutant survives `smoke`) with the immutable vectors and identical seeds, using one simulator job at a time.
4. Classify each mutant as **KILLED** (targeted scoreboard error or SVA failure), **SURVIVED** (clean PASS — requires new directed vector or assertion), **EQUIVALENT** (proven functionally indistinguishable, e.g., `E01` swapping adjacent lanes `(2j, 2j+1)` inside a horizontal pair — requires human sign-off), or **UNRESOLVED** (compile failure or indeterminate timeout requiring triage).
5. Retain the first failing job name, seed, diagnostic log, and waveform for every killed mutant; report killed/survived/equivalent/unresolved counts per requirement ID.

The tracked execution list is [mutation_cases.py](adapter/mutation_cases.py).
Each ID in its `CASES` is a distinct build and ledger entry. Variant suffixes
identify the individual changes within each family. The compound reset
omission and forced WAIT probe remain diagnostic controls outside the
denominator. A candidate equivalence stays in the denominator until accepted
by the lead. [mutate.py](adapter/mutate.py) consumes revision-bound matrix and
READY ledgers and scores only completed replays with named diagnostics.

## Architectural RTL mutants (covering PK-T, PK-O, PK-B, PK-L, PK-F, PK-I, PK-V, PK-R, PK-P)

All six mandatory negative controls from `VERIFICATION.md` are listed first (M01–M06), followed by requirement-complete mutations (M07–M27):

| ID | Mutation description | Target REQ-IDs | Expected killer (check / SVA) | First witness job |
|---|---|---|---|---|
| M01 | **Unsigned compare** in `hmax8` or `vmax8` (mandatory control) | PK-O-02, PK-T-02 | `CHK_C_DATA`, `CHK_BUF_DATA` | `env_min_2x8_n8_none`, `dir_win*_none` |
| M02 | **Single row-buffer slot** instead of two slots (`slot = 0`, mandatory control) | PK-B-02, PK-T-03 | `P_SLOT_NO_OVERWRITE` (P60), `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `CHK_PEAK_SLOTS_1_NOT_OBSERVED`, `CHK_C_DATA` | `env_strad_4x12_n24_none`, `env_strad_6x10_n32_mt4` |
| M03 | **Emit at every `nt`** instead of only `nt = NT-1` (mandatory control) | PK-B-04, PK-F-02 | `P_EMIT_LAST_NT` (P61), `CHK_EMIT_TILE`, `CHK_EMIT_COUNT`, `CHK_C_WRITE_ONCE` | `env_cifar_p1_32x32_n16` (`NT=2`) |
| M04 | **Off-by-one pooled row address** (`+8` or wrong row stride, mandatory control) | PK-L-01, PK-F-01 | `P_AW_PK_CONTIGUOUS` (P41), `CHK_CMD_ADDR`, `CHK_GUARD` | `env_min_2x8_n8_relu` |
| M05 | **Missing slot ownership / hold invalidation on reset or abort** (mandatory control) | PK-R-02, PK-R-01 | `P_POOL_RESET_CLEAR` (P76), `P_POOL_RECOVERY_CLEAR` (P77), `P_POOL_START_CLEAR` (P78), `CHK_C_DATA`, `P_SLOT_NO_OVERWRITE` (P60), `P_HOLD_EMPTY_END` (P57) | `abort_mid_collect` -> `after_abort_collect`, `b2b_pat_a` -> `b2b_pat_b_comp` |
| M06 | **Lost final B response wait** (assert DONE before final B handshake, mandatory control) | PK-F-03 | `P_DONE_AFTER_B` (P43), `CHK_FINAL_B_CAUSAL`, `CHK_WR_B_BALANCE` | `final_b_delayed` |

M05 has five directed cause/timing controls and two state-retention probes.
The combined omission is a stress control and does not add a second
denominator entry for either individual omission.

| Control | Scratch RTL change | Requirement | Expected named diagnostic | Witness |
|---|---|---|---|---|
| M05a | Omit pool clear for reset completion only | PK-R-02, PK-R-01 | `P_POOL_RESET_CLEAR` | `abort_mid_collect` and other dirty soft resets |
| M05b | Omit pool clear for recovery acknowledgement only | PK-R-02, PK-R-01 | `P_POOL_RECOVERY_CLEAR` | `idle_recover_dirty_hold` |
| M05c | Omit both acknowledgement clears | PK-R-02, PK-R-01 | Both P76 and P77 | Both dirty witnesses above |
| M05d | Omit pool clear on accepted START, keep reset and recovery clears | PK-R-02 | `P_POOL_START_CLEAR` | Consecutive PK jobs with retained physical hold data |
| M05e | Defer pool clear one clock after reset acknowledgement | PK-R-02, PK-R-01 | `P_POOL_RESET_CLEAR` | A dirty soft reset, sampled before the delayed edge commits |
| M05f | Retain captured PK geometry when CSR enters IDLE | PK-R-02 | `CHK_RESET_CAPTURED_GEOMETRY`, `CHK_RECOVERY_CAPTURED_GEOMETRY` | Abort and isolation recovery status readbacks |
| M05g | Reset or recover the pool with the emission FSM still in WAIT | PK-R-02 | `P_POOL_RESET_CLEAR`, `P_POOL_RECOVERY_CLEAR` | Acknowledged reset and recovery |

Other planned architectural mutants continue below.

| ID | Mutation description | Target REQ-IDs | Expected killer (check / SVA) | First witness job |
|---|---|---|---|---|
| M07 | Drop one corner of the 2x2 window (`(0,0)`, `(0,1)`, `(1,0)`, or `(1,1)` omitted) | PK-T-02 | `CHK_C_DATA`, `CHK_BUF_DATA` | `dir_win00`, `dir_win01`, `dir_win10`, `dir_win11` |
| M08 | **Wrong rounding/clamp order or premature INT8 truncation before requant** (Note: pure monotone pool-before-requant with identical arithmetic is algebraically equal by `VGU-Q-11` and is distinguished at the collector-to-pool INT8 tap via `obs_col_*` / `CHK_COL_DATA` + structural tap inspection; non-monotone rounding/truncation variants fail `CHK_C_DATA` directly) | PK-O-01, PK-T-01 | `CHK_COL_DATA`, `CHK_C_DATA` | `dir_rounding_ties_none`, `dir_rounding_ties_relu` |
| M09 | Tap raw/misaligned collector byte lane or drop per-channel VGU bias before pool input | PK-T-01 | `CHK_COL_DATA`, `CHK_COL_COORD`, `CHK_C_DATA` | `env_min_2x8_n8_relu`, `wg_strad_4x12_n24_d2off` |
| M10 | Omit row-wrap carry on `ow0 + 8 >= Wout` across M tiles | PK-B-02, PK-T-03 | `CHK_C_DATA`, `CHK_BUF_ADDR` | `env_strad_4x12_n24_none`, `env_mnist_26x26_n8_mt4` |
| M11 | Allow padded GEMM rows (`r >= M`) into horizontal/vertical pool stage | PK-B-03 | `P_HOLD_EMPTY_END` (P57), `CHK_BUF_EXTRA`, `CHK_C_DATA` | `env_strad_6x10_n32_mt4`, `dir_all_equal_none` |
| M12 | Truncate row-buffer address width (7 bits instead of 8 bits, wrapping at word 128) | PK-B-02, PK-T-03 | `CHK_BUF_ADDR`, `CHK_EMIT_RD_SEQ`, `CHK_C_DATA` | `env_w128_h8_n32_full` (`Wp*NT = 256` words) |
| M13 | **Issue oversized >512 B command (even if DMA splits into legal bursts) or omit 4 KiB split** | PK-F-01 | `P_CMD_MAX512` (P65), `CHK_CMD_BYTES`, `CHK_CMD_SIZE`, `CHK_AW_CMD_BOUNDARY`, `P_AW_4K` (P25) | `env_multicmd_4x40_n32`, `addr_c_0xff8` |
| M14 | Drive partial or zero `WSTRB` on pooled write beats | PK-F-01, PK-L-01 | `P_W_FULL_STRB` (P30), `CHK_C_BYTES`, `CHK_C_DATA` | `env_min_2x8_n8_relu` |
| M15 | Skip/drop final or silent WRITE_C action advance, reorder actions, issue HP0 writes outside WRITE_C, or overlap WRITE_C across multi-command gaps with next tile | PK-F-02 | `P_ACTION_MONOTONIC` (P67), `P_NO_TILE_OVERLAP` (P66), `P_WR_IN_WRITE_C` (P70), `CHK_ACTIONS`, `CHK_ACTION_COUNT`, `CHK_ACTION_SEQ` | `env_multicmd_4x40_n32`, `env_cifar_p1_32x32_n16`, `env_max_actions_65536` |
| M16 | Ignore BRESP `SLVERR` on pooled write (assert DONE instead of ERROR) | PK-F-03 | `CHK_BRESP_ERR_STATUS`, `CHK_BRESP_ERR_IRQ` | `bresp_slverr` |
| M17 | Use VGU tile span (`MT*NT*64`) instead of pooled C span (`M*N/4`) in range/overlap checks | PK-V-02 | `CHK_DONE_STATUS` (false rejection) | `addr_c_aper_last`, `addr_c_before_b_pooled_fit` |
| M18 | Swap `PK_STS.reason` priority order, omit `e130f5a` bad-K precedence, or allow scratch write on reject | PK-V-01, PK-V-02 | `CHK_PK_REASON`, `P_REJECT_NO_SCRATCH` (P68), `CHK_REJECT_QUIET` | `rej_prio_*`, `rej_prio_pk3_over_badk` |
| M19 | Omit one `PK-T-04` exclusion check (e.g., accept `Wout=6`, odd `Hout`, `op=1`, `N=10`, or `cnn_int8=1`) | PK-T-04, PK-V-01 | `CHK_REJECT_STATUS`, `CHK_ERROR_CODE`, `CHK_PK_REASON` | `rej_geom_wout6`, `rej_geom_hout_odd`, `rej_op_1`, `rej_chan_n10`, `rej_mode_fixed_mnist` |
| M20 | Accept partial `WSTRB` on `PK_GEOM`, return OKAY on `0x270C`, or allow busy coeff overwrite | PK-I-01 | `P_CSR_READBACK` (P55), `CHK_CSR_*`, `CHK_BUSY_COEFF_PROTECT` | `csr_checks()`, `restage_collect` |
| M21 | Sample live `PK_GEOM`/`EXT_CTRL`, accept busy START, or drop retained staging before next START | PK-I-02 | `CHK_C_DATA`, `CHK_BUSY_START_REJECT`, `CHK_STAGE_READBACK_*` | `restage_{val,collect,emit}` + `*_consume` |
| M22 | Let staged `PK_GEOM` alter `pk_en=0` VGU, raw FC, or legacy fixed MNIST output | PK-L-03 | `CHK_C_DATA`, `CHK_C_BYTES`, `CHK_DIFF_C` | `pk_off_vgu_badgeom`, `pk_off_raw_fc`, `pk_off_fixed_mnist_badgeom` |
| M23 | Emit pooled bytes in NCHW `(n, py, px)` or tile-packed order instead of compact NHWC (breaks WG/FC consumer identity) | PK-L-02, PK-L-01 | `CHK_C_DATA`, `CHK_EMIT_RD_DATA`, `CHK_BUF_ADDR` | `env_cifar_p1_32x32_n16`, `env_cifar_p2_16x16_n32` |
| M24 | Emit full VGU tile C byte volume (`MT*NT*64`) or duplicate pooled row writes (violates 18,432 B HP0 reduction) | PK-P-01, PK-L-01 | `CHK_C_BYTES`, `CHK_C_WRITE_ONCE`, `CHK_CMD_COUNT` | `env_cifar_p1_32x32_n16`, `env_cifar_p2_16x16_n32` |
| M25 | Disable overlap in a ping-pong build | PK-F-02 | `CHK_DIRECT_OVERLAP_MISSING` | `pp_coincident_edge` |
| M26 | Remove pool abort gates during a multi-command row | PK-R-01 | `CHK_ABORT_NEW_EMISSION` | `abort_emit_multicmd` |
| M27 | Leave PK_STS latched at the next accepted START | PK-I-02 | `CHK_PK_STS_CLEAR_ON_START` | `start_clear_reject` → `start_clear_success` |
| E01 (equiv.) | Swap adjacent lanes `(2j, 2j+1)` inside a horizontal pair | — | **Equivalent by construction** (`max(a,b) == max(b,a)` per `PK-T-02`); documented exclusion | — |

## Firmware / software contract mutations (Part 2/3 host & driver qualification)

Hardware RTL simulation does not compile ARM firmware; `PK-S-01..03` are mutated at the host/driver qualification layer in Part 2/3:

| ID | Driver/firmware mutation | Target REQ-IDs | Expected killer |
|---|---|---|---|
| S01 | Omit clearing `EXT_CTRL.pk_en` before non-pooled conv/FC job | PK-S-01 | Host 82/0 self-test & 100-image intermediate tensor parity |
| S02 | Silently fall back when explicit C mode is requested on a bitstream without `PK_CAP` | PK-S-01 | Driver negative control expecting `ST_NO_PK = 18` |
| S03 | Skip uncached-to-DMA-A barrier/copy before conv3 WG or truncate 2,048 B pool2 copy before FC | PK-S-02 | Diagnostic `conv3.out` / `flatten` / `logits` bit-exact parity |
| S04 | Omit 4 KiB post-C guard poison or guard verification in diagnostic mode | PK-S-03 | Diagnostic negative control expecting `ST_DMA_GUARD` |

Part 1 runs only the inert compile-only stub and targeted TB/runner negative controls. Full Yosys + architectural mutation execution and per-requirement kill scores are Part 2 deliverables.

## R4 audit alternatives

These alternatives run separately from the historical 87-variant campaign.
The original result, including each unresolved or equivalent candidate, stays
in its denominator. PK-S scores below the hardware boundary cover register,
layout, or guard behavior only. Firmware driver mutants require software
evidence.

| ID | Fault at the observable boundary | Requirement | Named diagnostic |
|---|---|---|---|
| M15_gap_release | Release a tile after a non-final successful pool response | PK-F-02 | P_NO_TILE_OVERLAP, CHK_RETIRE_BEFORE_ROW_B, CHK_SILENT_RETIREMENT |
| M15_outside_store_with_payload | Drive HP0 with a write and valid payload during READ_B | PK-F-02 | P_WR_IN_WRITE_C, CHK_AW_RANGE |
| M20_OKAY_270c | Return OKAY at the platform boundary for 0x270C | PK-I-01 | CHK_CSR_SLVERR_WR, CHK_CSR_SLVERR_RD |
| M21_busy_launch | Pulse START from CSR on a committed busy START write | PK-I-02 | CHK_BUSY_START_REJECT, CHK_ACTION_SEQ, CHK_ACTION_COUNT, CHK_C_DATA, CHK_BUSY_START_RESP |
| M22_fixed_only | Activate pooling only in the fixed-mode bypass | PK-L-03 | CHK_C_DATA, CHK_C_BYTES, CHK_DIFF_C, CHK_DONE_STATUS |
| M03_nt1_of3 | Mark full pool output at N tile 1 when NT is 3 | PK-B-04 | CHK_EMIT_TILE, P_EMIT_LAST_NT, CHK_C_DATA, CHK_BUF_EXTRA |
| M05_recovery_retention | Retain ownership, pending emission and FSM at recovery only | PK-R-02 | P_POOL_RECOVERY_CLEAR, P_POOL_START_CLEAR |
| M28_wg_row_extra | Fetch one extra aligned beat in each WG row | PK-F-02, PK-P-01 | CHK_A_READ_BYTES, CHK_AR_RANGE |
| Y2_live_select | Model the Yosys sample's live-clear select reversal | PK-B-02 | P_SLOT_NO_OVERWRITE, CHK_PEAK_SLOTS_2_NOT_OBSERVED, CHK_C_DATA |

The archived M05 diagnostic list is retained for historical verification.
Fresh runs recognize the cause-specific P76 through P78 names. The isolated
M05_state replay diagnoses a timeout in the historical run and earns no new
score ticket.
