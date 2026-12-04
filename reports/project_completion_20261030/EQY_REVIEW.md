# RTL-to-Mapped-Netlist Proof: Status and Scope

**Update on 1 November 2026: full-DUT EQY/SBY/ABC-PDR has PASSED** (`eqy_complete_cuts_20261101`,
`PASS_EQY_PDR`, 517/517 partitions). Details appear in the final section. The sections below
preserve the historical progression of UNPROVEN attempts verbatim. The producer record is
[eqy_equivalence.json](../../asic/reports/eqy_equivalence.json), with historical run states
recorded in [EQY_RUN_STATE.json](EQY_RUN_STATE.json).
Passing control tests never substitute for a full-DUT proof.

The active recipe uses two native Yosys frontends reading the pinned RTL and mapped netlist,
snapshotted prior to `async2sync`. It selects bit-disjoint common FF vectors present in
both designs while retaining all 72 top-level ports; array words were initially grouped together,
retaining 512 state cut boundaries and excluding 760 overlapping aliases from the cut set.
Output ports are bound only when bit-identical, which does not occur at the DUT top level.
Every required partition must achieve PDR status PASS with zero skips.

The acceptance backend is EQY/SBY/ABC-PDR with X propagation rather than debug SAT checks.
Neither reset waveforms nor zeroed initial states are forced. Scope covers
functional HDL undef-aware refinement after `async2sync` and does not verify
silicon power-on state, analog reset/CDC behavior, physical post-route ECOs, or DFT.

## Retained Historical Attempts

| Trial Family | Result |
| --- | --- |
| Amend all matched points, 3/4 GiB | Exhausted RAM while replicating logic across partitions; UNPROVEN |
| Automatic matching, 3 GiB | Partitioned into 1,637 slices at ~2.5 GB peak; a partition FAILED, halted for diagnosis; UNPROVEN |
| Common FF selection retaining redundant aliases, 3/4 GiB | Partitioning exhausted RAM; UNPROVEN |
| Grouped arrays and FFs, 6 GiB | Partitioned into 1,128 slices at 4,437.6 MB peak; counterexample showed two reset aliases treated as independent inputs; UNPROVEN |
| Bit-disjoint cuts binding all outputs | Merged cone exceeded 6 GiB RAM limit; UNPROVEN |
| Bit-disjoint cuts binding only true output aliases | Partitioned cleanly, but a partition FAILED where output decode detached from FSM state; halted UNPROVEN |

Dedicated workdirs and logs reside in `asic/build/equivalence_eqy` and `asic/reports`.
Per-recipe driver/record snapshots are archived in `eqy_attempt1` through `eqy_attempt10`
in this directory, alongside earlier canonical records in `asic/reports/eqy_attempts`.

## Partition Counterexample Does Not Imply a Real DUT Bug

[EQY_COUNTEREXAMPLE_ANALYSIS.json](EQY_COUNTEREXAMPLE_ANALYSIS.json) pins the
counterexample trace on `implementation.ack_previous`. At step 0, the trace assigns
`implementation.boundary.rst_ni=1` while simultaneously assigning
`implementation.core.controller.rst_ni=0`. Both gold and gate frontend JSON netlists
confirm that these two hierarchical names resolve to the exact same bit prior to `async2sync`
and cannot take independent values in the real circuit. Consequently, the trace neither
indicates a DUT reset bug nor justifies dropping the partition; instead, the matcher was
updated so bit-identical aliases cannot become independent partition inputs.

## Combinational Output Amendment Recipe

Combinational outputs were amended into consumers to preserve their relationship with driving state,
leaving registered data outputs as FF boundaries. A 6 GiB run exhausted RAM during partitioning.
An isolated 8 GiB run (`eqy_output_amend_8g_20261030`) completed partitioning at 6,548.14 MB peak,
but the first partition timed out and the run was halted UNPROVEN. Additional archives reside in `eqy_attempt11` through `eqy_attempt13`.

