# Old-vs-New CSR Validation Equivalence and Post-RTL-Change Regressions

No RTL files changed during this follow-up run. The original RTL is pinned in `tools/csr_width/reference`;
Verilator executes both RTL versions inside a shared miter, comparing all public outputs before and after every clock edge.
An SVA assertion checks `gold.validation_error == narrow.validation_error` directly on every clock edge,
not merely error codes latched after START. Public outputs and snapshots are still compared pre- and post-edge.
An independent C++ oracle using `uint128` verifies overflow and error precedence without relying on Python `assert` statements.

| Verification tier | Normal | -O |
| --- | ---: | ---: |
| Additional boundary cases | 561 PASS | 561 PASS |
| Additional random jobs, 4 seeds × 10,000 | 40,000 PASS | 40,000 PASS |
| Clock edges compared in follow-up | 527,293 | 527,293 |

Additional boundary cases cover A/B/C misalignments 0..7; all `dma_addr_bits` values 1..64 plus invalid widths;
inclusive uint64 end/carry boundaries, width limits, exact-fit/front-clipped/tail-clipped/inverted RAM windows;
all `ram_region_valid` masks, bidirectional overlaps/adjacencies, and simultaneous multi-error combinations.
Every seed must exercise validation outcomes 0, 1, 2, 3, 4, and 9 rather than testing only accepted jobs.

Prior baseline lockstep coverage: 2,225 boundary cases + 262,144 tile/chunk combinations
+ 512 random jobs = 264,881 jobs/mode, plus 1,000,000 random bus cycles/mode,
totaling 4,443,455 clocks/mode. The baseline JSON field `directed_jobs` sums
those three job groups rather than counting directed cases alone. Baseline counts are not added into the follow-up figures above.

Actual post-RTL-change regression records (executed runs, not read-only freshness checks):

| Suite | started_utc | finished_utc | Scope |
| --- | --- | --- | --- |
| RTL | 2026-10-21T13:12:01.337753+00:00 | 2026-10-21T13:13:01.787879+00:00 | 9 groups / 70 executions per mode; 20 vectors, 21 requests, 12 SVA groups |
| HAL_RTL | 2026-10-21T13:13:57.598998+00:00 | 2026-10-21T13:17:52.101161+00:00 | 20 vectors, 7 rejects, 2 recoveries, 200 trained networks / 400 GEMMs per mode |
| CPU_RTL | 2026-10-21T13:24:53.705610+00:00 | 2026-10-21T14:45:39.759735+00:00 | 223 executions per mode; 20 vectors, 1 boot checking 7 rejects, 2 recoveries, 200 networks |
| P205 | 2026-11-15T08:16:38.674173+00:00 | 2026-11-15T08:16:51.722025+00:00 | p2/05_soc_integration_verification/reports/regression.json |
| P301 | 2026-11-15T08:16:34.182597+00:00 | 2026-11-15T08:17:27.211102+00:00 | p3/01_golden_model_vectors/reports/verification.json |
| P302 | 2026-11-15T08:16:33.291777+00:00 | 2026-11-15T08:20:17.257341+00:00 | p3/02_quantized_mlp_cnn/reports/verification.json |
| P303 | 2026-11-15T08:20:51.618000+00:00 | 2026-11-15T08:22:37.927372+00:00 | p3/03_systemc_tlm_vp/reports/verification.json |

Each record above binds the updated RTL fingerprint and log SHA-256 digests, passing in both modes with zero skips.
Before/after CPU parity: every observable field and cycle count across all 223 executions/mode is identical.
Because this follow-up modified only the verification harness, the already-passing CPU corpus was not redundantly rerun
against the unchanged RTL fingerprint. `--check` verifies freshness only and is not a new test execution.

Supporting decomposed formal proofs: quotient SAT + exhaustive RTL arithmetic + address/error-priority SAT
+ invalid-dimension SAT. Timed-out monolithic SAT attempts are never counted as PASS.
This does not claim unbounded whole-SoC sequential proof or physical FPGA/board sign-off.

Reproduce in WSL from the repository root:

```bash
python tools/csr_width/validate_followup.py --run
python tools/csr_width/validate_followup.py --check
python -O tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
```

Follow-up records: `verification.json`, `normal.json`, `optimized.json`, and logs in the same directory.
Baseline, formal, and regression evidence reside in the parent directory, with exact dependency hashes recorded in JSON.
