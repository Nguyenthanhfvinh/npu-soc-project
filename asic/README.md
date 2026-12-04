# ASIC branch for NPU V0 IP

<!-- CURRENT_20261118 -->
**Current as of 18 November 2026:** [R2 + ZedBoard results and records](../PROJECT_STATUS_REPORT.md).
R2 full VCU118 SoC WNS +0.066 ns, hold +0.011 ns, DRC/blackbox 0, CPU gate for the exact candidate PASS (no VCU118 bitstream yet); Wrapper OOC +1.209/+0.028 ns.
The [ZedBoard Zynq-7020 PS+PL 100 MHz](../fpga/zedboard/README.md) branch achieved setup +0.269 ns, hold +0.029 ns, DRC 0, and exported `.bit`/`.xsa`/`.elf` (awaiting actual JTAG logs).
ASIC R2 128,800 cells; extracted TT +5.412118462/+0.001536882 ns; DRC 0; EQY/PDR
648/648 partitions PASS; slow setup −5.909521040 ns, fast hold −0.038408888 ns OPEN (no foundry sign-off yet).
The R1/October developments and figures below are historical; the October floorplan run named `r2` does not refer to the R2 ping-pong revision.

This branch implements the standalone NPU block using the **Nangate45 typical** library
for ASIC feasibility evaluation. Each stage has separate execution records, logs, and hashes in
`reports/`. The latest results are in the [status table](reports/STATUS.md).

**Updated 30 October 2026:** fresh rebuild V4 rerouted and legalized all 26 diodes,
met the 10 ns period with extracted TT, exported GDS, and achieved full-chip flat DRC **PASS / 0 markers**.
TT setup +5.620430502 ns, hold +0.002034872 ns; see
[status table](reports/STATUS.md) and [antenna repair history](reports/ANTENNA_FINDINGS.md).
STA with three actual Liberty files on the same RC measured SS setup −5.418829094 ns and FF hold
−0.036755239 ns, so the three corners have not passed. The marker descriptions and repair trials
below are pre-repair history. The scope remains an educational baseline, without sign-off.

On 29 October 2026, the user chose to continue with the Nangate45 baseline because no PDK
or university/lab toolchain was available. This ASIC evaluation branch runs alongside
the open FPGA gates; the NPU V0 arithmetic/ABI scope remains unchanged.

## Scope and initial choices

- Top: `rtl/npu_asic_top.sv`, preserving ABI 1.0, AXI 48-bit address/64-bit data,
  MMIO, and the current profile's fence/commit protocol.
- The wrapper instantiates `npu_platform_wrapper` with `SRAM_TECH=0`. Scratchpads A/B/C
  are synthesized into standard-cell library flip-flops/muxes, with a total
  R2 logical capacity of 2,304 bytes (A/B each have two 512 B banks, C has 256 B). This is not yet an SRAM compiler backend.
- Target clock 10 ns; input/output budget 1 ns; uncertainty 0.1 ns;
  output load 0.005 pF. These are initial exploratory assumptions.
- Timing mode is functional steady-state, `rst_ni=1`. Reset release,
  recovery/removal, and test mode require separate gates before sign-off.
- Nangate45 is an educational evaluation platform; no manufacturing foundry/PDK
  has been selected. Results must not be reported as a fabricated or tapeout-ready 45 nm chip.
- Boundary fence/idle/commit must be supplied by a trusted endpoint.
  The testbench uses the existing RTL commit fence; it does not emulate ACK with a constant 1.

P0–P4 sources and FPGA records remain unchanged. The corpus is invoked from the
ASIC branch; new logs/builds reside in `asic/`. The original HAL suite still lists UNISIM in
the child result's `scope` field; the parent `rtl.json` record identifies the exact
TECH=0 wrapper and the source list actually compiled. The ASIC DUT does not
compile the RAMB36E2 model.

## Rerunning in WSL/Linux

Executed environment: WSL Ubuntu 26.04.1, Python 3.14, Yosys 0.52,
Verilator 5.032; OpenROAD and KLayout are extracted separately within the workspace.
The native KLayout bootstrap currently selects the Ubuntu `resolute` package matching
this environment. When changing Linux versions, select a suitable runtime and rerun
the tool checks; do not assume the binary is compatible with every distribution.

