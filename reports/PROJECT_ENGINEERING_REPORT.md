# NPU SoC V0 Engineering Report — Project Reference Document

<!-- CURRENT_20261118 -->
**Current as of 22 November 2026:** [R2 + ZedBoard results and records](../PROJECT_STATUS_REPORT.md).
- **Post-review fixes (22 November):** IP package `npu_zynq:1.1` repackaged with RTL v2 and validated at +0.533/+0.035 ns, DRC 0; `validate_ip.tcl` no longer exits with code 0 when timing or DRC fails. The ZedBoard driver includes a 2 s timeout in IRQ mode (Global Timer wakes WFI) and passed simulation regression. P2-05, P3-01…P3-04, and ZedBoard regressions rerun on WSL all PASS. Isolation on ZedBoard confirms only the idle HP0 boundary, not DDR retirement (ADR-003).
- **VCU118 (`xcvu9p`, 100 MHz):** R2 full-SoC FPGA WNS +0.066 ns, hold +0.011 ns, DRC/blackbox 0; candidate-matched CPU gate PASS. OOC wrapper +1.209/+0.028 ns setup/hold (VCU118 bitstream not yet generated).
- **ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL, 100 MHz):** Starting from the initial feasibility baseline on unpipelined RTL (`−12.075 ns` @ 100 MHz, reaching only 33.3 MHz), the optimized [`fpga/zedboard`](../fpga/zedboard/README.md) branch (3-stage CSR pipeline preserving isolation, removal of 7 address-multiply DSPs in the controller, per-PE-row control register replication, BRAM/MAC pipelining, LUTRAM gasket, registered AXI4-Lite bridge, and `+0x2000` cycle counters) achieved **100.0 MHz** on both the OOC wrapper (WNS `+0.561 ns`, hold `+0.086 ns`) and the **full PS + PL SoC** (v2 build on 20 November: WNS **`+0.533 ns`**, hold **`+0.035 ns`**, DRC 0; 12,744 LUT = 23.95%, 10,650 FF = 10.01%, 3 RAMB36E1, 3 DSP48E1; v1 build on 18 November: +0.269 ns, 12,448 LUT), produced complete `.bit`, `.xsa`, and ARM Cortex-A9 `.elf` firmware artifacts, and executed on physical hardware on 20 November: selftest 185/185, 10,000 MNIST images bit-exact (MLP 97.45%, CNN 97.59%).
- **Nangate45 R2 ASIC:** 128,800 cells; extracted TT +5.412118462/+0.001536882 ns; DRC 0; EQY/PDR 648/648 partitions PASS; slow setup −5.909521040 ns, fast hold −0.038408888 ns OPEN.
The R1 and October developments and figures below serve as design history.

**Addendum on 30 October 2026:** [post-review completion dossier](project_completion_20261030/STATUS.md)
records subsequent runs, freshness/audit fixes, antenna-repair routing, and continuing
FPGA gates. The educational ASIC baseline reran full-chip DRC with 0 markers
and met extracted typical-corner STA. The design history sections below preserve the
initial technical milestones; do not substitute them for the current ASIC/FPGA records.

Synthesis scope: results up to **21 October 2026**, from P0 through RTL/firmware simulation
and P4 wrapper implementation. For current audit status and timestamps, see
[PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) and
[PROJECT_STATUS_AUDIT.json](../PROJECT_STATUS_AUDIT.json).

This document records the engineering progression, design decisions, issues encountered, and evidence for writing
the project report. The stages below represent dependency-ordered development phases,
not a timesheet or an inferred start/end schedule.

## 1. Objectives, Scope, and Key Results

The objective is to build an INT8 GEMM NPU controlled via MMIO by CVA6 inside Cheshire,
with autonomous DMA data movement and CPU post-processing to run MLP and CNN workloads. The core arithmetic
scope is signed INT8 × INT8 → raw signed INT32; bias, ReLU, and requantization reside outside
the core. This partitioning preserves a single shared GEMM contract across the golden model, VP, and RTL.

Deliverables built include the V0/HAS/MAS specifications, Python reference and integration models,
an independent golden model, test vectors, quantized C11 operators, trained artifacts, a SystemC/TLM
LT VP, NPU RTL, platform wrapper/isolation logic, HAL, RV64 firmware, and verification runners.
Cheshire/CVA6/PLIC IPs and UNISIM models are consumed from pinned upstream sources and are not claimed as
custom-designed blocks of this project. Revisions and source pins are listed in Section 8.

RTL simulation demonstrates that firmware running on CVA6/Cheshire submits jobs,
waits for interrupts, reads C, performs CPU post-processing, and runs two trained networks matching the golden model. The NPU wrapper
routes at 100 MHz in the OOC flow. Full-SoC FPGA and board acceptance remain open in this baseline scope.

## 2. Architecture and Dataflow

This section provides the architectural narrative for the report. Complete packing formulas,
edge-level timing, and worked examples appear in [Architecture and Operating Flow](architecture/ARCHITECTURE_AND_FLOW.md),
accompanied by four Mermaid diagrams with standalone sources in `reports/architecture/diagrams/`.

### 2.1. CPU, Interconnect, and NPU Boundaries

The diagram below illustrates the boundaries in the verified SoC simulation configuration:

