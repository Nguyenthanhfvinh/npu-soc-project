# Gate 4 decision record, window generator

**APPROVED 2026-12-02 by Vinh Thanh Nguyen (project lead)**, for the RTL at `94e31ee` and its simulation, host and routed evidence. This record does not cover board behavior. It amends the specification where stated; `SPEC.md` and the frozen manifests are unchanged.

| Item | Decision | Basis and residual risk |
|---|---|---|
| Gate 4 | APPROVE | 48/48 qualification runs and 39/39 source mutants on each simulator (`reports/B3_PART2_R5.md`), system qualification (`reports/B_SYSQUAL.md`, branch commit `3696f36`), routed B2 within B-D12 (`reports/B2_RESULTS.md`). |
| F-06, WG-R-01 amendment | ACCEPT | An unsolicited response that the AXI boundary discards and counts does not have to raise HOLD, provided data and completion are unaffected. Inherited: `npu_axi_isolation`, `npu_isolation_guard` and `npu_axi_dma` are identical to `main`. Violations that reach the core still enter HOLD. |
| F-07, WG-T-02 amendment | ACCEPT as a limitation | The firmware selection predicate does not test M <= 1024, so a synthetic 33x33 SAME descriptor selects WG. Driver and RTL reject M > 1024, so the job is refused and does not fall back to the legacy path. No frozen workload reaches this case. |
| WaveJSON comparison | WAIVE | No approved reference exists. Scored events, preserved VCDs and the cycle-matched pre-WG traces are used. |
| Yosys mutation percentage per requirement | WAIVE | Source-level rate is 100% for every requirement on both simulators. The netlist sample is six variants, all detected in R4, and gives no per-requirement percentage. |
| Accepted R-beat attribution per operand | WAIVE | Beat totals, AR order and data are checked; attribution independent of the memory model is not. |
| Stage-kind attribution at retirement | WAIVE | Action index, count and advance are checked. |
| Exhaustive staged-field and phase cross | WAIVE | Directed staging, busy START and isolated START cases pass. |
| Fixed-mode physical-byte oracle in the B3 harness | WAIVE | Reliance on the MNIST raw/fused system evidence. |
| Directed `premature_b` (two offers) | Recorded as not exercising its stall in R5 (4 of 168 directed replays, 2 of 22 controls) | Superseded by the three-offer replays, which exercise and detect it in all four configurations. |
| WG-S-02 processor-side publication trace and prep time | DEFER to Gate 5 | Needs the board. |
| Mean latency, P95, conv prep, ARM self-test 78/0 | DEFER to Gate 5 | Needs separate authorization for every board pass and JTAG load. |
