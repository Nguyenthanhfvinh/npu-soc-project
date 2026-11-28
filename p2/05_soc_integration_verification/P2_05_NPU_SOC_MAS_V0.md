# P2-05 — NPU SoC Consolidated MAS V0

Document ID: `NPU-P2-05-MAS-V0-R0`. Date: 2026-10-18. Status: internal handoff candidate; Python evidence recorded separately. No RTL, physical timing or owner approval is implied.

## 1. Authority and scope

The [P0 V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) owns system requirements. [P1 handoff](../../p1/05_performance_has_review/P2_HANDOFF_DECISIONS.md) supplies P2-D01…D08. Installed P2-01 JSON owns ABI offsets, bits, errors and limits; P2-02 R1 owns compute edges, P2-03 R1 owns DMA, P2-04 R1/live binding owns stage acceptance/reset. This document consolidates those contracts without changing arithmetic, ABI or earlier source. Any future conflict must be resolved in the originating contract and its regression, not silently in a new wrapper.

V0 is signed INT8, zero-point zero GEMM `C=A*B`, exact raw signed INT32. CPU software owns packing/unpacking, im2col, bias, activation, pooling, requantization and fallback. No native convolution, fused postprocessing, framework compatibility or trained-network accuracy is established. Older P0-R1 reference uses K<=2048/fused output and is not the golden for V0; current numerical oracles are installed P1-02/03 R1. A SystemC/TLM VP and complete MLP/CNN runtime remain future P3/P6 work.

## 2. Module boundaries

The editable [diagram](diagrams/P2_05_NPU_SOC.mmd) matches this block. Boxes describe logical responsibilities, not instantiated RTL.

```mermaid
flowchart TB
    SW["CVA6 bare-metal runtime / cache / IRQ: planned"] --> BUS["Cheshire Regbus bridge: platform gate OPEN"]
    BUS --> CSR["P2-01 ABI 1.0 / 25 CSRs"]
    CSR --> FSM["P2-04 stage owner / reset / FAULT_HOLD"]
    FSM --> DMA["P2-03 AXI DMA / one burst / independent AW-W"]
    FSM --> COMPUTE["P2-02 PRIME / skew / 8x8 INT8 MAC"]
    DMA <-->|"AXI logical 64-bit profile"| RAM["System RAM / DDR: behavioral image; physical gate OPEN"]
    DMA --> AB["A 512 B + B 512 B / valid after full stage"]
    AB --> COMPUTE
    COMPUTE --> ACC["64 local INT32 accumulators"]
    ACC --> COL["Collector 32 x 64b / C buffer 256 B"]
    COL --> DMA
    DMA -->|"engine completion / safe drain or protocol fault"| FSM
    FSM -->|"terminal events / existing FAULT_HOLD projection"| CSR
    CSR --> IRQ["Level IRQ; actual route OPEN"]
    IRQ --> SW
    ISO["Platform isolation / outstanding recovery: OPEN"] -.-> FSM
```

| Boundary | Selected contract | Implementation/evidence limit |
|---|---|---|
| CPU → CSR | [P2-01](../01_register_abi_interfaces/P2_01_REGISTER_ABI_INTERFACES_V0.md), zero-wait Regbus, 32-bit full-word writes, 256-byte window | CSR base, host bridge and device ordering unassigned |
| CSR → stage owner | Atomic START snapshot, one job; immutable active config | Live adapter keeps actual CSR as checked ABI view; P2-04 owns issue |
| Controller → engines | One offered/owned stage; stable VALID and payload until acceptance; completion after acceptance | P2-01 cmd/done RTL backpressure remains unimplemented |
| DMA ↔ RAM | [P2-03](../03_axi_dma/P2_03_AXI_DMA_MAS_V0.md), logical 64-bit profile, one burst at a time | No physical Cheshire width/ID/clock assertion |
| A/B → compute | [P2-02](../02_compute_timing_feeder/P2_02_COMPUTE_TIMING_MAS_V0.md), separate 64x64b buffers, synchronous enabled-edge read | RAM macro/wrapper and collision behavior require RTL checks |
| Compute → C | 64 INT32 accumulators; 32 packed 64-bit collector writes | Python collector is a batch function; no physical 32-edge proof |
| Terminal → CPU | Existing level IRQ, W1C, reset/drain semantics | No RISC-V execution, cache visibility or IRQ-route proof |

## 3. Numeric, packing and bounds

Array is 8x8 output-stationary, `K_TILE=64`. Signed products extend into INT32 sums, with no saturation/wrap for legal operands: `4096*16384=67,108,864`. Accumulators clear exactly once per output tile, at first READ_A, then persist across K chunks. M/N/K tail masks reject dirty padding. Packed C padding is zero.

