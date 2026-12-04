# Project Completion Campaign — 30 October 2026

<!-- CURRENT_20261118 -->
**Current as of 18 November 2026:** [R2 + ZedBoard results and records](../../PROJECT_STATUS_REPORT.md).
R2 full-SoC VCU118 WNS +0.066 ns, hold +0.011 ns, DRC/blackbox 0, candidate-matched CPU gate PASS (VCU118 bitstream not yet generated); OOC Wrapper +1.209/+0.028 ns.
The [ZedBoard Zynq-7020 PS+PL 100 MHz](../../fpga/zedboard/README.md) branch achieved setup +0.269 ns, hold +0.029 ns, DRC 0, and generated `.bit`/`.xsa`/`.elf` (awaiting physical JTAG logs at the 18 November milestone).
R2 ASIC: 128,800 cells; extracted TT +5.412118462/+0.001536882 ns; DRC 0; EQY/PDR
648/648 partitions PASS; slow setup −5.909521040 ns, fast hold −0.038408888 ns OPEN.
The R1 and October developments and figures below are historical; the October floorplan run suffix `r2` does not denote ping-pong revision R2.

Status: **LOCAL EXTENDED COMPLETION RUNS FINISHED (1 NOVEMBER AND 2 NOVEMBER 2026)**. The user elected to complete all locally verifiable gates;
neither a physical VCU118 board nor a commercial foundry PDK/toolchain is available locally, so hardware- and PDK-dependent gates remain unclosed.

**Canonical fresh ASIC V4 PASSED the educational TT baseline**, extracted timing,
GDS streamout, and full-chip DRC with 0 markers. Three single-RC PVT corners were measured: SS setup and FF hold still
violate timing, so three-corner closure remains open. Both the coalesced-RAM proof attempt and the per-RAM-word/PE proof attempt (`eqy_words_20261101`) on 1 November were sealed as
UNPROVEN, after which **`eqy_complete_cuts_20261101` PASSED full-DUT
EQY/SBY/ABC-PDR (`PASS_EQY_PDR`, 517/517 partitions)**. On FPGA, CUT=1 locality candidate
**`closure_queue_locality_explore_20261101` achieved `PASS_CONSTRAINED_TIMING`**
(WNS +0.004 ns, TNS 0, hold +0.010 ns, DRC 0, bus-skew 14/14) at 100 MHz. On 2 November 2026,
the full CPU regression suite (223 boots, 200 networks, 2,300 tensor comparisons per mode in normal and `-O`)
completed PASS against this exact checkpoint alongside Vivado attestation
`closure_queue_locality_verified_20261102`, closing the candidate CPU gate (`requires_full_soc_validation=False`)
and advancing the official FPGA build gate to **`PASS_ROUTED_TIMING_DRC`**. Both the CUT=0 locality retry (`closure_baseline_locality_r1_20261101`) and SS mapping screening (`SLOW_MAPPING_20261101.json`) also completed. Physical full-SoC
and board sign-off remain open.

## 1 November 2026 Continuation

The pre-continuation dossier and PDF exports were preserved in
[pre-continuation archive](before_continuation_20261101/ARTIFACTS.json),
and the publication plus Word/PDF deliverables were regenerated once all new producers completed.

- Executed `closure_baseline_locality_20261101`: source and reset-proof checks
  PASSED, all 64 reset macros were normalized, preserving CUT=0, 10 ns period, 3 NPU BRAMs, and 0 blackboxes.
  Vivado halted prior to placement because `report_utilization -pblocks` accepts only a single
  pblock; fixed by splitting into separate CVA6 and UI utilization commands while archiving the failed attempt in
  [archive](locality_attempt1_20261101/ARTIFACTS.json).
- Full-DUT proof `eqy_full_outputs_20261101` was sealed as UNPROVEN after a RAM partition timeout; its driver ran
  as a detached background process independent of the chat session, never promoting prior UNPROVEN records to PASS.
- Retry `closure_baseline_locality_r1_20261101` completed routing (WNS `-1.295 ns`, TNS `-2085.086 ns`, Hold WHS `+0.010 ns`, DRC `0`, bus-skew `14/14` PASS; setup OPEN), followed by
  standalone SS synthesis screening at unchanged RTL/clock ([SLOW_MAPPING_20261101.json](SLOW_MAPPING_20261101.json)) without overwriting the TT baseline.
