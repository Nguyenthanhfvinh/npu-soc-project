# P1-01 — NPU SoC V0 System Architecture (HAS)

**Project:** Configurable RISC-V Tensor NPU SoC for Multi-Model AI Inference  
**Document ID:** NPU-P1-01-V0-R0  
**Date:** 2026-10-15  
**Status:** Proposed system-architecture baseline, pending configuration and simulation validation  
**Upstream baseline:** [NPU_SoC_P0_V0_BASELINE.md](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) (P0 approved scope)

> **Legend:** `[P0]` pre-agreed requirement; `[SRC]` verified external documentation; `[DESIGN]` proposed system decision; `[OPEN]` still to be validated or finalized; `[DERIVED]` mathematical consequence of stated assumptions.

## 1. Goal, invariants and non-goals

This first P1 increment designs only the **SoC top-level boundary and system flow**, before locking the internal PE SRAM/DMA microarchitecture. It must support a standalone **signed INT8 × signed INT8 -> INT32** GEMM accelerator controlled by bare-metal firmware on a Cheshire/CVA6 RISC-V SoC. GEMM is reusable for MLP and CNN (software lowers convolution to GEMM); unsupported operations are executed on the CPU. [P0]

P0 functional invariants:

- A and B are signed INT8, mathematical GEMM `C[M,N] = A[M,K] × B[K,N]`, raw signed INT32 output. **No NPU bias, ReLU, requantization, pooling or native Conv2D in V0.** [P0]
- Initial supported `1 <= K <= 4096`; no overflow for signed INT8 products over this K range with no inline bias (`4096 * 16384 = 67,108,864`, within INT32). [P0/DERIVED]
- Complete MLP/CNN inference uses software staging, packing and CPU fallback for unsupported operations. [P0]
- A full GEMM is logically exposed to the driver; physically, it may be executed as 8×8 output tiles, each with multiple K chunks. **Partial sums must persist across K chunks and be stored as INT32 only once per output tile.** [DESIGN]
- One outstanding NPU job is enough for V0; no Linux, command queues or full framework compilation required. [P0]

## 2. Top-level diagram (logical architecture)

```mermaid
flowchart TB
    APP[AI Application / Runtime] --> DRIVER[Bare-metal NPU Driver]
    subgraph SOC[Cheshire RISC-V SoC]
      CPU[CVA6 CPU]
      AXI[AXI4 Interconnect + Regbus]
      IC[Interrupt Controller]
      CPU <-->|CPU MMIO and system-memory access| AXI
      IC --> CPU
    end
    DRIVER --> CPU
    subgraph MEM[System Memory Path]
      RAM[RAM model or DDR-backed memory: A / B / C / model tensors]
    end
    subgraph NPU[Custom Tensor NPU V0]
      CSR[NPU CSR / Command Controller]
      LDST[AXI4 NPU DMA / Load-Store]
      SPM[Local A/B Scratchpads]
      ARRAY[8x8 INT8 PE Array]
      ACC[INT32 Accumulator + Output Staging]
      CSR --> LDST
      CSR --> ARRAY
      LDST <--> SPM
      SPM --> ARRAY
      ARRAY --> ACC
      ACC --> LDST
    end
    AXI -->|mapped Regbus transactions| CSR
    LDST <-->|AXI4 initiator traffic| AXI
    AXI <-->|memory-mapped transactions| RAM
    CSR -->|sticky DONE/ERROR| IC
```

**Important:** the diagram is a logical overview, not a fabricated physical DDR PHY connection. Cheshire's LLC-out interface connects to external memory infrastructure when configured; the same conceptual architecture can use a RAM memory model for initial SoC simulation. [SRC S1, S2]

## 3. RTL integration boundary: verified Cheshire signal directions

The following names and directions are from the current Cheshire `hw/cheshire_soc.sv` *at time of review*; exact widths/struct members depend on the chosen `Cfg` and generated typedefs. [SRC S2, S3]

