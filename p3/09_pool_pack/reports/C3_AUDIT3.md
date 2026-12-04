# Third audit of the C3 pool and pack DV, part B (evidence and verdict)

Scope: `28a37e2` (R4 report), ledgers `r4-final` (rows at `bad7e44`) and `r4-audit3` (rows at `c61df6a`), read only. Part A is [C3_AUDIT3_STATIC.md](C3_AUDIT3_STATIC.md). RTL is pinned at `4da1d20`. The author's addendum is not committed; its results are left open here.

## Verdict: NOT READY for Gate 4 at 28a37e2

I found no RTL defect and no wrong recorded result. The author's own "NO" is correct. Two things separate this from "ready with listed lead decisions":

1. Two Verilator requirements stay below 85 % even if all four equivalences are accepted: **PK-F-02 9/11 (81.8 %)** and **PK-R-02 8/10 (80.0 %)**. Recorded Verilator kills of `M15_gap_release` (gives 10/11) and `M05_state` (gives 9/10) would close both. The addendum covers the watchdog replays.
2. The lead decisions in section 6. Without the equivalences, PK-B-02 (3/4), PK-B-04 (2/3), PK-I-01 (4/5) and PK-O-01 (5/6) also fail on both engines.

If item 1 closes with sound rows, my verdict becomes **ready with the listed lead decisions**. Board, JTAG and physical ARM stay outside that statement.

## 1. Ledger audit

| Point (part A list) | Result |
|---|---|
| 1. Rows and revision | PASS with a limit. 176 unique rows, all clean at `bad7e44`, one source hash `93c18ce9…`. Ledger SHA-256 `8263ee5a…` equals the author's. Key set equals 2 × (clean + 87). I did not rerun the original verifier in a `bad7e44` checkout (see G3); the `28a37e2` verifier with the reconstructed revision accepts matrix 60, READY 12 and mutations 176 |
| 2. Hashes, logs, markers, requirements | PASS, 0 problems. Every mutant source hash regenerated, every log under its own engine and ID path, log hash, markers, result class and requirements recomputed |
| 3. First 139 rows | PASS with a limit. The original `mutation.stdout` lists 139 results, the resume output 37. Both equal the ledger in order, ID and verdict, and the interrupted `M18_scratch` is the first resumed row. I did not have the pre-resume snapshot, so byte identity of 138 rows is the author's statement |
| 4. Failing jobs on both engines | PASS. Equal for all except `M05_state` (84 / 47) and `M15_outside_store` (141 / 22), where Verilator timed out |
| 5. Scores | PASS. All 52 rows of the author's extended table (original, extended, conditional) equal my recomputation |
| 6. `mutation.exit` | PASS. 1, reported as 1. `mutation-verify.exit` is 0 |
| 7. Verilator clean after resume | PARTIAL. Not repeated at `bad7e44`. The `c61df6a` campaign has its own Verilator clean PASS (144 jobs). Fresh `M19_n12` and `M18_m16` were not run; their recorded failing jobs agree with Questa |

`c61df6a` ledger: 20 unique clean rows at one revision (source hash `6c9151c6…`), 0 problems by the same recomputation, runner exit 1, verifier exit 0. Failing job sets are equal except `M21_busy_launch` (90 / 33) and `M15_gap_release` (135 / 26), both Verilator timeouts (exit 124). No timeout was promoted to a kill.

Old classifications are **unchanged**. `BASE_CASES` equals the `bad7e44` `CASES` exactly (87 entries); `STRESS_ONLY` and `classify` are identical. Only the live `M05` diagnostic list changed, which affects the named list of a fresh run. RTL, oracle, existing testbench and SVA files have no difference; `tb_yosys_sample.sv` is the one added SystemVerilog file.

### The four gaps and what remains

