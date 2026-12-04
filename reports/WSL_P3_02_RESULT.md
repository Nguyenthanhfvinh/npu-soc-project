# P3-02 — WSL/Linux Results

**PASS functional gate in both normal and `-O` modes, with zero skips.** Verified the actual execution records from `/home/vinh/npu-tests/p302-V3rKHS`, reran both read-only freshness checks, and saved a snapshot into the Windows workspace. Native C tests were not rerun on Windows, and the historical BLOCKED logs were not overwritten.

Environment: Python 3.14.4, GCC 15.2.0 on WSL Ubuntu. The final full run completed on **18 October 2026 at 16:11:27.368800 Bangkok time (09:11:27.368800 UTC)**. The user ran the full runner twice; the snapshot retains the final run without double-counting tests across both runs.

| Verification suite | Result per mode |
|---|---|
| P2-05 baseline chain | 200 test runs, PASS, zero skips |
| P3-01 | 38 tests, 23 live GEMMs, 21 request checkpoints, PASS |
| P3-02 unit | 43/43 PASS, zero skips |
| P3-02 full networks | 5/5 PASS = 3 nominal cases + 2 stalled runs |
| Actual GEMM / intermediate | 10 GEMM jobs, 56/56 tensor comparisons PASS |
| Artifact generation | Byte check PASS |
| Freshness `--check` | PASS in normal and `-O` |

Evidence snapshot:

- [Capture record](verification_snapshots/wsl_p302_20261018T091127Z/CAPTURE.json): environment, timestamps, command/output of both freshness checks, and comparison against Windows sources.
- [P3-02 verification](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/verification.json).
- [Live normal](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/live_normal.json) and [live optimized](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/live_optimized.json).
- [P3-01 verification](verification_snapshots/wsl_p302_20261018T091127Z/p3/01_golden_model_vectors/reports/verification.json), [P2-05 regression](verification_snapshots/wsl_p302_20261018T091127Z/p2/05_soc_integration_verification/reports/regression.json).
- [Snapshot manifest](verification_snapshots/wsl_p302_20261018T091127Z/SHA256SUMS.txt): 341 files, comprising three byte-preserved packages and the capture record. Caches are excluded.

Input hashes from the WSL run match the sources, specifications, and artifacts on Windows. Only two evidence manifests (P2-05 and P3-01) differ because the Windows packages retain earlier FAIL execution logs whereas WSL contains PASS logs. Absolute paths inside JSON files preserve the original WSL invocation paths. This is an evidence archive; do not copy the snapshot directory elsewhere and treat the recorded invocation paths as a fresh run.

Historical DELIVERY_STATUS/DELIVERY_SUMMARY files and implementation reports inside the package/snapshot still describe the BLOCKED Windows handoff. The PASS execution records and this report document the new Linux results without rewriting that history.

Native Windows execution remains **BLOCKED_APPLICATION_CONTROL**; do not conclude that the Windows policy has been changed. Synthetic functional PASS does not yet establish trained-model accuracy, CVA6 firmware execution, SystemC/TLM, RTL, physical isolation, or FPGA closure. The next step is implementing the VP against the P2 contracts and P3 vectors/golden model.
