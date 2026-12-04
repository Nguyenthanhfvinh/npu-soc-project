# NPU SoC V0 status — P0 to P4

Audit updated at **${audit_utc}** (UTC; Bangkok = UTC+7).
Data source: [PROJECT_STATUS_AUDIT.json](PROJECT_STATUS_AUDIT.json).

**RV64 firmware has run on the CVA6/Cheshire RTL simulation, controlling the NPU and running MLP/CNN inference.
The NPU wrapper has met 100 MHz timing. There is no bitstream yet and nothing has run on an FPGA board.**
VCU118 full-SoC build gate: **$fpga_build_status**; scope and evidence in section 9.

Read according to your needs:

- **Track progress:** this report, sections 1–10.
- **Write the project report:** [design process, debugging and supporting evidence](reports/PROJECT_ENGINEERING_REPORT.md).
- **Understand the architecture/flow:** [packing, PE timing, DMA, CSR/IRQ and recovery](reports/architecture/ARCHITECTURE_AND_FLOW.md).
- **Find logs/records:** [reports index](reports/README.md).

Integers in tables use commas as thousands separators; code/JSON literals are kept unchanged.
PASS is always tied to the verification scope in each section and does not replace board sign-off.

## 1. V0 goals and contract

CVA6 controls the NPU through CSRs; the NPU DMAs data and performs GEMM. The CPU does packing,
im2col, bias, requantization, ReLU, pooling and argmax.

| Component | Contract |
| --- | --- |
| Core arithmetic | Signed INT8 × INT8 → raw signed INT32; zero-point = 0 |
| Compute | 8×8 output-stationary array; K_TILE = 64; valid-K; accumulator kept across K chunks |
| Limits | M≤1,024, N≤256, K≤4,096; action cap≤65,536 |
| Buffer | A 512 B, B 512 B, C 256 B; 64 INT32 accumulators |
| Interface | ABI 1.0/25 CSRs; 64-bit DMA, 8 B aligned, INCR, ≤16 beats, not crossing 4 KiB; independent AW/W |

