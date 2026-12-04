# Project Cleanup Results — 16 November 2026

Deleted **10,239 files**, corresponding to **4.76 GiB** of logical space; removed 525 empty directories.
The project retains approximately **13.13 GiB**. This is the total logical file size, not a physical disk-block measurement.

| Cleaned category | GiB |
| --- | ---: |
| Root tool scratch | 0.005 |
| Vivado temporary scratch | 0.000 |
| Superseded antenna repair trial output | 0.124 |
| Superseded R1/failed ASIC proof workspace; historical reports retained | 3.290 |
| Regenerable compilation intermediate; simulator binary retained | 1.097 |
| Python bytecode cache | 0.003 |
| Vivado run-directory duplicate; sealed checkpoints retained | 0.240 |

Retained all source code, documentation, models/trained artifacts, toolchains, executable simulators, record-referenced FPGA checkpoints, the 648-partition R2 proof, and upload packages in `exports/`.

Verified 17,165 protected files: no missing files or size/mtime changes. Documentation hash records, P4/IP manifests, and HAS all PASS; 22 active documents have zero broken internal links.

Post-cleanup native checks: all three R2 FPGA candidate lineages and the CPU gate PASS; ASIC baseline is PASS_EDUCATIONAL_BASELINE, and EQY/PDR is 648/648 PASS. Slow-corner setup and fast-corner hold remain OPEN as before; there is no board or foundry sign-off yet.

Bulk workspaces from the R1 proof and superseded ASIC trials were deleted; historical logs and records were retained. Recreating those workspaces requires rerunning the corresponding drivers. Caches and intermediate compilation files will be regenerated on build. No execution hash records were modified to ignore missing files.

Details: [plan and file list](PROJECT_CLEANUP_PLAN.json), [verification results](PROJECT_CLEANUP_RESULT.json), [ASIC log](PROJECT_CLEANUP_ASIC_CHECK.log).