A narrower recipe amended only small-cone control outputs decoded directly from
true reference FFs (capped at 8 dynamic bits and 64 combinational cells) to avoid pulling
wide transaction/data cones or primary-input cones into every partition.
Unamended outputs retained their full proof obligations with zero data or DDR skips.
[EQY_STATE_DECODE_PREVIEW.json](EQY_STATE_DECODE_PREVIEW.json) verifies only cut selection,
not DUT equivalence. The full-DUT run under this recipe generated all 386 partitions,
but `action_count_o` timed out at 300 seconds. The interrupted run is archived in
`eqy_attempt14_state_decode` with both the initial RUNNING record and the terminal UNPROVEN record.

## Active Control Suite

All 47 ASIC tests pass in both normal and `-O` modes, including 23 EQY controls:
[normal log](asic_current_controls_0.log), [-O log](asic_current_controls_1.log).
An added control reproduces gold combinational decode optimized into a gate FF bit where
state vectors overlapping a port bit must not be chosen as independent cuts; the matcher
retains decode definitions from reference FFs even when the overlapping vector is excluded.
The valid control PASSes while the next-state mutation FAILs with a real VCD trace.
Coverage spans bit-disjoint cut selection, output port aliases, valid state recoding,
and nested resets, while rejecting next-state, reset, RAM-word, and output-inversion mutations.
Every stateful/input-driven negative control requires a generated VCD witness. For the inputless
constant-output mismatch control, ABC asserts the miter at frame 0 and writes `trace.aiw`,
whereas the Yosys 0.52 witness converter fails on empty-input VCD emission and EQY rejects the run
fail-closed rather than reporting PASS (diagnostics archived in `eqy_controls/constant_mismatch`).
Control tests validate native counterexample generation and fail-closed behavior; they do not prove DUT equivalence.

Whenever a full-DUT run fails, inspect the partition JSON and trace against true netlist connectivity
before diagnosing a bug or adjusting cut boundaries—never add unproven assumptions, drop outputs, or treat timeouts as PASS.

## Pre-PDR Arithmetic Preprocessing

Testing ABC `dc2; dch` preprocessing ahead of PDR on the exact `action_count_o` AIG discharged
`Property proved` in seconds; see [experiment record](EQY_PREPROCESS_EXPERIMENT.json) (not yet a full-DUT PASS).
Both logic-simplification commands preserve all miter properties and constraints without adding assumptions or reducing outputs/partitions.

All 47 tests/mode pass with preprocessing enabled, including negative controls producing real counterexamples.
Adding this step to the production driver (`eqy_preprocessed_20261030`) proved the arithmetic partitions,
but failed on a spurious counterexample caused by missing recovery/isolation relationships in consumer cones,
archived as UNPROVEN in `eqy_attempt15_preprocessed_narrow`
([execution](REMAINING_LOCAL_V2_EXECUTION.json), [state](EQY_RUN_STATE.json)).

## Preserving Input-Dependent Recovery Definitions

The `boundary.aw_have` trace assigned `recovery_ack_o=1` while `isolation_ack_o=0`, whereas
the RTL controller defines `recovery_ack = isolation_ack && recover`.
[Trace analysis and VCD hashes](EQY_RECOVERY_COUNTEREXAMPLE_ANALYSIS.json) confirm this assignment is unreachable
in the real design. Neither RTL edits, dropped partitions, nor unproven assumptions were introduced.

Instead, the recipe retains definitions of all 36 combinational outputs in consumer cones—including
CSR/primary-input-dependent recovery outputs—while keeping dedicated proof obligations on registered outputs
and bit-disjoint common FF cuts, combining the 8 GiB partitionable 36-output setup with verified ABC preprocessing.