- The coalesced-RAM EQY run generated all 386 partitions and discharged previously failing boundaries before timing out at 300 seconds on A-RAM,
  halting cleanly with exit code 1 as UNPROVEN (`eqy_attempt17_grouped_20261101`). Switching to per-word
  RAM/PE cuts passed 51/51 ASIC tests/mode; full-DUT run `eqy_words_20261101` finished `read_gold`, `read_gate`, and `combine` before hitting the 8 GiB RAM cap during `partition` (`std::bad_alloc`, `returncode=-6`), sealed as `UNPROVEN` in [eqy_words_20261101_state.json](eqy_words_20261101_state.json).
- Locality flow from the sealed CUT=1 checkpoint: initial attempt
  `closure_queue_locality_20261101` halted prior to placement because `opt_design` stripped the
  `CUT_OUP_POP_INP_GNT` property (retained as a failed attempt); after additionally checking the CUT=1 overlay
  `FILE_NAME`, `closure_queue_locality_r1_20261101` routed to
  WNS −0.016 ns / TNS −0.029 ns / 2 failing endpoints, and post-route Explore
  `closure_queue_locality_explore_20261101` closed timing at **WNS +0.004 ns, TNS 0,
  0 failing endpoints, hold +0.010 ns, DRC/blackbox 0, bus-skew 14/14 PASS**.
  On 2 November 2026, the full CPU regression suite passed on this exact checkpoint,
  completing attestation `closure_queue_locality_verified_20261102`
  (`PASS_ROUTED_TIMING_DRC`) without bitstream export; see
  [TIMING_RESUME_RESULTS.md](../../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md).
- Full-DUT `eqy_complete_cuts_20261101`: 517/517 PDR partitions PASS across 469
  state vectors, 72 top ports, 36 amended outputs, and 52/52 ASIC control tests/mode PASS
  (functional post-`async2sync` scope, not physical sign-off); see
  [EQY_REVIEW.md](EQY_REVIEW.md).
- Sequence records: [initial sequence](LOCAL_SEQUENCE_20261101.json),
  [retry and SS screening](RETRY_SEQUENCE_20261101.json),
  [coalesced-RAM proof state](eqy_full_outputs_20261101_state.json),
  [per-word proof sequence](WORD_PROOF_SEQUENCE_20261101.json).

## Results Sealed Prior to the 1 November Continuation

The pre-rebuild diode baseline is archived in `asic_before_rebuild/ARTIFACTS.json`.
A simultaneous TT/SS/FF multi-corner optimization trial inserted 50,422 hold buffers while still reporting hold
warnings prior to route completion; it was halted before timeout and archived in
`asic_rebuild_attempt3/ARTIFACTS.json`. Canonical fresh V4 targets TT with 0.0 ns margin and 20% budget,
preserving an empty `GROUND` guard net and legalizing/verifying all 26 antenna diodes.

- Reran P2-05, P3-01, P3-02, and P3-03 from scratch rather than patching hashes by hand;
  delivery metadata was synchronized and the VP reran PASS after manifest updates.
- Published the consolidated audit: 20 legacy freshness checks plus 2 FPGA integrity gates PASS,
  explicitly keeping unclosed timing/board gates separate while synchronizing all records.
- Integrated the 26-diode (`ANTENNA_X1`) repair on the routed layout, verified checkpoint ancestry,
  archived the pre-repair design in `asic/reports/archive_pre_antenna_diode_20261029`,
  reran extracted STA and GDS streamout, and passed full-chip DRC with 0 markers;
  `asic/summarize.py --write` confirmed `PASS_EDUCATIONAL_BASELINE`.
- CUT=1 CPU regression on `closure_queue_full` **PASSED in both normal and `-O` modes**:
  223 boots, 200 networks, 2,300 tensor comparisons, and 0 skips per mode on the identical baseline corpus,
  bound strictly to that checkpoint while setup timing remained OPEN.
- EQY/SBY/ABC-PDR: bit-alias-filtered small-decode recipe passed 25/25 controls/mode; an 8 GiB run partitioned at 6.55 GB peak before PDR timeout (kept UNPROVEN);
  full-output consumer amendment with `dc2; dch` preprocessing was interrupted during `partition` and kept `UNPROVEN` (49/49 ASIC tests/mode PASS, **no LEC PASS yet** at the 30 October milestone;
  see [EQY_REVIEW.md](EQY_REVIEW.md) and [EQY_RUN_STATE.json](EQY_RUN_STATE.json)).
