# Window generator independent verification, B3 Part 2 R3

**Gate 4 remains open.** The conditional HP0 exclusion is inactive. R3 assesses legal response readiness in each run, requires both original stall antecedents, and handles truncated early RLAST as the accepted safe-HOLD limitation. [R1 evidence](B3_PART2.md) [R2 evidence](B3_PART2_R2.md) [Lead decisions](../GATE_B_DECISIONS.md)

## Scope and freeze

The input branch head was `47e8a1f`. The production RTL is pinned to `94e31ee88eba671ce90f81879515f04d375ecdb0`. The RTL diff is empty. The boundary gasket also matches the `origin/main` copy. R1 and R2 report contents are unchanged.

| Text source | R2 normalized SHA-256 | R3 normalized SHA-256 |
|---|---|---|
| SPEC.md | `b79228205761fd46113d3d0e86242e7e96664f03c199b08446480b83164080c3` | `67062ecb299166d336cec2a9f140fda96842b788c6d3fb56f8ed3801fa313d2b` |
| GATE_B_DECISIONS.md | `a24735cb7645d28e921e12ccc517c83cfa1e383040abf8e5d1b115f93bdb785b` | `b3ee8a9f6fdcc6581a76eb4af2696602cf03738e3f0faab9a547a6df967a63e8` |

The 75-job smoke and 239-job full aggregates still match the recorded manifests. TME and isolation use separate prelude vectors in the matrix, and the abort sweep uses its own supplemental vectors. Prelude jobs keep error and assertion accounting. Their functional bins are cleared before the main campaign. [Oracle freeze](../dv/ORACLE_MANIFEST.md)

## HP0 legal response readiness

The checker samples `P_LEGAL_R_READY` and `P_LEGAL_B_READY` whenever eligible VALID is offered. The BFM classifies a response using accepted request queues, ID, and the expected burst position. The legal flag does not depend on READY. Legal SLVERR responses still qualify. Intentionally malformed bursts remain subject to both original response stability checks, including when the response is held.

The formal harness instantiates the pinned DMA and isolation gasket for the two NPU modes, and the pinned tensor mover for the TME path. The peer supplies ordered ID-zero R and B with unconstrained response latency, gives R only when an AR credit exists, supplies RLAST at the recorded length, and gives B only after AW and final W credits exist. A four-credit cap models the fabric. The NPU model allows arbitrary abort, drives abort during isolation, and permits isolation release after boundary clean and recovery. It uses a one-cycle scratch read response and the subsystem's constant DDR idle input. The TME abstraction grants its requested ownership for the full run. The CSR isolation state machine and shared-owner mux are exercised by the simulation prelude. [Formal model](../dv/formal/hp0_ready_formal.sv)

| Formal run, Yosys 0.52 | Result and scope |
|---|---|
| Initial combined NPU, depth 20 | Pipelined counterexample in the preliminary environment, which permitted isolation to drop while requests were still owed. The trace includes isolate deassertion at step 7 after step 6 asserted it during a read. The production guard admits release only after recovery. This input sequence falls outside that guard, and its trace is retained. |
| Lifecycle-constrained combined run, depth 20 | Serial DMA + gasket and TME bounded checks completed. Pipelined DMA + gasket hit the 120-second solver limit. |
| Lifecycle-constrained split run, depth 16 | Bounded checks completed for serial read/write, pipelined read/write and TME. Fixed command direction applies to the split NPU variants. |
| Split run with independent abort and isolation, depth 16 | The serial read/write, pipelined read/write and TME bounded checks completed. This variant does not force abort when isolation asserts. |
| Temporal induction, maximum length 8 | The induction steps did not close. The induction countermodels may start in unreachable states and provide no reset-reachable DUT counterexample. |
| ABC PDR with folded environment assumptions | TME proved on the reset-initialized two-state model. Serial and pipelined NPU checks were undecided at their 25-second limits. |

The depth-20 TME B witness query returned no model. The depth-20 R and depth-40 B witness searches timed out. TME R and B offers were observed in simulation, so the short bounded TME result carries no separate claim about exercisability.

Both stall antecedents remain required. A bounded result, including any vacuity in the short TME horizon, is insufficient to activate the exclusion. Neither assertion nor coverage threshold was lowered.

### F-05 READY during malformed-read drain

