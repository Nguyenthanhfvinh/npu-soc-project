# Window generator independent verification, B3 Part 2 R2

**Gate 4 remains open.** R2 fixes the rejected VGU stimulus, exercises all 20 AXI4-Lite properties, and scores the approved address precedence. The qualification wrapper still requires the unexercised normal-operation HP0 R and B stall properties. Truncated early RLAST also leaves the subsystem in HOLD until hard reset in the exercised scenario. This report follows the lead's 2026-12-02 disposition. [Historical R1 report](B3_PART2.md). [Lead decision](../GATE_B_DECISIONS.md)

## Pin and refreeze

Input branch head was `dfd305f`. The production RTL pin is `94e31ee88eba671ce90f81879515f04d375ecdb0`. The RTL diff against that pin was empty. A text comparison of the priority chain from the first geometry test through aperture rejection matched between `fd85deb` and `94e31ee`. WG-V-02 now specifies geometry, then alignment and wrap within each A/B/C operand, then overlap and aperture. The two rejected VGU descriptors carry bias 0, multiplier `0x40000000` and shift 31 in every active hardware slot. The N=33 descriptor programs the 32 representable slots and retains its invalid N. Smoke and full regenerated with the new frozen hashes.

| Freeze entry | R1 SHA-256 | R2 SHA-256 |
|---|---|---|
| Smoke vector aggregate, 75 jobs and 91 bins | `bc7c83fdfb7978a818119355b0c99fd467f94c7bf6bb4f19e9c5186ca5560e45` | `92c212b5228d8f76b3ded35ac86d37e980ff9ea93f3a88db7e1c8bf8757ed8f7` |
| Full vector aggregate, 239 jobs and 270 bins | `8b21874fcf872f24b248e6be49427ca3c07272caf8149ad0a9307b8bc1d5f32a` | `7dfecc2a3399ed85b5e7df3ef54cc099086a2378979f1b5d5133ee61a1eababf` |
| Specification | `7ec5a357df76727e4ed5b9c15dbc68283ca8d2d25074c0557692e5176166644e` | `b79228205761fd46113d3d0e86242e7e96664f03c199b08446480b83164080c3` |
| Gate B decisions | `0e7930d8a0ed282d42b12083e8a615dc77f547121cbd7a2c4aeeae9e7d344f6a` | `a24735cb7645d28e921e12ccc517c83cfa1e383040abf8e5d1b115f93bdb785b` |

Digest comparison found exactly two changed `job.txt` records per frozen campaign, `e_vgu_n33` and `e_vgu_and_fixed`. The 48-run wrapper regenerates smoke/full, checks the frozen manifests, requires all configured coverage, requires native exit 0, and parses one expected-size result marker. The controlled wrapper regression passed all eight scenarios. [Oracle manifest](../dv/ORACLE_MANIFEST.md)

## Qualification matrix

**0/48 qualified**, with native exit 0 in all 48, **7,536/7,536** descriptor passes, zero scoreboard and SVA failures, and 91/91 smoke or 270/270 full bins in every run. The clean wrapper returned 1. Questa 10.7c and WSL Verilator 5.032 were used.

| Simulator | Bank | Backpressure | Seed | Lite /20 | HP0 /22 | Smoke verdict | Full verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| questa | single | ideal | 1 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | ideal | 2 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | ideal | 3 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 1 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 2 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 3 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 1 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 2 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 3 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 1 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 2 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 3 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 1 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 2 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 3 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 1 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 2 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 3 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 1 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 2 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 3 | 20 | 18 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 1 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 2 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 3 | 20 | 20 | COVERAGE_MISS | COVERAGE_MISS |

Each table row gives the wrapper verdict for both distinct processes. The logs list the individual antecedent counters and functional bin coverage. The two required misses in each run are `P_R_STABLE` and `P_B_STABLE`. Ideal-mode `P_AR_STABLE` and `P_AW_STABLE` are covered by the unchanged randomized-only policy. The bank-exclusive and single-bank properties keep their existing mutually exclusive configuration requirements.

### Questa process interruption

A shared-host Questa kernel interruption invalidated every run overlapping 11:25 through 11:29 local on 2026-12-02. The invalid production evidence consisted of both bank configurations for full ideal seed 3, full randomized seed 1, and the focused final-B reset, plus the legacy Questa replay. The seed-1 processes reported TIMEOUT after losing the simulator connection. The other affected runs were discarded even though they produced result markers or a terminal PASS banner. The original logs remain in `r2_signed` and `r2_last_b`. The table uses post-interruption retries from `r2_last_b/questa_0` and `r2_last_b/questa_1` for randomized seed 1 and `r2_incident_retry` for ideal seed 3 and final-B. The accepted legacy log is `legacy_questa_after_incident.log`. No credited Questa mutation replay overlapped that window.

