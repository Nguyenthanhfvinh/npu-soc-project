# Window generator independent verification, B3 Part 2 R4

The lead approved the legal-response stall exclusion on 2026-12-02 based on the exercised always-on READY assertions and their negative controls. The two READY antecedents are mandatory in every qualification run. R and B stability assertions remain enabled for all stalls, including malformed traffic. This decision supersedes the conditional R3 entry, which remains in the ledger. The NPU formal result is bounded at depth 16 in both modes. TME was proved on the reset-initialized two-state model. [Lead decisions](../GATE_B_DECISIONS.md) [R3 formal evidence](B3_PART2_R3.md)

The checker now marks both response channels outside the legal class from the first malformed offer until acknowledged recovery or hard reset. A solicited, correctly framed SLVERR remains a legal AXI response. The fault suite checks R stability in the malformed-RID drain and requires legal R and B offers in each scored post-recovery successor. The clean-history READY-drop controls exercise the assertion failure paths independently of the fault suite.

## Gate 4 readiness

| Area | Evidence | Gate disposition |
| --- | --- | --- |
| Descriptor and interface coverage | 48/48 qualification wrapper PASS, legal READY spans NPU/TME/isolation | Review the approved legal stall exclusion and per-run evidence. |
| Fault and reset coverage | 40/40 supplemental replay PASS including focused fault replays | Truncated RLAST requires hard reset per the accepted limitation. Unsolicited-response injection remains open. |
| Per-requirement source mutation | Questa 39/39, Verilator 39/39. Rates below. | READY controls and netlist samples are recorded separately. |
| Open review and system scope | Exact baseline B/C address order and independent protocol checker integration remain open. | Gate 4 requires lead disposition. Firmware and implementation gates have separate evidence. |
| NOT_RUN in R4 | WaveJSON comparison, board, system-level performance and routing | Outside this run. |

| Requirement | Questa source kills | Verilator source kills |
| --- | --- | --- |
| WG-A-01 | 2/2 (100%) | 2/2 (100%) |
| WG-A-02 | 3/3 (100%) | 3/3 (100%) |
| WG-A-03 | 3/3 (100%) | 3/3 (100%) |
| WG-A-04 | 5/5 (100%) | 5/5 (100%) |
| WG-C-01 | 2/2 (100%) | 2/2 (100%) |
| WG-C-02 | 2/2 (100%) | 2/2 (100%) |
| WG-C-03 | 2/2 (100%) | 2/2 (100%) |
| WG-F-01 | 2/2 (100%) | 2/2 (100%) |
| WG-F-02 | 2/2 (100%) | 2/2 (100%) |
| WG-I-01 | 3/3 (100%) | 3/3 (100%) |
| WG-I-02 | 2/2 (100%) | 2/2 (100%) |
| WG-P-01 | 2/2 (100%) | 2/2 (100%) |
| WG-R-01 | 4/4 (100%) | 4/4 (100%) |
| WG-R-02 | 3/3 (100%) | 3/3 (100%) |
| WG-S-01 | 2/2 (100%) | 2/2 (100%) |
| WG-S-02 | 2/2 (100%) | 2/2 (100%) |
| WG-T-01 | 3/3 (100%) | 3/3 (100%) |
| WG-T-02 | 2/2 (100%) | 2/2 (100%) |
| WG-T-03 | 2/2 (100%) | 2/2 (100%) |
| WG-V-01 | 2/2 (100%) | 2/2 (100%) |
| WG-V-02 | 2/2 (100%) | 2/2 (100%) |

The requirement-level mutation table combines the re-executed R4 controls with the previous source-variant results for unaffected checkers. WG-S-01, WG-S-02 and WG-P-01 rates refer to the subsystem probes listed in the RTM. Firmware fallback, processor publication barriers and product-level performance require system evidence. [RTM](../dv/RTM.md)

## Clean qualification matrix

**48/48 qualified.** The wrapper exited 0 with 48 PASS verdicts. The qualification runs scored 7,536 frozen descriptors and 96 TME and isolated-read prelude jobs. Each passing run exercised zero through four read credits. Per-run legal READY antecedents ranged from 126,116 to 527,471 for R and 2,576 to 5,452 for B. Passing runs hit 91/91 smoke or 270/270 full bins. Native simulator exit codes appear in parentheses. The clean run and supplemental logs contain no process-kill or lost-license diagnostics.

Each run exercised 20 of 20 AXI4-Lite properties. Ideal and randomized runs exercised 23 and 25 of 27 HP0 properties, respectively.

| Simulator | PP | Backpressure | Seed | Smoke verdict | Full verdict |
| --- | --- | --- | --- | --- | --- |
| questa | 0 | ideal | 1 | PASS (0) | PASS (0) |
| questa | 0 | ideal | 2 | PASS (0) | PASS (0) |
| questa | 0 | ideal | 3 | PASS (0) | PASS (0) |
| questa | 0 | random | 1 | PASS (0) | PASS (0) |
| questa | 0 | random | 2 | PASS (0) | PASS (0) |
| questa | 0 | random | 3 | PASS (0) | PASS (0) |
| questa | 1 | ideal | 1 | PASS (0) | PASS (0) |
| questa | 1 | ideal | 2 | PASS (0) | PASS (0) |
| questa | 1 | ideal | 3 | PASS (0) | PASS (0) |
| questa | 1 | random | 1 | PASS (0) | PASS (0) |
| questa | 1 | random | 2 | PASS (0) | PASS (0) |
| questa | 1 | random | 3 | PASS (0) | PASS (0) |
| verilator | 0 | ideal | 1 | PASS (0) | PASS (0) |
| verilator | 0 | ideal | 2 | PASS (0) | PASS (0) |
| verilator | 0 | ideal | 3 | PASS (0) | PASS (0) |
| verilator | 0 | random | 1 | PASS (0) | PASS (0) |
| verilator | 0 | random | 2 | PASS (0) | PASS (0) |
| verilator | 0 | random | 3 | PASS (0) | PASS (0) |
| verilator | 1 | ideal | 1 | PASS (0) | PASS (0) |
| verilator | 1 | ideal | 2 | PASS (0) | PASS (0) |
| verilator | 1 | ideal | 3 | PASS (0) | PASS (0) |
| verilator | 1 | random | 1 | PASS (0) | PASS (0) |
| verilator | 1 | random | 2 | PASS (0) | PASS (0) |
| verilator | 1 | random | 3 | PASS (0) | PASS (0) |

