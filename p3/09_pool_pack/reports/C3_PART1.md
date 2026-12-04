# Pool and pack independent verification, Part 1

Baseline `c727d05` plus SPEC PK-V-01/02 clarification `e130f5a` (merged at `ed6ee3d`), Gate C approved 2026-12-02 (C-D1..C-D11 approved, C-D12 deferred). The oracle, testbench, SVA checker, runner, coverage model, RTM, and mutation plan were built exclusively from `SPEC.md`, `ARCHITECTURE.md`, `VERIFICATION.md`, `golden.py`, and `GATE_C_DECISIONS.md` without opening, reading, diffing, or copying the C2 RTL branch.

The only DUT compiled or simulated in Part 1 is the explicitly marked inert compile-only stub (`pk_dut_stub.sv`). Stub runs prove standalone compilation and checker non-vacuity only; they are **never** evidence of RTL correctness.

## Deliverables

- [Oracle and frozen manifest](../dv/ORACLE_MANIFEST.md) · [pk_oracle.py](../dv/oracle/pk_oracle.py): Independent SPEC-derived oracle (`direct_gemm_or_conv`, big-integer `vgu_requant`, literal scalar `scalar_pool_nhwc`, `scalar_row_commands`) using `golden.reference_pool()` and `golden.reject_reasons()` solely as `--check` cross-checks (never importing `pool_stream()` or `cost_model.py`). Covers the C-D2 envelope and boundaries, straddling tiles, `N in {8, 16, 24, 32}`, RELU and NONE, signed extremes and ties, rounding ties (`PK-O-01`), `pk_en=0` bypass, PK x WG x D2 crosses, 47 rejected descriptors with C-D7/`e130f5a` priority, and explicit live-vs-guard non-overlap checks.
- [Compile-only stub](../dv/stub/pk_dut_stub.sv), [SVA checker](../dv/tb/pk_props.sv), and [testbench/scoreboard](../dv/tb/pk_tb_top.sv): 65 SVA assertions (20 AXI4-Lite, 24 AXI4 HP0 write channel, 11 AXI4 HP0 read channel, 10 CSR/IRQ/PK datapath), per-byte write-once C scoreboard, contiguous <=512 B AW burst checker, action-count (`MT*NT*(3Q+2)`) and `LAST_DMA_WR` checks, full CSR checks (reset, reserved bits, RO, partial WSTRB, unmapped SLVERR, idle bit-8 probe/restore, mid-job capture/restage), memory guards outside the output span, BRESP error / delayed final B, soft-reset and isolation abort recovery, and seeded independent AXI backpressure streams.
- [Qualification runner](../dv/run_dv.py) and [negative-control regression](../dv/tests/test_run_dv.py): Enforces FAIL by default on non-zero simulator exit, watchdog timeout, missing/duplicate/malformed result marker, SVA assertion failure (counter or log), scoreboard failure, missing required coverage bin, unexercised required SVA antecedent, or manifest digest mismatch.
- [Coverage model](../dv/COVERAGE.md), [RTM and AXI clause map](../dv/RTM.md), and [mutation plan](../dv/MUTATION_PLAN.md): Ties every coverage bin to a legal witness or explicit spec exclusion, maps all PK-* requirements and ARM IHI 0022H clauses, and defines 22 targeted architectural mutants (including all 6 mandatory `VERIFICATION.md` negative controls) targeting >=85% mutation kill score per requirement.

## Part 1 execution evidence

All commands below were executed from the repository root against the committed DV snapshot (`1b4897b`) using Python 3.12.10, NumPy 2.5.4, QuestaSim 10.7c, and WSL Verilator 5.032. **No QuestaSim runs overlapped the 2026-12-02 11:25–11:29 incident window** (pre-merge smoke ran 11:20:29–11:20:56; final post-`e130f5a` runs started after 11:29:35).

| Check | Command (repo-relative) | Observed result |
|---|---|---|
| Runner & oracle negative controls | `python -B p3/09_pool_pack/dv/tests/test_run_dv.py -v` | **PASS** (2/2 tests; 12/12 controlled runner scenarios x 4 runs = 48/48 matched; oracle guard-overlap, unsigned-max, and `e130f5a` priority self-checks passed). |
| Oracle freeze (`smoke`) | `python -B p3/09_pool_pack/dv/oracle/pk_oracle.py <build> --campaign smoke --check` | **PASS** (exit 0; 101 jobs: 54 legal, 47 rejected; 72 required bins; aggregate `a1fdb29e3f477f63b4a5666596ce152503fb4a6240a3caa734f3333cfd676806` MATCH). |
| Oracle freeze (`full`) | `python -B p3/09_pool_pack/dv/oracle/pk_oracle.py <build> --campaign full --check` | **PASS** (exit 0; 132 jobs: 85 legal, 47 rejected; 72 required bins; aggregate `5b25c102318059b5ef62ca40ba8b982e71e5e49e37e67f82caa7aab711535a72` MATCH). |
| Standalone compile & stub negative sanity (`smoke`) | `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign smoke --build-dir <build>/final_smoke --timeout 120` | **PASS** (`SUMMARY dut=stub runs=8 unexpected=0`; QuestaSim `vlog` 0 errors / 0 warnings, Verilator `--binary --timing --assert` OK; 8/8 `EXPECTED_STUB_FAIL`, exit 0; ideal seed 1 + randomized seeds 1, 2, 3 on both simulators; identical counts `jobs=2 job_fail=3 sb_err=46 sva_fail=12 sva_unexercised=36/39 cov=0/72`). |
| Standalone compile & stub negative sanity (`full`, adjacent-operand guard case) | `python -B p3/09_pool_pack/dv/run_dv.py --dut stub --sim both --campaign full --stub-case addr_c_after_b_adj --build-dir <build>/final_full --timeout 120` | **PASS** (`SUMMARY dut=stub runs=8 unexpected=0`; QuestaSim and Verilator both compiled cleanly; 8/8 `EXPECTED_STUB_FAIL`, exit 0; identical counts `jobs=1 job_fail=2 sb_err=60 sva_fail=10 sva_unexercised=36/39 cov=0/72`). |

