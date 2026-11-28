# P1-05 — NPU SoC V0 Performance Analysis & HAS Review

**Document:** NPU-P1-05-V0-R0  
**Date:** 2026-10-15  
**Status:** DRAFT REVIEW — not RTL/AXI/FPGA sign-off  
**Design inheritance:** P0 V0 baseline; P1-01 R0; P1-02 R1; P1-03 R1; P1-04 R1.

**Legend:** `[BASELINE]` internal project contract; `[DERIVED]` calculation from baseline; `[ASSUMPTION]` illustrative idealization, unmeasured; `[EXTERNAL]` authoritative specification; `[OPEN]` unverified/future decision.

## 1. Objective / boundary

Evaluate one V0 INT8 GEMM accelerator inside a Cheshire/CVA6 RISC-V SoC. NPU performs signed INT8×INT8 with **raw INT32 C**, while CPU handles bias, ReLU, requantization, im2col and unsupported operators. NPU DMA accesses packed DDR operands; Regbus CSR receives CPU commands; IRQ reports DONE/ERROR. **No overlapping LOAD/COMPUTE/STORE or double buffering in V0.** [P0, P1-01..04]

This review covers **algorithmic cycle estimates and protocol/interface consistency**, not measured inference latency, FPGA resources, synthesis timing, full SoC boot or actual DDR bandwidth. [ASSUMPTION]

## 2. Consolidated architecture

```mermaid
flowchart TB
    CPU["CVA6 + bare-metal driver"]
    REG["Cheshire Regbus / AXI4"]
    MEM["System memory: packed A/B/C"]
    IRQ["External IRQ"]
    CSR["NPU CSR / Command FSM"]
    DMA["NPU AXI4 DMA, one stage at a time"]
    A["A scratchpad 512 B"]
    B["B scratchpad 512 B"]
    M["Valid-mask + skew feeder"]
    PE["8x8 PE array, each PE local INT32 accumulator"]
    COL["Output collector, min 32 cycles"]
    C["C packed buffer 256 B"]
    CPU <-->|"MMIO"| REG
    REG <-->|"AXI4 memory path"| MEM
    REG -->|"CSR target"| CSR
    DMA <-->|"AXI4 master transactions"| REG
    DMA --> A
    DMA --> B
    A --> M
    B --> M
    M --> PE --> COL --> C --> DMA
    CSR -.-> DMA
    CSR -.-> M
    CSR -.-> COL
    CSR --> IRQ --> CPU
```

**Memory payload only:** A 512 B + B 512 B + C 256 B = **1,280 B**. **Plus** 64 local PE accumulator registers × 4 B = **256 B**. The two amounts must not be double-counted; neither includes FIFO/skid buffers or SRAM peripheral area. [P1-02 R1, P1-03 R1]

## 3. Baseline parameters and invariants

| Parameter | V0 value | Evidence / caution |
|---|---:|---|
| PE matrix | D=8, 64 PEs | [P1-02 R1] baseline, not area-optimized |
| A, B | signed INT8 | [P0 / P1-02 R1] validated Python |
| Accumulator and packed C | signed INT32 | [P0 / P1-03 R1] |
| K_TILE | 64 | [P1-02/03 R1] |
| Scratchpad A/B/C | 512/512/256 B | [P1-03 R1] local payload |
| Bus width | 64-bit data (8 B/beat) | [ASSUMPTION]; Cheshire configurable [S1] |
| Maximum INCR burst | 16 beats | V0 design limit, not AXI4 maximum [S2] |
| Serial tile order | M outer, N inner, K inner | [P1-03/04 R1] |
| Command limits | M≤1024, N≤256, K≤4096, actions≤65,536 | [P1-04 R1] provisional; **limits are conjunctive** |
| Example clocks | NPU=100 MHz, AXI=100 MHz | [ASSUMPTION], *not measured* |

Input canonical DDR pack is zero-padded but the PE feeder **must apply M/N/K validity masks**, independent of padding bytes. Every C output tile writes 256 B incl. padding zeros; logical output after CPU unpack is strictly `M×N` INT32. [P1-03 R1]

## 4. Derivations and declared assumptions

For GEMM `A[M,K]×B[K,N]→C[M,N]` define:

