# P2-02 — Compute Timing, Operand Feeder and SRAM MAS (V0, R1)

Document ID: `NPU-P2-02-V0-R1`. Status: MAS / executable edge-stepped Python reference; **not RTL sign-off**. Inputs: P0 V0, P1-02/03/04/05 R1 and installed P2-01 ABI 1.0. The ten supplied R0 files are preserved byte-for-byte in [archive/R0](archive/README.md).

## 1. Scope and decisions

V0 computes signed INT8 A/B to exact raw INT32 C on an 8x8 output-stationary mesh, K_TILE=64, K<=4096. CPU retains bias, activation, pooling, requantization and im2col/packing. No CSR offsets, bits, errors or limits are changed by this package.

P2-D01 chooses **valid-K** feeding: read only valid_k words per chunk, then fully drain the fixed 8x8 mesh. M/N tails mask invalid lanes but do not shorten the 14-cycle drain. P2-D02 chooses distinct A/B 512-byte buffers, one synchronous 64-bit read port each, one enabled-edge read latency and a single 256-byte C buffer. No double buffering, no LOAD/COMPUTE/COLLECT/STORE overlap. Physical RAM primitive selection and RTL verification remain open.

## 2. Compute block diagram

This block matches [the editable Mermaid file](diagrams/P2_02_COMPUTE_TIMING_V0.mmd).

```mermaid
flowchart TB
    CS["P2-01 ABI / P2-04 Stage Controller"]
    ASRAM["A SRAM 64 x 64b / read latency 1"]
    BSRAM["B SRAM 64 x 64b / read latency 1"]
    FEED["Operand Feeder: skew A by row i, B by col j; K/M/N masks"]
    ARRAY["8 x 8 PE Array: signed 8x8 MAC; INT32 accumulator per PE"]
    COL["Output Collector: 32 x 64b write cycles"]
    CBUF["Packed C SRAM 256 B; padding zero"]
    ASRAM --> FEED
    BSRAM --> FEED
    FEED --> ARRAY --> COL --> CBUF
    CS -.->|start / reset_acc / valid_k / CE| FEED
    ARRAY -.->|compute_done| CS
    COL -.->|collect_done| CS
```

Names in the diagram are local logical signals. They map to the existing P2-01 cmd/done channels below; compute_done is not a new CSR or job interrupt.

## 3. Buffer and numerical contract

Packed operands retain [P1-03 R1](../../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md): 64 words of 8 signed bytes, with A[k,row_lane] / B[k,col_lane], fixed 512-byte DDR transfers even for short K tails. READ_A and READ_B independently fill their whole buffer before COMPUTE. Memory contents need no reset; ownership/validity follows completed LOAD. The compute view is immutable through a chunk. Concurrent read/write, read-during-write and physical SRAM reset behavior are prohibited by this serialized schedule and remain RTL assertions, not simulated collisions.

C is 32 words of 64 bits. Word w contains signed little-endian INT32 lanes `2w,2w+1` in row-major PE order. The collector writes every word once, word indices 0..31 (byte offsets 8w), with invalid M/N lanes forced to zero. The model collector assumes one successful internal write per clock with no stalls; output-buffer backpressure is not modeled.

INT8 multiplication is signed, product sign-extends to INT32, and all 64 PE sums persist between chunks of the same tile. The largest magnitude at K=4096 is bounded by 67,108,864, so no accumulator overflow, wrap or saturation is needed for legal V0 data. Python uses exact integers under that bound. Only the first READ_A command with clear_acc=1 clears the tile; no clear occurs at later READ_A or COMPUTE.

The standalone math API permits arbitrary positive M/N just as P1-02/03 do. Jobs submitted through the controller additionally enforce P2-01 M<=1024, N<=256, K<=4096, action count<=65,536, alignment/nonoverlap, address width and allowed RAM spans. An arithmetic-model result alone does not prove the shape is a legal controller job.

## 4. Enabled-edge compute schedule

For each tile/chunk:

```text
m_valid = min(8, M - m_tile*8)
n_valid = min(8, N - n_tile*8)
k_valid = min(64, K - chunk*64)
```

