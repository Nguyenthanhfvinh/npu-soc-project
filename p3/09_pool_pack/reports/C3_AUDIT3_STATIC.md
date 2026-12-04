# Third audit of the C3 pool and pack DV, part A (static)

Scope: `a73f031..bad7e44`, RTL pinned at `4da1d20`. No simulator, compiler or synthesis job was run. The author's campaign was still running; its evidence was read only, at 170 to 174 of 176 mutation rows (row-by-row recomputation at 173). Line numbers are at `bad7e44`. Short file names are under `p3/09_pool_pack/dv/{adapter,oracle,tb}` or `fpga/zedboard/rtl`.

## Provisional view

No RTL defect was found, and no check was found weakened or fitted to the RTL. B2, B4, B5 and B8 are PARTIAL. The others are CLOSED, B1 with a lead question. The final verdict waits for part B, the finished ledger and the R4 report.

Open before a verdict:

1. Scores below 85 % with the tracked list: PK-B-04 1/2, PK-O-01 5/6, PK-I-01 3/4. Questa is final; Verilator still lacks `M02_pair_early`. They pass only if the lead accepts equivalences or effective replacements are scored.
2. Some listed alternatives have no effective tracked mutant (F1).
3. Supplement and resume tools are untracked (F2).
4. Lead decision on soft reset without a controller acknowledgement. It is wider than the author states (F4).

## B1 to B9

| Item | Status | Evidence |
|---|---|---|
| B1 reset clear, PK-R-01/02 | CLOSED for the mandatory control; F4 is a lead question and F5 a coverage limit | `pk_dut_adapter.sv:236-238` takes reset and recovery acknowledges from the controller and START from the CSR, not from the pool. The collector trigger (`:200`) is the collector write. Pool state appears only in the consequence and dirty witness (`:241-245`, `pk_props.sv:447-472`). Geometry is checked at `pk_tb_top.sv:1340,1366,1610`. The runner requires, for each cause, a dirty count between 1 and the antecedent count. All 48 matrix logs show dirty 7 / 1 / 58 (smoke) or 7 / 1 / 89 (full shard). M05a, b, d, e and f are killed on both engines by their named checks |
| B2 denominators | PARTIAL | N=12, both M aliases, non-final SLVERR, pk-off span and QUIESCE lock exist (`pk_oracle.py:1418-1433`). Each targeted mutant is killed in its own fixture; `M18_m16` fails only `rej_pk_m_widen_16`. Denominators are still 2 for PK-B-03, PK-B-04, PK-L-02, PK-S-01, PK-S-02 and PK-S-03. See F1 |
| B3 read volume, PK-F-02/P-01 | CLOSED; WG expectation needs S7 | Accepted R beats are counted by address and compared (`pk_tb_top.sv:1491-1496`) in every successful normal job. WG totals follow WG-F-01 (start rounded down, end rounded up, shared beat reread, no other reread; `pk_oracle.py:938-950`). `M28_a` and `M28_b` are killed on both engines, but touch trimmed Packed reads only |
| B4 tracked tools | PARTIAL | `mutate.py`, `mutation_cases.py`, `ready_controls.py` and `--verify` are tracked. Resume, supplement, Verilator peer and Yosys scripts are not (F2). Waveforms per killed mutant (`MUTATION_PLAN.md:11`) are no longer retained |
| B5 ledgers | PARTIAL | Ledgers are cleared at start and written atomically. HEAD, dirty state, source, fixture, order, bins and log hashes are bound. F3 lists fields that are not re-derived |
| B6 coincidence witness | CLOSED | Sweep of 1 to 96 over 128 background launches, credit only on the observed coincidence. All 24 ping-pong matrix runs credit it, always after stall 59 |
| B7 blocked writes | CLOSED | `staging_effect` (`pk_tb_top.sv:151`) uses the committed write (`pk_dut_adapter.sv:281`). Blocked and rejected writes have no effect, so P73 to P75 are not relaxed |
| B8 proxies | PARTIAL, documented | Hold parity and launch-captured background identity remain (`pk_dut_adapter.sv:255-270`). The physical hold register is now in the clear check. Acceptable if the lead accepts the OBSERVATION_CONTRACT wording |
| B9 text | CLOSED for RTM (59 rejects, 79 assertions) | `C3_PART2_R3.md:15,104` still shows `P73?P75`; historical and cosmetic |

