# C3 Part 2 pool and pack qualification

**Qualification failed.** Every live campaign missed the functional coverage gate, and ping-pong also failed action retirement order. No Gate 4 or release approval is claimed.

## Pinned inputs

| Item | Commit and scope |
|---|---|
| C3 Part 1 input | `bf13463d5d3bda1baafa515961cc7361f108233b` |
| Independent review | `a6c2c92a8b11603fd49a40f6b92c3471a2d75b95`, including the separate `dv_review` oracle |
| Stage 1 freeze, before C2 access | `3e20666e40bcc2195cd8857654782d1c20b8e050` |
| Production source | `4da1d20`, merged after the freeze at `b842f95` |
| Stage 2 adapter | `c5404e5f295f126901d9745d933b560610de0df2`, corrected at `889c01cda7b4f0028018c0e320b6e822e343666d` |

`git diff --exit-code 4da1d20 -- fpga/zedboard/rtl` returned 0 with an empty diff. Single-bank replay generates simulation-only wrappers that expose the existing core's bank parameter. The wrapper generator changes the two temporary module names, the instance type, and the parameter connection. Verilator did not support a multi-level defparam. The shipping wrappers and core were retained byte for byte in the repository.

The Stage 1 Questa peer controls ran **after** the C2 merge, from an archive of `3e20666` containing the DV and spec dependencies only. The test group passed. The frozen source predates C2 access. Execution of its peer controls does not.

### Changes after RTL access

- `dv/tb/pk_tb_top.sv` at `889c01c` adds `+SEPARATE_MAX_ACTIONS` to the campaign driver and coverage summary. It omits exactly one endpoint case and its bin, preserves original case indices and checks all other bins and antecedents. Each Full result must be combined with the separately executed endpoint from the same simulator and bank. Without the plusarg, the frozen Full behavior is unchanged. The endpoint took 118–123 seconds in Questa and 24–32 seconds in Verilator, so this split avoids rerunning it in every Full seed.
- `dv/OBSERVATION_CONTRACT.md` at `889c01c` corrects the description of the fixed-MNIST collector trace. No comparison was removed. The adapter now binds both programmable VGU and fixed packed collector writes. The smoke diagnostic on the earlier adapter expected 680 words and saw zero with otherwise complete DDR output. That diagnostic was a binding error. The earlier matrix is retained as diagnostic evidence.
- `git diff 3e20666 -- p3/09_pool_pack/dv/tb/pk_tb_top.sv p3/09_pool_pack/dv/OBSERVATION_CONTRACT.md` isolates the two changes to frozen DV artifacts. The remaining Stage 1 checks, oracle, fixtures and runner are identical to the freeze.

## Evidence

| Check | Outcome |
|---|---|
| Independent oracle self-check | PASS, exit 0. The previous confirmed validation and arithmetic oracle remains separate from the testbench fixture generator. |
| Independent fixture replay | PASS, exit 0, 116 smoke and 148 full descriptor records without mismatches in fields compared by the separate replay. The replay has no physical burst oracle and excludes fixed-MNIST byte comparisons from this command. The full and smoke fixture digests match the frozen manifest. |
| Frozen host runner controls | PASS, exit 0, three groups and 64 subprocess classifications. Duplicate stub case identity and missing mandatory READY evidence were rejected. A campaign file edit before compilation and fixture-byte edit after compilation were each refused before simulation. |
| Stage 1 Questa peer controls from the frozen archive | PASS, exit 0. Named diagnostics detected retirement before B, missing scratch observations, an inflated pending interval, wrong EXT_CTRL phase, and leaked DONE. The same-edge row-start/command witness passed. |
| Verilator 5.032 static elaboration, ping-pong and generated single-bank wrappers | PASS, exit 0 on each. Static lint was not a simulation or behavioral result. |
| Yosys 0.52 pool/row-RAM sample | `mutate -list 8 -seed 1` produced eight candidates. An `emit_last_w` forced-zero candidate was applied and `check` returned zero problems. To retain the adapter's hierarchical taps, dynamic replay used the source-equivalent single-net force in a scratch-only copy. Questa killed it by P65 `P_CMD_MAX512` with native exit 0 and a FAIL marker. The initial Verilator replay exited 6 on design assertion `PK_F01_cmd` before a C3 marker. Changing only that embedded assertion's action to a warning in the copied mutant made the retry reach the independent P65 diagnostic and FAIL marker with native exit 0. Both targeted sample kills are excluded from the requirement-level score. |
| Production HP0 READY controls | PASS for targeted detection in all four simulator × bank combinations. The isolated unmodified minimum case had zero scoreboard/SVA errors, P71=1 and P72=256 hits. Each separate READY drop produced its named P71 or P72 diagnostic and a FAIL marker with native exit 0. This is eight targeted kills across the four combinations, outside the architectural mutation score. |