From the `NPU_SoC_P0_Starter_Kit` root:

```bash
python3 -B asic/bootstrap_nangate.py
python3 -B asic/tools/bootstrap_openroad.py
python3 -B asic/tools/bootstrap_runtime.py
python3 -B asic/tools/check_openroad.py
python3 -B asic/verify_rtl.py
python3 -B asic/synthesize.py
python3 -B asic/verify_gate.py
python3 -B asic/physical.py --route || python3 -B asic/continue_route.py || python3 -B asic/finish_reports.py
python3 -B asic/tools/bootstrap_rcx.py
python3 -B asic/postroute_timing.py
python3 -B asic/audit_constants.py
python3 -B asic/tools/bootstrap_python_layout.py
python3 -B asic/streamout.py
python3 -B asic/tools/bootstrap_layout.py
python3 -B asic/tools/bootstrap_checks.py
python3 -B asic/check_drc.py
python3 -B asic/summarize.py --write
```

Bootstrap downloads files from official upstream sources into this directory. The Ubuntu
runtime is checked against the package index SHA-256 and extracted locally; no
system-wide packages are installed. The OpenROAD toolchain is pinned to
`v2.0-17598-ga008522d8`, matching the commands executed in this branch.
Nangate45 is pinned to the ORFS revision in `platform/nangate45/provenance.json`.

The pinned OpenROAD may reject a completely unconnected GROUND database net
named `zero_`. `continue_route.py` accepts only the exact DRT-0305 error with a matching
source record, checks that the net has no pins/ports/special wires, removes the empty net, then resumes from
the CTS checkpoint; it does not delete connected supply or signal nets. The original
run and checkpoint hash are retained as provenance for the resumed run. The initial
implementation used `finish_route.py`; the `continue_route.py` helper supports saving
subsequent reproduction runs in hash-named archives.

OpenSTA in the pinned binary uses `report_checks -group_count`, whereas the initial
P&R driver used an unsupported option name. Routing had actually completed and
written ODB/DEF before the report-printing error. `seal_physical.py` recovers the initial
run's report; `finish_reports.py` is a reproduction helper with hash-based archives. They accept
only the exact STA-0563 error after `Complete detail routing` and a final violation count
of 0; they preserve the original execution's error return code, run new analysis commands,
and do not rerun routing. The final record distinguishes parasitics estimated at this step
from SPEF extracted by `postroute_timing.py`.

GDS is streamed using the official KLayout Python wheel, with its own hash. DRC uses
KLayout batch for the matching Ubuntu version; its runtime remains in the workspace.
`check_drc.py` returns a nonzero code if markers exist; read the report and do not ignore errors.

The original FreePDK45 runset uses `deep` mode; the NPU GDS run reached the
2-hour timeout during hierarchical region merging and was saved under
`reports/archive_drc_deep_timeout_20261029/`. A timeout does not imply
violations. The subsequent run used `FreePDK45_flat.lydrc`, changing only `deep` to
`flat` to evaluate the top's entire flattened geometry, preserving the rules and
using no tiles. The flat deck's negative control also detected the sample
violating wire. The full-chip flat run completed in 11 minutes 02 seconds with 3 antenna markers:
2 METAL5 markers on `clk_i`, 1 METAL6 marker on `rvalid_i`. See
[`reports/ANTENNA_FINDINGS.md`](reports/ANTENNA_FINDINGS.md), record
[`reports/drc.json`](reports/drc.json) and report
[`reports/npu_asic_drc_flat.lyrdb`](reports/npu_asic_drc_flat.lyrdb).

`repair_antennas` was tried on a separate database. The technology LEF lacks
antenna ratios/areas for nets and layers; OpenROAD reported 0 violations, then rejected diode
`ANTENNA_X1/A` because `ANTENNADIFFAREA=0`. The actual cell GDS contains a
0.0081 µm² `nplus & active - nwell` region, but the LEF lacks this value and other metadata
needed for a complete antenna check. Therefore, no hand-derived metadata has been used to force
the checker to pass. This is an open gate at the IP boundary; review with top integration,
pad/ESD, and the target library is required, followed by rerouting, streamout, and full-chip DRC.