1. Account one accumulator CLEAR cycle once per tile, owned by its first READ_A command, without introducing an extra command kind.
2. At COMPUTE begin, offer RAM read index 0. One enabled PRIME edge registers A/B word zero. No MAC occurs on PRIME.
3. Execute WAVE logical ticks `t=0..k_valid+13` (k_valid+14 enabled edges). At t<k_valid consume that registered word; if another valid K word follows, request/register index t+1 for consumption on the next enabled edge. Each RAM performs exactly k_valid reads.
4. A row lane i has i skew registers, B column lane j has j; PE A forwards right and B forwards down through registered hops. PE(i,j) consumes K token q at `t=q+i+j`. Tagged tokens in Python check equal A/B q; tags are checker metadata, not proposed extra RTL wires. The skew uses bounded 0..7-entry queues per lane, not an unbounded history lookup.
5. The final enabled WAVE edge performs the last full-mesh MAC; only then may COMPUTE complete. A chunk's forwarding valid state is reinitialized before the next PRIME, preserving sums. No further MAC is scheduled after completion. M/N tails still consume the full-mesh drain budget.
6. After the last chunk only, COLLECT accounts 32 internal writes. Completion occurs after word 31 commits. WRITE_C then transfers packed output; job DONE waits its final successful whole-stage response/BRESP.

`TileWave.begin_chunk()` offers the first read; `step(ce=True)` advances exactly one enabled edge. `step(False)` advances wall time only and holds the pending/registered RAM response, read counters, logical K/wave index, skew contents, PE forwarding/valid and accumulator registers. CE gates the **entire** compute/RAM-read domain; do not freeze only the PE array. The contract assumes a RAM wrapper capable of this enable/holding behavior. If a chosen macro cannot be frozen, its adapter must retain responses without duplication and be checked against this contract.

PRIME may also be frozen with the direct step API. The convenience stall map applies only to WAVE ticks. A set means one frozen edge before each listed logical tick; a dict maps a logical tick to any positive integer number of frozen edges. Empty/malformed/out-of-range/boolean keys and nonpositive/noninteger durations are rejected as appropriate; an empty map/set is valid. Unknown tile/chunk keys are errors, not silently ignored.

All input validation uses explicit ValueError checks and remains active with Python `-O`. Packed inputs must be bytes/bytearray of length 512. A standalone tile forbids a second active chunk, collect-before-drain, repeated collect, chunks after collect, cumulative K>4096 and any chunk after a short final K tail.

## 5. Cycle accounting and P1-05 reconciliation

Let T=ceil(M/8)*ceil(N/8), Q=ceil(K/64), and S count frozen wall edges. This package reports only:

`C_internal = T * (1 + Q + K + 14Q + 32) + S = T * (33 + K + 15Q) + S`.

The terms are clear, PRIME, valid-K wave, fixed mesh drain and COLLECT. These are modeled internal cycles, excluding DDR LOAD/STORE, CSR, cmd/done dispatch, bus stalls, response latency, clock-domain conversion and software. Actual ready/valid issue timing is not simulated by summing this ledger.

| Shape MxNxK | T | Q | P1-02 wave only | P2-02 internal, no stalls |
|---|---|---|---|---|
| 1x10x1352 | 2 | 22 | 3,320 | **3,430** |
| 676x8x9 | 85 | 1 | 1,955 | **4,845** |

[P1-05 R1](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md) already counts 32 COLLECT cycles per tile. Under its ideal serialized 64-bit data-beat assumptions, charging clear and PRIME as additional nonoverlapped costs yields:

`C_conditional_serialized = P1_05.total_valid_k_cycles + T*(Q+1)`

or equivalently `C_internal + P1_05.dma_beats`, with S=0. For 1x10x1352 this is 9,080+46=**9,126**; for 676x8x9 it is 18,275+170=**18,445**. Do not add COLLECT again. These are **conditional analytical estimates**, not measured job latency or a universal new minimum: clear overlap, dispatch/response costs and physical clocks require P2-03/04 decisions. Earlier P1 reports and source files are preserved. Fixed-64-tail P1 columns remain historical alternatives; this MAS chooses valid-K internally.

## 6. Installed ABI mapping and live bridge

The installed [P2-01 JSON](../01_register_abi_interfaces/spec/npu_csr_abi.json), [header](../01_register_abi_interfaces/include/npu_csr.h) and [stage payload](../01_register_abi_interfaces/stage_interface.py) are used directly. They remain unchanged, including all 25 registers, ABI 1.0 and error numbers.

| P2-01 stage/payload | P2-02 behavior | Completion |
|---|---|---|
| READ_A kind=0; clear_acc, m_valid/n_valid | First chunk owns tile clear; load actual addressed 512-byte A image | Existing DDR bridge whole READ_A |
| READ_B kind=1 | Load actual addressed 512-byte B image | Existing DDR bridge whole READ_B |
| COMPUTE kind=2; k_valid, chunk, last_k | PRIME + enabled WAVE edges using actual loaded buffers | done.kind=2, ok=1 after full drain |
| COLLECT kind=3; byte_count=256 | Require all K processed; emit 32 packed words | done.kind=3, ok=1 after last local word |
| WRITE_C kind=4 | Store exactly that actual collected tile to descriptor address | Existing DDR bridge successful write response |

