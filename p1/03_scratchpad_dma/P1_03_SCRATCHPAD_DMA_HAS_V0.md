# P1-03 — Scratchpad Memory & DMA Hardware Architecture Specification (HAS)

**Project:** Configurable RISC-V Tensor NPU SoC  
**Version:** NPU V0 · **Revision:** P1-03 R1 · **Status:** Proposed HAS; 29 Python tests passed; AXI/RTL pending  
**Parents:** [V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md), [P1-01 HAS](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md), [P1-02 R1](../02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md).

## 1. Scope and binding decisions

P1-03 specifies how the AXI4 DMA delivers packed INT8 operand chunks to the existing 8×8, output-stationary PE array and stores raw INT32 output tiles. The P1-02 **drained-K-chunk schedule is preserved**.

V0 **required**: single A operand buffer; single B operand buffer; single output buffer; serialized LOAD A → LOAD B → COMPUTE/DRAIN per chunk, then COLLECT → WRITE C per output tile. **No compute/load overlap**. Ping-pong double buffering and full 2D-strided DMA are deferred.

**Assumptions to confirm at Cheshire integration:** AXI4 data bus 64 bits, aligned transfer base addresses, little-endian DDR packing, 16-beat maximum burst chosen for simple V0 RTL. AXI4 can support larger INCR bursts; 16 is a *project limit*, not a protocol maximum. No board clock/DDR performance has been measured.

## 2. Block diagram

```mermaid
flowchart LR
    DDR["System Memory DDR<br/>Packed A / B / C"]
    DMA["NPU AXI4 DMA<br/>64-bit / <=16 beats / 4 KiB split"]
    A["A Scratchpad<br/>64 x 64-bit = 512 B"]
    B["B Scratchpad<br/>64 x 64-bit = 512 B"]
    FEED["Operand Feeder<br/>8 A bytes + 8 B bytes / cycle<br/>Skew + lane-valid"]
    PE["8 x 8 INT8 PE Array<br/>64 local INT32 accumulators"]
    COL["Output Collector<br/>64-bit segments"]
    C["C Scratchpad<br/>32 x 64-bit = 256 B"]
    CTRL["Tile & K-Chunk Controller"]
    DDR <-->|"AXI4"| DMA
    DMA -->|"LOAD_A 512 B"| A
    DMA -->|"LOAD_B 512 B"| B
    A --> FEED
    B --> FEED
    FEED --> PE
    PE --> COL --> C
    C -->|"WRITE_C 256 B"| DMA
    CTRL -.-> DMA
    CTRL -.-> FEED
    CTRL -.-> COL
```

See `diagrams/P1_03_SCRATCHPAD_DMA_V0.mmd` for the editable diagram.

## 3. Local memory organization (baseline)

| Local storage | Shape / width | Size | Read/write use |
|---|---:|---:|---|
| A Buffer | 64 rows × 64 bits | **512 B** | One 8-byte vector per compute feeder cycle |
| B Buffer | 64 rows × 64 bits | **512 B** | One independent 8-byte vector per feeder cycle |
| C Buffer | 32 rows × 64 bits | **256 B** | Collector writes final INT32 tile; DMA reads for writeback |
| **Scratchpad total** | | **1,280 B** | Excludes FIFOs/metadata |
| 64 PE-local INT32 registers | 64 × 32 bits | **256 B** | Computation registers, **not another C SRAM** |

A and B are **two separate 64-bit readable memories**, not one single-ported shared memory. Each can deliver 8 signed INT8 lanes/cycle, giving the feeder the 8 A + 8 B required by P1-02. Skew is implemented in feeder registers, not extra SRAM read ports. C Buffer's 64-bit width is a simple design choice; it makes the 256-byte result tile take **at least 32 local 64-bit write cycles** to collect, assuming one segment/clock. Collector implementation remains for P2 MAS.

Physical SRAM macros, ports, bank implementation, extra skid buffers, padding flags and address decoders remain **TBD**. The 1,280 B figure describes payload storage, not complete physical SRAM/area.

## 4. Public GEMM shape and DDR packing

