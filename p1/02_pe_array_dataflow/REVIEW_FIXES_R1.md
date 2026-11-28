# P1-02 V0 / R1 — Verification and Review Report

**Source reviewed:** P1-02 R0 HAS, Mermaid diagram, `systolic_reference.py`, and the original P1-02 ZIP produced earlier in the project. **Status:** revised Python model verified; RTL gates outstanding.

| Finding | Confirmed from R0 | Fix in R1 | Evidence |
|---|---|---|---|
| Type checking and assert bypass | `assert` allowed invalid input under `python -O`, and float operands were not rejected | Central `_check_matrices` and `_positive_int`, raise `ValueError` | `test_reject_non_int8_values`, `test_reject_k_out_of_range`, `test_reject_invalid_configuration`; both test logs |
| Continuous vs sequential K chunks | One ideal-K-stream table obscured chunk drain overhead | Formula and tables explicitly separate two schedules | `test_cycle_estimate_continuous_vs_chunk` and `test_cycle_matches_simulation_for_skinny_layer` |
| Multi-output tiling | `ideal_systolic_tile` accepted only up to D rows/columns | New `ideal_systolic_gemm` wrapper serializes output tiles | `test_multi_tile_1x10`, `test_multi_tile_17x19`, dimension 4/16 cases |
| Verification gate claims | START/BUSY/reset and full-system timing were not modeled | Gate matrix splits Python PASS vs DEFERRED | HAS Section 8 and README |
| Missing `.mmd` in user's local folder | Not verifiable on remote Windows path; `.mmd` was present in old generated ZIP | R1 ZIP explicitly includes `.mmd`, with archive integrity verification | [diagrams/P1_02_COMPUTE_ENGINE_V0.mmd](diagrams/P1_02_COMPUTE_ENGINE_V0.mmd) in this project |
| README status | Prior parent README absent/outdated | Regenerated root README, P1 README and P1-02 README | See archive tree |

## Corrected ideal cycle counts

`M=1`, `N=10`, `K=1352`, `K_TILE=64`; 22 chunks per output tile, serialized tiles; no DMA/setup/store/stalls.

| D | Continuous K | Drained K chunks | Added cycles |
|---|---:|---:|---:|
| 4 | 4,074 | 4,452 | 378 |
| 8 | 2,732 | 3,320 | 588 |
| 16 | 1,382 | 2,012 | 630 |

## Test command

`python systolic_reference.py` and `python -O systolic_reference.py` each report **19 tests passed**. This proves only the defined pure-Python model, not actual RTL/FPGA performance.

## Outstanding gates

1. **P2 MAS:** define CSR FSM rules, START when BUSY, reset/abort semantics and accurate command protocol.
2. **P1-03:** scratchpad/feeder bandwidth, K_TILE capacity, AXI DMA load/store and stalls.
3. **P3/P4:** VP/RTL assertions and fault injection for reset, invalid command, AXI errors, and interrupt protocol.
4. **P1-05/P7:** measured time/resource performance; no inference speedup has been established.

## Project integration verification — 2026-10-15

The reviewed R1 package was imported into the existing project after both normal and optimized Python runs passed 19/19 tests. All 12 entries in the source package's SHA256 manifest were verified before import. An additional 32 deterministic comparisons against an independent scalar dot-product calculation passed for array dimensions 1/4/8/16, M/N tails, K tails, and chunk sizes larger than K.

- Existing R0 files are preserved byte-for-byte in [archive/R0/](archive/R0/).
- `systolic_reference.py` is unchanged from the reviewed R1 source.
- Parent-document links use the project's P0/P1 paths; the standalone Mermaid file is in `diagrams/` and matches the HAS code block.
- Root and P1 README status tables now identify P1-02 R1 as available with Python verification, and P1-03 as the next step.
- The two test logs are regenerated from the installed R1 model. These results validate the ideal Python model only; hardware and full-system gates remain deferred.