All 49 ASIC tests/mode pass in normal and `-O` modes on this source, including 25 EQY controls
with two new positive/negative tests covering input-dependent decode relationships (requiring a real VCD witness on mutation):
[normal log](asic_full_outputs_controls_0.log), [-O log](asic_full_outputs_controls_1.log).
Full-DUT run `eqy_full_outputs_20261030` received an external interrupt signal during `partition` and was sealed as `UNPROVEN` in `eqy_attempt16_full_outputs` without LEC PASS
([execution](REMAINING_LOCAL_V3_EXECUTION.json), [state](EQY_RUN_STATE.json)).

## 1 November Continuation: Per-RAM-Word and Per-PE Cuts

`eqy_full_outputs_20261101` generated all 386 partitions at 6,552.91 MB peak RAM, proving the arithmetic cones and
all previously unreachable-trace boundaries, before the coalesced A-RAM partition hit the 300-second timeout
(implying no DUT bug, but halted UNPROVEN with exit code 1 and archived in
[archive](eqy_attempt17_grouped_20261101/ARTIFACTS.json)).

The updated selector stops coalescing words of an entire RAM into a single monolithic obligation,
preferring FF vectors up to 64 bits wide over wide bus aliases while enforcing bit-disjointness in both gold and gate
and retaining all 72 top ports. On the actual DUT this yields 575 cuts including 64 individual PE accumulator cuts,
zero cuts wider than 64 bits, and all 72 ports ([preview](EQY_WORD_SELECTION_20261101.json) confirms cut selection only).

All 51 ASIC tests/mode pass in normal and `-O` modes, adding two tests verifying preference for two 64-bit lanes
over a 128-bit alias while retaining wide cuts when no narrower alias exists:
[normal log](asic_words_controls_20261101_0.log), [-O log](asic_words_controls_20261101_1.log).

Full-DUT run `eqy_words_20261101` executed after the FPGA retry and SS screening completed, finishing
`read_gold`, `read_gate`, and `combine` before hitting the 8 GiB memory cap during `partition` (`std::bad_alloc`, `returncode=-6`),
recorded as `UNPROVEN` in [eqy_equivalence.json](../../asic/reports/eqy_equivalence.json),
[eqy_words_20261101_state.json](eqy_words_20261101_state.json), and [sequence state](WORD_PROOF_SEQUENCE_20261101.json).
PASS is granted only when every partition genuinely passes with matching input and artifact hashes.


## Final 1 November Result: `eqy_complete_cuts_20261101` PASS

While `eqy_words_20261101` remains archived as UNPROVEN due to the `partition` OOM,
the final recipe updated `asic/eqy_boundaries.py` to buffer every combinational output through
`iopadmap` and `rename -hide` prior to `insbuf -chain`, keeping top-level output port names cleanly
separated from internal state net names during cut selection (backed by a dedicated unit test, bringing ASIC/control tests to
52/52 PASS in both normal and `-O` modes).

Command: `python3 -B asic/prove_eqy.py --name eqy_complete_cuts_20261101
--memory-limit-mb 8192 --timeout 10800 --partition-timeout 300`.
Executed from 08:22:20 to 08:48:34 UTC (~26 minutes), `returncode=0`.

| Metric | Value |
| --- | ---: |
| Status | `PASS_EQY_PDR` |
| Partitions PASS / total | 517 / 517 |
| Bit-disjoint common state vectors | 469 |
| Top-level ports retaining proof obligations | 72 |
| Amended combinational outputs | 36 |
| Output alias bindings | 0 |
| Overlapping state aliases excluded from cuts | 818 |

Zero partitions were skipped, timed out, or overridden to PASS. Scope remains unchanged:
functional HDL undef-aware refinement between pinned RTL and the Nangate45 mapped netlist
post-`async2sync` under a single digital clock, without forcing initial/reset states and without claiming
analog reset/CDC, physical ECO, DFT, or silicon sign-off
(`physical_signoff=false`, `initial_state_equivalence_proven=false`).
[Record](../../asic/reports/eqy_equivalence.json),
[log](../../asic/reports/eqy_complete_cuts_20261101.log).