Given `A[M,K]`, `B[K,N]`, use `D=8`, `K_TILE=64`, `1<=K<=4096`. CPU/software creates **packed, aligned, tile-major DDR buffers**. This deliberately transfers padding and duplicates reused operands across output tiles; it is a functional V0 simplification, not an optimized production layout.

Tile ordering: **M-tile outer loop, then N-tile inner loop**, then K-chunk ascending. Each output tile has:

- For each K-chunk, **512 B packed A** (`A_packed[chunk_k][row_lane]`, 64×8 INT8), zero-padded for M and K tails.
- For each K-chunk, **512 B packed B** (`B_packed[chunk_k][col_lane]`, 64×8 INT8), zero-padded for N and K tails.
- After all chunks, **256 B packed C** (`C_packed[row_lane][col_lane]`, 8×8 signed INT32 little-endian), padded output lanes zero.

Address calculations for output tile `tile_id`, K-chunk `chunk_id`, `Q=ceil(K/64)`:

```text
A_DDR = A_BASE + (tile_id * Q + chunk_id) * 512
B_DDR = B_BASE + (tile_id * Q + chunk_id) * 512
C_DDR = C_BASE + tile_id * 256
```

The DDR allocations have extents `A_BYTES = T×Q×512`, `B_BYTES = T×Q×512`, `C_BYTES = T×256` with `T=ceil(M/8)×ceil(N/8)`. **Output semantics and P1-02 reconciliation (R1):** A full **packed C tile** occupies 256 B in DDR,
including padded lanes explicitly written as INT32 zero. Unpacking removes those
lanes and returns exactly **M×N logical INT32 values**. Therefore P1-02's
"do not write padding lanes" is interpreted as **do not expose/store padding
into the compact logical M×N output**, not "omit padding bytes from packed
DDR C tiles". P1-03 V0 always writes all 256 B per packed output tile.

Software is responsible for producing these images and unpacking C to conventional
row-major M×N. Raw INT32 output and other V0 numerical rules are **unchanged** from P1-02.

### Feeder behavior and mandatory valid masking (R1)

**PE / feeder MUST mask all invalid M, N, and K coordinates** even when the physical
512-byte A/B payloads contain nonzero values in padding slots. For output tile
`(mi,ni)`, chunk `ch`, row lane `i`, column lane `j` and in-chunk step `kk`:

```text
valid_m = mi*8 + i < M
valid_n = ni*8 + j < N
valid_k = ch*64 + kk < K
mac_enable = valid_m && valid_n && valid_k
if mac_enable: accum[i][j] += signed8(A[kk,i]) * signed8(B[kk,j])
```

The CPU **must still produce canonical zero-padded packed A/B images** to keep
DDR buffers deterministic. However, correctness MUST NOT rely exclusively on
zero padding: the hardware/compute model masks invalid operands. The R1 Python
model exposes `validate_zero_padding()` as an **optional software diagnostic**;
this is not a new NPU hardware scan/reject requirement.

At feeder cycle `k`, read **one 64-bit A vector and one 64-bit B vector** from the current chunk. Register-delay lane `i` of A by `i` cycles and lane `j` of B by `j` cycles to implement P1-02's injection times `t=k+i` and `t=k+j`. Each PE's own forwarding registers add hop delays. The tail is padded with zeros in the canonical image **and explicitly masked** by M/N/K valid bits; dirty padding can never contribute a MAC. Preserve INT32 PE accumulators across chunks; reset only at new output tile.

## 5. DMA Architecture and transfer contracts

NPU's DMA is an **AXI4 manager/master** targeting Cheshire external AXI manager attachment. It is logically independent from optional Cheshire system DMA; the DMA controller inside the NPU is dedicated to NPU tensor buffers.

**V0 decisions:**

