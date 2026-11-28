# P3-04 — Trained V0 MLP/CNN evaluation

This package closes the synthetic-only evaluation gap with real supervised MNIST
weights and a fixed held-out subset. It preserves the approved P3-02 numeric
profile: zero-point0, per-tensor symmetric weights[-127,127], INT8 activations,
INT32 bias before half-away-from-zero requantization, ReLU/pool on CPU, raw INT32
final logits and smallest-index argmax ties. Core ABI and arithmetic are unchanged.

`train.py` trains from all 60,000 training examples (MLP8 epochs, CNN6 epochs,
NumPy Adam, fixed seeds). Calibration uses the first512 training examples only.
Validation is100 held-out MNIST test images, first10 of each class; it is not
used to select weights, epochs or scales. Pixel adapter is integer `pixel>>1`.
Profiles are MLP784→100→10 and NHWC28×28×1→Conv3valid8→ReLU→Pool2→FC10.
Model/scales/M0/S/checkpoints/training provenance and SHA-256 are in `artifacts/`.

`trained_golden.py` uses independent golden math. `verify_trained.py` compares
every intermediate tensor and final logits/argmax with two actual paths:
P2 live GEMM+C11 CPU and SystemC/TLM GEMM+C11 CPU. Both feed actual prior layer
outputs into the next job. It runs100 examples/model in normal and optimized
Python, with no skips. The integer and float subset results are recorded
separately; a100-example subset does not establish full-test-set accuracy.

```bash
python p3/04_trained_workloads/verify_trained.py --run
python p3/04_trained_workloads/verify_trained.py --check
python -O p3/04_trained_workloads/verify_trained.py --check
```

Training requires NumPy. Verification uses the installed standard-library
goldens plus GCC/CMake/SystemC; trained parameters are artifacts, never trained
again during inference. Each backend executes400 GEMM jobs (200 networks) per
mode; Python and VP together execute800 actual jobs per mode. Tensor hashes
and predictions are in `reports/normal.json` and `optimized.json`.

MNIST data: Yann LeCun and Corinna Cortes, CC BY-SA3.0 as documented by
[Keras MNIST loader](https://github.com/keras-team/keras/blob/master/keras/src/datasets/mnist.py).
Pinned archive SHA-256:
`731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1`.
The100 input images/labels here are a selected MNIST subset; attribution and
[CC BY-SA3.0 terms](https://creativecommons.org/licenses/by-sa/3.0/) accompany
their redistribution. This package reports functional/accuracy evidence on host,
not CVA6 execution, board performance or physical isolation proof.
