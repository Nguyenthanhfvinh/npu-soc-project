# Constraints and CDC Review of Completed Candidate

Scope: checkpoint `closure_queue_postphys_20261030`, reports generated on
30 October 2026, and sources/XDCs pinned by the candidate execution record.
This is a static engineering review, not a timing waiver, CDC sign-off, or physical board test.

## Timing Coverage

The timing report records `no_clock=0`, `unconstrained_internal_endpoints=0`,
`multiple_clock=0`, and `loops=0`. Three named I/O warnings remain:

| Warning | Port | Existing Source / Constraint | Assessment |
| --- | --- | --- | --- |
| no_input_delay | `sys_reset` | Top-level logic inverts active-high reset, combines VIO/clock-lock, and feeds `rstgen` as well as the DRAM wrapper. XDC assigns package pin and I/O standard | Asynchronous external reset; requires per-domain assertion/deassertion and recovery/removal review. Do not invent a synchronous input delay merely to silence the warning |
| no_output_delay | `c0_ddr4_reset_n` | DDR4 reset output driven by MIG; neither XDC nor IP supplies an output delay for `check_timing` | Must be verified against MIG, DRAM, and physical board reset/power-up sequencing. No basis yet to waive or assign an arbitrary delay |
| partial_input_delay | `uart_rx_i` | `cheshire.xdc` applies a 70 ns max delay and a hold false path for UART assuming up to 5 Mb/s rather than min/max `set_input_delay` | Intentional asynchronous constraint choice. Requires synchronizer and physical baud/link review; the warning neither proves a functional bug nor constitutes sign-off |

These three constraints were left untouched across the 30 October physical runs.
The SoC clock period remains 10 ns, and the actual reported MIG UI period is 3.333 ns. The legacy XDC comment
mentioning 333 MHz and the `MIG_TCK=3` ns variable define a CDC max-delay bound and must not be confused
with the actual STA clock period.

## CDC

Post-route `report_cdc` classifies crossings as follows:

| Crossing | Tool Classification | Scope of Conclusion |
| --- | --- | --- |
| SoC → MIG UI | 757 safe endpoints | Structural recognition by the tool on this specific checkpoint |
| MIG UI → SoC | 566 safe endpoints | Same as above; physical reset/retirement behavior remains unverified |
| JTAG → SoC | 794 endpoints: 88 safe, 706 unknown | Not signed off; asynchronous clock groups do not prove handshake or data stability |
| SoC → JTAG | 191 endpoints: 18 safe, 173 unknown | Not signed off; debug protocol and reset CDC require dedicated review |
| SoC → sys_clk | 1 unsafe endpoint, existing false path | Requires identifying the exact endpoint/logic cone via detailed CDC reporting and reviewing the reset/VIO/MIG contract; a false path is not proof of safety |

Ten Gray-pointer buses across the five MIG channels are verified for launch/capture clocks,
bit widths, and `ASYNC_REG` placement by `qualify_dma_cdc.tcl` under a 3 ns bus-skew bound.
The candidate's actual bus-skew report passes all 14 bus-skew constraints. Passing bus skew
does not close the JTAG unknown or `sys_clk` unsafe groups above.

DDR fault recovery continues to hold `FAULT_HOLD`: the FPGA attachment has no qualified
producer for `ddr_fence_ack_i`/`ddr_commit_i`. Isolation ACK is never tied high,
and buffer ownership is never released merely on software timeout or simulation PASS.

## Supporting Evidence and Closure Requirements

- [Execution record and full source/artifact hashes](../../fpga/vcu118/reports/closure_queue_postphys_20261030_execution.json)
- [Timing report and named port warnings](../../fpga/vcu118/reports/closure_queue_postphys_20261030_timing.txt)
- [CDC summary](../../fpga/vcu118/reports/closure_queue_postphys_20261030_cdc.txt)
- [Measured bus-skew report](../../fpga/vcu118/reports/closure_queue_postphys_20261030_bus_skew.txt)
- [BSP and reset/isolation contract](../../fpga/vcu118/bsp/README.md)
- [Inputs required for external qualification](EXTERNAL_QUALIFICATION.md)

Each subsequent candidate requires its own reports; the findings above do not carry over as
waivers or acceptance for other checkpoints. Sign-off requires detailed CDC/RDC
and constraint reviews on the exact candidate plus physical reset/clock/JTAG/DDR testing
on hardware.

