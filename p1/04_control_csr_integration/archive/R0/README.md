# P1-04 — Control & Interrupt V0 (R0)

**Status:** Proposed HAS with Python behavioral verification; not RTL/AXI sign-off.

## Files

- `P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md` — brief but implementation-oriented HAS with provisional offsets, FSM and error semantics.
- `controller_reference.py` — pure Python Regbus-like register behavior and one-job FSM; includes unit tests.
- `test_against_p103.py` — semantic comparison against sibling `../03_scratchpad_dma/scratchpad_dma_reference.py` R1; requires that existing project directory.
- `diagrams/P1_04_CONTROL_ARCH.mmd`, `diagrams/P1_04_FSM.mmd` — editable block/FSM diagrams.
- `P1_04_TEST_RESULTS.txt`, `P1_04_TEST_RESULTS_OPT.txt`, `P1_04_P103_CROSSCHECK.txt` — generated proof logs.
- `PARENT_README_UPDATES.md` — copy/paste status entries for root and `p1/README.md`; parent files are not overwritten.
- `SHA256SUMS.txt` — file integrity manifest.

## Install

Extract `p1/04_csr_controller/` in the same project that already contains the reviewed `p1/02_pe_array_dataflow/` R1 and `p1/03_scratchpad_dma/` R1. No edits are required in the earlier modules.

## Re-run tests

```bash
python p1/04_csr_controller/controller_reference.py
python -O p1/04_csr_controller/controller_reference.py
python p1/04_csr_controller/test_against_p103.py
```

These are Python model tests only. They do not exercise actual Regbus/AXI waveforms, IRQ routing to PLIC, SRAM cycle ports, hardware resets or FPGA timing.

## Next

P1-05 — Performance budget, HAS integration review and architecture sign-off planning. P2 MAS later freezes offsets, bit-fields, read/write response details, timeouts and reset/abort/drain.
