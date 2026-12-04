# Timing After CSR Validation Width Narrowing — 21 October 2026

**The NPU wrapper meets setup and hold timing at 100 MHz in the out-of-context flow.**
Vivado 2025.1, `xcvu9p-flga2104-2L-e`, 10.000 ns clock period; 1.000 ns boundary input/output
delays and the external-reset false path are unchanged. No pipeline stages were added,
and neither ABI nor cycle latency changed to achieve this result.

| Post-route metric | Before CSR change | After CSR change |
| --- | ---: | ---: |
| Setup WNS | -0.207 ns | **+0.885 ns** |
| Setup TNS | -40.448 ns | **0.000 ns** |
| Setup failing endpoints | 334 | **0** |
| Hold WHS | +0.043 ns | **+0.027 ns** |
| Hold failing endpoints | 0 | **0** |
| Pulse-width worst slack | +4.458 ns | **+4.458 ns** |
| DRC errors | 0 | **0** |
| LUT | 11,216 | **10,680** |
| FF | 6,055 | **6,038** |
| DSP48E2 | 23 | **7** |
| RAMB36E2 | 3 | **3** |

Resource counts come from the top row of the hierarchical utilization report rather than prefix-based
counts that include internal subcells. WNS improves by 1.092 ns under identical constraints.

Worst setup path after narrowing:

```text
Source:      core/csr/cfg_q_reg[6][0]/C
Destination: core/csr/a_o_reg[56]/CE
Data delay:  9.009 ns = 4.085 ns logic + 4.924 ns routing
Logic levels: 34
Setup slack: +0.885 ns
```

Before narrowing: data delay was 10.102 ns (6.236 ns logic + 3.866 ns routing,
33 logic levels). Narrowing internal arithmetic reduces logic delay; mapped cell logic
levels are not pipeline stages. The `always_ff` block and START acceptance /
snapshot latching edges remain untouched.

Updated internal bit widths: ceil(M/8) 8-bit, ceil(N/8) 6-bit, tile count 13-bit,
ceil(K/64) 7-bit, action count 20-bit. Addresses remain full uint64, using 65-bit
addition carry-out for overflow detection. Dimension checks still inspect all 32 input bits
to prevent high-bit aliasing, and error precedence is unchanged.

Methodology warnings: wide multipliers dropped from 21 → 3; asynchronous drivers remain at 32;
identical min/max IO delays remain at 755. Vivado reports `HD.CLK_SRC` because external clock trees/buffers
are not yet pinned to full-SoC placement. No false-path or multicycle exceptions were added to bypass
the CSR validation path.

This is an OOC wrapper result and does not represent full-Cheshire timing, board DDR integration, bitstream
generation, or physical VCU118 sign-off. It does not replace CPU/RTL regression records.

- [Raw timing summary](vivado/timing.txt)
- [20 worst setup paths](vivado/setup_paths.txt)
- [Constraints](vivado/constraints.xdc)
- [Route status](vivado/route_status.txt)
- [Routed utilization](vivado/routed_utilization.txt)
- [Methodology](vivado/methodology.txt)
- [Checkpoint](vivado/npu_platform_routed.dcp)
- [Pre-change baseline reference figures](../../tools/csr_width/reference/expected.json)
