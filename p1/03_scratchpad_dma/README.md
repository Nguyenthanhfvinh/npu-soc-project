# P1-03 — Scratchpad Memory & DMA V0 · R1

This R1 package corrects R0 padding and DMA-address scoreboard gaps and continues from the **signed-INT8 / INT32 output-stationary P1-02 R1** baseline, without modifying P1-02. It is a P1 architectural proposal with functional Python validation; NOT an AXI RTL simulation, timing proof, or FPGA result.

## Files

- [P1_03_SCRATCHPAD_DMA_HAS_V0.md](P1_03_SCRATCHPAD_DMA_HAS_V0.md) — proposed hardware architecture, memory layout, AXI DMA path, timing assumptions and gates.
- [diagrams/P1_03_SCRATCHPAD_DMA_V0.mmd](diagrams/P1_03_SCRATCHPAD_DMA_V0.mmd) — editable subsystem diagram, matching the HAS code block.
- [scratchpad_dma_reference.py](scratchpad_dma_reference.py) — packed A/B tile builder, explicit K/M/N masking, addressed DDR read/write scoreboard, independent expected-address trace, burst splitter, raw INT32 C unpacking, 29-test regression.
- `P1_03_TEST_RESULTS.txt`, `P1_03_TEST_RESULTS_OPT.txt` — Python normal/optimized regression.
- `P1_03_P102_CROSSCHECK.txt` — optional 32-case arithmetic cross-check against P1-02 R1.
- `test_against_p102.py` — run cross-check when P1-02 lives in sibling project folder.
- `SHA256SUMS.txt` — checksums of package members.
- [sync_parent_readmes.py](sync_parent_readmes.py) — corrected parent README synchronizer.
- [test_sync_parent_readmes.py](test_sync_parent_readmes.py) — nine regression tests for tables, stale overview text, links, code blocks, line endings and repeated runs.
- [REVIEW_FIXES_R1.md](REVIEW_FIXES_R1.md) — fixes and local integration verification.
- [archive/README.md](archive/README.md) — original workspace R0 files.

## Project integration

The reviewed R1 package is installed in this folder. Original workspace files are preserved in `archive/R0/`. The numerical/DMA model is unchanged from the reviewed R1 source; local changes fix README synchronization, documentation links and diagram consistency.

Root `README.md` and `p1/README.md` now report P1-03 R1 and identify P1-04 as the next step. The synchronizer created byte-for-byte `.p103-r1.bak` backups before updating the parents. See [PARENT_README_UPDATES.md](PARENT_README_UPDATES.md) for its scope.

## Test commands

```bash
python scratchpad_dma_reference.py
python -O scratchpad_dma_reference.py
python test_against_p102.py
python test_sync_parent_readmes.py
python -O test_sync_parent_readmes.py
```

The cross-check command (`python test_against_p102.py`) requires `../02_pe_array_dataflow/systolic_reference.py` to exist. The numerical comparison targets P1-02's `matmul_ref` and `ideal_systolic_gemm`; it is *not* a bus/RTL/CSR validation. The model suite has 29 tests; the README synchronizer has 9 separate tests.

## Key baseline decisions

8×8 PE, K_TILE=64, one A scratchpad (512B), one B scratchpad (512B), one C output buffer (256B); per-PE 32-bit local registers are physically separate. 64-bit AXI4 master is an assumption. Transfers are one at a time; no ping-pong overlap. CPU prepares fixed-size zero-padded packed DDR tiles.

**R1 verification:** 29/29 local unit tests pass (regular and `-O`), including dirty
K/M/N padding, multi-tile DDR scoreboard, wrong tile A/B addresses and C overlap
mutations. Optional 32-case P1-02 R1 cross-check must pass in the project tree.
**NOT proven:** AXI handshakes/backpressure, bus errors, reset/IRQ/START-while-BUSY,
RTL timing or DDR bandwidth.

**Packed-vs-logical output:** fixed 256-B INT32 packed C tiles contain zero-padded
lanes; unpacking yields only M×N valid INT32 results.

Next: **P1-04 — CSR, Controller, IRQ & Cheshire Integration**.

Parent documents: [V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md), [P1-01 HAS](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md) and [P1-02 R1](../02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md). Continue with [P1-04](../04_control_csr_integration/README.md).


## Technical cleanup — 2026-10-18

Native WSL normal/-O reruns now have structured results in reports/verification.json (optimization, UTC start/finish, zero skips, exact test IDs and SHA-256 log hashes). Legacy text logs were regenerated from actual execution; original bytes remain in the root cleanup snapshot. SHA256SUMS.txt covers all active package files including logs and archives. Run python tools/cleanup/run_p1.py --check from the project root for the 9/9 manifest audit.
