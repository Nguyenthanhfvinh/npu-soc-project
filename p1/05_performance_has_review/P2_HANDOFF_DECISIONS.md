# P1-05 → P2 MAS Handoff (NPU V0)

**Status:** Proposed constraints for P2 authoring. Not an approved final hardware ABI.

## Functional invariants inherited by this draft (from P0 and P1 R1 models)

1. Accelerator computes only GEMM: signed INT8 A/B, signed INT32 C, with `K<=4096` and no inline bias/postprocessing.
2. Array baseline 8×8 output-stationary, 64 local INT32 accumulators. Reset accumulators **once per output tile**; preserve across K chunks.
3. V0 scheduler serializes `READ_A, READ_B, COMPUTE` per chunk, then `COLLECT, WRITE_C` per output tile.
4. DDR buffers use fixed-size packed tiles: `A_chunk=B_chunk=512 B`, `C_tile=256 B`, `K_TILE=64`, little-endian INT32.
5. Tail masks M/N/K are mandatory even with dirty padding. Logical C after CPU unpack contains **only M×N** values; packed C stores zeros in padding lanes.
6. NPU receives control over CSR/Regbus and issues its own AXI4 memory requests. DONE only after final successful write response and required local state drain. Incorrect writes do not count as inference success.
7. CPU performs im2col, bias, ReLU, requantization, pooling and fallback as required for MLP/CNN.

## P2 MAS order and completion gates

| P2 increment | Design scope | Gate before accepting RTL spec |
|---|---|---|
| P2-01 | Interfaces and register ABI: widths, offsets, access type, IRQ, memory map | CSR table + reset/busy/clear sequences executable |
| P2-02 | Compute PE/feeder timing, tail policy, SRAM port semantics | Cycle-accurate behavioral schedule matches reference |
| P2-03 | DMA read/write engines; AXI bursts, 4KiB crossing, responses | BFM random stalls and error injection spec |
| P2-04 | Controller FSM and stage-to-stage completion, reset/abort | Fault/reset no ghost DONE, no unexpected new writes |
| P2-05 | Integration, performance counters and test plan | RISC-V software ABI + VP/RTL traceable tests |

## Decisions that must be explicit in P2, not silently inferred

- **P2-D01 Tail compute**: Stop feeder after valid K vs fixed K_TILE steps. Performance rows for both exist in `P1_05_PERFORMANCE_HAS_REVIEW_V0.md`.
- **P2-D02 SRAM**: whether buffer is synchronous read 1-cycle, dual-bank availability, collector 64-bit throughput, read-after-write behavior, reset contents.
- **P2-D03 AXI**: Actual Cheshire Cfg width/clock/ID/address, max burst, outstanding transfer credits, stalls, RRESP/BRESP error/timeout.
- **P2-D04 CSR**: Regbus response timing, partial writes, access protection, W1C simultaneous set/clear priority, 64-bit address programming atomicity.
- **P2-D05 Reset**: Drain outstanding AXI traffic and prevent further requests. Partial C output after a fault is invalid; driver must not treat it as completed data.
- **P2-D06 Hardware job loops**: `MAX_ACTIONS=65,536` in Python is not a hardware queue depth; determine counter widths and whether stage count remains software-visible.
- **P2-D07 Perf counters**: propose `TOTAL_CYCLES`, `DMA_BYTES`, `MEM_STALL_CYCLES`, `COMPUTE_ACTIVE_CYCLES`, and atomic/captured readback (scope subject to area).
- **P2-D08 SoC**: Physical DMA address validation, CPU cache maintenance, IRQ routing, FPGA board and external memory controller.

The [R1 performance review](P1_05_PERFORMANCE_HAS_REVIEW_V0.md) includes the selected batch-1 MLP FC(784,128)/FC(128,10) and CNN Conv/FC workloads. Their ideal NPU-stage totals exclude CPU fallback, packing, cache work and physical bus overhead; P2 and runtime verification must retain those costs separately.

## Exit criteria

The MAS must eliminate ambiguity for: every ready/valid handshake, legal address and shape, INT8×INT8 product/INT32 accumulator, DDR output bytes, error/reset state, and software driver-visible register behavior. Python events alone are not evidence of hardware compliance.
