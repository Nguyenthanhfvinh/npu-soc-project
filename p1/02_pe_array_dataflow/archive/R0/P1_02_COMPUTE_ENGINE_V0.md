# P1-02 — Compute Engine Hardware Architecture Specification (HAS)

**Project:** Configurable RISC-V Tensor NPU SoC · **Version:** V0 · **Revision:** R0  
**Status:** Architecture draft for P1 review; not RTL or FPGA validated.  
**Parent documents:** `NPU_SoC_P0_V0_BASELINE.md`; `P1_01_SYSTEM_ARCHITECTURE_V0.md`.

## 1. Scope and numerical contract

The Compute Engine accepts one signed-INT8 GEMM request at a time and computes **C[M,N] = A[M,K] × B[K,N]**. A and B are logically contiguous row-major signed INT8 matrices; C is a signed INT32 matrix. No bias, ReLU, requantization, native Conv2D, FP16 or BF16 is performed in hardware V0. All unsupported operators are delegated to CPU software.

- V0 system request limit: `1 ≤ K ≤ 4096` (from P0). M/N maxima, physical buffer limits and software packing are not yet fixed.
- Products are **exact signed 16-bit** (`INT8 × INT8`), sign-extended and summed into signed INT32. Accepted requests must produce bit-exact mathematical integer results.
- For signed INT8, `|a*b| ≤ 16384`, so under `K ≤ 4096`, `|C[i,j]| ≤ 67,108,864`, safely inside INT32. This is a project-specific bound, **not an unbounded INT32 guarantee**.
- Outputs are raw signed INT32; accumulator shall not round, saturate or truncate during accepted requests.

## 2. Block diagram

```mermaid
flowchart TB
  A[A Tile Buffer: INT8] --> FEED[Operand Feeder / Skew / Valid Mask]
  B[B Tile Buffer: INT8] --> FEED
  CTRL[Tile / Compute Controller] -.-> FEED
  CTRL -.-> MESH
  CTRL -.-> COLLECT
  FEED --> MESH[8 × 8 Registered Output-Stationary PE Mesh]
  MESH --- ACC[64 × INT32 Accumulator Registers - one per PE]
  ACC --> COLLECT[Output Collector / Tile Drain]
  COLLECT --> OUT[Output Buffer: INT32 Tiles]
```

`ACC` is **physically part of each PE** in the proposed output-stationary design; drawn separately for clarity. DMA/DDR belong to P1-03 and are omitted here.

## 3. One processing element (PE)

Each PE `(i,j)` contains (a) 8-bit signed A register and valid, (b) 8-bit signed B register and valid, (c) 8×8 signed multiplier producing 16-bit signed product, and (d) local 32-bit signed accumulator register.

- When `clear_acc=1`, set `acc[i,j] = 0` at the beginning of a **new output tile**.
- On a cycle with correctly paired A and B and `valid=1`, do `acc_next = acc + sign_extend_32(a*b)`.
- Forward A toward increasing column `j` and B toward increasing row `i` through one registered hop per cycle.
- If either operand is invalid, do **not** update accumulator. Mask unused M/N tails; padding zeros must never create spurious writes.
- On K-chunk boundaries, preserve local accumulators (`keep_acc`) so an output tile is emitted only after **all** of K has been processed.
- For V0, stall/credit implementation is to be specified in MAS; the initial array executes only when required input streams can be supplied correctly, rather than silently dropping samples.

## 4. Output-stationary systolic schedule

- A elements enter on the **left**, moving horizontally right; B elements enter at the **top**, moving vertically down.
- **Output-stationary:** every valid PE `(i,j)` retains `C[i,j]` in its local INT32 accumulator, rather than streaming partial sums out during computation.
- To align matching operands for product index `k`, inject row `i`'s A item at feeder cycle `t=k+i`, and column `j`'s B item at `t=k+j`. After `j` and `i` registered hops, both reach PE `(i,j)` at `t=k+i+j`.
- For a **full 8×8** output tile and a contiguous K stream with one registered hop per cycle, final MAC arrives at zero-based cycle `t=K+13`. This is **K+14 active cycles** including fill/drain (no extra result readout, DMA or stalls). Pipeline changes may alter it.
- For 8×8, K=64: `64×64=4096 MAC`, ideal compute-wave cycles `64+14=78`; ideal MAC-slot utilization `4096/(64×78)=82.05%`, even before memory/control overhead.
- **Partial tails:** valid-mask invalid output rows/columns and do not write padding lanes. Early-completion optimization for smaller physical tile sizes is optional, **not a V0 requirement**.

## 5. Tile control and K chunks

For M>N>8 or local-memory-limited K, the controller iterates output tiles `(m0,n0)` with up to eight rows and eight columns, and covers the reduction dimension by chunks:

1. `TILE_BEGIN`: select output tile, `clear_acc` for all PE lanes, load A/B chunk into local buffers.
2. `K_CHUNK_RUN`: stream properly skewed A/B through the mesh and accumulate into the same local INT32 registers.
3. `CHUNK_DRAIN`: allow the final operands to traverse the full mesh; **do not** reset accumulator.
4. For remaining K chunks repeat Load → Run → Drain with `keep_acc=1`.
5. `TILE_DONE`: collect only active `(m,n)` INT32 values and stage one output tile for DMA writeback.
6. Repeat for all output tiles. NPU job can assert DONE only after all output stores complete at AXI boundary (P1-01).

**V0 scheduling preference:** no automatic load/compute/store overlap; it is intentionally serialized until baseline control and memory access have been verified. Double buffering is a later optimization.

**K_TILE** is an internal buffer/scheduling parameter, **not** the public request's K bound. An initial study value is `K_TILE=64`, but actual K_TILE and bank count will be decided in P1-03.

