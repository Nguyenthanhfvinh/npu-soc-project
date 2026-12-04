# Documentation guide — 4 December 2026

> Current status: CIFAR-10 has integrated VGU, window generator and pool/pack. Final routing on 4 December has results and artifact hashes; A2, Gate 5 and CIFAR-10 board measurements remain open. See [current progress](PROJECT_STATUS_REPORT.md) and [handoff](reports/CIFAR10_RUN_HANDOFF.md). The text below describes the November baseline.

> Update on 22 November 2026: the board has run at 100 MHz, with selftest 185/185 and MNIST on 10,000 images. MLP 97.45%, CNN 97.59%; speedup 3.89× / 1.38×. P2–P4 and ZedBoard regressions rerun on 22 November: PASS; the `npu_zynq:1.1` IP package has been repackaged with RTL v2. [Current status and sources](PROJECT_STATUS_REPORT.md). Older figures/tables/exports below retain their original dates and scope and do not supersede the new results.

| Purpose | Current documentation |
|---|---|
| CIFAR-10 integration and remaining board work | [Phase E](p3/10_integration/E_SUMMARY.md) · [Final implementation](p3/10_integration/VIVADO_FINAL.md) · [Handoff](reports/CIFAR10_RUN_HANDOFF.md) |
| Window generator: specification and recorded gates | [Specification](p3/08_window_gen/SPEC.md) · [Gate B](p3/08_window_gen/GATE_B_DECISIONS.md) · [Gate 4](p3/08_window_gen/GATE4_DECISIONS.md) |
| Pool/pack: specification and qualification | [Specification](p3/09_pool_pack/SPEC.md) · [System qualification](p3/09_pool_pack/reports/C_SYSQUAL.md) |
| Explore recorded PE operations and waveforms offline | [Systolic trace viewer](demos/systolic_viewer/README.md) |
| Project status and open gates | [Status report](PROJECT_STATUS_REPORT.md) |
| MNIST and selftest results on ZedBoard | [Board evaluation](fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) |
| Open the app, rerun and check benchmarks | [Demo guide](demos/README.md) |
| Architecture, datapath, DMA, CSR and recovery | [Window generator architecture](p3/08_window_gen/ARCHITECTURE.md) · [Pool and pack architecture](p3/09_pool_pack/ARCHITECTURE.md) |
| **Architecture specification (the sole version)** | `NPU_IP_HAS_v1.0` — Markdown, Word and PDF kept outside this repository |
| Vietnamese thesis report, data appendix and sources | Thesis documentation set kept outside this repository |
| RTL IP package and integration instructions | [Integration guide](ip_package/npu_v1.0/INTEGRATION_GUIDE.md) |
| ZedBoard 100 MHz, bitstream and firmware | [ZedBoard](fpga/zedboard/README.md) |
| ASIC Nangate45 and sign-off limitations | [ASIC status](asic/reports/STATUS.md) |

## Remaining documents named V0/R0/R1

V0 is the INT8 GEMM product version; P0–P4 are specification, modeling and RTL phases.
They describe different layers, rather than replacement versions of the same report.
Some files in `p1/*/archive` and `p2/*/archive` are used by tests or SHA256 manifests.
Sources in the HAS manifest, kept outside this repository, also need to be retained to check the exported Word/PDF files.
These are inputs/evidence, rather than introductory project documentation.

Since 22 November 2026, there has been only one architecture specification: `NPU_IP_HAS_v1.0` (md/docx/pdf), kept outside this repository.
The English specification content and the `NPU_HAS_v0.2` export have been merged into that external document. The 15 November benchmark is a separate
IRQ/base/fast experiment; the new MNIST set uses polling. Do not mix the two datasets.

## Cleanup completed

Removed 14 obsolete duplicates/backups/exports. Their paths, hashes and sizes before
deletion are recorded in the [documentation cleanup log](reports/DOCUMENT_CLEANUP.json).
Current execution records, models, RTL and benchmark data were preserved.
