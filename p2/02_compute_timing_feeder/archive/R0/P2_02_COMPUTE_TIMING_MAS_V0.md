# P2-02 — Compute Timing, Operand Feeder and SRAM Interface MAS (NPU V0)

**Document ID:** `NPU-P2-02-V0-R0`  
**Status:** Proposed MAS / software cycle model; **not** RTL sign-off  
**Upstream:** P0 V0, P1-02 R1, P1-03 R1, P1-04 R1, P1-05 R0; P2-01 ABI 1.0 treated as immutable.  
**Ownership:** Compute Engine and scratchpad datapath microarchitecture. No change to CSR offsets/bitfields.

## 1. Scope

This MAS makes the cycle contract explicit for the **8×8 output-stationary INT8 GEMM PE array**, using **K_TILE=64** packed operands and signed **INT32** PE-local accumulators. Its main outputs are `compute_done` and a 256-byte packed C tile. Any bias, ReLU, pool or requantization remains CPU/software.

No SystemC/RTL/physical SRAM timing was measured. The Python model is a **cycle-stepped compute model** with idealized registered PE hops and no AXI/DMA cycle timing.

## 2. Compute block diagram

```mermaid
flowchart TB
  CTL["Stage Controller from P2-01 / P2-04"]
  A["A SRAM 512 B\n64 x 64-bit, sync-read 1 cycle"]
  B["B SRAM 512 B\n64 x 64-bit, sync-read 1 cycle"]
  FEED["64-bit Operand Feeder\nA/B lane skew + K/M/N valid"]
  PE["8 x 8 Registered Systolic Mesh\nINT8 x INT8 -> INT32 PE local accum"]
  COL["C Collector\n1 x 64-bit write / cycle"]
  C["C Buffer 256 B\n32 x 64-bit"]
  A --> FEED
  B --> FEED
  FEED --> PE --> COL --> C
  CTL -. "start / clear / chunk / clock-enable" .-> FEED
  CTL -. "compute_done" .-> PE
```

## 3. Proposed module partition

| RTL block | Main interface concept | Description |
|---|---|---|
| `npu_operand_sram` ×2 | `rd_en`, `rd_addr[5:0]`, `rd_data[63:0]`, write interface | Distinct A and B 512 B buffers; each produces one 8-lane word per enabled cycle |
| `npu_operand_feeder` | A/B read word + valid, tile lane masks, `valid_k`, `ce` | Issues valid K words, aligns feeder lane `i` of A by `i`, lane `j` of B by `j` |
| `npu_pe` ×64 | signed INT8 A/B in/forward, lane valid, accum_clear, CE | Signed multiply, sign-extend, INT32 accumulate and registered A/B forwarding |
| `npu_pe_array` | feeder words, `compute_start`, `ce`, row/col tail masks | 8×8 mesh; separate `compute_done` after full wave drain |
| `npu_output_collector` | 64 lane INT32 PSUMs; 64-bit C write interface | Captures each PE accumulator once after final K-chunk; emits all 256 packed bytes (zeros in invalid lanes) |

*All names are MAS suggestions, not extracted from an existing RTL implementation.*

## 4. Data format and local SRAM

- Packed A, B chunk: 512 bytes each = 64 rows × 8 signed bytes; `A[kk, i]`, `B[kk, j]` with 8 fixed lanes per K step.
- Each SRAM has **one 64-bit synchronous read port**, modeled latency exactly one clock from accepted read request to available registered data; DDR loading occurs only during separate `LOAD` stage (no read/write collision in V0).
- A and B can both deliver one independent 64-bit word per clock; memory contents need not be reset. Their **validity** is established by completed DMA LOAD, not by SRAM contents after reset.
- C has 256 bytes = 32 × 64-bit words; output collector emits 2 signed little-endian INT32 entries per 64-bit word. Writes to all 32 words are required, including zero padding.
- **No double buffer or overlap** of DMA load, compute, collect and store in V0. SRAM port/tech adapter is left to P4.

