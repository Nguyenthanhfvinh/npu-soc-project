# P1-05 — Performance Analysis & HAS Review (NPU V0, R1)

This folder reviews the installed **P1-02 R1 / P1-03 R1 / P1-04 R1** references and derives **conditional ideal serialized** compute/data-movement budgets. It does not implement AXI timing or hardware.

## Contents

- [P1_05_PERFORMANCE_HAS_REVIEW_V0.md](P1_05_PERFORMANCE_HAS_REVIEW_V0.md): analysis, seven workload rows, selected MLP/CNN NPU-stage sums, risks and acceptance.
- [P2_HANDOFF_DECISIONS.md](P2_HANDOFF_DECISIONS.md): proposed P2 implementation decision checklist.
- [performance_reference.py](performance_reference.py): pure Python cycle/traffic model, input validation, CSV/JSON outputs.
- [CSV report](reports/P1_05_BUDGET.csv) and [JSON report](reports/P1_05_BUDGET.json): reproducible 100 MHz reference data.
- [Mermaid overview](diagrams/P1_05_NPU_SOC_OVERVIEW.mmd): editable diagram matching the HAS block.
- `tests/test_performance.py`: local handwritten checkpoints and invariants.
- `tests/test_cross_stage.py`: compares installed reference constants, exact 65,536-action boundary, planner/command tuples and burst counts when sibling source files are present.
- `P1_05_TEST_RESULTS.txt`, `_OPT.txt`: regression logs regenerated in this project against the installed P1-02/03/04 R1 models.
- `SHA256SUMS.txt`: checksums for package contents.
- [REVIEW_FIXES_R1.md](REVIEW_FIXES_R1.md): review findings, corrections and verification evidence.
- [archive/README.md](archive/README.md): original R0 artifacts.

## Folder integration (do not overwrite earlier releases)

Install this package at `p1/05_performance_has_review/`, adjacent to:

```text
p1/
  02_pe_array_dataflow/systolic_reference.py           # R1
  03_scratchpad_dma/scratchpad_dma_reference.py        # R1
  04_control_csr_integration/controller_reference.py  # R1
  05_performance_has_review/                           # this package
```

From `p1/05_performance_has_review`:

```bash
python performance_reference.py --out reports --clock-mhz 100
python -m unittest discover -s tests -v
python -O -m unittest discover -s tests -v
```

Expected in correctly installed project: **15 tests; OK; zero skips** in each mode. If preceding R1 folders are absent, cross-stage tests show **SKIP**, which is NOT a verified pass. No third-party packages required.

The seven report rows include the selected MLP FC1/FC2 and CNN Conv/FC shapes. `GEMM_32x16_K128` is an illustrative matrix workload, not the selected two-layer MLP. The report tests also compare committed CSV/JSON bytes with a fresh 100 MHz generation; use a different `--out` directory for other assumed clocks.

## Report interpretation

- The `*min` values are lower bounds **subject to explicit ideal 64-bit/100MHz assumptions**, **not measured** hardware latency.
- `compute_valid_k_cycles` counts only valid K (P1-02 ideal math).
- `compute_fixed_k_cycles` counts the whole 64-slot final chunk. P2 MUST select actual RTL tail schedule.
- The `bursts_at_page_aligned_bases` result additionally assumes **4KiB page-aligned** A/B/C bases (stricter than V0's 8-byte alignment contract).
- For other bus clocks/DDR stalls/AXI width, do not reuse the 100MHz wall time without re-modeling memory path.
- The NPU-only MLP sum is 44,056/44,824 cycles for valid/fixed K tails; CNN is 27,355/32,142 cycles. CPU fallback and realistic bus/software costs are excluded, so these are not end-to-end inference measurements.

## Current handoff status

The root/P1 README status tables identify P1-05 R1 as analytical/Python verified. The next proposed work is [P2-01 — register ABI and interfaces](P2_HANDOFF_DECISIONS.md). P1 physical/RTL sign-off remains open. Original P1-05 R0 files are preserved in `archive/R0/`; P1-02/03/04 source files and their archives are unchanged.

## Source provenance

- Internal baseline: P0 V0, P1-01, P1-02 R1, P1-03 R1, P1-04 R1.
- Primary public specifications: https://pulp-platform.github.io/cheshire/um/arch/ ; https://developer.arm.com/documentation/ihi0022/latest ; https://github.com/ucb-bar/gemmini.
