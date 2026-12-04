# C3 Part 2 remediation and qualification replay

**Qualification remains blocked.** The required AXI-Lite validation-phase witness must be dispositioned by the lead. Requirement-level mutation did not start. The pinned production RTL and earlier reports were preserved.

## Identity and evidence

| Item | Version |
|---|---|
| Stage 1 freeze | `3e20666` |
| Previous qualification report | `51d7e06` |
| Lead's PK-F-02 clarification and Gate C row | `a2c2010` |
| DV remediation | `ab37a48`, with completion sampling corrected at `8bc6103`. Peer isolation stimulus updated at `7e3f59e`. |
| Production | `4da1d20` |
| Legacy PK-off replay | `94e31ee` and `4da1d20` |

`git diff --exit-code 4da1d20 -- fpga/zedboard/rtl` returned zero with no diff. The single-bank builds use the existing DV-only wrapper generator to expose the shipping core's bank parameter. Simulations ran serially. The matrix launcher checks 1.5 GiB of Windows free physical memory before a Verilator compile and forwards TEMP to the D: scratch tree. The paths below are relative to the repository root.

## PK-F-02 compatibility and controls

The SPEC and Gate C wording at the assigned base matches the lead's decision. Only a non-final background COMPUTE may be overtaken by the next chunk's READ_A and READ_B of the same tile, in their original order. It must retire strictly before the next COMPUTE and COLLECT launches. Single bank retains strictly increasing action indices. The action set, tile/kind mapping, and count remain exact.

A PK-off 16×16×192 synthetic GEMM with VGU and DMA piping was run on each pinned implementation (44 actions, four tiles, Q=3). For each pin the replays were ideal seed 1 and randomized seeds 1–3. The eight runs returned native exit 0 with a completion marker. Each retired indices 0–43 exactly once and launched 12 COMPUTEs and four COLLECTs. Each trace had eight background COMPUTEs. The numbers of allowed inversions were 8, 7, 8 and 8 respectively. For every background COMPUTE its real retirement cycle was strictly earlier than both its next COMPUTE launch and the tile's COLLECT launch. Matched B2 and C2 traces were cycle-identical. The controller file diff between the tested pins was empty. Relative to main at a62e808, the only controller changes were the two tile-index ports and their assignments. The scratch source, transcripts and numeric event validation are under `obj_dir/c3-p2-fix2`, with concise output in `trace-confirmed.log`.

The monitor derives action semantics from `3Q+2` actions per tile. It tracks one pending background COMPUTE and checks the actual launch and retirement observations. The scoreboard reports the same verdict and independently checks both launch counts, both firmware action counts, and the total number of retirement events. The two exact write-retirement checks continue to use the observed logical action and the physical B response. A B with an incorrect BID cannot credit a successful row write.

## PK-B-02 slot geometry

Let a pooled row consist of output rows `2py` and `2py+1`. The boundary to the next pair is at raster index `b=2(py+1)Wout`. A tile covers eight consecutive raster indices. The last position of the earlier pair and the first position of the later pair are in the same tile exactly when `0 < b < Hout·Wout` and `b mod 8 ≠ 0`. For legal even widths, a split leaves at least two positions on the next even row, enough to write a horizontal-max word for its slot. The older slot remains live until WRITE_C of the same tile, giving two concurrently live slots. With each boundary on a tile edge the older row emits before collection can start the newer row. Thus the two-slot witness is required exactly for `Hout >= 4` and `Wout mod 4 = 2`. At 6×10, `b=20` splits tile 2. At 4×12, `b=24` aligns despite ordinary output-row straddling. At height two there is no interior pooled-row boundary.

The exact peak is checked on each legal nonaborted PK completion. The 6×10 fixture remains in both campaigns, and a two-slot observation at 4×12 is a scoreboard error. The geometry control enumerates all 720 legal even M-limited shapes independently using adjacent raster positions around each boundary.

## Phase and fault findings

