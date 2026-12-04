# C3 Part 2 R3 verification and Gate 4 readiness

Production RTL remains pinned to `4da1d20`. Runtime DV and the fixture refreeze
are at `9c8734d`, following [R2](C3_PART2_R2.md) at `e3f6560`. Gate 4 awaits
lead disposition. This report records local executed evidence separately from
pinned prior reports.

## Validation exclusion and HP0 reconciliation

The lead approved only `restage_phase_val` at the serialized AXI-Lite
attachment. The audit observed four validation edges ending at 1246 after
START acceptance at 1242. The outer bridge can capture the next address
and data at 1245 at the earliest. The core consumes main-CSR staging at
1247, a one-cycle margin. The generated extension CSR accepts later and the
R2 earliest probe observed PK_GEOM at 1249. P73?P75 require positive,
independent validation, effective main staging and effective extension
staging antecedents in every run. The peer forces a main descriptor write
and an extension PK_GEOM write into validation separately. Each case must
trip the window assertion and its named write-path assertion. The former
validation pair restages during COLLECT and still checks coefficient
protection, busy START and retained next-START consumption. COLLECT and
EMIT keep their required phase credits.

The lead also accepted the coincident COMPUTE edge under PK-F-02 with the
audit's exact causal restriction. `pp_coincident_edge` holds issuance of new
HP0 R beats for the directed interval while honoring outstanding RVALID.
The real background completion and foreground retirement precede the
deferred report, and the report coincides with the next COMPUTE launch.
Required ping-pong bins separately credit READ_A and READ_B passing that
compute. Single bank accepts no overlap events.

The refrozen campaigns have 137 smoke jobs and 169 full jobs. Ping-pong
requires 102 smoke and 103 full bins. Single bank requires 99 and 100.
Full-shard acceptance is provisional until the same simulator/bank has its
exact endpoint evidence. Ideal seed 1 is run in all four combinations.
Verilator also runs randomized seeds 1 and 2 in both banks. The isolated
endpoint and fault replays have exact case identities and no campaign-bin
credit. The pre-audit R3 matrix and mutation runs are superseded.

The prior 24 count at `51d7e06` combined the 23 exercised P20–P43 assertions
with P71 `P_B_READY_ON_VALID`. At `e3f6560` the first column counted only
P20–P43 and P71 was reported separately. P22 `P_B_STABLE` had zero antecedents
in both production matrices. P71 remained exercised, and the threshold of
20 exercised HP0 write checks was met. P22/P45 stability remains enabled
under the existing conditional lead decision. Directed malformed-B fault
recovery and the named READY controls are shown separately.

## Gate 4 readiness

The dispositions below apply to the cited evidence scope. The pinned
`C2_RESULTS.md` and `C_SYSQUAL.md` are from `617c5c9`. Lead approval remains open. Host emulation evidence covers host execution.