| V0 function | Cheshire top-level pin | Direction as viewed from Cheshire | NPU / system usage |
|---|---|---|---|
| NPU bus master reads/writes RAM | `axi_ext_mst_req_i` / `axi_ext_mst_rsp_o` | request **input**, response **output** | NPU AXI4 manager request connects into Cheshire crossbar |
| CPU MMIO writes/reads CSR | `reg_ext_slv_req_o` / `reg_ext_slv_rsp_i` | request **output**, response **input** | NPU register block is an external Regbus subordinate |
| NPU completion/error interrupts | `intr_ext_i` | **input** | One allocated IRQ source with sticky status distinguishing DONE and ERROR |
| Main-memory access toward platform RAM/DDR | `axi_llc_mst_req_o` / `axi_llc_mst_rsp_i` | request **output**, response **input** | Cheshire LLC-out path to chosen memory infrastructure |
| Clock, reset | `clk_i`, `rst_ni` | input | V0 common-clock baseline; CDC only if measured need emerges |

`AxiExtNumMst >= 1`, `RegExtNumSlv >= 1`, `NumExtInIntrs >= 1` are **proposed configuration requirements**, not assertions about Cheshire defaults. Define external address rules and IRQ routing, and verify that the chosen configuration exposes the required ports. [DESIGN]

**Avoid a frequent naming pitfall:** `axi_ext_mst_req_i` is an input at the **Cheshire** SoC port, because the NPU is the external AXI **master/manager** that drives it. `reg_ext_slv_req_o` is an output from Cheshire, because the NPU CSR is an external register **slave/subordinate**. [SRC S3]

## 4. Subsystem definitions and ownership

| Subsystem | Owned by | Responsibility | P0 requirement |
|---|---|---|---|
| CVA6 + interrupt routing | Cheshire | Execute application, ISR, bare-metal driver | P0-SYS-001, P0-CTRL-001 |
| AXI4 / Regbus interconnect | Cheshire | Route MMIO and NPU DMA to configured targets | P0-SYS-001, P0-MEM-001 |
| System memory / LLC-out adapter | Platform integration | Back tensors and code in simulated RAM or physical board DDR | P0-MEM-001, P0-MEM-002 |
| CSR/Command Controller | Custom NPU | Capture config, reject invalid requests, launch job, status/IRQ | P0-SYS-002, P0-CMP-003 |
| AXI4 NPU Load/Store | Custom NPU | Read packed A/B and write packed/raw INT32 C | P0-MEM-001 |
| A/B scratchpad | Custom NPU | Local operand storage for array; no software-visible cache | P0-CMP-001 |
| 8×8 PE + accumulator | Custom NPU | Signed multiply-accumulate, maintain INT32 partial sums | P0-CMP-001, P0-CMP-002 |
| Firmware packer + NPU driver | Software | Stage aligned buffers, cache maintenance, MMIO launch, convert output layout, fallback ops | P0-SW-001, P0-AI-001/002 |

**System iDMA vs NPU DMA:** Cheshire includes a system DMA [SRC S1], but V0's NPU load/store engine has accelerator-specific tile control; it is not automatically replaced by the SoC's general-purpose iDMA. Reuse of lower-level DMA primitives can be assessed in P1-03. [DESIGN]

## 5. Full transaction sequence for one job

1. CPU boots in a validated Cheshire configuration and initializes memory and UART. [SRC S1]
2. Runtime provides row-major logical matrices A and B and owns a row-major logical output C. CPU packer creates **DMA-safe physical tile-major A/B buffers** as an implementation detail (not a change to the public GEMM mathematics). [DESIGN]
3. Bare-metal driver ensures NPU input is observable by DMA (uncached buffers initially, or explicit cache clean + barrier), sets buffer addresses and M/N/K via CSR. DMA addresses are **physical/bus addresses**, not CPU virtual pointers. [DESIGN / SRC S5]
4. Driver writes START once. CSR rejects busy/invalid commands, latches inputs, and starts NPU load/store. [P0]
5. For each output tile, DMA loads K chunks, PE array accumulates signed INT32 across all chunks. Padding/tail lanes are masked; only after the complete K dimension is the INT32 tile staged for output. [DESIGN]
6. NPU DMA writes INT32 output tiles to memory and drains all AXI write responses before asserting successful DONE. BRESP/RRESP errors latch ERROR instead. [DESIGN / SRC S4]
7. Status/IRQ becomes visible. CPU acknowledges IRQ, performs necessary DMA-to-CPU visibility operations, unpacks the physical output layout to the API's logical C layout. [DESIGN / SRC S5]
8. CPU performs bias, activation, requantization or pooling as required for the next model layer, and submits the next GEMM. [P0]

