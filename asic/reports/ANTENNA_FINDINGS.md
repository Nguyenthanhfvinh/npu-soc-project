# FreePDK45 antenna markers

<!-- CURRENT_20261118 -->
**Current as of 18 November 2026:** [R2 + ZedBoard results and records](../../PROJECT_STATUS_REPORT.md).
R2 full VCU118 SoC WNS +0.066 ns, hold +0.011 ns, DRC/blackbox 0, CPU gate for the exact candidate PASS (no VCU118 bitstream yet); Wrapper OOC +1.209/+0.028 ns.
The [ZedBoard Zynq-7020 PS+PL 100 MHz](../../fpga/zedboard/README.md) branch achieved setup +0.269 ns, hold +0.029 ns, DRC 0, and exported `.bit`/`.xsa`/`.elf` (awaiting actual JTAG logs).
ASIC R2 128,800 cells; extracted TT +5.412118462/+0.001536882 ns; DRC 0; EQY/PDR
648/648 partitions PASS; slow setup −5.909521040 ns, fast hold −0.038408888 ns OPEN (no foundry sign-off yet).
The R1/October developments and figures below are historical; the October floorplan run named `r2` does not refer to the R2 ping-pong revision.

## Latest result — fresh rebuild V4 on 30 October 2026

The current canonical route was rebuilt from the reproducible TT flow,
with 2,235 hold buffers and 26 legalized antenna diodes. Routing completed
with zero router violations; the fresh GDS passed full-chip flat DRC with
zero markers. Extracted TT setup is +5.620430502 ns and hold +0.002034872 ns
at 10 ns. Three-PVT timing on the same RC remains open at SS setup and FF
hold; see [current status](STATUS.md) and [PVT record](pvt.json).

The promotion described below is the earlier accepted repair baseline.
Its source and artifacts were preserved in
[the pre-rebuild archive](../../reports/project_completion_20261030/asic_before_rebuild/ARTIFACTS.json).
It must not be used in place of the fresh V4 record or its measured slacks.

## Earlier promotion — repaired and rerun on 30 October 2026

The canonical `drc.json` now records **PASS, zero markers**, following a new
full-chip flat FreePDK45 DRC run on the repaired canonical GDS. The route
contains 24 real `ANTENNA_X1` instances on `clk_i` and two on `rvalid_i`,
with explicit signal and supply connectivity. The two signal routes were
rebuilt in the isolated connected trial; the trial's actual route, geometry,
tool/library hashes and parent checkpoint were checked before promotion.
The driver also verifies the old synthesis ancestry and unchanged sources
other than the new physical-stage driver.

Promotion did not simply change record hashes. It loaded the repaired ODB
with OpenROAD, exported its physical netlist and constraints, counted all
26 diode instances and preserved the previous no-diode baseline under
[`archive_pre_antenna_diode_20261029/`](archive_pre_antenna_diode_20261029/).
The canonical extracted STA, streamout/readback and full-chip DRC were then
executed again. The new extracted typical-corner timing remains positive:
setup +5.609300294 ns, hold +0.002397693 ns, at a 10 ns clock.

This closes the three educational-deck antenna markers for this NPU block.
It does not qualify a foundry process, top-level pads/ESD, LVS, physical
equivalence, multi-corner timing or manufacturing sign-off.

Records: [physical](physical.json), [extracted timing](postroute_timing.json),
[streamout](streamout.json), [DRC](drc.json),
[execution sequence](../../reports/project_completion_20261030/ASIC_EXECUTION.json).

## Original markers and unsuccessful automatic-repair experiments

The following observations describe the **previous no-diode baseline**.
Its files and reports are preserved in the archive above.

The full-chip flat run completed on `build/npu_asic_top.gds` using the copied
FreePDK45 deck in `toolchain/layout_assets/platforms/nangate45/drc/FreePDK45_flat.lydrc`.
The only deck change is the standalone hierarchy mode `deep` → `flat`; rules,
thresholds, and full-chip geometry are unchanged, and no tiling is used. The
run completed in 657.46 seconds. This is an educational deck, not foundry DRC
signoff.

