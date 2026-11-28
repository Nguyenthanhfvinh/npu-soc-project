# Current execution summary — p3/04_trained_workloads

**PASS**, native WSL/Linux.

Started UTC: 2026-10-18T11:12:24.834326+00:00

Finished UTC: 2026-10-18T11:17:56.234402+00:00

| Model/mode | Correct/held-out | Accuracy | Intermediate tensors |
|---|---:|---:|---:|
| mlp/normal | 99/100 | 99% | 1000 |
| cnn/normal | 97/100 | 97% | 1300 |
| mlp/optimized | 99/100 | 99% | 1000 |
| cnn/optimized | 97/100 | 97% | 1300 |

All intermediate tensors/logits/predictions agree across independent golden, Python-live NPU+C11 and actual SystemC+C11. 400 GEMM/backend/mode, 800 actual jobs/mode across two backends. Validation subset is not full-test-set or population accuracy.

Verification record SHA-256: `52d67b0670bf0729919f3a6c3d2c21f7c38c64ad7b72f0183060873a77e4cf01`.

No CVA6 boot, real cache/PLIC, physical isolation, primitive SRAM timing or FPGA sign-off is implied.