| Control (my own copy of the rows) | `bad7e44` | `28a37e2` |
|---|---|---|
| Timeout row rewritten to exit 0, FAIL marker, KILLED | ACCEPT | REJECT |
| Row pointing at another mutant's log | ACCEPT | REJECT |
| Wrong `mutant_sha256` | ACCEPT | REJECT |
| COMPILE_FAIL with empty requirements | ACCEPT | REJECT |
| COMPILE_FAIL row with a simulation log | not run | REJECT |
| Killed row with a nonzero exit | not run | REJECT |
| Foreign log bytes copied to the row's own path, hash updated | not run | **ACCEPT** |
| SURVIVED row citing the smoke log only (full shard skipped) | not run | **ACCEPT** |
| Nonzero exit changed to another nonzero value | not run | ACCEPT, no score effect |
| Survivor relabelled COMPILE_FAIL with its own compile log | not run | ACCEPT, no score effect (still not killed) |

All four gaps are closed. The author's seven recorded rejections are consistent with mine.

- **G1 (low).** A transcript does not name its mutant, so a log swap with an updated hash is not detectable. Equal failing jobs across engines make a swap very unlikely. The verifier also does not require the full shard for a survivor. I checked that all ten SURVIVED rows use it.
- **G2 (medium, tooling).** The tracked command line cannot verify the `c61df6a` ledger at `28a37e2`. With `--baseline` it captures the live revision (`mutate.py`, `main`), which must equal `c61df6a`. Without it, `--historical-revision` selects the 87 base cases. The author used an untracked helper. The same library call accepts 20 rows for me.
- **G3 (low, provenance).** Both recorded source hashes include CRLF copies of most DV files. A normal checkout (`eol=lf`) gives `e436d01b…` for `c61df6a` and the rows are rejected unless the historical line ending flag is set. Content is the same. The flag is documented in R4; keep it with the evidence.

## 2. Requirement scores

Requirements not listed are 100 % in every column. Conditional removes the four candidates.

| Requirement | Engine | Original | Extended | Conditional |
|---|---|---:|---:|---:|
| PK-B-02 | both | 3/3 | 3/4 | 3/3 |
| PK-B-04 | both | 1/2 | 2/3 | 2/2 |
| PK-I-01 | both | 3/4 | 4/5 | 4/4 |
| PK-O-01 | both | 5/6 | 5/6 | 5/5 |
| PK-F-02 | Questa | 7/8 | 10/11 | 10/11 |
| PK-F-02 | Verilator | 7/8 | 9/11 | **9/11** |
| PK-R-02 | Questa | 9/9 | 9/10 | 9/10 |
| PK-R-02 | Verilator | 8/9 | 8/10 | **8/10** |
| PK-I-02 | Verilator | 6/6 | 6/7 | 6/7 (85.7 %) |

Denominators are still 2 for PK-B-03, PK-L-02 and PK-S-01 to PK-S-03, and become 2 for PK-B-04 after the exclusion. PK-S rows are RTL edits and say nothing about firmware drivers; R4 now states this. Part A findings F1 (M15, M20, M21, M22 and the PK-B-04 replacement) and F2 (tracked variants and tools) are closed.

## 3. Readiness table

The R4 table has no status column, so the status is my reading. Evidence is simulation unless stated.