cmd/done widths, stable payload under backpressure, one outstanding command, pre-edge CSR legality and set-dominant IRQ/W1C remain P2-01 contracts. m_valid/n_valid are 4 bits, k_valid is 7 bits (must represent 64), stage code 3 bits, tile/chunk/job_id 32 bits, address 64 bits, byte_count 16 bits. Clear is attached to READ_A, **not** COMPUTE. last_k is meaningful on read/compute only and zero on COLLECT/WRITE_C. Non-DMA addresses and unused chunk fields use ABI zero encoding, not P1's -1 sentinel.

[TimingDDRRunner](controller_compute_integration.py) inherits the addressed P1-04 DDR bridge, requires the actual P2-01 CSRController and checks the current live action against an independent P1-03 plan before every memory access. Every action also passes the P2-01 describe() adapter. COMPUTE uses the new edge engine rather than the older instantaneous MAC helper; COLLECT uses its resulting accumulator data. Packed C and untouched A/B buffers are compared against independent P1-03 golden results by the inherited run() checker.

begin_compute()/tick_compute() expose partial execution. tick_compute(False) keeps the controller on COMPUTE and preserves data. step() drives the remaining active stage. Control CSR operations remain the P2-01 behavioral API; the bridge is not a single global Regbus/AXI clock simulator and does not model cmd_ready/done_ready stalls. Aggregate internal_cycles is the local cost ledger above.

Soft reset during an accepted compute enters QUIESCE, suppresses new stages, drains the existing local wave, then resets the controller and discards local buffers. A currently offered COMPUTE can begin/drain even when reset arrives before its local PRIME; later stages stay suppressed. It must not collect/store or emit ghost DONE. Platform hard reset revokes ownership; a later stale tick/event is rejected. The Python bridge binds to the accepted snapshot object, so even an identical new job with repeated JOB_COUNT after reset cannot be completed by an old runner. This object-identity guard is simulation ownership bookkeeping, not an added hardware field or proof that the wrapping job_id isolates physical traffic. These tests prove local behavioral sequencing only; physical reset isolation/outstanding AXI writes remain P2-03/04 gates. Pre-stage injected COMPUTE/COLLECT failures reuse existing errors 7/8. No compute timeout policy or new CSR error is invented.

## 7. Counter and SRAM implementation constraints

Local word index needs 6 bits for 0..63; valid/fed-word count needs 7 bits for 64. A completed-chunk counter needs 7 bits for 64, even if chunk index uses 6 bits for 0..63. A total processed-K counter needs 13 bits for 4096, distinct from a 12-bit K element index for 0..4095. WAVE edge index/count needs 7 bits (up to 78 edges). Controller ABI tile/chunk/action/count widths stay P2-01's 32 bits; no giant action queue is implied.

LOAD writes and COMPUTE reads never collide in this V0 schedule. Exact RTL RAM write enables, read-valid enable implementation, PE product pipeline placement and collector RAM mapping must satisfy the selected one-enabled-edge model or trigger a reviewed MAS/budget change. No technology macro or physical timing result is supplied.

## 8. Acceptance and remaining gates

**38 tests, zero skips**, normal and `-O`: 14 supplied arithmetic/RAM tests, 9 edge/validation/lifecycle tests, 12 live controller/DDR/reset tests and 3 P1 numerical/packing/budget crosschecks. The standalone crosscheck script repeats those same three checks, not three additional distinct tests. Re-run the 28-test P2-01 Python/C suite in both modes after installation; its local logs are stored here so the prior package is preserved.

Evidence and exact commands: [README](README.md), [ABI checklist](P2_01_ABI_INTEGRATION_CHECKLIST.md), [review fixes](REVIEW_FIXES_R1.md), active regression logs and SHA256SUMS. The editable diagram must match this document's block.

Open: SRAM/PE RTL BFM, physical CE timing, cmd/done random stalls, reset during physical RAM operations, synthesis/timing/FPGA. Next **P2-03**: AXI DMA timing, burst/credit rules, stalls and responses. P2-04 completes controller RTL and real traffic drain; P2-05 supplies platform address/IRQ/cache integration and performance validation. No hardware, measured inference or physical P1/P2 sign-off is claimed.
