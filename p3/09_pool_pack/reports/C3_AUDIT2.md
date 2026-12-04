# Second audit of the C3 pool and pack DV

Scope: suite and report at `a73f031` (runtime DV `9c8734d`), RTL pinned at `4da1d20` (unchanged), merged with the first report at `1053f99`. The suite and RTL were not changed. Line numbers are at `a73f031`.

## Verdict

**Sound to take to Gate 4 for lead disposition: NO, not yet.**

No RTL defect was found. The accepted ledgers reproduce from their logs, and the changes made since the first audit are sound. Three things block:

1. The mandatory negative control "missing slot invalidation on reset" is not killed (B1). PK-R-01/02 reset-clear sensitivity is **not resolved**.
2. The 85 % gate is met only because most denominators are one or two (B2). Ordinary extra mutants take several requirements below 85 %. Four survivors are proven non-equivalent: one fixture each kills them, and the RTL passes all four fixtures.
3. HP0 read volume is never compared (B3).

The remaining work is in the suite. If the lead prefers waivers, the row must name B1 to B3.

## Findings

### High

**B1. P76 cannot see a missing clear. PK-R-02, PK-R-01, VERIFICATION C3 mandatory control.** The antecedent `obs_pool_clear` is the RTL's own `clear_w` (`pk_dut_adapter.sv`, `pk_props.sv` ID 76). A clear that never happens removes its own antecedent, and the START antecedents keep the non-vacuity gate satisfied.

| Mutant on the pinned RTL | P76 antecedents (baseline 90) | Smoke / full shard |
|---|---:|---|
| `clear_w = job_start_i` (no reset or recovery clear) | 82 | PASS / PASS |
| pool clear without `reset_ack` | 83 | PASS / PASS |
| pool clear without `recovery_ack_o` | 89 | PASS / PASS |
| captured PK geometry not cleared (`npu_csr.sv:362`) | not applicable | PASS / PASS |
| `clear_w = sync_clear_i` (no START clear) | 8 | Killed (`CHK_BUF_ADDR` and others) |
| no `reset_ack` and no START clear | not recorded | Killed |

The survivors are masked because START also clears, so no output is wrong. SPEC PK-R-02 nevertheless requires the clear both "on reset/recovery" and "before reuse". M05 deletes the fields for START and reset together, so it is not the control that VERIFICATION names. P76 also omits the emission state and the captured geometry. Where it does apply it is a real check: a retained hold register gives 89 `P_POOL_CLEAR` failures and no data error.

Action: derive the antecedent from the reset and recovery acknowledge and from START acceptance, require separate counts for soft reset, isolation recovery and START, cover the geometry, and add the reset-only mutant. The PK-R-01 row "Reset-clear sensitivity needs a test" is correct and still open.

**B2. The mutation denominators are not meaningful at 1/1.** `MUTATION_PLAN.md` lists alternatives in one row (M19 five exclusions, M20 three, M21 three, M18 three, M15 four), and the campaign scores one variant per row. Plan step 2 also asks for automated mutants; the six Yosys samples do not enter the score. Thirteen requirements are 1/1. My mutants ran in Questa, ping-pong, ideal seed 1, on smoke and then on the full shard if smoke passed.

| Requirement | Killed by a named check | Survived |
|---|---|---|
| PK-B-01 | hold lost in the last pair at W=128 N=32 (one job only); hold lost at lane 6 row end | none |
| PK-B-03 | padded rows admitted at nt=3 (`CHK_BUF_EXTRA`) | none |
| PK-B-04 | completion at nt=1 when NT=3 | completion one pair early: equivalent, the last pair of a completing row cannot start a tile for even Wout |
| PK-I-01 | coefficient lock off while BUSY | lock off while STATUS = 9 (no stimulus). 0x718 routed to the CSR block: inconclusive, that block may itself return SLVERR |
| PK-I-02 | dropped retained staging; live wout; live pk_en; live RELU; silent busy START | none |
| PK-L-02, PK-S-02 | N=24 stride; N=24 channel swap | none |
| PK-L-03 | fixed-mode PK enable from staged op | pk-off VGU job uses the pooled C span in range checks when staged wout is nonzero |
| PK-O-01 | half-up rounding; -128 replaced by -127 | acc + bias truncated to 32 bits (inherited VGU contract, not stimulated) |
| PK-O-02 | unsigned vertical compare; -128 corrupted | none |
| PK-P-01, PK-F-02 | incidental only (B3) | read volume (B3) |
| PK-R-02 | no START clear; state, pipeline or hold kept | no reset/recovery clear; geometry kept (B1) |
| PK-T-04 | Hout odd, Wout odd, Hout 0, Wout > 128, op 3, op 2, raw, fixed, N=40 | **N mod 4 accepted** (the rejected N values are 1, 10, 33 and 40; N=12 is never tried) |
| PK-V-01 | author's M18, M19 | **M compared on 12 bits** (product 128 + 4096 accepted); **M compared on 16 bits** (PK_STS lost) |
| PK-F-01 | 4 KiB split removed (`P_AW_4K`) | none |
| PK-F-03 | error of the last command ignored | **SLVERR on a non-final command of a multi-command row ignored** |

