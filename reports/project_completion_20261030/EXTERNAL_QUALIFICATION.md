# External Qualification Scope Beyond Local Completion

On 30 October 2026, the user confirmed that neither a physical VCU118 board nor a commercial foundry PDK/toolchain
is available locally. All simulation, implementation, and educational ASIC baseline records must
be interpreted strictly within this scope.

| Area | Prerequisites and Inputs for External Qualification |
| --- | --- |
| Physical VCU118 hardware | Powered/clocked VCU118 with JTAG; gate-verified bitstream; fixture-matched ELF; verification of clock lock, MIG calibration, CSR/DMA/IRQ, and on-board inference |
| Physical DDR isolation/recovery | Endpoint reset/retirement/commit contract and response suppression in the MIG/DDR subsystem; proof that no late writes or stale responses occur after buffer release |
| System performance | Unified workloads, packing, and CPU operators; matched-scope CPU-only baseline; hardware timers/counters and bandwidth/latency/power measurement methodology separating simulation from hardware |
| Target ASIC technology | Licensed foundry PDK/libraries/corners, technology/cell LEF and GDS, RC extraction rule decks, and integration-level timing constraints |
| Sign-off | Foundry DRC/LVS/antenna decks, matching schematics/CDL/SPICE, and pad/ESD contracts; multi-corner/reset/test-mode STA, and IR/EM analysis under characterized power/supply profiles |
| DFT and memory test | Test architecture specification, scan/test cells and protocols, and ATPG/MBIST flows matched to the target node |
| Compiled SRAM macros (if adopted) | Verilog, Liberty, LEF/GDS, and licensing; confirmation of synchronous read latency, CE hold, byte masks, and read/write collision semantics (the current baseline uses standard-cell memory) |

The ORFS platform pinned at revision
`7bf5a814e47c54ec6c64692b464d398184d99891` supplies a single standard-cell Liberty file,
`NangateOpenCellLibrary_typical.lib`, in
[that revision's library directory](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45/lib).
The sibling `fakeram45_*` files are academic reference models; manufacturable silicon SRAM requires
foundry-qualified macro views, and multi-corner sign-off requires qualified multi-PVT Liberty and RC corners
with traceable provenance.

The 30 October completion pass added three characterization-based Nangate45 TT/SS/FF Liberty files from the
OpenROAD test suite, pinning each Git blob and SHA-256 digest in
`asic/toolchain/nangate45_corners/provenance.json`. Automated checks verify cell/pin inventories,
combinational/sequential declarations, and operating voltage/temperature headers; TT matches the stock
characterization exactly once unused physical-only `TAPCELL` entries are excluded.
The three operating points are TT 1.10 V / 25 °C, SS 0.95 V / 125 °C, and FF 1.25 V / 0 °C.
`asic/check_pvt.py` re-evaluates the identical routed netlist and single extracted SPEF across all three Liberty corners.
Passing corner-model checks does not imply STA closure—actual timing results are recorded in `asic/reports/pvt.json`
upon execution completion—and single-SPEF steady-state functional STA does not substitute for multi-RC, multi-mode, or foundry sign-off.

Every formal equivalence claim must be read alongside its explicit assumptions and undef/reset model.
Gate-mapping equivalence does not prove initial power-up/reset synchronization or cover post-route physical ECO/scan insertion,
nor does zero-marker academic FreePDK45 DRC substitute for foundry sign-off.

The items above define the external qualification boundary; local PASS claims rest strictly on
sealed execution records, source/artifact hash checks, and scope-bounded engineering reviews.
