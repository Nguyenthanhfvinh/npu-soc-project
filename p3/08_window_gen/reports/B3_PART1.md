# Window generator independent verification, Part 1

Baseline `a586fde`, Gate B approved 2026-12-01. The testbench and expected values were prepared without opening B2 RTL. The only DUT compiled or simulated was the explicitly inert specification-interface stub. Gate 3/3b property review and Gate 4/5 remain pending.

This report records the original `93ba0b1` state and commands. The 2026-12-02 [approved corrections and replay](B3_PART1_FIXES.md) supersede OPEN-01 and OPEN-03.

## Deliverables

- [Oracle manifest](../dv/ORACLE_MANIFEST.md) pins the approved sources, stimulus and expected results. The full campaign sweeps Cin=1…128, both padding modes, Wout=8 and rejected Wout=7, M-tile row crossings, B-D7 error and reason priorities, and D2 off/on with matching data.
- [Testbench](../dv/tb/wg_tb_top.sv) scores committed scratch-A words, DMA source beat multiplicities, bus spans, C bytes, guards and CSR-visible job outcomes. [Properties](../dv/tb/wg_props.sv) cover AXI, CSR readbacks and bank ownership observations. The two bank modes use the same expected input and output values. AXI traffic uses independent seeded delay streams.
- [Coverage witnesses](../dv/COVERAGE.md), [RTM and clause map](../dv/RTM.md), and [mutation plan](../dv/MUTATION_PLAN.md) map assertions and exclusions to the approved contract and record remaining monitors and sequences.

## Part 1 execution

| Check | Observed result |
|---|---|
| Preserved pre-change Verilator binary, ideal seed 1, ping-pong | Bounded replay printed reset release and CSR entry then timed out after 6 s, exit 124. The Lite driver had driven and sampled handshake signals at rising edges. The updated driver drives on falling edges, samples on rising edges and uses per-channel deadlines. |
| Oracle self-check | Two commands exited 0. Smoke emitted 75 descriptors (49 legal, 26 rejected), full emitted 239 (213 legal, 26 rejected). Scalar Packed-A consumed words and the direct convolution agreed with the golden operation for all relevant legal vectors. The checker does not independently validate every address in the emitted DDR image, as shown by OPEN-01. |
| QuestaSim 10.7c compile and elaboration | Two bank builds completed with exit 0 and `vlog` reported 0 errors. Each image elaborated and ran the bounded negative sanity cases. |
| WSL Verilator 5.032 compile and elaboration | Two `--binary --timing --assert` builds completed with exit 0. Each image elaborated and ran the bounded negative sanity cases. |
| Stub negative sanity, direct simulator commands | 16/16 executions matched the expected failure with exit 0 and an explicit `B3_RESULT FAIL` before normal simulator exit. Each simulator × bank mode ran one ideal case at seed 1 and randomized cases at seeds 1, 2 and 3. Each case was limited to one synthetic job and reported 8,594 scoreboard errors, 10 assertion failures and 0/91 job bins. The failures include required CSR readbacks, no DMA/IRQ and zero of 6,912 expected A commits. |
| Real RTL behavior, traffic, waveform comparison, mutation and synthesis | NOT_RUN. Neither real RTL nor an adapter was part of these executions. |
| B-D11, B-D12 and system/board results | NOT_RUN. No 100 MHz implementation, resource deltas, WNS, WHS, DRC, measured image traffic, firmware, logit or timing values were obtained. |

Run the two oracle commands from [the manifest](../dv/ORACLE_MANIFEST.md). For stub compilation from repository root, the following invokes the compile helper only. Use `compile_questa` and `compile_verilator` with `pp=0` and `pp=1`. The compile logs are under `dv/build/questa_pp*/vlog.log` and `dv/build/vl_pp*.log`.