| Requirement | Finding | Evidence |
|---|---|---|
| PK-I-02, emission restaging | Witness resolved. The driver waits for a real row emission, leaving HP0 AWREADY low until the staging and busy checks finish. This is legal backpressure and does not change the observed phase. | Ideal Questa `replay/phase-1-restage_emit.log` under the scratch root. The job passed with zero scoreboard and SVA errors and credited the emission restage bin. |
| PK-R-01, mid-RMW isolation | Witness resolved. The driver schedules from the observed left input to the first odd-row horizontal pair. The effective CSR event must still observe COLLECT and active RMW before it earns credit. | Ideal offsets 0 and 4 fail with `CHK_ABORT_BUS_COND_NOT_OBSERVED`. Offsets 1, 2 and 3 pass. Offset 2 was selected, and randomized seeds 1 and 2 reproduced it. See `replay/phase-{2..8}-abort_iso_mid.log`. |
| PK-I-02, validation restaging | **OPEN, requested phase cannot be reached via the pinned CSR path.** See the bound below. `restage_phase_val` remains mandatory and fails. | `replay/phase-0-restage_val.log` records last validation edge 1246 and first effective PK_GEOM write at 1250. EXT_CTRL took effect at 1258. |
| PK-R-01 and PK-R-02, inherited WG-R-01 fault hold | A wrong BID on the first HP0 B gives a deliberate P35 failure. The test requires the actual sticky fault and automatic isolation request, confirms soft reset cannot escape HOLD, requires isolation and recovery acknowledgements and cleared fault and PK status, and completes the same descriptor again with an unmodified responder. | Dedicated `+ONLY_JOB=env_min_2x8_n8_relu +FAULT_RECOVERY` runs. The expected verdict requires native exit 0, both jobs without scoreboard errors, exactly one SVA failure `P_B_ID_MATCH`, a positive recovery marker, and clean P71/P72 hits. |

**Validation timing bound.** The Questa trace shows the START response at edge 1244. The outer bridge drives AWREADY/WREADY only in IDLE and re-enters IDLE on consuming that B, so even a master that offers the subsequent AW and W before B can capture them only at edge 1245. The inner CSR path then requires the outer CSR request, the registered `ctrl_req_q`, inner AW/W acceptance, and the generated write command FIFO before `w_issue_write`. Even the minimal path therefore issues at edge 1248 or later, beyond edge 1246. The campaign driver captured both at edge 1246 and issued at 1250. An independent scratch probe held BREADY high and offered the PK_GEOM address and data immediately after the START AW/W pair. The bridge accepted both at 1245 and issued the write at 1249, during phase 0. The probe returned native exit 0 and its expected targeted FAIL marker. See `obj_dir/c3-p2-fix2/earliest-val.log`. Stalling any AXI-Lite or HP0 channel cannot extend the four autonomous validation states. See `fpga/zedboard/rtl/zedboard_axil_bridge.sv:42–107`, `zedboard_npu_subsys.sv:333–351`, `m_zed_ctrl_csr.sv:379–408` and `npu_csr.sv:258–283`. Phase 0 also covers ordinary READ/COMPUTE, so the COEFF and busy START phase-0 messages alone do not prove the CSR was idle.

**Proposed for lead review.** Exclude only an externally initiated staging write taking effect during the four validation states on this pinned AXI-Lite attachment. Retain the during-job staging, busy START, coefficient protection, next-START capture, COLLECT and EMIT requirements. No exclusion was applied.

## Controls and replay integrity

The matrix was replayed after moving the pending-COMPUTE observation ahead of
context clear. The final matrix uses the runtime sources at `8bc6103`. The
subsequent `7e3f59e` commit changes only the fault-injection peer, which is
outside the production replay filelist. Initial transcripts are retained
separately under the scratch root.

The final Questa peer suite returned exit 0 with 12 test methods passing.
See `obj_dir/c3-p2-fix2/peer-final.log` and replay with
`python -B p3/09_pool_pack/dv/tests/test_high_controls.py -v`.