| RTM or verification item | Disposition | Named evidence and remaining scope |
|---|---|---|
| PK-T-01, VGU collector input and logical shape | Closed for synthetic baseline | `CHK_COL_COORD/DATA/COUNT` and P58/P59, all N and RELU/NONE bins. `C_SYSQUAL` adds byte-exact frozen CIFAR boundaries and the four option profiles. |
| PK-T-02, four pooling corners and signed maximum | Closed for directed baseline | `dir_win00..11`, all-equal, all −128, mixed-sign and ramp witnesses, `CHK_C_DATA` and `CHK_BUF_DATA`. |
| PK-T-03, limits and option cross | Closed for directed baseline | `CHK_C_BYTES`, P65, Wout/Hout/M/slot edges, all 16 PK × WG × VGU × D2 bins and all four exact endpoints. `C_SYSQUAL` adds 55 real single-bank PK jobs. |
| PK-T-04, unsupported geometry and modes | Closed for implemented hardware operands | `CHK_ERROR_CODE/PK_REASON/REJECT_QUIET`, P68, 55 reject vectors and `pk_off_raw_fc`. Software-only workload selection is scoped under PK-S. |
| PK-O-01, requant order equivalence | Closed for numerical and tap witnesses | Directed rounding ties, independent oracle identity and actual INT8 collector tap `CHK_COL_DATA`. |
| PK-O-02, signed compare | Closed for directed baseline | `env_min_2x8_n8_none`, signed traps, `CHK_BUF_DATA` and `CHK_C_DATA`. |
| PK-B-01, horizontal pair and hold | Closed for directed baseline | P57 and `CHK_BUF_* ` pair and tile-boundary witnesses. |
| PK-B-02, slots, ownership and word addressing | Closed for directed baseline | P60, exact 6×10 two-slot and 4×12 one-slot checks, full occupancy and distinct slot data. The adapter initializes all 512 words with poison at simulation startup. |
| PK-B-03, padded rows | Closed for baseline | P59, `CHK_BUF_COUNT`, `CHK_BUF_EXTRA` and exact C/guard checks on M tails. |
| PK-B-04, row emission, last NT and completion | Closed for baseline | P61/P63/P69, `CHK_EMIT_TILE`, emission read data and sequence, and byte-write-once checks. |
| PK-L-01, compact NHWC and guard | Closed for baseline and chained system scope | `CHK_C_DATA/C_BYTES/C_WRITE_ONCE/GUARD`, P30/P40/P41. `C_SYSQUAL` directly exports pool1/pool2 spans and checks guards. |
| PK-L-02, WG and FC consumer identity | Closed for frozen system scope | `C_SYSQUAL` compares pool outputs, conv3, flatten, FC, logits and argmax across WG/D2 settings. Local `CHK_C_DATA` covers synthetic NHWC. |
| PK-L-03, bypass and legacy preservation | Closed for named witnesses | Local raw/VGU/fixed-MNIST bypass and staged bad geometry. R2 compares PK-off B2/C2 action traces. `C2_RESULTS` covers VGU/TME/isolation regressions. `C_SYSQUAL` reports repeated PK-off MNIST cycles and logits. |
| PK-F-01, command grouping and physical bus | Closed for matrix and error probes | P20–P43 and P65/P70/P71, directed 512-byte and page-edge jobs, exact accepted AW/W/B and guards. |
| PK-F-02, ABI actions and write-pending ownership | Closed for named witnesses | P62/P66/P67/P70, `CHK_ACTION_* `, `CHK_RETIRE_BEFORE_ROW_B`, `CHK_LAST_DMA_WR_EXACT`, actual launch counts and exact endpoint. R2 pinned B2/C2 trace comparison retains the narrow Gate C order decision. |
| PK-F-03, final response causality | Closed for baseline | P43/P56, `final_b_delayed`, `bresp_slverr` and recovered follow-on. Wrong BID isolated under a separate fault case. |
| PK-I-01, CSR decode and capability | Closed for hardware and host witnesses | `csr_checks()`, P55, `CHK_BUSY_COEFF_PROTECT`, CSR sheet and decode checks in `C2_RESULTS`, and host absent-PK refusal/fallback in `C_SYSQUAL`. |
| PK-I-02, staging and phase | Closed under the approved narrow exclusion | P73?P75 and both forced validation-write controls, `CHK_RESTAGE_PHASE_* `, `CHK_BUSY_START_REJECT`, coefficient readback, COLLECT/EMIT and retained-next-START pairs. |
| PK-V-01, modes/reasons and priority | Closed for directed baseline | `CHK_PK_REASON`, `CHK_WG_REASON`, five reasons, multi-fault ordering and all three lead-confirmed literal fixtures. |
| PK-V-02, spans and address rejection | Closed for directed baseline | P40/P42/P54/P68, exact last-aperture beat, adjacency, WG/Packed-A overlap, mixed alignment/wrap and no scratch traffic on reject. |
| PK-R-01, abort, isolation and protocol fault | Observed fault cases closed. Reset-clear sensitivity needs a test | P64, effective collection/emit/AW/W/B and mid-RMW witnesses. Wrong BID enters HOLD, soft reset does not escape, isolation recovers, and the same descriptor then completes. |
| PK-R-02, cleared row state and restart | Observed replay and physical clear assertion | Poisoned RAM, complemented same-address reuse across abort/recovery, P60/P63/P64, `CHK_C_DATA` and PK_STS clear. Mutation sensitivity is listed separately below. |
| PK-S-01, driver capability and options | Hardware and host execution closed | `C_SYSQUAL` 82/0 host self-test, unsupported shape fallback and explicit refusal 18, 1,000 matched outputs and compiled ARM firmware. Physical ARM execution requires separately authorized testing. |
| PK-S-02, software staging/copy and consumers | Host and chained RTL scope closed. Physical publication needs a test | `C_SYSQUAL` compares actual boundaries and consumer outputs using host emulation or separately driven RTL. Host evidence does not exercise a live ARM barrier/copy against physical HP0. |
| PK-S-03, diagnostic guard and exports | Observed guard/export closed. Firmware mutation needs a test or waiver | Local `CHK_GUARD` and `C_SYSQUAL` guard bands and frozen exported spans. Mutation scoring below covers the hardware-facing contract. |
| PK-P-01, C-D10 and C-D11 | Simulated traffic and routed ceilings closed. Board measurements need separate authorization | `C_SYSQUAL` shows exact −18,432 B/image and simulated cycle deltas. `C2_RESULTS` final route meets C-D11 (+817 LUT, positive WNS/WHS, one pool RAMB36). Mean/P95 board timing and measured ARM unpack + pool are NOT_RUN. |
| Independent oracles, fixture and input freeze | Closed for local fixture verification | Independent scalar review and pinned source/image provenance in `ORACLE_MANIFEST.md` and `C_SYSQUAL`. The separate review's fixed-mode byte masking and lack of physical-burst fixtures are documented in R2. |
| AXI4/Lite clause map, X checks and required antecedents | Closed for stated legal profiles | This matrix and P71/P72 controls. `C_SYSQUAL` adds 177 assertions and 12,853,227 checked 4-state cycles with no X/Z or SVA failures. P22/P45 retain the approved legal-response conditions. |
| C2 plan, CSR generation, compile and design-aid | Existing evidence recorded. Exact 84-case design-aid replay needs a test or waiver | `C2_RESULTS` records generated/strictly parsed sheets and both engines, 622 ideal clean jobs and separate stalled/legacy tests. It explicitly uses locally seeded shapes instead of the exact 84 from `golden_summary.json`. |
| C2 final route endpoints | Routed timing and inference closed. Dedicated final endpoint query needs a test or waiver | `C2_RESULTS` final 4da1d20 meets timing/area ceilings and no DRC. The dedicated final bypass and PK endpoint query was NOT_RUN. |
| Firmware/system plan and physical board gate | Host and simulation closed. Board tests NOT_RUN | `C_SYSQUAL` at `617c5c9`, 3,221 RTL jobs, 771/1,000 host, immutable tensors, matched RTL/host cells. Board and JTAG require separate authorization. |
| Waveform and human gates | Needs lead disposition | Diagnostic waveform evidence below. No approved WaveJSON reference set or comparison is claimed. Gate 3/3b property approval and Gate 4 remain lead decisions. |

