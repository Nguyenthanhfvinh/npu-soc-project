# Current execution summary — p3/03_systemc_tlm_vp

**PASS**, native WSL/Linux.

Started UTC: 2026-10-18T11:12:41.280784+00:00

Finished UTC: 2026-10-18T11:14:34.353670+00:00

| Build/mode | Tests | Actual C++ scripts | Skips |
|---|---:|---:|---:|
| release/normal | 24 | 78 | 0 |
| release/optimized | 24 | 78 | 0 |
| debug_ubsan/normal | 24 | 78 | 0 |
| debug_ubsan/optimized | 24 | 78 | 0 |

Release also runs five synthetic networks/ten actual SystemC GEMM jobs/56 tensor comparisons in each mode. The active P3-02/P3-01/P2-05 chain is checked recursively. Real trained evaluation is separate in P3-04.

Verification record SHA-256: `b7d4ced32c0647b891dcd41abe008500deb11f1209576b6e1460db5115bf4d24`.

No CVA6 boot, real cache/PLIC, physical isolation, primitive SRAM timing or FPGA sign-off is implied.