The original report contained three markers. Their areas and ratios come from the actual
KLayout result; net names are mapped from the routed DEF coordinates.

| Marker | Net and routed DEF | Measured ratio / limit | Metal area | Gate area | Marker polygon (µm) |
| --- | --- | ---: | ---: | ---: | --- |
| METAL5_ANTENNA | `clk_i`, original DEF line 1245806 (archived DEF unavailable) | 1342.116 : 1 / 300 : 1 | 55.3623 µm² | 0.04125 µm² | (684.625, 370.72)–(754.01, 370.86) |
| METAL5_ANTENNA | `clk_i`, original DEF line 1245804 (archived DEF unavailable) | 1342.116 : 1 / 300 : 1 | 55.3623 µm² | 0.04125 µm² | (358.705, 374.64)–(684.765, 374.78) |
| METAL6_ANTENNA | `rvalid_i`, original DEF line 2110019 (archived DEF unavailable) | 336.341 : 1 / 300 : 1 | 6.895 µm² | 0.0205 µm² | (323.705, 704.76)–(323.845, 754.01) |

All three markers report `[adiodes] (0)`. The two METAL5 segments are parts of
the same clock input route along the block boundary. The METAL6 segment is on
the `rvalid_i` input route, also reaching the block edge.

## Repair attempt

An isolated `repair_antennas` experiment loaded `placed_cts.odb`; it did not
change the baseline ODB, routed DEF, or streamed GDS. The pinned Nangate LEF
does not provide the per-pin gate areas or layer antenna ratios needed by
OpenROAD's checker: it reported zero net and pin violations. When asked to use
the library's `ANTENNA_X1` cell, OpenROAD stopped with
`GRT-0244: Diode ANTENNA_X1/A ANTENNADIFFAREA is zero`.

Independent inspection of the actual `ANTENNA_X1` GDS shows a 0.0081 µm²
`nplus & active - nwell` diffusion region, even though this value is absent from
its LEF. That measured geometry alone does not provide the missing per-pin and
per-layer antenna model for the rest of the library. Inserting hand-derived
rules would make the repair input a local approximation, not validated
Nangate/FreePDK45 antenna data. That automatic-repair attempt left the gate
open; the connected-diode trial and subsequent rerun above later closed it.

A second isolated experiment added the measured `CLKBUF_X3/A`, `CLKBUF_X1/A`,
and diode areas plus 300:1 layer limits to the in-memory OpenDB copy. OpenROAD
then reported 3,648 net violations and 6,175 pin violations before repair,
far beyond the three markers from the flat GDS deck, and began inserting
diodes. The run was stopped before detailed route; no trial database, DEF, or
GDS was saved. This confirms the partial overlay is not a valid model of the
Nangate library or this FreePDK45 deck. See
[`antenna_repair_overlay_trial.json`](antenna_repair_overlay_trial.json) and
its [log](antenna_repair_overlay_trial.log).

The three original routes reached the IP boundary. The repaired block must
still be reviewed against the intended top-level interface, pad/ESD strategy
and target library's antenna rules. Changes to integrated geometry require
new physical implementation, extracted timing, streamout and full-chip DRC.

## Evidence

- [DRC execution record](drc.json)
- [Current marker database, zero markers](npu_asic_drc_flat.lyrdb)
- [Original three-marker database](archive_pre_antenna_diode_20261029/reports/npu_asic_drc_flat.lyrdb)
- [DRC log](drc.log)
- [Isolated OpenROAD trial record](antenna_repair_trial.json) and [log](antenna_repair_trial.log)
- [Metadata-overlay trial record](antenna_repair_overlay_trial.json) and [log](antenna_repair_overlay_trial.log)
- [Original hierarchical timeout archive](archive_drc_deep_timeout_20261029/)