### HP0 proposed exclusions for normal legal responses

- The dispatcher drives R and B response VALID at the first eligible cycle in ideal mode. R follows its accepted AR. B follows its accepted AW and final W. The random streams still introduce independent gaps. A conforming subordinate controls when it offers a response. It cannot manufacture a low master READY by withholding VALID.
- **P_R_STABLE.** In the NPU path the gasket's `ar_offer` is registered on the internal AR acceptance. Thus any external AR handshake is after the core advanced to read reception. The DMA then continuously enables RREADY in R or RP while the permitted responses are outstanding. An accepted final beat replaces or clears its buffered response without creating another owed beat after the outstanding set is empty. The TME receives R while its run state holds RREADY active. A malformed beat can move the core to fault before a physically accepted read is drained. Such sequences are outside the proposed legal-response exclusion, and their witness counts are retained. [DMA](../../../fpga/zedboard/rtl/npu_axi_dma.sv). [Isolation gasket](../../../fpga/zedboard/rtl/npu_axi_isolation.sv). [TME](../../../fpga/zedboard/rtl/npu_tensor_mover.sv)
- **P_B_STABLE.** For the NPU, the gasket forwards an external write only after it has accepted its full internal W burst. At the earliest legal external B, the core has already submitted the final W beat and completed its internal enqueue count. It stays in the B-ready write state until the response. The gasket's response slot is empty ahead of the next forwarded write. The TME holds BREADY active during its run state. This reasoning applies to ordered, solicited responses on the normal paths. [DMA](../../../fpga/zedboard/rtl/npu_axi_dma.sv). [Isolation gasket](../../../fpga/zedboard/rtl/npu_axi_isolation.sv). [TME](../../../fpga/zedboard/rtl/npu_tensor_mover.sv)
- Both are proposals for lead review. The checker now explicitly requires both counters and leaves the matrix failing. No new exemption or lower threshold was applied. The directed Lite test samples each response VALID with READY low, offers a second legal request before accepting the first response, and observes the resulting held AR, AW and W. [Coverage policy](../dv/COVERAGE.md)

## Supplemental campaigns

Randomized seed 1. The cells give descriptor pass/fail counts. Each reset suite includes a normal successor. Its original pending-B witness was tightened in a separate focused replay to require the final C byte to have been accepted and the B response still pending. The legacy suites were rerun from their pinned R1 simulator libraries and both emitted their terminal PASS banner.

| Simulator | PP | Mixed | Single fault | Compatibility | Transport fault and restart | Hard reset phases | TME copy | Final-B reset | WG wait cycles during TME |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| questa | 0 | 11/0 | 12/0 | 16/0 | 11/1 | 9/0 | 1/0 | PASS | 684 |
| questa | 1 | 11/0 | 12/0 | 16/0 | 11/1 | 10/0 | 1/0 | PASS | 684 |
| verilator | 0 | 11/0 | 12/0 | 16/0 | 11/1 | 9/0 | 1/0 | PASS | 684 |
| verilator | 1 | 11/0 | 12/0 | 16/0 | 11/1 | 10/0 | 1/0 | PASS | 684 |

The reset witnesses cover stalled AR, middle R, RLAST, the second gather pass, compute bank 0 and ping-pong bank 1, collect, pending B and buffered command drain. The transport suite covers bad RID, truncated and draining early RLAST, delayed RLAST, RRESP and BRESP SLVERR. The five other fault sequences recovered in every configuration. Each fault suite recorded two P_R_STABLE antecedents and zero P_B_STABLE antecedents, with no failures on those properties. The source and output byte checks for WG remained active during the simultaneous 4 KiB TME copy.

### Mixed faults

The old disagreements were tested as ordinary pass/fail comparisons against the approved priority. These are `ERROR_CODE / wg_sts.reason` from each simulator and bank configuration.

| Fault combination | Expected and observed |
|---|---|
| A wrap, B misaligned | 3 / 0 |
| A wrap, C misaligned | 3 / 0 |
| B wrap, A misaligned | 2 / 0 |
| B wrap, C misaligned | 3 / 0 |
| C wrap, A misaligned | 2 / 0 |
| C wrap, B misaligned | 2 / 0 |
| All wrap | 3 / 0 |
| All misaligned | 2 / 0 |
| A/B overlap outside aperture | 4 / 0 |
| A/B misaligned, overlapping and outside aperture | 2 / 0 |
| M mismatch, A wrap and B misaligned | 1 / 3 |

