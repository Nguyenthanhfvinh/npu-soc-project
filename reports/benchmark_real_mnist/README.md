# Real-Data MNIST Demo — Updated 19 November 2026

> Update on 21 November 2026: executed on the physical board at 100 MHz, passing selftest 185/185 and 10,000 MNIST images. MLP 97.45%, CNN 97.59%; speedup 3.89× / 1.38×. [Current status and sources](../../PROJECT_STATUS_REPORT.md). Earlier figures, tables, and exports below retain their original dates and scope and do not replace the new results.

Each digit 0–9 selects the first available image in the subset without filtering by prediction or speed.
MLP and CNN each run 3 fresh boots per mode per image: 120 inference boots plus 24 boots across 4 standalone GEMMs.
CPU and NPU outputs match the golden model bit-for-bit. These figures are CVA6/Cheshire RTL cycles at a modeled
100 MHz clock, not physical board measurements. The CPU path uses scalar C compiled with GCC `-O2`; preloaded weights,
dynamic packing, DMA, polling, unpacking, and CPU operators are all included in full-network execution time.

| Model | Full-network speedup range (median of 3 runs) | Accuracy on 10 images |
|---|---:|---:|
| MLP | 2.1940–2.1944× | 9/10 |
| CNN | 1.1339–1.1340× | 8/10 |

The 10-image accuracy here and the 100-image/model evaluation in the project status report are two distinct evaluation sets.
Bit-exact numerical PASS does not imply every predicted label matches ground truth. Small FC layers can run slower on the NPU than on the CPU.
All 10 app tests, 2 corrupted-image/weight negative tests (including recomputed checksums), the no-golden-loaded audit,
and weight-dependency checks PASS.
See [per-image results](../../demos/mnist_app/benchmarks/20261118_164611/RESULTS.md) and [how to run](../../demos/README.md).
The historical 15 November benchmark retains its separate HAL submit→ISR and base/fast scopes;
do not combine it with app polling measurements to infer R1/R2 speedup deltas.


## GEMM Layers from Real Activations and Weights

Operands are extracted from the digit-0 image in the demo set; CNN uses im2col/activations
computed by the golden model from the same image. Each row reports the median of 3 runs per mode.

| Layer | M × N × K | CPU cycles | CPU+NPU cycles | Speedup |
|---|---|---:|---:|---:|
| mlp_fc1 | 1 × 100 × 784 | 1,004,448 | 491,132 | 2.045× |
| mlp_fc2 | 1 × 10 × 100 | 13,937 | 27,287 | 0.511× |
| cnn_conv | 676 × 8 × 9 | 985,191 | 720,042 | 1.368× |
| cnn_fc | 1 × 10 × 1,352 | 166,747 | 191,729 | 0.870× |

Speedup = CPU cycles / CPU+NPU cycles; values below 1 mean the NPU path is slower than CPU-only.
The NPU+driver phase includes HAL/CSR setup, DMA, compute, and polling rather than bare compute alone.
Min/max values and individual run measurements are stored in JSON. At 100 MHz, 1 ms corresponds to 100,000 cycles.

## Data Provenance and Evidence

INT8 images and models come from `p3/04_trained_workloads/artifacts`, trained on
60,000 MNIST training images with calibration restricted strictly to training data. Provenance records store dataset URLs, SHA-256 digests,
and original test-set image indices. No retraining or synthetic random images were used for this table.
The checker regenerates all four operand pairs from the source image and model; forging a checksum alone cannot pass verification.
The independent audit runs without loading golden expectations into firmware, intentionally corrupts golden references, perturbs NPU weights,
and rejects unverified simulator binaries. Every intermediate tensor and logit must match the independent golden model.

- [Network results](../../demos/mnist_app/benchmarks/20261118_164611/summary.json)
- [GEMM results](../../demos/mnist_app/benchmarks/20261118_164611/gemm/results.json)
- [App validation](../../demos/mnist_app/APP_VALIDATION.json)
- [Independent audit](../../demos/mnist_app/audit_20261118_234140/AUDIT.json)
- [Two anti-tampering data tests](../../demos/npu_speedup/REAL_DATA_TESTS.json)

[Record list and SHA-256 digests](../DOCUMENTATION_SOURCES.json). Directory dates are in UTC; the execution crossed midnight on 18–19 November in Asia/Bangkok.
