# NPU estimate with Vivado

This flow runs synthesis → opt → place → phys_opt → route for
`npu_platform_wrapper` on **VCU118 / xcvu9p-flga2104-2L-e**, clock **100 MHz**.
It includes the NPU core, CSR, DMA, isolation wrapper and three RAMB36E2 scratchpads.

Each run creates its own `build_YYYYMMDD_HHMMSS` folder. When routing and the checks pass,
`LATEST.txt` points to the latest accepted run. It contains:

- `ESTIMATE.md`: table of LUT, FF, DSP, BRAM, timing and measurement limits.
- `routed_utilization.txt`, `routed_hierarchy.txt`: resources after routing.
- `timing.txt`, `setup_paths.txt`, `hold_paths.txt`: setup/hold and critical paths.
- `drc.txt`, `route_status.txt`, `methodology.txt`: physical and constraint checks.
- `power_vectorless.txt`: power estimate with default activity.
- `npu_synth.dcp`, `npu_placed.dcp`, `npu_routed.dcp`: checkpoints to open in the GUI.
- `project/npu_estimate.xpr`: source project with RTL and constraints.
- `execution.json`: executed commands, times, figures and SHA256 of sources/results.

Run from the workspace `D:\Study\doan2\npu`:

```powershell
# Rerun synthesis and a fresh implementation
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd
# Open the routed checkpoint with the resource/timing tables in the Vivado GUI
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd gui
# Check figures and hashes without rerunning synthesis
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd check
```

Vivado defaults to `C:\Xilinx\2025.1\Vivado\bin\vivado.bat`; Python uses the version
on the PATH. In the GUI, choose Device to view placement/routing, Netlist to
view the hierarchy/schematic, or Reports to view Utilization and Timing.

This is an implementation of the **standalone NPU in out-of-context mode**. The I/O budget assumes
1 ns, with no board pins assigned. CVA6, the full-SoC AXI fabric, DDR4 MIG
and the clock generator are not included. No bitstream is generated or loaded. The LUT count uses the `CLB LUTs` row
in report_utilization, not the total number of primitives whose names start with LUT.

64 PEs do not mean 64 DSPs: Vivado chooses LUTs/DSPs for the arithmetic on its own.
See `routed_hierarchy.txt` to find out which blocks use DSPs or LUTs.

The 3 November 2026 run routed all 15,225/15,225 nets, setup WNS +0.885 ns,
hold WHS +0.027 ns, pulse-width slack +4.458 ns, with 0 DRC errors and 0 blackboxes.
There are no unclocked registers and no unconstrained internal endpoints.
Vivado still keeps the warnings about HD.CLK_SRC in OOC mode, identical IO min/max budgets
and DSP pipelining opportunities. This is not timing acceptance at a real SoC
boundary; the warnings remain unchanged in the log/methodology report.

The power report uses a vectorless estimate; the device static power belongs to the whole
FPGA chip. The report's total power is not to be interpreted as the NPU's own power
or as the incremental power of enabling the NPU. A workload-based estimate needs
suitable activity, and real confirmation needs a board measurement.

To assess the incremental cost in the integrated design, the full-SoC report
[of 2 November 2026](../../fpga/vcu118/reports/closure_queue_locality_verified_20261102_utilization.txt)
records the full SoC at 164,246 LUT / 114,367 FF, of which the NPU attachment hierarchy is
12,523 LUT / 5,946 FF / 7 DSP / 3 RAMB36. This is an existing result from the
full-SoC run, separate from the new standalone NPU run. It is not a subtraction between two
independent CPU-only and CPU+NPU builds.

The executed firmware speedup measurement is in the
[CPU and NPU demo](../npu_speedup/README.md). CPU+NPU speed is not inferred from
the timing of the NPU alone; end-to-end performance also bears CPU/packing/DDR costs.