```mermaid
flowchart LR
    CPU["CVA6: RV64 firmware + HAL"] -->|"MMIO"| FAB["Cheshire interconnect"]
    FAB --> CSR["CSR ABI 1.0 + controller"]
    CSR --> COMP["A/B SRAM → feeder/skew → 8×8 array → collector/C SRAM"]
    CSR --> DMA["AXI DMA"]
    COMP <--> DMA
    DMA <--> ISO["Isolation gasket + supervisor"]
    ISO <--> FAB
    FAB <--> DDR["Queued DDR target + retirement/reset guard"]
    CSR -->|"IRQ"| PLIC["PLIC source 58"]
    PLIC -->|"MEIP"| CPU
    CPU -->|"REQUEST / RECOVER / RELEASE"| ISO
```

Each output tile executes READ_A → READ_B → COMPUTE for every K chunk, followed after the final chunk
by COLLECT → WRITE_C. R2 overlaps COMPUTE q with READ_A/READ_B q+1 into the alternate bank,
switching read banks only after compute done. Accumulators clear only at the start of an output tile and persist across
chunks. A stage creates work only upon handshake; payload and ownership hold across
stalls. DONE waits until the final C write completes without error.

| Block | Responsibility | Primary source |
| --- | --- | --- |
| CSR/controller | Validation, snapshot, START/BUSY, W1C/IRQ, sequencer/reset | [CSR](../p4/rtl/npu_csr.sv), [controller](../p4/rtl/npu_controller.sv) |
| Compute | INT8→INT32 MAC, skew, enabled-edge timing, accumulators | [Compute](../p4/rtl/npu_compute.sv), [array](../p4/rtl/npu_array.sv), [PE](../p4/rtl/npu_pe.sv) |
| Buffer/collector | R2 A/B each 2 banks × 512 B SRAM, C 256 B; byte masks, 32 packed writes | [Scratchpad](../p4/rtl/npu_scratchpad.sv), [SRAM macro](../p4/rtl/npu_sram_macro.sv), [collector](../p4/rtl/npu_collector.sv) |
| DMA/boundary | Beat-level AXI, burst/page splitting, independent AW/W, response/ownership | [DMA](../p4/rtl/npu_axi_dma.sv), [gasket](../p4/rtl/npu_axi_isolation.sv) |
| Recovery | Qualified isolation ACK, commit fence, target reset/generation | [Platform wrapper](../p4/rtl/npu_platform_wrapper.sv), [queued target](../p4/soc_boot/npu_ddr_queued_target.sv), [reset supervisor](../p4/soc_boot/npu_target_reset_supervisor.sv) |
| Firmware | MMIO/fence, packing, ISR/PLIC, C11 operators, and tensor comparison | [HAL](../platform/cheshire_v0/npu_hal.c), [main](../platform/cheshire_v0/firmware/main.c), [crt0](../platform/cheshire_v0/firmware/crt0.S) |

The CPU does not orchestrate individual MACs. It prepares packed DDR images and submits
a single job via CSRs. The NPU controller steps autonomously through tiles, chunks, and stages; only terminal
DONE/ERROR events notify software. MMIO is the control plane; AXI DMA is the data plane;
PLIC is the interrupt plane. The CPU never accesses internal A/B/C SRAMs directly through CSRs.

### 2.2. From Logical Matrices to Packed Tiles and Chunks

For C=A×B, the output is partitioned into 8×8 tiles, and K is partitioned into chunks of at most 64. Tile order
is outer M-tile, inner N-tile, with chunks ascending. Each 64-bit A word packs eight rows
at the same k, and each B word packs eight columns at the same k. Controller-generated addresses are:

```text
T = ceil(M/8)*ceil(N/8); Q = ceil(K/64)
A_stage = A_BASE + (tile*Q + chunk)*512
B_stage = B_BASE + (tile*Q + chunk)*512
C_stage = C_BASE + tile*256
```

DMA always loads a full 512 B for A and B even when the final chunk is shorter; compute reads only valid K words. M/N tails
mask out-of-bounds lanes. The collector writes the full 256 B packed C tile, while CPU unpacking
extracts only M×N INT32 elements. This layout repeats A across N tiles and repeats B across M tiles;
V0 does not implement cross-tile operand reuse or inter-tile double buffering.

For example, 17×19×65 yields T=9, Q=2. Each tile executes eight stages, totaling 72:
`RA0 → RB0 → COMP0 → RA1 → RB1 → COMP1 → COLLECT → WRITE_C`.
A and B each occupy 9,216 B; C occupies 2,304 B. Stage/action counts are distinct from AXI burst counts and MAC counts.

### 2.3. Inside the Systolic Array

A flows right and B flows down across registered PEs. A row i is skewed by i enabled
edges and B column j is skewed by j enabled edges so tokens sharing the same k meet at PE(i,j) at
relative time `k+i+j`. Each PE holds its accumulator in place, adding the sign-extended INT8
product into INT32: an output-stationary dataflow.

Independent A and B SRAMs each supply eight INT8 values per enabled edge rather than sharing a single
read port. Following COMPUTE acceptance, execution comprises one synchronous-read PRIME edge, valid K edges, and
14 full-mesh drain edges. M/N tails do not shorten the drain. Holding CE low simultaneously freezes
RAM responses, feeder/skew registers, forwarding/valid bits, counters, and accumulators.