## Supplemental replays

**40/40** supplemental replays passed. The WG-off subsystem replay from fresh builds passed on questa, verilator. The table gives each suite's scored job count and replay result.

| Simulator | PP | Mixed | Single address | Compatibility | Faults | Resets | TME | READY prelude | Abort sweep |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| questa | 0 | 11 PASS | 12 PASS | 16 PASS | 12 PASS | 9 PASS | 1 PASS | 2 PASS | 24 PASS |
| questa | 1 | 11 PASS | 12 PASS | 16 PASS | 12 PASS | 10 PASS | 1 PASS | 2 PASS | 24 PASS |
| verilator | 0 | 11 PASS | 12 PASS | 16 PASS | 12 PASS | 9 PASS | 1 PASS | 2 PASS | 24 PASS |
| verilator | 1 | 11 PASS | 12 PASS | 16 PASS | 12 PASS | 10 PASS | 1 PASS | 2 PASS | 24 PASS |

| Simulator | PP | Malformed-RID stalled cycles | R stability antecedents in full fault suite | Successors with legal R and B |
| --- | --- | --- | --- | --- |
| questa | 0 | 1 | 2 | 4 |
| verilator | 0 | 1 | 2 | 4 |
| questa | 1 | 1 | 2 | 4 |
| verilator | 1 | 1 | 2 | 4 |

| Simulator | PP | Focused VCD replay | Result |
| --- | --- | --- | --- |
| questa | 0 | fault_early | PASS |
| verilator | 0 | fault_early | PASS |
| questa | 0 | fault_rid | PASS |
| verilator | 0 | fault_rid | PASS |
| questa | 1 | fault_early | PASS |
| verilator | 1 | fault_early | PASS |
| questa | 1 | fault_rid | PASS |
| verilator | 1 | fault_rid | PASS |

All four focused RID traces show RVALID high and RREADY low for RID 0 at 4,095 ns, before isolation asserted. The prior malformed RID has already marked the response history dirty, so the cycle exercises R stability while the legal READY assertion's antecedent is false. Each full fault replay exercises two R stability antecedents and finds both channels legal again in all four scored successors. No malformed B stall was witnessed in these replays. B stability remained active throughout.

## Controls and sampled netlist mutants

| Simulator | Affected variant or control | Outcome |
| --- | --- | --- |
| questa | M30 | KILLED |
| questa | READY_R | KILLED |
| questa | READY_B | KILLED |
| questa | M04 | KILLED |
| questa | M10 | KILLED |
| questa | M11 | KILLED |
| questa | M12 | KILLED |
| verilator | M30 | KILLED |
| verilator | READY_R | KILLED |
| verilator | READY_B | KILLED |
| verilator | M04 | KILLED |
| verilator | M10 | KILLED |
| verilator | M11 | KILLED |
| verilator | M12 | KILLED |

The READY-drop cases qualify the instrumentation. They carry no source mutation credit. The unmodified Yosys export completed a clean control replay on each simulator.

| Simulator | Sampled netlist mutations detected | Sample size |
| --- | --- | --- |
| questa | 6 | 6 |
| verilator | 6 | 6 |

## Reproduction and freeze

Tool versions were QuestaSim 10.7c, Verilator 5.032 and Yosys 0.52.

```powershell
$dv = 'p3/08_window_gen/dv'
$build = "$dv/build/r4_clean"
python -B "$dv/run_subsystem.py" --build-dir $build --timeout 600
python -B "$dv/replay_subsystem.py" --build-dir $build --sim questa --pp 1 --campaign faults
python -B "$dv/replay_subsystem.py" --build-dir $build --sim questa --pp 1 --campaign faults --case fault_rid --trace
python -B "$dv/mutate_subsystem.py" --baseline $build --build-dir "$dv/build/r4_controls" --sim questa --mutants M30 READY_R READY_B M04 M10 M11 M12 --jobs 1
python -B "$dv/mutate_yosys.py" --baseline $build --build-dir "$dv/build/r4_yosys_q" --sim questa --count 4
python -B "$dv/run_legacy.py" --sim questa --build-dir "$dv/build/r4_legacy_questa" --timeout 300
python -B "$dv/tests/test_run_dv.py" -v
```

Supplemental runs use both simulators and both bank modes at randomized seed 1. The source controls, Yosys checks and WG-off replay ran on both simulators. The wrapper self-test passed all eight controlled scenarios. The expanded Yosys sample takes the first two unseen entries from `mutate -list 8 -seed 1` after removing the four original entries, as in R3. Logs, JSON verdicts and focused VCDs are in the ignored build tree. No board activity was performed.

The RTL matched `94e31ee88eba671ce90f81879515f04d375ecdb0`. The versions of R1, R2 and R3 at `96d1248` are preserved. Both vector aggregates matched the existing freeze. The Gate B ledger, coverage policy and RTM are refrozen in the manifest. [Frozen digests](../dv/ORACLE_MANIFEST.md)
