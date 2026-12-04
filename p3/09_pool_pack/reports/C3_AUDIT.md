# Audit of the C3 check changes made after RTL access

Scope: `git diff 3e20666 e3f6560 -- p3/09_pool_pack`, judged against `SPEC.md` and the lead's rows in `GATE_C_DECISIONS.md`. Nothing in the suite or the RTL was changed. All line numbers are at `e3f6560`.

## Verdict

**The changes to existing checks are sound, with conditions. No check was bent to accept RTL behavior outside the SPEC and the lead's rows.** P67 admits exactly the lead's exception, the PK-B-02 correction is proven, and the validation-phase bound holds.

**The suite is not ready to support qualification.**

- The production RTL breaks the strict PK-F-02 deadline under legal read stalls, and no campaign run performed here reaches that stimulus (A1).
- The endpoint and fault-recovery acceptance rules exist only in untracked code (A2).
- Overlap has no witness, so a ping-pong build without it has the same verdict (A3).
- Two non-equivalent requirement faults survive the full smoke run (A4, A5).

A2 and A8 are the two places where the post-access changes reduced evidence or redundancy. A4 and A5 were present at the freeze.

## Findings

### High

**A1. The production RTL can retire a background COMPUTE on the same edge as the next COMPUTE launch. PK-F-02.**

- SPEC: the background COMPUTE "must retire before the next COMPUTE launches". `OBSERVATION_CONTRACT.md` makes the same edge a violation, and `pk_props.sv:242` enforces it.
- Cause: if the background compute finishes on the edge where READ_B retires (`fg_advance`), its retirement is deferred through `bg_pending_q` (`npu_controller.sv:85-88,106`). `bg_busy_q` has already cleared (`:121`) and launch eligibility tests only `!bg_busy_q` (`:67`), so the next COMPUTE launches on the deferred retirement edge.
- Reproduction: ping-pong Questa, unmodified RTL, `+ONLY_JOB=cross_pk1_wg0_vgu1_d21 +CHECK_BIND`, with a scratch testbench that holds RVALID low for N cycles after each background launch (legal AXI). At N=58 all 10 background retirements collide, the first at index 2, cycle 1469. Diagnostics: `CHK_ACTION_SEQ` 95 and P67 95 (most cascade from the frozen monitor state), `CHK_ACTION_PENDING_AT_DONE` 1. Every other N from 20 to 91 gave no collision in this job. There was no `CHK_C_DATA`. `CHK_DIFF_C` appears at every N because its reference job is not run under `ONLY_JOB`.
- Suite gap: 18 extra randomized smoke runs (seeds 4 to 21) had no action error. Zero SVA failures in the reported matrix therefore do not show that the deadline holds.
- Action: the lead decides between gating the launch on `!bg_pending_q` and accepting the coincident edge by a decision row. Add a required same-edge stimulus either way. Do not relax P67 without that row.

### Medium

**A2. Acceptance rules for the endpoint and for fault recovery are untracked, and endpoint evidence was reduced.** VERIFICATION C3 campaign, PK-T-03, PK-R-01/02.

- `pk_tb_top.sv:1546-1597`: with `SEPARATE_MAX_ACTIONS` the testbench can print `C3_RESULT PASS` for 163 jobs without the endpoint. The tracked runner is safe: `run_dv.py` never passes the plusarg and rejects 163 jobs as `BAD_MARKER` (and 98 bins as `COVERAGE_MISS`). The reported matrix was produced by `obj_dir/c3-p2-fix2/matrix.py`, which is not tracked, so only that script combines shard and endpoint.
- `FAULT_RECOVERY` (`:1519,1553-1559`): no tracked code checks "exactly one SVA failure, `P_B_ID_MATCH`". The testbench always ends in FAIL for this run. The reproduced run had exactly one P35 failure and no scoreboard error.
- The endpoint went from every Full run to ideal seed 1, once per simulator and bank. It has no randomized backpressure evidence. `C3_PART2_R2.md` discloses the split but also says that there are no reductions.
- Action: track the combining runner with exact identity checks, and either run the endpoint under backpressure seeds or obtain a lead row.

**A3. No required witness for ping-pong overlap. PK-F-02 (lead row: preserve the existing ping-pong behavior).** P67 (`pk_props.sv:226-249`) permits overlap and never requires it. Mutant: `npu_top` with `ENABLE_PINGPONG=0` under the ping-pong define. It has 0 background retirements in smoke, against 692 in the baseline, and an identical verdict (97/98 bins, zero SVA failures, the same four baseline errors). The exception logic is then vacuous and unreported. Action: required bins for a READ_A pass and a READ_B pass in ping-pong, and an expectation of zero in single bank.

