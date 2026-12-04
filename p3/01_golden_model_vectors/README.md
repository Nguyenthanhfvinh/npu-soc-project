# P3-01 — Independent Golden GEMM & Portable Vectors (V0, R0)

A signed INT8 → raw INT32 golden, K≤4096, with vectors shared by Python/VP/RTL. The golden uses only the standard library and **does not import P0/P1/P2**. The implemented models are imported only in the comparison part. No replacement FSM/DMA is added and Python is not treated as the SystemC VP/RTL.

| File | Role |
|---|---|
| [golden_reference.py](golden_reference.py) | Dot-product oracle, offset-based packing/unpacking, request validation and expected action/burst descriptions |
| [fixtures.py](fixtures.py) | Data with hand-computed checkpoints and a fixed LCG32 |
| [vector_package.py](vector_package.py), [generator](generate_vectors.py) | JSON/binary, hashes, consumer integrity and regenerated-byte checks |
| [Contract](P3_01_GOLDEN_VECTOR_CONTRACT_V0.md) | Arithmetic scope, independence, validation and acceptance |
| [Vector format](VECTOR_FORMAT.md) | Layout formulas, data types, uint64 addresses and how VP/RTL consumers use them |
| [Vector index](vectors/index.json) | 20 GEMM cases; each has a matrix JSON, 6 binary payloads and expected actions |
| [Request cases](vectors/request_cases.json) | 21 START checkpoints, including the exact cap65536 and error priority |
| [Installed bindings](installed_bindings.py), [live checker](crosscheck_vectors.py) | Use the existing Controller/CSRController/TileWave/DMASession/ImageMemory directly |
| [Verification](VERIFICATION.md), [tests](tests/test_golden.py) | Checkpoints, binary corruption, deterministic crosschecks and contract comparison |
| [Runner](run_verification.py), [report](P3_01_IMPLEMENTATION_REPORT.md) | Reproduces the normal/-O regression, fingerprints and manifest |

From the project root, Python 3.10+ standard library; GCC on PATH to run the C11 baseline:

```powershell
python p3/01_golden_model_vectors/generate_vectors.py --check
python -O p3/01_golden_model_vectors/generate_vectors.py --check
python -m unittest discover -s p3/01_golden_model_vectors/tests -v
python -O -m unittest discover -s p3/01_golden_model_vectors/tests -v
python p3/01_golden_model_vectors/run_verification.py --run
python p3/01_golden_model_vectors/run_verification.py --check
python -O p3/01_golden_model_vectors/run_verification.py --check
```

`--run` runs the 38 P3-01 tests, checks the vectors and runs 23 live GEMM/21 CSR requests per mode; it also reproduces the six P2-05 baseline suites (200 test runs per mode) after the root navigation update. These counts have overlapping scopes and do not add up to a number of independent requirements. The record is in [reports/verification.json](reports/verification.json); the separate normal/optimized logs are hashed. `--check` checks the saved evidence and vector bytes and does not rerun the engines/tests. Nothing is skipped to pass the gate.

Regenerate the canonical bundle: `python p3/01_golden_model_vectors/generate_vectors.py`. Generate into a test directory with `--out PATH`; the output must be empty or contain only files managed by the generator. Unknown files are not deleted automatically. After changing source/spec/vectors, rerun `run_verification.py --run` to update the evidence/manifest.

The cases include K1/63/64/65/1352/4096, M/N7/8/9/17/19, FC/CNN GEMM, dirty padding, addresses >4GiB, page edge and uint64 end. There is no full quantized MLP/CNN golden, SystemC VP, RTL or hardware timing yet. The P1/P2-01…04 sources/tests/logs/manifests are unchanged; P2-05 only regenerated evidence to reflect the new root README.
