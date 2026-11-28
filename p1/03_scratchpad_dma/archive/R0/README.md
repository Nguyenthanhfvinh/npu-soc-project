# P1-03 — Scratchpad Memory & DMA V0 · R0

This package continues from the **signed-INT8 / INT32 output-stationary P1-02 R1** baseline, without modifying P1-02. It is a P1 architectural proposal with functional Python validation; NOT an AXI RTL simulation, timing proof, or FPGA result.

## Files

- `P1_03_SCRATCHPAD_DMA_HAS_V0.md` — proposed hardware architecture, memory layout, AXI DMA path, timing assumptions and gates.
- `diagrams/P1_03_SCRATCHPAD_DMA_V0.mmd` — editable subsystem diagram.
- `scratchpad_dma_reference.py` — packed A/B tile builder, planned bus transactions, burst splitter, raw INT32 C unpacking, functional regression.
- `P1_03_TEST_RESULTS.txt`, `P1_03_TEST_RESULTS_OPT.txt` — Python normal/optimized regression.
- `P1_03_P102_CROSSCHECK.txt` — optional 32-case arithmetic cross-check against P1-02 R1.
- `test_against_p102.py` — run cross-check when P1-02 lives in sibling project folder.
- `SHA256SUMS.txt` — checksums of package members.

## Install into your project

Unzip the package into `p1/03_scratchpad_dma/` (keep the `diagrams/` child). Do not overwrite `p1/02_pe_array_dataflow/` or its `archive/R0/`.

## Test commands

```bash
python scratchpad_dma_reference.py
python -O scratchpad_dma_reference.py
python test_against_p102.py
```

The final command requires `../02_pe_array_dataflow/systolic_reference.py` to exist. The numerical comparison targets P1-02's `matmul_ref` and `ideal_systolic_gemm`; it is *not* a bus/RTL/CSR validation.

## Key baseline decisions

8×8 PE, K_TILE=64, one A scratchpad (512B), one B scratchpad (512B), one C output buffer (256B); per-PE 32-bit local registers are physically separate. 64-bit AXI4 master is an assumption. Transfers are one at a time; no ping-pong overlap. CPU prepares fixed-size zero-padded packed DDR tiles.

Next: **P1-04 — CSR, Controller, IRQ & Cheshire Integration**.