The four bold survivors are proven non-equivalent. Scratch fixtures pass on the RTL and fail on the mutant:

| Fixture | Diagnostic on the mutant |
|---|---|
| N=12 reject | `CHK_REJECT_STATUS`, `CHK_PK_REASON`, `CHK_AW_ON_REJECT` |
| Hout=66, Wout=64, M=128 | `CHK_REJECT_STATUS`, `CHK_PK_REASON`, `CHK_AW_ON_REJECT` |
| Hout=16, Wout=8, M=65,664 | `CHK_PK_REASON` |
| `env_multicmd_4x40_n32` with `bresp_err_aw=1` | `CHK_BRESP_ERR_STATUS`, `CHK_BRESP_ERR_IRQ`, P41, P66 |

Combined with the author's mutants, and counting one reset-clear survivor: PK-V-01 2/4, PK-F-03 3/4, PK-O-01 3/4, PK-L-03 2/3, PK-I-01 2/3 and PK-R-02 5/7 are below 85 %, PK-T-04 is 10/11. This is a targeted sample and not a replacement score. It shows that one mutant cannot support a "MEETS" entry. Action: score each listed alternative and add the fixtures above.

### Medium

**B3. Read volume is not checked. PK-F-02 ("A/B reads unchanged"), PK-P-01.** `pk_tb_top.sv` accumulates `a_rd_bytes` and `b_rd_bytes` and never compares them; `exp_a_bytes` and `exp_b_bytes` are used only in the timeout. Two mutants read 512 B per chunk in place of the trimmed size (A and B in PK jobs; B in all jobs). Both pass single-bank smoke at 99/99. In ping-pong they fail only with `CHK_DIRECT_OVERLAP_MISSING`, because the one directed coincidence case is tuned to the cycle. C_SYSQUAL checks exact accepted R bytes on CIFAR shapes only. Action: compare the bytes at the end of each normal job.

**B4. Evidence-control code is still untracked.** The mutant definitions and scoring (`mutate.py`, `mutation_cases.py`, `capture_missing.py`), the READY controls (`ready_controls.py`) and `verify.py` exist only in an ignored directory. The 54/54 and 8/8 READY claims cannot be repeated from the repository, and the lead row for P22/P45 depends on the READY controls.

**B5. Ledgers are not bound to a revision.** A ledger row has no commit, source hash, fixture digest or log hash. `run_qualification.py` writes `matrix.jsonl` after each group and never removes an older one. With a simulated crash in the first group, an earlier 60-row PASS ledger stayed in place; the process itself ended in an error. A consumer that reads the ledger and not the exit status accepts stale data, which is the class of failure the author reported. Action: delete the ledger at start and record HEAD, dirty state, source and log hashes.

**B6. The coincident-edge witness is fragile.** The default stall is 59. In `cross_pk1_wg0_vgu1_d21` only 59 hits in the sweep 52 to 65, and 58 fails the directed case. The bin is required, so a miss cannot pass, but the case depends on one exact latency (see B3).

### Low

- **B7.** Blocked busy coefficient writes count as effective extension writes (`blocked_apply` in the adapter). This inflates the P74 antecedent slightly. Real staging writes dominate, and the check becomes stricter.
- **B8.** The hold-valid parity proxy and the launch-time capture of the background tile and index remain derived observations. The parity proxy is now documented in `OBSERVATION_CONTRACT.md`.
- **B9.** `C3_PART2_R3.md` shows `P73?P75` (lost dash). `RTM.md` PK-T-04 still says 50 rejected jobs; the campaign has 55.