`T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
128×256×2,688 reaches exactly 65,536 actions; K=2,689 produces 67,072 and is therefore rejected.
The combination 1,024×256×4,096 produces 794,624 actions and is therefore invalid.
Baseline: [P0 V0](p0/requirements/NPU_SoC_P0_V0_BASELINE.md),
[whole-NPU MAS](p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md).

## 2. Progress by phase

| Phase | Deliverables | Confirmation level |
| --- | --- | --- |
| P0 | Raw-only V0 reference/config, old fused/K≤2,048 dropped | 20 tests/mode, rerun on WSL |
| P1-01 | SoC architecture, HAS, diagram, manifest | Documents/hash; not yet an SoC build |
| P1-02 | Systolic math/reference R1 | 19 tests/mode |
| P1-03 | Packing, planner, addressed DDR | 29 tests + 32-shape crosscheck/mode |
| P1-04 | CSR/controller/DDR | 28 unit + 11 integration/mode |
| P1-05 | Cycle/traffic budget with assumptions | 15 tests/mode |
| P2-01/02/03 | ABI, compute timing and beat DMA | 28/38/63 tests/mode |
| P2-04 | Live FSM/reset/isolation | 51 discovery = 42 unit + 9 INT; 5 crosscheck/mode |
| P2-05 | MAS, traceability and platform decisions | 200 test runs/mode; ${manifest_count} active manifests |
| P3-01 | Independent golden and vectors | 38 tests; 20 vectors; 23 live = 20 + 3 stall; 21 requests/mode |
| P3-02 | Synthetic MLP/CNN, C11 CPU path | 43 tests; 5 networks/10 GEMM/56 tensors per mode |
| P3-03 | SystemC/TLM LT VP | 24 directed tests in Release and Debug+UBSan; normal/-O |
| P3-04 | Trained MNIST and backend parity | 100 images/model; every tensor/logit matches, normal/-O |
| P4 | RTL, HAL, PLIC, SRAM macro, CVA6/Cheshire boot | RTL/HAL/CPU simulation PASS; wrapper route 100 MHz PASS |

The suites have overlapping scopes; the rows are not added up into a count of independent requirements/tests.
P1-02/03/04 have been rerun on WSL with metadata, not just relying on old text logs.

## 3. Evidence and integrity

Audit status: `${audit_status}`.

| Check | Current result |
| --- | --- |
| Active manifests P1-01…05, P2-01…04 | **${manifest_count}/9 hashes match**, including P1-02 logs |
| Freshness chain | **${freshness_count}/20 commands PASS**: 10 verifiers × normal/-O |
| Hash mismatch / skip | **0 / 0** |
| CSR validation equivalence | Directed, random, exhaustive and component proofs PASS |
| Cycles before/after CSR narrowing | 223 CPU executions/mode match every observable/cycle |
| Physical sign-off | **OPEN** |

The [structured P0/P1 audit](reports/technical_cleanup_20261018/p0_p1_regression.json)
and the records in section 4 store the invocation, optimization, UTC, results/skips and SHA-256.
Hashes confirm local integrity/freshness; they are not a signature or hardware evidence.
`--run` executes; `--check` checks freshness and must not be counted as a new test run.

## 4. Execution records and timing

| Record | started_utc | finished_utc | Evidence |
| --- | --- | --- | --- |
${record_rows}

Times are kept as recorded by each runner. P3-02 refreshes P3-01/P2-05, so the execution
intervals may be nested; do not use the difference between two `finished_utc` values to compute runtime.
The `platform` record is host/cross-compile; the CPU execution evidence is in the separate `CPU_RTL`.
The `VCU118_WRAPPER` record is a summary gate; the actual Vivado run times are in
[execution.json](reports/csr_width_20261021/vivado/execution.json).

## 5. Sample networks and inference results

| Network | Profile | Subset accuracy | Tensors/mode |
| --- | --- | ---: | ---: |
| MLP | 784→100→10 | 99/100 = 99% | 1,000 |
| CNN | 28×28×1 NHWC → Conv 3×3 valid, 8 channels → ReLU → Pool 2×2 → FC 10 | 97/100 = 97% | 1,300 |

Trained on 60,000 MNIST training examples, MLP 8 epochs/CNN 6 epochs;
calibration uses 512 training images. Evaluation preselects 100 test images/model, 10/class.
Weights/scales are pinned in the [artifacts and provenance](p3/04_trained_workloads/README.md).

Golden, live GEMM+C11, SystemC+C11, HAL-driven RTL and CVA6 firmware all have
tensor/logit parity evidence in the corresponding suite. Each inference backend
runs 200 networks/400 GEMM/2,300 tensors per mode; these are not added up into a number of distinct images.
Per-tensor, bias before half-away requant, ReLU/pool on the CPU, INT32 final logits.
Accuracy applies only to the subset; it is not the full 10,000 test images or an FPGA result.

## 6. Platform and firmware

| Component | Selected configuration |
| --- | --- |
| NPU CSR / supervisor | `0x03010000` / `0x03011000` |
| DMA uncached | `[0x80400000,0x80800000)`; 4 MiB; the HAL checks the whole span/overlap |
| AXI platform | Addr 48/data 64/master ID 2, fixed ID = 0; common 100 MHz |
| IRQ / timer | PLIC `0x04000000`, source 58, hart 0-M context 0; CLINT `0x02040000` |
| SRAM | A/B/C mapped to 3 RAMB36E2; synchronous read on one enabled edge, byte mask/CE hold |

The cache carve-out overlay and the 64-source PLIC have been **APPLIED** to the pinned Cheshire checkout
and to the native checkout used for the build. CVA6 executes MMIO, `fence iorw,iorw`, `wfi`, MEIP,
PLIC claim/complete 58, W1C, the `mtvec` ISR and `mret` in the RTL simulation.

Direct boot at `0x80000000`, bypassing the optional LLC/boot ROM, with some peripherals disabled;
this is not yet a production ROM/BSP. DMA must not have a cached alias; FENCE only orders.
The exact-cap fixture has A/B each 11,010,048 B long, so the HAL rejects it on the 4 MiB carve-out,
even after relocation. This is a platform limit, not an action-count error.
Details: [PLAT-01…08](p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md),
[HAL](platform/cheshire_v0/npu_hal.h), [CPU boot suite](p4/soc_boot/README.md).

## 7. RTL, validation and timing

| Test suite | Scope per mode | Result |
| --- | --- | --- |
| Generic RTL | 9 groups, 70 executions; 20 vectors, 21 requests; 12 SVA groups, 4 covers hit | PASS |
| HAL-driven RTL | 20 vectors, 7 rejects, 2 recoveries, 200 trained networks/400 GEMM | PASS |
| CVA6/Cheshire CPU | 223 boots: 20 vectors + 1 boot checking 7 rejects + 2 recoveries + 200 networks | PASS |
| CSR lockstep baseline | ${lockstep_jobs} jobs; ${lockstep_clocks} clocks | PASS |
| Additional CSR validation | ${followup_directed} boundary cases + ${followup_random} random jobs/4 seeds; ${followup_clocks} clocks | PASS |

Neither mode has skips. Additional SVA compares the old/new `validation_error` directly;
the baseline also exhaustively covers 262,144 tile/chunk combinations and runs 1,000,000 random bus cycles.
Component proofs check the quotient, address/overflow/overlap/priority and invalid dimensions.
A single-block SAT that timed out at 120 s is not counted as PASS. ABI, START/snapshot and latency are unchanged.

**Vivado 2025.1, `${part}`, ${clock_ns} ns / 100 MHz, wrapper OOC:**

| Post-route metric | Before CSR narrowing | Current |
| --- | ---: | ---: |
${timing_rows}

TNS is now 0, DRC 0 errors. Same 1 ns boundary budget and external reset false path;
HD.CLK_SRC/the external clock tree are not yet pinned to the full-SoC placement.
Separate Yosys mapping: ${yosys_lut} LUT, ${yosys_ff} FF, ${yosys_dsp} DSP48E2,
${yosys_ramb36} RAMB36E2; 0 check errors. Yosys numbers are not mixed with Vivado utilization.

| Verified firmware | Lowest cycles | Median | Highest | Median bus MB/s |
| --- | ---: | ---: | ---: | ---: |
${cpu_metrics_rows}

Cycles include CPU/ISR/packing/post-processing and the comparison with the golden; bus MB/s uses the beat count
and the simulation's 100 MHz assumption. This is not yet production inference latency, DDR silicon
bandwidth or speedup. It is not the same as the P1/P2 ledger.

Details: [timing](reports/csr_width_20261021/TIMING_REPORT.md),
[validation](reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md),
[RTL record](p4/reports/verification.json),
[HAL record](p4/platform_integration/reports/verification.json).

## 8. Issues resolved and current reports

| Issue | Resolution / where to look |
| --- | --- |
| Old P0 fused/K≤2,048 | Synchronized to raw INT32/K≤4,096 |
| Missing manifests, P1 logs without metadata | 9/9 manifests; structured WSL records |
| Windows Application Control blocking C executables/DLLs | Run natively on WSL; the current verification chain PASSES |
| Original PLIC has only 58 sources | 64-source overlay; source 58 claim/complete has run |
| CSR validation causing setup failure | Arithmetic narrowed to the bounds; uint64 addresses/65-bit carry kept; equivalence and wrapper OOC timing PASS; full-SoC timing in section 9 |
| Hung target / stale responses | Target reset + epoch/retirement guard in RTL simulation; physical scope in section 9 |
| Benchmark charged D-cache flush cost to the NPU phase | `fence iorw,iorw` at every measurement point, perf word cleared at boot; rerun on 15 November 2026 ([benchmark](reports/benchmark_20261111/README.md)) |
| R2 ping-pong controller: read bank switched while compute was still running, deadlock on abort/DMA error during overlap | RTL fixed, lockstep testbench against R1 added and bank/drain checked ([IP package](ip_package/npu_v1.0/INTEGRATION_GUIDE.md)) |
| HAS spec v0.1 had figures and descriptions that did not match the RTL/records | Rewritten as [HAS v0.2](doc/spec.md) according to the RTL, ABI 1.0 and current records |

Only the current reports are maintained. Old report copies, `before` directories, snapshots
and logs of superseded attempts have been removed. Execution logs serving as PASS evidence
and the fixed inputs for the equivalence tests are kept so the results can be reproduced.
Some snapshot paths in old package documents now only redirect to the
current record and contain no report copy.

Causes, fixes and the corresponding tests:
[engineering report](reports/PROJECT_ENGINEERING_REPORT.md).

## 9. Open items and closing conditions

$asic_summary_detail

$queue_cpu_detail

The [VCU118 full-SoC build suite](fpga/vcu118/README.md) has been implemented, including the
Cheshire + NPU top, DDR4 MIG, bus conversion/CDC, a 100 MHz clock and a reset that waits for calibration.
Current build gate: **$fpga_build_status**; see the
[execution results](fpga/vcu118/reports/EXECUTION_SUMMARY.md).
The two FPGA freshness checks in normal/-O are stored separately in the audit, outside the legacy chain of
20 commands. Synthesis results do not replace routed timing or a board boot.

Full-SoC timing from [acceptance `$fpga_timing_stage`]($fpga_acceptance_path),
kept separate from the wrapper OOC results in section 7:

| Setup WNS | Hold WHS | DRC errors |
| --- | --- | --- |
| $fpga_setup | $fpga_hold | $fpga_drc |

The timing gate passes when setup and hold WNS are non-negative and there are no DRC errors. CDC/reset
warnings and verification on the board still need a separate review.

$fpga_implementation_detail

$fpga_progress

$fpga_coverage_detail

The approach of reducing FDCPE macros to a single-reset-input FF when the other input is tied inactive
has a [primitive proof](fpga/vcu118/reports/reset_macro_equivalence/verification.json):
32 INIT/polarity variants, 256 directed state transitions, 20,000 random state
transitions and Yosys induction using the AMD model. The negative control is correctly rejected.
$fpga_reset_detail

The FPGA attachment has no signal confirming MIG internal retirement/reset, so the
physical isolation ACK is held at 0; FAULT_HOLD cannot recover on its own. The board
configuration connects all 64 PLIC sources, keeps the NPU at source 58 and ties sources 59–63 to 0.

| Gate | Available | Needed to close |
| --- | --- | --- |
| Full-SoC FPGA build | $fpga_build_status | $fpga_next_action |
| Physical isolation | DDR 4 burst slots/3 stages; reset/epoch guard; simulated recovery PASS | Integrate the commit/reset/response guard into the DDR controller on the board |
| Board boot | RV64 + ISR executed in RTL simulation | ROM/BSP, DDR initialization, bitstream and VCU118 boot |
| Coverage/formal | Local SVA, bounded 40-clock gasket proof and control induction | The upstream SVA macros are ASSERTS_OFF; no whole-fabric/liveness proof yet |
| Performance | [CPU vs NPU benchmark](reports/benchmark_20261111/README.md) on RTL simulation: NPU phase 0.92–62.6× versus the scalar CPU loop; end-to-end network 1.00–3.38×; uses at most 9.3% of the PE array | Measure on the board; compare with an optimized CPU kernel; START→DONE cycle counter in the NPU; integrate R2 ping-pong |
| Model evaluation | 100 images/model, every tensor/logit matches | Full test-set evaluation if broader accuracy is to be published |

A timeout does not create an isolation ACK. ACK is based on queue/gasket/reset qualification;
the firmware uses REQUEST → ACK → RECOVER → RECOVER_ACK → RELEASE. Beats committed
before an error are not rolled back; the failed inference is invalid. Fixed ID = 0 cannot defend against
a fake response carrying the current epoch injected after the trusted guard. There is no FPGA/board sign-off yet.

## 10. Using the documentation and reproduction

When writing the project report, use the [engineering report](reports/PROJECT_ENGINEERING_REPORT.md) for
the design/process/debugging; take results from the specific records and reports through the [index](reports/README.md).

Read-only checks in WSL from the root:

```bash
python tools/csr_width/verify.py --check
python tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

When the RTL changes, the dependency order of `--run` is platform contracts
(`platform/cheshire_v0/verify_platform.py`) → `p4/run_verification.py` →
`p4/platform_integration/run_verification.py` → `p4/soc_boot/run_verification.py`.
Refresh the earlier P0/P1/P2/P3 gates if their inputs change; proof/equivalence
and Vivado are separate gates. `--check` does not build or rerun the corpus.

Current full-SoC build gate: **$fpga_build_status**. $fpga_next_action.
The RTL/firmware regression keeps its recorded execution timestamps; new FPGA builds
have their own records and hashes. Exporting a bitstream does not replace physical recovery,
CDC/reset review or board validation.
