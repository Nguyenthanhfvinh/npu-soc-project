# C3 Part 2 R4 verification and readiness

Production RTL is pinned at `4da1d20`. The production matrix and original mutation campaign use the test and fixture
revision `bad7e44`. The separate P76 focused evidence is preserved in
[C3_P76_FIX.md](C3_P76_FIX.md). The two external evidence reports below are
pinned to `617c5c9`. **Gate 4 readiness: NO.** The baseline functional matrix qualifies. The mutation gate and the open test and lead-review items below block acceptance.

## Second-audit dispositions

| Item | Change and evidence |
|---|---|
| B1, independent reset clear | P76/P77 use controller reset and recovery acknowledgement. P78 samples the pre-edge state at the first collector word following an accepted START. Checks include physical emission state and captured geometry. All five directed cause/timing faults and two state probes were killed on both engines in the focused report. The deadline for a soft reset without controller acknowledgement remains for lead disposition. |
| B2, score alternative mutations independently | The baseline manifest has 87 edit sets before denominator filtering. The audit adds nine separately scored variants with the same qualification fixtures. N=12, 12/16-bit widened-M aliases, non-final-command SLVERR, disabled-VGU span rejection, and coefficient lock in QUIESCE have directed descriptors. The QUIESCE fixture holds a real B pending and reads STATUS=9 on both sides of the attempted coefficient write. Results are below. |
| B3, read volume | `CHK_A_READ_BYTES` and `CHK_B_READ_BYTES` compare actual accepted HP0 R beats to separately derived operand totals in every successful normal job. Packed-A/B use padded or trimmed K counts. WG adds each aligned source-row interval, including a repeated shared boundary beat where required. The peer provides independent one-beat-short controls per operand. RTL read-length controls are `M28_a` and `M28_b`. |
| B4, tracked evidence tools | `adapter/mutation_cases.py`, `mutate.py`, `ready_controls.py`, `run_qualification.py --verify` and `qualification_evidence.py` are tracked. Evidence claims refer to the final revision and the complete matching logs. The audit tooling also tracks resume, Verilator peers, supplemental mutations, reset probes and a six-selection Yosys comparison. |
| B5, stale and partial ledgers | Matrix, READY and mutation runs delete old published ledgers before starting. A complete matrix verifies exact tickets, native status and named markers, fixture identity, HEAD, dirty state, source and log hashes. The progress ledger is separate. Host controls reject missing or partial evidence, edited markers, foreign log paths, changed source, and wrong requirements, as detailed below. |
| B6, coincident-edge witness | `pp_coincident_edge` uses the same Q=2 overlap class over a larger legal shape. At successive background launches it sweeps the read pause over a fixed interval and takes credit only on a directly observed legal coincidence. Single-bank runs receive no overlap credit. |
| B7, effective coefficient writes | Attempt observation still timestamps blocked writes and busy START; validation antecedents use actual CSR commit. A blocked request earns no staging credit. |
| B8, binding proxies | The collector has no separate hold-valid pin. An in-range lane at odd width parity consumes the previously captured even lane, because Wout and tile starts are even. Actual tile-end/pair data and expected output counts check that identification. Background identity is captured on the real launch; both checkers independently use the expected action set and actual completion/retirement deadlines. |
| B9, RTM and previous report wording | The refrozen campaigns each contain 59 rejects. The validation guard is P73–P75. Earlier reports are historical. |

## Gate 4 readiness

A local evidence reference means only the scope stated. The baseline closes the named simulation witnesses. The original and extended mutation results and the remaining tests are reported separately.