### Runner negative-control matrix (`test_run_dv.py`)

Each scenario ran 4 real subprocess invocations (`bp=0` seed 1 + `bp=1` seeds 1, 2, 3) through `run_dv.py`:

| Scenario | Native exit | Classification (4/4) | Wrapper exit |
|---|---:|---|---:|
| `bad_exit` (PASS marker + non-zero exit) | 7 | `PROCESS_EXIT` | 1 |
| `timeout` (PASS marker + exceeds watchdog) | `None` | `TIMEOUT` | 1 |
| `no_marker` (clean exit, missing result line) | 0 | `NO_RESULT` | 1 |
| `duplicate_marker` (two result lines) | 0 | `BAD_MARKER` | 1 |
| `sva_fail_counter` (`sva_fail=1`) | 0 | `ASSERTION_FAIL` | 1 |
| `sva_fail_log` (`SVA_FAIL` in stdout, `sva_fail=0`) | 0 | `ASSERTION_FAIL` | 1 |
| `missing_bins` (`cov=71/72`) | 0 | `COVERAGE_MISS` | 1 |
| `missing_antecedent` (`sva_unexercised=1`) | 0 | `COVERAGE_MISS` | 1 |
| `valid_rtl` (all bins + 0 errors + 0 unexercised) | 0 | `PASS` | 0 |
| `stub_bad_exit` (stub FAIL marker + non-zero exit) | 7 | `PROCESS_EXIT` | 1 |
| `stub_vacuous_pass` (stub prints PASS) | 0 | `UNEXPECTED_STUB_RESULT` | 1 |
| `stub_valid` (stub prints FAIL with checker errors) | 0 | `EXPECTED_STUB_FAIL` | 0 |

## NOT_RUN items (deferred to Part 2 and later gates)

- Binding to pinned C2 RTL via a Part 2 adapter (`pk_dut_adapter.sv`) and RTL simulation on QuestaSim 10.7c / WSL Verilator 5.032.
- Dynamic SVA antecedent closure (including all >=20 HP0 write-channel assertions) and 72/72 required job-bin closure against real RTL.
- Yosys and architectural mutation execution targeting >=85% kill score per PK requirement (`MUTATION_PLAN.md`).
- System/network qualification (100 diagnostic images with `pool1.out`/`pool2.out` exported from C, 1,000-image logits/argmax = 771 correct, 82/0 host self-test) and firmware driver probing/fallback (`PK-S-01..03`).
- Full-SoC Vivado 2025.1 synthesis and routing at 100 MHz against C-D11 ceilings (`<= +1,000 LUT, +700 FF, +1 RAMB36, +1 DSP`, `WNS >= 0`, `WHS >= 0`, `DRC = 0`).
- Board runs, JTAG loads, bitstream/ELF programming, and C-D10 matched latency/traffic measurements.

## Open items for Part 2 integration

| ID | Description and conservative reading taken in Part 1 |
|---|---|
| OPEN-01 | `M > 1024` with matching `Hout * Wout == M` (`rej_abi_m_over_1024`, `34x34=1156`): literal `SPEC.md PK-V-01` checks `hout * wout == M` (which holds), so Part 1 expects `ERROR_CODE = 1` and `PK_STS = 0` (inherited ABI `M <= 1024` fault, consistent with `e130f5a` and B3 OPEN-02), whereas `golden.py:reject_reasons()` tags `m > MAX_M` as `"m_mismatch"` (`reason = 4`). Verify against pinned C2 RTL in Part 2. |
| OPEN-02 | Simultaneous `wg_en = 1` bad WG geometry and `pk_en = 1` bad PK geometry: `e130f5a` clarifies `PK_STS` records its first failing PK-V-01 reason whenever any PK-V-01 check fails; confirm in Part 2 whether `WG_STS` also latches concurrently or is independent. |
| OPEN-03 | `LAST_DMA_WR` (`0x2014`) exact cycle accounting: Part 1 verifies `LAST_DMA_WR > 0` whenever C writes occur (`PK-F-02`). Part 2 should calibrate exact cycle agreement between the subsystem `wr_pend_w` counter and the external HP0 `AW..B` observation window. |
| OPEN-04 | Part 2 adapter binding must connect `obs_col_*`, `obs_buf_*`, `obs_hold_valid`, `obs_tile_end`, `obs_emit_*`, `obs_write_c_silent`, and `obs_done_pulse` to C2 RTL and poison the row-buffer RAM at reset in simulation (`VERIFICATION.md`). |
| OPEN-05 | Five peer-dependent stall antecedents (`P_AXIL_{AW,W,AR}_STABLE`, `P_B_STABLE`, `P_R_STABLE`) are checked whenever observed but excluded from mandatory per-run antecedent failure because a compliant peer can stay continuously ready. Even excluding those, 23 HP0 write-channel assertions remain required under randomized backpressure (`+BP=1`). |
