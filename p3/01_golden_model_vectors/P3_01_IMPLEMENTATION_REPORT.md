# P3-01 report — V0 golden and shared vector set

Build date: 2026-10-18. Scope: an independent functional golden and a comparison with the implemented Python/C models; the SystemC/TLM VP, RTL and CVA6 firmware have not been implemented.

## Work performed

1. Added a signed INT8 → raw INT32 dot-product golden, K≤4096; packing/unpacking using the byte-offset formula and a data-only validation/action/burst oracle. The golden does not import P0/P1/P2 and has no new FSM/DMA.
2. Exported 20 GEMM cases, each with matrix/expected C JSON, 6 binary streams and action/wire/burst JSON. They include hand-computed checkpoints, tail, dirty padding, FC/CNN GEMM, max K, page edge, >4GiB and uint64 end. The bundle has 163 files, an index/checksum and a hex address format to keep exact 64-bit values.
3. Exported 21 request checkpoints, including error priority and the exact 65536 action cap; compared using the real CSRController.cycle. Large request-only cases are not described as an executed GEMM.
4. Used the P2-01…04 FSM/CSR/compute/DMA/ImageMemory directly; loaded the exported A/B into real RAM before START and checked that C was written per beat. Ran 20 vectors + 3 stall runs per mode. Expected C was not written to DDR, the golden/engines were not modified and no successful completion was injected.
5. Added 38 tests on arithmetic, layout, independent sources, regeneration, faulty data and contract crosschecks; added 32 small shape seeds for comparison outside the exported set. Documentation for VP/RTL consumers, test mapping, runner, log/fingerprint/manifest and navigation README are included.

## Evidence

[reports/verification.json](reports/verification.json) stores the actual results, UTC timestamps, environment, commands run, hashes and scope status. The normal/optimized log/unit JSON and live JSON are in reports/. Verify freshness with `python p3/01_golden_model_vectors/run_verification.py --check`.

Local confirmation on 2026-10-18: **P3-01 gate PASS in both modes, none skipped**. Generator bytes, the live data/action/trace scoreboard and the P2-05 baseline all passed. The specific results/fingerprints are recorded in the JSON and logs.

| Confirmation item | Normal | -O |
|---|---:|---:|
| P3-01 unittest | 38/38 PASS | 38/38 PASS |
| Golden vector byte/file check | PASS, 20 GEMM + 21 requests | PASS, same canonical bytes |
| Actual live GEMM | 23/23 PASS | 23/23 PASS |
| Actual CSR request checkpoints | 21/21 PASS | 21/21 PASS |
| P2-05 baseline reproduced | 200/200 runs PASS | 200/200 runs PASS |

The table records this confirmation; the report/log and `--check` determine freshness. The groups have overlapping scopes and do not add up to independent tests/requirements. INT-01…09 were rerun within the P2-04 baseline of 51. `--check` rejects stale/corrupt data instead of inferring PASS from counts.

## Kept unchanged and limits

The P1 and P2-01…04 sources/tests/logs/manifests are unchanged. The P2-05 source/spec is unchanged; its log/fingerprint/manifest were regenerated after the root README update so the evidence is not stale. Errors/reset/FAULT_HOLD are still handled by the existing engines and baseline. Dirty A/B are checked with an external scoreboard because the old helper's canonical snapshot does not represent the dirty-padding fixture; the helper was not modified to make tests pass.

P3-01 provides the golden/vector inputs for VP/RTL; it does not confirm full P3 or P2 hardware. The next step is the quantized MLP/CNN specification/golden (weights/scales/rounding/fallback), then the VP using the same ABI/vectors; PLAT-01…08 and the RTL/SoC/FPGA gates remain OPEN. End-to-end runtime/inference and physical timing have not been proven.