## Check changes since the Stage 1 freeze

The audit reviewed the earlier `3e20666..e3f6560` diff. This table covers
that interval and the R3 changes. Source paths are relative to
`p3/09_pool_pack`.

| Check or integration | Diff location | Purpose and scope |
|---|---|---|
| Production adapter and separate single-bank filelist | `dv/adapter/pk_dut_adapter.sv`, `production.f`, `qualify.py` | Observe real controller, RAM, CSR and HP0 boundaries on pinned RTL. The generated single-bank wrapper exposes the existing parameter. |
| Fixed-MNIST observation and reject quietness | Adapter collector taps, `dv/tb/pk_props.sv` P68, `dv/tb/pk_tb_top.sv` CHK_REJECT_QUIET | Observe actual packed/fixed collector words. A separate raw write pulse applies quietness on all rejects, together with launch counts. |
| Unknown observation check | `dv/tb/pk_tb_top.sv` CHK_OBS_UNKNOWN | Positive required bindings cover actual completion, foreground retirement, path identity, packed/any collector and physical pool clear observations. |
| PK-F-02 deferred report and independent action model | `SPEC.md`, Gate C rows, adapter controller taps, P67, CHK_ACTION_SEQ | Verify retirement identity and causal launch deadline. The independent scoreboard enumerates the action set and uses the earliest missing index. WRITE_C retirement checks use the independently expected action kind and successful physical B identity. |
| WRITE_C and RAM taps | Adapter controller owner/stage and actual RAM request address | Confine writes using the controller stage. Capture the RAM request and hold the tuple to the observed response. The hold-pending indicator uses in-range coordinate parity because there is no physical valid register. |
| Launch risks outside the new exception | P67 and Gate C PK-F-02 | The new deadline applies to background completion and report. Strict action retirement, collector bytes and inherited datapath readiness still provide their respective checks. PK-F-02 adds no independent foreground launch-deadline requirement. |
| Slot peak and physical clear | `dv/oracle/pk_oracle.py`, P76, adapter pool observations | Exact geometry determines which peak is possible. Observe actual ownership, partial hold and pool coordinates immediately after START/recovery clear to catch reset-retention faults masked by a successor overwrite. |
| Phase witnesses and effective main CSR | Adapter wrapper transaction tap, TB restage/abort driver | Preserve actual COLLECT, EMIT and mid-RMW event credits. Correct main CSR to the application edge. Add a multi-command row abort and a sticky PK_STS successor without prior reset. |
| Only approved validation exclusion | Gate C row, P73?P75, oracle, TB and runner | Enforce both staging paths with separate liveness and negative controls. Keep surrounding during-job protections. |
| Isolation recovery and normal fault class | CHK_ISO_RECOVERY_ACK, fault replay, CHK_UNEXPECTED_PROTOCOL_FAULT and P71/P72 | Require recovery acknowledgement on all isolation, reject spurious fault indication during a normal job, and preserve legal READY and unconditional stability checks. |
| Exact action endpoint and intentional fault results | TB C3_ENDPOINT_OK, fault recovery marker and `dv/adapter/run_qualification.py` | Separate replay has no campaign credit. Combine exact full-shard identity and bins with isolated endpoint identity and counts. Require the single named fault diagnostic and a clean successor. |
| Uncapped diagnostics | TB sb_error, renamed AW/AR/WLAST/CSR diagnostics and SB_COUNT | Count all errors by named type, preserving the detailed line cap. |
| Crosses, mandatory bins and refreeze | Oracle and `dv/ORACLE_MANIFEST.md`, runtime bins and `dv/COVERAGE.md` | Preserve the earlier 16 option crosses and add five audit-specific bins with real observations. |
| Peer and host controls | `dv/tests/pk_neg_peer.sv`, `dv/tests/test_high_controls.py`, `dv/tests/test_run_dv.py`, `dv/tests/test_qualification.py` | Enforce exact assertion and campaign signatures. Positive and negative deadline controls separate actual completion, deferral cause, report identity and actual launch routing. |

