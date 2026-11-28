# P2-03 integration checklist (R1, installed project)

Input packages: [P2-01 ABI 1.0](../01_register_abi_interfaces/README.md) and [P2-02 R1](../02_compute_timing_feeder/README.md). Source, generated header, numerical contract and their manifests are unchanged.

Behavioral gates completed:

- [x] Canonical CSRController, accepted snapshot and describe() stage payload; all five current_action fields checked against independent P1-03 planning before DDR access.
- [x] READ_A/B actual AXI bytes commit to scratchpad only after full-stage success; partial data never launches compute.
- [x] Existing edge-stepped compute and collector generate the bytes passed to WRITE_C; no synthetic output or replayed atomic DDR write.
- [x] Final B handshake required before controller DONE/IRQ. Tests hold final B unavailable for nine clocks.
- [x] AW and W operate independently; AW-first, W-first, concurrent and slave AWREADY dependent on WVALID all tested.
- [x] Per-channel source hold and stalls on all channels; random/periodic stalls preserve golden GEMM and input images.
- [x] Full FC 1x10x1352, CNN 676x8x9, tails 17x19x65 and 8x8x1; page-edge bases add bursts without data corruption.
- [x] RRESP/BRESP faults map existing errors 5/6, stop later stages, invalidate partial C and never produce DONE.
- [x] Local soft reset drains the already offered burst, then resets without later commands. Hard reset rejects stale old-runner work even after an identical new job.
- [x] Malformed RLAST is quarantined; expected beat count alone does not establish a clean drain/reset.
- [x] Protocol monitor rejects truncated traces, missing B, >16 beats, 4KiB crossing, invalid metadata and premature response VALID.
- [x] P2-01 28/28 Python/C and P2-02 38/38 tests rerun normally and with -O, zero skips. Fresh logs are in reports/; earlier packages retain their original logs.

Physical gates remain:

- [ ] Chosen Cheshire DATA/ADDR/ID widths, signal wiring and clock domains.
- [ ] Actual SRAM write/read port latency and AXI buffering implementation.
- [ ] RTL/VIP assertions, RID/BID errors, arbitrary slave timing and cmd/done backpressure.
- [ ] Reset isolation, malformed-response recovery, unresponsive targets and outstanding traffic drain (P2-04).
- [ ] RISC-V driver ordering, cache maintenance, IRQ routing and board validation.

Passing Python traces certify this behavioral profile only. The old 85-tile DMA-only test remains; the added integration tests separately prove numerical GEMM through the installed models.
