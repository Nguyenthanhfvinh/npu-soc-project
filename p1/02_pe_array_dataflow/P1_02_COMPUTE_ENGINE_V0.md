# P1-02 — Compute Engine Hardware Architecture Specification (HAS)

**Project:** Configurable RISC-V Tensor NPU SoC · **Version:** V0 · **Revision:** R1  
**Status:** Corrected P1-02 review draft (Python functional/timing model tested; not RTL or FPGA validated).  
**Parent documents:** [NPU_SoC_P0_V0_BASELINE.md](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md); [P1_01_SYSTEM_ARCHITECTURE_V0.md](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md).

## 1. Scope and numerical contract

The Compute Engine accepts one signed-INT8 GEMM request at a time and computes **C[M,N] = A[M,K] × B[K,N]**. A and B are logically contiguous row-major signed INT8 matrices; C is a signed INT32 matrix. No bias, ReLU, requantization, native Conv2D, FP16 or BF16 is performed in hardware V0. All unsupported operators are delegated to CPU software.

- V0 system request limit: `1 ≤ K ≤ 4096` (from P0). M/N maxima, physical buffer limits and software packing are not yet fixed.
- Products are **exact signed 16-bit** (`INT8 × INT8`), sign-extended and summed into signed INT32. Accepted requests must produce bit-exact mathematical integer results.
- For signed INT8, `|a*b| ≤ 16384`, so under `K ≤ 4096`, `|C[i,j]| ≤ 67,108,864`, safely inside INT32. This is a project-specific bound, **not an unbounded INT32 guarantee**.
- Outputs are raw signed INT32; accumulator shall not round, saturate or truncate during accepted requests.

## 2. Block diagram