## Production replay

**48/48 matrix cells qualified.** The full profile uses 168
ordinary descriptors and 102 ping-pong or 99 single-bank bins per shard, with the exact endpoint executed
separately on each simulator and bank. All mutation claims require the clean
baseline plus its required controls. Consult the counted validation and
staging antecedents below. Numbers in parentheses are failures.

| Simulator | Bank | Campaign | BP | Seed | Native | P20–P43 exercised | P73 / P74 / P75 hits (failures) | Verdict |
|---|---|---|---:|---:|---:|---:|---|---|
| questa | single | smoke | 0 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | smoke | 0 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | smoke | 0 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | smoke | 1 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | smoke | 1 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | smoke | 1 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | single | full | 0 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | single | full | 0 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | single | full | 0 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | single | full | 1 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | single | full | 1 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | single | full | 1 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | smoke | 0 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | smoke | 0 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | smoke | 0 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | smoke | 1 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | smoke | 1 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | smoke | 1 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| questa | pingpong | full | 0 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | full | 0 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | full | 0 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | full | 1 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | full | 1 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| questa | pingpong | full | 1 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | smoke | 0 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | smoke | 0 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | smoke | 0 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | smoke | 1 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | smoke | 1 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | smoke | 1 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | single | full | 0 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | full | 0 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | full | 0 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | full | 1 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | full | 1 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | single | full | 1 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | smoke | 0 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | smoke | 0 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | smoke | 0 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | smoke | 1 | 1 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | smoke | 1 | 2 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | smoke | 1 | 3 | 0 | 23 | 528 (0) / 12234 (0) / 1233 (0) | PASS |
| verilator | pingpong | full | 0 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | full | 0 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | full | 0 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | full | 1 | 1 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | full | 1 | 2 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |
| verilator | pingpong | full | 1 | 3 | 0 | 23 | 652 (0) / 15303 (0) / 1512 (0) | PASS |

