# P3 — Independent golden, quantized inference and SystemC

| Step | Scope / evidence |
|---|---|
| [P3-01](01_golden_model_vectors/README.md) | 20 GEMM artifacts; 23=20+3 actual live runs;21 CSR request cases;38 unit tests/mode |
| [P3-02](02_quantized_mlp_cnn/README.md) | Approved synthetic V0 profile;43 tests and5 whole networks/10 GEMM/56 tensors per mode |
| [P3-03](03_systemc_tlm_vp/README.md) | Actual C++17/SystemC LT;24 directed tests Release and Debug+UBSan normal/-O; five synthetic networks/mode |
| [P3-04](04_trained_workloads/README.md) | Real supervised MNIST MLP/CNN;100 held-out examples/model; every tensor/logit checked across golden, live Python+C11 and SystemC+C11 |
| [P3-05](05_cifar10_vgu/README.md) | VGU v1 CIFAR-10 CNN and numerical contract specification; proposed, awaiting Gate 1 |

Current mutable records are native WSL evidence. Pre-cleanup Windows blocked
records are preserved in reports/technical_cleanup_20261018/before/ at root;
the old WSL snapshot remains intact. P3-03 now recursively checks the active
P3-02/P3-01/P2-05 chain rather than binding only to the frozen snapshot.

P4 actual RTL/AXI simulation is a separate gate. No host/SystemC/RTL test proves
CVA6 boot, cache/PLIC routing, authentic physical isolation or FPGA timing.