The RTL clears accumulators on the first COMPUTE of each tile. The clear flag on the tile's first READ_A
is a descriptor/ownership contract, not a separate MAC-clear command.
Subsequent chunks flush forwarding-valid bits while preserving partial sums. Once the final chunk completes,
the collector writes 32 C words before DMA reads C for WRITE_C. Inter-stage scheduling in V0/R1 is
serialized; concurrent pipelining resides within compute and stage handshakes (with R2 overlapping chunk prefetch).

### 2.4. Command/Completion and Job Sequence

1. The HAL validates buffers/ranges and writes base addresses and M/N/K while IDLE, then executes a fence and writes START.
2. Successful CSR validation/snapshot generates a START pulse; the controller issues READ_A.
3. For each chunk, successful LOAD_A and LOAD_B completions are required before COMPUTE launches.
   SRAM may have received beat-level prefixes; prefixes from failed LOAD stages are never consumed.
4. COMPUTE done on the final chunk enables COLLECT. COLLECT done proves only that
   C SRAM has been written, not that DDR C has been updated.
5. WRITE_C must complete all bursts including a valid final B response; only the final tile raises job_done.
6. CSR latches sticky pending bits and PLIC source 58 asserts MEIP. The ISR claims source 58 → reads error/status,
   executes fence/W1C on the NPU → completes PLIC → executes mret. The CPU unpacks and post-processes results for the next layer.

The controller uses OFFER/OWNED states to distinguish an offered stage awaiting acceptance from one owned
by an execution engine. Payloads hold across stalls; indices advance only on matching,
successful/quiesced, non-aborted completions. Writing START while BUSY does not launch a second job.

### 2.5. DMA, Reset, and Data Safety

DMA transfers 8 B beats with `burst = min(remaining_bytes/8, 16, beats_to_4KiB_boundary)`.
AW and W operate independently, holding WDATA/WLAST steady under stall. The isolation gasket buffers a full write burst before
exposing it to the fabric and withholds normal B responses until endpoint commit-idle. The simulated DDR target
issues B after array retirement. Equivalent guarantees must be wired on physical board targets.

Properly framed error RRESP/BRESP responses drain already-issued transfers before reporting ERROR. Protocol
faults such as malformed RLAST invalidate quiescence assumptions, holding FAULT_HOLD and buffer ownership. Soft
reset never arbitrarily retracts VALID or clears ownership; software timeouts never release buffers on their own.
Recovery must follow REQUEST → qualified ACK → RECOVER → RECOVER_ACK → RELEASE,
backed by endpoint retirement/reset/generation guards. Committed beats are not rolled back;
a faulted inference output is invalid. Full sequences and completion layers are detailed in the flow document.

## 3. Key Design Decisions

| Decision | V0 Selection and Rationale |
| --- | --- |
| 8×8 output-stationary array | Holds 64 INT32 accumulators; accumulates across K chunks; handles M/N tails via packing and valid masks |
| K_TILE = 64, valid-K | A/B buffers are 512 B per bank; the final chunk processes only valid K elements rather than padding compute to 64 |
| Raw INT32 core | CPU handles bias, requantization, activation, and pooling; ABI and core remain unchanged when adding workload topologies |
| Action cap | `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`; S≤65,536 enforced in addition to individual M/N/K bounds |
| Synchronous SRAM | One-enabled-edge read latency; holding CE low freezes responses/state; A/B/C map to 3 RAMB36E2 macros in the Xilinx flow |
| AXI DMA | 64-bit data, 8 B alignment, INCR, max 16 beats, no 4 KiB crossing; single outstanding burst; independent AW/W |
| MMIO | ABI 1.0 / 25 CSRs; full-word writes, pre-edge STATUS reads, set-dominant W1C, snapshot on START acceptance |
| Uncached DMA | Carve-out `[0x80400000,0x80800000)`; no cached alias; memory fences do not substitute for cache clean/invalidate |
| Reset/recovery | Soft reset preserves offer/owner; malformed responses hold FAULT_HOLD; timeouts do not synthesize isolation ACK |

Action-cap boundary example: 128×256×2,688 yields exactly 65,536 actions; increasing K to 2,689 increments
Q, producing 67,072 actions, which is rejected. The maximum individual dimension tuple 1,024×256×4,096 yields
794,624 actions. Consequently, satisfying individual M/N/K limits alone does not imply a valid job.

Integer quantization follows the [approved contract](../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md):
zero-point = 0; per-tensor scaling; network weights in `[-127,127]`; full-range INT8 activations;
INT32 bias addition prior to requantization; round half-away-from-zero; INT8 clamp followed by ReLU/pooling.
Final logits remain INT32, with argmax ties resolved toward the lowest index. `(M0,S)` parameters stored in artifacts
are the bit-exact authority and are never recomputed from floating point at inference time. Restricting network weights
to `[-127,127]` does not narrow the full signed INT8 range supported by the core and P3-01.

## 4. Development Progression and Stage Deliverables

