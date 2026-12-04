# NPU SoC V0 Status — P0 through P4

Audit updated at **2026-11-15T08:32:37.356806+00:00** (UTC; Bangkok = UTC+7).
Data source: [PROJECT_STATUS_AUDIT.json](PROJECT_STATUS_AUDIT.json).

**RV64 firmware has executed in CVA6/Cheshire RTL simulation, controlling the NPU and running MLP/CNN inference.
The NPU wrapper meets 100 MHz timing. No bitstream has been generated and no tests have run on a physical FPGA board at this milestone.**
Full-SoC VCU118 build gate: **PASS_ROUTED_TIMING_DRC**; scope and supporting evidence appear in Section 9.

Reading guide:

- **Track progress:** Sections 1–10 of this report.
- **Write the project report:** [design progression, bug fixes, and references](reports/PROJECT_ENGINEERING_REPORT.md).
- **Understand architecture/flow:** [packing, PE timing, DMA, CSR/IRQ, and recovery](reports/architecture/ARCHITECTURE_AND_FLOW.md).
- **Locate logs/records:** [reports index](reports/README.md).

Integers in tables use comma thousands separators; code/JSON literals remain unchanged.
Every PASS status is bounded to the verification scope stated in its section and does not substitute for physical board sign-off.

## 1. Objectives and V0 Contract

CVA6 controls the NPU over MMIO CSRs while the NPU DMAs operands/results and executes GEMM; the CPU performs packing,
im2col, bias addition, requantization, ReLU, pooling, and argmax.

| Component | Contract |
| --- | --- |
| Core arithmetic | Signed INT8 × INT8 → raw signed INT32; zero-point = 0 |
| Compute | 8×8 output-stationary systolic array; K_TILE = 64; valid-K; accumulators held across K chunks |
| Limits | M≤1,024, N≤256, K≤4,096; action cap≤65,536 |
| Buffers | A 512 B, B 512 B, C 256 B; 64 INT32 accumulators |
| Interfaces | ABI 1.0 / 25 CSRs; 64-bit DMA, 8 B aligned, INCR, ≤16 beats, no 4 KiB crossing; independent AW/W |