## 5. Validity and cycle timing

For tile `(m0,n0)` and a given K chunk beginning `k0`, define:

```text
valid_rows = min(8, M-m0)
valid_cols = min(8, N-n0)
valid_k    = min(64, K-k0)
mac_enable(i,j,k) = (i<valid_rows) && (j<valid_cols) && (k<valid_k)
```

The feeder reads only `valid_k` words in the last chunk (as opposed to all 64), **even though the DDR packed buffers are 512 bytes each**. This is the **variable valid-K** timing policy chosen for MAS R0. All invalid M/N lanes are masked at the PE, and dirty physical padding must not contribute to an output.

Each output tile:

1. **CLEAR**: one ideal modeled cycle resets the 64 INT32 local accumulators.
2. For each K chunk, **PRIME** one SRAM read-latency cycle, then **WAVE** `valid_k + 14` compute clocks for 8×8 registered mesh. The 14 is 2×(8−1) to let the last A/B operands propagate to the last PE. PE accumulator registers **do not clear** between chunks.
3. On the last chunk, **COLLECT** all 64 INT32 lanes through a 64-bit port in 32 ideal cycles. Lanes outside the logical tile are written as INT32 zero.
4. `compute_done` goes high only after wave drain; `collect_done` only after the last collector SRAM write has committed. The subsequent `WRITE_C` is controlled by P2-03/04; **job DONE only after final successful AXI BRESP**.

All compute pipeline stages are freezeable by **global clock-enable `ce`**. If `ce=0`, A/B feeder indices, pipeline A/B register values, MAC validity, accumulator state and SRAM outstanding read response must all remain stable; do not inject bubble MACs or duplicate operands. This model adds one stalled wall-clock cycle per specified frozen logical wave tick. Arbitrarily long or asynchronous stalls are not yet modeled by a bus BFM.

### Cycle formula, excluding DMA/controller stages

Let `T=ceil(M/8)×ceil(N/8)`, `Q=ceil(K/64)`. With no stalls, ideal internal cycles:

`C_internal = T × [1 + Q × 1 + (K + 14Q) + 32]`

= `T × [33 + K + 15Q]`.

- `1` = clear PE acc once per output tile;
- `Q` = SRAM prime per chunk;
- `K+14Q` = old P1-02 wave model (variable valid-K);
- `32` = packed C collector.

Example `M=1,N=10,K=1352`: `T=2,Q=22`; internal cycles = **3,430** (P1-02 wave-only 3,320, plus 44 SRAM prime + 2 clears + 64 output collect). **Not total NPU job latency.** Add DMA/CSR/AXI/IRQ and any stalls. The P1-05 serialized lower bound of 9,080 cycles would become **at least 9,126 idealized cycles** with SRAM-prime and accumulator-clear costs, assuming its same ideal DMA/collector assumptions and no extra control overhead.

Example `M=676,N=8,K=9`: `T=85,Q=1`; internal cycles = **4,845** under the variable valid-K rule.

## 6. Handshake with P2-01 and P2-04

`P2-01` already defines ABI 1.0 and 25 CSRs according to project status; their exact JSON register schema is **not included in this handoff**. This MAS therefore only declares a **stage-level internal protocol**. Its wiring adapter must obey the real P2-01 generated schema/header; no offsets, access masks, reset bits or IRQ semantics are redefined here.

| Signal concept | Producer → consumer | Transfer rule |
|---|---|---|
| `tile_start` | Controller → Compute | Valid for one accepted cycle; clear local PE accumulators |
| `chunk_start` | Controller → Feeder | Only if A and B LOADs fully complete and PE not busy |
| `valid_rows`, `valid_cols`, `valid_k` | Controller → Compute | Latched at chunk_start; no changing until chunk_done |
| `compute_busy` | Compute → Controller | High from accepted chunk_start until full wave drain |
| `compute_done` | Compute → Controller | Completion after last wave tick, no pending PE wave |
| `collect_start` | Controller → Collector | Only after **final** K chunk's compute_done |
| `collect_done` | Collector → Controller | Last 64-bit packed C SRAM word written successfully |
| `stall` / `ce` | SRAM/feeder flow-control → Compute | All pipelined data/valid/index registers freeze together |