| Stage | Work and Deliverables | Exit Criteria |
| --- | --- | --- |
| P0 | Freeze V0 scope, limits, numeric/CPU split, and requirement IDs | Shared baseline established across all models |
| P1 | HAS, systolic reference, packing/planner, CSR/IRQ, and performance budget | Numerical, packing, and control crosschecks backed by evidence |
| P2 | Freeze ABI, enabled-edge compute, beat-level DMA, FSM/reset; live integration | Live model engines traverse CSR → DMA → compute → C/IRQ end-to-end |
| P3-01 | Independent golden GEMM and vector/CSR fixtures | DUT is never used as its own oracle |
| P3-02 | Quantization, synthetic networks, independent C11 CPU path | Every intermediate tensor checked, not only final argmax |
| P3-03 | SystemC/TLM LT VP in Release and Debug+UBSan | Shared ABI/vectors and bit-exact parity with golden |
| P3-04 | MNIST training, calibration, and held-out evaluation | Pinned artifacts; trained tensor/logit parity across backends |
| P4 RTL | CSR/compute/DMA/controller, SVA, SRAM macros, wrapper/HAL | Actual RTL replay and synthesis checks |
| SoC simulation | Apply overlays; boot RV64 on CVA6/Cheshire; IRQ, fault/reset/DDR queues | Real CPU instructions/ISR and trained networks execute |
| Implementation | Route XCVU9P wrapper, resolve CSR critical path | 100 MHz timing PASS with zero ABI or cycle changes |

These milestones do not replace execution timestamp tables. Authoritative timestamps reside in
Section 4 of the status report and per-suite JSON records; suite refreshes may nest in time.

## 5. Issues Encountered, Root Causes, and Resolutions

| Issue | Root Cause / Impact | Resolution and Evidence |
| --- | --- | --- |
| Legacy P0 baseline drift from V0 | K≤2,048 and fused output conflicted with raw INT32 and K≤4,096 | Synchronized [P0 active reference](../p0/reference/README.md); structured P0/P1 regression |
| Incomplete manifests/logs | Insufficient fingerprints or metadata to prove results matched current sources | 9/9 active manifests; logs record optimization, UTC, skips, and SHA-256; [cleanup audit](technical_cleanup_20261018/p0_p1_regression.json) |
| AW/W deadlock | Waiting for AW handshake before asserting WVALID deadlocks slaves awaiting WVALID first | Independent AW/W control; tested AW-before-W, W-before-AW, and simultaneous arrival; [P2-03 fixes](../p2/03_axi_dma/REVIEW_FIXES_R1.md) |
| Trace checker accepted incomplete transactions | Missing BRESP/RLAST could pass unchecked | Enabled completion checking by default, plus address geometry and early-response checks; [P2-03 fixes](../p2/03_axi_dma/REVIEW_FIXES_R1.md) |
| Stale completions / reset ownership | Stale callbacks could collide with new handshakes/jobs; premature reset lost ownership | FSM token/epoch tracking, retaining offer/owner across reset; [live INT report](../p2/04_controller_fsm_reset/LIVE_INTEGRATION_REPORT.md) is milestone evidence, current protocol in platform |
| Windows WinError 4551 | Application Control blocked temporary C executables/DLLs, leaving host test chains BLOCKED | Executed natively under Linux in WSL; [current record](../p3/02_quantized_mlp_cnn/reports/verification.json) |
| Synthetic-only evaluation | Synthetic tensors test functionality without measuring trained-network accuracy | Added MNIST training/artifacts and 100 held-out images/model; [training record](../p3/04_trained_workloads/artifacts/training.json) |
| PLIC source 58 absent in stock config | Stock PLIC configured 58 sources, indexing only 0..57 | Applied overlay expanding PLIC to 64 sources/two contexts; source 58 claim/complete verified in RTL/CPU |
| Malformed RLAST / hung target | Clean drain cannot be inferred from beat counts or timeouts alone | Added FAULT_HOLD, qualified reset/retirement guard, and replay suppression; [CPU suite](../p4/soc_boot/README.md) |
| Vivado missing xcvu9p | Target project creation failed before UltraScale+ device support was installed | Installed UltraScale+ device support and routed on exact part; missing-device run retained only as history |
| CSR setup timing failure | 64-bit shape/action/span arithmetic created a critical path from validation to snapshot enable | Narrowed internal widths to exact bounds while keeping 64-bit addresses/carry; see Section 6 and [timing report](csr_width_20261021/TIMING_REPORT.md) |
| Monolithic SAT timeout | Combined multiplier and address validation miter timed out at 120 s | Decomposed proof into quotient, address/priority, invalid-dimension SAT, and exhaustive RTL arithmetic; timed-out SAT is never counted as PASS |

Read errors prevent committing corrupted prefixes to compute. Write errors may leave partial C data in memory;
committed beats are not rolled back, but the entire inference is marked invalid and DONE is never asserted.
These semantics must be stated explicitly when documenting error handling.

## 6. CSR Width Optimization and Behavioral Equivalence Evidence

Only internal validation widths were narrowed: ceil(M/8) to 8 bits, ceil(N/8) to 6 bits, tiles to 13 bits,
K chunks to 7 bits, and action product to 20 bits. The product width must accommodate all 794,624 candidate actions
before cap comparison and cannot be truncated to 17 bits merely because accepted jobs cap at 65,536.
A/B byte length uses 28 bits (up to 2^27 B); C byte length uses 21 bits (up to 2^20 B).
Dimensions are still checked across all 32 input bits to prevent high-bit aliasing. Addresses remain uint64,
using 65-bit addition for overflow carry and sharing inclusive end addresses across downstream checks.

