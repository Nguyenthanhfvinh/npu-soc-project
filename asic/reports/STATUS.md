# ASIC NPU V0 — execution results

Reviewed UTC: 2026-11-16T14:40:08.099823+00:00

**Scope:** Nangate45 typical, standard-cell memory; no ASIC/tapeout acceptance yet.

| Stage | Evidence status | Record |
| --- | --- | --- |
| rtl | PASS | [rtl.json](rtl.json) |
| synthesis | PASS | [synthesis.json](synthesis.json) |
| gate | PASS | [gate.json](gate.json) |
| physical | PASS | [physical.json](physical.json) |
| streamout | PASS | [streamout.json](streamout.json) |
| postroute_timing | PASS | [postroute_timing.json](postroute_timing.json) |
| drc | PASS | [drc.json](drc.json) |
| constant_endpoints | PASS | [constant_endpoints.json](constant_endpoints.json) |

Synthesis: **128,800 cells**, cell area **250251.470 µm²**.
Cell area is the total standard-cell area, not the die area or a silicon measurement.

Physical timing: `{"setup_wns_ns": 5.55935802, "hold_wns_ns": -0.041026739, "setup_tns_ns": 0.0}`.
Read the scope/corner/parasitics in the record; this result does not replace sign-off.

Final violation count reported by the router: **0**.

Post-P&R cell area reported by OpenROAD: **312118.0 µm²**; excludes the core's empty area.

Timing with post-route OpenRCX SPEF: `{"setup_wns_ns": 5.412118462, "hold_wns_ns": 0.001536882, "setup_tns_ns": 0.0}`.
This is the typical corner and functional steady state; not a multi-corner sign-off.

Layout: [npu_asic_top.gds](../build/npu_asic_top.gds); streamed and read back with the actual standard-cell GDS.

[Layout preview image from the actual GDS](LAYOUT_PREVIEW.png).

FreePDK45 DRC markers: **0**; details in `drc.json` and [`npu_asic_drc_flat.lyrdb`](npu_asic_drc_flat.lyrdb).
Antenna marker analysis and net mapping: [ANTENNA_FINDINGS.md](ANTENNA_FINDINGS.md).

Classified 89 untimed endpoints as constant signals through tie/buffer/inverter cells; no unclassified endpoints remain in this warning list.

RTL wrapper: 20 vectors, 7 rejects, 2 recovery cases and 200 networks/400 GEMM in each normal/-O mode when the RTL record is PASS.
Gate netlist: 20 vectors, 7 rejects, 2 recovery cases per mode when the gate record is PASS; zero-delay, no equivalence proof yet.

The LVS file referenced by the configuration does not exist in this upstream revision; LVS has not been run.

Open gates:

- Foundry PDK and real SRAM decision
- Initial/reset and physical-ECO/DFT equivalence qualification
- DFT/ATPG and memory test
- Reset/CDC/RDC and constraints review
- Extracted multi-corner STA
- Sign-off DRC/LVS/antenna/IR/EM
- Activity-based workload power

Supplemental mapping proof: **PASS_EQY_PDR**.
[EQY/PDR record](eqy_equivalence.json): HDL undef-aware mapping; initial/reset and physical ECO/DFT qualification remain separate.

Three-library PVT timing: **TIMING_OPEN_THREE_PVT_SAME_RC**; same routed RC, no multi-RC/multi-mode sign-off.

| PVT | V | Celsius | Setup WNS ns | Hold WNS ns |
| --- | ---: | ---: | ---: | ---: |
| typ | 1.1 | 25.0 | 5.412118462 | 0.001536882 |
| slow | 0.95 | 125.0 | -5.90952104 | 0.108547285 |
| fast | 1.25 | 0.0 | 6.478652909 | -0.038408888 |

[PVT execution record](pvt.json).