The launch/retirement controls use an accepted ping-pong permutation and a
single-bank strict-order positive. The negative tests require diagnostics for
swapped READs, a launch before the previous COMPUTE retires, a COLLECT before
it retires, a same-edge deadline violation, duplicate and dropped retirement,
a pending COMPUTE at completion, and ping-pong reorder in single bank. The
geometry negatives require both a missing two-slot observation at 6×10 and an
impossible two-slot observation at 4×12 to fail. A cap-saturation control
requires the per-type footer to retain a late collector-count error that the
250-line detail budget suppresses. Build-binding peer isolation now supplies
an actual collector anchor and holds its simulated RMW witness through the
effective isolation write so the DONE-leak control reaches the intended
continuous monitor.

The two host oracle campaigns regenerated and matched their independently
rehashed fixtures. The host runner controls also passed the negative exit,
result-marker, antecedent, READY, stub-identity and tampered-fixture cases.
The preserved manifest indexes are `obj_dir/c3-p2-fix2/evidence/manifest-*.json`.

## Changes since the Stage 1 freeze

Paths in this table are relative to `p3/09_pool_pack`. The diff reference is `git diff 3e20666 -- p3/09_pool_pack/dv p3/09_pool_pack/SPEC.md p3/09_pool_pack/GATE_C_DECISIONS.md`.

| Check or integration change | Diff location | Reason |
|---|---|---|
| New production adapter and physical observation bindings | `dv/adapter/pk_dut_adapter.sv`, `dv/adapter/production.f`, `dv/adapter/qualify.py`, `dv/OBSERVATION_CONTRACT.md` | Bind real HP0, effective CSR, controller, RAM and status events. The adapter remains outside production RTL. |
| Fixed-MNIST collector liveness | `dv/adapter/pk_dut_adapter.sv`, collector write tap | PK-L-03 preserves the fixed path. Observe actual collector writes even when VGU and PK are off. The separate review oracle masks fixed numeric expectations, as before. |
| Separated exact action-limit fixture | `dv/tb/pk_tb_top.sv`, `SEPARATE_MAX_ACTIONS` | Retain the exact 65,536-action endpoint and run it separately once per simulator and bank. The separated full shard and endpoint never imply full qualification on their own. |
| PK-F-02 retirement semantics and deadline | `SPEC.md`, Gate C row, `dv/tb/pk_props.sv` P67, `dv/tb/pk_tb_top.sv` action scoreboard, adapter launch signals, `dv/OBSERVATION_CONTRACT.md` | Apply only the lead's bounded exception. Preserve action semantics and count, add actual COMPUTE/COLLECT deadlines, positive launch counts and pending-state checks at DONE before job context clears. |
| Write-retirement and write-response identity | `dv/tb/pk_tb_top.sv`, HP0 B and `CHK_RETIRE_BEFORE_ROW_B` | A wrong-ID B cannot credit a row retirement under PK-F-02 and AXI4 burst identity. |
| PK-B-02 exact slot requirement | `dv/oracle/pk_oracle.py`, `peak_live_slots` and its call sites, `dv/COVERAGE.md`, `dv/ORACLE_MANIFEST.md` | Correct the geometric expectation. Both runtime peaks remain required. Keep 6×10 and test one-slot straddles as well. |
| Effective restage and abort stimuli | `dv/tb/pk_tb_top.sv`, WRITE_C hold, odd-pair isolation trigger, `TRACE_PHASE` | Reach the requested phase using an actual event. Match effective CSR phase and actual RMW as before. Validation remains required. |
| Fault-to-recovery control and legal-response class | `dv/tb/pk_tb_top.sv`, `FAULT_RECOVERY`, `dv/adapter/pk_dut_adapter.sv` fault indication | Check inherited HOLD, recovery acknowledgement, no DONE, cleared state, and functional replay under PK-R-01/R-02. Count P35 on the intentional wrong BID. Continue monitoring P22/P45 stability and classify subsequent fault responses outside the legal READY window. |
| Exact option crosses | `dv/oracle/pk_oracle.py`, `build_campaign` and cross bins, `dv/ORACLE_MANIFEST.md`, `dv/COVERAGE.md` | Add 16 mandatory joint PK × WG × VGU × D2 bins. PK-on/VGU-off requires reason 1 and zero traffic. Other combinations must complete, compare bytes and match D2-off pairs. |
| Uncapped diagnostics | `dv/tb/pk_tb_top.sv`, `sb_error` and `SB_COUNT` footer | Count every error by diagnostic identifier. The 250-line detail cap remains and cannot hide late diagnostic types. |
| Peer controls and stub observation ports | `dv/tests/pk_neg_peer.sv`, `dv/tests/test_high_controls.py`, `dv/stub/pk_dut_stub.sv` | Exercise the deadline, reordering, duplicate/drop, impossible and missing peak, and diagnostic-cap cases. Keep the previously required stub failure signatures. |