**A4. Abort during a multi-command row is never exercised. PK-R-01.** Every soft-reset fixture that aborts in emission (`abort_mid_emit`, `abort_emit_*`) has 256-byte rows, so one command per row. Mutant: remove the abort gates at `npu_pool_pack.sv:96,147,153`. The complete smoke run gives the baseline verdict. With `abort_after_aw=1, abort_phase=3` on a scratch copy of `env_multicmd_4x40_n32`, the unmodified RTL passes and the mutant fails with `CHK_ABORT_NEW_EMISSION` and P41 (BP 0 and 1). The check works; the stimulus is missing, and was missing at the freeze.

**A5. PK_STS clear at accepted START is never exercised. PK-I-02.** After each rejected job the testbench soft-resets (`pk_tb_top.sv:1292-1296`), which clears the register by the recovery path. Mutant: drop the clear at `npu_csr.sv:382`. Smoke gives the baseline verdict. With that soft reset and its check removed in a scratch testbench (IRQ acknowledge only), the unmodified RTL stays clean and the mutant fails with `CHK_DONE_PK_REASON` 4 times. Present at the freeze.

**A6. The adapter samples main-CSR effects one clock after the point of effect. PK-I-02, PK-R-01.** `pk_dut_adapter.sv:260` uses `subsystem.csr_ready`, which is the registered response (`npu_platform_wrapper.sv:65,74-82`). The core consumes the write in the preceding cycle. Evidence: the START write is reported at cycle 1243 with phase 1, although START is accepted in IDLE at 1242. Extension writes (`ext_apply`) are exact.

- Soft reset and isolation are registered, so the reported cycle is the first cycle in which they are active. The default mid-RMW offset 2 is inside the RMW at either sample, so that credit is valid. Offset 1 is credited although the isolation write was consumed before the RMW began. A busy START is checked only for a nonzero phase.
- `abort_effective_seen` is set one clock later again, so `CHK_ABORT_NEW_EMISSION` is blind in the first active cycle.
- Action: tap `mmio_pend_q` with `core_csr_ready`, or document the post-effect sample.

**A7. The "independent" WRITE_C level is a copy of the emission state. PK-F-02, OBSERVATION_CONTRACT row 3.** `pk_dut_adapter.sv:229` defines `obs_write_c_active` as `POOL.emit_w || obs_emit_start`. A pool command can be valid only while `emit_w` is true, so the WRITE_C term of P70 (`pk_props.sv:414-417`) is a tautology for commands and weak for AW. `obs_write_c_silent` comes from the same handshake. The tile comparison, P66 and the retirement checks remain real. Action: bind the controller stage for this level.

### Low

**A8. The scoreboard lost its independent action model.** `pk_tb_top.sv:465-473` reads `u_props.act_ok`, `act_actual_tile` and `act_actual_kind`. At the freeze it computed its own expectation from `action_step_cnt`. One error in the monitor now defeats both `CHK_ACTION_SEQ` and P67, and `CHK_RETIRE_BEFORE_ROW_B` and `CHK_SILENT_RETIREMENT` classify the stage from the observed index. `CHK_ACTION_COUNT`, `CHK_ACTIONS` and the launch counts stay independent. P67 itself was found exact (below).

**A9. Derived taps.** `obs_hold_valid` (`pk_dut_adapter.sv:200-201`) is column parity with a padding mask, and no hold-valid register is observed. The mask keeps P57 from failing on a partial last tile. `obs_action_kind` for a background retirement is the constant COMPUTE, and its tile and index are the values sampled at launch. `obs_col_we` (`:194`) is masked unless VGU or fixed mode is captured, so the collector term of P68 is inactive for PK-on raw rejects, where the launch and bus checks still apply. `obs_buf_rslot/raddr` are request registers and not the RAM pins; the returned data is compared.

**A10. P67 checks launch deadlines only for a background COMPUTE.** A COMPUTE launched before its own READ_B retires, or a COLLECT launched before the final foreground COMPUTE retires, is not diagnosed by P67. PK-F-02 states only the background deadline, so this is not a weakening.

