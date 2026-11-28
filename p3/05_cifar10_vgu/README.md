# P3-05 — VGU v1 CIFAR-10 workload specification

Specification package for the sequential INT8 CIFAR-10 CNN with an inline VGU
(bias, requantization, clamp/ReLU, INT8 packing after the final K chunk).

| File | Content |
|---|---|
| [SPEC.md](SPEC.md) | Graph, input representation, tensor layouts, numerical contract, tails, parity, accuracy, evaluation inputs and timing boundaries with requirement IDs (VGU-W/I/L/Q/T/P/A/E/M). |
| [GATE1_DECISIONS.md](GATE1_DECISIONS.md) | Open decisions D-01..D-10, Gate 1 request and decision log. |
| [graph.json](graph.json) | Machine-readable proposed graph and hardware limits. |
| [derive_contract.py](derive_contract.py) | Derives GEMM shapes, schedule, buffer sizes, traffic and numeric bounds. |
| [reports/derived.json](reports/derived.json) | Output of the derivation, checked against graph.json. |

```bash
python p3/05_cifar10_vgu/derive_contract.py --check
```

The script uses the standard library only and touches no hardware. No checkpoint,
dataset or board artifact exists in this package yet; those follow Gate 1.
The MNIST packages P3-02/P3-04 remain the legacy regression and are unchanged.