```powershell
python -B -c "import sys; sys.path.insert(0, 'p3/08_window_gen/dv'); import run_dv as r; sys.exit(not r.compile_questa(1, list(map(str, r.STUB)), []))"
python -B -c "import sys; sys.path.insert(0, 'p3/08_window_gen/dv'); import run_dv as r; sys.exit(not r.compile_verilator(1, list(map(str, r.STUB)), []))"
```

From the corresponding `dv/build/questa_pp1` directory, the bounded negative sanity command is below. Replace `pp1` with `pp0` for single-bank mode. For the randomized entries use `+BP=1` with seeds 1, 2 and 3.

```powershell
vsim -c -onfinish stop -l sanity_s1_bp0.log wg_tb_top '+VEC=../freeze/smoke' '+SEED=1' '+BP=0' '+MAXJOBS=1' -do 'onerror {quit -code 1}; run -all; quit -code 0'
```

From the corresponding `dv/build/vl_pp1` directory inside WSL, use the same seed and mode substitutions.

```sh
timeout 20s stdbuf -oL ./wg_tb +VEC=../freeze/smoke +SEED=1 +BP=0 +MAXJOBS=1
```

The previous build directories and new transcripts remain under the ignored `dv/build/` directory. The earlier Questa transcript reached a stub scoreboard failure with zero design data, as expected. Compile and negative harness sanity do not qualify the production design.

## Open items for integration

| ID | Finding and action |
|---|---|
| OPEN-01 | Confirmed oracle fixture defect. `oracle/wg_oracle.py` at `region()` and its B-region call adds a 64-byte leading B guard over preceding live A in `b_after_suffix`. In the smoke freeze, A at `0x10010048` should contain bytes `7bc684beb5758b18` in increasing-address order. The emitted DDR contains `5a5a5a5a5a5a5a5a`. An otherwise correct DUT can be falsely failed. Preserve the current replay. The proposed fix sets guards only where no payload word occupies that address, checks every emitted payload against its reference, re-freezes both manifests and reruns the fixture under both simulators. |
| OPEN-02 | For a matching geometry whose M/N/K or action budget fails, the oracle uses code 1 and reason 0. The B-D7 three geometry reasons are reserved for their enumerated predicates. Address overlap/wrap precedence follows the stated category order in tested cases. Mixed faults combining wrap with another operand's misalignment are deferred because the text admits a per-operand interpretation. |
| OPEN-03 | Confirmed runner result-accounting defect. `dv/run_dv.py:95–106` captures the native simulator exit code and discards it when returning the result. A result marker could survive an abnormal process exit. `--require-cov` is opt-in at lines 117 and 123–124, so a default run can silently omit required coverage gating. Direct runs inspected status and logs independently. The runner correction is pending specific approval. |
| OPEN-04 | The Part 2 adapter must establish the observable contract for commit, A-ready, launch and busy-bank signals. Exact ready/consume checks for A and B, final C response causality, ownership/exclusion, private-row action monitoring, fault/drain timing and the full firmware campaign are listed in the RTM. |
| OPEN-05 | The source contains 20 Lite and 22 HP0 protocol/profile properties. Three Lite request-stall properties and two HP0 response-stall properties need observed witnesses with an integrated peer. Strict per-interface exercised counts, project checker binding, dynamic coverage closure and per-requirement mutation scores remain pending. |
| OPEN-06 | Fixed-mode C is differential against legacy execution, and VGU masks the unspecified sample gaps in the current scoreboard. Extend coverage for VGU padding/packed span policy, exact B/C trace, bad coefficients and FC bypass with the pinned contracts before production sign-off. |

Retain the approved B-D11 controls at ≥900 KiB/image for D2-off and ≥743 KiB/image for D2-on. Evaluate the other approved metrics on the matched shipping D2-on pair. The B-only route limits are +3,000 LUT, +1,300 FF, +1 RAMB36 and +2 DSP, with 100 MHz, WNS/WHS ≥0, DRC 0.