`T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
Shape 128×256×2,688 hits exactly 65,536 actions, whereas K=2,689 yields 67,072 and is rejected.
Maximum individual bounds 1,024×256×4,096 yield 794,624 actions and are therefore invalid.
Baselines: [P0 V0](p0/requirements/NPU_SoC_P0_V0_BASELINE.md),
[Consolidated NPU MAS](p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md).

## 2. Progress by Stage

| Stage | Completed Deliverables | Verification Level |
| --- | --- | --- |
| P0 | Raw-only V0 reference/config, retiring legacy fused/K≤2,048 | 20 tests/mode, rerun on WSL |
| P1-01 | SoC architecture, HAS, diagrams, manifest | Documentation/hashes; not a SoC build |
| P1-02 | R1 systolic math/reference | 19 tests/mode |
| P1-03 | Packing, planner, addressed DDR model | 29 tests + 32-shape crosscheck/mode |
| P1-04 | CSR/controller/DDR model | 28 unit + 11 integration tests/mode |
| P1-05 | Assumption-bounded cycle/traffic budget | 15 tests/mode |
| P2-01/02/03 | ABI, compute timing, and beat-level DMA | 28/38/63 tests/mode |
| P2-04 | Live FSM/reset/isolation model | 51 discovery = 42 unit + 9 INT; 5 crosschecks/mode |
| P2-05 | MAS, traceability, and platform decisions | 200 test runs/mode; 9 active manifests |
| P3-01 | Independent golden model and vectors | 38 tests; 20 vectors; 23 live = 20 + 3 stalled; 21 requests/mode |
| P3-02 | Synthetic MLP/CNN, C11 CPU path | 43 tests; 5 networks / 10 GEMMs / 56 tensors per mode |
| P3-03 | SystemC/TLM LT VP | 24 directed tests in Release and Debug+UBSan; normal/`-O` |
| P3-04 | Trained MNIST and cross-backend parity | 100 images/model; every intermediate tensor/logit matches, normal/`-O` |
| P4 | RTL, HAL, PLIC, SRAM macros, CVA6/Cheshire boot | RTL/HAL/CPU simulation PASS; 100 MHz wrapper route PASS |

Suites overlap in coverage; do not sum rows into an independent test or requirement total.
P1-02/03/04 were rerun natively on WSL with structured metadata rather than relying solely on legacy text logs.

## 3. Evidence and Integrity

Audit status: `SOC_CPU_RTL_PASS_VCU118_BUILD_INCOMPLETE`.

| Check | Current Result |
| --- | --- |
| Active manifests P1-01…05, P2-01…04 | **9/9 hash-matched**, including P1-02 logs |
| Freshness chain | **20/20 commands PASS**: 10 verifiers × normal/`-O` |
| Hash mismatches / skips | **0 / 0** |
| CSR validation equivalence | Directed, random, exhaustive, and decomposed formal proofs PASS |
| Pre-/post-CSR-narrowing cycle parity | All 223 CPU executions/mode match on every observable and cycle |
| Physical sign-off | **OPEN** |

The [structured P0/P1 audit](reports/technical_cleanup_20261018/p0_p1_regression.json)
and Section 4 records store exact invocations, optimization flags, UTC timestamps, pass/skip counts, and SHA-256 digests.
Hashes verify local file integrity and freshness rather than cryptographic signatures or physical hardware execution.
`--run` executes verification; `--check` verifies freshness read-only and is never counted as a new test run.

## 4. Execution Records and Timestamps

| Record | started_utc | finished_utc | Evidence |
| --- | --- | --- | --- |
| P205 | 2026-11-15T08:16:38.674173+00:00 | 2026-11-15T08:16:51.722025+00:00 | [record](p2/05_soc_integration_verification/reports/regression.json) |
| P301 | 2026-11-15T08:16:34.182597+00:00 | 2026-11-15T08:17:27.211102+00:00 | [record](p3/01_golden_model_vectors/reports/verification.json) |
| P302 | 2026-11-15T08:16:33.291777+00:00 | 2026-11-15T08:20:17.257341+00:00 | [record](p3/02_quantized_mlp_cnn/reports/verification.json) |
| P303 | 2026-11-15T08:20:51.618000+00:00 | 2026-11-15T08:22:37.927372+00:00 | [record](p3/03_systemc_tlm_vp/reports/verification.json) |
| trained | 2026-10-18T11:12:24.834326+00:00 | 2026-10-18T11:17:56.234402+00:00 | [record](p3/04_trained_workloads/reports/verification.json) |
| RTL | 2026-10-21T13:12:01.337753+00:00 | 2026-10-21T13:13:01.787879+00:00 | [record](p4/reports/verification.json) |
| platform | 2026-10-18T15:59:18.779917+00:00 | 2026-10-18T15:59:19.316551+00:00 | [record](platform/cheshire_v0/reports/verification.json) |
| HAL_RTL | 2026-10-21T13:13:57.598998+00:00 | 2026-10-21T13:17:52.101161+00:00 | [record](p4/platform_integration/reports/verification.json) |
| CPU_RTL | 2026-10-21T13:24:53.705610+00:00 | 2026-10-21T14:45:39.759735+00:00 | [record](reports/soc_boot_20261018/verification.json) |
| VCU118_WRAPPER | 2026-11-15T08:23:45.736247+00:00 | 2026-11-15T08:32:36.867143+00:00 | [record](reports/csr_width_20261021/verification.json) |
| VCU118_SOC_BUILD | 2026-11-02T05:09:03.920043+00:00 | 2026-11-02T05:14:38.333231+00:00 | [record](fpga/vcu118/reports/verification.json) |

Timestamps are preserved directly from each runner. Because P3-02 refreshes P3-01 and P2-05, execution intervals
may nest; do not subtract two `finished_utc` values to estimate runtime.
`platform` covers host/cross-compilation checks, while actual RV64 CPU execution is recorded under `CPU_RTL`.
`VCU118_WRAPPER` is the consolidated publication gate; actual Vivado execution timestamps reside in
[execution.json](reports/csr_width_20261021/vivado/execution.json).

## 5. Reference Networks and Inference Results

| Network | Topology | Subset Accuracy | Tensors / Mode |
| --- | --- | ---: | ---: |
| MLP | 784→100→10 | 99/100 = 99% | 1,000 |
| CNN | 28×28×1 NHWC → 3×3 valid Conv, 8 ch → ReLU → 2×2 Pool → FC 10 | 97/100 = 97% | 1,300 |

Models were trained on 60,000 MNIST training examples (8 MLP epochs, 6 CNN epochs) and calibrated on
512 training images, then evaluated on a preselected held-out subset of 100 test images/model (10 per class).
Weights and scales are pinned in [artifacts and provenance](p3/04_trained_workloads/README.md).

Golden, live GEMM+C11, SystemC+C11, HAL-driven RTL, and CVA6 firmware backends all establish bit-exact
tensor and logit parity in their respective suites. Each inference backend executes 200 networks / 400 GEMMs / 2,300 tensors per mode
(do not sum across backends as distinct images). Quantization is per-tensor with INT32 bias prior to half-away requantization,
CPU ReLU/pooling, and INT32 final logits. Accuracy applies strictly to the 100-image subset, not all 10,000 test images or physical FPGA hardware.

## 6. Platform and Firmware

| Component | Selected Configuration |
| --- | --- |
| NPU CSR / supervisor | `0x03010000` / `0x03011000` |
| Uncached DMA window | `[0x80400000,0x80800000)`; 4 MiB; HAL validates full span and non-overlap |
| Platform AXI | 48-bit addr / 64-bit data / 2-bit master ID, fixed ID = 0; common 100 MHz clock |
| IRQ / timer | PLIC `0x04000000`, source 58, hart 0 M-mode context 0; CLINT `0x02040000` |
| SRAM | A/B/C mapped to 3 RAMB36E2 macros; 1-enabled-edge synchronous read, byte masks, CE hold |

Uncached carve-out and 64-source PLIC overlays are **APPLIED** to both the pinned Cheshire checkout
and the native build tree. CVA6 executes real MMIO, `fence iorw,iorw`, `wfi`, MEIP,
PLIC source 58 claim/complete, W1C, `mtvec` ISR handling, and `mret` in RTL simulation.

Simulation boots directly at `0x80000000`, bypassing optional LLC/boot ROM and disabling unused peripherals
rather than running a production ROM/BSP. DMA buffers must have no cached alias since `FENCE` enforces ordering only.
The exact-cap test fixture requires 11,010,048 B per A/B buffer and is therefore rejected by the HAL on the 4 MiB carve-out
even after relocation—a platform memory-window limit rather than an action-count bug.
Details: [PLAT-01…08](p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md),
[HAL](platform/cheshire_v0/npu_hal.h), [CPU boot suite](p4/soc_boot/README.md).

## 7. RTL, Validation, and Timing

| Suite | Scope per Mode | Result |
| --- | --- | --- |
| Generic RTL | 9 groups, 70 executions; 20 vectors, 21 requests; 12 SVA groups, 4 cover hits | PASS |
| HAL-driven RTL | 20 vectors, 7 rejects, 2 recoveries, 200 trained networks / 400 GEMMs | PASS |
| CVA6/Cheshire CPU | 223 boots: 20 vectors + 1 boot checking 7 rejects + 2 recoveries + 200 networks | PASS |
| Baseline CSR lockstep | 264,881 jobs; 4,443,455 clocks | PASS |
| Follow-up CSR validation | 561 boundary cases + 40,000 random jobs across 4 seeds; 527,293 clocks | PASS |

Both normal and `-O` modes execute with zero skips. Follow-up SVA compares old and new `validation_error` on every edge,
while baseline lockstep exhaustively sweeps all 262,144 tile/chunk triples plus 1,000,000 random bus cycles.
Decomposed formal proofs cover quotients, address/overflow/overlap/priority, and invalid dimensions
(timed-out 120 s monolithic SAT attempts are never counted as PASS), preserving ABI, START/snapshot timing, and cycle latency.

**Vivado 2025.1, `xcvu9p-flga2104-2L-e`, 10.000 ns / 100 MHz, OOC wrapper:**

| Post-route metric | Before CSR narrowing | Current |
| --- | ---: | ---: |
| Setup WNS | -0.207 ns | **+0.885 ns** |
| Setup TNS | -40.448 ns | **0.000 ns** |
| Setup failing endpoints | 334 | **0** |
| Hold WHS | +0.043 ns | **+0.027 ns** |
| LUT | 11,216 | **10,680** |
| FF | 6,055 | **6,038** |
| DSP48E2 | 23 | **7** |
| RAMB36E2 | 3 | **3** |

TNS is 0.000 ns with 0 DRC errors under identical 1 ns boundary budgets and external-reset false paths
(`HD.CLK_SRC` / external clock-tree placement awaits full-SoC integration).
Standalone Yosys mapping reports 12,698 LUT, 6,462 FF, 74 DSP48E2,
and 3 RAMB36E2 with 0 check errors; do not mix Yosys synthesis estimates with routed Vivado utilization.

| Verification firmware | Min cycles | Median cycles | Max cycles | Median bus MB/s |
| --- | ---: | ---: | ---: | ---: |
| vectors | 16,228 | 17,734 | 69,996 | 46.989 |
| mlp | 507,201 | 507,372 | 507,532 | 72.059 |
| cnn | 2,767,120 | 2,768,537 | 2,770,132 | 22.067 |

Cycles include CPU/ISR/packing/post-processing and golden tensor checks; bus MB/s scales beat counts by a
nominal 100 MHz simulation clock and does not represent production inference latency, silicon DDR bandwidth,
speedup, or the internal P1/P2 compute ledger.

Details: [timing](reports/csr_width_20261021/TIMING_REPORT.md),
[validation](reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md),
[RTL record](p4/reports/verification.json),
[HAL record](p4/platform_integration/reports/verification.json).

## 8. Resolved Issues and Active Reports

| Issue | Resolution / Reference |
| --- | --- |
| Legacy P0 fused / K≤2,048 baseline | Synchronized to raw INT32 and K≤4,096 |
| Missing manifests and unannotated P1 logs | 9/9 active manifests; structured WSL records |
| Windows Application Control blocking C binaries/DLLs | Native WSL execution; active verification chain PASS |
| Stock 58-source PLIC omitting source 58 | 64-source overlay applied; source 58 claim/complete verified |
| CSR validation setup timing failure | Narrowed internal bit widths to exact bounds keeping 64-bit addresses/65-bit carry; equivalence and OOC wrapper timing PASS (full-SoC timing in Section 9) |
| Hung target / stale responses | Target reset + epoch/retirement guard verified in RTL simulation (physical scope in Section 9) |
| Benchmark attributing D-cache flush overhead to NPU phase | Added `fence iorw,iorw` at every measurement boundary and cleared perf words at boot; rerun on 15 November 2026 ([benchmark](reports/benchmark_20261111/README.md)) |
| R2 ping-pong controller switching read bank during active compute and deadlocking on DMA abort/error under overlap | Fixed RTL, added R1 lockstep testbench plus bank/drain assertions ([IP package](ip_package/npu_v1.0/INTEGRATION_GUIDE.md)) |
| HAS v0.1 spec figures/descriptions drifting from RTL and records | Rewritten as [HAS v0.2](doc/spec.md) aligned to RTL, ABI 1.0, and current records |

Only current reports are maintained; obsolete report copies, `before` directories, snapshots,
and superseded trial logs were removed while retaining active PASS execution logs and fixed equivalence
reference inputs (legacy package snapshot paths now hold lightweight redirects only).

Root causes, fixes, and regression mappings:
[engineering report](reports/PROJECT_ENGINEERING_REPORT.md).

## 9. Open Items and Closure Criteria

**Standalone ASIC NPU:** PASS_EDUCATIONAL_BASELINE; route, extracted typical-corner STA, GDS, and FreePDK45 full-chip DRC were reverified. Because this educational baseline uses standard-cell memory, commercial foundry/PDK views, LVS, DFT, multi-RC/multi-mode STA, IR/EM, and workload power remain separate gates; see [ASIC status](asic/reports/STATUS.md) and [30 October completion dossier](reports/project_completion_20261030/STATUS.md). Mapping equivalence: **PASS_EQY_PDR** (see assumptions in [proof record](asic/reports/eqy_equivalence.json); does not cover power-on/reset synchronization or physical ECOs). Three-PVT TT/SS/FF libraries: **TIMING_OPEN_THREE_PVT_SAME_RC** ([record](asic/reports/pvt.json)), sharing a single route-extracted SPEF rather than multi-RC, multi-mode, or foundry sign-off.

The dedicated CUT=1 CPU suite PASSED on **`closure_queue_locality_explore_20261101`** (223 boots, 200 networks, and 2,300 tensor comparisons per mode in normal/`-O`), bound strictly to that candidate's checkpoint using the baseline corpus (does not transfer to other candidates or close physical board sign-off; see [record](fpga/vcu118/reports/queue_cut_soc/verification.json)).

The [full-SoC VCU118 build](fpga/vcu118/README.md) integrates Cheshire + NPU, DDR4 MIG, AXI/CDC bridges, a 100 MHz SoC clock, and calibration-gated reset.
Current build gate: **PASS_ROUTED_TIMING_DRC**; see
[execution summary](fpga/vcu118/reports/EXECUTION_SUMMARY.md).
Normal and `-O` FPGA freshness checks are recorded in the audit alongside the 20 legacy checks; synthesis alone never substitutes for routed timing or board boot.

Full-SoC routed timing from [acceptance `closure_queue_locality_verified_20261102`](fpga/vcu118/reports/closure_queue_locality_verified_20261102_acceptance.json),
reported separately from the Section 7 OOC wrapper figures:

| Setup WNS | Hold WHS | DRC errors |
| --- | --- | --- |
| +0.004 ns | +0.010 ns | 0 |

Timing closure requires non-negative setup and hold slack with zero DRC errors; CDC/reset warnings
and physical hardware validation still require dedicated review.

Candidate `closure_queue_locality_verified_20261102` completed routing at WNS +0.004 ns, TNS +0.000 ns, 0 failing setup endpoints, and 243,271/243,271 routed nets, with all 14 bus-skew constraints passing (`True`); consult this candidate's own report set for critical paths, DRC, and CDC details.



Timing coverage on `closure_queue_locality_verified_20261102`: `no_clock = 0`, `unconstrained_internal_endpoints = 0`, `no_input_delay = 1`, `no_output_delay = 1`, `partial_input_delay = 1`. Critical/Unknown JTAG and MIG crossings plus physical reset release still require separate sign-off review.

Reducing `FDCPE` macros to single-async-pin flip-flops when the opposite pin is tied inactive
is backed by [primitive equivalence proof](fpga/vcu118/reports/reset_macro_equivalence/verification.json)
(32 INIT/polarity variants, 256 directed transitions, 20,000 random transitions, and Yosys temporal induction on AMD models, properly rejecting negative controls)
and applied via ECO on dedicated checkpoints (`closure_baseline_locality_r1_20261101`: 64 macros, `closure_reset_preserve`: 64 macros) with direct audits of INIT/polarity, tied pins, and net connectivity—without closing board-level CDC/reset or DDR recovery.

Because the FPGA attachment lacks internal MIG retirement/reset confirmation signals, physical
isolation ACK remains tied to 0 so `FAULT_HOLD` never self-recovers; the board wrapper wires all
64 PLIC sources, keeping NPU on source 58 and tying unused sources 59–63 to 0.

| Gate | Established | Required to Close |
| --- | --- | --- |
| Full-SoC FPGA build | PASS_ROUTED_TIMING_DRC | Timing and DRC met; review coverage/CDC/reset, export bitstream, and boot on hardware |
| Physical isolation | 4-slot/3-stage DDR model; reset/epoch guard; simulated recovery PASS | Integrate commit/reset/response guards into the physical board DDR controller |
| Hardware boot | RV64 + ISR executing in RTL simulation | Production ROM/BSP, DDR initialization, bitstream, and VCU118 bring-up |
| Coverage/formal | Local SVA, bounded 40-clock gasket proof, and control induction | Upstream SVA macros currently under ASSERTS_OFF; no unbounded whole-fabric/liveness proof |
| Performance | [CPU vs. NPU benchmark](reports/benchmark_20261111/README.md) in RTL simulation: NPU phase 0.92–62.6× vs. scalar CPU loop; end-to-end network 1.00–3.38×; up to 9.3% PE array utilization | Measure on hardware; compare against optimized CPU kernels; add hardware START→DONE cycle counter; integrate R2 ping-pong |
| Model evaluation | 100 images/model, every intermediate tensor/logit matched | Evaluate full 10,000-image test set if claiming full-dataset accuracy |

Timeouts never synthesize isolation ACK; hardware ACK requires queue/gasket/reset qualification under
REQUEST → ACK → RECOVER → RECOVER_ACK → RELEASE. Beats committed prior to a fault are not rolled back and faulted inferences are invalid.
Fixed ID = 0 cannot detect forged current-epoch responses injected downstream of the trusted guard. Physical FPGA/board sign-off remains open.

## 10. Document Usage and Reproducibility

Use the [engineering report](reports/PROJECT_ENGINEERING_REPORT.md) for design decisions, development history, and debugging narratives,
and cite measured figures from concrete JSON records and reports via the [reports index](reports/README.md).

Read-only verification in WSL from the repository root:

```bash
python tools/csr_width/verify.py --check
python tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

After any RTL edit, rerun `--run` in dependency order: platform contracts
(`platform/cheshire_v0/verify_platform.py`) → `p4/run_verification.py` →
`p4/platform_integration/run_verification.py` → `p4/soc_boot/run_verification.py`,
refreshing upstream P0/P1/P2/P3 gates if their inputs changed, plus standalone formal/equivalence and Vivado gates.
`--check` never rebuilds or reruns test corpora.

Current full-SoC build gate: **PASS_ROUTED_TIMING_DRC** (timing and DRC met; coverage/CDC/reset review, bitstream export, and board bring-up remain).
RTL/firmware regressions retain their recorded execution timestamps while new FPGA builds carry independent records and hashes;
exporting a bitstream does not substitute for physical DDR recovery, CDC/reset sign-off, or board validation.
