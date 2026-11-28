# P3-01 — Golden/vector contract V0 R0

Document ID `NPU-P3-01-GOLDEN-V0-R0`; date 2026-10-18. Status: functional Python/vector verification; no VP/RTL/SoC sign-off. Inputs: [P0 V0](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) and [P2-05 MAS](../../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md).

## 1. Independent oracle

`golden_reference.py` imports only dataclasses, enum and struct. GEMM computes logical dot products before any tiling, with Python exact integers, independently of P2-02 pipeline order. Operand packing maps each VALID logical element to an explicit byte offset and duplicates across output tiles; it does not call installed packers. C is packed from logical dot-product results. Expected action/burst descriptions are pure data, without state, clock, request acceptance, memory side effects or completion methods; they are not another controller or DMA.

Hand checkpoints cover -128×-128=16384, -128×127=-16256, a mixed matrix, cancellation across K64/65, and K4096 results 67,108,864/-66,584,576. Unit tests lock explicit signed bytes, little-endian INT32 and tile/chunk offsets. P1-02 dot products, P1-03 packing/compute and P2-01 wire descriptors provide separate comparisons. There is still shared project specification knowledge; multiple Python implementations do not prove hardware.

## 2. Arithmetic and inputs

`gemm(A,B)` accepts nonempty rectangular lists/tuples of built-in signed INT8 integers, compatible K=1..4096. bool, float, integer subclasses, strings, ragged or empty data are ValueError in normal and optimized Python. Numeric M/N are positive; controller dimensional/action limits are validated separately. Products and sums are exact raw INT32 within the legal bound `4096*16384`; no fused bias, activation, requantization, saturation or wrapping. CPU postprocessing remains outside this contract.

`pack_operands(..., padding=0)` creates canonical zero padding. A byte value1..255 creates explicitly marked adversarial invalid lanes while preserving every valid INT8 byte. Compute must mask those lanes. Packed C always has zero invalid M/N lanes. `unpack_c` rejects nonzero C padding and wrong lengths/types. Raw matrices and binary payloads remain consistent; padding dirtiness never changes expected logical C.

## 3. Job vs malformed API

Frozen request oracle enforces M≤1024,N≤256,K≤4096 and `T*(3Q+2)≤65536`. T=ceil(M/8)*ceil(N/8), Q=ceil(K/64). A/B spans each TQ512, C span T256. Alignment8B, nonoverflowing uint64, pairwise nonoverlap and whole-span inclusion in explicit DMA RAM regions are required. Adjacent half-open spans and the final address byte2^64-1 are legal.

Malformed platform policy (wrong region types/empty/bounds, address_bits outside1..64) raises ValueError. A correctly formed request that violates the job contract returns an existing ABI code. Precedence matches installed P1/P2: dimensions/action cap (1); then A,B,C address checks in order (2 alignment,3 overflow); then overlap4; then DMA region/address-width9. These are validation codes, not simulated runtime DMA errors5/6. Invalid Python-only data is unit-tested, not exported as fictitious hardware transactions. All request fixtures fit actual uint32 dimension and uint64 address registers, including requests whose *span* overflows.

## 4. Portable stimuli and expected transactions

[Format](VECTOR_FORMAT.md) defines six binary streams per case, matrix/metadata JSON, expected action/wire/burst JSON, index and checksums. All64-bit addresses are hex strings to prevent IEEE754 precision loss. Exclusive RAM end2^64 is serialized explicitly and never truncated to64 bits. ABI job_id is1 for a fresh controller; no physical AXI ID or epoch is invented.

The 20 fixed GEMM cases include two dirty cases, FC1x10x1352 and convolution-lowered676x8x9. These are GEMM stages, not complete MLP/CNN inference. Three selected cases also run under deterministic ready/CE/AXI stalls. Request-only fixtures include exact65536 action acceptance, one more K chunk rejection, uint64 end, invalid shape/alignment/overflow/overlap/range and precedence. The large exact-cap job is START-validated and its plan compared; its GEMM is not executed or allocated as a tensor fixture.

## 5. Live checker ownership and data path

Installed bindings verify actual source paths and types, then compose the original P2-04 Controller, P2-01 CSRController, P2-02 TileWave and P2-03 DMASession/ImageMemory. Pre-START fixture setup initializes a new instance of the **existing** ImageMemory from exported A/B and sentinel C; operands stay read-only. No fake engines, modified model sources, injected successful completions or expected-C writes are used.

P2-04 remains the sole stage issue authority. The checker steps real models until DONE, then checks actual beat-written C against independent exported C, preserved A/B, all action tuples/wire fields/bursts, token uniqueness, indices, useful MACs, clear count, accepted beat counts, terminal IRQ/code and each actual session trace with P2-03's independent protocol checker.

For canonical padding, the original live `verify_result()` also runs. For dirty padding, the installed helper's canonical input snapshot intentionally differs; its original source is preserved. An external scoreboard compares the actual dirty A/B images to their original exported bytes and C to independent expected bytes instead. It never replaces `live.golden`, alters successful engine results or edits the canonical snapshot to make an assertion pass. The same accepted-stage/trace/data checks run for dirty inputs.

## 6. Exit and limitations

Require 38 tests normal/-O without skip, exact reproduction of every exported byte/file, 23 successful actual live executions and21 request checkpoints each mode, baseline/generator checks and current fingerprints. Missing sibling modules or GCC fail the gate. Local hashes detect accidental stale/corrupt artifacts, not malicious rewriting or authenticated provenance.

Control-edge counters and model internal/DMA costs in live evidence are diagnostic; they do not establish RTL latency, physical SRAM timing, DDR bandwidth or CPU end-to-end speedup. Collector remains the installed batch32-write helper. SystemC/TLM VP, RTL/SVA, authentic isolation proof, CPU cache/IRQ and full quantized models remain OPEN. This package advances only the golden/vector part of P3.
