# Gate 4 decision record, pool and pack

**Gate 4 of C: APPROVED** on 2026-12-04 by Vinh Thanh Nguyen (project lead), on the evidence at `1387b49` with production RTL `4da1d20`, with the decisions, waivers and deferrals below. The lead approved without a further independent review of the focused replay tooling in `1387b49` (the replay subset re-encodes the comparison partner index of 11 descriptors); this is recorded as accepted residual risk.

Vinh Thanh Nguyen (project lead) recorded the following decisions on 2026-12-04 for production RTL `4da1d20`. The lead reserves the Gate 4 signature for review of the final evidence.

| Item | Decision | Basis and residual risk |
|---|---|---|
| `M20_unmapped`, PK-I-01 | ACCEPT equivalence | The wrapper excludes 0x270C from the generated CSR select and returns SLVERR. The replacement fault at the observable wrapper decode was killed on both engines. |
| `M02_pair_early`, PK-B-04 | ACCEPT equivalence | Even Wout puts the last pair and its predecessor in the same M tile at NT−1. WRITE_C waits for collection and pipeline drain. The independently scored premature-completion fault at NT=1 of 3 was killed. |
| `Y2_live_select`, PK-B-02 | ACCEPT equivalence | Under legal serialized commands the E_WAIT live bit cannot admit another collector write. The next row sets the relevant slot live before E_IDLE checks the pending row. This decision covers the architectural model of the sampled netlist edit. |
| `M08_wide_sum`, PK-O-01 | ACCEPT legal-input equivalence and require structural width | With K ≤ 4,096 and absolute bias ≤ 2³⁰, the sum magnitude is at most 1,140,850,688. The pinned source declares `logic [32:0] w_sum` at line 87. At line 123 it sign-extends each operand to 33 bits before adding and assigns the 33-bit result. The VGU-Q-06 structural check passes. [Production source](../../fpga/zedboard/rtl/m_cnn_postproc.sv) |
| PK-R-02, SOFT_RESET in IDLE, DONE and ERROR | ACCEPT clear before reuse | A SOFT_RESET without controller acknowledgement may leave private state dirty. It must be clear before the next accepted START emits, or at recovery acknowledgement. P78 samples reuse. P77 observes the effect of the synchronous acknowledgement at the next sampling edge. |
| PK-R-02, recovery witness | REQUIRE per field; satisfied | On both engines and in both banks, pending=1, live=1, FSM=2 at acknowledgement became 0/0/0 on the pinned design. Retaining those fields produced all three named clear failures and a FAIL marker in all four mutant runs. [Recovery addendum](reports/C3_R4_ADDENDUM.md) |
| B8 binding proxies | ACCEPT | Odd-column consumption identifies the preceding even hold. The real background launch captures action identity. Pair data, counts and independent retirement deadlines cross-check the bindings. [Observation contract](dv/OBSERVATION_CONTRACT.md) |
| `M15_gap_release` on Verilator | REQUIRE focused replay | Score a kill only with a passing matched control, a completed fail marker and an expected named check under the 600-second watchdog. |
| Exact 84 C2 design-aid shapes | WAIVE exact replay | The separately frozen C3 shapes and system-level evidence retain their own coverage claims. |
| Per-mutant waveforms | WAIVE retention | Scoring uses simulator status, complete markers and named checks in hashed transcripts. |
| PK/bypass route endpoint queries | DEFER | Run the targeted endpoint queries in the Phase E Vivado run. |
| System evidence package | DEFER merge to Phase E | Both `p3/09_pool_pack/reports/C_SYSQUAL.md` and `p3/09_pool_pack/reports/C2_RESULTS.md` are available at `617c5c9`. |

The four accepted equivalences leave their respective denominators on both simulators. The proofs are in `p3/09_pool_pack/reports/C3_AUDIT3_STATIC.md` and `C3_AUDIT3.md` at `ef894cb`. The original matrix, mutation and watchdog rows retain their historical classifications. [R4 report](reports/C3_PART2_R4.md)

## PK-L-03 bypass regression

The dedicated replay used the B3 `wg_tme` contention case, oracle, testbench and properties from `53e91de` with the C3 production filelist at `4da1d20`. Questa ran one ping-pong job with seed 1 and randomized AXI backpressure. The window job used H=8, W=11, Cin=13, N=16, padding=1 and pipelined DMA. The TME copied and checked 4,096 bytes while WG competed for HP0. The waveform showed both the staged and captured pool enable held at zero from reset release through completion.

| Native exit | WG jobs | Expected A words committed | TME R/B offers | WG wait | Coverage | Failures |
|---:|---:|---:|---:|---:|---:|---|
| 0 | 1/1 | 2,574/2,574 | 512/32 | 684 cycles | 28/28 case bins | 0 job, scoreboard and SVA failures |

Seven campaign antecedents were unexercised in this single case. PK-L-03 credit is for the observed bypass and contention only. [TME ledger](reports/gate4/tme.jsonl)

## PK-F-02 gap-release replay

The Questa `M15_gap_release` transcript at `c61df6a` supplied the selection. Exactly 135 of 144 jobs failed (original indices 3 through 137). Both new Verilator invocations use these 135 jobs in the recorded order, ping-pong, seed 1, ideal backpressure, enabled binding checks and a fixed 600-second native watchdog. Both builds use the R4 assertion-reporting instrumentation and the same host compiler optimization. The verifier rehashes the frozen smoke fixtures and checks the selected descriptors and expected data against them.