- Single active NPU command; one serialized transfer at a time; one memory-read or memory-write phase at a time. Actual AXI read and write channels require legal handshakes, response checking and drain semantics in MAS/RTL.
- Transfers are only aligned contiguous 1D segments (512 B A, 512 B B, 256 B C). A/B/C DDR allocation bases must be 8-byte aligned and non-overlapping. No unaligned DMA requests in V0.
- Transfer planner emits 64-bit (8 B) beats; each **INCR burst ≤ 16 beats** and never crosses a **4 KiB address boundary**.
- On AXI errors (read `RRESP` or write `BRESP`) the controller must latch ERROR and not report successful DONE. Reset/abort with outstanding transactions, response ordering, timeout and re-arming are explicitly **P2/MAS and RTL verification gates**.
- DONE cannot be raised until the last write response completes successfully; CPU cache/visibility rules are part of P1-01 software integration.

### Address-to-data DMA scoreboard (R1 verification model)

`AddressedDDR` maps **separate byte-addressed DDR regions** for packed A, B and C.
`execute_dma_plan()` replays each `Transfer` against the actual addressed bytes,
loads A/B into emulated local buffers, applies the M/N/K masks, and stores the
result through `WRITE_C`. The independent expectation trace is computed from
`M,N,K,a_base,b_base,c_base` **without calling `dma_plan()`**. The scoreboard:

1. Rejects wrong transfer address, order, tile, chunk, size or destination;
2. Rejects overlap / misalignment / unmapped accesses and any attempt to write A/B;
3. Checks all packed C bytes, including zero-padded lanes, against a **logical
   GEMM reference independently encoded into 256-B packed tiles**;
4. Confirms A and B DDR regions remain unchanged and C has exactly one write per
   output tile.

Mutation tests intentionally redirect a later tile's READ_A, READ_B, and WRITE_C
to tile 0. All must be rejected. The model does not simulate ready/valid, AXI
responses, multiple outstanding bursts, cache coherency, or latency.

**Control sequence for each output tile:**

```text
TILE_START:  clear 64 PE-local INT32 accumulators
for each k_chunk:
    LOAD_A  (512 B)  -> A Buffer
    LOAD_B  (512 B)  -> B Buffer
    COMPUTE / WAVEFRONT_DRAIN (valid K elements; fixed full-D drain)
    KEEP_ACC (do not clear between chunks)
COLLECT C (256 B) -> C Buffer
WRITE_C   (256 B) -> packed DDR C region
move to next output tile
JOB_DONE only after final successful AXI write response
```

**RAM interface note:** AXI4 provides independent address/data/response channels; the *scheduler* serializes stages in V0. This does not mean AXI4 transfers intrinsically require a single channel or that read and write cannot ever overlap.

## 6. Analytical budget and latency (not measurements)

Assume: D=8, K_TILE=64, AXI width=8 bytes/beat, output collector writes 8 bytes/cycle, no inter-stage overlap. These are **project assumptions**.

- Local feeder supply: 8 B A + 8 B B = **16 B/cycle**; at a hypothetical 100 MHz local clock = **1.6 GB/s of local bandwidth**.
- Ideal 64-bit AXI transfer data bandwidth at the same hypothetical 100 MHz and one accepted beat/clock = **0.8 GB/s** (excludes stalls, addresses, responses, arbitration and DDR behavior).
- Ideal compute-wave cycles (from P1-02 R1): `ceil(M/8)×ceil(N/8)×[K + ceil(K/64)×14]`.
- Fixed packed external memory bytes: `T×[ceil(K/64)×1024 + 256]` (T output tiles).
- Serialized hypothetical lower bound: `compute_wave_cycles + external_byte_count/8 + output_tiles×32` cycles, if AXI and local paths both accept one 64-bit beat per cycle and no overhead exists. Real RTL/software time will be larger and must be measured; this bound is not a complete memory/performance simulator.

### Example: M=1, N=10, K=1352

| Item | Derivation | Value |
|---|---|---:|
| Output tiles | ceil(1/8)×ceil(10/8) | 2 |
| K chunks/tile | ceil(1352/64) | 22 |
| A DDR bytes | 2×22×512 | 22,528 B |
| B DDR bytes | 2×22×512 | 22,528 B |
| C DDR bytes | 2×256 | 512 B |
| Total transfer payload | A+B+C | **45,568 B** |
| Ideal AXI data beats | 45,568/8 | 5,696 |
| P1-02 sequential drained compute-wave cycles | 2×(1352+22×14) | 3,320 |
| Output collector lower-bound cycles | 2×32 | 64 |
| **Strictly serialized idealized lower bound** | 5696+3320+64 | **9,080 cycles** |

