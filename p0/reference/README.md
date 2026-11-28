# P0 reference — migrated to V0

Active API: signed INT8 × INT8 → raw signed INT32 only. GEMM has no bias,
shift, activation or output clamp arguments. K_TILE=64, M≤1024, N≤256,
K≤4096; ceil(M/8)*ceil(N/8)*(3*ceil(K/64)+2)≤65536.
Bias, requantization, im2col, pooling and argmax are CPU-only helpers.
The V0 baseline supersedes historical P0-R1 requirements. Original bytes
are in reports/technical_cleanup_20261018/before/p0/reference/ at project root.

model/npu_reference.py exports model/v0_reference.py. NumPy is required here.

Run from root:

    python -m unittest discover -s p0/reference/tests -v
    python -O -m unittest discover -s p0/reference/tests -v
    python tools/cleanup/run_p1.py --check

20 tests include K4096, action boundaries, CPU rounding/saturation and all
20 independent P3-01 vectors. Structured evidence: reports/verification.json.