### Exact action endpoint and intentional fault

| Simulator | Bank | Case | BP | Seed | Native | P73 / P74 / P75 hits (failures) | Verdict |
|---|---|---|---:|---:|---:|---|---|
| questa | pingpong | fault | 0 | 1 | 0 | 8 (0) / 210 (0) / 18 (0) | EXPECTED_FAULT_RECOVERED |
| questa | pingpong | endpoint | 0 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | pingpong | fault | 0 | 1 | 0 | 8 (0) / 210 (0) / 18 (0) | EXPECTED_FAULT_RECOVERED |
| verilator | pingpong | endpoint | 0 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | pingpong | endpoint | 1 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | pingpong | endpoint | 1 | 2 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| questa | single | fault | 0 | 1 | 0 | 8 (0) / 210 (0) / 18 (0) | EXPECTED_FAULT_RECOVERED |
| questa | single | endpoint | 0 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | single | fault | 0 | 1 | 0 | 8 (0) / 210 (0) / 18 (0) | EXPECTED_FAULT_RECOVERED |
| verilator | single | endpoint | 0 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | single | endpoint | 1 | 1 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |
| verilator | single | endpoint | 1 | 2 | 0 | 4 (0) / 111 (0) / 9 (0) | ISOLATED_PASS |

## Mutation evidence

Each architectural variant is applied alone to a fresh copy of the pinned
production source set. The scratch build retains the independent scoreboard
and assertions. The nominal mutant replays use ideal seed 1 on both engines. Scratch-only actions on design-side assertions print their
names and continue, allowing the independent check to make the classification.
The clean control uses the same scratch elaboration, assertions and frozen
vectors. A kill requires a named, causal C3 diagnostic and an explicit FAIL
marker with native exit zero. An unresolved or surviving variant stays in the
denominator. The algebraic E01 pair-lane exchange is excluded from scoring
because max(a,b) equals max(b,a). Yosys samples are reported separately.