## Checks not weakened, and RTL

- `fpga/` has no difference between `4da1d20` and `bad7e44`. Every production filelist entry is unchanged except the new adapter, including `p4/assertions/npu_assertions.sv`. The tracked pin test (`qualification_evidence.py:33`) covers `fpga/zedboard/rtl` only; extend it or state this.
- P76 was split into three stronger checks. No check or required bin was removed. `pp_coincident_edge` moved from 4x10 to 8x32; other straddling shapes remain.
- The broadcast correction in `bad7e44` followed an RTL observation, so I checked it separately. PROFILE.md lines 38 and 79 say that broadcast shares the address and hardware reads the strip for each N tile. PK-F-02 has one READ_A per chunk and tile. The value follows from the contract and is not fitted.
- Failing job sets are identical between engines for every mutant recorded on both, except the two that stop the DUT (`M05_state`, `M15_outside_store`). A stale binary would very likely break this. The 88 Questa sources are distinct.

## Findings

**F1 (medium). Not one score per alternative: MUTATION_PLAN M15, M20, M21, M22.**

- M15 "overlap across multi-command gaps" exists only as the untracked `M15_gap_release`. The tracked form of "writes outside WRITE_C" is an invalid probe.
- M20 "OKAY on 0x270C": the tracked edit is unreachable.
- M21 "accept busy START": `M21` (`mutation_cases.py:67`) removes only the reject bit. No variant lets a busy START launch.
- M22 fixed mode: `M22` (`mutation_cases.py:69`) changes all modes at once. The fixed-only form is an untracked supplement.
- PK-S-01 to PK-S-03 are scored with RTL edits, although the plan assigns them to S01 to S04 at driver level. These scores are not software contract evidence.
- PK-B-04 becomes 1/1 if `M02_pair_early` is excluded, which is the original B2 defect. Add at least completion at nt=1 when NT=3, which the second audit killed.
- The M05 entry (`mutation_cases.py:24`) still names `P_POOL_CLEAR`, which no longer exists. It is killed by `CHK_C_DATA` in two jobs.

The arithmetic is right. `mutate.py:179-180` divides KILLED by all results, so SURVIVED, UNRESOLVED and COMPILE_FAIL count as not killed. Equivalence candidates stay in the denominator. `STRESS_ONLY` removes two killed variants, which is conservative.

**F2 (medium). Untracked scoring.** The draft report tool prints "extended scores" that include supplement rows, and the supplement script has no verifier. If R4 gates on them, move the variants into `CASES`. Retained survivors still matter: PK-I-01 would be 4/5 (80 %), and PK-B-02 with a surviving `Y2_live_select` 3/4 (75 %).

**F3 (low). Fields not re-derived.** Pure Python controls on small copies:

| Control | Result |
|---|---|
| Partial, duplicate, stale HEAD, dirty, foreign revision, wrong source, wrong fixture, flipped result, edited log, log outside the evidence directory | REJECT (10 of 10) |
| Verilator `M05_state` row (exit 124, no marker) rewritten to exit 0, FAIL marker, KILLED | ACCEPT |
| Row pointing at another mutant's log with the same diagnostics | ACCEPT |
| Wrong `mutant_sha256` | ACCEPT |
| COMPILE_FAIL row with empty requirements, which leaves the denominator (`mutate.py` continues before the requirements check) | ACCEPT |
| `evidence()` with a Questa log for a Verilator ticket, or with the marker line removed from the log text | PASS, because marker, exit and engine come from the row |

Action: re-derive markers from the log, require the log path to name engine, bank and ID, recompute `mutant_sha256`, and compare requirements before the compile-fail exit. These gaps need an edited or misassembled ledger. I found no such case: over 60 matrix and 173 mutation rows there were no differences in log hashes, markers, engine or log path, and every `mutant_sha256` equals my regeneration.

Verification requires HEAD to equal `bad7e44`. After the R4 report is committed, `--verify` works only in a checkout of `bad7e44`. R4 should say so.

