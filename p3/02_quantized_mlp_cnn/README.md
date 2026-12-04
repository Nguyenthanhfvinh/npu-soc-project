# P3-02 — Quantized MLP/CNN V0 R0, synthetic functional profile

The user finalized the reviewed profile and the P3-01 synthetic + LCG32. This increment implements the integer golden, an independent C11 CPU path and the live network path, keeping the existing ABI 1.0/GEMM core. This is functional verification on synthetic data, not trained-model accuracy or a VP/RTL/SoC/FPGA sign-off.

The current evidence was regenerated natively on WSL/Linux: see the [verification record](reports/verification.json) and [delivery status](reports/DELIVERY_STATUS.json). The Windows WinError4551 is history preserved in `reports/technical_cleanup_20261018/before/` at the root. The Windows policy was not changed. The synthetic source/profile is unchanged; the trained workloads are checked separately in [P3-04](../04_trained_workloads/README.md).

| Component | File |
|---|---|
| Finalized decisions | [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md) |
| Independent golden | [golden_ops.py](golden_ops.py), [golden_network.py](golden_network.py); GEMM reuses the independent P3-01 golden |
| Real C11 CPU path | [cpu_ops.c](cpu_ops.c), [cpu_ops.h](cpu_ops.h), [cpu_path.py](cpu_path.py); host GCC + ctypes |
| Actual live models | [live_network.py](live_network.py), [crosscheck_networks.py](crosscheck_networks.py) |
| Reproducible artifacts | [network_fixtures.py](network_fixtures.py), [generator](generate_artifacts.py), [index](artifacts/index.json), [format](ARTIFACT_FORMAT.md) |
| Firmware arrays | [header](artifacts/firmware_vectors.h), [C smoke](artifacts/firmware_smoke.c), [checker](verify_firmware_arrays.py) |
| Verification | [plan/mapping](VERIFICATION.md), [runner](run_verification.py), [report](P3_02_IMPLEMENTATION_REPORT.md), [record](reports/verification.json) |
| Optional diagnostics | [float_diagnostics.py](float_diagnostics.py); not part of the integer PASS threshold |
| History before finalization | [draft](P3_02_QUANTIZATION_NETWORKS_DRAFT.md), [review](REVIEW_NOTES.md) |

Three cases: MLP batch 1, MLP batch 13 and CNN batch 1. The golden exports **33 expected tensors**, corresponding to 6 GEMM jobs. The runner is configured to run the 3 standard cases and 2 cases rerun with stalls: **5 network runs / 10 actual GEMM jobs / 56 tensor comparisons per mode** when complete. The final log collection did not reach this full matrix because of the C block; the tensor/run counts differ from the unittest count.

From the project root, Python 3.10+ standard library, **GCC on PATH is required** for the C11 CPU and array gate; a missing compiler/module is an error, not a SKIP:

```powershell
python p3/02_quantized_mlp_cnn/generate_artifacts.py --check
python -m unittest discover -s p3/02_quantized_mlp_cnn/tests -v
python -O -m unittest discover -s p3/02_quantized_mlp_cnn/tests -v
python p3/02_quantized_mlp_cnn/run_verification.py --run
python p3/02_quantized_mlp_cnn/run_verification.py --check
python -O p3/02_quantized_mlp_cnn/run_verification.py --check
```

Expected R0: 43 unittests per mode, 5 complete network runs with every intermediate matching bit-exact, no skips. `--run` reproduces the P3-01/P2-05 chain, then checks P3-02 in normal/-O modes; rerun natively only once the environment allows it. `--check` will return an error with the current FAIL record. `--collect-local` can collect local tests while keeping the baseline FAIL, but it still executes C and must not be used to bypass the block. `--check-local` also does not certify a normal suite that could only run 21 tests. The record has start/end UTC + elapsed time for each command; old logs are not rewritten as PASS.

Regenerate the artifacts with the generator without `--check`; the optional output `--out PATH` must be empty or contain only files managed by the generator. Unknown files are not deleted automatically. The 57-file bundle consists of JSON/binary/C arrays. The 15 quantization decisions are finalized; layer parameters/seeds and rational scales are pinned in the artifacts and not recomputed from float at inference.

The P1 and P2-01…04 sources/tests/logs/manifests are unchanged. The P2-05/P3-01 sources are unchanged; only the evidence/logs/manifests were refreshed because the root/P3 READMEs changed. The [old P3-01 review snapshot](../../reports/status_snapshots/p3_01_review_20261018/README.md) preserves the bytes of the previously audited records. Host-tested firmware arrays/CPU kernels do not confirm the driver/cache/IRQ on CVA6. Trained datasets/weights, the VP and hardware remain open.