Read-only checks of existing evidence:

```bash
python3 -B asic/verify_rtl.py --check
python3 -B asic/synthesize.py --check
python3 -B asic/verify_gate.py --check
python3 -B asic/physical.py --check
python3 -B asic/postroute_timing.py --check
python3 -B asic/streamout.py --check
python3 -B asic/check_drc.py --check
```

`--check` confirms status and hashes; it does not create a new simulation/P&R run.
A stage record of PASS means that the stage completed execution and passed its checks.
For physical implementation, also read `timing_met` and the parasitic/corner scope;
`physical_signoff` remains false.

## Evidence for each stage

| Record | Scope |
| --- | --- |
| `reports/rtl.json` | ASIC TECH=0 wrapper; 20 vectors, 7 rejects, 2 recovery cases, 200 networks/400 GEMM in each normal and `-O` mode; RTL assertions enabled |
| `reports/synthesis.json` | Standard-cell netlist of the full block; checks for remaining generic cells or FPGA primitives; cell area from Liberty |
| `reports/gate.json` | Mapped netlist, functional cell models from Liberty; 20 vectors, 7 rejects, 2 recovery cases per mode; zero-delay, not LEC or SDF |
| `reports/physical.json` | Floorplan/PDN/placement/CTS/routing for stages actually executed; timing with recorded assumptions; no sign-off yet |
| `reports/postroute_timing.json` | OpenRCX SPEF from routed ODB; typical-corner timing with propagated clock; no multi-corner/reset sign-off yet |
| `reports/streamout.json` | GDS from routed DEF and actual standard-cell GDS, checks for missing cells and correct top readback; not LVS |
| `reports/drc.json` | Actual marker count from the pinned FreePDK45 DRC deck; full-chip flat has 3 antenna markers, so the DRC gate remains open |
| `reports/constant_endpoints.json` | Cross-checks untimed STA endpoints against tie cells and buffers/inverters in the physical netlist; does not assume unknown signals are constants |

## Gates toward complete ASIC IP

1. Select the official PDK/foundry and library/corners. Keep Nangate45 as a comparison
   baseline; do not substitute its figures for the target technology.
2. Select the memory backend. SRAM requires Verilog, Liberty, LEF/GDS,
   corresponding sources and licenses; check single-edge synchronous reads, CE hold,
   write masks, and collision rules. Do not use fakeram to conclude manufacturability.
3. Add lint, CDC/RDC, reset recovery/removal, and constraint coverage checks.
   Reset/pipeline changes require rerunning the functional corpus and equivalence checks.
4. Prove RTL–netlist equivalence with full scope or explicitly documented partitions/
   assumptions; the current directed gate replay does not replace this step.
5. Design scan/test clocks/resets and memory tests; run ATPG and report coverage,
   untestable faults, and overhead. Software regression does not replace DFT.
6. Close multi-mode/multi-corner timing after RC extraction; check slew/capacitance,
   antenna, power IR/EM, DRC/LVS, and GDS using accepted decks/tools.
7. Evaluate power using workload activity and explicit PVT assumptions. Default tool
   power is only an estimate, not a silicon measurement or workload PPA.

A complete SoC chip also requires pads/ESD, clocks/power, boot/test interfaces, CPU SRAM,
and a technology-appropriate memory controller/PHY; FPGA DDR4 MIG is not an ASIC PHY.

## Tool sources

- [OpenROAD Flow](https://openroad-flow-scripts.readthedocs.io/en/latest/mainREADME.html)
- [Nangate45 platform](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45)
- [OpenROAD release used](https://github.com/Precision-Innovations/OpenROAD/releases/tag/2024-12-14)
- [DFT in OpenROAD](https://openroad.readthedocs.io/en/latest/main/src/dft/README.html)

The Nangate license is retained at `platform/nangate45/LICENSE`; runtime packages
retain copyright/licenses under `toolchain/runtime/root/usr/share/doc/`.
