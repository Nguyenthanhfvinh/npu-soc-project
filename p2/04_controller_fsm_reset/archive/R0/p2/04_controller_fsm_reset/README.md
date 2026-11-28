# P2-04 — Controller FSM, Abort & Reset, V0 R0

**Scope:** MAS + independent Python stage-event model, **not hardware/RTL sign-off**.

Files:
- `P2_04_CONTROLLER_FSM_RESET_MAS_V0.md`: microarchitecture specification / requirements.
- `diagrams/P2_04_CONTROLLER_FSM.mmd`: editable Mermaid block diagram.
- `controller_fsm_reference.py`: on-demand controller action generator, ready/valid, abort, sticky events, recovery gate.
- `tests/test_controller_fsm.py`: unit regression.
- `test_against_p103.py`: independently compares full action tuples against installed P1-03 R1; fails if P1-03 is absent (no silent skip).
- `P2_01_P2_03_R1_INTEGRATION_CHECKLIST.md`: source-specific integration instructions.
- `reports/`: test logs; `SHA256SUMS.txt`: checksums.

From project root:

```powershell
python -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python -O -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python p2/04_controller_fsm_reset/test_against_p103.py -v
python -O p2/04_controller_fsm_reset/test_against_p103.py -v
```

**Dependencies:** Python 3.10+; stdlib only. The crosscheck requires `p1/03_scratchpad_dma/scratchpad_dma_reference.py`. To integrate live P2-01/P2-02/P2-03 R1, follow the checklist and re-run their own regressions; those R1 sources were not provided to this execution environment.
