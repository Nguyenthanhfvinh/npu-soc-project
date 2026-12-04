# ASIC baseline — execution handoff, 29 October 2026

<!-- CURRENT_20261118 -->
**Current as of 18 November 2026:** [R2 + ZedBoard results and records](../../PROJECT_STATUS_REPORT.md).
R2 full VCU118 SoC WNS +0.066 ns, hold +0.011 ns, DRC/blackbox 0, CPU gate for the exact candidate PASS (no VCU118 bitstream yet); Wrapper OOC +1.209/+0.028 ns.
The [ZedBoard Zynq-7020 PS+PL 100 MHz](../../fpga/zedboard/README.md) branch achieved setup +0.269 ns, hold +0.029 ns, DRC 0, and exported `.bit`/`.xsa`/`.elf` (awaiting actual JTAG logs).
ASIC R2 128,800 cells; extracted TT +5.412118462/+0.001536882 ns; DRC 0; EQY/PDR
648/648 partitions PASS; slow setup −5.909521040 ns, fast hold −0.038408888 ns OPEN (no foundry sign-off yet).
The R1/October developments and figures below are historical; the October floorplan run named `r2` does not refer to the R2 ping-pong revision.

## Current state

The full-chip flat FreePDK45 run completed in 11m02s on the streamed GDS. The
deck copy changes only the standalone `deep` mode to `flat`; it does not tile
or omit tile boundaries. Its negative control detects a deliberately thin-wire
marker. The original hierarchical run timed out after 7200 seconds without a
result; its record remains under `archive_drc_deep_timeout_20261029/` and is
separate from the completed flat run.

Current result: **3 antenna markers** (2 on clock input `clk_i` at METAL5, 1 on
input `rvalid_i` at METAL6). See [`ANTENNA_FINDINGS.md`](ANTENNA_FINDINGS.md),
the marker database [`npu_asic_drc_flat.lyrdb`](npu_asic_drc_flat.lyrdb), and
stage state in [`STATUS.md`](STATUS.md). The router reported zero routing
violations; that does not clear these full-GDS antenna markers.

An isolated OpenROAD repair attempt did not alter the baseline. The supplied
Nangate LEF lacks antenna ratios and gate areas and declares
`ANTENNA_X1/A ANTENNADIFFAREA` as zero. OpenROAD therefore found no antenna
violations and rejected the diode. The GDS contains a measurable 0.0081 µm²
diode region, but this alone is not enough metadata for a trustworthy repair.
An in-memory metadata overlay then produced 3,648 net and 6,175 pin violations,
so it was stopped before detailed route. No trial DB/DEF/GDS was saved. See
[`antenna_repair_overlay_trial.json`](antenna_repair_overlay_trial.json). Keep
DRC open until the IP boundary and approved diode metadata are reviewed, then
route, stream out, and run full-chip DRC again.

## Completed

- `rtl.json`: PASS, normal and `-O`; 20 vectors, 7 rejects, 2 recovery cases,
  and 200 trained networks/400 GEMM cases per mode through the ASIC wrapper
  configured for `TECH=0` and actual HAL/PLIC.
- `synthesis.json`: PASS; 103,413 Nangate45 cells, cell area 186,518.934 µm²;
  scratchpads use standard cells and no FPGA primitives survive mapping.
- `gate.json`: PASS; normal and `-O`; 20 vectors, 7 rejects, 2 recovery cases
  per mode through zero-delay mapped-netlist replay. This is not formal
  equivalence or trained-netlist signoff.
- P&R routed checkpoint analysis: `physical.json` PASS; final detailed-route
  report has zero router violations. The first route execution's unsupported
  report keyword and the cleanup of the verified empty `zero_` net are retained
  in their original records/logs.
- `postroute_timing.json`: PASS using OpenRCX SPEF. At the assumed 10 ns period
  and typical corner, setup WNS +5.609297630 ns, hold WNS +0.002397638 ns,
  setup TNS 0.
- `streamout.json`: PASS; routed DEF plus Nangate45 cell GDS read back as top
  `npu_asic_top`, with 110 cells and no empty/orphan cells. Full GDS is about
  114.6 MB; preview is `LAYOUT_PREVIEW.png`.
- `constant_endpoints.json`: 89/89 STA-unconstrained endpoints were classified
  as driven by explicit constants; unresolved endpoint list empty. This does
  not close reset, CDC, or functional-liveness review.
- Existing P4 and HAL/RTL evidence freshness checks remain PASS. Source/evidence
  for the FPGA/platform flow was not changed. Project READMEs link to this ASIC
  branch.
- Tools and Nangate45/FreePDK45 inputs are locally pinned with provenance.
  DRC negative control detects a deliberately thin wire.

## Scope and limits

The user chose Nangate45 because no foundry PDK or lab ASIC tools are available.
This is an educational NPU IP baseline, not a full Cheshire ASIC or tapeout.
The scratchpads are standard-cell logic, not SRAM macros. FreePDK45 DRC is not
foundry-qualified signoff. No usable LVS deck was present at the configured
upstream revision. No scan/ATPG, signoff MCMM, IR/EM, or workload-based power
analysis has been completed. The small +2.4 ps typical hold slack needs review
against real corners and constraints before any implementation decision.

Use WSL for flow commands: Windows Python cannot resolve some Linux symlinks in
the excluded runtime/toolchain tree. Run freshness checks after source changes.
Physical signoff remains false; see `STATUS.md` for all open gates.