A read-only helper `fpga/vcu118/inspect_candidate_cdc.py` invoking
`report_cdc -details -all_checks_per_endpoint` was prepared; adding the helper script alone was not counted
as an executed inspection. Per [AMD UG906 2025.1](https://docs.amd.com/r/2025.1-English/ug906-vivado-design-analysis/Running-Report-Clock-Domain-Crossings),
default Tcl output emits only summary counts and requires `-details` to trace individual endpoints.

## Executed Inspection Results — 30 October 2026

The read-only helper was executed on checkpoint `closure_queue_postphys_20261030`:
[execution](../../fpga/vcu118/reports/cdc_postphys_20261030_execution.json),
[detailed CDC](../../fpga/vcu118/reports/cdc_postphys_20261030_details.txt),
[SoC → sys_clk crossing](../../fpga/vcu118/reports/cdc_postphys_20261030_soc_to_sys.txt).
The inspection exited with code 0 while preserving all source/checkpoint hashes and making no design or waiver edits.

This crossing reports CDC-9 Info (asynchronous reset synchronized with `ASYNC_REG`)
and CDC-10 Critical (combinational logic before synchronizer), logic depth 6.
Both converge on
`i_dram_wrapper/i_dram/inst/u_ddr4_infrastructure/rst_input_async_reg[0]/PRE`,
classified by Vivado as **User Ignored / False Path**. Because `report_cdc` masks the startpoint as
`<hidden>`, the report alone did not identify the source or prove reset-cone safety.
This pinpoints the MIG reset endpoint without closing RDC, reset-release protocols,
the JTAG unknown crossings, or physical board qualification.

A follow-on read-only cone inspection was then executed:
[execution](../../fpga/vcu118/reports/reset_cone_postphys_20261030_execution.json),
[fan-in structure](../../fpga/vcu118/reports/reset_cone_postphys_20261030_structure.txt).
The two actual startpoints are top-level port `sys_reset` and the clock pin of VIO register
`i_vio/.../Probe_out_reg[0]` in domain `clk_100_clkwiz`. The fan-in cone comprises LUT2
`i_dram_wrapper/i_dram_i_1` with `INIT=4'hE` (two-input OR), the board input buffer,
the VIO output register, and the first-stage MIG `FDPE`. The combinational-logic-before-synchronizer warning
therefore stems from OR-ing the two reset sources ahead of `PRE`. This establishes exact structural provenance
on the checkpoint without proving minimum pulse width, glitch-free reset release,
metastability immunity, board behavior, or authority to waive MIG IP constraints.

## Inspection Results on Timing-Closed Checkpoint `closure_queue_locality_verified_20261102`

The read-only helper was subsequently run on the timing-closed, CPU-validated checkpoint
`closure_queue_locality_verified_20261102` (Setup WNS `+0.004 ns`, Hold WHS `+0.010 ns`,
DRC `0`, bus-skew `14/14` PASS):
- [Execution record](../../fpga/vcu118/reports/cdc_verified_20261102_execution.json) (`PASS_INSPECTION_NOT_CDC_SIGNOFF`)
- [Detailed CDC report](../../fpga/vcu118/reports/cdc_verified_20261102_details.txt)
- [Verbose check_timing](../../fpga/vcu118/reports/cdc_verified_20261102_check_timing.txt)
- [SoC → sys_clk crossing](../../fpga/vcu118/reports/cdc_verified_20261102_soc_to_sys.txt)
- [Exceptions summary](../../fpga/vcu118/reports/cdc_verified_20261102_exceptions.txt)

| Check Category | `cdc_postphys_20261030` | `cdc_verified_20261102` | Notes |
| --- | ---: | ---: | --- |
| Internal timing checks (9 categories) | 0 | **0** | `no_clock=0`, `unconstrained_internal_endpoints=0`, `loops=0`, `latch_loops=0` |
| I/O delay warnings | 3 | **3** | `sys_reset` (no_input_delay), `c0_ddr4_reset_n` (no_output_delay), `uart_rx_i` (partial_input_delay) |
| CDC-1 (Critical, 1-bit unknown) | 804 | **804** | `clk_jtag` ↔ `clk_100_clkwiz` domains (`Asynch Clock Groups`) |
| CDC-3 (Info, 1-bit ASYNC_REG) | 252 | **252** | Standard `ASYNC_REG` synchronizers |
| CDC-4 (Critical, Multi-bit unknown) | 5 | **5** | JTAG DMI CDC domain (`Asynch Clock Groups`) |
| CDC-9 (Info, Async reset ASYNC_REG) | 4 | **4** | Asynchronous resets synchronized with `ASYNC_REG` |
| CDC-10 (Critical, Comb before sync) | 1 | **1** | `rst_input_async_reg[0]/PRE` (OR of `sys_reset` and `VIO`) |
| CDC-15 (Warning, CE-controlled CDC) | 1,322 | **1,297** | Reduced by 25 structures via placement/phys_opt; bounded by `Max Delay Datapath Only` (1,482 setup endpoints) |

These results confirm that timing-closed checkpoint `closure_queue_locality_verified_20261102`
preserves full internal clock-constraint coverage and slightly reduces CDC-15 structure count
without introducing any new CDC violation classes or timing exceptions.