Earlier reviews and the separate `dv_review` oracle were kept. There are no reductions in required bins, antecedents, HP0 checks or the per-requirement mutation threshold. The existing P22/P45 decision remains conditional on real-boundary P71/P72 evidence and named READY-drop controls.

## Regression results

Smoke contains 132 descriptors and 98 required bins. Full contains 164 descriptors and 99 required bins. Each Full matrix run uses 163 descriptors and 98 bins with the exact endpoint separate. Native exit, one result marker, zero scoreboard and SVA errors, all required bins and antecedents, and at least 20 exercised HP0 write properties remain the qualification criteria. HP0 write counts below include only P20–P43 with a positive antecedent count and zero failures.

Completed matrix verdicts are 48 CHECK_FAILURE. The uncapped scoreboard totals are 48 `CHK_RESTAGE_PHASE_COEFF`, 48 `CHK_RESTAGE_PHASE_CTRL`, 48 `CHK_RESTAGE_PHASE_PK_GEOM`, 48 `CHK_RESTAGE_PHASE_START`. Missing coverage is `restage_phase_val` in 48 runs. Cross counts below include only completed runs with all 16 cross bins.

| Simulator | Bank | Campaign | BP | Seed | Exit | SB / SVA | Bins | Required antecedents missed | HP0 write | P71 / P72 hits (failures) | Verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| questa | single | smoke | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | smoke | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | smoke | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | single | full | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | single | full | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | single | full | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | smoke | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| questa | pingpong | full | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | full | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | full | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | full | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | full | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| questa | pingpong | full | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | single | full | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | full | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | full | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | smoke | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 655 (0) / 356988 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 0 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 0 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 0 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 1 | 1 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 1 | 2 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 1 | 3 | 0 | 4 / 0 | 97/98 | 0 | 23 | 1154 (0) / 732377 (0) | CHECK_FAILURE |


### Exact endpoint, ideal seed 1

The endpoint is an isolated case. Its unrelated campaign-wide vacuity counts are shown for transparency. It must credit `max_actions_65536` and reach 65,536 observed and firmware actions with zero failures.

| Simulator | Bank | Exit | SB / SVA | Campaign-wide antecedents missed | HP0 write | P71 / P72 hits (failures) | Verdict |
|---|---|---:|---:|---:|---:|---|---|
| verilator | single | 0 | 0 / 0 | 3 | 21 | 64 (0) / 2752512 (0) | ISOLATED_PASS |
| questa | single | 0 | 0 / 0 | 3 | 21 | 64 (0) / 2752512 (0) | ISOLATED_PASS |
| questa | pingpong | 0 | 0 / 0 | 3 | 21 | 64 (0) / 2752512 (0) | ISOLATED_PASS |
| verilator | pingpong | 0 | 0 / 0 | 3 | 21 | 64 (0) / 2752512 (0) | ISOLATED_PASS |


### Fault hold and recovery, ideal seed 1