```text
T = ceil(M/8) * ceil(N/8)                  # output tiles
Q = ceil(K/64)                             # K chunks per output tile
useful_MACs = M*N*K
A_packed_bytes = T*Q*512
B_packed_bytes = T*Q*512
C_packed_bytes = T*256
DDR_bytes = T*(1024*Q+256)
DDR_data_beats = DDR_bytes/8 = T*(128*Q+32)
Controller_actions = T*(3*Q+2)           # READ_A, READ_B, COMPUTE; COLLECT, WRITE_C
Collector_min_cycles = 32*T             # 8 B/cycle and no stalls
Compute_valid_K_cycles = T*(K+14*Q)     # from P1-02 R1 drained chunks
Compute_padded_K_cycles = T*Q*(64+14)   # IF the K tail always feeds full 64 slots
Total_valid_K_min = Compute_valid_K_cycles + DDR_data_beats + Collector_min_cycles
Total_padded_K_min = Compute_padded_K_cycles + DDR_data_beats + Collector_min_cycles
```

**Limitations of `Total_*_min`:** 1 AXI 64-bit data beat accepted per bus clock; memory read/write and compute/collect stages do **not** overlap; zero additional burst address/response/arbiter/DDR latency, no wait states, no setup/FSM overhead, no CPU pack/unpack/cache/driver/IRQ overhead; assume NPU and AXI have the same 100 MHz example clock. Real systems will generally be slower. [ASSUMPTION]

`bursts_at_page_aligned_bases = T*(8*Q+2)` assumes each DDR A/B/C allocation base is **4 KiB aligned**, so a fixed 512 B transfer takes 4 bursts ×16 beats and a 256 B transfer takes 2. The actual P1-03 rule only requires **8-byte** alignment; a 512 B transfer near a page boundary may need *more* bursts. [P1-03 R1, EXTERNAL S2]

### 4.1 Open cross-spec issue: tail execution

P1-02 ideal waveform counts **K valid slots**, but P1-03 transfers physically fixed 512 B per A/B chunk, even for `K%64 != 0`. Hardware may (A) stop feeder at last valid K or (B) process all 64 padded slots while masking invalid MACs. These yield identical numbers but **different cycle counts**; P2 must choose and put it into the exact hardware cycle contract.

**This is not a failure of Python arithmetic checks.** It is a throughput/timing contract needing an explicit decision; do not claim a measured Fmax or real latency from either option. [OPEN PERF-01]

## 5. Analytical workload estimates

| GEMM M×N×K | T | Q | Useful MACs | Compute valid-K | DMA beats | Collect | Total valid-K minimum | Total full-tail minimum | Packed DDR bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FC 1×10×1352 | 2 | 22 | 13,520 | 3,320 | 5,696 | 64 | **9,080** | **9,192** | 45,568 |
| Conv 676×8×9 | 85 | 1 | 48,672 | 1,955 | 13,600 | 2,720 | **18,275** | **22,950** | 108,800 |
| MLP 32×16×128 | 8 | 2 | 65,536 | 1,248 | 2,304 | 256 | **3,808** | **3,808** | 18,432 |
| GEMM 64×64×64 | 64 | 1 | 262,144 | 4,992 | 10,240 | 2,048 | **17,280** | **17,280** | 81,920 |

Source of all figures: equations above implemented in `performance_reference.py`, independently cross-checked against the **actual R1 Python** `P1-02.ideal_cycles`, `P1-03.shapes/dma_plan/bursts`, and `P1-04.job_actions` on included workloads. This is **calculated** data, not sourced benchmark measurements. Run `python -m unittest discover -s tests -v` after installing adjacent upstream R1 directories.

For example at *assumed* 100 MHz with a single shared cycle scale, FC total valid-K ≥90.8 µs and Conv ≥182.75 µs; these exclude CPU packaging and realistic AXI/DDR costs. `GMAC/s = useful_MACs * 100e6 / total_valid_cycles / 1e9` is a **conditional idealized** value. [DERIVED/ASSUMPTION]

### 5.1 Where the cycles go

