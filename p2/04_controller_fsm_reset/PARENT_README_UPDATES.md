# Local parent status after importing P2-04 R1

- P2-01: ABI 1.0, 25 registers, 28/28 Python/C tests in both modes.
- P2-02: R1 compute timing, 38/38 tests in both modes.
- P2-03: R1 integrated AXI behavioral GEMM, 63/63 tests in both modes.
- P2-04: R1 + actual live binding to installed CSR/compute/DMA; INT-01…INT-09 pass in both modes, no skips. Discovery 51/51 (42 unit + same 9 INT), P1-03 crosschecks 5/5. Python live gate closed; physical recovery/RTL remain OPEN.
- P2-05: not started. Whole-NPU MAS/verification synthesis is subsequent work; this change closes the P2-04 Python gate only.

The original supplied parent note is preserved at `archive/SOURCE_R1_PARENT_README_UPDATES.md`; it still describes R0/25 tests and is not used as current status.
