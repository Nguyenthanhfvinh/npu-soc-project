# ASIC NPU V0 — execution results

Reviewed UTC: 2026-10-29T07:14:47.207512+00:00

**Scope:** Nangate45 typical, standard-cell memory; no ASIC/tapeout acceptance yet.

| Stage | Evidence status | Record |
| --- | --- | --- |
| rtl | PASS | [rtl.json](rtl.json) |
| synthesis | PASS | [synthesis.json](synthesis.json) |
| gate | PASS | [gate.json](gate.json) |
| physical | PASS | [physical.json](physical.json) |
| streamout | PASS | [streamout.json](streamout.json) |
| postroute_timing | PASS | [postroute_timing.json](postroute_timing.json) |
| drc | DRC_VIOLATIONS | [drc.json](drc.json) |
| constant_endpoints | PASS | [constant_endpoints.json](constant_endpoints.json) |

Synthesis: **103,413 cells**, cell area **186518.934 µm²**.
Cell area is the total standard-cell area, not the die area or a silicon measurement.

Physical timing: `{"setup_wns_ns": 5.663737639, "hold_wns_ns": -0.000567768, "setup_tns_ns": 0.0}`.
Read the scope/corner/parasitics in the record; this result does not replace sign-off.

Final violation count reported by the router: **0**.

Post-P&R cell area reported by OpenROAD: **231167.0 µm²**; excludes the core's empty area.

Timing with post-route OpenRCX SPEF: `{"setup_wns_ns": 5.60929763, "hold_wns_ns": 0.002397638, "setup_tns_ns": 0.0}`.
This is the typical corner and functional steady state; not a multi-corner sign-off.

Layout: [npu_asic_top.gds](../build/npu_asic_top.gds); streamed and read back with the actual standard-cell GDS.

[Layout preview image from the actual GDS](LAYOUT_PREVIEW.png).

FreePDK45 DRC markers: **3**; details in `drc.json` and [`npu_asic_drc_flat.lyrdb`](npu_asic_drc_flat.lyrdb).
Antenna marker analysis and net mapping: [ANTENNA_FINDINGS.md](ANTENNA_FINDINGS.md).

Classified 89 untimed endpoints as constant signals through tie/buffer/inverter cells; no unclassified endpoints remain in this warning list.

RTL wrapper: 20 vectors, 7 rejects, 2 recovery cases and 200 networks/400 GEMM in each normal/-O mode when the RTL record is PASS.
Gate netlist: 20 vectors, 7 rejects, 2 recovery cases per mode when the gate record is PASS; zero-delay, no equivalence proof yet.

The LVS file referenced by the configuration does not exist in this upstream revision; LVS has not been run.

Open gates:

- Foundry PDK and real SRAM decision
- RTL-netlist equivalence proof
- DFT/ATPG and memory test
- Reset/CDC/RDC and constraints review
- Extracted multi-corner STA
- Sign-off DRC/LVS/antenna/IR/EM
- Activity-based workload power
