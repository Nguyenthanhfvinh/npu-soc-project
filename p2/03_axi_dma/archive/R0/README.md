# P2-03 — AXI4 DMA Timing & Error Handling (V0 R0)

Independent, self-contained MAS/Python reference following the project owner's P2-02 R1 (38/38 tests as reported). **No changes to P2-01 ABI 1.0 (25 registers).**

## Files

- `P2_03_AXI_DMA_MAS_V0.md` — architecture, five-channel protocol, faults, abort/drain, performance and RTL gates.
- `axi_dma_reference.py` — cycle-stepped serialized AXI4 DMA + legalizer + addressed memory + limited protocol checker; Python standard library only.
- `tests/test_axi_dma.py` — directed tests, stalls, error injection, action tuple mutation and 85-tile Conv DMA-only memory check.
- `diagrams/P2_03_AXI_DMA_V0.mmd` — editable diagram.
- `reports/` — test logs and quick metric report.
- `SHA256SUMS.txt` — archive integrity manifest.

## Run from the project root

```powershell
python -m unittest discover -s p2/03_axi_dma_timing/tests -v
python -O -m unittest discover -s p2/03_axi_dma_timing/tests -v
```

If extracted as the ZIP root (containing `p2/`), run in that directory. The tests use no third-party packages or external project imports.

## Installation

Copy `p2/03_axi_dma_timing/` into your existing project. **Do not overwrite** the P2-01 or P2-02 R1 directories. Add a link in the parent `p2/README.md` only after confirming your local layout.

## Verification boundary

The *installed* P2-01 ABI source and P2-02 R1 are on your Windows D: drive, not available in this runtime. This package tests a five-field stage adapter separately and does **not** assert a successful direct integration with those files or with RTL/AXI VIP. The 85-tile test verifies address/packed memory movement, not GEMM arithmetic/compute.

Suggested next phase: **P2-04 controller FSM, reset, outstanding-drain and IRQ integration**.