## Disposition of A1 to A12

| Item | Status | Evidence |
|---|---|---|
| A1 | CLOSED | Lead row, SPEC text, two checks and a required stimulus. The N=58 stall of the first audit is value 59 here, because the pause now begins on the launch edge: 10 coincidences at indices 2, 10 .. 74 and no action error. None at 52-58 and 60-65. The only diagnostic is `CHK_DIFF_C`, expected because its reference job does not run under `ONLY_JOB` |
| A2 | CLOSED for endpoint and fault acceptance (other scripts: B4) | Tracked gate; randomized endpoint on Verilator seeds 1 and 2 in both banks |
| A3 | CLOSED | Mutant fails `CHK_DIRECT_OVERLAP_MISSING` and misses three bins |
| A4 | CLOSED | Mutant fails `CHK_ABORT_NEW_EMISSION` and P41 in `abort_emit_multicmd` |
| A5 | CLOSED | Mutant fails `CHK_PK_STS_CLEAR_ON_START` in `start_clear_success` |
| A6 | CLOSED | Tap is now `mmio_pend_q` with `core_csr_ready`; the registered effect of reset and isolation is documented |
| A7 | CLOSED | Level comes from controller owner and kind |
| A8 | CLOSED | The `sb_gap`/`sb_seen` model no longer reads `u_props`; it shares only adapter observations |
| A9 | PARTIAL | RAM request pins and unmasked collector write bound; proxies remain (B8) |
| A10 | CLOSED by scope statement | PK-F-02 states no foreground launch deadline |
| A11 | CLOSED | `CHK_UNEXPECTED_PROTOCOL_FAULT` outside the fault case |
| A12 | PARTIAL | Table and counts corrected, fault runs earn no bins; B9 remains |

## Points asked

**A1 exception.** It matches the lead's row. Monitor and scoreboard both need an earlier completion cycle, a foreground retirement on the completion edge and the older report's index.

| Controller variant | Result |
|---|---|
| Launch while the older COMPUTE runs | `CHK_ACTION_SEQ` 654, P67 2,643 |
| Launch on the completion edge | `CHK_ACTION_SEQ`, then hang |
| Report one cycle after launch | `CHK_ACTION_SEQ` 4,638 |
| Report one cycle after launch, only after a foreground collision | `CHK_ACTION_SEQ` 10, only in `pp_coincident_edge` |
| Report deferred without foreground retirement | `CHK_ACTION_SEQ` 1,602 |
| Report held to the next launch | `CHK_ACTION_SEQ` 2,076 |
| Report lost when READ_B collides | `CHK_ACTIONS`, `CHK_ACTION_PENDING_AT_DONE` |
| Final-chunk COMPUTE in background | `CHK_ACTION_SEQ`, P67 (the simulator then crashed) |

A report deferred by a foreground retirement and then held for extra cycles to the next launch satisfies the row as written. That mutant passed smoke and full, but its extra hold never triggered (0 cycles over 13 stall values in one job), so the pass is not evidence. No READ_A collision was seen.

**Validation guard.** Both paths are covered on the real binding and not only in the peer. With scratch RTL that stretches VAL_WG1 and the former validation restage, P73 fails 6 times and P74 6 times. With the PK_GEOM write replaced by a main-CSR K write, P75 fails 2, P74 4 and P73 6. Ordinary antecedents (528 / 12,234 / 1,233 in smoke, four validation edges per PK or WG START) are not vacuous. `restage_val` is now an extra COLLECT restage, consistent with the row, and no longer a validation test. It still kills: `CHK_BUSY_START_REJECT`, `CHK_BUSY_COEFF_PROTECT`. M21 as scored tests only the busy-START reject bit; the other alternatives it lists are killed by my PK-I-02 mutants, most of them in other restage jobs.

**Independent action model.** It is derived from SPEC indices (3Q+2, earliest missing index, launch counts) and is independent of P67. Both use the same adapter completion and foreground signals.

