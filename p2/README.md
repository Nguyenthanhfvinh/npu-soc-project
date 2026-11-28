# P2 — Microarchitecture Specification (MAS)

P2 turns the [P1 handoff](../p1/05_performance_has_review/P2_HANDOFF_DECISIONS.md) into implementation contracts. V0 remains signed INT8 GEMM to raw INT32 with CPU postprocessing.

| Step | Scope | Status |
|---|---|---|
| [P2-01](01_register_abi_interfaces/README.md) | Register ABI, Regbus, IRQ and stage interfaces | ABI 1.0 specified; 28 Python/C regression tests pass normally and with `-O`; no RTL validation |
| [P2-02](02_compute_timing_feeder/README.md) | PE/feeder timing, K tails, SRAM ports | R1 MAS/Python verified; 38 tests pass normally and with `-O`, zero skips; live P2-01/DDR integration |
| [P2-03](03_axi_dma/README.md) | AXI DMA, credits, stalls and responses | R1 MAS/Python integrated; 63 tests pass normally and with `-O`, zero skips; independent AW/W and live GEMM |
| [P2-04](04_controller_fsm_reset/README.md) | Controller FSM and reset/drain contract | R1 + live binding; INT-01…INT-09 pass normal/-O, zero skips; discovery 51 + P1-03 crosscheck 5; Python live gate closed, physical recovery OPEN |
| [P2-05](05_soc_integration_verification/README.md) | Whole-NPU MAS, integration decisions, performance observation and verification plan | R0 handoff candidate; 14 P0 IDs traced, Python/C evidence reproducible; VP/RTL/SoC/FPGA gates OPEN |

P2-01 preserves the P1-04 offsets and numerical/stage behavior. The physical CSR base, DMA RAM regions and IRQ route require platform configuration. P1-02/03/04/05 packages retain their existing sources and manifests.

P2-02 selects valid-K tails, one-enabled-edge A/B SRAM reads and a 32-write collector. Its CE-held edge tests observe RAM/feeder/PE/accumulator state; its live bridge uses P2-01 commands to execute FC/tail/CNN cases against addressed DDR. The unchanged P2-01 suite is rerun (28/28, both modes, including host C11) with new logs stored under P2-02. Internal compute/collector budgets are 3,430 cycles for 1x10x1352 and 4,845 for 676x8x9; these exclude DMA/software latency. Actual RTL SRAM/CE, cmd/done backpressure, AXI and reset isolation remain verification gates.

P2-03 connects the installed controller and compute to beat-level behavioral AXI DMA. AW/W handshake independently; the monitor rejects incomplete/illegal traces and the runner checks actual AXI-written C against golden GEMM. No-stall page-aligned serial subtotals become 9,482 clocks for 1x10x1352 and 19,295 for 676x8x9, under the documented ideal target assumptions. P2-01 28/28 and P2-02 38/38 regressions pass in both modes after integration, with fresh logs under P2-03. P2-04 must still define physical controller/reset/isolation and malformed-response recovery; no RTL or platform sign-off is implied.

P2-04 R1's actual Controller now owns acceptance in [controller_fsm_live_integration.py](04_controller_fsm_reset/controller_fsm_live_integration.py), directly driving installed CSRController, TileWave, DMASession and ImageMemory. [INT-01…INT-09](04_controller_fsm_reset/LIVE_INTEGRATION_REPORT.md) close the Python live gate in both modes: full numeric bytes, stalls, faults, reset/drain, FAULT_HOLD and IRQ/W1C/epoch rules. Discovery is 51 tests (42 original + the same nine INT); P1-03 crosschecks are 5 groups. Unchanged P2-01/02/03 28/38/63 regressions also pass. Physical reset/isolation, hostile-target RTL/VIP and platform timing remain open.

[P2-05 R0](05_soc_integration_verification/README.md) now consolidates the installed contracts into a whole-NPU MAS and verification handoff. Its traceability covers all 14 P0 IDs plus eight integration obligations; the decision register accounts for P2-D01…08 and eight open platform inputs. Run `python p2/05_soc_integration_verification/verify_handoff.py --run` from the project root, then `--check` to inspect saved evidence freshness. Six existing suites (P1-05 and P2-01…04 plus the P2-04/P1-03 crosscheck) run normally and with `-O`, 200 test executions per mode; overlapping scope is not counted as new tests. No ABI/source changes to earlier packages, physical values or new counter registers are introduced. P2-05 is a documentation/Python handoff candidate; full P2 physical sign-off and P3 VP/P4 RTL remain open. Earlier P2-04 reports retain their historical pre-P2-05 status.


## Technical cleanup — 2026-10-18

Current selected Cheshire/CVA6 platform contract and C11/RV64 HAL are in platform/cheshire_v0 at project root. Nine active package manifests, P0 alignment, structured P1 records and refreshed native WSL chain are audited by tools/cleanup. P4 contains the initial actual RTL; physical SoC gates remain separate.