**F4 (lead question, PK-R-02). Soft reset without an engine acknowledgement.** The author reports IDLE only. `npu_csr.sv:297-303` takes the same path from DONE and ERROR. After a write error on a non-final command, `npu_pool_pack.sv:151-155` leaves `pend_q` and `live_q` set. SOFT_RESET in ERROR then enters IDLE with pending emission and slot ownership still set until the next START. START clears them, so no output is wrong, but the clause reads "on reset/recovery and before reuse". The lead should decide IDLE, DONE and ERROR together. P76 also excludes a reset acknowledge while isolation is requested (`pk_dut_adapter.sv:236`); recovery is then checked by P77.

**F5 (low). The dirty witness is per cause, not per field.** For recovery, the one credited dirty event is consistent with `idle_recover_dirty_hold`, which leaves the hold register and coordinates set, but not `pend_q`, `live_q` or an active FSM. A clear that omits those on recovery only is not shown to be killed (S6).

**F6 (low). Replay timeout.** Tracked mutant replays use 300 s (`mutate.py:75`) and the matrix 600 s. That turns a detected Verilator mutant into UNRESOLVED.

## Variants not killed

| Variant | Judgement | Basis |
|---|---|---|
| M08_wide_sum (SURVIVED on both) | Equivalent for legal inputs. **Question for the lead** on the structural clause | K ≤ 4,096 is enforced (`npu_csr.sv:100`), so the accumulator magnitude is at most 4096·16384 = 67,108,864. With bias magnitude ≤ 2^30 the sum is at most 1,140,850,688, below 2^31. The claim is right. VGU-Q-06, imported by PK-T-01, also says the sum is "formed exactly in ≥ 33 bits; it never wraps". A 32-bit sum meets "never wraps" and breaks the literal width. RTL does not reject larger biases (`npu_csr.sv:101-115`), although VGU-Q-13 says out-of-contract inputs are rejected; the VGU qualification records this as O-02. No scalar in the VGU `directed.json` has acc + bias outside 32 bits. Options: accept equivalence, add a structural check, or approve an out-of-range vector |
| M20_unmapped (SURVIVED on both) | **Equivalent**, wrong edit site | `zedboard_npu_subsys.sv:106-115`: 0x70C is not in `ctrl_sel`, so `ctrl_req` stays 0 and the generated block never issues that address. The wrapper gives SLVERR (`:431,448`). No suite hole: 0x270C, 0x2710, 0x27FC and 0x26FC are tested for read and write (`pk_tb_top.sv:948-954`). Score the wrapper edit instead (S1) |
| M02_pair_early (Questa SURVIVED, Verilator pending) | **Equivalent**, proof below | PK-B-04 is stated at tile granularity |
| M15_outside_store (UNRESOLVED on both) | Not equivalent. **Invalid probe**; the HP0 clause is not exercised by it | The DMA enters write state at READ_B, but the pool returns no data outside emission (`npu_pool_pack.sv:101-103`) and the isolation boundary forwards AW only after the whole burst is buffered (`npu_axi_isolation.sv:45,85`). The DUT hangs: Questa fails 141 of 144 jobs with 141 `CHK_TIMEOUT`, and Verilator records no result marker. No prohibited AW reaches HP0, so P70 (`pk_props.sv:429`) and `CHK_AW_RANGE` cannot fail. Whether the suite has a hole is unknown until the payload form runs (S2). Correctly counted as not killed |
| M05_state (Questa KILLED, Verilator UNRESOLVED) | Real fault, detected on both. **Not a hole** | Both engines report `P_POOL_RESET_CLEAR` and `P_POOL_START_CLEAR`. Verilator reaches the 300 s watchdog in the cascade (F6). PK-R-02 is 8/9 on Verilator without it |
| Y2 (live clear selected by the inverse of the response) | **Equivalent** at the SPEC boundary, sign-off needed | `live_q` is used functionally only at E_IDLE entry together with `pend_q` (`npu_pool_pack.sv:143`). No collector word enters during E_WAIT, and the next even row in that slot sets live before a completion sets pend again. After a legal final command both forms hold the same value, because such a command waits at least one cycle. First-cycle completion needs an invalid DMA command and ends in an error. `Y2_live_select` is a hand-written model, not the sampled netlist edit |