- `closure_queue_postphys_20261030` completed routing: WNS -0.378 ns,
  TNS -438.138 ns, 4,403 failing setup endpoints, hold +0.001 ns, DRC/blackbox 0,
  bus-skew 14/14 PASS (setup OPEN at 100 MHz).
- `closure_queue_resume_explore_20261030` completed routing: WNS -0.455 ns,
  TNS -506.510 ns, 4,040 failing setup endpoints, hold +0.001 ns, DRC/blackbox 0,
  bus-skew 14/14 PASS; interrupted run `r2` retains its aborted status.
- Prepared the CUT=0 locality driver from the stock baseline, clustering CVA6 and UI spill logic
  near physical MIG RAM columns (source readiness and 47/47 FPGA unit tests/mode PASS;
  **not yet placed/routed** at 30 October, keeping the 100 MHz target).
- Fresh TT V4 completed routing with 0 router violations, extracted TT setup
  +5.620430502 ns, hold +0.002034872 ns, TNS 0 at 10 ns, 2,235 inserted
  hold buffers, 26 legalized diodes, GDS streamout, and full-chip DRC PASS (0 markers).
  Baseline freshness PASSED. Single-RC three-PVT STA reported TT PASS alongside SS setup
  −5.418829094 ns and FF hold −0.036755239 ns (`TIMING_OPEN_THREE_PVT_SAME_RC`), with TT/SS/FF corner models/provenance verified and
  diagnostic CTS SS violations never misreported as extracted PASS
  ([ASIC_REBUILD_STATE.json](ASIC_REBUILD_STATE.json),
  [ASIC_REBUILD_V4_EXECUTION.json](ASIC_REBUILD_V4_EXECUTION.json)).
- Executed read-only CDC and reset-cone inspections on `postphys`, tracing CDC-10 on the first-stage MIG reset `PRE` pin
  to an OR gate combining `sys_reset` and VIO (hash-sealed without waivers or CDC/RDC sign-off; see [CONSTRAINTS_REVIEW.md](CONSTRAINTS_REVIEW.md)).
- Completed Verilator lint for both `SRAM_TECH=0` and mapped `SRAM_TECH=1` with exit code 0 and unedited warning logs
  ([RTL_LINT_REVIEW.md](RTL_LINT_REVIEW.md)), passing 49/49 ASIC control tests/mode in normal and `-O` modes.
- Reverified source/output/log hashes across all three CDC/cone inspections and two lint records in normal and `-O` modes:
  735 files matched with zero dropped producers (integrity check only; [checker script](check_auxiliary.py)).
- Optimized ASIC evidence hashing to skip excluded toolchain/build trees and cache digests within a single invocation
  guarded by `(st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns)`, matching the legacy inventory across all four stages (7/7 tests PASS in normal/`-O`)
  and reducing full-artifact audit runtime from 601.59 s to 71.39 s (verification tool runtime, not NPU hardware performance).
- Extended the top-level publisher to bind ASIC baseline and checkpoint-matched CUT=1 CPU evidence,
  passing 15/15 publisher tests in normal/`-O` modes (rejecting stale summaries, premature tapeout claims, and sibling checkpoint mismatches) before republishing to seal all evidence.

Execution records reside in [REFERENCE_EXECUTION.json](REFERENCE_EXECUTION.json)
and [ASIC_EXECUTION.json](ASIC_EXECUTION.json); result dates come from execution records rather than documentation edit timestamps.

Static review documented all three I/O port warnings and open CDC groups
(JTAG unknown crossings and one unsafe crossing) with exact source/constraint provenance and closure criteria in
[CONSTRAINTS_REVIEW.md](CONSTRAINTS_REVIEW.md), without adding arbitrary false paths or synthetic I/O delays.

Work remaining outside the local environment covers physical VCU118 boot/measurement, physical DDR
reset/retirement qualification, licensed foundry PDK/library/corner views, and full foundry sign-off gates;
handoff prerequisites are detailed in [EXTERNAL_QUALIFICATION.md](EXTERNAL_QUALIFICATION.md), and the initial pre-remediation audit is archived in
[REVIEW.md](../project_review_20261030/REVIEW.md).
