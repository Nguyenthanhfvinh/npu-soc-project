# CSR Validation Width Narrowing — Current Results

Preserves ABI, MMIO decode, START/snapshot timing, and cycle latency. Normal/`-O` lockstep,
exhaustive arithmetic, decomposed SAT proofs, CPU cycle-parity checks, and routed timing
all PASS. These checks do not substitute for full-SoC or physical board sign-off.

See [timing](TIMING_REPORT.md), [gate](verification.json),
[proof](composed_verification.json), and [lockstep](lockstep_verification.json).
Fixed reference inputs for equivalence testing reside in
[tools/csr_width/reference](../../tools/csr_width/reference/README.md).
Only the current report is maintained; report backups are not created before edits.