| RTM/verification item | Evidence or remaining requirement |
|---|---|
| PK-T-01, collector to pool | P58/P59, `CHK_COL_COORD/DATA/COUNT`, all four N and both activation modes. The frozen CIFAR boundaries and option profiles are also in `C_SYSQUAL.md`. |
| PK-T-02, maxima at four corners | `dir_win00..dir_win11`, signed traps, −128, equal lanes and ramp cases. `CHK_BUF_DATA`, `CHK_C_DATA`. |
| PK-T-03, legal envelope and option crosses | Extreme geometries, exact slot capacity, 512-byte command and M-tail cases, PK × WG × VGU × D2 crosses, exact 65,536 endpoint. `C_SYSQUAL.md` adds single-bank system jobs. |
| PK-T-04, excluded shapes and modes | `rej_chan_n12` complements N=10/N=40 and the earlier directed exclusions. P42/P54/P68, no transactions or scratch activity, exact reason/status. Final mutation disposition follows the scored alternatives. |
| PK-O-01, VGU order and rounding | Stored INT8 collector expectations from exact VGU-Q-05..10 arithmetic, rounding ties, and the independent monotonicity identity. The 33-bit sum is a separate lead disposition below. |
| PK-O-02, signed max and identity | Signed mixed traps with NONE and all −128, separately targeted horizontal/vertical compare mutants. |
| PK-B-01, horizontal pairing | P57 tracks empty hold at tile end. `CHK_BUF_ADDR/DATA` and `CHK_C_DATA` see lane pairing, including straddling Wout. |
| PK-B-02, slots and addressing | P60, exact one-slot versus two-slot shape witnesses, distinct poisoned 512-word RAM contents and full-capacity read/write addressing. Y2 requires lead disposition. |
| PK-B-03, M padding | P59 plus `CHK_BUF_EXTRA`, collector and DDR counts and guard checks on M mod 8 = 4. |
| PK-B-04, final NT and completion | P61/P63/P69, exact per-row emission and read sequence, no data remaining at DONE. One-pair-early requires lead disposition. |
| PK-L-01, NHWC, exact span and guards | `CHK_C_BYTES/DATA/WRITE_ONCE/GUARD`, P30/P40/P41, `C_SYSQUAL.md` direct pool exports and guard verification. |
| PK-L-02, downstream identity | `C_SYSQUAL.md` frozen pool, conv3, flatten, FC, logits and predictions across WG/D2. Local synthetic NHWC also checks every byte. |
| PK-L-03, bypass | VGU→PK→VGU→raw FC, fixed-MNIST replays and `pk_off_staged_range_overlap`; `C3_PART2_R2.md` pins B2/C2 PK-off action traces, and `C_SYSQUAL.md` records repeated PK-off MNIST. The cited C2 report does not identify a dedicated TME replay. Supply that regression or a lead waiver. |
| PK-F-01, DMA limits and boundaries | P20–P43/P65/P70/P71, exact commands, 4 KiB/0xFF8 fixtures, AW/W/B and guards. Conditions for P22/P45 remain in Gate C. |
| PK-F-02, action and read/write accounting | Independent index/launch/retirement checks, `CHK_LAST_DMA_WR_EXACT`, exact A/B accepted R bytes and the swept coincidence. Eight isolated endpoint tickets and both targeted read controls passed. |
| PK-F-03, response order and causality | P43/P56, delayed final B, terminal BRESP error and `bresp_slverr_nonfinal_cmd`, successor success. Fault-to-recovery is a separate bad-BID case. |
| PK-I-01, CSR and protection | P55 and CSR check routine, stage and probe/readback, `lock_coeff_during_quiesce`, known-valid coefficients, unwritable RO/partial and unmapped checks. Host fallback/refusal in `C_SYSQUAL.md`. |
| PK-I-02, capture and busy writes | P73–P75, both forced validation-write peer controls, COLLECT and EMIT, busy protection, sticky rejection, next START captures retained staging. The approved exclusion is only the serialized validation-window stimulus. |
| PK-V-01, reasons and width | Compare both widened-M aliases, all priority classes and the three lead-confirmed literal readings. `CHK_PK_REASON/WG_REASON/ERROR_CODE`. |
| PK-V-02, operand and region checks | P40/P42/P54/P68, alignment/wrap ordering, compact window and packed overlap, last aperture beat and exact single-beat rejection. |
| PK-R-01, abort/isolation | Effective abort phase and HP0 conditions, no DONE, observation of accepted pending responses, bad BID → HOLD → recovery → successful retry. |
| PK-R-02, zero state and job reuse | P76–P78 and sticky geometry/status checks. Physical reset, recovery and reuse closure is in `C3_P76_FIX.md`, with the IDLE/DONE/ERROR acknowledgement scope pending. |
| PK-S-01, capability/options | `C_SYSQUAL.md` host 82/0 and refusal status 18, plus compiled ARM coverage. Physical ARM execution requires separate authorization. |
| PK-S-02, barrier/copies | `C_SYSQUAL.md` checks frozen tensor boundaries and consumers. A live cross-domain ARM publication requires system hardware testing. |
| PK-S-03, poison and exports | `C_SYSQUAL.md` and `CHK_GUARD` verify bytes and guard behavior. Firmware-specific guard/copy mutants remain outside the HDL score. |
| PK-P-01, traffic and ceilings | `C_SYSQUAL.md` verifies 18,432 fewer HP0 bytes per image and matched simulated cycle counts. `C2_RESULTS.md` records +817 LUT, one row RAMB36 and positive WNS/WHS. Board latency/P95 and active ARM time remain NOT_RUN. |
| Independent oracles, freeze and network | The independent oracle agrees on 144 smoke and 176 full descriptors. It lacks physical burst fixtures and masks two fixed-mode payloads. Runtime bus/collector scoreboards and `C_SYSQUAL.md` cover their own scopes. |
| AXI4/Lite and HP0 coverage | Required antecedents per campaign, ≥20 HP0 write properties and READY controls. The external report has 177 checks over 12,853,227 four-state cycles in its system scope. |
| C2 design, CSR generation and exact design-aid cases | `C2_RESULTS.md` records plan, generated sheets, both compilers and 622 ideal jobs. The exact 84 design-aid shapes from `golden_summary.json` need their own replay or a lead waiver. |
| C2 route endpoints | Final route established timing/area and DRC. Dedicated final PK/bypass endpoint queries need a test or waiver. |
| System and board | `C_SYSQUAL.md` at `617c5c9` records 3,221 RTL jobs, 771/1,000 predictions and 100 diagnostic image boundaries. Board/JTAG, firmware A/B timing and measured traffic need separate approval. |
| Requirements approval and waveforms | Gate 3/3b reviews, any equivalences or scope waivers and Gate 4 are lead decisions. No approved WaveJSON comparison is inferred from simulator wave capture. |

## Broadcast transfer-count correction

The first R4 attempt at `fdb9aed` exposed the Packed-A broadcast allocation/transfer distinction at the 65,536-action endpoint. Questa observed 11,010,048 A bytes. The fixture incorrectly expected the 2,752,512-byte allocation for that job, giving `CHK_A_READ_BYTES`. The approved upgrade profile specifies that the address is reused across N tiles but the transfers repeat. The corrected transfer count multiplies the per-tile bytes by MT×NT. Only the endpoint job descriptor changed between the freezes, with identical inputs, pooled bytes, required bins and HDL checks. The original log remains in the interrupted R4 evidence directory.

## Runs and scoring

The original mutation process (PID 23952) stopped when its session closed. The restart checked Windows and WSL for any child still writing the evidence directory and found none. The archived
snapshot matches the first 138 rows byte for byte. The live ledger added one
complete row, the Verilator `M18_bad_k` kill. The detached resume (launcher PID 32296) re-verified
all 139 rows against their logs, source, fixtures and revision before
continuing with the 37 remaining Verilator variants. It used the same
tracked compile, replay, diagnostic and final acceptance code. The original
matrix and READY ledgers were retained.

