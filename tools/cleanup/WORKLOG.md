# P0-P4 technical cleanup work log

User-authorized scope (2026-10-18): migrate active P0 to V0; 9/9 active manifests;
structured P1 reruns; refresh mutable WSL chain; real trained MLP/CNN parity and
accuracy; concrete Cheshire/CVA6 integration baseline and isolation protocol/HAL;
P4 synthesizable CSR/compute/DMA/controller with 12 assertion obligations and
20 golden-vector/21 request RTL replay. Preserve all historical evidence.

Execution order:

1. Preserve pre-cleanup package bytes in reports/technical_cleanup_20261018/before.
2. Implement P0 migration, P1 structured runner and manifest-aware freshness chain.
3. Pin locally installed Cheshire sources; define implementable platform/isolation
   integration profile and HAL, distinguishing selected contracts from measured
   SoC/FPGA proof.
4. Train reproducible real-data MLP/CNN, quantize to approved V0, compare all actual
   intermediate tensors across independent golden/host C11/SystemC.
5. Implement P4 RTL, assertions, independent bus/memory BFM and replay regression.
6. Refresh active native WSL records in dependency order; final normal/-O freshness;
   update current status/audits with exact evidence and remaining physical gaps.

Initial environment: WSL has SystemC 3.0.2, GCC 15.2, Python 3.14.4, Verilator,
Yosys and riscv64-unknown-elf-gcc. CMake available. No global Windows policy edits.
Only workspace source/evidence are edited; WSL build/training outputs are task
workspaces. No subagents requested or used.

Progress and actual test outcomes will be appended as work is completed. Do not
mark board boot, timing closure, physical isolation or accuracy PASS without
the corresponding execution evidence.

Completed: pre-cleanup snapshot 620 files; P0 raw-only V0 API and 20 tests PASS normal/-O; P1-02 19, P1-03 29 plus 32-shape crosscheck, P1-04 28+11 PASS normal/-O, structured results and 9/9 manifests generated. P2-05 verifier updated to require nine manifests and fingerprint P0 + P1 text logs. P3-03 baseline binding changed to active P3-02 recursive freshness. Final chain rerun still pending all source/doc changes.
Training completed with real pinned Keras MNIST (published SHA 731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1): 60k training examples, MLP 8 epochs/CNN 6 epochs NumPy Adam. 100 held-out stratified test examples (10/class), calibration first 512 train only. artifacts under p3/04_trained_workloads/artifacts, float checkpoints and integer JSON parameters; trained cross-backend parity still pending.

Completed native WSL cleanup: P0 20/P1-02 19/P1-03 29+32 shapes/P1-04 28+11,
normal/-O, zero skips; nine active manifests; refreshed P2-04 51+5 (same9 INT).
Mutable P2-05/P3-01/P3-02/P3-03 PASS. SystemC24 tests/78 scripts in each
Release/Debug+UBSan mode; trained100 held-out/model, MLP99/CNN97,2300 tensor
comparisons and800 actual GEMM jobs/mode across Python-live+C11/SystemC+C11.
P4 actual RTL70 executions/mode in9 groups,20 vector/21 request replay,
12 SVA groups/four covers hit, Yosys zero problems. HAL host PASS/RV64 compile.
Final16 read-only freshness checks PASS, zero skips/hash mismatches;620 original
snapshot files verified. Original Windows blocked record copies also exposed in
reports/verification_snapshots/windows_blocked_20261018T095735Z/.
Current report and audit at project root. Full SoC/physical gates remain open
as explicitly listed; no CVA6 boot, cache/PLIC, physical isolation or FPGA claim.