In `fault_rid`, the first response carried a wrong ID. A later beat of the accepted burst carried the expected ID and burst framing. The scoreboard classified that individual beat as eligible, and `P_LEGAL_R_READY` fired while the fault was developing and the boundary had yet to enter isolation. The ordered peer held the response until READY resumed. The same single assertion failure reproduced in both bank modes and both simulators. The burst's complete history includes a malformed beat, so it falls outside the compliant-history assumptions of the formal runs. The failure stays visible in the supplemental suite. Both focused ping-pong traces at randomized seed 1 show RID 1 accepted at 4,075 ns, RID 0 accepted at 4,085 ns, and another RID 0 with RVALID high and RREADY low at 4,095 ns. The held beat was accepted at 4,105 ns with isolation asserted. The VCD and log use the stem `replay_<sim>_faults_pp1_s1_bp1_fault_rid` under the clean build.

## Qualification matrix

The corrected wrapper exited 1 with **0/48 qualified**. The clean runs scored **7,536/7,536** frozen descriptors and **96/96** preliminary TME/isolated-read jobs, with zero scoreboard and SVA failures. Each passed native process completion and hit all frozen functional bins, 91 in smoke and 270 in full. The remaining two misses in every run were `P_R_STABLE` and `P_B_STABLE`. QuestaSim 10.7c and Verilator 5.032 were used. The Questa matrix intervals span 11:48:16 to 11:53:11 local.

| Simulator | Bank | Backpressure | Seed | Smoke verdict | Full verdict |
| --- | --- | --- | --- | --- | --- |
| questa | single | ideal | 1 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | ideal | 2 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | ideal | 3 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 1 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 2 | COVERAGE_MISS | COVERAGE_MISS |
| questa | single | random | 3 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 1 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 2 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | ideal | 3 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 1 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 2 | COVERAGE_MISS | COVERAGE_MISS |
| questa | ping-pong | random | 3 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 1 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 2 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | ideal | 3 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 1 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 2 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | single | random | 3 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 1 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 2 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | ideal | 3 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 1 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 2 | COVERAGE_MISS | COVERAGE_MISS |
| verilator | ping-pong | random | 3 | COVERAGE_MISS | COVERAGE_MISS |

| Exercised antecedent or witness | Per-run count range |
| --- | --- |
| Legal R | 126,116 to 527,471 |
| Legal B | 2,576 to 5,452 |
| Legal TME R | 512 to 512 |
| Legal TME B | 32 to 32 |
| Legal R during isolation | 18 to 18 |
| Raw pending commit during abort | 1 to 1 |

All 48 runs recorded all five external read-credit levels from zero through four. The abort property was exercised during the in-campaign soft reset. Each run exercised 20 of 20 AXI4-Lite interface properties. HP0 exercised 23 of 27 in ideal and 25 of 27 in randomized runs. Ideal runs also left AR and AW stall stability unexercised, consistent with the existing ideal-mode coverage policy. The bank-specific scratch properties retain their existing applicability rules. The two legal-response properties remained active throughout the run.

The clean matrix and all counted follow-ups ran with at most two simulator jobs in flight. The interrupted preliminary bring-up is outside the matrix. No counted run showed a process-kill, lost connection or license-interruption diagnostic.

## Safe HOLD and supplemental replays

Table entries are descriptor counts at randomized seed 1. The combined fault suites had one READY assertion failure each, with all descriptor scoreboards clean. There were also four passing focused truncated-read trace replays. Both WG-off legacy subsystem replays passed using their pinned compiled models.

| Simulator | PP | Mixed | Single fault | Compatibility | Fault and restart | Reset phases | TME copy | Abort sweep |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| questa | 0 | 11 | 12 | 16 | 12 / READY FAIL | 9 | 1 | 24 |
| questa | 1 | 11 | 12 | 16 | 12 / READY FAIL | 10 | 1 | 24 |
| verilator | 0 | 11 | 12 | 16 | 12 / READY FAIL | 9 | 1 | 24 |
| verilator | 1 | 11 | 12 | 16 | 12 / READY FAIL | 10 | 1 | 24 |

Truncated early RLAST must enter HOLD, report read fault 5 and error IRQ, suppress DONE and writes, and stay in HOLD during repeated status reads after soft reset and isolation requests. Hard reset returns to IDLE. The following descriptor checks the successor scratch and output data. The malformed transfer with a correctly positioned trailing LAST still uses the normal isolation recovery sequence. The wrong ID and late LAST witnesses retain their required recovery checks. The preserved truncated VCDs are in the clean build under the fault replay names. [WG-R-01](../SPEC.md)

## Abort-phase sweep and negative controls

| Simulator | Focused variant | Outcome |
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