| Workload | Compute-wave utilization (useful MACs / 64×compute cycles) | Whole-job utilization (useful MACs / 64×ideal total) | Packed transfer vs logical matrix byte count |
|---|---:|---:|---:|
| FC 1×10×1352 | 6.36% | 2.33% | 3.06× |
| Conv 676×8×9 | 38.90% | 4.16% | 3.92× |
| MLP 32×16×128 | 82.05% | 26.89% | 2.25× |
| GEMM 64×64×64 | 82.05% | 23.70% | 3.33× |

The theoretical 8×8 array at an **assumed 100 MHz** offers 6.4 GMAC/s PE slot capacity, not end-to-end throughput. Measured MAC utilization and bandwidth require FPGA/RTL hardware counters and a defined accounting interval. [DERIVED/ASSUMPTION]

**Main bottleneck finding:** V0 packed layout intentionally repeats and pads operands. For `676×8×9`, B logical weights are only 9×8=72 B but packed B reads total 43,520 B due to 85 output tiles and chunk padding; a single load/reuse strategy could help later. This is a *future optimization*, not part of P1-05 sign-off. [DERIVED/P1-03 R1]

### 5.2 Data bandwidth vs local ports

- A: one 8-B vector/compute cycle; B: one independent 8-B vector/compute cycle → 16 B/compute cycle locally. At assumed 100 MHz, local feeder read rate is 1.6 GB/s (two ports/banks). [P1-03 R1; DERIVED]
- 64-bit AXI path could provide at most 0.8 GB/s of **data beats** at assumed 100 MHz and ideal one-beat/cycle, before arbitration, DDR, responses and protocol gaps. This is **not measured memory throughput**. [ASSUMPTION]
- V0 serialization and prefetch into two independent buffers avoid the need for DDR to deliver 16 B every compute clock, at the cost of non-overlapped DMA time. [DERIVED]

## 6. P1-01..04 consistency review

| Review ID | Check | Status / disposition |
|---|---|---|
| REV-01 | Single GEMM semantics, signed INT8×INT8→raw INT32, CPU fallback | CONSISTENT P0/P1-01..04 |
| REV-02 | One 8×8 output tile / K chunk, persistent INT32 acc, valid masks | CONSISTENT P1-02/03/04 |
| REV-03 | C packed 256 B all zero-padded lanes vs logical C M×N | CONSISTENT after P1-03 R1 clarification |
| REV-04 | Controller actions `(kind,tile,chunk,addr,size)` vs P1-03 planner | Python cross-stage TESTED (5 workloads), not AXI |
| REV-05 | Controller M/N/K maxima plus MAX_ACTIONS | CONSISTENT as compound predicate; hardware implementation P2 OPEN |
| REV-06 | Stop valid K early vs process padded 64 | **OPEN (PERF-01)** |
| REV-07 | 64-bit AXI path, physical clock and burst stalls | **OPEN (PERF-02)** |
| REV-08 | Actual SRAM port latency and collection ordering | **OPEN (PERF-03)** |
| REV-09 | Reset during AXI outstanding burst; DONE after final BRESP | **OPEN (PERF-04)** |
| REV-10 | Regbus bitfields, partial writes, IRQ/PLIC CDC/CPU cache | **OPEN (PERF-05)** |
| REV-11 | No hardware cycle/stall/byte counters specified in P1-04 map | **OPEN (PERF-06)**; add counters in P2 |
| REV-12 | P1-04 HAS contains duplicate section 7.1 editorial text | EDITORIAL — clean on next P1-04 document revision |

**Review disposition:** Valid V0 architecture draft and Python-backed integration; safe to develop P2 MAS with open decisions tracked. **Not P1 HAS sign-off for physical timing/RTL**.

## 7. Open issues and P2 owners

