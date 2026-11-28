# P2-04 V0 R1 — Review Fixes

Status: original R1 review fixes plus installed live Python binding. See [LIVE_INTEGRATION_REPORT.md](LIVE_INTEGRATION_REPORT.md): INT-01…INT-09 pass normally and with -O; hardware/physical isolation sign-off remains open.

## Fixes

1. **Concurrent stale completion / READY handshake:** `step()` captures the pre-edge offer; processes old completion separately; stale token cannot lose newly accepted stage.
2. **SOFT_RESET with pending stalled VALID:** enters QUIESCE with latched pending offer; retains VALID and payload, accepts exactly once, waits for quiesced completion; does not jump to IDLE.
3. **FAULT_HOLD ownership:** previously latched protocol-fault ownership remains until a separate verified isolation gate, never cleared by an ordinary subsequent callback even with `quiesced=True`.
4. **P2-01 ABI event semantics:** W1C DONE/ERROR ack clears pending terminal event without resetting IRQ enable or COMMAND_REJECT. SOFT_RESET clears IRQ enables and rejection after safe quiesce. Separate `w1c_reject` event abstraction. No MMIO offsets changed.
5. **Manifest:** exact SHA256 lists for active package and archive, both root and module directory. R0 preserved byte-for-byte under `archive/R0`.

## Verification gates

- **42/42** controller unit tests normal Python and `-O`.
- **5/5** P1-03 R1 full action tuple crosscheck groups normal Python and `-O`.
- Those original 42+5 tests alone were not live integration. The added nine INT cases now exercise actual installed CSR/AXI/compute classes and data.
- Important open hardware issue: if SOFT_RESET happens with VALID asserted but READY held permanently low, QUIESCE cannot finish without adapter-supported cancellation/acceptance and physical drain.
- External `report_verified_isolation(True)` is a test stimulus standing for hardware proof, not an implemented AXI recovery mechanism.

## Local test commands

```powershell
python -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python -O -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python p2/04_controller_fsm_reset/test_against_p103.py -v
python -O p2/04_controller_fsm_reset/test_against_p103.py -v
```

For installed P2-01/02/03 R1, keep their existing sources intact and execute their own regressions. No test in this folder silently claims they were invoked.

## Local project installation

R1 was imported into the Windows project after checking its distribution and module manifests and confirming that the supplied R0 archive matches all 11 previous local files. The four reported fixes are covered by the installed 42-test unit suite; the 5 P1-03 crosscheck groups also run against this project's source.

The unchanged P2-01/02/03 suites are explicitly rerun in both modes (28/38/63 tests, zero skips), with logs here. The original import status is preserved in [LOCAL_UPDATE_REPORT.md](LOCAL_UPDATE_REPORT.md). Subsequent work added the real live adapter and nine INT cases; current Python gate closure, source identities and physical limits are in [LIVE_INTEGRATION_REPORT.md](LIVE_INTEGRATION_REPORT.md).