The lead's conditional P22/P45 decision is recorded in [Gate C decisions](../GATE_C_DECISIONS.md). P22/P45 remain enabled. The runner requires positive, clean P71/P72 counts from each real HP0 run before accepting the associated coverage claim. READY-drop results from a replay peer alone do not qualify that exemption.

## Binding review findings

| Classification | Requirement and source | Evidence |
|---|---|---|
| Failed phase witnesses | PK-I-02 and PK-R-01, `fpga/zedboard/rtl/npu_csr.sv:266–284`, `zedboard_axil_bridge.sv:42–54,86–107`, `zedboard_npu_subsys.sv:333–349` | `restage_val` and `restage_emit` reached effective PK_GEOM outside the requested phase in ideal smoke. START takes four validation edges, and a subsequent extension write must traverse the serialized bridge and generated CSR. In `abort_iso_mid`, the trigger was seen but the RMW condition was absent at the effective isolation request. These diagnostics are missed phase witnesses, with no claim about behavior during the uncovered intervals. Collection restaging, soft reset at AW/W/B conditions, response error, and their follow-on jobs passed in the single-bank ideal smoke log. |
| Confirmed observed order mismatch | PK-F-02, `fpga/zedboard/rtl/npu_controller.sv:75–96,111–127` | Questa ping-pong, ideal seed 1, `env_max_actions_65536`: at logical step 2 the checker expected COMPUTE index 2, but observed READ_A index 3. The next retirement was COMPUTE index 2. The foreground passed the background retirement. The marker reports `sb_err=41984 sva_fail=41984`, with named `CHK_ACTION_SEQ` and P67 diagnostics. The adapter reports actual retirement events. The lead must disposition whether PK-F-02 permits this retirement ordering. |
| Confirmed DV expectation issue | PK-B-02, `dv/oracle/pk_oracle.py:747–754,930` | The fixture requires two live slots whenever Wout is not divisible by eight. For a height-two tensor only one pooled row exists. In a 4×12 tensor the odd-row to next-even-row boundary is at raster pixel 24 and aligns to the eight-lane tile. Neither case witnesses the two-live-slot transition. The smoke log reports `CHK_PEAK_SLOTS_2_NOT_OBSERVED` in these cases. A descriptor such as 6×10 has an intermediate boundary at pixel 20 and remains a required two-live-slot witness. The frozen fixtures were not changed. |

## Qualification matrix and coverage disposition

Qualification requires the canonical runner's native return code, one result marker, zero scoreboard and SVA errors, 82/82 smoke or 83/83 full functional bins, every required antecedent, and at least 20 exercised HP0 write properties. The matrix schedules seeds 1–3 with both ideal and randomized backpressure. Full records the 147-case shard separately from the exact action-limit endpoint. Neither shard coverage nor one isolated passing job qualifies the Full campaign on its own.

| Simulator | Bank | Smoke | Full shard | Endpoint, ideal seed 1 |
|---|---|---|---|---|
| Questa 10.7c | Ping-pong | ASSERTION_FAIL | ASSERTION_FAIL | FAIL, native 0 with FAIL marker, 41,984 scoreboard and 41,984 SVA errors |
| Questa 10.7c | Single | CHECK_FAILURE | CHECK_FAILURE | PASS in isolated case, native 0, 65,536 observed actions, zero scoreboard/SVA errors |
| Verilator 5.032 | Ping-pong | ASSERTION_FAIL | ASSERTION_FAIL | FAIL, native 0 with FAIL marker, 41,984 scoreboard and 41,984 SVA errors |
| Verilator 5.032 | Single | CHECK_FAILURE | CHECK_FAILURE | PASS in isolated case, native 0, 65,536 observed actions, zero scoreboard/SVA errors |

The isolated endpoint exercised 22 HP0 write properties and had zero P71/P72 errors, with 64 B and 2,752,512 R antecedent hits per run. Three campaign-wide properties were unexercised in this isolated legal job. The corrected Smoke jobs `pk_off_fixed_mnist_ref` and `pk_off_fixed_mnist_badgeom` each compared 5,440 bytes, 680 packed collector words and 425 actions without error in the single-bank Questa ideal seed 1 run.

All 48 matrix runs returned native exit 0 and exactly one FAIL marker. All exercised 24 HP0 write properties and reported zero unexercised required antecedents. P71/P72 were exercised without error in all 48 runs. Functional closure was 71/82 for Smoke and 73/82 for the Full shard in every cell.