| Variant | Requirements | Questa | Verilator |
|---|---|---|---|
| M01 | PK-O-02, PK-T-02 | KILLED `CHK_BUF_DATA`, `CHK_C_DATA` in `env_min_2x8_n8_none` | KILLED `CHK_BUF_DATA`, `CHK_C_DATA` in `env_min_2x8_n8_none` |
| M02 | PK-B-02, PK-T-03 | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `P_SLOT_NO_OVERWRITE` in `env_w128_h8_n32_full` | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED`, `P_SLOT_NO_OVERWRITE` in `env_w128_h8_n32_full` |
| M03 | PK-B-04, PK-F-02 | KILLED `CHK_EMIT_TILE`, `P_EMIT_LAST_NT` in `env_w128_h8_n32_full` | KILLED `CHK_EMIT_TILE`, `P_EMIT_LAST_NT` in `env_w128_h8_n32_full` |
| M04 | PK-L-01, PK-F-01, PK-S-03 | KILLED `CHK_CMD_ADDR`, `CHK_GUARD`, `P_AW_PK_CONTIGUOUS` in `env_min_2x8_n8_relu` | KILLED `CHK_CMD_ADDR`, `CHK_GUARD`, `P_AW_PK_CONTIGUOUS` in `env_min_2x8_n8_relu` |
| M05 | PK-R-02, PK-R-01 | KILLED `CHK_C_DATA`, `P_POOL_CLEAR` in `after_abort_multicmd` | KILLED `CHK_C_DATA`, `P_POOL_CLEAR` in `after_abort_multicmd` |
| M06 | PK-F-03 | KILLED `P_DONE_AFTER_B` in `env_min_2x8_n8_relu` | KILLED `P_DONE_AFTER_B` in `env_min_2x8_n8_relu` |
| M07 | PK-T-02, PK-B-01 | KILLED `CHK_BUF_DATA`, `CHK_C_DATA` in `env_min_2x8_n8_relu` | KILLED `CHK_BUF_DATA`, `CHK_C_DATA` in `env_min_2x8_n8_relu` |
| M08 | PK-O-01, PK-T-01 | KILLED `CHK_COL_DATA`, `CHK_C_DATA` in `env_w128_h2_n8_none` | KILLED `CHK_COL_DATA`, `CHK_C_DATA` in `env_w128_h2_n8_none` |
| M09 | PK-T-01 | KILLED `CHK_COL_DATA`, `CHK_C_DATA` in `env_w128_h2_n8_none` | KILLED `CHK_COL_DATA`, `CHK_C_DATA` in `env_w128_h2_n8_none` |
| M10 | PK-B-02, PK-T-03 | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA` in `env_strad_4x12_n24_none` | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA` in `env_strad_4x12_n24_none` |
| M11 | PK-B-03 | KILLED `CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_BUF_EXTRA` in `env_strad_6x10_n32_mt4` | KILLED `CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_BUF_EXTRA` in `env_strad_6x10_n32_mt4` |
| M12 | PK-B-02, PK-T-03 | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA` in `env_w128_h8_n32_full` | KILLED `CHK_BUF_ADDR`, `CHK_C_DATA` in `env_w128_h8_n32_full` |
| M13 | PK-F-01 | KILLED `CHK_CMD_BYTES`, `CHK_CMD_SIZE`, `P_CMD_MAX512` in `env_w128_h8_n32_full` | KILLED `CHK_CMD_BYTES`, `CHK_CMD_SIZE`, `P_CMD_MAX512` in `env_w128_h8_n32_full` |
| M14 | PK-F-01, PK-L-01 | KILLED `CHK_C_BYTES`, `CHK_C_DATA`, `P_W_FULL_STRB` in `env_min_2x8_n8_relu` | KILLED `CHK_C_BYTES`, `CHK_C_DATA`, `P_W_FULL_STRB` in `env_min_2x8_n8_relu` |
| M15 | PK-F-02 | KILLED `CHK_ACTIONS`, `CHK_ACTION_COUNT` in `env_min_2x8_n8_relu` | KILLED `CHK_ACTIONS`, `CHK_ACTION_COUNT` in `env_min_2x8_n8_relu` |
| M16 | PK-F-03 | KILLED `CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS` in `bresp_slverr` | KILLED `CHK_BRESP_ERR_IRQ`, `CHK_BRESP_ERR_STATUS` in `bresp_slverr` |
| M17 | PK-V-02 | KILLED `CHK_DONE_STATUS` in `addr_c_aper_last` | KILLED `CHK_DONE_STATUS` in `addr_c_aper_last` |
| M18 | PK-V-01, PK-V-02 | KILLED `CHK_PK_REASON` in `rej_prio_1_over_2345` | KILLED `CHK_PK_REASON` in `rej_prio_1_over_2345` |
| M19 | PK-T-04, PK-V-01 | KILLED `CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS` in `rej_geom_wout6` | KILLED `CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_STATUS` in `rej_geom_wout6` |
| M20 | PK-I-01, PK-S-01 | KILLED `CHK_CSR_PARTIAL_PK_GEOM`, `CHK_CSR_PARTIAL_PK_GEOM_NOEFF`, `P_CSR_READBACK` | KILLED `CHK_CSR_PARTIAL_PK_GEOM`, `CHK_CSR_PARTIAL_PK_GEOM_NOEFF`, `P_CSR_READBACK` |
| M21 | PK-I-02 | KILLED `CHK_BUSY_START_REJECT` in `restage_val` | KILLED `CHK_BUSY_START_REJECT` in `restage_val` |
| M22 | PK-L-03, PK-S-01 | KILLED `CHK_C_BYTES`, `CHK_C_DATA`, `CHK_DIFF_C`, `CHK_DONE_STATUS` in `pk_off_vgu_badgeom` | KILLED `CHK_C_BYTES`, `CHK_C_DATA`, `CHK_DIFF_C`, `CHK_DONE_STATUS` in `pk_off_vgu_badgeom` |
| M23 | PK-L-02, PK-L-01, PK-S-02 | KILLED `CHK_C_DATA`, `CHK_EMIT_RD_DATA` in `env_w128_h8_n32_full` | KILLED `CHK_C_DATA`, `CHK_EMIT_RD_DATA` in `env_w128_h8_n32_full` |
| M24 | PK-P-01, PK-L-01 | KILLED `CHK_C_BYTES`, `CHK_C_WRITE_ONCE` in `env_min_2x8_n8_relu` | KILLED `CHK_C_BYTES`, `CHK_C_WRITE_ONCE` in `env_min_2x8_n8_relu` |
| M25 | PK-F-02 | KILLED `CHK_DIRECT_OVERLAP_MISSING` in `pp_coincident_edge` | KILLED `CHK_DIRECT_OVERLAP_MISSING` in `pp_coincident_edge` |
| M26 | PK-R-01 | KILLED `CHK_ABORT_NEW_EMISSION` in `abort_emit_multicmd` | KILLED `CHK_ABORT_NEW_EMISSION` in `abort_emit_multicmd` |
| M27 | PK-I-02 | KILLED `CHK_PK_STS_CLEAR_ON_START` in `start_clear_success` | KILLED `CHK_PK_STS_CLEAR_ON_START` in `start_clear_success` |