| Simulator | Fast offsets with overlap | Gather offsets with overlap | Tail offsets with overlap |
| --- | --- | --- | --- |
| questa | 8 | 4 | 8 |
| verilator | 8 | 4 | 8 |

The fast, straddling and tail shapes each issue a real soft-reset MMIO transaction at eight offsets. A hierarchical sample counts actual `abort_i` overlap with the raw pending commit before the external clamp. The checker scores only the committed scratch write during active abort. M30 removes the clamp in a scratch copy. The readiness drop controls are instrumentation qualification and carry no mutation-rate credit. M30 triggered 20 abort-commit failures on each simulator. R3 reran five affected source mutants. Combined with the 34 unaffected R2 results, each simulator has detected all 39 source mutants across the two revisions.

## Yosys survivor analysis

| Simulator | Sample index | R3 outcome | Witnesses with detection |
| --- | --- | --- | --- |
| questa | 1 | DETECTED | cin013, g02_t1p1, g18_t1p1, g19_t1p1 |
| questa | 2 | DETECTED | g02_t1p1 |
| questa | 3 | DETECTED | cin013, g19_t1p1 |
| questa | 4 | DETECTED | g19_t1p1 |
| verilator | 1 | DETECTED | cin013, g02_t1p1, g18_t1p1, g19_t1p1 |
| verilator | 2 | DETECTED | g02_t1p1 |
| verilator | 3 | DETECTED | cin013, g19_t1p1 |
| verilator | 4 | DETECTED | g19_t1p1 |
| questa | 5 | DETECTED | cin013, g02_t1p1, g19_t1p1 |
| questa | 6 | DETECTED | cin013, g02_t1p1, g18_t1p1, g19_t1p1 |
| verilator | 5 | DETECTED | cin013, g02_t1p1, g19_t1p1 |
| verilator | 6 | DETECTED | cin013, g02_t1p1, g18_t1p1, g19_t1p1 |

The first survivor from R2 fixed the pass term of the straddle commit expression high. The prior `cin013` case used an aligned tile width. The follow-up exercises the straddling address with `g02_t1p1`. The second survivor inverted the Q output bit 8 of the row remainder counter. Beat and final C comparisons can miss writes to a row's alignment suffix when the extra bytes never reach a valid lane. R3 counts actual per-byte line-store writes and compares the total with the descriptor width times Cin at row publication. The follow-up includes a phased short row and 512-byte and 520-byte rows. Both simulators detected all six sampled variants, including both former survivors. The row remainder variant published 264 bytes instead of 520 in the new witness. Samples 5 and 6 were the first two unseen entries from `mutate -list 8 -seed 1` after removing the four original entries. The six netlist samples carry no source-mutation credit. No variant is excluded on equivalence grounds without proof.

## Reproduction and remaining gates

```powershell
$dv = 'p3/08_window_gen/dv'
$build = "$dv/build/r3_clean"
python -B "$dv/formal/check_hp0.py" --build-dir "$dv/build/r3_formal_guarded" --depth 20
python -B "$dv/formal/check_hp0.py" --build-dir "$dv/build/r3_formal_split" --depth 16 --split --solver-timeout 40
python -B "$dv/formal/check_hp0.py" --build-dir "$dv/build/r3_formal_independent" --depth 16 --split --independent-abort --solver-timeout 30
python -B "$dv/formal/check_hp0.py" --build-dir "$dv/build/r3_formal_induction" --depth 8 --split --induction --solver-timeout 15
python -B "$dv/formal/check_hp0.py" --build-dir "$dv/build/r3_formal_pdr_retry" --pdr --solver-timeout 25
python -B "$dv/run_subsystem.py" --build-dir $build --timeout 600
python -B "$dv/replay_subsystem.py" --build-dir $build --sim questa --pp 1 --campaign faults --case fault_early --trace
python -B "$dv/replay_subsystem.py" --build-dir $build --sim questa --pp 1 --campaign faults --case fault_rid --trace
python -B "$dv/mutate_subsystem.py" --baseline $build --build-dir "$dv/build/r3_controls" --sim questa --mutants M30 READY_R READY_B M04 M10 M11 M12 --jobs 1
python -B "$dv/mutate_yosys.py" --baseline $build --build-dir "$dv/build/r3_yosys_q" --sim questa --count 4
```

Repeat the supplemental replay for each simulator and bank, and the focused controls for Verilator. Logs and traces remain in the ignored build tree. Full WaveJSON comparison stays **NOT_RUN**. Gate 3/3b review, the conditional HP0 proof, and Gate 4 disposition remain open. No board activity was performed.
