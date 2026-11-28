# P1-02 — Compute Engine V0, Revision R1

This folder is the corrected P1-02 package after the code/HAS review.

## Files

- [P1_02_COMPUTE_ENGINE_V0.md](P1_02_COMPUTE_ENGINE_V0.md) — HAS architecture (R1), separate continuous-K vs drained-K cycle tables and gate status.
- [diagrams/P1_02_COMPUTE_ENGINE_V0.mmd](diagrams/P1_02_COMPUTE_ENGINE_V0.mmd) — editable Mermaid compute-only block diagram; kept identical to the HAS Mermaid block.
- [systolic_reference.py](systolic_reference.py) — pure Python V0 numerical contract + ideal cycle-stepped systolic tile and full multi-tile GEMM.
- [P1_02_TEST_RESULTS.txt](P1_02_TEST_RESULTS.txt) — regular Python regression log from the installed R1 model.
- [P1_02_TEST_RESULTS_OPT.txt](P1_02_TEST_RESULTS_OPT.txt) — Python `-O` regression log (checks cannot be bypassed with optimization).
- [REVIEW_FIXES_R1.md](REVIEW_FIXES_R1.md) — issue-by-issue verification summary.
- [archive/README.md](archive/README.md) — preserved R0 artifacts.

## Run

Run from this folder with Python 3 (standard library only):

```bash
python systolic_reference.py
python -O systolic_reference.py
```

Both commands must report `Ran 19 tests` and `OK`.

## Proven / not proven

**Python model passed:** signed INT8 validation, K <= 4096, error handling with ValueError, skew/delay schedule, K-chunk accumulation, output tiling (including 1x10 and 17x19), and analytical compute-wave cycles. The example K=1352, K_TILE=64 yields 3,320 cycles for D=8 under serialized drain.

**NOT tested:** RTL implementation, CSR/interrupt, START-while-BUSY, hardware reset/recovery, AXI DMA correctness, physical clock/timing or DDR performance. These remain P2/P3/P4 and P1-03/P1-05 gates.

The preexisting P1-02 R0 files are preserved in `archive/R0/`. The active files in this folder are R1, imported from the reviewed Downloads package; project-relative links and diagram placement were adapted to the existing folder structure.

Parent documents: [V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) and [P1-01 HAS](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md). Next: [P1-03 — Scratchpad & DMA](../03_scratchpad_dma/README.md).


## Technical cleanup — 2026-10-18

Native WSL normal/-O reruns now have structured results in reports/verification.json (optimization, UTC start/finish, zero skips, exact test IDs and SHA-256 log hashes). Legacy text logs were regenerated from actual execution; original bytes remain in the root cleanup snapshot. SHA256SUMS.txt covers all active package files including logs and archives. Run python tools/cleanup/run_p1.py --check from the project root for the 9/9 manifest audit.