| Requirement | Questa kills / planned | Verilator kills / planned | 85% gate |
|---|---:|---:|---|
| PK-B-01 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-B-02 | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| PK-B-03 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-B-04 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-F-01 | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| PK-F-02 | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| PK-F-03 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-I-01 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-I-02 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-L-01 | 4/4 (100.0%) | 4/4 (100.0%) | MEETS |
| PK-L-02 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-L-03 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-O-01 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-O-02 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-P-01 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-R-01 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-R-02 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-S-01 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-S-02 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-S-03 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-T-01 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-T-02 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-T-03 | 3/3 (100.0%) | 3/3 (100.0%) | MEETS |
| PK-T-04 | 1/1 (100.0%) | 1/1 (100.0%) | MEETS |
| PK-V-01 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |
| PK-V-02 | 2/2 (100.0%) | 2/2 (100.0%) | MEETS |

PK-S scores cover only hardware-facing configuration, layout, bypass and
guard behavior. Host and ARM firmware-only S01–S04 mutations do not enter the
hardware denominators. PK-P-01 scoring covers HP0 traffic; board latency,
P95 and ARM wall-clock time are outside these simulations.

Local replay evidence is retained under `obj_dir/c3-p2-r3-audit`. The clean build
entry point is `dv/adapter/run_qualification.py`, followed by the peer suite and `ready_controls.py`.
The source campaign uses `mutate.py` and `mutation_cases.py`; each result has
native status and diagnostics in `mutations/results.jsonl` and per-case logs
and available waveforms in `mutations/logs`.

