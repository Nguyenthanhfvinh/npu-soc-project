# P2-04 R1 project update report

Source: `C:/Users/vinh/Downloads/NPU_SoC_P2_04_Controller_FSM_Reset_V0_R1`. Only the `p2/04_controller_fsm_reset/` directory was updated; the existing P1 and P2-01/02/03 sources were kept.

**Historical document for the R1 import.** After this import, [P2-04 Live Integration](LIVE_INTEGRATION_REPORT.md) was implemented: 9/9 INT in normal and -O modes, discovery 51/51. The Python gate left open below has been closed within the scope of the live report; the RTL/physical isolation gates remain open.

## What was updated

- Imported the model, 42 unit tests, MAS, Mermaid, checklist and R1 fix report from the supplied package; the R1 model and test logic were not changed.
- Confirmed four fixes: a stale completion does not swallow a new handshake; pending VALID is kept across soft reset; ownership is kept in FAULT_HOLD until the recovery gate; the W1C acknowledge is separated from reset so the IRQ mask/rejection keep the correct scope.
- Checked the source manifests: root 34 entries, module 30 entries and R0 13 entries all match. All 11 old P2-04 files in the project are identical to the accompanying R0 archive, so the old version is preserved byte for byte.
- Kept the original R1 metadata in the archive; updated the parent READMEs to R1 42+5, replacing leftover R0/25-test information in the source package's README suggestions.
- Corrected the checklist path from the assumed JSON name `abi_v1.json` to the actual file `spec/npu_csr_abi.json`; updated the source access status in the project.
- Regenerated the unit/crosscheck logs and the local manifest. The old log names in reports/ are copies of the new R1 results; the original R0 logs are in the archive.

## Tests run in the project

| Test suite | Normal | -O | Skip |
|---|---:|---:|---:|
| P2-04 unit | 42/42 | 42/42 | 0 |
| P2-04 full tuple comparison with P1-03 | 5/5 | 5/5 | 0 |
| P2-01 Python/C | 28/28 | 28/28 | 0 |
| P2-02 | 38/38 | 38/38 | 0 |
| P2-03 | 63/63 | 63/63 | 0 |

The P1-03 crosscheck covers FC, CNN, tail, maximum K and a deterministic group of 32 shapes. The ABI generator and the P2-03 report `--check` match the saved files. Logs are saved in `reports/`; the earlier packages keep their own sources, logs and manifests.

## Status at the time of the R1 import (since updated by live integration)

At the time of the import, R1 was a standalone event FSM; the P2-01/02/03 baseline had not yet connected the new FSM to the data path. This gate was later closed by controller_fsm_live_integration.py, which uses CSRController, TileWave, DMASession and ImageMemory directly; it does not replace the FSM/DMA. See the live report for INT-01…INT-09 traceability and the limits of the recovery stimulus.

`report_verified_isolation(True)` is still a simulated stimulus, not a hardware isolation mechanism. RTL, physical reset, outstanding recovery, cache/IRQ and FPGA timing have not been verified. P2-05 is still pending and was not implemented in this change that closes the Python gate.
