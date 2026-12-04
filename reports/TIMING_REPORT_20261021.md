**NPU V0 Timing Report — VCU118, 21 October 2026**

**Conclusion: setup timing at 100 MHz is not met.** The better result is attempt02:
WNS **−0.207 ns**, TNS **−40.448 ns**, 334 setup-violating endpoints. Hold,
pulse width, routing, and DRC pass within the wrapper constraint scope.

This report summarizes previously executed results; synthesis, routing, and
regressions were not rerun. The SHA-256 digests of the five source reports and all
attempt02 implementation inputs were verified against the saved record before writing this summary.

**Configuration and Measurement Scope**

| Item | Value |
| --- | --- |
| Tool | Vivado 2025.1, Windows, invoked via WSL runner |
| Design | `npu_platform_wrapper` |
| Device | `xcvu9p-flga2104-2L-e` |
| Netlist state | Routed; standalone out-of-context |
| Clock | `npu_clk`, 100 MHz, period 10.000 ns |
| Waveform | Rising edge 0.000 ns; falling edge 5.000 ns |
| Boundary input/output delay | 1.000 ns; identical min/max values |
| External reset | `rst_ni` declared false-path |
| Analysis | Slow/Fast corners, max/min delay |
| attempt02 report timestamp | 21 October 2026, 18:41:44 Bangkok time |

Decimal numbers in this summary use decimal points matching the raw Vivado
reports; numeric values are unchanged.

**Post-Route Timing Results — Retained attempt02**

| Check | Worst slack | Total negative slack | Violating endpoints | Result |
| --- | ---: | ---: | ---: | --- |
| Setup | −0.207 ns | −40.448 ns | 334 | **FAIL** |
| Hold | +0.043 ns | 0.000 ns | 0 | PASS |
| Pulse width | +4.458 ns | 0.000 ns | 0 | PASS |

The Design Timing Summary reports 17,719 endpoints for setup/hold checks and 6,061
endpoints for pulse width. These are reported timing endpoints, not independent
functional bugs. Vivado concludes: `Timing constraints are not met.`

**Worst Setup Path**

```text
Source:      core/csr/cfg_q_reg[7][15]/C
Destination: core/csr/a_o_reg[20]/CE
Clock:       npu_clk -> npu_clk
Path type:   Setup, Max at Slow Process Corner
```

| Component | Value |
| --- | ---: |
| Requirement | 10.000 ns |
| Data path delay | 10.102 ns |
| Logic delay | 6.236 ns — 61.730% |
| Routing delay | 3.866 ns — 38.270% |
| Logic levels | 33 |
| Clock path skew | −0.010 ns |
| Clock uncertainty | 0.035 ns |
| Final slack | **−0.207 ns** |

The path traverses CSR validation logic to the clock-enable pin of the A-address
snapshot register. Final slack includes launch and capture timing components;
it is not a simple subtraction of data path delay from the clock period.

**Comparison of the Two Route Attempts**

| Attempt | Flow | WNS | TNS | Failing setup endpoints | WHS |
| --- | --- | ---: | ---: | ---: | ---: |
| attempt02 | Synthesis → opt → place → phys_opt → route | **−0.207 ns** | **−40.448 ns** | **334** | +0.043 ns |
| attempt03 | Open attempt02 checkpoint → post-route `phys_opt_design -directive Explore` → `route_design -directive Explore` | −0.249 ns | −54.959 ns | 347 | +0.043 ns |

attempt02 is selected because it achieves better setup slack. attempt03 does not close timing and must not
be used to claim 100 MHz closure. Both runs preserve the RTL/firmware and
clock/boundary requirements; no false-path or multicycle exceptions were added to mask setup violations.

**Routing, Coverage, and DRC**

| Item | Result |
| --- | ---: |
| Routable nets | 16,500 |
| Fully routed nets | 16,500 |
| Nets with routing errors | 0 |
| DRC errors | 0 |
| Register/latch pins without clock | 0 |
| Internal endpoints without max-delay constraint | 0 |
| Combinational loops / latch loops | 0 / 0 |
| Output ports without output delay | 0 |

`check_timing` reports one `no_input_delay` item: `rst_ni` has no input delay
because a false-path exception is declared on it. No data input lacks an input delay.
Out-of-context DRC does not cover all top-level connectivity checks.

**Post-Route Wrapper Utilization**

| Resource | Count |
| --- | ---: |
| LUT | 11,216 |
| FF | 6,055 |
| DSP | 23 |
| RAMB36E2 | 3 |

Figures are taken from the top row of `report_utilization -hierarchical`. Prefix-based
counts in the attempt02 Tcl JSON may include internal subcells, especially inside DSPs;
do not substitute those counts for the physical macro counts in the table above.

**Open Warnings and Limitations**

- Methodology: 32 asynchronous-driver warnings, 21 wide-multiplier warnings,
  and 755 identical min/max IO-delay warnings. These require engineering review and
  must not be misconstrued as DRC errors.
- Vivado reports `HD.CLK_SRC`: the external clock source/buffer is not yet pinned to
  full-SoC placement. The setup/hold figures here apply strictly to the OOC scope
  and the stated boundary delays.
- Full-Cheshire place-and-route, board clock/pin/DDR integration, bitstream generation, and
  VCU118 hardware measurements have not yet been performed. Physical sign-off remains open.

The next priority is shortening the CSR validation path while preserving the ABI and
acceptance/error-precedence rules. Any RTL change requires rerunning affected regressions
and synthesis/place-and-route; no verified timing fix is included
in this report.

**Raw Reports and Evidence**

- [Vivado timing attempt02](vcu118_20261021/attempt02/timing.txt)
- [Vivado timing attempt03](vcu118_20261021/attempt03/timing.txt)
- [Route status](vcu118_20261021/attempt02/route_status.txt)
- [DRC](vcu118_20261021/attempt02/drc.txt)
- [Methodology](vcu118_20261021/attempt02/methodology.txt)
- [Routed utilization](vcu118_20261021/attempt02/routed_utilization.txt)
- [Constraints](vcu118_20261021/attempt02/constraints.xdc)
- [Structured verification record](vcu118_20261021/verification.json)
- [Routed checkpoint attempt02](vcu118_20261021/attempt02/npu_platform_routed.dcp)

This summary is provided solely for reading convenience; the raw records and artifacts remain
the authoritative evidence. Sources, manifests, audits, and execution records were not modified.