**Draft atomicity rule:** change `valid_*`, operand addresses and `tile_start` only when Compute stage idle; on error/reset/abort while busy, controller must prevent new work and quiesce existing SRAM/PE activity consistently. Real AXI outstanding drain is P2-03/04 and P4 RTL scope.

## 7. Tests and acceptance

| ID | Required test | Status |
|---|---|---|
| MAS-02-01 | INT8 extremes and INT32 exact output, K up to 4096 | Python model PASS |
| MAS-02-02 | K tails 1/9/63/64/65/1352, no padded K MACs | Python model PASS |
| MAS-02-03 | M/N tails, 1×10 and 17×19 multi-output tiles | Python model PASS |
| MAS-02-04 | Scratchpad read one cycle after request, independent A/B 64-bit words | Python unit PASS |
| MAS-02-05 | Dirty M/N/K padding cannot alter results; C padding zero | Python unit PASS |
| MAS-02-06 | Stall freezes wavefront; result unchanged, cycle count increased | Python unit PASS |
| MAS-02-07 | Output accumulator persists across K chunks | Python unit PASS |
| MAS-02-08 | Arithmetic and packed operands agree with P1-02/P1-03 R1 | Python integration PASS using prior artifacts |
| MAS-02-09 | Actual clock enable, SRAM latency, read/write collision, RAM mapping | **Pending P4 RTL** |
| MAS-02-10 | Real Regbus, AXI, interrupt, reset, timing, backpressure | **Pending P2-03/04 and P4** |

## 8. Open items before RTL freeze

1. Verify exact ABI command-valid signal names and reset semantics against **P2-01 schema** in project. Never infer them from 25-register count alone.
2. Decide physical RAM primitive and `rd_en`-to-`rvalid` implementation; if physical read latency exceeds 1, update model/cycle budget.
3. Define mid-compute errors and global `ce` in RTL, including multi-cycle backpressure and no duplicate MAC under stall.
4. Clarify counter widths (`k_idx` 6 bits for each tile word, chunk_idx 6 bits for K≤4096, physical absolute K index 12 bits for 0..4095), `tile_idx` width and reset sequencing.
5. Build SystemVerilog testbench for reset, valid-only K-tail, signed multiply, stall and SRAM data stability; do not claim Python tests verify RTL timing.

## 9. References

- [Internal P0] `p0/requirements/NPU_SoC_P0_V0_BASELINE.md` — V0 numeric contract and scope.
- [Internal P1-02 R1] `p1/02_pe_array_dataflow/systolic_reference.py` — 8×8 wave, `K+14` drain and K chunks.
- [Internal P1-03 R1] `p1/03_scratchpad_dma/scratchpad_dma_reference.py` — packed buffer layout and M/N/K validity.
- [Internal P1-04 R1] `p1/04_control_csr_integration/` — action ordering and error/reset behavior.
- [Internal P1-05] `p1/05_performance_has_review/P2_HANDOFF_DECISIONS.md` — MAS stage gates and open issues.
- [External design reference] [UC Berkeley Gemmini](https://github.com/ucb-bar/gemmini) — scratchpad / systolic array architecture (not an RTL implementation dependency).
- [External spec] [Arm AMBA AXI](https://developer.arm.com/documentation/ihi0022/latest) — DMA bus protocol (not simulated here).

**Source distinction:** Each concrete width, latency, state, count and signal name in this document is a **project MAS proposal** unless identified as a previous internal contract. They are **not claims about the actual Cheshire or Gemmini implementation**.