Module ports/parameters, MMIO decode, and the START/snapshot `always_ff` block are untouched; state update logic
changes only the proven-equivalent action-count expression. Zero pipeline stages were added.

| Evidence Tier | Scope per Mode |
| --- | --- |
| Baseline directed | 2,225 dimension/cap/address/priority boundary cases |
| Exhaustive arithmetic | 262,144 tile/chunk combinations replayed on actual old/new RTL |
| Baseline random jobs | 512 jobs |
| Baseline arbitrary cycles | 1,000,000 random bus cycles |
| Baseline total | 264,881 jobs, 4,443,455 clocks; JSON `directed_jobs` aggregates directed, exhaustive, and random jobs |
| Follow-up | 561 boundary cases + 40,000 random jobs across four seeds; 527,293 clocks |
| Direct function check | SVA `gold.validation_error == narrow.validation_error` on every clock edge; public outputs compared pre- and post-edge |
| CPU parity | 223 executions/mode preserve every observable and cycle count; `firmware.bin` and ELF ALLOC sections/entry unchanged |

Every follow-up seed is required to hit validation outcomes 0, 1, 2, 3, 4, and 9, exercising both accepted and
rejected jobs. Decomposed formal proofs verify raw-dimension quotients, address/error
priority, and invalid dimensions; they do not claim unbounded whole-SoC sequential equivalence.
Whole-file ELF hashes may differ in non-loadable `.strtab` metadata, which does not alter the executed firmware image.
Sources, seeds, invocations, and SHA-256 digests: [validation report](csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md).

## 7. Experimental Methodology and Result Interpretation

Independent numerical and packing golden models serve as the oracle. C11 CPU operators are implemented separately to avoid
comparing a function against itself. Every backend feeds each layer's actual output into the next layer
and checks every intermediate tensor and logit, not just the final predicted class. Trained artifacts are frozen and never
retrained inside inference runners.

Trained MNIST setup: 60,000 training images, 8 MLP epochs, 6 CNN epochs, NumPy Adam;
calibration uses 512 training images. Evaluation uses a fixed held-out subset of 100 test images/model (10 per class),
excluded from training, calibration, and scale selection. MLP scores 99/100 and CNN scores 97/100. Each
backend executes 200 networks / 400 GEMMs / 2,300 intermediate tensors per mode.
This is a subset accuracy check; bit-exact parity and statistical accuracy are distinct criteria.

| Experimental Layer | Representative Evidence | Must Not Be Extrapolated As |
| --- | --- | --- |
| Python/C11 | Contracts, numerical/packing/control checks, unit/cross-stage tests | Hardware timing or physical IRQ behavior |
| SystemC/TLM LT | ABI/network parity in Release and Debug+UBSan | Cycle-accurate AXI or pin-level DDR timing |
| Generic RTL | 70 executions/mode, 12 SVA groups, 4 cover hits | Unbounded schedule proof or board validation |
| HAL-driven RTL | Wrapper/PLIC/SRAM, 20 vectors / 7 rejects / 2 recoveries / 200 networks | Real CPU instruction execution in this standalone suite |
| CVA6/Cheshire RTL | 223 boots/mode; fence/WFI/MRET/PLIC ISR and trained inference execute | Production ROM/BSP or physical FPGA boot |
| Vivado wrapper OOC | Routed setup/hold/utilization under stated constraints | Full-Cheshire SoC timing/utilization or board DDR closure |

After CSR width optimization, Vivado routed WNS improved from −0.207 to +0.885 ns; TNS from −40.448 to 0.000 ns;
setup failing endpoints from 334 to 0; hold WHS is +0.027 ns. LUTs dropped from 11,216 to 10,680;
FFs from 6,055 to 6,038; DSPs from 23 to 7; RAMB36E2 remained at 3. All runs use the same 10.000 ns / 100 MHz clock,
1 ns boundary budget, and external-reset false path. Constraints were never relaxed to hide
critical paths. Raw reports and checkpoints: [Vivado result](csr_width_20261021/TIMING_REPORT.md).

Separate Yosys synthesis estimates report 12,698 LUT, 6,462 FF, 74 DSP48E2, and 3 RAMB36E2;
because that is a distinct synthesis flow, do not mix those figures with routed Vivado utilization. Methodology warnings
regarding wide multipliers, asynchronous drivers, identical min/max IO delays, and `HD.CLK_SRC` remain documented
in the timing report for review during full-SoC top-level integration.

Simulated firmware cycle counts include boot/CPU/ISR overhead, pack/unpack, NPU execution, the bus/DDR model, and golden
tensor comparison. Simulated bus MB/s divides `beat_count × 8 B` by simulated time at a nominal 100 MHz.
Do not cite these numbers as silicon DDR bandwidth, production inference latency, or
end-to-end speedup. Claiming speedup requires a CPU-only baseline measured over the identical problem and scope.

## 8. Environment, Source Pins, and Reproducibility

