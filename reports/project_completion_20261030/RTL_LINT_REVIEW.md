# ASIC Top RTL Lint Review — 30 October 2026

Executed Verilator 5.032 `--lint-only -Wall -Wno-fatal -DSYNTHESIS` across
all `p4/rtl/*.sv` sources with top module `npu_asic_top`. Return code was 0 with unchanged input and tool hashes;
all warnings are retained verbatim in [rtl_lint.log](rtl_lint.log), with exact command and version metadata
recorded in [RTL_LINT_EXECUTION.json](RTL_LINT_EXECUTION.json).
`-Wno-fatal` ensures every warning is emitted rather than waiving or signing off warnings.

| Warning | Count | Classification and Scope |
| --- | --- | --- |
| PINCONNECTEMPTY | 40 | Unconnected monitor/unused wrapper/top outputs and optional RAMB36 outputs; zero undriven inputs |
| GENUNNAMED | 6 | Unnamed generate blocks in array/skew modules; naming/maintainability item |
| UNUSEDSIGNAL | 28 | Signals or bit slices unused in this elaborated configuration; exact locations preserved in the log |
| SYNCASYNCNET | 1 | Reset signal also participates in synchronous SRAM read enable; requires dedicated reset/RDC qualification not closed by lint |

The `SYNCASYNCNET` warning traces to `npu_scratchpad`: ownership/visibility registers use asynchronous
reset, while `rce_i = ce_i && rst_ni` gates synchronous SRAM reads. Because storage arrays have no bulk reset,
the wrapper blocks reads and writes during reset assertion. While intentional under the current RTL contract,
lint alone does not prove minimum reset pulse width or safe reset release/RDC in a target ASIC technology.
Neither RTL nor warning flags were altered to artificially silence the log in this pass.

Zero latch, multiple-driver, combinational-loop, or bit-width warnings occurred in
this configuration. These results cover static lint on `npu_asic_top` (`SRAM_TECH=0`) under
`SYNTHESIS` only and do not substitute for functional assertions, formal mapping proofs, `RAMB36E2` (`SRAM_TECH=1`)
lint, full-SoC CDC/RDC sign-off, or hardware testing.

## Supplemental Mapped Wrapper (`SRAM_TECH=1`) Lint Pass

A separate lint fixture matching the `npu_asic_top` interface was run with parameter
`SRAM_TECH=1` plus `glbl` (`GSR/GTS=0`) mirroring the static startup model of the existing
HAL verification harness. Generated at `asic/build/lint_mapped_fixture.sv` without modifying
baseline RTL or UNISIM models, it runs with `--timing` matching the HAL Verilator build so UNISIM
delays are preserved. Two initial setup errors (missing `glbl` and missing `--timing`) were archived
separately rather than overwritten as PASS.

The completed run exited with code 0 and emitted **272 warnings**, retained verbatim in
[rtl_mapped_lint.log](rtl_mapped_lint.log) and
[RTL_MAPPED_LINT_EXECUTION.json](RTL_MAPPED_LINT_EXECUTION.json).
`MULTIDRIVEN` warnings on `mem`/`memp` arrays originate inside the dual-port/init processes of the vendor `RAMB36E2` behavioral
model; width, delay, and blocking-assignment warnings must likewise be inspected by source location inside the model
and are not blanket-waived here. Scope is limited to elaboration and static lint of the mapped wrapper under static startup,
not clock/reset/GSR startup verification or full Cheshire/DDR PHY lint.