**`DONE` means all NPU writes completed at the AXI transaction boundary.** CPU still must obey its memory-coherence/cache policy before reading new data. It must never infer coherent cache behavior solely from a DONE bit. [DESIGN / SRC S4, S5]

## 6. Three independent paths

- **Control:** CPU memory-mapped write/read -> Cheshire register routing -> NPU CSR/Controller; no pixel/weight data sent one element at a time via CSR.
- **Data:** NPU AXI4 manager -> Cheshire interconnect -> LLC/memory path -> A/B reads and C writes; NPU-local scratchpad supplies PE array.
- **Event:** NPU DONE/ERROR -> `intr_ext_i` -> Cheshire IRQ router/controller -> CVA6 ISR; initial smoke test may use status polling before enabling interrupts.

## 7. Preliminary architecture study — **not FPGA performance results**

| Study value | Hypothesis / derivation | Notes |
|---|---|---|
| PE baseline | 8×8 = 64 PEs | Compare 4×4 and 16×16 in P1-02 |
| Operand and product | 8-bit × 8-bit -> exact signed 16-bit product | INT32 accumulation |
| Peak at example 100 MHz | `64 × 100e6 = 6.4 GMAC/s` | Ideal, one useful MAC per PE per cycle, excludes all overhead |
| PE operand input each cycle | 8 A bytes + 8 B bytes = 16 B/cycle | For *fully supplied* array, architecture-dependent scheduling |
| Local read bandwidth @ 100 MHz | 1.6 GB/s | **Local** scratchpad bandwidth, not DDR throughput |
| One 8×8 INT32 output tile | `8×8×4 = 256 B` | Registers or output staging; ignores metadata/alignment |
| One A or B chunk at `K_tile=64` | `64×8 = 512 B` | Assumes 8 lanes of 1 byte per K step |
| Example local storage | A/B scratchpad sized after workloads | Do **not** freeze 32+32+32 KiB from earlier exploratory P1 |

An 8×8 array's poor utilization for skinny matrices (e.g., M=1) must be evaluated with real MLP shapes; peak MAC/s is not actual inference latency. [DESIGN / SRC S6]

## 8. Architectural choices pending approval / measurement

| ID | Item | Working preference | Verification needed |
|---|---|---|---|
| O-01 | Actual Cheshire `Cfg` | One CVA6, one external AXI manager, one external Regbus target, one IRQ | Elaborate official source with chosen config |
| O-02 | Main memory | Simulation RAM for early tests; DDR later | Boot and read/write test incl. LLC path |
| O-03 | Address map | Allocate NPU CSR under configured external on-chip space | Check map, rule overlap, Regbus decode |
| O-04 | PE count | 8×8 baseline | GEMM workload, utilization, timing and area vs 4×4/16×16 |
| O-05 | Data layout | CPU pack/unpack tiles in V0 | Software copy cost; DMA feasibility; ABI clarity |
| O-06 | K tiling | Keep INT32 sums on chip across K chunks | K=4096, reset/mask tests, local storage requirements |
| O-07 | SRAM size and banks | Parameterized wrappers | RTL synthesis and bank conflict study |
| O-08 | AXI data/addr widths | Adapt to actual Cheshire Cfg | Type matching, IDs, bursts, backpressure |
| O-09 | Cache policy | Uncached DMA buffers for first smoke test | CPU/DMA visibility and cache-on tests |
| O-10 | External IRQ number | One wire + CSR cause bits | Confirm map/PLIC routing + interrupt delivery |
| O-11 | FPGA board/Fmax | Undecided | Device availability, DDR controller, toolflow |
| O-12 | Invalid/overflow handling | Reject unsupported pre-launch; exact int32 for accepted K | Numerical and bus-error test matrix |

## 9. System-level functional validation gates for this P1 increment

