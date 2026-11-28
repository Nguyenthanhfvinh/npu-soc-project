# Current execution summary — p4

**Cập nhật record hiện tại:** PASS; started UTC `2026-11-15T09:39:22.856807+00:00`, finished UTC `2026-11-15T09:40:32.133778+00:00`.
Nguồn: [verification.json](verification.json), SHA-256 `61b16f0b7215e0ce3547dc547425f0d07ea3e2cd208f46da504deb0b1e547acb`.
RTL R2 bật ping-pong; các thời gian/hash cũ trong phần lịch sử không xác nhận freshness hiện tại.


**PASS**, native WSL/Linux.

Started UTC: 2026-11-15T09:39:22.856807+00:00

Finished UTC: 2026-11-15T09:40:32.133778+00:00

| Mode | Directed groups | Actual RTL executions | Skips |
|---|---:|---:|---:|
| normal | 9 | 70 | 0 |
| optimized | 9 | 70 | 0 |

20 independent packed GEMM vectors and21 CSR request checkpoints are included. SVA is compiled with --assert, merged cover data is retained; Yosys process/memory/check reports zero problems. Per-channel reset stalls and exact retirement/MMIO races are actual RTL events.

Verification record SHA-256: `61b16f0b7215e0ce3547dc547425f0d07ea3e2cd208f46da504deb0b1e547acb`.

No CVA6 boot, real cache/PLIC, physical isolation, primitive SRAM timing or FPGA sign-off is implied.