**Y2.** Inverted live-slot select: smoke and full PASS, so the full suite does not kill it. Inverted pending select, and live never cleared at completion, also PASS. I judge all three equivalent at the SPEC boundary: `live_q` and `pend_q` are read functionally only at E_IDLE entry, a pending row always has `live` set, the row data is read by address, the slot is not reused before the row is written (PK-F-02), and clear resets both. Y2 needs an EQUIVALENT sign-off. Ownership after emission has no check of its own.

**Runner.** Using the real ledger logs, `evidence()` rejected a missing job, a missing or duplicate bin, missing P76, SVA table or required endpoint, shard or recovery marker, a wrong seed, nonzero native exit, a missing marker and a nonzero scoreboard count. Compile failure returned exit 1. Fixture digests are rechecked against the frozen manifest. Within the cases tried, the runner does not pass with missing or stale run logs. Limits: B5.

**Ledgers.** Recomputed from logs: 60 rows, 60 distinct keys, the exact 48-cell product, 8 endpoints, 4 faults, 0 verdict differences, 77 SVA lines per log, log times within 10 s of the recorded end, seed, backpressure and campaign arguments present in the Questa transcripts, 0 overlapping run intervals (18:10:21 to 18:31:41). Both fixture manifests equal my regeneration (`a39ff479..`, `b3196caa..`). Mutations: 56 rows including two clean controls, unique; marker and named diagnostics equal the campaign logs for all 54; wave files present. The paired M05 and M27 replays report the same named diagnostics. The 14 Questa ping-pong rows come from the serial replacement. Provenance from `9c8734d` is **inferred, not recorded**: HEAD was `9c8734d` from 18:04:30 to 19:13:46, the source files examined were last written by 18:04:30, and all accepted runs and mutations lie inside that interval.

**Readiness table.** Seventeen rows checked (others not checked):

| Row | Result |
|---|---|
| PK-T-01, PK-T-03, PK-O-02, PK-B-03, PK-B-04, PK-L-02, PK-I-02 | Supported |
| PK-S-01 | Supported (82/0, refusal 18, 771/1,000); C_SYSQUAL lists the ARM 78/0 split as NOT_RUN |
| PK-P-01 | Supported (-18,432 B, +817 LUT); board scope open as stated |
| AXI row | Supported (177 assertions, 12,853,227 cycles) |
| C2 plan row | Supported and disclosed (622 jobs, not the 84 shapes) |
| PK-I-01 | Supported except the busy lock in STATUS 9 |
| PK-T-04 | Overstated: N=12 untested |
| PK-V-01 | Overstated: widened comparison not demonstrated |
| PK-F-03 | Overstated: error on a non-final command untested |
| PK-R-02 | Overstated (B1) |
| PK-L-03 | Partly: `C2_RESULTS` names no TME suite, and isolation appears only as directed PK jobs; range checks with staged geometry are untested |

PK-F-02 is also overstated locally for the read clause (B3).

## Reproduction and limits

QuestaSim 10.7c, one simulator job at a time. Scratch is in ignored `obj_dir/c3-audit` (`git archive a73f031` copies, `mut2.py`, `dir.py`, `ledger.py`, `ev.py`, `stale.py`, `muta.py`). Clean baseline: ping-pong smoke PASS 102/102, zero errors. One batch was stopped by host memory pressure and resumed with a RAM and commit gate; the interrupted case was rerun from a clean copy.

NOT_RUN: Verilator and randomized replay of my mutants, the 48-cell matrix, peer and READY controls, directed stimuli for the STATUS 9 lock, pk-off span and 33-bit bias survivors, board and JTAG.

## Required before Gate 4

1. Independent reset, recovery and START antecedents for P76 and the reset-only mutant killed, or a lead row accepting START as the only required clear.
2. Fixtures for N=12, widened M mismatch (two cases) and SVLERR on a non-final command. Compare A/B read bytes. Stimulus or disposition for the STATUS 9 lock, the pk-off span check and the 33-bit bias sum. Refreeze.
3. Scoring per listed mutation alternative, with tracked definitions and READY controls.
4. Ledger reset and revision binding.
5. Corrections to the PK-T-04, PK-F-02, PK-F-03, PK-V-01, PK-R-02 and PK-L-03 rows, and Y2 as an equivalence for sign-off.
