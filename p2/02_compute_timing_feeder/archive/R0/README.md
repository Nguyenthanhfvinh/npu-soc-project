# P2-02 — Compute Timing, Feeder & SRAM Interfaces (V0/R0)

This directory is a **standalone P2 MAS draft** that uses the existing P0 + P1-02/03/04 R1 numerical/tile contracts and **does not alter P2-01 ABI 1.0's 25 CSRs**. No P2-01 JSON schema was supplied here, so register-level wiring is an explicit integration gate.

## Contents

- `P2_02_COMPUTE_TIMING_MAS_V0.md` — proposed MAS, signal handshake, timing and verification gates.
- `diagrams/P2_02_COMPUTE_TIMING_V0.mmd` — editable Mermaid.
- `compute_timing_reference.py` — stdlib-only cycle-stepped PE/feeder model.
- `tests/test_compute_timing.py` — local functional and timing regression.
- `test_against_p102_p103.py` — optional cross-stage tests (project-relative paths or environment variables).
- `P2_02_TEST_RESULTS.txt` / `_OPT.txt`, `P2_02_CROSSCHECK_RESULTS.txt` — logs.
- `../../SHA256SUMS.txt` — package checksum manifest at ZIP root.

## Run

From this folder:

```bash
python -m unittest discover -s tests -v
python -O -m unittest discover -s tests -v
python test_against_p102_p103.py -v
```

If source paths differ from the expected project layout, set `P102_PATH` and `P103_PATH` to the existing P1 R1 Python references.

## Status

Python-only verification, **not RTL**. Next P2-03: AXI DMA timing/handshake/errors; then P2-04 Controller FSM and asynchronous transaction drain. Preserve P2-01 register ABI as source of truth.
