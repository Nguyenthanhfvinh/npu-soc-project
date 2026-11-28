# P2-04 — Controller FSM, Reset & Drain (V0, R1 + Live Integration)

Corrected FSM and live binding to the installed P2-01/02/03 models. **INT-01…INT-09 Python gate passed** normally and with `-O`, zero skips. ABI 1.0 / 25 registers and upstream sources remain unchanged. P2-05 MAS and P3 VP now exist; initial RTL is in P4. Physical reset/isolation and SoC sign-off remain open. The active FSM uses IsolationPins/isolation_edge with two qualified samples; the old boolean recovery API is removed.

Files:
- [MAS](P2_04_CONTROLLER_FSM_RESET_MAS_V0.md) — R1 handshake, QUIESCE, FAULT_HOLD ownership and W1C semantics.
- [Reference](controller_fsm_reference.py) — cycle-edge stage model with `valid/ready`, token, abort and recovery gate.
- [Tests](tests/test_controller_fsm.py) — 42 unit tests; regular and `-O`.
- [Live adapter](controller_fsm_live_integration.py) — actual Controller, CSRController, TileWave, DMASession and ImageMemory; no replacement FSM/DMA.
- [INT-01…INT-09](test_controller_fsm_live.py) and [live gate report](LIVE_INTEGRATION_REPORT.md) — full data/ownership/MMIO integration. Discovery includes these same nine tests, giving 51 total.
- [P1-03 crosscheck](test_against_p103.py) — 5 groups using actual P1-03 R1, no silent skip.
- [Review fixes](REVIEW_FIXES_R1.md), [Diagram](diagrams/P2_04_CONTROLLER_FSM.mmd), [Integration checklist](P2_01_P2_03_R1_INTEGRATION_CHECKLIST.md).
- `reports/` — fresh unit/crosscheck logs.
- [SHA256SUMS.txt](SHA256SUMS.txt) — checksums for all active files and archived R0.
- [R0 archive](archive/R0/) — original unmodified R0 ZIP members.
- [Local installation report](LOCAL_UPDATE_REPORT.md) — historical R1 import evidence, superseded by the live gate report for current integration status.

From project root:

```powershell
python p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -O p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python -O -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python p2/04_controller_fsm_reset/test_against_p103.py -v
python -O p2/04_controller_fsm_reset/test_against_p103.py -v
```

Expected: **9/9 INT**, **51/51 discovery** (42 unit + same 9 INT), and **5/5 P1-03 groups**, both modes, zero skips. Actual P1/P2 sibling sources are required, with no SKIP fallback. GCC is needed when rerunning the P2-01 host C11 baseline.

The FSM now controls actual stage acceptance; real engine results drive its completion and the CSR view. Tests cover FC/CNN/tails, CE and AXI stalls, read/write errors, partial C, held VALID across reset, final B, FAULT_HOLD, epochs and IRQ/W1C. The previous unchanged baseline suites also pass (28/38/63 per mode); they supplement, rather than substitute for, the new live tests.

Collector behavior remains the existing P2-02 batched 32-write contract. FAULT_HOLD is projected onto existing BUSY|QUIESCE/error fields, with the latched fault dominating W1C until explicit external isolation stimulus; no new CSR or hardware recovery claim. See the [gate report](LIVE_INTEGRATION_REPORT.md) and [checklist](P2_01_P2_03_R1_INTEGRATION_CHECKLIST.md).

`reports/P2_04_LIVE_INT_RESULTS*.txt/json` record the live gate and source fingerprints; `P2_04_LIVE_DISCOVERY*.txt` record all 51 discovered tests. Earlier `*_R1*.txt` unit logs record the standalone 42-test import. Original R0 and supplied R1 metadata remain in archive. The local SHA manifest covers the new adapter, tests, reports and preserved artifacts.