### F-04 Truncated early RLAST recovery finding

The BFM returned RLAST on the first beat of a 16-beat source read and then ended that burst. Both simulators in both bank modes observed HOLD and no DONE. A soft-reset request did not exit HOLD. After 32 isolation polls, isolation acknowledgement was still low. RECOVER and RELEASE could not finish, and software-visible status remained 9. The gasket requires an accepted LAST at or beyond the requested beat count to retire that read credit, while the subsystem feeds boundary idle back as its fence acknowledgement. A separate malformed case that sends a correctly positioned trailing LAST recovers in all configurations. Following the truncated case, an explicit hard reset was used to isolate the remaining tests. The successor's correct output establishes a cold restart. This finding leaves external recovery after a truncated burst for lead disposition. [Gasket read retirement](../../../fpga/zedboard/rtl/npu_axi_isolation.sv#L37). [Subsystem fence](../../../fpga/zedboard/rtl/zedboard_npu_subsys.sv#L282)

## Mutation evidence

The source-level campaign individually builds each scratch change and pairs it with a clean replay of the frozen witness. A targeted diagnostic is mandatory for a kill. The A and B publication checker independently counts accepted scratch words and compares against descriptor `vk`. For B with trim off, it expects the padded 64 transferred words. The launch check requires both independently observed publications for the compute bank. The epoch check samples tag, buffer, partial word and ready state after reset, acknowledged recovery and new job start. The validation checker compares the 65-bit rounded A endpoint against the frozen A span and rejects prevalidation or rejected job starts.

Questa and Verilator each killed **38/39**. The early A publication exposed two committed words against an expected 64. Early B publication triggered `CHK_B_READY_VK`. The B-wait bypass corrupted C output. Stale epoch state, reordered geometry reason, premature launch and the shortened rounded endpoint all produced their targeted diagnostics. The surviving M30 removes one A-write abort clamp. The active gather pipeline also suppresses output on abort, and the epoch witness did not show an observable late commit. Equivalence stays open, and M30 remains in the denominator.

| Variant | Witness | Mapped requirement | Questa | Verilator |
| --- | --- | --- | --- | --- |
| M01 | g02_t0p0 | WG-T-01, WG-A-01 | KILLED | KILLED |
| M02 | g20_t0p0 | WG-T-02 | KILLED | KILLED |
| M03 | cin013 | WG-T-01, WG-T-03 | KILLED | KILLED |
| M04 | g02_t1p1 | WG-A-02 | KILLED | KILLED |
| M05 | tails2 | WG-A-02 | KILLED | KILLED |
| M06 | tails1 | WG-A-02 | KILLED | KILLED |
| M07 | cin057 | WG-A-03 | KILLED | KILLED |
| M08 | cin031 | WG-A-03, WG-A-04 | KILLED | KILLED |
| M09 | cin025 | WG-A-04 | KILLED | KILLED |
| M10 | epoch | WG-R-01, WG-R-02 | KILLED | KILLED |
| M11 | addr_pages | WG-F-01, WG-R-01 | KILLED | KILLED |
| M12 | g03_t1p1 | WG-F-01 | KILLED | KILLED |
| M13 | addr_ff8 | WG-F-02 | KILLED | KILLED |
| M14 | tails3 | WG-F-02, WG-P-01 | KILLED | KILLED |
| M15 | legacy_raw | WG-C-01, WG-I-01 | KILLED | KILLED |
| M16 | restage_busy | WG-I-02 | KILLED | KILLED |
| M17 | b_in_suffix | WG-V-01, WG-V-02 | KILLED | KILLED |
| M18 | g04_t1p1 | WG-C-02 | KILLED | KILLED |
| M19 | tails4 | WG-C-03 | KILLED | KILLED |
| M20 | tails5 | WG-A-04 | KILLED | KILLED |
| M09B | cin025 | WG-A-04 | KILLED | KILLED |
| M09L | cin025 | WG-A-04 | KILLED | KILLED |
| M10P | epoch | WG-R-01, WG-R-02 | KILLED | KILLED |
| M10F | epoch | WG-R-02 | KILLED | KILLED |
| M17G | e_empty_and_rowcap | WG-V-02 | KILLED | KILLED |
| M17D | e_misalign_a | WG-V-01, WG-S-02 | KILLED | KILLED |
| M21 | g03_t0p0 | WG-T-01, WG-A-01 | KILLED | KILLED |
| M22 | g28_t0p0 | WG-T-02 | KILLED | KILLED |
| M23 | g06_t0p0 | WG-T-03 | KILLED | KILLED |
| M24 | cin009 | WG-A-03 | KILLED | KILLED |
| M25 | legacy_raw_trim | WG-C-01 | KILLED | KILLED |
| M26 | g04_t0p0 | WG-C-02 | KILLED | KILLED |
| M27 | cin013 | WG-C-03 | KILLED | KILLED |
| M28 | g02_t0p0 | WG-I-01, WG-S-01 | KILLED | KILLED |
| M29 | restage_busy | WG-I-02 | KILLED | KILLED |
| M30 | epoch | WG-R-01 | SURVIVED | SURVIVED |
| M31 | e_mismatch_k | WG-S-02 | KILLED | KILLED |
| M32 | g05_t1p1 | WG-P-01 | KILLED | KILLED |
| M33 | legacy_raw | WG-I-01, WG-S-01 | KILLED | KILLED |