For `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, flattened output tiles use M outer/N inner. A/B each occupy `T*Q*512` bytes, including replicated tile data; C occupies `T*256`. A word stores eight signed row lanes A[k,row] or column lanes B[k,col]. C stores row-major signed little-endian INT32 pairs per 64-bit word. CPU logical row-major matrices must be explicitly packed; the DMA does not accept arbitrary row-major tensor strides.

Controller jobs enforce M=1..1024, N=1..256, K=1..4096 and `T*(3Q+2)<=65536`. Dimension maxima alone do not guarantee a legal job. Whole packed A/B/C spans must be 8-byte aligned, nonoverflowing, nonoverlapping and inside configured DMA RAM regions/address width; no upper-bit truncation. Software is a trusted bare-metal caller, not an IOMMU isolation domain.

## 4. Sequencing and wire interfaces

For each tile, execute `(READ_A, READ_B, COMPUTE)` for each chunk, then `COLLECT, WRITE_C`. Actions are generated from counters, not stored in a 65,536-entry queue. ACTION_INDEX/COUNT remain 32-bit and can represent completed index 65,536. JOB_COUNT wraps modulo 2^32 and is not a unique physical transaction identifier.

| Stage | Code | Address/bytes on wire | Successful completion |
|---|---:|---|---|
| READ_A | 0 | A_BASE+(tile*Q+chunk)*512 / 512 | All beats accepted and complete valid buffer committed |
| READ_B | 1 | B_BASE+(tile*Q+chunk)*512 / 512 | Same, B buffer |
| COMPUTE | 2 | 0 / 0 | PRIME and valid-K wave fully drained |
| COLLECT | 3 | 0 / 256 | Word 31 committed; padding zero |
| WRITE_C | 4 | C_BASE+tile*256 / 256 | Last successful B handshake, not WLAST alone |

Use the actual [stage descriptor](../01_register_abi_interfaces/stage_interface.py): kind3b; job_id/tile/chunk32b; addr64b; byte_count16b; m_valid/n_valid4b; k_valid7b; clear_acc/last_k1b. Valid lanes are 1..8, valid K 1..64. COLLECT/WRITE_C have unused chunk/k/last_k=0; COMPUTE/COLLECT addr=0. Python P1 action -1 sentinels must not leak onto wires. `clear_acc` is true only on READ_A chunk0.

Command and completion payloads hold through backpressure and are consumed once; no same-edge acceptance/completion. No next stage before the current successful completion, no overlap between load/compute/collect/store, no double buffering. Python epoch/object identity prevents stale callbacks in the harness; RTL needs actual ownership gating or a proven equivalent, never an invented AXI tag.

## 5. Timing and memory ownership

COMPUTE uses valid-K, one enabled PRIME edge, then `k_valid+14` enabled WAVE edges with row/column skew and registered mesh. CE=0 holds RAM request/response, skew, PE forwarding/valid and accumulator state together. Choosing a RAM unable to hold requires an equivalent response-retention adapter and new verification.

DMA uses INCR, AxSIZE=3, AxLEN=beats-1, 1..16 beats, WSTRB=0xff, no 4KiB crossing, no read/write overlap. AW and W progress independently and either may handshake first. Retain each channel's VALID/payload when stalled. A burst completes after its final legal R/RLAST or B response. Logical width conversion and physical ID mapping are open platform decisions, not permitted silent changes to this local profile.

Scratchpad validity commits only after an entire successful read stage; failure discards the stage prefix. Compute reads those actual bytes. COLLECT produces the actual C buffer which drives WDATA; no replay of an atomic golden write. Output may already be partly changed after a fault or reset; the entire inference result is invalid and no rollback is promised.

## 6. CSR, fault and reset integration

[ABI JSON](../01_register_abi_interfaces/spec/npu_csr_abi.json) is the sole register authority: ABI1.0, 25 CSRs, errors0..9. No performance/debug CSRs are allocated in P2-05. Configuration writes only in IDLE; START snapshots all fields. Misaligned/unmapped/RO/partial-strobe/reserved-bit writes are bus errors. Legal START with an invalid job produces the existing job ERROR code, not a bus decode error.

CSR legality/readback use pre-edge state. Completion set dominates simultaneous IRQ W1C. START with final completion sees BUSY and sets rejection. IRQ mask does not erase pending events. Terminal acknowledgement preserves config/JOB_COUNT/IRQ_ENABLE/rejection; soft reset clears them after safe drain. Explicit W1C masks avoid read/modify/write.

[P2-04](../04_controller_fsm_reset/P2_04_CONTROLLER_FSM_RESET_MAS_V0.md) governs IDLE/RUN/QUIESCE/FAULT_HOLD/DONE/ERROR. Reset retains an already offered VALID until acceptance, retains its owner through drain, and suppresses subsequent stages/bursts. READ fault maps code5; WRITE fault code6; compute/collect retain7/8. Non-OKAY read response drains only the current well-formed burst. A malformed RLAST or unproven quiescence retains FAULT_HOLD ownership. Timeout, W1C, START, reset requests or an untrusted completion cannot unlock it.

The installed live adapter projects FAULT_HOLD onto existing STATUS BUSY|QUIESCE plus IRQ_ERROR/error5 or6. Persistent fault reasserts ERROR after W1C. This is a selected behavioral projection implemented with actual CSR model glue, not a new state bit or physical implementation. RTL must implement and test equivalent semantics. `report_verified_isolation(True)` is external stimulus for the existing recovery gate, not proof of fabric isolation; old diagnostic DMA remains quiesced=False. Physical recovery authority, reset-domain sequencing and outstanding accounting remain blocking platform decisions.

## 7. Software-visible lifecycle and platform contract

Future BSP/driver must: (1) validate ID/ABI/capabilities and own the submission lock; (2) allocate DMA-physical nonoverlapping packed buffers in approved RAM; (3) pack A/B, prepare C and perform BSP cache maintenance; (4) write address halves/dimensions, IRQ_ENABLE and platform device ordering before START; (5) observe STATUS/IRQ with the platform ordering rules; (6) on DONE establish DMA-to-CPU visibility before unpacking C; on ERROR record code and discard C; (7) acknowledge only handled terminal bits and wait IDLE before reuse. Cache operations must cover physical cache-line sharing risks, not just byte spans. Exact fence/cache primitives and IRQ source numbers must come from the pinned platform.

Timeout is a software liveness failure, not cancellation completion. Request soft reset and retain all buffer ownership until verified drain/isolation. Never free/reuse buffers or accept partial C while BUSY/QUIESCE/FAULT_HOLD persists. IRQ handler/polling must tolerate pending-before-enable, simultaneous W1C/new event and masked events. The existing C header is host-C11 tested; no working CVA6 driver or application runtime is delivered here.

## 8. Performance observation without ABI expansion

Preserve the existing ledger: `C_internal=T*(33+K+15Q)+compute_stall_edges`. At page-aligned bases with the P2-03 ideal responder, `C_dma=T*(136Q+34)`; reads512B cost68 and writes256B34. `C_serial=C_internal+C_dma` excludes CSR/dispatch/software, physical ports, extra DDR latency and clock-domain conversion. Non-page-aligned bases may add bursts. COLLECT is already in C_internal.

| MxNxK | Internal | DMA | Conditional serial |
|---|---:|---:|---:|
| 1x10x1352 | 3,430 | 6,052 | 9,482 |
| 676x8x9 | 4,845 | 14,450 | 19,295 |
| 32x16x128 | 1,528 | 2,448 | 3,976 |
| 64x64x64 | 7,168 | 10,880 | 18,048 |

Values come from the [P2-03 generated report](../03_axi_dma/reports/P2_03_PERF_REPORT.json). They describe GEMM stages, not end-to-end MLP/CNN or physical throughput. Do not equate harness `cycles`, enabled compute edges and `modeled_cycles`.

For future RTL monitors, define TOTAL_CYCLES from accepted valid START through terminal event (inclusive edges), READ/WRITE_BYTES as 8 per respective R/W handshake (including data of failed jobs, W may precede AW), COMPUTE_ACTIVE as enabled WAVE edges, and channel STALL counts per VALID&&!READY per channel. Parallel channel stalls must not be summed as wall-clock memory stall time; report their union separately. PRIME/clear/collector and aborted jobs need separate labels. Snapshot monitor records atomically at terminal or diagnostic stop, retain abort/fault reason, and tag clock domain. These are verification-observation definitions; on-chip counter width, area and software readout remain deferred. No claim of existing hardware instrumentation or extra CSR.

## 9. Handoff gate

[Traceability](REQUIREMENTS_TRACEABILITY.md) records Python evidence separately from RTL/SoC obligations for every P0 ID. [Decisions](INTEGRATION_DECISIONS.md) tracks all P2 handoff items and actual platform blockers. [Verification plan](VERIFICATION_PLAN.md) defines the next gates. P2-05 documentation and recorded Python regression can be complete while physical P2 sign-off remains open. No local fixture address, reset callback, MLP/CNN GEMM shape or Python PASS is evidence that the corresponding board/software requirement is complete.
