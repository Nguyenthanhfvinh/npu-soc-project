# P2-03 — AXI DMA Timing & Integration (V0, R1)

Reviewed and integrated against the installed P2-01 ABI 1.0 and P2-02 R1. This behavioral model has independent AW/W handshakes, one offered/active burst at a time, 64-bit aligned transfers, full-width strobes and no read/write overlap. No existing CSR, compute source or earlier package manifest is changed.

- [MAS](P2_03_AXI_DMA_MAS_V0.md) — channel behavior, stage mapping, abort/quarantine and timing assumptions.
- [DMA reference](axi_dma_reference.py) — burst planner, five-channel edge traces, addressed memory and independent protocol checker.
- [Installed GEMM bridge](controller_dma_integration.py) — actual controller actions, AXI data, P2-02 compute/collector and independent P1-03 golden results.
- [Integration checklist](P2_01_P2_02_INTEGRATION_CHECKLIST.md) and [R1 change report](REVIEW_FIXES_R1.md).
- [Diagram](diagrams/P2_03_AXI_DMA_V0.mmd) — identical to the MAS architecture block.
- `tests/` — **63 tests**: 34 adapted original tests, 15 regression cases, 12 installed integration cases and 2 reproducible-report checks.
- [Performance report](reports/P2_03_PERF_REPORT.json), local normal/optimized logs and P2-01/P2-02 regression logs in `reports/`.
- [Archive](archive/README.md) — the original 10 R0 files; `SHA256SUMS.txt` covers active and archived files except itself/caches.

From the project root, with Python 3.10+ (standard library):

```powershell
python -m unittest discover -s p2/03_axi_dma/tests -v
python -O -m unittest discover -s p2/03_axi_dma/tests -v
python p2/03_axi_dma/generate_reports.py --check
python p2/01_register_abi_interfaces/generate_abi.py --check
python -m unittest discover -s p2/01_register_abi_interfaces/tests -v
python -O -m unittest discover -s p2/01_register_abi_interfaces/tests -v
python -m unittest discover -s p2/02_compute_timing_feeder/tests -v
python -O -m unittest discover -s p2/02_compute_timing_feeder/tests -v
```

Expected: P2-03 **63/63**, P2-01 **28/28**, P2-02 **38/38**, each mode, zero skips. GCC on PATH is needed for P2-01's host C11 test. Earlier sibling sources must be installed; no optional SKIP substitutes for integration. Regenerate the report with `python p2/03_axi_dma/generate_reports.py`.

`DMASession.outputs()` exposes AR/AW/W before the edge. `tick(Signals(...))` records all five channels at that clock; source VALID/payload is independent of target READY. Policy callbacks may inspect outputs, including a slave waiting for WVALID before AWREADY. Accepted W before AW is buffered in the modeled target; its data commits after AW acceptance. Completion always waits for B on writes. The generic transport accepts beat-aligned lengths; the checked stage adapter enforces A/B=512 B and C=256 B.

`protocol_trace_check(trace)` requires a complete, drained trace. For a deliberately unfinished capture use `require_complete=False`; it still checks protocol, width, 4KiB/16-beat limits and held payloads. Read errors drain the current well-formed burst; abort prevents subsequent bursts. Malformed RLAST is quarantined: local result is invalid and the integration bridge refuses to acknowledge clean completion/reset. Physical recovery remains P2-04 work.

No-stall reference: a 512 B read is 68 clocks, a 256 B write is **34** clocks because AW and first W overlap. Conditional serial compute+DMA subtotals are **9,482** for 1x10x1352 and **19,295** for 676x8x9. These are behavioral clocks with instantaneous target memory, page-aligned bases and no CSR/dispatch/software cost; they are not measured latency.

Status: MAS/Python integrated and regression-verified. RTL, actual AXI IDs/width/clock, SRAM bus adapter, physical reset isolation, cache/IRQ/SoC integration and FPGA timing remain unverified. Next: **P2-04 — controller implementation and physical reset/drain**. See [P2 status](../README.md).
