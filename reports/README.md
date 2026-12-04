# NPU SoC V0 Report Index

> Update on 22 November 2026: executed on the physical board at 100 MHz, passing selftest 185/185 and 10,000 MNIST images. MLP 97.45%, CNN 97.59%; speedup 3.89× / 1.38×. P2–P4 and ZedBoard regressions rerun on 22 November: PASS; IP package `npu_zynq:1.1` was repackaged with RTL v2. [Current status and sources](../PROJECT_STATUS_REPORT.md). Earlier figures, tables, and exports below retain their original dates and scope and do not replace the new results.

Read in the order below to separate current status, project report material,
and execution evidence. Dated directory names mark milestone creation dates; actual
execution times come from `started_utc`/`finished_utc` inside each record and must not be inferred from directory names.

## 1. Documents to Open First

| Topic | Document |
| --- | --- |
| Real-MNIST app and benchmark, updated 19 November: 144 boots, full-network/layer speedup, accuracy on the exact image subset | [Real-data report](benchmark_real_mnist/README.md), [run demo](../demos/README.md) |
| Sources for the 18 November update, SHA-256 of R2 + ZedBoard 100 MHz records | [DOCUMENTATION_SOURCES.json](DOCUMENTATION_SOURCES.json) |
| ZedBoard Zynq-7020 PS + PL 100 MHz implementation (`.bit`, `.xsa`, `.elf`) | [fpga/zedboard/README.md](../fpga/zedboard/README.md) |
| Completed work and open items | [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) |
| Development process, architecture, design decisions, and bug fixes | [PROJECT_ENGINEERING_REPORT.md](PROJECT_ENGINEERING_REPORT.md) |
| Detailed architecture and flow: packing, PE timing, DMA, CSR/IRQ, reset, examples | [ARCHITECTURE_AND_FLOW.md](architecture/ARCHITECTURE_AND_FLOW.md) |
| Pre-R2 audit (15 November 08:32 UTC), retaining earlier report hashes | [PROJECT_STATUS_AUDIT.json](../PROJECT_STATUS_AUDIT.json) |
| IP package, APB/AXI4-Lite adapters, R2 blocks, and testbench | [INTEGRATION_GUIDE.md](../ip_package/npu_v1.0/INTEGRATION_GUIDE.md) |

## 2. Current Evidence by Category

| Evidence category | Record / report |
| --- | --- |
| Nangate45 ASIC: route, extracted timing, GDS, and DRC after antenna repair | [ASIC status](../asic/reports/STATUS.md), [antenna](../asic/reports/ANTENNA_FINDINGS.md) |
| Consolidated current CSR/ABI/latency/timing gate | [CSR gate](csr_width_20261021/verification.json) |
| Vivado setup/hold, utilization, and constraints | [TIMING_REPORT.md](csr_width_20261021/TIMING_REPORT.md) |
| Directed boundary, random, and post-RTL-change regressions | [Validation report](csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md) |
| Combinational equivalence via decomposed proofs | [Composed equivalence](csr_width_20261021/composed_verification.json) |
| Generic RTL/SVA regression | [P4 record](../p4/reports/verification.json) |
| HAL → wrapper/PLIC/SRAM RTL | [HAL/RTL record](../p4/platform_integration/reports/verification.json) |
| RV64 firmware executing on CVA6/Cheshire RTL | [CPU/RTL record](soc_boot_20261018/verification.json) |
| Cycles and bus occupancy in simulation | [metrics.json](soc_boot_20261018/metrics.json) |
| CPU-only vs. NPU on CVA6/Cheshire RTL (remeasured 15 November 2026, fenced measurement points) | [Benchmark](benchmark_20261111/README.md) |
| Trained MNIST/backend parity and provenance | [P3-04](../p3/04_trained_workloads/README.md) |
| Rerun P0/P1 with metadata | [Structured cleanup record](technical_cleanup_20261018/p0_p1_regression.json) |
| Full-SoC Zynq-7020 PS + PL 100 MHz FPGA build (ZedBoard) | [ZedBoard build](../fpga/zedboard/README.md), [SoC record](../fpga/zedboard/reports/soc_100mhz/implementation.json), [verification](../fpga/zedboard/reports/verification.json) |

The `normal.json`/`optimized.json` files and logs referenced by the records are actual execution results;
`freshness/` records `--check` runs. Do not sum them as new test executions.
Yosys cell estimates and Vivado routed utilization come from two separate flows.

Diagram sources for the architecture chapter:
[SoC](architecture/diagrams/01_soc_architecture.mmd),
[datapath](architecture/diagrams/02_npu_datapath.mmd),
[job sequence](architecture/diagrams/03_job_sequence.mmd),
[fault/recovery](architecture/diagrams/04_fault_recovery.mmd).
Inline diagrams in the flow document are checked for parity against these Mermaid files.

## 3. Report Retention Rules

Maintain only the current version. Do not create `before` directories, audit copies, or report snapshots
on every edit. JSON records, execution logs currently backing PASS claims,
routed checkpoints, and fixed equivalence test inputs remain required evidence.

- `architecture/`: architecture, operating principles, and Mermaid diagrams.
- `csr_width_20261021/`: CSR equivalence evidence, freshness checks, and current routed timing.
- `soc_boot_20261018/`: CVA6/Cheshire boot logs, firmware, normal/`-O` results, and current DDR/reset proofs.
- `technical_cleanup_20261018/p0_p1_regression.json`: current P0/P1 execution record.
- [Equivalence test inputs](../tools/csr_width/reference/README.md): original RTL and fixed expected outputs, not report backups.

Two snapshot paths still referenced by package documentation contain only redirects
to the current records; they do not retain obsolete report data.

## 4. Scope of the 18 November 2026 Documentation Update

The current consolidated summary draws figures from [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md)
and the hash-bound record list in [DOCUMENTATION_SOURCES.json](DOCUMENTATION_SOURCES.json)
(including the 100 MHz OOC/SoC/regression records of the [fpga/zedboard](../fpga/zedboard/README.md) branch).
P0–P3 HAS/MAS, the approved contract, and reference models retain their verified baselines;
their sequential models are not replaced with R2 measured cycles. Archive, R1,
review, and worklog sections retain their historical milestones. Overview documents, current architecture docs, project report materials,
the English specification, the IP integration guide, and execution summaries have been synchronized or annotated to indicate
which results have been superseded. Execution timestamps and logs are never modified to update documentation.

Regenerate the status tables after verifiers complete:

```powershell
python tools/update_documentation.py
```

As of 22 November 2026, a single specification is maintained: NPU_IP_HAS_v1.0 (revision "1.0, unified" dated 22 November, 68-page PDF, 23 figures).
The pre-R2 audit JSON remains the record of the earlier publication; updating documentation does not
turn old audit hashes into a new PASS gate.