**A11. Fault classification has no explicit negative on normal jobs.** P71/P72 are masked while `obs_protocol_fault` is set (`pk_dut_adapter.sv:268`, `pk_tb_top.sv:171`), and nothing asserts it clear in a normal job. A real fault drives HOLD with the error IRQ and fails normal completion, and P22, P35 and P45 are never masked, so errors are not hidden (by inspection). A direct zero check would make this explicit.

**A12. Documentation and change-table gaps.**

- The `C3_PART2_R2.md` table omits the loss of the second action model (A8), the new `CHK_ISO_RECOVERY_ACK` on every isolation, the launch terms in `CHK_REJECT_QUIET`, the added terms in `CHK_OBS_UNKNOWN`, and the renamed free-text diagnostics. Apart from A8 these strengthen checks or are neutral. No other check change in the diff is missing from the table.
- `COVERAGE.md:24` counts 24 write properties including P71. `COVERAGE.md:24-25` and `pk_props.sv:120-121,418` call the approved P22/P45 exemption pending. The bin count in the `COVERAGE.md` text still says 82.
- The validation-phase exclusion and its guard assertion are not in the tree, and no row for it is in `GATE_C_DECISIONS.md`. The four validation diagnostics correctly still fail.
- A `FAULT_RECOVERY` run credits bins. They must not count toward a campaign.

## Points asked