A single 8×8 full physical tile can have high PE activity, but shapes like M=1,N=10 have heavy padded/duplicated memory traffic. For production optimization, evaluate compact tile tails, reusing A across N tiles, double buffering, strided DMA and direct output scatter; all explicitly **deferred** for V0.

## 7. Verification and status

| Gate | Test / proof | Status |
|---|---|---|
| P1-03-T01 | Signed INT8 packing/unpacking; dirty K/M/N padding masked, optional strict canonical check | **Python R1 PASS** |
| P1-03-T02 | Multi-output-tile (including 1×10, 17×19) + packed output zero lanes | **Python R1 PASS** |
| P1-03-T03 | Multiple K chunks; INT32 preservation; K=4096 | **Python R1 PASS** |
| P1-03-T04 | Byte-addressed DDR scoreboard, independent transfer expectation, mutation tests (wrong A/B/C addresses) | **Python R1 PASS** |
| P1-03-T05 | 64-bit burst size and 4KiB boundary splitting (transaction plan only) | **Python R1 PASS** |
| P1-03-T06 | Invalid shape/alignment/packed output, no `assert`-based validation | **Python R1 PASS (`-O` too)** |
| P1-03-T07 | Cross-check arithmetic against P1-02 R1 | **32/32 PASS with sibling P1-02 R1** |
| P1-03-T08 | AXI handshake/backpressure/RRESP/BRESP/reset/START while BUSY | **Pending P2/P3/P4** |
| P1-03-T09 | Actual SRAM port timing/bank collisions | **Pending RTL** |
| P1-03-T10 | Actual FPGA memory bandwidth / DDR stalls / area | **Pending FPGA** |

**Important:** R1 tests now replay the transaction trace against actual DDR byte images and
check data and destination addresses independently. They still do *not* simulate
an AXI bus, interrupts, controller FSM or actual clock cycles. P1-03 R1 has
**29/29 local Python unit tests** in regular and `python -O` modes.

## 8. Open items for P1-04 / P2

1. Exact Cheshire `Cfg` AXI data/address/ID widths and NPU `Regbus` attachment.
2. CSR addresses, `START/BUSY/DONE/ERROR`, aligned base-address encoding and shape limits M/N.
3. Which scratchpad primitive or register implementation is appropriate for FPGA/ASIC, and read latency.
4. Feeder register timing, output-collector arbitration, backpressure, FSM and timeout/error state recovery.
5. Physical DDR pack buffers, cache maintenance policy and ownership of CPU-side packing.
6. Performance modeling with actual memory arbitration/latency; optimize only after correct V0 proof.

## 9. Sources and attribution

- **[S1]** UC Berkeley Gemmini architecture: scratchpad, banks, accumulator/DMA design: https://github.com/ucb-bar/gemmini
- **[S2]** PULP iDMA backend/legalizer: AXI page-boundary and burst splitting: https://pulp-platform.github.io/iDMA/architecture/backend/
- **[S3]** Cheshire architecture/config: https://github.com/pulp-platform/cheshire/blob/main/docs/um/arch.md
- **[S4]** Arm AMBA AXI/ACE specification IHI 0022: https://community.arm.com/cfs-file/__key/communityserver-discussions-components-files/476/IHI0022H_5F00_amba_5F00_axi_5F00_protocol_5F00_spec.pdf
- **[P0]** Project V0 signed-INT8 GEMM/INT32 raw output baseline (provided in conversation).
- **[P1-02]** Project R1 chunked-K systolic schedule (provided in conversation).

**Attribution:** All V0-specific choices (single buffering, 64-bit AXI assumption, 16-beat cap, K_TILE=64, fixed padded tile packing, memory size, serialization) are proposed architecture decisions. They are **not specifications of Cheshire, Gemmini or iDMA** and have not been synthesized.
