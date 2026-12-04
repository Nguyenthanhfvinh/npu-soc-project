# HAL-driven Platform Wrapper — WSL results

**Current record update:** PASS; started UTC `2026-11-15T09:40:34.338612+00:00`, finished UTC `2026-11-15T09:43:42.651947+00:00`.
Source: [verification.json](verification.json), SHA-256 `d4901272fd16530be918952475c8657350d0d6a567558af5fe8712b8d95fd6d5`.
RTL R2 enables ping-pong; the old times/hashes in the history section do not confirm current freshness.


PASS in normal Python and -O; 0 skip, 0 SVA failure.

- 20/20 golden GEMM vectors relocated through the HAL, RTL and PLIC source 58.
- 7/7 rejection cases issue no MMIO/DMA, including the exact-cap fixture exceeding 4 MiB.
- 2/2 fault recovery: missing RLAST and early B before the physical commit; the owner is kept,
  ACK is blocked while not clean, late R/B are suppressed and the recovery job runs correctly.
- 200 trained networks/mode, 400 actual RTL GEMM jobs, 2,300 intermediate tensors;
  MLP 99/100, CNN 97/100 on the pinned held-out subset.
- 3 production RAMB36E2, SRAM byte-mask/CE/read test PASS; Yosys check 0 errors.
- Composed gasket/fence bounded safety proof PASS 40 clocks, payload abstraction.
- Generic P4 70 executions/mode and 18 freshness checks PASS.

This is a host HAL + asserted RTL/PLIC/vendor SRAM + backing-memory commit endpoint.
No CVA6 boot yet, no DDR silicon/unbounded whole-fabric proof yet, no FPGA/timing yet.
Details and hashes: PROJECT_STATUS_AUDIT.json, reports/verification.json.


## Next CPU RTL milestone

The host HAL suite above still has its own scope. The project now has a
[CVA6/Cheshire boot suite](../../soc_boot/README.md) that runs RV64 firmware, an ISR and the full
trained workload on the CPU RTL. See the [new report](../../../reports/soc_boot_20261018/EXECUTION_SUMMARY.md)
and PROJECT_STATUS_REPORT.md for the CPU/DDR reset gates that have been achieved and the VCU118 timing
that is still BLOCKED because of missing device support. Do not use the earlier host suite's sentence
“No CVA6 boot yet” to describe the current overall status.