## Final controls, mutation disposition and evidence

The final serial Questa peer suite passed 13 test methods, including both
validation paths and the exact coincidence controls. The host runner and
case-identity controls passed. All eight READY-drop replays were killed by
their named real-boundary diagnostics. `verify.py` verified the 48 matrix,
eight endpoint and four recovery results from the retained native ledgers.
An earlier launcher reused a stale status file and overlapped the Questa
ping-pong group with peer testing. That group's diagnostic logs are archived.
The results above use its complete serial replacement and the subsequent
serial control runs.

The architectural campaign killed **27/27 on Questa** and **27/27 on
Verilator**. Across the two engines, 54/54 scored
kills have a causal diagnostic waveform. A paired replay retains the
required predecessor for stale clear and sticky START reason. Retained
mutant logs and waveforms are in `mutations/logs`.

Before the audit, M05 survived because the scoreboard cleared its own
ownership model and the successor could overwrite the stale physical hold
or slot before an output check. P76 now checks the actual pool state on
START/recovery clear. M25 measures overlap directly; M26 exercises the
multi-command abort path; M27 preserves the actual sticky reject reason
until the next START.

Every applicable hardware-facing requirement meets the 85% source-mutation threshold on both engines.


### Yosys sample

Yosys 0.52 elaborated the pinned pool and row-RAM cone, sampled six distinct
cell mutations at seed 17, applied them individually, and ran `check -assert`.
The isolated Questa comparison drives the same legal traffic into the clean
and sampled Verilog netlists. A reported difference is a unit-level
sensitivity witness. The sample uses a clean synthesized reference, so it
does not enter the independent requirement-level scores.

| Variant | Verdict | Native exit | Differences | Cycles | Observed data words |
|---|---|---:|---:|---:|---:|
| Clean control | CLEAN | 0 | 0 | 19742 | 1068 |
| Y1 | DETECTED_SAMPLE | 0 | 673 | 19742 | 1068 |
| Y2 | SURVIVED_SAMPLE | 0 | 0 | 19742 | 1068 |
| Y3 | SURVIVED_SAMPLE | 0 | 0 | 19742 | 1068 |
| Y4 | DETECTED_SAMPLE | 0 | 15387 | 19742 | 1068 |
| Y5 | SURVIVED_SAMPLE | 0 | 0 | 19742 | 1068 |
| Y6 | DETECTED_SAMPLE | 0 | 10376 | 19742 | 1068 |

Three samples change observable outputs, and three survive the unit replay.
Y02 inverts the DMA-completion select feeding the live-slot update in
E_WAIT. Early ownership changes do not reach this port-only comparison
during the serial, successful completion traffic. Y03 forces an address
update bit above the physical 32-bit HP0 range. Y05 forces address bit 18,
which stays zero at the sample's C base and footprint. All three stay in
the sample denominator. The six exact selections are in
`yosys/sample.txt` with per-sample native logs.

### Gate disposition

Gate 4 remains open to lead review. The named readiness items needing a
test or waiver and the separately authorized physical gates are listed in
the readiness table. No board, JTAG, or new Vivado work was performed.

The audited-source SHA-256 values below normalize line endings to LF.

| Source | SHA-256 |
|---|---|
| `SPEC.md` | `ab3b224b4b07a03d55469d7384a82a55755f71b0aa4e74607dcaa972f3cf0325` |
| `GATE_C_DECISIONS.md` | `c29f3445d8f225d934642a59ebf926d9f6406e3410cd3f81f0d66538f1f4fa23` |
| `dv/oracle/pk_oracle.py` | `d2b6f03ec14bd251b51648303aab2da567076d263390bd620653da2611191105` |