The tracked verifier accepted 60 tickets at `bad7e44` with a clean
worktree, matching source and fixture hashes, matching log hashes and
native exit 0. The 48 matrix rows had no scoreboard errors, SVA failures,
or unexercised required antecedents. Smoke and the full shard hit 102/102
bins in ping-pong and 99/99 in single-bank. The full endpoint carries its
separate 65,536-action identity witness. Isolated endpoint and fault
tickets have projected antecedent obligations and make no campaign-bin
claim. The fault tickets are checked for deliberate failure rather than
for the normal-job clean marker. P71/P72 were clean and exercised
on every matrix run. P20?P43 contributed 23 exercised write properties.
The P22 B stability antecedent is the unexercised legal-response case,
and P71 is counted separately as documented in C3_PART2_R3.md. P22/P45 stability stayed enabled under the previously
approved conditional antecedent exclusions. All 24 ping-pong campaign
runs found real coincidence after the sweep, at delay 59 on this binding.
All four fault tickets, including both Verilator banks, have native exit 0,
the named `P_B_ID_MATCH` violation and the explicit recovery witness
`bad_bid=1 fault_hold=1 recovered=1`.

Matrix runner exit: `0`. PASS rows observed: 48/48.
HP0 write requirements exercised: 23 to 23 in recorded campaign rows.

| Engine | Bank | Fixture | BP | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---:|---|---|---|
| questa | single | smoke | 0 | PASS | PASS | PASS |
| questa | single | smoke | 1 | PASS | PASS | PASS |
| questa | single | full | 0 | PASS | PASS | PASS |
| questa | single | full | 1 | PASS | PASS | PASS |
| questa | pingpong | smoke | 0 | PASS | PASS | PASS |
| questa | pingpong | smoke | 1 | PASS | PASS | PASS |
| questa | pingpong | full | 0 | PASS | PASS | PASS |
| questa | pingpong | full | 1 | PASS | PASS | PASS |
| verilator | single | smoke | 0 | PASS | PASS | PASS |
| verilator | single | smoke | 1 | PASS | PASS | PASS |
| verilator | single | full | 0 | PASS | PASS | PASS |
| verilator | single | full | 1 | PASS | PASS | PASS |
| verilator | pingpong | smoke | 0 | PASS | PASS | PASS |
| verilator | pingpong | smoke | 1 | PASS | PASS | PASS |
| verilator | pingpong | full | 0 | PASS | PASS | PASS |
| verilator | pingpong | full | 1 | PASS | PASS | PASS |

| Engine | Bank | Check | BP | Seed | Verdict |
|---|---|---|---:|---:|---|
| questa | pingpong | fault | 0 | 1 | EXPECTED_FAULT_RECOVERED |
| questa | pingpong | endpoint | 0 | 1 | ISOLATED_PASS |
| verilator | pingpong | fault | 0 | 1 | EXPECTED_FAULT_RECOVERED |
| verilator | pingpong | endpoint | 0 | 1 | ISOLATED_PASS |
| verilator | pingpong | endpoint | 1 | 1 | ISOLATED_PASS |
| verilator | pingpong | endpoint | 1 | 2 | ISOLATED_PASS |
| questa | single | fault | 0 | 1 | EXPECTED_FAULT_RECOVERED |
| questa | single | endpoint | 0 | 1 | ISOLATED_PASS |
| verilator | single | fault | 0 | 1 | EXPECTED_FAULT_RECOVERED |
| verilator | single | endpoint | 0 | 1 | ISOLATED_PASS |
| verilator | single | endpoint | 1 | 1 | ISOLATED_PASS |
| verilator | single | endpoint | 1 | 2 | ISOLATED_PASS |

READY controls passed. All eight drops were killed and four clean calibrations passed (exit `0`).
Questa peer controls passed 14/14 (exit `0`). Host ledger acceptance controls passed 4/4.
Independent manifests: 144 smoke and 176 full, zero mismatches in the checked fields.

Mutation runner exit: `1`. Recorded architectural fault rows: 174/174.

| Engine | Requirement | Killed | Survived | Unresolved or compile fail | NOT_RUN | Score | Gate |
|---|---|---:|---:|---:|---:|---:|---|
| questa | PK-B-01 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-B-02 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-B-03 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-B-04 | 1 | 1 | 0 | 0 | 50.0% | BELOW |
| questa | PK-F-01 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-F-02 | 7 | 0 | 1 | 0 | 87.5% | MEETS |
| questa | PK-F-03 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-I-01 | 3 | 1 | 0 | 0 | 75.0% | BELOW |
| questa | PK-I-02 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-L-01 | 8 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-L-02 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-L-03 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-O-01 | 5 | 1 | 0 | 0 | 83.3% | BELOW |
| questa | PK-O-02 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-P-01 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-R-01 | 5 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-R-02 | 9 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-S-01 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-S-02 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-S-03 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-T-01 | 7 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-T-02 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-T-03 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-T-04 | 13 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-V-01 | 18 | 0 | 0 | 0 | 100.0% | MEETS |
| questa | PK-V-02 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-B-01 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-B-02 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-B-03 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-B-04 | 1 | 1 | 0 | 0 | 50.0% | BELOW |
| verilator | PK-F-01 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-F-02 | 7 | 0 | 1 | 0 | 87.5% | MEETS |
| verilator | PK-F-03 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-I-01 | 3 | 1 | 0 | 0 | 75.0% | BELOW |
| verilator | PK-I-02 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-L-01 | 8 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-L-02 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-L-03 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-O-01 | 5 | 1 | 0 | 0 | 83.3% | BELOW |
| verilator | PK-O-02 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-P-01 | 4 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-R-01 | 5 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-R-02 | 8 | 0 | 1 | 0 | 88.9% | MEETS |
| verilator | PK-S-01 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-S-02 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-S-03 | 2 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-T-01 | 7 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-T-02 | 6 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-T-03 | 3 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-T-04 | 13 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-V-01 | 18 | 0 | 0 | 0 | 100.0% | MEETS |
| verilator | PK-V-02 | 4 | 0 | 0 | 0 | 100.0% | MEETS |