| Simulator | Bank | Exit | SB / SVA | P71 / P72 hits (failures) | Verdict |
|---|---|---:|---:|---|---|
| verilator | single | 0 | 0 / 1 | 2 (0) / 512 (0) | EXPECTED_FAULT_RECOVERED |
| questa | single | 0 | 0 / 1 | 2 (0) / 512 (0) | EXPECTED_FAULT_RECOVERED |
| questa | pingpong | 0 | 0 / 1 | 2 (0) / 512 (0) | EXPECTED_FAULT_RECOVERED |
| verilator | pingpong | 0 | 0 / 1 | 2 (0) / 512 (0) | EXPECTED_FAULT_RECOVERED |


### Firmware-independent cross

| Simulator | Bank | Matrix runs with all 16 bins |
|---|---|---:|
| questa | pingpong | 12 |
| questa | single | 12 |
| verilator | pingpong | 12 |
| verilator | single | 12 |


The independent manifest replay returned exit 0 over 132 smoke and 164 full descriptors with no mismatches. Its manifest comparison covers payloads, action counts, error causes and row command layout. Physical burst fixtures are absent, and the two fixed-mode numeric expectations in each campaign remain masked in the separate oracle. The live scoreboard and SVA exercise physical HP0 behavior. See `obj_dir/c3-p2-fix2/independent-oracle.log`.

All 48 matrix cells returned native exit 0 with one FAIL marker, zero
SVA failures, and zero unexercised required antecedents. Each exercised
23 HP0 write properties and missed only `restage_phase_val`. P22/P45
stability remained enabled. Real-boundary P71/P72 had positive antecedents
and zero failures in every cell. Separate BREADY and RREADY drops produced
their named diagnostics in all four simulator/bank combinations (eight
controls, native exit 0 and a FAIL marker for each). See
`obj_dir/c3-p2-fix2/ready-controls.log`. Those control kills are outside
the requirement-level mutation score.

## RTM status and NOT_RUN

| Requirement | R2 evidence | Remaining disposition |
|---|---|---|
| PK-T-01 to PK-T-04, PK-O-01 and PK-O-02 | Oracle replay, directed numeric and envelope fixtures, plus joint option bins | Per-requirement mutation NOT_RUN |
| PK-B-01 to PK-B-04 | Exact fixture payloads, live slots and read/write emission witnesses | Per-requirement mutation NOT_RUN |
| PK-F-01 to PK-F-03 | Named order controls, row/B causality, write-pending scoreboard and endpoint evidence above | Per-requirement mutation NOT_RUN |
| PK-I-01 and PK-I-02 | CSR readback and staging capture. COLLECT and EMIT witnesses exercised. | PK-I-02 validation-phase witness remains failing. Per-requirement mutation NOT_RUN. |
| PK-V-01 and PK-V-02 | Rejected descriptors include literal priority and all four PK-on/VGU-off joint settings | Per-requirement mutation NOT_RUN |
| PK-R-01 and PK-R-02 | Effective abort witnesses and protocol-fault recovery control | Per-requirement mutation NOT_RUN |
| PK-L-01 to PK-L-03 | Observable exact counts and bypass comparisons in the live matrix | Per-requirement mutation NOT_RUN |
| PK-S-01 to PK-S-03 | CSR, payload and guard portions exercised in directed DV | Firmware and network-level qualification NOT_RUN |
| PK-P-01 | Synthetic traffic checks, including exact pooled C bytes | Board timing, performance and power NOT_RUN |

Requirement-level mutation is NOT_RUN in Questa and Verilator because baseline coverage failed. The 85% per-requirement threshold is unchanged on both simulators. The prior targeted Yosys sample and production READY-drop replays are recorded in [C3 Part 2](C3_PART2.md). They are historical evidence and do not satisfy R2 mutation scoring. No Gate 4 approval is claimed.

Matrix native statuses and raw logs are in `obj_dir/c3-p2-fix2/matrix.jsonl` and its `replay/<bank>/<simulator>` directories. The serial replay command is `python -B obj_dir/c3-p2-fix2/matrix.py` after generating both frozen campaigns under `obj_dir/c3-p2-fix2/replay`
with `python -B p3/09_pool_pack/dv/oracle/pk_oracle.py
obj_dir/c3-p2-fix2/replay --campaign <smoke|full> --check` and starting
with a fresh matrix output file.
