# P3-01 verification and requirement links

These local P301 IDs describe this increment; they do not replace P0 IDs or P2 INT-01…09. System closure remains governed by [P2-05 traceability](../../p2/05_soc_integration_verification/REQUIREMENTS_TRACEABILITY.md). All tests run normally and under `-O`; explicit exceptions/unittest checks remain active without Python assert statements.

| Local obligation | Existing requirement link | Evidence in this package | Remaining scope |
|---|---|---|---|
| P301-NUM-01 exact signed raw GEMM | P0-CMP-001 | Hand products/mixed/negative, K4096 extrema, dot-product comparisons with P1-02/03 | VP/RTL arithmetic |
| P301-NUM-02 K and M/N tails | P0-CMP-002 | K1/63/64/65/1352/4096, M/N7/8/9/17/19, clear/persist checks through live runs | RTL masks/ports |
| P301-DATA-01 byte layout | P0-VER-001 | Hand byte/offset tests, little-endian checks, all20 fixture streams vs installed P1-03 | Independent VP/RTL reader/replay |
| P301-DATA-02 dirty padding | P0-CMP-002 | 0xa5/0xff inputs, zero C padding; actual TileWave and actual live DMA output | Physical SRAM/collector |
| P301-CTRL-01 expected descriptors | P0-SYS-002, P0-VER-001 | Full action5-tuples, actual stage_interface.describe wire fields, all bursts and count65536 | RTL handshake assertions |
| P301-CTRL-02 reject requests | P0-CMP-003 | 21 real CSR .cycle START checkpoints, errors/IRQ/action absence, cap/bounds/precedence | CPU bus/range integration |
| P301-LIVE-01 actual memory result | P0-MEM-001 | 20 exported vector runs +3 stalled, actual readonly A/B and beat-written C, independent trace monitor | AXI RTL/VIP/SoC |
| P301-REPRO-01 reproducible assets | P0-VER-001 | Two temporary generations byte-equal, normal/-O CLI --check, complete manifest | Vector use in VP/RTL |
| P301-REPRO-02 reject stale/corrupt data | P0-VER-001 | Corrupt payload/actions/metadata, missing/truncated/extra files, malformed JSON, unsafe names | Hashes are local integrity, not signatures |
| P301-OBS-01 scope and evidence | P0-PERF-001 | Record actual control/model counters with physical_timing_verified=false and source identities | Physical clocks/measurement |

## Suites and observations

- `tests/test_golden.py`: 18 methods for independent arithmetic, known bytes/offsets, validation, burst/descriptor checkpoints and standard-library isolation.
- `tests/test_vectors.py`: 12 methods for exact reproduction/consumer integrity/serialization. Temporary generation tests operate only in their owned TemporaryDirectory; project vectors are read-only during regression.
- `tests/test_installed_contracts.py`: 8 methods comparing installed sources,20 fixtures,32 additional deterministic shape seeds, real TileWave dirty input, request checkpoints and exact65536 descriptor cap. Large cap job is not multiplied through the array.
- `crosscheck_vectors.py`: 23 actual complete live runs plus21 actual CSR START checks per mode. These are recorded separately from the 38 unittest methods; some coverage intentionally overlaps. Requests are not counted as full GEMM executions.
- P2-05 baseline: six existing suites15/28/38/63/51/5, 200 test executions per mode; nine INT are already in51. Host GCC C11 test must run, not skip.

Each live run scores accepted tuples, exact wire fields/bursts, token uniqueness, terminal state/IRQ, actual C/A/B images, useful MACs, clear count, read/write beat count and actual protocol traces. Partial or callback-only success is not accepted. There is no fault/reset reimplementation here: those remain exercised by the unchanged P2-04 baseline INT suite. P3 focuses on independent data/expected-stream evidence.

`run_verification.py --run` records invocations, return codes, executed test IDs, normal/optimized mode, no-skip outcomes, live per-case results, source/spec/vector hashes and baseline integrity. `--check` verifies freshness, exact vector bytes and complete manifest, and fails if evidence is absent, incomplete or changed. It does not rerun the engines. Refreshing P2-05 baseline after root README changes is necessary because that package fingerprints navigation documents too.

## Open gates

No CPU cache/IRQ proof, actual reset isolation, physical SRAM/AXI timing, SystemC/TLM VP, RTL or FPGA result is claimed. No on-chip counter CSR was added. P0 old fused reference remains unchanged and is not imported. MLP/CNN GEMM shapes do not cover trained weights/scales, rounding/saturation, CPU fallback or final inference outputs. Those are the next P3 golden/runtime-specification tasks.