| Point | Result |
|---|---|
| P67 exactness | Sound. An exhaustive state search of a host transcription of `pk_props.sv:217-273`, over arbitrary step, launch and retire combinations, accepted exactly the permitted orders: Q=2 one tile 3, Q=3 one tile 9, Q=2 two tiles 9, single-bank Q=3 one. An overlap core built under the single-bank define fails with 4,912 `CHK_ACTION_SEQ` and P67. Same-edge retirement and launch is rejected. |
| PK-B-02 peak | Proven. An interior boundary is b = 2·py·Wout. With Wout = 2w, b mod 8 = 4·(py·w mod 2), so some interior py splits a tile exactly when Hout >= 4 and w is odd (py=1 suffices). Lanes 4 to 7 then hold two complete even-row pairs. The row pair after b adds at least 2·Wout >= 16 positions, so a split tile is always full and a partial last tile never matters. The old row cannot emit until that tile's WRITE_C at nt = NT−1, so both slots are live. With w even every boundary is a tile edge and the old row emits first, including Wout not a multiple of 8 (4×12). An independent event model gave 0 mismatches over all 2,880 shape × NT cases. The 27 changed frozen Full fixtures differ only in `exp_peak_slots` and the peak bin. |
| Write retirement with BID | Strengthened. A wrong BID never advances `write_acked_end`, and P35 still fires. Masking BID in the boundary gives `CHK_FAULT_HOLD_NOT_OBSERVED` and `CHK_RETIRE_BEFORE_ROW_B`. |
| Fault classification | Does not hide errors (A11). |
| FAULT_RECOVERY | Reproduced: one P35 failure only, recovery and replay clean. Acceptance rule untracked (A2). |
| Fixed-MNIST mask | Only in the separate review oracle (2 jobs per campaign, not changed by this diff). The live testbench compares the fixture bytes, the collector words and the reference/bad-geometry pair. The adapter change adds collector observation there. |
| AWREADY hold | Legal: READY may stay low while VALID is held. It is released after the restage sequence and on loop exit. P20 stays enabled. Credit uses the extension-write phase at the issue cycle. |
| Scheduled isolation | Legal. The schedule only starts the write; credit requires observed RMW and COLLECT at the reported CSR event. Offsets 0 and 4 fail and 1 to 3 pass, as reported. The sample is one clock late (A6); offset 2 is valid. |
| Uncapped counter | Sound. `sb_err` was already uncapped. Every error is counted by its first token, and only the detail lines are capped. |
| SEPARATE_MAX_ACTIONS | The tracked runner cannot pass Full without the endpoint. A raw testbench PASS can (A2). |
| Digests, bins, antecedents | Smoke and Full regenerate to the published digests and rehash on disk. All 83 frozen Full bins and 148 frozen jobs are kept; the 16 cross jobs and bins are the only additions. `required()` in `pk_props.sv` is unchanged. P67's antecedent was widened from retirements to launch and retirement events. |
| HP0 write properties 24 then 23 | Counting rule, no loss. 24 included P71. 23 is P20-P43 less P22, all exercised without failure in the reproduced smoke run. |
| Validation bound | **Holds.** START is accepted at 1242 and the last validation state is 1246. The earliest bridge capture after the START B handshake (1244) is 1245. An extension write then needs `ST_REQ` (1246), `ctrl_req_q` (1247) and the command FIFO, so it issues at 1248 or later (the author's probe gave 1249; the campaign driver 1250). A main-CSR staging write, including the C base, reaches the core at 1247. The author's argument does not cover that path and its margin is **one cycle**. AW/W cannot be pre-buffered because both READY signals are low outside IDLE, only one request is outstanding, and no bus stall lengthens the validation states. Without PK and WG there are only two. The guard must cover both write paths. |

## Reproduction

`git archive e3f6560` extraction, QuestaSim 10.7c, one simulator job of this audit at a time. Scratch is in ignored `obj_dir/c3-audit`.

| Run | Result |
|---|---|
| `pk_oracle.py --check`, smoke and Full; on-disk rehash; `compare_manifest.py` | Published digests matched; 132 and 164 descriptors, 0 mismatches, 2 fixed-mode masks each |
| `test_high_controls.py`; `test_run_dv.py` | 12 tests OK; 3 tests OK |
| Smoke: ping-pong ideal seed 1 and randomized seeds 2, 4-21; single bank randomized seed 2 | 97/98 bins, zero SVA failures, zero unexercised, only the four validation diagnostics |
| Full shard (163 jobs), ping-pong ideal seed 1 | 97/98, the same four diagnostics |
| `env_max_actions_65536`, ping-pong ideal seed 1 | PASS, zero errors |
| `restage_val`, `abort_iso_mid` offsets 0-4, `FAULT_RECOVERY` | As reported |

Seeded faults ran on scratch RTL copies in Questa, ideal seed 1, over the smoke campaign unless stated. The four baseline diagnostics are excluded.

| Seeded fault | Named diagnostic | Result |
|---|---|---|
| Background retirement held to the next launch (ordering) | `CHK_ACTION_SEQ` 5,038, P67 | Killed |
| Index skips at background launch (ordering) | `CHK_ACTION_SEQ` 4,876, `CHK_SILENT_RETIREMENT` | Killed |
| Overlap core under the single-bank define (ordering) | `CHK_ACTION_SEQ` 4,912, P67 | Killed |
| Slot forced to 0 (slots) | `CHK_BUF_ADDR`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, P60 | Killed |
| Row completes at every nt (slots) | `CHK_EMIT_TILE`, `CHK_PEAK_SLOTS_EXCEEDED`, P61 | Killed |
| BID forced good (BID), `FAULT_RECOVERY` | `CHK_FAULT_HOLD_NOT_OBSERVED`, `CHK_RETIRE_BEFORE_ROW_B` | Killed |
| Response synthesized before HP0 B | `CHK_FINAL_B_CAUSAL`, `CHK_RETIRE_BEFORE_ROW_B`, P43 | Killed |
| Pool state not cleared on reset, recovery or START (abort) | `CHK_CMD_ADDR`, P40, P41, P63 | Killed |
| Pool abort gates removed (abort) | none in smoke; `CHK_ABORT_NEW_EMISSION` with the A4 stimulus | **Survived** |
| Live pool width (CSR capture) | `CHK_BUF_ADDR`, `CHK_CMD_TILE`, `CHK_GUARD` | Killed |
| Live pk_en (CSR capture) | `CHK_BUF_COUNT`, `CHK_C_BYTES` | Killed |
| PK_STS not cleared at START (CSR) | none in smoke; `CHK_DONE_PK_REASON` with the A5 stimulus | **Survived** |
| Write-pending held through response delivery | `CHK_STORE_INTERVAL` 71 | Killed |
| Overlap removed in ping-pong | none | **Survived** (A3) |

One further mutant (changed overlap eligibility) was discarded. An inherited RTL assertion flooded the log until the run exceeded its time limit, so it gives no result.

NOT_RUN: Verilator, the full 48-cell matrix, single-bank endpoint and fault recovery, requirement-level mutation scoring, board and JTAG.

## Required before qualification

1. Lead disposition of A1, with a required same-edge stimulus.
2. Overlap bins (A3), a multi-command abort fixture (A4) and a START-clear fixture (A5), with refrozen digests.
3. A tracked runner for the endpoint and fault runs, and randomized endpoint evidence or a lead row (A2).
4. Corrected main-CSR and WRITE_C taps (A6, A7).
5. A recorded lead row for the validation exclusion and a guard covering extension and main-CSR writes.