An initial clean control reported 11 `CHK_DIFF_C` size mismatches. The subset starts at original index 3, while 11 descriptors identify their comparison partner by its full-campaign index. The final replay view resolves those references by original job name, then encodes each partner’s index in the subset. All 11 comparisons remain enabled against the same predecessors. The rejected control transcript is preserved at `obj_dir/c3-final-evidence/clean/run.log` (SHA-256 `75be5308e1cdf4ce40ba13138bc4c628096a078b53eefc4c1c1754fb38d44214`) and earns no score credit.

| Verilator run | Native exit | Elapsed | Completed | Result |
|---|---:|---:|---:|---|
| Matched clean control | 0 | 7.89 s | 135/135 | PASS, zero job, scoreboard and assertion failures, 101/102 smoke bins |
| `M15_gap_release` | 0 | 158.80 s | 135/135 | KILLED, complete FAIL marker with 135 failed jobs, 12,181 scoreboard errors and 1,815,932 assertion failures |

The mutant fired `CHK_RETIRE_BEFORE_ROW_B` and `P_NO_TILE_OVERLAP`. Both matched runs reached simulator finish. Only this supplemental ticket earns the new Verilator PK-F-02 credit. The 300-second R4 and 600-second full-smoke addendum watchdog tickets remain UNRESOLVED. [Gap-release ledger](reports/gate4/gap.jsonl)

## Final architectural mutation scores

Each cell gives killed variants over the applicable denominator for one requirement. All 26 requirements meet the 85% threshold on both engines. Each variant receives credit once per applicable requirement and engine. The four accepted equivalences and the two existing stress-only controls are excluded. The six sampled Yosys outcomes remain separate.

| Requirement | Questa | Verilator |
|---|---:|---:|
| PK-B-01 | 4/4 | 4/4 |
| PK-B-02 | 3/3 | 3/3 |
| PK-B-03 | 2/2 | 2/2 |
| PK-B-04 | 2/2 | 2/2 |
| PK-F-01 | 6/6 | 6/6 |
| PK-F-02 | 10/11 | 10/11 |
| PK-F-03 | 3/3 | 3/3 |
| PK-I-01 | 4/4 | 4/4 |
| PK-I-02 | 7/7 | 7/7 |
| PK-L-01 | 8/8 | 8/8 |
| PK-L-02 | 2/2 | 2/2 |
| PK-L-03 | 5/5 | 5/5 |
| PK-O-01 | 5/5 | 5/5 |
| PK-O-02 | 3/3 | 3/3 |
| PK-P-01 | 5/5 | 5/5 |
| PK-R-01 | 5/5 | 5/5 |
| PK-R-02 | 10/10 | 10/10 |
| PK-S-01 | 2/2 | 2/2 |
| PK-S-02 | 2/2 | 2/2 |
| PK-S-03 | 2/2 | 2/2 |
| PK-T-01 | 7/7 | 7/7 |
| PK-T-02 | 6/6 | 6/6 |
| PK-T-03 | 3/3 | 3/3 |
| PK-T-04 | 13/13 | 13/13 |
| PK-V-01 | 18/18 | 18/18 |
| PK-V-02 | 4/4 | 4/4 |

PK-F-02 is 90.9% on each engine. The original invalid `M15_outside_store` probe remains UNRESOLVED in both denominators. Its payload-bearing replacement was independently killed. For PK-I-02, the Verilator addendum kill of `M21_busy_launch` gives 7/7. For PK-R-02, the Verilator `M05_state` replay brings that engine to 9/10 before field evidence. The directed `M05_recovery_retention` kills bring both engines to 10/10. The TME case adds functional bypass evidence only.

## Reverification

From the repository root, these read-only commands verify the original, supplemental and focused evidence against the preserved local transcripts and the published ledgers.

```text
python -B p3/09_pool_pack/dv/adapter/mutate.py obj_dir/c3-p76/r4-final --verify --historical-revision bad7e44 --historical-windows-dv
python -B p3/09_pool_pack/dv/adapter/verify_r4_addendum.py obj_dir/c3-p76/r4-final obj_dir/c3-p76/r4-audit3 obj_dir/c3-p76/r4-addendum
python -B p3/09_pool_pack/dv/adapter/gate4_replay.py gap obj_dir/c3-final-gap --verify --recorded p3/09_pool_pack/reports/gate4/gap.jsonl
python -B p3/09_pool_pack/dv/adapter/gate4_replay.py tme obj_dir/c3-final-evidence --verify --recorded p3/09_pool_pack/reports/gate4/tme.jsonl
```

## Open items and evidence limits

- **Gate 4 of C is approved** (see the top of this record). Phase E integrates this branch.
- **Phase E** runs the PK/bypass endpoint queries on the final Vivado checkpoint and merges the two system reports pinned at `617c5c9`.
- **Physical bring-up remains NOT_RUN.** Board/JTAG authorization, live ARM publication and self-test, matched latency and P95, ARM unpack/pool time, and measured HP0 traffic belong to the hardware campaign.
- **Verification scope.** The source-level scores cover the HDL variants. The Yosys sample supplies no per-requirement netlist percentage. The PK-S rows supply no driver-mutation credit. R4 records the single-command scope of the bad-BID recovery tickets, the oracle masks and the absence of an approved WaveJSON comparison. The lead waived per-mutant waveform retention and the exact 84 design-aid replays in this record.