| Simulator | Bank | Campaign | BP | Seed | Exit | Scoreboard / SVA errors | Bins | Unexercised | HP0 write | P71 / P72 hits (failures) | Verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| questa | pingpong | full | 0 | 1 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | full | 0 | 2 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | full | 0 | 3 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | full | 1 | 1 | 0 | 3816 / 3780 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | full | 1 | 2 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | full | 1 | 3 | 0 | 3818 / 3782 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 0 | 1 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 0 | 2 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 0 | 3 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 1 | 1 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 1 | 2 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | pingpong | smoke | 1 | 3 | 0 | 1328 / 1300 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| questa | single | full | 0 | 1 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | full | 0 | 2 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | full | 0 | 3 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 1 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 2 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | full | 1 | 3 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| questa | single | smoke | 0 | 1 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| questa | single | smoke | 0 | 2 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| questa | single | smoke | 0 | 3 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 1 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 2 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| questa | single | smoke | 1 | 3 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | pingpong | full | 0 | 1 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | full | 0 | 2 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | full | 0 | 3 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | full | 1 | 1 | 0 | 3816 / 3780 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | full | 1 | 2 | 0 | 3822 / 3786 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | full | 1 | 3 | 0 | 3818 / 3782 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 0 | 1 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 0 | 2 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 0 | 3 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 1 | 1 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 1 | 2 | 0 | 1330 / 1302 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | pingpong | smoke | 1 | 3 | 0 | 1328 / 1300 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | ASSERTION_FAIL |
| verilator | single | full | 0 | 1 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | full | 0 | 2 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | full | 0 | 3 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 1 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 2 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | full | 1 | 3 | 0 | 36 / 0 | 73/82 | 0 | 24 | 1026 (0) / 714137 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 1 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 2 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | single | smoke | 0 | 3 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 1 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 2 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |
| verilator | single | smoke | 1 | 3 | 0 | 28 / 0 | 71/82 | 0 | 24 | 527 (0) / 338748 (0) | CHECK_FAILURE |

## RTM reconciliation and mutation

Every requirement in the [RTM](../dv/RTM.md) remains unsigned for live RTL until its required evidence exists. Scores below are separate per simulator. A score is never inferred from a fixture self-check, static lint, unqualified baseline, or stimulus-only peer.

| Requirements | Qualification scope | Questa mutation | Verilator mutation |
|---|---|---|---|
| PK-T-01, PK-T-02, PK-T-03, PK-T-04 | VGU and all shape/domain accept/reject checks, including limits | NOT_RUN | NOT_RUN |
| PK-O-01, PK-O-02 | Requantization order, saturation, signed comparison | NOT_RUN | NOT_RUN |
| PK-B-01, PK-B-02, PK-B-03, PK-B-04 | Collector pairing, straddles, padding, slot and emission observations | NOT_RUN | NOT_RUN |
| PK-L-01, PK-L-02, PK-L-03 | Dense output, WG/FC consumption, legacy VGU/raw/MNIST bypass | NOT_RUN | NOT_RUN |
| PK-F-01, PK-F-02, PK-F-03 | DMA bursts, action retirement, write-pending cycles, completion | NOT_RUN | NOT_RUN |
| PK-I-01, PK-I-02 | CSR, protection and effective staging phase | NOT_RUN | NOT_RUN |
| PK-V-01, PK-V-02 | Reason priority, ranges, quiet rejects | NOT_RUN | NOT_RUN |
| PK-R-01, PK-R-02 | Phase-targeted reset, abort, isolation, protocol-fault recovery and row RAM poison | NOT_RUN | NOT_RUN |
| PK-S-01, PK-S-02, PK-S-03, PK-P-01 | Firmware, diagnostics, system parity and authorized performance comparison | NOT_RUN | NOT_RUN |

The mutation threshold remains 85% per requirement per simulator, with a named causal diagnostic required for each kill. Requirement-level mutation scoring was not started because no campaign baseline qualified. Legacy bypass, PK × WG × VGU × D2, response-error and reset cases ran inside the failed campaigns. Network and firmware qualification and a dedicated protocol-fault-to-recovery control are NOT_RUN. Board and JTAG are outside this task.

Host evidence is retained under ignored `obj_dir/c3-p2`, including `stage1-controls.log`, `runner-final.log`, `triage.log`, `matrix-results.jsonl`, the per-run logs under `final-matrix` and `triage`, and the `yosys-*.log` and sample replay logs.