Proof for M02_pair_early: a completing row ends at r = (2py+2)·Wout − 1. Wout is even, so (2py+2)·Wout is divisible by 4, and the last pair starts at 2 or 6 modulo 8. The previous pair starts at 0 or 4, in the same M tile and at the same nt = NT−1. Wp ≥ 4, so `px_w + 1` does not wrap. The early mark sets `pend_q` with the same slot during the same COLLECT. The FSM reads it when WRITE_C is accepted, which needs COLLECT complete and an empty pipeline, so it sees the same state. The last pair belongs to an odd row, so the slot-free assertion is unaffected. Reset, recovery and START clear `pend_q` in both versions.

## resume_mutations.py

It edits the tracked driver text in memory at three places, each required to match exactly once, and executes the result. Preserved: `Revision.capture` (clean tree, pinned RTL), matrix and READY verification, compile, replay, classification, final `match_current`, full-key verification and scoring. Changed: the progress ledger is kept, reused rows are filtered, and finished keys are skipped. Reused rows must pass `verified_ledger` (HEAD, dirty state, source, fixtures, log hash, no duplicates, keys inside the plan) and re-classification. Resource compile failures are run again. Timeouts stay UNRESOLVED, so nothing is retried until it passes. This preserves the tracked acceptance checks. Limits:

- The 139 reused rows are 88 Questa rows, 50 Verilator mutants and the Verilator clean control. The clean control is not repeated after the resume, and the interrupted build directory is reused.
- `mutant_sha256` is not re-derived, and markers and exit status are taken from the row (F3). The clean row marker and requirements are checked only by the final verifier.
- The script is not tracked, and rows do not record that they were reused.

The final ledger audit must check:

1. 176 unique rows, all clean at `bad7e44` with one source hash (`93c18ce9…`), and `mutate.py --verify` in a checkout of `bad7e44`.
2. Every `mutant_sha256` recomputed, every log under its own engine and ID path, markers re-derived, and requirements equal to `CASES`.
3. The first 139 rows unchanged against the pre-resume snapshot and `mutation.stdout` (the author states one added row after the 138-row snapshot), and the interrupted variant recompiled after the resume.
4. Failing job sets equal between engines, including the last rows.
5. Scores recomputed from `CASES` minus `STRESS_ONLY`, without supplement rows.
6. `mutation.exit` reported as it is. With the Questa survivors the tracked driver must return 1.
7. A repeated Verilator clean control (S8).

## Part B simulations

One simulator at a time, scratch RTL, ping-pong, seed 1, ideal. If the author's supplement ledger is complete and sound, S1, S2, S3 and S9 reduce to log checks and one Questa replay of S1 to S3.

| Run | Content | Expected |
|---|---|---|
| S1 | Wrapper OKAY at 0x270C, smoke, Questa and Verilator | `CHK_CSR_SLVERR_WR`, `CHK_CSR_SLVERR_RD` |
| S2 | READ_B turned into a write with payload | `P_WR_IN_WRITE_C`, `CHK_AW_RANGE` |
| S3 | Early retirement in a multi-command gap | `P_NO_TILE_OVERLAP` or a retirement check |
| S4 | Busy START accepted as a launch, Questa | A named PK-I-02 check |
| S5 | Completion at nt=1 when NT=3, Questa and Verilator (PK-B-04) | `CHK_EMIT_TILE`, `P_EMIT_LAST_NT` |
| S6 | Recovery-only retention of `pend_q`, `live_q` and FSM, Questa smoke | Shows whether F5 is a hole |
| S7 | WG row read extended by one beat, Questa smoke | `CHK_A_READ_BYTES` |
| S8 | Verilator clean, `M19_n12` and `M18_m16` from a fresh build | PASS, and the same failing jobs as recorded |
| S9 | `M05_state` with `+ONLY_JOB=abort_mid_emit`, Verilator, with clean control | `P_POOL_RESET_CLEAR` |
| S10 | Non-final SLVERR, then SOFT_RESET in ERROR, Questa probe | Evidence for F4 |

No simulation is needed for M08_wide_sum, M20_unmapped, M02_pair_early or Y2.

## Method and limits

Read: tracked diff, SPEC, Gate C, and the VGU, WG and PROFILE clauses cited. Scripts ran in an ignored directory: source hash regeneration, log hash and marker comparison, engine agreement, negative controls, `verify_matrix` (60 accepted) and `verify_ready` (12 accepted). `Revision.capture` was replaced by the recorded revision in those scripts, because this worktree carries the reports. NOT_RUN: all simulation, the last mutation rows, supplements, Yosys, Verilator peer, board and JTAG.