| Row | Status | Evidence check |
|---|---|---|
| PK-T-01 | Closed | Collector checks in all 48 matrix runs; 7/7. The 33-bit question is decision 3 |
| PK-T-02 | Closed | `dir_win00` to `dir_win11`, RELU and NONE, are in the campaign; 6/6 |
| PK-T-03 | Closed | 8 isolated endpoint tickets, exit 0, both banks and engines; `env_max_actions_65536` is in the full set |
| PK-T-04 | Closed | 53 jobs named `rej_`, `rej_chan_n12` present; 13/13 |
| PK-O-01 | Open, lead | 5/6; `M08_wide_sum` survives |
| PK-O-02 | Closed | 3/3 |
| PK-B-01, PK-B-03 | Closed | 4/4 and 2/2; the PK-B-03 denominator is thin |
| PK-B-02 | Open, lead | 3/4; Y2 survives |
| PK-B-04 | Open, lead | 2/3; `M03_nt1_of3` is killed on both engines by the same 8 jobs |
| PK-L-01, PK-L-02 | Closed, part cited | System part is in `C_SYSQUAL.md` at `617c5c9` (G4) |
| PK-L-03 | Partly open | `M22_fixed_only` is killed by one job. No TME suite is identified; the author states this |
| PK-F-01 | Closed | 6/6; P22/P45 conditions follow Gate C |
| PK-F-02 | **Open** | Verilator 9/11. Read controls and endpoint tickets check out |
| PK-F-03 | Closed | `bresp_slverr_nonfinal_cmd` present; 3/3 |
| PK-I-01 | Open, lead | 4/5; `M20_OKAY_270c` is killed on both engines by both SLVERR checks |
| PK-I-02 | Closed | Verilator 6/7 counts the timeout as not killed |
| PK-V-01, PK-V-02 | Closed | 18/18 and 4/4; both widened-M jobs are in the campaign |
| PK-R-01 | Closed for its fixtures | 5/5; four fault tickets recover. All use the one-command job `env_min_2x8_n8_relu`, so a fault inside a multi-command row is untested |
| PK-R-02 | **Open** | Section 5. The row claims closure next to a pending scope; read it as open |
| PK-S-01 to PK-S-03 | Cited, host only | Host 82/0 and status 18 in the cited report. Physical ARM NOT_RUN |
| PK-P-01 | Cited, partly NOT_RUN | 18,432 bytes per image, +817 LUT, WNS +0.170 and WHS +0.024 ns in the cited reports. Latency, P95 and ARM time NOT_RUN |
| Oracles, freeze | Closed for stated scope | 144 and 176 descriptors, 0 mismatches. Masks and missing burst layout are stated |
| Protocol coverage | Closed | 24 rows at 102/102 (ping-pong), 24 at 99/99 (single bank); 0 scoreboard errors, SVA failures and unexercised checks |
| Exact 84 C2 shapes | Open | `C2_RESULTS.md` says its shapes are not the 84 in `golden_summary.json` |
| Route endpoint queries | Open | `C2_RESULTS.md` lists them NOT_RUN |
| Waveforms, board | Open, NOT_RUN | Author states this |

No row I read as closed lacks evidence for the scope it states, provided G4 is settled. The PK-R-02 wording should change.

**G4 (low).** `C_SYSQUAL.md` and `C2_RESULTS.md` carry evidence for about ten rows. They exist at `617c5c9` but not in this tree, and that commit is not an ancestor. Merge them or keep the pin in the Gate 4 package.

I agree with every blocker the author states. I add G1 to G4 and the fault-ticket limit. The two Verilator scores are the only score blockers that accepting the equivalences cannot close.

## 4. Simulations

I ran none. Free memory was 2.2 to 2.5 GB (3 GB required), and first a system qualification Questa job, then the author's watchdog job, was active.

| Run | Status from the ledgers |
|---|---|
| S1 | Covered: `M20_OKAY_270c`, both engines, named checks |
| S2 | Covered: `M15_outside_store_with_payload`, both engines, 72 equal failing jobs, `P_WR_IN_WRITE_C` and `CHK_AW_RANGE` |
| S3 | Questa covered. Verilator timed out after printing both named diagnostics; open with the addendum |
| S4 | Questa covered (`CHK_BUSY_START_REJECT`, `CHK_ACTION_COUNT`, `CHK_C_DATA`). Verilator timed out |
| S5, S7 | Covered on both engines, 8 and 12 equal failing jobs |
| S6 | Survived on both engines, section 5 |
| S8 | Clean control covered; the two fresh mutant replays are NOT_RUN |
| S9 | Covered: isolated `abort_mid_emit`, clean PASS and `P_POOL_RESET_CLEAR` on both engines. Diagnostic, no score ticket |
| S10 | Author's Questa probe reviewed. Its testbench differs from the tracked one only by the probe edit. STATUS 4 to 16, pending and live 1 before and after SOFT_RESET, acknowledge count 0, as predicted in part A. My own replay is NOT_RUN |

## 5. Technical views

**Equivalence candidates.** Arguments are in part A.

- M20_unmapped: equivalent. 0x70C never selects the generated block.
- M02_pair_early: equivalent. The earlier pair is in the same tile and nt, and WRITE_C waits for COLLECT and an empty pipeline.
- Y2: equivalent at the SPEC boundary. Live is read only on E_IDLE entry together with pending.
- M08_wide_sum: equivalent for legal inputs (at most 1,140,850,688, below 2^31). VGU-Q-06 also states a width, so a literal reading remains for the lead.

