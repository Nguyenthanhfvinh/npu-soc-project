# P3-03 — Verification scope and acceptance

24 directed unittest methods with subcases; test 06 runs 21 request checkpoints, test 07 runs 20 GEMM vectors, test 24 runs 4 budget/output checkpoints. Subcases are not counted as new tests. The DUT is the C++/SystemC executable, not a mock that returns expected values. `tests/test_platform.py` is the executable mapping.

| Test suffix | Obligation | Evidence / explicit limit |
|---|---|---|
| 01…05 | VP-01 local CSR | 25 reset values; all 16 write strobes; RO/reserved/decode; malformed TLM; nonzero/high CSR base; annotated delay; 160 bus requests compared directly with the P2-01 CSRController |
| 06 | VP-01 START validation | 21 P3-01 request fixtures, cap 65,536 reached with a valid shape; READY=0 so the huge job is not executed |
| 07…08 | VP-02 functional / VP-03 LT | All 20 independent packed golden C; dirty tails, K boundaries/max, high/end uint64, page edge; whole tuples/wire payload, burst list, A/B unchanged; latency/CE stalls |
| 09…13 | VP-01/06 local behavior | Snapshot ownership, START BUSY, last write response, IRQ signal/mask, W1C set-dominant, pre-edge read/START, ACK/restart; no CVA6/BSP |
| 14…15 | VP-03 errors | Generic/address response on A/B and write; no compute from failed prefix, partial C at later tile invalid, no ghost DONE |
| 16…19 | VP-05 reset subset | Retained offered work, one issued read/write burst drain, CE-held compute, collector/reset, no next stage/store |
| 20 | VP-05 untrusted completion | A non-quiesced extension stimulus keeps the owner; W1C/reset/START do not re-arm; physical isolation/recovery release not yet available |
| 21…22 | VP-03 target contract | Independent target geometry/permissions/unmapped payload checks; not an AXI monitor |
| 23 | VP-01/05 same-edge reset | Reset dominates final completion, no DONE/IRQ/counter leak |
| 24 | VP-08 LT ledgers | Four pinned P2 cycle sums and actual output; START-to-terminal/control overhead reported separately |

Release normal/-O run the same 24 methods with zero skips; Debug+UBSan reruns the 24 methods with `halt_on_error=1`, checking C++ safety even where Release drops standard asserts. All production checks use explicit require and do not rely on `assert`. Build flags, library binding (`ldd`), binary hash, command/log/result hashes and UTC timestamps are recorded. UBSan applies to the VP code being built; no claim is made that the SystemC distro library is instrumented.

Network gate per mode: MLP batch 1, MLP batch 13, CNN batch 1, plus MLP/CNN with latency/CE stalls = 5 runs, 10 actual SystemC GEMM jobs, 56 tensor comparisons. The CPU path uses the actual independent P3-02 C11; expected values are read from frozen artifacts after the actual graph runs. Every dtype/shape/value and padding must match; final INT32 logits/argmax follow the contract. CVA6 firmware is not run.

The worker JSON keeps the trace of each C++ execution, test ID, actual input/output image hashes, stage descriptors/tokens, memory transaction timings/responses, MMIO responses and observed IRQ checkpoints. Coverage bins are derived from the traces: five stage kinds; IDLE/BUSY/DONE/ERROR/QUIESCE; read/write; OK/generic/address response; page-edge one beat; >4 GiB/end uint64; CE hold; retained offer/owner; masked pending/unmasked IRQ. This is coverage of the LT model, not AXI cross coverage or SVA.

`run_verification.py --run` checks the frozen P3-02 WSL snapshot, the byte binding with the source/spec/vectors in use and the build/run matrix before recording PASS. Earlier suites are not rerun and presented as new tests. `--check` requires exact test IDs/count, complete network hashes, matching source/doc/vector/log/build evidence, manifest coverage and no skips. There is no fallback when SystemC/compiler/baseline is missing. PASS is only at the P3-03 LT level; all RTL/SoC/FPGA gates remain OPEN.