| Component | Configuration / Traceable Source |
| --- | --- |
| Verification host | Native WSL2/Linux; Python 3.14.4; GCC/G++ C11/C++ host toolchain |
| RTL tools | Verilator 5.032, Yosys 0.52; versions recorded in [P4 record](../p4/reports/verification.json) |
| VP | CMake/SystemC/TLM; Release and Debug+UBSan in [P3-03 record](../p3/03_systemc_tlm_vp/reports/verification.json) |
| RV64 firmware | `riscv64-unknown-elf-gcc`, `rv64imac_zicsr_zifencei`, ABI `lp64`; [build script](../tools/soc_milestone/build_boot.py) |
| FPGA flow | Vivado 2025.1 on Windows, invoked via WSL interop; target `xcvu9p-flga2104-2L-e` |
| Cheshire | `292d2c091ffed3e194b0f437b5b3460813905e26` |
| CVA6 | `4c02b24fe7c04690f626776a92274da24f80d1da` |
| AXI | `78831b6feba265d5ee2683bbf42b4150f8a35c43` |

Upstream pins and source attributions are recorded in [platform profile](../platform/cheshire_v0/profile.json).
Dataset/training provenance, hashes, and attributions are in [P3-04](../p3/04_trained_workloads/README.md)
and [training.json](../p3/04_trained_workloads/artifacts/training.json).
Project reports must distinguish third-party IP, dataset, and tool sources from custom design and verification work.

To verify recorded figures read-only before writing, run in WSL from the repository root:

```bash
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

To rerun after an RTL change: refresh upstream input dependencies first, then run platform
contracts → `p4/run_verification.py --run` →
`p4/platform_integration/run_verification.py --run` →
`p4/soc_boot/run_verification.py --run`. Equivalence/formal proofs and Vivado run separately,
followed by the publisher checking freshness and audit bindings. Never rerun the entire corpus merely
to reword documentation. `--check` is not a new regression execution.

Every figure cited in tables must carry its backing record/log, mode, UTC timestamp, scope, and
hash. The `soc_boot_20261018` directory holds executions run on 21 October; milestone directory names
are not execution timestamps. Only current reports are maintained; execution logs and fixed
equivalence inputs are retained for reproducibility.

## 9. Limitations and Future Work

A standalone [full-SoC VCU118 FPGA build](../fpga/vcu118/README.md) was added separately so the
simulated CPU suite sources remain untouched. It reuses pinned Cheshire DDR4 MIG and AXI/CDC
wrappers, sets the SoC clock to 100 MHz, and holds CPU/NPU in
reset until clock lock and calibration synchronize. See the
[current record](../fpga/vcu118/reports/verification.json) and
[build summary](../fpga/vcu118/reports/EXECUTION_SUMMARY.md) to distinguish
synthesis, routed timing, and open items.

The 24 October optimization pass preserved RTL/ABI/latency: initial route achieved WNS -0.406 ns and
post-route -0.358 ns; `ExtraTimingOpt` placement degraded WNS to
-1.197 ns, whereas `AggressiveFanoutOpt` from the best checkpoint improved WNS to -0.333 ns
with 1,906 failing setup endpoints remaining and no accepted bitstream generated.
Limiting paths span AXI atomics, CPU cache/issue/FPU, and NPU CSRs; OOC wrapper
timing cannot be used to claim 100 MHz closure for the full SoC.

All 10 Gray-pointer buses between the SoC and MIG were constrained and measured under a 3 ns bus-skew bound;
all 14 reported constraints (including four debug-hub buses) passed with a minimum slack of
+2.913 ns. Open coverage/reset/CDC gates are tracked separately in the build summary.
FDCPE → FDCE/FDPE reduction under a tied-inactive asynchronous pin passed both
simulation and formal induction. On 26 October, an ECO on a dedicated checkpoint replaced 64 CVA6 reset-vector macros with 63 FDCEs
and one FDPE while preserving INIT/polarity and auditing connectivity directly. The
[preserved-reset route](../fpga/vcu118/reports/closure_reset_preserve_execution.json)
routed all 246,547 nets with zero DRC errors, reducing `no_clock` from 2→0 and unconstrained internal
endpoints from 63→0. Setup remained -0.333 ns and hold +0.001 ns; this does not yet close
timing or physical reset/CDC sign-off.

The [Explore continuation from refine](../fpga/vcu118/reports/closure_explore_execution.json)
on 26 October reached WNS -0.322 ns, TNS -328.332 ns, and 1,892 failing setup endpoints. The updated
continuation runner accepts both `refine` and completed candidate checkpoints, isolating
each result and verifying hashes before and after. The bitstream runner likewise selects only among
candidates meeting full timing, routing, DRC, and all 14 bus-skew constraints. Interrupted attempts
are logged in [attempt notes](../fpga/vcu118/reports/closure_attempt_notes.json) and never
substitute for completed implementation evidence.

After reset replication, `closure_reset_replicate` achieved WNS -0.322 ns, TNS -328.520 ns,
1,893 failing setup endpoints, and hold +0.001 ns, keeping internal clock coverage violations at zero.
A dedicated AXI variant enables `CUT_OUP_POP_INP_GNT=1` on the B-status queue to break the
combinational pop→grant path. Standalone queue testing passed 50,035 cycles; because full-queue
backpressure can add one cycle, baseline CPU evidence is not reused to validate
this variant. `closure_queue_full` completed full-RTL synthesis/place/route
in an isolated project: WNS -0.394 ns, TNS -695.250 ns,
5,294 failing setup endpoints, hold +0.006 ns, zero DRC/blackbox errors, all
243,397 nets routed, and all 14 bus-skew constraints met (minimum slack +2.806 ns).
This remains an open timing result, not an implementation PASS.
On 27 October 2026, `closure_queue_spread_ui_r2` launched from the
sealed normalized checkpoint using SSI/UI locality at a 10 ns period.
The preceding r1 attempt was interrupted without final acceptance or a routed checkpoint;
intermediate artifacts are retained as-is. See the
[live comparison table](../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md).
Once a candidate closes setup/hold/DRC, the full normal/`-O` CPU corpus must run
and bind overlay/checkpoint hashes into the gate before bitstream generation. Unaccepted
OOC netlist-stitching trials are excluded from exportable candidates.

Initial synthesis caught a 64-source PLIC driven by a 59-bit interrupt vector.
The FPGA attachment now wires all `NumExtPlicIntrs` bits, tying unused external sources to 0 while keeping the
NPU on source 58 with zero ABI or arithmetic changes. The attachment verifies MMIO,
packed GEMM, stalls, and IRQ/W1C on actual RTL in both normal and `-O` modes.

DDR4 MIG does not expose internal array-retirement or reset-generation signals equivalent to the
CPU testbench target model. Normal completions therefore rely on physical R/B channels, while physical
isolation ACK stays tied off and the target-reset extension returns an error. AXI idle state,
timeouts, or calibration status are never treated as proof permitting buffer reuse.
This distinction between physical board memory and the queued DDR simulation model must be stated clearly
among project limitations.

| Open Gate | Deliverable / Evidence Required to Close |
| --- | --- |
| Full-Cheshire FPGA | Real board BSP/clock/pin/DDR top; full-SoC build/route; timing and utilization reports |
| Physical DDR recovery | Commit fence at physical retirement, target/response-domain reset, and epoch guard in the board DDR controller |
| VCU118 boot | ROM/BSP, DDR initialization, bitstream, and physical boot/ISR/inference logs |
| Broader verification | Address upstream assertion macros currently under ASSERTS_OFF; expand whole-fabric/liveness proofs per frozen scope |
| Physical performance | Measure cycles/latency/bandwidth on hardware; separate harness overhead; benchmark against an equivalent CPU baseline |
| Full-dataset accuracy | Evaluate across the full 10,000-image test set when claiming accuracy beyond the 100-image/model subset |

Isolation ACK must derive from genuine queue, gasket, and reset state. Timeouts never
prove safety. Fixed ID = 0 cannot distinguish forged responses carrying the current
epoch injected downstream of the trusted guard. Existing proofs operate within bounded/abstracted scopes and do not
claim protection against arbitrary Byzantine fabrics or physical DRAM faults.

### 9.1. 100 MHz Implementation and Optimization on ZedBoard Zynq-7020 (18 November 2026)

Synthesizing the unmodified R2 baseline RTL (`p4/rtl`) directly onto the ZedBoard's Artix-7 `-1` speed-grade
device (`xc7z020clg484-1`, [feasibility record](zedboard_feasibility/implementation.json))
reached only **33.3 MHz** (WNS `+3.401 ns`; failing by `−12.075 ns` at 100 MHz and `−0.213 ns` at 40 MHz).
Critical-path analysis identified five cascaded combinational bottlenecks on 28 nm `-1` silicon:
(1) single-cycle CSR `M/N/K` validation + dimension multiplication + 65-bit addition + overlap checking (~22.6 ns);
(2) seven DSP multipliers computing `stage_addr = base + index × bytes` inside `npu_controller`;
(3) high-fanout clear/active/flush control signals driving 64 PEs × 32 bits alongside synchronous `RAMB36E1` read outputs feeding directly into `npu_pe` MACs;
(4) discrete flip-flop 16-beat write buffering in `npu_axi_isolation` plus combinational `recover_req_o` decode; and
(5) a zero-wait Regbus path traversing directly from the AXI4-Lite bridge into `npu_csr`.

The [`fpga/zedboard/`](../fpga/zedboard/README.md) branch eliminates all five bottlenecks without altering the frozen `p4/rtl/` baseline:
- **3-stage CSR validation pipeline (`IDLE → VAL1 → VAL2 → BUSY/ERROR`):** splits range/alignment checks, multiplier-free byte-span computation (`{tile_chunks - 1, 9'h1ff}`), and 4 KiB page-based overflow/overlap/RAM-window checks into dedicated register stages.
- **Multiplier-free controller (0 DSPs):** replaces all address multiplications with incremental accumulators (`+512` B per A/B chunk, `+256` B per C tile) and adds `OPT_A_BROADCAST` to reuse matrix `A` across `N-tile` columns, eliminating all 7 controller DSPs and cutting controller LUTs by 75.8%.
- **Systolic array and BRAM pipelining:** inserts pipeline registers after `RAMB36E1` read ports (`a_pipe_q`/`b_pipe_q`), splits the 16-bit product register (`prod_q`) from the 32-bit accumulator inside each `npu_pe` (extending drain by 1 cycle to `valid_k + 16`), and replicates control registers per PE row across all 8 rows to eliminate routing fanout.
- **Gasket and Regbus slice optimization:** maps `wbuf` to Distributed LUTRAM (`ram_style = "distributed"`), registers the outbound `W` channel, and inserts a 2-stage Regbus slice plus a registered AXI4-Lite bridge (`zedboard_axil_bridge`).
- **Full Zynq-7020 PS + PL SoC integration (`fpga/zedboard/vivado/` & `sw/`):** connects ARM Cortex-A9 PS7 `FCLK_CLK0 = 100.0 MHz`, `M_AXI_GP0` (`0x43C0_0000` ABI 1.0, `0x43C0_1000` Isolation, `0x43C0_2000` `ZED1` extension + 100 MHz hardware cycle counters), 64-bit `S_AXI_HP0` DDR3 (16 MiB Non-Cacheable DMA region at `0x1000_0000`), `IRQ_F2P[0]` (GIC ID 61), and 8 status LEDs (`LD0..LD7`).

| Configuration on `xc7z020clg484-1` | Frequency | Setup WNS | Hold WHS | Slice LUT | FF | RAMB36E1 | DSP48E1 | Deliverable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Unpipelined baseline (OOC) | 100.0 MHz | −12.075 ns | +0.100 ns | 10,996 | 6,056 | 3 | 9 | Timing not met |
| **Optimized NPU Wrapper (OOC)** | **100.0 MHz** | **+0.561 ns** | **+0.086 ns** | **10,784** | **8,355** | **3** | **3** | [ooc_100mhz/implementation.json](../fpga/zedboard/reports/ooc_100mhz/implementation.json) |
| Full Zynq PS + PL SoC, v1 (18 November) | 100.0 MHz | +0.269 ns | +0.029 ns | 12,448 (23.40%) | 10,439 (9.81%) | 3 (2.14%) | 3 (1.36%) | baseline ([soc_100mhz_v1_baseline/implementation.json](../fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json)) |
| **Full Zynq PS + PL SoC, v2 (20 November, current)** | **100.0 MHz** | **+0.533 ns** | **+0.035 ns** | **12,744 (23.95%)** | **10,650 (10.01%)** | **3 (2.14%)** | **3 (1.36%)** | `.bit`, `.xsa`, `.elf`, executed on board ([soc_100mhz/implementation.json](../fpga/zedboard/reports/soc_100mhz/implementation.json)) |

All 9 P4/SVA regression groups, the AXI-Lite/AXI4 + `OPT_A_BROADCAST` subsystem testbench, and the 100-image MNIST bare-metal C application (`MLP 99/100`, `CNN 97/100`, 0 bit mismatches) achieved `PASS` ([verification.json](../fpga/zedboard/reports/verification.json)). On 20 November, build v2 executed on the physical ZedBoard: selftest 185/185 and 10,000 MNIST images bit-exact; see [board evaluation](../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md).

## 10. Suggested Project Report Outline and Recommended Figures/Tables

| Proposed Chapter | Content | Supporting Documents / Figures / Tables |
| --- | --- | --- |
| 1. Problem Statement and Objectives | GEMM acceleration, CPU/NPU partitioning, V0 bounds | P0 baseline and Sections 1–3 of this document |
| 2. System Architecture | Cheshire/CVA6, ZedBoard Zynq-7020, array/dataflow, memory/DMA/CSR | [MAS](../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md), [fpga/zedboard](../fpga/zedboard/README.md), Section 2 diagrams |
| 3. Design and Implementation | RTL blocks, 100 MHz pipeline optimizations, quantization/CPU path, HAL, reset/isolation | Sections 3–6, Section 9.1, source map, [SVA mapping](../p4/ASSERTION_MAPPING.md) |
| 4. Verification Methodology | Independent golden model, test matrix, random/boundary tests, fault injection, formal scope | [Traceability](../p2/05_soc_integration_verification/REQUIREMENTS_TRACEABILITY.md), [verification plan](../p2/05_soc_integration_verification/VERIFICATION_PLAN.md), validation report |
| 5. Results and Evaluation | Bit-exact/subset accuracy, VCU118 & ZedBoard timing/utilization, cycle metrics with measurement bounds | Status Sections 1–5, raw JSON/logs, and timing reports |
| 6. Conclusion and Future Work | Verified achievements vs. open VCU118 board/ASIC sign-off gates | [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) and Section 9 of this document |

Recommended figures: top-level SoC architecture; tile/K-chunk schedule and lane skew; stage/ownership handshake;
independent AW/W channels; reset/isolation sequence; MLP/CNN execution pipeline; before/after critical path.
Recommended tables: V0 contract; memory map; requirement-to-test traceability; bug and resolution log;
parity/accuracy summary; utilization/timing and cycle/bandwidth measurement scope.

State conclusions accurately: "The NPU and firmware run end-to-end in CVA6/Cheshire RTL simulation;
the full Cheshire/VCU118 SoC meets 100 MHz routed timing; and the ZedBoard Zynq-7020 PS+PL branch
meets 100 MHz (+0.533 ns WNS) and has executed on physical hardware: 10,000 MNIST images bit-exact, MLP 97.45%, CNN 97.59%."
When citing hardware board results, reference the corresponding JTAG/UART logs in `fpga/zedboard/reports/board_run/`.