| Test | Stimulus | PASS criterion |
|---|---|---|
| `SMOKE-CSR-01` | CPU reads `NPU_ID`, writes/reads config | Stable CSR response via chosen Regbus attachment |
| `SMOKE-RAM-01` | CPU fills DMA buffers | RAM/DDR and CPU visibility verified |
| `SMOKE-DMA-01` | NPU DMA reads A/B and stores C | Correct AXI transactions and buffer values |
| `SMOKE-GEMM-01` | A=(2×3), B=(3×2), signed entries | C equals reference INT32 bit-exact |
| `SMOKE-TAIL-01` | M/N/K not divisible by 8 | No corrupted padded lanes |
| `SMOKE-K-01` | K spans >1 local chunk, up to supported limit | INT32 sums persist across chunks |
| `SMOKE-IRQ-01` | Normal DONE and AXI ERROR | IRQ and sticky CSR status, correct acknowledgment |
| `SMOKE-CACHE-01` | CPU write -> DMA read -> DMA write -> CPU read | No stale buffers under chosen cache policy |
| `SMOKE-RESET-01` | Reset and illegal START while BUSY | No dangling DMA completions or false DONE |

For a deterministic test fixture:

```
A (2×3) = [[ 1, -2,  3], [ 4,  0, -1]]
B (3×2) = [[ 2, -1], [ 1,  3], [-2,  4]]
C (2×2) = [[-6,  5], [10, -8]]  // signed INT32
```

Test vectors are **proposed acceptance cases**, not evidence they already pass in hardware. [DESIGN]

## 10. Requirements-to-subsystem traceability

| P0 ID | System element | Next MAS content |
|---|---|---|
| P0-SYS-001, 002 | Regbus CSR + SoC integration wrapper | MMIO register width, reset values, response protocol |
| P0-CMP-001, 002, 003 | GEMM engine and command validation | PE/array architecture, K tiling, masks, illegal shapes |
| P0-MEM-001, 002 | DMA and memory adapter | Burst engine, ordering, cache/DMA-visible addresses |
| P0-CTRL-001 | IRQ and controller | IRQ bitfields, clear semantics, completion/error FSM |
| P0-SW-001 | Bare-metal HAL / packer | `npu_init`, `npu_gemm`, `npu_wait`, error policy |
| P0-AI-001, 002 | Runtime + CPU fallback | MLP/CNN per-layer harness |
| P0-VER-001 | Golden/VP/RTL regression | Common numerical and command vectors |
| P0-PERF-001 | Performance monitor | Precise cycle, wait, byte-count definitions |
| P0-PORT-001 | Parameterized memory/compute RTL | Portable wrappers and synthesis checks |

## 11. What is actually complete vs. pending

**Complete in this document:** sourced Cheshire port mapping, logical system architecture, subsystem boundaries, end-to-end transactions, V0-versus-future scope and preliminary tests.  
**Not yet executed here:** actual Cheshire build, firmware, RTL, simulation, port elaboration, hardware benchmark or FPGA synthesis. This P1-01 architectural draft is **not** a sign-off of entire P1.

**Next increment P1-02:** design **8×8 PE / systolic array**, compare array sizes, decide output-stationary accumulation and tile-control strategy. Follow with P1-03 scratchpad/DMA sizing and P1-04 SoC memory/interrupt configuration.

## 12. External sources (verified on 2026-10-15)

- **[S1]** Cheshire architecture / peripherals / memory maps / interrupts: https://pulp-platform.github.io/cheshire/um/arch/
- **[S2]** Cheshire SoC integration guide: https://github.com/pulp-platform/cheshire/blob/main/docs/tg/integr.md
- **[S3]** Cheshire top-level SystemVerilog ports (source of actual signal directions): https://github.com/pulp-platform/cheshire/blob/main/hw/cheshire_soc.sv
- **[S4]** Arm AMBA AXI transactions and write response / completion rules: https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf
- **[S5]** Linux DMA API mapping and synchronization (relevant guidance; V0 is bare metal): https://docs.kernel.org/core-api/dma-api-howto.html
- **[S6]** Berkeley Gemmini architecture, systolic array, scratchpad, DMA: https://github.com/ucb-bar/gemmini

**Attribution:** `Cfg` hypotheses, architecture choices, labels, register behavior and cycle estimates are project decisions/assumptions; source documents substantiate vendor/project interface capabilities but do not assert that this NPU has been implemented.