The score reaches a requirement gate only after its complete denominator is present.

| Variant | Questa | Verilator |
|---|---|---|
| M02 | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `P_SLOT_NO_OVERWRITE`) | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `P_SLOT_NO_OVERWRITE`) |
| M03 | KILLED (`CHK_EMIT_TILE`, `P_EMIT_LAST_NT`) | KILLED (`CHK_EMIT_TILE`, `P_EMIT_LAST_NT`) |
| M04 | KILLED (`CHK_CMD_ADDR`, `CHK_GUARD`, `P_AW_PK_CONTIGUOUS`) | KILLED (`CHK_CMD_ADDR`, `CHK_GUARD`, `P_AW_PK_CONTIGUOUS`) |
| M05 | KILLED (`CHK_C_DATA`) | KILLED (`CHK_C_DATA`) |
| M06 | KILLED (`P_DONE_AFTER_B`) | KILLED (`P_DONE_AFTER_B`) |
| M08 | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M09 | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M10 | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) |
| M11 | KILLED (`CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_BUF_EXTRA`) | KILLED (`CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_BUF_EXTRA`) |
| M12 | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) |
| M13 | KILLED (`CHK_CMD_BYTES`, `CHK_CMD_SIZE`, `P_CMD_MAX512`) | KILLED (`CHK_CMD_BYTES`, `CHK_CMD_SIZE`, `P_CMD_MAX512`) |
| M14 | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`, `P_W_FULL_STRB`) | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`, `P_W_FULL_STRB`) |
| M15 | KILLED (`CHK_ACTIONS`, `CHK_ACTION_COUNT`) | KILLED (`CHK_ACTIONS`, `CHK_ACTION_COUNT`) |
| M16 | KILLED (`CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS`) | KILLED (`CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS`) |
| M17 | KILLED (`CHK_DONE_STATUS`) | KILLED (`CHK_DONE_STATUS`) |
| M18 | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M19 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M20 | KILLED (`CHK_CSR_PARTIAL_PK_GEOM`, `CHK_CSR_PARTIAL_PK_GEOM_NOEFF`, `P_CSR_READBACK`) | KILLED (`CHK_CSR_PARTIAL_PK_GEOM`, `CHK_CSR_PARTIAL_PK_GEOM_NOEFF`, `P_CSR_READBACK`) |
| M21 | KILLED (`CHK_BUSY_START_REJECT`) | KILLED (`CHK_BUSY_START_REJECT`) |
| M22 | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`, `CHK_DIFF_C`, `CHK_DONE_STATUS`) | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`, `CHK_DIFF_C`, `CHK_DONE_STATUS`) |
| M23 | KILLED (`CHK_C_DATA`, `CHK_EMIT_RD_DATA`) | KILLED (`CHK_C_DATA`, `CHK_EMIT_RD_DATA`) |
| M24 | KILLED (`CHK_C_BYTES`, `CHK_C_WRITE_ONCE`) | KILLED (`CHK_C_BYTES`, `CHK_C_WRITE_ONCE`) |
| M25 | KILLED (`CHK_DIRECT_OVERLAP_MISSING`) | KILLED (`CHK_DIRECT_OVERLAP_MISSING`) |
| M26 | KILLED (`CHK_ABORT_NEW_EMISSION`) | KILLED (`CHK_ABORT_NEW_EMISSION`) |
| M27 | KILLED (`CHK_PK_STS_CLEAR_ON_START`) | KILLED (`CHK_PK_STS_CLEAR_ON_START`) |
| M01_h | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M01_v | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M05a | KILLED (`P_POOL_RESET_CLEAR`) | KILLED (`P_POOL_RESET_CLEAR`) |
| M05b | KILLED (`P_POOL_RECOVERY_CLEAR`) | KILLED (`P_POOL_RECOVERY_CLEAR`) |
| M05c | KILLED (`P_POOL_RECOVERY_CLEAR`, `P_POOL_RESET_CLEAR`) | KILLED (`P_POOL_RECOVERY_CLEAR`, `P_POOL_RESET_CLEAR`) |
| M05d | KILLED (`P_POOL_START_CLEAR`) | KILLED (`P_POOL_START_CLEAR`) |
| M05e | KILLED (`P_POOL_RESET_CLEAR`) | KILLED (`P_POOL_RESET_CLEAR`) |
| M05f | KILLED (`CHK_RECOVERY_CAPTURED_GEOMETRY`, `CHK_RESET_CAPTURED_GEOMETRY`) | KILLED (`CHK_RECOVERY_CAPTURED_GEOMETRY`, `CHK_RESET_CAPTURED_GEOMETRY`) |
| M05g | KILLED (`P_POOL_RECOVERY_CLEAR`, `P_POOL_RESET_CLEAR`) | KILLED (`P_POOL_RECOVERY_CLEAR`, `P_POOL_RESET_CLEAR`) |
| M05_state | KILLED (`P_POOL_RESET_CLEAR`, `P_POOL_START_CLEAR`) | UNRESOLVED (`P_POOL_RESET_CLEAR`, `P_POOL_START_CLEAR`) |
| M05_pipe | KILLED (`P_POOL_RESET_CLEAR`) | KILLED (`P_POOL_RESET_CLEAR`) |
| M05_hold | KILLED (`P_POOL_RESET_CLEAR`, `P_POOL_START_CLEAR`) | KILLED (`P_POOL_RESET_CLEAR`, `P_POOL_START_CLEAR`) |
| M07_00 | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M07_01 | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M07_10 | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M07_11 | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) | KILLED (`CHK_BUF_DATA`, `CHK_C_DATA`) |
| M08_trunc_acc | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M08_wide_sum | SURVIVED | SURVIVED |
| M09_raw | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M09_no_bias | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M13_page | KILLED (`P_AW_4K`) | KILLED (`P_AW_4K`) |
| M14_zero | KILLED (`CHK_C_BYTES`, `P_W_FULL_STRB`) | KILLED (`CHK_C_BYTES`, `P_W_FULL_STRB`) |
| M15_silent | KILLED (`CHK_ACTION_COUNT`, `CHK_ACTION_SEQ`, `P_ACTION_MONOTONIC`) | KILLED (`CHK_ACTION_COUNT`, `CHK_ACTION_SEQ`, `P_ACTION_MONOTONIC`) |
| M16_nonfinal | KILLED (`CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS`) | KILLED (`CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS`) |
| M18_bad_k | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M18_scratch | KILLED (`CHK_REJECT_QUIET`, `P_REJECT_NO_SCRATCH`) | KILLED (`CHK_REJECT_QUIET`, `P_REJECT_NO_SCRATCH`) |
| M19_hout_odd | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_wout_odd | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_hout_zero | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M19_wout_high | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_op1 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_op2 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_op3 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_n10 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_n12 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M19_n40 | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M19_fixed | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M19_raw | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M18_m12 | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) | KILLED (`CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS`) |
| M18_m16 | KILLED (`CHK_PK_REASON`) | KILLED (`CHK_PK_REASON`) |
| M20_unmapped | SURVIVED | SURVIVED |
| M20_busy | KILLED (`CHK_BUSY_COEFF_PROTECT`) | KILLED (`CHK_BUSY_COEFF_PROTECT`) |
| M20_quiesce | KILLED (`CHK_QUIESCE_COEFF_PROTECT`) | KILLED (`CHK_QUIESCE_COEFF_PROTECT`) |
| M21_live_wout | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) |
| M21_live_pk | KILLED (`CHK_BUF_COUNT`, `CHK_CMD_COUNT`, `CHK_C_BYTES`, `CHK_C_DATA`) | KILLED (`CHK_BUF_COUNT`, `CHK_CMD_COUNT`, `CHK_C_BYTES`, `CHK_C_DATA`) |
| M21_live_relu | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M21_drop_stage | KILLED (`CHK_C_DATA`, `CHK_STAGE_READBACK_PK_GEOM`, `P_CSR_READBACK`) | KILLED (`CHK_C_DATA`, `CHK_STAGE_READBACK_PK_GEOM`, `P_CSR_READBACK`) |
| M22_range | KILLED (`CHK_AW_ON_REJECT`, `CHK_ERROR_CODE`, `CHK_REJECT_STATUS`) | KILLED (`CHK_AW_ON_REJECT`, `CHK_ERROR_CODE`, `CHK_REJECT_STATUS`) |
| M28_a | KILLED (`CHK_A_READ_BYTES`) | KILLED (`CHK_A_READ_BYTES`) |
| M28_b | KILLED (`CHK_B_READ_BYTES`) | KILLED (`CHK_B_READ_BYTES`) |
| M04_stride | KILLED (`CHK_CMD_ADDR`, `CHK_GUARD`) | KILLED (`CHK_CMD_ADDR`, `CHK_GUARD`) |
| M08_half_up | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M08_neg127 | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M09_lane | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) | KILLED (`CHK_COL_DATA`, `CHK_C_DATA`) |
| M11_nt3 | KILLED (`CHK_BUF_EXTRA`) | KILLED (`CHK_BUF_EXTRA`) |
| M15_report | KILLED (`CHK_ACTION_SEQ`, `P_ACTION_MONOTONIC`) | KILLED (`CHK_ACTION_SEQ`, `P_ACTION_MONOTONIC`) |
| M15_outside_store | UNRESOLVED | UNRESOLVED |
| M22_vgu | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`) | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`) |
| M22_raw | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`) | KILLED (`CHK_C_BYTES`, `CHK_C_DATA`) |
| M23_tile | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) | KILLED (`CHK_BUF_ADDR`, `CHK_C_DATA`) |
| M24_vgu_volume | KILLED (`CHK_CMD_COUNT`, `CHK_C_BYTES`, `CHK_GUARD`) | KILLED (`CHK_CMD_COUNT`, `CHK_C_BYTES`, `CHK_GUARD`) |
| M02_pair_early | SURVIVED | SURVIVED |

### Audit additions

Tooling commit c61df6a. Supplemental verifier exit 0. Runner exit 1. Finalized ledger **accepted**.

| Variant | Engine | Verdict | Named diagnostic |
|---|---|---|---|
| M21_busy_launch | questa | KILLED | CHK_ACTION_COUNT, CHK_BUSY_START_REJECT, CHK_C_DATA |
| M21_busy_launch | verilator | UNRESOLVED | CHK_BUSY_START_REJECT, CHK_C_DATA |
| M03_nt1_of3 | questa | KILLED | CHK_C_DATA, CHK_EMIT_TILE, P_EMIT_LAST_NT |
| M03_nt1_of3 | verilator | KILLED | CHK_C_DATA, CHK_EMIT_TILE, P_EMIT_LAST_NT |
| M05_recovery_retention | questa | SURVIVED |  |
| M05_recovery_retention | verilator | SURVIVED |  |
| M28_wg_row_extra | questa | KILLED | CHK_AR_RANGE, CHK_A_READ_BYTES |
| M28_wg_row_extra | verilator | KILLED | CHK_AR_RANGE, CHK_A_READ_BYTES |
| M15_gap_release | questa | KILLED | CHK_RETIRE_BEFORE_ROW_B, P_NO_TILE_OVERLAP |
| M15_gap_release | verilator | UNRESOLVED | CHK_RETIRE_BEFORE_ROW_B, P_NO_TILE_OVERLAP |
| M15_outside_store_with_payload | questa | KILLED | CHK_AW_RANGE, P_WR_IN_WRITE_C |
| M15_outside_store_with_payload | verilator | KILLED | CHK_AW_RANGE, P_WR_IN_WRITE_C |
| M20_OKAY_270c | questa | KILLED | CHK_CSR_SLVERR_RD, CHK_CSR_SLVERR_WR |
| M20_OKAY_270c | verilator | KILLED | CHK_CSR_SLVERR_RD, CHK_CSR_SLVERR_WR |
| M22_fixed_only | questa | KILLED | CHK_C_BYTES, CHK_C_DATA, CHK_DIFF_C, CHK_DONE_STATUS |
| M22_fixed_only | verilator | KILLED | CHK_C_BYTES, CHK_C_DATA, CHK_DIFF_C, CHK_DONE_STATUS |
| Y2_live_select | questa | SURVIVED |  |
| Y2_live_select | verilator | SURVIVED |  |

Extended scores use the combined manifest, retaining every unresolved, surviving or unrun ticket. The conditional column removes the four equivalence candidates if the lead accepts all four. The historical outside-store probe and reset-state timeout stay in both denominators.

| Engine | Requirement | Original | Extended | If all four equivalences approved | Extended gate |
|---|---|---:|---:|---:|---|
| questa | PK-B-01 | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | MEETS |
| questa | PK-B-02 | 3/3 (100.0%) | 3/4 (75.0%) | 3/3 (100.0%) | BELOW |
| questa | PK-B-03 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| questa | PK-B-04 | 1/2 (50.0%) | 2/3 (66.7%) | 2/2 (100.0%) | BELOW |
| questa | PK-F-01 | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | MEETS |
| questa | PK-F-02 | 7/8 (87.5%) | 10/11 (90.9%) | 10/11 (90.9%) | MEETS |
| questa | PK-F-03 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| questa | PK-I-01 | 3/4 (75.0%) | 4/5 (80.0%) | 4/4 (100.0%) | BELOW |
| questa | PK-I-02 | 6/6 (100.0%) | 7/7 (100.0%) | 7/7 (100.0%) | MEETS |
| questa | PK-L-01 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | MEETS |
| questa | PK-L-02 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| questa | PK-L-03 | 4/4 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| questa | PK-O-01 | 5/6 (83.3%) | 5/6 (83.3%) | 5/5 (100.0%) | BELOW |
| questa | PK-O-02 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| questa | PK-P-01 | 4/4 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| questa | PK-R-01 | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| questa | PK-R-02 | 9/9 (100.0%) | 9/10 (90.0%) | 9/10 (90.0%) | MEETS |
| questa | PK-S-01 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| questa | PK-S-02 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| questa | PK-S-03 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| questa | PK-T-01 | 7/7 (100.0%) | 7/7 (100.0%) | 7/7 (100.0%) | MEETS |
| questa | PK-T-02 | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | MEETS |
| questa | PK-T-03 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| questa | PK-T-04 | 13/13 (100.0%) | 13/13 (100.0%) | 13/13 (100.0%) | MEETS |
| questa | PK-V-01 | 18/18 (100.0%) | 18/18 (100.0%) | 18/18 (100.0%) | MEETS |
| questa | PK-V-02 | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | MEETS |
| verilator | PK-B-01 | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | MEETS |
| verilator | PK-B-02 | 3/3 (100.0%) | 3/4 (75.0%) | 3/3 (100.0%) | BELOW |
| verilator | PK-B-03 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| verilator | PK-B-04 | 1/2 (50.0%) | 2/3 (66.7%) | 2/2 (100.0%) | BELOW |
| verilator | PK-F-01 | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | MEETS |
| verilator | PK-F-02 | 7/8 (87.5%) | 9/11 (81.8%) | 9/11 (81.8%) | BELOW |
| verilator | PK-F-03 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| verilator | PK-I-01 | 3/4 (75.0%) | 4/5 (80.0%) | 4/4 (100.0%) | BELOW |
| verilator | PK-I-02 | 6/6 (100.0%) | 6/7 (85.7%) | 6/7 (85.7%) | MEETS |
| verilator | PK-L-01 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | MEETS |
| verilator | PK-L-02 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| verilator | PK-L-03 | 4/4 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| verilator | PK-O-01 | 5/6 (83.3%) | 5/6 (83.3%) | 5/5 (100.0%) | BELOW |
| verilator | PK-O-02 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| verilator | PK-P-01 | 4/4 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| verilator | PK-R-01 | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | MEETS |
| verilator | PK-R-02 | 8/9 (88.9%) | 8/10 (80.0%) | 8/10 (80.0%) | BELOW |
| verilator | PK-S-01 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| verilator | PK-S-02 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| verilator | PK-S-03 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| verilator | PK-T-01 | 7/7 (100.0%) | 7/7 (100.0%) | 7/7 (100.0%) | MEETS |
| verilator | PK-T-02 | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | MEETS |
| verilator | PK-T-03 | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| verilator | PK-T-04 | 13/13 (100.0%) | 13/13 (100.0%) | 13/13 (100.0%) | MEETS |
| verilator | PK-V-01 | 18/18 (100.0%) | 18/18 (100.0%) | 18/18 (100.0%) | MEETS |
| verilator | PK-V-02 | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | MEETS |

verilator M21_busy_launch was unresolved (native exit 124, 0 result markers). A named diagnostic without an accepted run marker receives no credit.

verilator M15_gap_release was unresolved (native exit 124, 0 result markers). A named diagnostic without an accepted run marker receives no credit.

Extended score below 85%: questa PK-B-02 (3/4), questa PK-B-04 (2/3), questa PK-I-01 (4/5), questa PK-O-01 (5/6), verilator PK-B-02 (3/4), verilator PK-B-04 (2/3), verilator PK-F-02 (9/11), verilator PK-I-01 (4/5), verilator PK-O-01 (5/6), verilator PK-R-02 (8/10).
Below 85% even if all four equivalences are approved: verilator PK-F-02 (9/11), verilator PK-R-02 (8/10).

The recovery-only mutant retains pending emission, live slot and FSM. Its survivor demonstrates that a dirty recovery event alone does not give field-by-field coverage. The credited recovery witness is dirty in the hold/coordinates. A dedicated field-bearing recovery test or a documented reachability disposition is still needed.

### Reset probes

Probe tool native exit 0.

- questa clean PASS 0
- questa M05_state KILLED 0 ['P_POOL_RESET_CLEAR']
- verilator clean PASS 0
- verilator M05_state KILLED 0 ['P_POOL_RESET_CLEAR']
- `S10 0 ['C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0 sva_unexercised=7 cov=14/102 seed=1 bp=0']`
- `S10 BEFORE status=4 pending=1 live=1 fsm=0 ack=0`
- `S10 AFTER status=16 pending=1 live=1 fsm=0 ack=0`

The isolated replay supplies diagnostic evidence and leaves the historical UNRESOLVED result intact. S10 issues SOFT_RESET while STATUS is ERROR before clearing the error IRQ. The CSR transitioned from ERROR (4) to IDLE (16) with pending emission and slot ownership still set. The pool FSM was already idle and no controller reset acknowledgement occurred. This is a direct observation of the ERROR path. IDLE and DONE share the relevant CSR transition in the pinned source. The lead must decide whether this state violates PK-R-02 before reuse.

Verilator peer exit: `0`. The scratch command adapter runs the unchanged peer assertions.
Yosys resample exit: `0`.
Tracked mutation ledger verification exit: `0`.

Retained execution ledgers and raw logs are in the ignored R4 evidence bundle. The fixture and simulator provenance verifier runs on the test revision recorded above. No production RTL or previous report was changed.

Verilator peer summary: Ran 14 tests in 153.002s, OK.

Yosys equivalence-sanity outcomes (0 is the clean control).

- `0 CLEAN 0 [('0', '19742', '1068')]`
- `1 DETECTED_SAMPLE 0 [('673', '19742', '1068')]`
- `2 SURVIVED_SAMPLE 0 [('0', '19742', '1068')]`
- `3 SURVIVED_SAMPLE 0 [('0', '19742', '1068')]`
- `4 DETECTED_SAMPLE 0 [('15387', '19742', '1068')]`
- `5 SURVIVED_SAMPLE 0 [('0', '19742', '1068')]`
- `6 DETECTED_SAMPLE 0 [('10376', '19742', '1068')]`

Seed 17 produced six distinct samples. Three changed observations and three survived. Y2 changes the live-clear selector, Y3 changes an address bit above the physical HP0 width, and Y5 changes an address bit that the sample footprint leaves zero. All six remain in the sample outcomes. The source-level Y2 model is a separate scored variant.

### Negative-control triage

- `M20_unmapped` changes response decoding inside `m_zed_ctrl_csr.sv`. The
  platform wrapper's `ctrl_sel` excludes 0x270C, and the default extension
  response still reports SLVERR. The mutant therefore cannot change the
  observable access. It stays in the tracked denominator. The supplemental
  `M20_OKAY_270c` changes the wrapper response at that address only and
  tests the genuine read and write SLVERR obligation.
- `M15_outside_store` reroutes a READ_B to a write but supplies no valid
  C payload outside WRITE_C. The platform cannot forward the resulting
  transaction to HP0, so no prohibited physical AW is seen. The failing run
  reports unrelated errors. Verilator timed out with exit 124 before a
  result marker and also reported neither named diagnostic. Both outcomes
  remain unresolved in the tracked score.
  The supplemental outside-store test also supplies write data, so it can
  exercise the actual HP0 boundary. The gap-release test targets early
  logical retirement after a successful non-final pool command.
- `M08_wide_sum` and `M02_pair_early` remain in the scored denominator.
  The completed smoke and full-shard logs show native exit 0 and a clean
  PASS for each surviving replay. Their legal-input equivalence arguments
  follow below.
- Verilator `M05_state` reported `P_POOL_RESET_CLEAR` during the EMIT
  abort and `P_POOL_START_CLEAR` at the following job. Retaining the
  emission FSM prevents later jobs from completing. The simulator hit
  the 300-second watchdog (native exit 124) before a result marker.
  The full tracked replay remains unresolved. An isolated abort replay,
  if conclusive, is separate evidence for the targeted assertion.

## Equivalence candidates for lead sign-off

| Variant | Argument and limits |
|---|---|
| Y2, invert the final-response select for the `live_q` clear mux | The sampled Yosys netlist negates `dma_done_valid_i` only on `_024_`, the next-value mux for the live-slot encoding. The independent pending-bit mux `_128_`, SRAM address, FSM, acknowledgement and command outputs keep their original select. In E_WAIT, neither read addressing nor the command progression uses the live vector. No subsequent tile can collect into that storage until the final B retires WRITE_C. Once COLLECT can write another row, it sets that row's slot live before it can create a new pending row; only E_IDLE entry tests live for that pending row. The old slot's indicator may differ during the final wait, but the storage remains unavailable to the next tile and DDR data, protocol, and later admission agree. Reset/recovery clears both. This argument is for the legal C interface including the serialization rule, not arbitrary standalone overlapping commands. |
| Assert the internal completion marker one horizontal pair early | The exclusive endpoint of a completing odd physical row is `(2py+2)W`. With even W this is divisible by four, so the last pair starts at residue 2 or 6 modulo eight. The previous pair is in the same M tile. The early mark is still in NT−1, and that tile completes every pair and drains its row update pipeline before WRITE_C can issue. Buffer, HP0 output, action ordering and completion are equal for legal job traces. If the lead intends PK-B-04 to mandate cycle accuracy for a private pending tag, this is a structural violation and needs a direct check rather than a functional equivalence. |
| Reduce the VGU accumulator-plus-bias sum to 32 bits | PK-T-01 imports VGU-Q-05..10. With signed INT8, K ≤ 4,096 and VGU-Q-06 `abs(bias) ≤ 2^30`, `abs(acc+bias) ≤ 4096 × 16384 + 2^30 = 1,140,850,688 < 2^31`. A legal black-box vector cannot distinguish 32/33-bit addition. VGU-Q-06 still states at least 33 bits structurally, and VGU-Q-13 governs out-of-contract inputs. A stimulus with unbounded bias and invented normal output would not qualify PK-O-01. The lead can require structural proof or define a separate invalid-coefficient rejection witness. |
| 0x270C unreachable edit | The wrapper gates the generated CSR block off at that offset whether or not the generated response changes. Retain M20_unmapped in the denominator until lead disposition. |
| Soft-reset completion boundary without acknowledgement | The IDLE, DONE and ERROR paths in npu_csr.sv can enter IDLE without a controller reset acknowledgement. P76 excludes reset acknowledgement during isolation. P77 checks the subsequent recovery. Decide the PK-R-02 deadline for these cases and whether a pre-reuse clear suffices. See S10 for the ERROR state observation. |
| B8 observation proxies | Hold parity and launch-latched background identity follow legal order and are cross-checked against data, count and event deadlines. Decide whether additional physical observation is required. |
| Exact 84 C2 design-aid cases | C2_RESULTS reports independent stimuli and subsystem evidence. The exact golden-summary set needs replay or a scope waiver. |
| Dedicated post-route PK and bypass queries | C2_RESULTS establishes timing, utilization and RAM inference. Separate endpoint queries remain open. |
| TME legacy replay | The cited C2 report does not identify a dedicated TME suite. |
| Per-variant waveform retention | The tracked mutation evidence consists of seeds, native exits, named diagnostics and replay logs. It contains no per-variant waveforms. |
| Recovery-only field witness | A dirty recovery event earns cause credit. A state-specific test still needs a legal recovery carrying pending emission, a live slot and active FSM together, or a reachability proof and scoped waiver. See the recovery retention experiment. |
| Physical ARM and board metrics | Separate approval is required for live publication, latency, P95 and measured traffic. |

All equivalence candidates remain in their applicable denominators pending lead approval.



## Evidence provenance

The original verifier at bad7e44 accepted 176 mutation records, including
both clean controls. The original runner derived the overall score exit
1 from the 85% per-requirement threshold. The three baseline requirements
below 85% on both engines are PK-B-04 (1/2), PK-O-01 (5/6), and PK-I-01
(3/4). Original outcomes were 83 killed, 3 survived, 1 unresolved on
Questa and 82 killed, 3 survived, 2 unresolved on Verilator. The first 138
rows match the pre-stop read-only archive byte for byte. Across engines the
sets of failed jobs match for all variants except M05_state and
M15_outside_store. Those two runs terminate at different points.

The strengthened verifier recomputed committed-source fingerprints, exact
log paths, transcript markers, logged simulator identity and expected
requirements before accepting the archived matrix, READY and mutation ledgers.
It rejected seven controls for a partial ledger, wrong mutant fingerprint,
timeout rewritten as a kill, wrong mutant ID log, altered compile-fail
requirements, wrong simulator identity, and missing transcript marker.
The runner captures the native exit. Simulator text alone cannot
independently reconstruct it.

The combined Git-tree listing SHA-256 of the 31 production RTL, design SVA,
C3 adapter, testbench, oracle and coverage-manifest objects was
0c9c2dc86980d5d9a8279b41e872b9af04baf4e7e0bf4c07840038e011adfde4
at bad7e44 and c61df6a. The RTL and design assertion diff to 4da1d20 is
empty. The audit additions use the same fixture roots with aggregate hashes
a4d5fb8fa276a649c9680e8c231c20dbb598480ad1c651c64e427ab92e2bf266
(smoke) and 009c0e5061c4c94f2639e7ab1e951a668b996a56cbd5afe7bad90fc47c4d2d54
(full). Existing records and classifications are intact.

The ledger and exact marker evidence are reproduced with
dv/adapter/mutate.py in verification mode. The historical flags are
--historical-revision bad7e44 --historical-windows-dv. The incremental
run additionally passes --baseline with the original evidence root. Its
ledger records the clean c61df6a revision, source hash
6c9151c6ab8f5869deb3b187c49a6f922ac28e38bcf1abc4465d715189b2af8e.

The original verifier needs a checkout at the recorded clean revision with
its original checkout bytes. The current verifier reproduces the archived
Windows DV line endings from the commit for historical re-verification.
The two evidence roots end in c3-p76/r4-final and c3-p76/r4-audit3
relative to obj_dir. The original ledgers and logs remain separate from
the supplemental controls.

Verilator peer controls passed all 14 tests in 153 seconds, using the same
peer assertions as Questa and native process exit status. The command
adapter is tracked in dv/adapter/verilator_peer.py. The Yosys sample
provides netlist sensitivity against its clean reference. Sample sensitivity
supplies no architectural mutation score credit. A survivor in an
isolated sample may be outside its addressed data or control trajectory.
An exact equivalence or a waived scope still needs approval.

Board and JTAG, physical ARM regressions and performance numbers, exact
C2 84-design-aid replay coverage, a dedicated final-route endpoint replay,
and any other unlisted evidence remain NOT_RUN. Current evidence does
not support Gate 4 approval.
