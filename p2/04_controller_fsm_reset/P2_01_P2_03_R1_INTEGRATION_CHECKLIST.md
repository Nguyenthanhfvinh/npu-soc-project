# P2-04 → installed P2-01/02/03: live Python gate

**PASS: INT-01…INT-09, normal and -O, zero skips.** Evidence: [live report](LIVE_INTEGRATION_REPORT.md), [adapter](controller_fsm_live_integration.py), [tests](test_controller_fsm_live.py), text/JSON logs in reports/. This is behavioral integration closure, not physical/RTL sign-off. P2-05 remains unimplemented.

The actual ABI is [spec/npu_csr_abi.json](../01_register_abi_interfaces/spec/npu_csr_abi.json), with generated [include/npu_csr.h](../01_register_abi_interfaces/include/npu_csr.h). No upstream source, offset, register bit or version is changed.

## Completed behavioral checks

- [x] Actual P2-04 Controller owns valid/ready and token. Its accepted five-field tuple is checked against live CSR and independent P1-03 before data access. READY hold cannot create an engine (INT-01/03/09).
- [x] Real P2-01 CSRController handles START validation, snapshots, masks, rejection, W1C and pre-edge readback. Bad START never begins FSM data work (INT-09).
- [x] Real P2-03 DMASession accepts independent AW/W, stalls and page splits. Only successful full READ commits scratchpad data; actual collector bytes drive W (INT-01…07).
- [x] Real P2-02 TileWave handles arithmetic, validity masks, K chunks, CE freeze and collect. MAC counts, C padding and all memory images are scored (INT-01/02/03).
- [x] Full FC 1x10x1352, CNN 676x8x9, tails and K=4096 match independent golden; no source/data shortcut (INT-01/02).
- [x] RRESP/BRESP faults stop future stages, map existing ABI errors, and invalidate partial C (INT-04/05).
- [x] Offered VALID survives SOFT_RESET before READY, then drains exactly the real offered stage/burst. Reset during AR/R, CE-held compute, AW/W/B and collect never emits ghost DONE (INT-06/07).
- [x] A stale callback on a new handshake cannot swallow acceptance; unproven matching completion cannot bypass actual engine progress (INT-03/09).
- [x] Malformed RLAST, including after RRESP error, causes real quiesced=False and FSM FAULT_HOLD. Ordinary callbacks/W1C/START/reset cannot clear ownership. Explicit external isolation input uses the existing FSM recovery gate (INT-08).
- [x] Terminal ack preserves IRQ masks/rejection; soft reset clears them only after drain. Final-B W1C/START/STATUS races retain actual CSR edge semantics (INT-09).
- [x] JSON records each INT result and actual module fingerprints. Discovery includes 42 unit + same 9 live cases (51); 5 P1-03 groups and unchanged P2-01/02/03 28/38/63 suites pass in both modes. ABI/report --check and manifests verify.

## Physical gates still open

- [ ] Prove actual RTL command/completion handshakes, source stability and stale-done suppression; Python tokens are not AXI IDs.
- [ ] Establish physical SRAM/collector and bus port timing; the existing collector is a batched 32-write model.
- [ ] Implement reset isolation, permanently-low READY/unresponsive target policy and malformed-traffic recovery. Timer or callback alone is not proof.
- [ ] Exercise physical RID/BID, early/extra responses, asynchronous reset and arbitrary target concurrency with a real BFM/VIP. Existing P2-03 monitor unit tests cover premature responses; this harness does not replace a hostile external slave VIP.
- [ ] Verify SoC map, cache maintenance, CPU ordering, IRQ routing, synthesis/timing and FPGA behavior.

FAULT_HOLD projection is documented in the live report: existing BUSY|QUIESCE status, error code/IRQ, and a persistent fault source dominating W1C. There is no new MMIO encoding. report_verified_isolation(True) remains an explicitly trusted external simulation stimulus; the old real DMA object's quiesced flag is never rewritten to pretend physical recovery.