| Issue | Priority | Proposed decision to be frozen in MAS | Verification gate |
|---|---|---|---|
| PERF-01 | High | Choose variable valid-K compute count vs fixed 64-slot tail; specify feeder `compute_done` timing | RTL cycle tests at K=1,9,63,64,65,1352 |
| PERF-02 | High | Freeze Cheshire `Cfg`, AXI width/clock and legal page-split/burst/response behavior | AXI BFM random stalls, RRESP/BRESP injection |
| PERF-03 | High | Define synchronous SRAM read/write latency, port count, collision behavior; C collector throughput | RTL SRAM scoreboard and wavefront output ordering |
| PERF-04 | Critical | Reset/abort while AXI outstanding; quiesce/drain state; avoid false DONE | Reset/fault during READ_A, READ_B, WRITE_C under backpressure |
| PERF-05 | High | Freeze CSR addresses/bits, irq polarity/W1C races, address enforcement and CPU cache policy | Regbus/SoC driver tests |
| PERF-06 | Medium | Add at least cycle, DMA byte, memory-stall counters; 64-bit snapshot strategy | HW counter agreement with AXI and reference cycle events |
| PERF-07 | Medium | Confirm action-count cap and counter widths without storing a full 65k-entry hardware plan | Formal/RTL job limit and counter overflow tests |
| PERF-08 | Medium | Budget CPU pack/unpack, cache maintenance, full CNN inference latency | Bare-metal runtime measurements |
| PERF-09 | High | Choose FPGA platform and memory implementation (BRAM vs ASIC SRAM macro adapters) | Synthesis, timing, resource report |
| PERF-10 | Low | Remove duplicate P1-04 section 7.1 on the next editorial revision | Markdown lint/review |

### MAX_ACTIONS caveat

R1 controller accepts a request only if `1≤M≤1024`, `1≤N≤256`, `1≤K≤4096`, **and** `T×(3Q+2)≤65,536`. The extreme combination `(1024,256,4096)` would need 4096×194=794,624 stage actions and is correctly **rejected by the current Python controller**. P2 must define the hardware loop counters/state and driver-visible reject policy; do not promise all independent maxima simultaneously. [P1-04 R1]

## 8. Handoff checklist P1 → P2

- [x] System architecture: CPU/Cheshire/Regbus/AXI/NPU/IRQ boundary documented (P1-01).
- [x] Compute numerical reference and drained chunk schedule (P1-02 R1).
- [x] Fixed padded tensor DMA layout and addressed DDR scoreboard (P1-03 R1).
- [x] CSR/FSM/IRQ event-level reference, Conv2D full job (P1-04 R1).
- [x] Performance equations, cycle/traffic CSV, independent cross-stage checks (this P1-05 R0).
- [ ] Decide K tail hardware issue (PERF-01).
- [ ] Confirm Cheshire configuration/FPGA/AXI/clock/scratchpad memory type (PERF-02/03/09).
- [ ] Close reset/abort/drain contract and physical DMA address policy (PERF-04/05).
- [ ] Freeze register ABI, performance counters, action loop widths (PERF-05/06/07).
- [ ] RTL/VP/FPGA performance and functional validations (future gates; never claimed here).

**P2 authorization recommendation:** Proceed with P2 MAS **as an architecture draft**, but keep open issues explicit; sign off timing/FPGA objectives only after target-specific implementation and measurements.

## 9. Traceability and technical references

### Internal project artifacts (source of proposed baseline)

- [P0] `p0/requirements/NPU_SoC_P0_V0_BASELINE.md` — accepted V0 scope, INT8×INT8→INT32 raw C, MLP/CNN CPU fallback.
- [P1-01] `p1/01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md` — Cheshire attachment, control/data/IRQ.
- [P1-02 R1] `p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md`, `systolic_reference.py` — `ideal_cycles`, valid INT8 arithmetic.
- [P1-03 R1] `p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md`, `scratchpad_dma_reference.py` — tile layout and `dma_plan/bursts`.
- [P1-04 R1] `p1/04_control_csr_integration/P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md`, `controller_reference.py` — register/control/limits.

### External primary sources (do not confuse with proposed NPU details)

- [S1] Cheshire Architecture, official PULP: https://pulp-platform.github.io/cheshire/um/arch/ — configurable AXI and 32-bit Regbus.
- [S2] Arm AMBA AXI spec (IHI 0022): https://developer.arm.com/documentation/ihi0022/latest — AXI transaction/burst/response semantics, 4KiB burst rule. See also official Arm discussion: https://community.arm.com/forums/f/architectures-and-processors-forum/8554/axi-4-burst-boundary
- [S3] Gemmini RTL project, UC Berkeley: https://github.com/ucb-bar/gemmini — systolic/scratchpad/DMA design reference, NOT a source for V0 numerical cycle estimates.

All numerical data in this document is **derived from internal baseline assumptions** and reproduced with the included Python model; no external source claims these are real Cheshire/FPGA performance figures.
