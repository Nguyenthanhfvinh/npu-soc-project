# P1-05 V0 R1 — Review fixes

**Date:** 2026-10-15. **Scope:** analytical budgets and consistency with installed P1-02/03/04 R1; no new hardware-performance claim.

| Finding | Correction | Verification |
|---|---|---|
| The illustrative 32×16×128 GEMM was labeled MLP; the selected MLP FC1/FC2 were missing | Added batch-1 FC(784,128) and FC(128,10), renamed the illustrative row to GEMM, regenerated seven report rows | Independent checkpoints for both MLP layers and MLP/CNN GEMM-stage sums; cross-stage checks for all seven shapes |
| README expected ten tests, while R0 already had eleven | R1 documents all fifteen tests and requires zero skips | Normal and optimized suite logs |
| Review still carried the P1-04 duplicate section as an open issue | REV-12/PERF-10 now record it as resolved in the installed P1-04 R1 | Confirmed the upstream HAS has one section 7.1; upstream sources were not modified |
| Controller caps were only sampled above the action limit | Compare model constants and acceptance at dimension limits and the exact 65,536-action boundary | P1-04 accepts (1024,128,640) and rejects (1024,128,641), matching the analytical profile |
| Reproducibility test regenerated reports twice but did not detect stale tracked artifacts | Compare committed CSV/JSON bytes to a fresh 100 MHz generation; JSON uses deterministic UTF-8/LF bytes | Tracked-report and repeat-generation tests |
| Invalid report clocks created an output directory before validation | Validate rows/clock before creating the destination | Invalid-clock test confirms the directory remains absent |
| Parent status and diagram sources were stale or maintained separately | Updated root/P1 status and P2 handoff links; synchronized the HAS Mermaid block with its standalone file | Local Markdown-link and diagram checks |

The valid-K/fixed-tail alternatives remain explicit scenarios. Selected MLP GEMM-stage sums are 44,056/44,824 cycles; CNN sums are 27,355/32,142 cycles. These exclude CPU fallback, packing/cache/driver work, actual bus latency and controller overhead, so they are not end-to-end inference measurements.

Thirteen original R0 files are preserved byte-for-byte in [archive/R0/](archive/R0/). Parent README backups are stored as `.p105-r1.bak`. R1 reports and normal/optimized test logs are regenerated locally; `SHA256SUMS.txt` covers the installed files and archive, excluding Python cache files.

**Result:** 15/15 Python tests pass in both modes, zero skips. The proposed next phase is P2 MAS, starting with the register ABI/interface specification. Tail timing, platform configuration, SRAM timing, reset/abort/drain, physical DMA addressing, IRQ and hardware counters remain open decisions or verification gates.