**Soft reset in IDLE, DONE and ERROR.** `npu_csr.sv:297-303` enters IDLE without an acknowledge. The pool clears only on reset acknowledge, recovery acknowledge or START (`npu_top.sv:152`, `npu_pool_pack.sv:39,112`). I found no legal follow-on sequence that exposes the stale state:

| After SOFT_RESET in ERROR with pending and live set | Exposure |
|---|---|
| START accepted | None. The START pulse clears the pool before any stage is offered, also with pk_en = 0 |
| START rejected or aborted in validation | None. No START pulse and no stage; the bits stay until a later START or recovery |
| Isolation, then recovery | None. Recovery acknowledge clears the pool |
| CSR writes (PK_GEOM, EXT_CTRL, coefficients) | None. The bits have no path to a register or bus output; emission needs an accepted WRITE_C |
| Clearing the ERROR interrupt instead of SOFT_RESET | Same state, by a path that is not a reset |

"A new job never emits or completes a row from a previous job" holds, and so does "before reuse". If "reset" includes every SOFT_RESET write, ERROR breaks the literal clause in private state. This is a specification question of low severity, not a data defect. The table is source reading; only the ERROR state itself was simulated.

**M05_recovery_retention.**

- Reachability: pending and live can legally be set at recovery. The shortest sequence is a non-final SLVERR, SOFT_RESET or interrupt clear, then isolation and recovery. By source reading, a bad response ID on a non-final command, fault hold and recovery also gives it. An active FSM at recovery is not established: in the fault path the completion returns the pool to E_IDLE, and the platform ties the external fault input to 0 (`zedboard_npu_subsys.sv:237`). I did not resolve recovery while a response never arrives.
- Severity: test gap, low. Production RTL clears all fields at recovery (`npu_pool_pack.sv:112-115`). In the mutant START masks the retention, so there is no data effect and only P77 can see it. No current fixture sets pending or live at recovery: the campaign credit comes from `idle_recover_dirty_hold`, and the fault tickets use a final command, which clears pending.
- Scoring: PK-R-02 reaches 9/10 without it. Clearing is a mandatory control and the witness is one short descriptor, so I recommend the witness.

## 6. Lead decisions

| # | Question | Options | Recommendation |
|---|---|---|---|
| 1 | M20_unmapped | accept equivalence / keep in denominator | Accept; the replacement is killed on both engines |
| 2 | M02_pair_early | accept / require a cycle-exact internal check | Accept; PK-B-04 is stated per tile |
| 3 | M08_wide_sum, "≥ 33 bits" | accept / structural check / out-of-range vector | Accept as functional equivalence and record a structural check of the declared width |
| 4 | Y2 live select | accept / require a live observation | Accept |
| 5 | PK-R-02 deadline for SOFT_RESET in IDLE, DONE, ERROR | clear before reuse / clear at every soft reset | Clear before reuse, written once for all three states; no RTL change |
| 6 | Recovery-only retention | require a pending and live witness / waive | Require the witness; waive the FSM field unless shown reachable |
| 7 | Verilator watchdog replays | accept kills with a longer fixed limit and clean control / keep UNRESOLVED | Accept if rows are in a tracked, verifiable ledger and `M15_gap_release` and `M05_state` both end in a marker; otherwise not ready |
| 8 | PK-L-03 TME and exact 84 shapes | run / waive | Run TME; waive the exact 84 given the seeded shapes and system evidence |
| 9 | Route endpoint queries, waveforms per mutant | run / waive | Waive waveforms; run the query before the board step |
| 10 | Evidence package (G2 to G4, B8 proxies) | fix / accept as recorded | Add a tracked verification path for `c61df6a`, merge or pin the two reports, accept the proxies |

## Limits

Method: Python over copies in an ignored directory, the tracked verifiers with recorded revisions, and source reading. Peer (14/14 on both engines), host (4/4), READY and Yosys results were read, not rerun. Native exit codes are the runner's record and cannot be rebuilt from a log.