```mermaid
%% P1-02 V0, R1: PE-array logical diagram; sequential drained K chunks
flowchart TB
    A["A Tile Buffer - signed INT8"] --> FEED["Feeder / Skew / Lane Valid"]
    B["B Tile Buffer - signed INT8"] --> FEED
    FEED --> MESH["8 x 8 Registered Systolic PE Mesh"]
    MESH --- ACC["64 INT32 Accumulators (one per PE)"]
    ACC --> COLLECT["Output Collector"]
    COLLECT --> OUT["INT32 Output Buffer"]
    CTRL["Compute/Tile Controller"] -.-> FEED
    CTRL -.-> MESH
    CTRL -.-> COLLECT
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
- For a **full 8×8** output tile and a contiguous K stream with one registered hop per cycle, final MAC arrives at zero-based cycle `t=K+13`. This is **K+14 active cycles** including fill/drain (no extra result readout, DMA or stalls). For sequential, drained K chunks, the same 14-cycle overhead is paid for **every** chunk. Pipeline changes may alter it.
- For 8×8, K=64: `64×64=4096 MAC`, ideal compute-wave cycles `64+14=78`; ideal MAC-slot utilization `4096/(64×78)=82.05%`, even before memory/control overhead.
- **Partial tails:** valid-mask invalid output rows/columns and do not write padding lanes. Early-completion optimization for smaller physical tile sizes is optional, **not a V0 requirement**.

## 5. Tile control and K chunks

For M>8, N>8, or local-memory-limited K, the controller iterates output tiles `(m0,n0)` with up to eight rows and eight columns, and covers the reduction dimension by chunks:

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

### Array-size tradeoff for a skinny layer (illustrative only, revision R1)

For `M=1, N=10, K=1352`, using serialized M/N output tiles, a physical D×D mesh and conservative **full-D drain time even for tail tiles**, distinguish the following schedules:

- **Continuous K:** one entire K stream for each output tile, `T_cont = ceil(M/D) × ceil(N/D) × [K + 2D − 2]`.
- **Sequential drained K chunks:** K processed in blocks of `K_TILE` with complete drain after **each** block while PE INT32 accumulators are preserved, `T_chunk = ceil(M/D) × ceil(N/D) × [K + ceil(K/K_TILE) × (2D − 2)]`.
- Here `K_TILE=64`, so `ceil(1352/64)=22` chunks per output tile. These are ideal **compute-wave** cycles only; DMA/load/setup/collect/stalls are excluded. They do not predict measured RTL/FPGAs cycles.

| Array D×D | M/N output tiles | Continuous K cycles | K_TILE=64 cycles | Extra drain cycles | K-chunk useful MAC-slot fraction |
|---|---:|---:|---:|---:|---:|
| 4×4 | 3 | 4,074 | 4,452 | +378 | ~18.98% |
| **8×8** | **2** | **2,732** | **3,320** | **+588** | **~6.36%** |
| 16×16 | 1 | 1,382 | 2,012 | +630 | ~2.62% |

**Useful MAC-slot fraction** is `M×N×K / (cycles×D²)`; it measures occupancy under this conservative schedule, **not** end-to-end speedup. These two cycle models are both present in `ideal_cycles` in the reference code; the cycle-stepped simulator implements the **sequentially drained chunk** schedule. The continuous-K case is analytical only.

This illustrates why **PE utilization and latency are different metrics**: a larger array may waste more slots but finish in fewer ideal cycles. Real bandwidth, controller overhead and area remain to be evaluated in P1-03/P1-05.

## 8. Verification requirements and traceability

| ID | Test | PASS rule |
|---|---|---|
| P1-02-T01 | Signed extremes, including K=4096 | **Python PASS**: exact INT32 MAC result 67,108,864 for (-128)×(-128)×4096; RTL pending |
| P1-02-T02 | 8×8 full tile: K=1, K=64 | **Python PASS**: all outputs bit-exact; RTL pending |
| P1-02-T03 | M/N tail and multiple output tiles: 1×10, 3×5, 17×19 | **Python PASS**: output tiling, valid regions and reference equality; RTL pending |
| P1-02-T04 | K split into sequential drained chunks | **Python PASS**: accumulator persists across chunks; RTL pending |
| P1-02-T05 | Input skew + registered-hop drain schedule | **Python PASS**: functional pairing and ideal cycle count; RTL timing pending |
| P1-02-T06a | Invalid numeric request (float, out-of-range INT8, K>4096, invalid shape/config) | **Python PASS**: raises `ValueError` even with `python -O` |
| P1-02-T06b | CSR START while BUSY, reset/abort/error recovery | **DEFERRED**: no CSR/FSM/AXI model in this Python module; P2/P3/P4 gate |
| P1-02-T07a | Ideal continuous-K vs drained-K compute-wave cycle counts | **Python PASS**: analytical and cycle-stepped models agree for drained-K tests |
| P1-02-T07b | Full-system performance (DMA, stall, setup, writeback) | **DEFERRED**: P1-03, P1-05 and RTL/FPGA measurement required |

**Test evidence:** `P1_02_TEST_RESULTS.txt` and `P1_02_TEST_RESULTS_OPT.txt`, each with **19/19** Python unit tests passed. The test suite contains grouped subtests and does **not** validate RTL interfaces, AXI backpressure, CPU/CSR state or actual device timing.

Mapping: `P0-CMP-001` → PE signed MAC; `P0-CMP-002` → tiling/masks; `P0-CMP-003` → invalid shape/type checks (and later hardware error semantics); `P0-CTRL-001` → control/reset/busy **deferred**; `P0-PERF-001` → analytical compute cycles now, end-to-end counters later; `P0-MEM-001` → operand feeders/output staging in P1-03.

## 9. Model API and explicit limitations (R1)

- `ideal_systolic_tile(a,b,chunk=64,dim=8)` computes **one** output tile; rejects M or N greater than `dim`.
- `ideal_systolic_gemm(a,b,chunk=64,dim=8)` loops over **all** M/N output tiles, with serialized K chunks per tile; returns `(C, ideal_compute_wave_cycles)`.
- `matmul_ref(a,b)` computes exact scalar Python integer GEMM using the same validated V0 operand contract.
- `ideal_cycles(m,n,k,dim,chunk=None)` is an analytical **continuous-K** estimate when `chunk=None` and **sequentially drained K-chunk** estimate when an integer `chunk` is supplied.
- The model accepts built-in integer operands in `[-128,127]` only (booleans and floats rejected); ragged arrays, K>4096 and invalid configuration raise `ValueError`. No reliance on `assert` for input checks, including when running `python -O`.
- PE reset, START while BUSY, CSR register semantics, DMA stall and bus errors are **not implemented** in this algorithmic model and must **not** be treated as passed gates.

## 10. Items to carry to P1-03 (not frozen in P1-02)

1. Actual A/B memory bank count, read-port widths and skew FIFOs.
2. Buffer size and K_TILE selection; possible overlap/double-buffering.
3. Choice of **registered hops** and pipeline timing after synthesis, signed multiplier implementation in FPGA versus ASIC.
4. Physical means to extract accumulator values after tile completion.
5. Output writeback layout, DMA burst alignment, and packing overhead.
6. Whether a smaller array (4×4) or larger array (16×16) is preferable for realistic MLP/CNN shapes.

## 11. Authoritative references and attribution

- **[S1]** UC Berkeley Gemmini architecture: systolic array, output-stationary vs weight-stationary, scratchpad and accumulator, input skew: https://github.com/ucb-bar/gemmini
- **[S2]** ONNX `MatMulInteger`: 8-bit inputs and INT32 output: https://onnx.ai/onnx/operators/onnx__MatMulInteger.html
- **[S3]** Project baseline: [NPU_SoC_P0_V0_BASELINE.md](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md).
- **[S4]** P1-01 parent architecture: [P1_01_SYSTEM_ARCHITECTURE_V0.md](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md).

**Attribution:** choices including 8×8 array, registered output-stationary schedule, serialized chunk execution and test gates are **project design proposals**, not claims that Cheshire/Gemmini already implement the custom NPU. All cycle/bandwidth figures are derived from stated simplified assumptions, not RTL simulation, synthesis or FPGA measurements.


## Revision log

| Revision | Description |
|---|---|
| R0 | Initial ideal systolic tile model and performance table |
| **R1** | INT8 input validation; `python -O` safety; multi-output-tile wrapper; two ideal latency schedules; verification gate status and artifact manifest |