## 6. Preliminary memory and compute requirements (derived estimates)

| Item | Derivation | Value / interpretation |
|---|---|---|
| PE count | `8×8` | 64, baseline only |
| Product width | signed INT8×INT8 | signed 16 bits |
| Local accumulators | `64×32` | 2,048 bits = 256 bytes of accumulator storage (excluding routing and flags) |
| A+B boundary operands | 8 A bytes + 8 B bytes per active steady-state cycle | 16 bytes per cycle, **local feeder requirement** |
| Local operand bandwidth at assumed 100 MHz | `16×100e6` | 1.6 GB/s, **not DDR bandwidth** |
| Peak MACs at assumed 100 MHz | `64×100e6` | 6.4 GMAC/s **ideal peak**, not measured throughput |
| Full output tile | `8×8×4` | 256 bytes INT32 |
| One A/B K chunk (each) for `K_TILE=64` | `8×64×1` | 512 bytes A and 512 bytes B, without skew FIFO metadata |
| Full-tile K=64, ideal wavefront | `64+8+8-2` | 78 cycles excluding DMA / buffering / result extraction |

**Critical distinction:** 1.6 GB/s is the internal bandwidth into the feeder when eight A and eight B lanes are supplied per cycle. System DDR bandwidth can be lower due to reuse of A/B across output tiles, but cannot be inferred from this number alone. Scratchpad banking and packing must make those lanes available without conflicts.

## 7. PE array alternatives for P1 tradeoff

Assuming same 100 MHz clock and one useful MAC per PE per fully active cycle (not FPGA measurements):

| Array | PE | Peak GMAC/s | A+B input at boundary |
|---|---:|---:|---:|
| 4×4 | 16 | 1.6 | 8 B/cycle |
| **8×8** | **64** | **6.4** | **16 B/cycle** |
| 16×16 | 256 | 25.6 | 32 B/cycle |

For M=1, only **one PE row** can be useful per N tile in this output-stationary mapping. For N=10 across two 8-wide output tiles, the ideal average *spatial* utilization (ignoring time overhead) is `10/(2×64) = 7.8125%`; that is **not** an end-to-end speedup prediction. The array choice is **provisional** until benchmark sizes, timing, area and memory study.

### Array-size tradeoff for a skinny layer (illustrative only)

For `M=1, N=10, K=1352`, with serialized output tiles, padded array lanes and the **same idealized K+D+D−2 cycles** per full D×D tile (no DMA/setup/collect costs):

| Array D×D | Output tiles | Compute-wave cycles | Ideal useful MAC-slot fraction |
|---|---:|---:|---:|
| 4×4 | 3 | 4,074 | ~20.74% |
| 8×8 | 2 | 2,732 | ~7.73% |
| 16×16 | 1 | 1,382 | ~3.82% |

This illustrates why **PE utilization and latency are different metrics**: the 16×16 array wastes more PE slots but can have fewer theoretical execution cycles. Hardware area and realistic memory/setup costs are still unknown.

## 8. Verification requirements and traceability

| ID | Test | PASS rule |
|---|---|---|
| P1-02-T01 | One PE: signed negative/extreme values | Each exact signed product and accumulated result matches reference |
| P1-02-T02 | 8×8 full tile: K=1, K=64 | All 64 INT32 results bit-exact |
| P1-02-T03 | Tail rows/cols: 1×10, 3×5 | Only valid output lanes written; no padded lanes in C |
| P1-02-T04 | Split K into multiple chunks | Accumulator survives K boundaries; same result as no split |
| P1-02-T05 | Initial input skew + drain | Correct operand pairing and no lost/duplicated MAC |
| P1-02-T06 | Reset / START while busy / invalid request | Deterministic reject/recovery policy; no stale partial sums |
| P1-02-T07 | Systolic throughput measurement | Report compute-only and full system cycles separately |

Mapping: `P0-CMP-001` → PE signed MAC; `P0-CMP-002` → tiling/masks; `P0-PERF-001` → cycle/MAC counters; `P0-MEM-001` → operand feeders/output staging to P1-03.

## 9. Items to carry to P1-03 (not frozen in P1-02)

1. Actual A/B memory bank count, read-port widths and skew FIFOs.
2. Buffer size and K_TILE selection; possible overlap/double-buffering.
3. Choice of **registered hops** and pipeline timing after synthesis, signed multiplier implementation in FPGA versus ASIC.
4. Physical means to extract accumulator values after tile completion.
5. Output writeback layout, DMA burst alignment, and packing overhead.
6. Whether a smaller array (4×4) or larger array (16×16) is preferable for realistic MLP/CNN shapes.

## 10. Authoritative references and attribution

- **[S1]** UC Berkeley Gemmini architecture: systolic array, output-stationary vs weight-stationary, scratchpad and accumulator, input skew: https://github.com/ucb-bar/gemmini
- **[S2]** ONNX `MatMulInteger`: 8-bit inputs and INT32 output: https://onnx.ai/onnx/operators/onnx__MatMulInteger.html
- **[S3]** Project baseline: `NPU_SoC_P0_V0_BASELINE.md`, locally provided earlier in this conversation.
- **[S4]** P1-01 parent architecture: `P1_01_SYSTEM_ARCHITECTURE_V0.md`, locally provided earlier in this conversation.

**Attribution:** choices including 8×8 array, registered output-stationary schedule, serialized chunk execution and test gates are **project design proposals**, not claims that Cheshire/Gemmini already implement the custom NPU. All cycle/bandwidth figures are derived from stated simplified assumptions, not RTL simulation, synthesis or FPGA measurements.