| Requirement | Questa targeted diagnostic rate | Verilator targeted diagnostic rate |
| --- | --- | --- |
| WG-A-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-A-02 | 3/3 (100.0%) | 3/3 (100.0%) |
| WG-A-03 | 3/3 (100.0%) | 3/3 (100.0%) |
| WG-A-04 | 5/5 (100.0%) | 5/5 (100.0%) |
| WG-C-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-C-02 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-C-03 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-F-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-F-02 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-I-01 | 3/3 (100.0%) | 3/3 (100.0%) |
| WG-I-02 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-P-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-R-01 | 3/4 (75.0%) | 3/4 (75.0%) |
| WG-R-02 | 3/3 (100.0%) | 3/3 (100.0%) |
| WG-S-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-S-02 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-T-01 | 3/3 (100.0%) | 3/3 (100.0%) |
| WG-T-02 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-T-03 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-V-01 | 2/2 (100.0%) | 2/2 (100.0%) |
| WG-V-02 | 2/2 (100.0%) | 2/2 (100.0%) |

WG-S-01/02 and WG-P-01 mappings are hardware-facing probes of the staged geometry/capability, validation before DMA, and accepted source and destination traffic. They do not exercise firmware layer fallback, the ARM publication barrier, per-image prep or matched product-level improvement. Those results remain open.

Yosys 0.52 `mutate` sampled four leaf mutants with seed 1 after lowering the WG processes. The unmodified exported netlist passed on both simulators. The initial Questa elaboration could not resolve the lowered tag array. The rerun used an adapter copy that referenced the same four words through their escaped netlist names. Each mutant ran `cin013`. This leaf sample has no requirement-level qualification credit.

| Simulator | Detected | Survived | Unresolved |
| --- | --- | --- | --- |
| Questa | 2 | 2 | 0 |
| Verilator | 2 | 2 | 0 |

## Reproduction and open items

```powershell
$dv = 'p3/08_window_gen/dv'
python -B "$dv/tests/test_run_dv.py" -v
python -B "$dv/run_subsystem.py" --build-dir "$dv/build/r2_signed" --timeout 300
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/r2_signed" --sim questa --pp 1 --campaign faults --trace
python -B "$dv/mutate_subsystem.py" --baseline "$dv/build/r2_signed" --build-dir "$dv/build/r2_mut" --sim questa --jobs 4
python -B "$dv/mutate_subsystem.py" --baseline "$dv/build/r2_signed" --build-dir "$dv/build/r2_mut_verified_v" --sim verilator --jobs 3
python -B "$dv/mutate_yosys.py" --baseline "$dv/build/r2_signed" --build-dir "$dv/build/r2_yosys_q_retry" --sim questa
python -B "$dv/mutate_yosys.py" --baseline "$dv/build/r2_signed" --build-dir "$dv/build/r2_yosys_v" --sim verilator
```

Repeat supplemental commands for each simulator and bank using `mixed_address`, `single_address`, `compat`, `faults`, `resets` and `tme`. Matrix logs and markers, mixed JSON, replay VCDs, mutant witnesses and netlist results remain in the ignored build directories. Full waveform comparison is **NOT_RUN** because no approved WG WaveJSON reference set was present in the branch. Gate 3/3b property review, Gate 4 disposition, system/firmware qualification and physical/board evidence remain open. No board activity was performed.
