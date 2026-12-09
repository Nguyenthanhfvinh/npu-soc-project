# IP v1.1 (`npu_zynq:1.1`) Baseline Map

Base revision: `ec2641be9250f74aa82078078d340fbd0f3b8323`
WP0 classification source: `4107a0865fc8802324ddccab6b38f58945c5420f:reports/audit_20261209/WP0_CLASSIFICATION.md`
Scope: `ip_package/npu_zynq_v1.1/` (33 files listed in `SHA256SUMS.txt`).

## Summary

- `ip_package/npu_zynq_v1.1/` is a frozen v1.1 Vivado IP-Catalog release. Development sources under `fpga/zedboard/` evolved after v1.1 was packaged (CNN INT8 post-process v1 and CIFAR-10 upgrades); drift against current development sources is informational only and does not invalidate the frozen package.
- `package_ip.py --check` enforces raw-byte SHA256 integrity of every package file against `SHA256SUMS.txt` (no EOL normalization, no file excluded; missing and unlisted files fail with exit code 1) and reports source drift separately as informational output (`--check-drift` reports drift with exit code 0 if equal, 2 if drifted).
- Permitted WP7 manifest updates (11 of 33 lines total):
  - **10 lines** proven `EOL_ONLY` in WP0 (sealed on CRLF copies, normalized to LF in `cdfc388` without reseal).
  - **1 line** (`package_ip.py`) updated in WP4 to split integrity and drift checks (new LF SHA256: `a6985a641c31d51c0656f0128fb9797837234c768e2c3177b5b209b7d803d5bb`).
  - **22 lines** are `MATCH_AS_IS` and must NOT be modified in WP7.

## Per-File Baseline and Permitted WP7 Action

| # | Package path | Baseline (revision + source path) | WP0 manifest category | Dev source drift (vs `COPIES`) | Permitted WP7 action |
|---|---|---|---|---|---|
| 1 | `component.xml` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/component.xml` (package-owned, Vivado IP-XACT) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 2 | `constraints/zedboard_leds_example.xdc` | `7a3ad64`..`ec2641b` `fpga/zedboard/constraints/zedboard.xdc` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 3 | `package_ip.py` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/package_ip.py` (package-owned; updated in WP4) | `MATCH_AS_IS` (at `ec2641b`) | N/A (package-owned) | Update to WP4 LF SHA256 (`a6985a641c31d51c0656f0128fb9797837234c768e2c3177b5b209b7d803d5bb`) |
| 4 | `README.md` | `d585673`..`ec2641b` `ip_package/npu_zynq_v1.1/README.md` (package-owned) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 5 | `rtl/npu_array.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_array.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 6 | `rtl/npu_axi_dma.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_axi_dma.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 7 | `rtl/npu_axi_isolation.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_axi_isolation.sv` (CRLF variant in old manifest) | `EOL_ONLY` | `MATCH_AS_IS` | Update to LF SHA256 (`08813df1e6b8933fa37e924001d701cb15ac070009b3e2c2eb735245fb28f714`) |
| 8 | `rtl/npu_collector.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_collector.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/npu_collector.sv`) | `MATCH_AS_IS` | `SOURCE_CHANGED` (info only) | None |
| 9 | `rtl/npu_compute.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_compute.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 10 | `rtl/npu_controller.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_controller.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/npu_controller.sv`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`42d6645e3590e2621b07ba19f7de30c5f56bf564f127badf680a06690a52f9d1`) |
| 11 | `rtl/npu_csr.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_csr.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/npu_csr.sv`) | `MATCH_AS_IS` | `SOURCE_CHANGED` (info only) | None |
| 12 | `rtl/npu_isolation_guard.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_isolation_guard.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 13 | `rtl/npu_pe.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_pe.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 14 | `rtl/npu_platform_wrapper.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_platform_wrapper.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/npu_platform_wrapper.sv`) | `MATCH_AS_IS` | `SOURCE_CHANGED` (info only) | None |
| 15 | `rtl/npu_scratchpad.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_scratchpad.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 16 | `rtl/npu_skew.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_skew.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 17 | `rtl/npu_sram_macro.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/npu_sram_macro.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 18 | `rtl/npu_top.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_top.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/npu_top.sv`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`84ca39213b923dc9670f440b2a7bcab610f5a030aa7d4eba18e1a4180a4943e0`) |
| 19 | `rtl/zedboard_axil_bridge.sv` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/zedboard_axil_bridge.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 20 | `rtl/zedboard_npu_subsys.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/rtl/zedboard_npu_subsys.sv` (frozen v1.1 copy of `fpga/zedboard/rtl/zedboard_npu_subsys.sv`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`c0be1ba8435bb12c90f2cc112d797dcf7c974118b9a39593b144875837ff2156`) |
| 21 | `rtl/zedboard_npu_subsys_v.v` | `7a3ad64`..`ec2641b` `fpga/zedboard/rtl/zedboard_npu_subsys_v.v` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 22 | `scripts/package_ip.tcl` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/scripts/package_ip.tcl` (package-owned) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 23 | `scripts/validate_ip.tcl` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/scripts/validate_ip.tcl` (package-owned) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 24 | `sim/npu_assertions.sv` | `7a3ad64`..`ec2641b` `p4/assertions/npu_assertions.sv` (raw) | `MATCH_AS_IS` | `MATCH_AS_IS` | None |
| 25 | `sim/zedboard_subsys_tb.sv` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/sim/zedboard_subsys_tb.sv` (frozen v1.1 copy of `fpga/zedboard/sim/zedboard_subsys_tb.sv`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`1b22c037c93101c2aa7f81fddd13557442cb4090b3f544279d3fc2b4ca849af9`) |
| 26 | `sw/zedboard_npu_driver.c` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/sw/zedboard_npu_driver.c` (frozen v1.1 copy of `fpga/zedboard/sw/zedboard_npu_driver.c`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`43a80f9ab6c489f6743da499f06ce581931fc8f62212f5b6fef25072d387f2ed`) |
| 27 | `sw/zedboard_npu_driver.h` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/sw/zedboard_npu_driver.h` (frozen v1.1 copy of `fpga/zedboard/sw/zedboard_npu_driver.h`; CRLF variant in old manifest) | `EOL_ONLY` | `SOURCE_CHANGED` (info only) | Update to LF SHA256 (`309e66a5e7607868620a36ff262cec5f6a10a8f5425015c9b1c802f0437a226b`) |
| 28 | `validation/drc.txt` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/validation/drc.txt` (package-owned, 2026-11-22 Vivado validation) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 29 | `validation/route_status.txt` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/validation/route_status.txt` (package-owned, 2026-11-22 Vivado validation) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 30 | `validation/timing_summary.txt` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/validation/timing_summary.txt` (package-owned; CRLF variant in old manifest) | `EOL_ONLY` | N/A (package-owned) | Update to LF SHA256 (`088db26af70c6b461a30cf3c0c193612e4a6384f68d4f8aa78ae06cd7533b647`) |
| 31 | `validation/utilization_summary.txt` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/validation/utilization_summary.txt` (package-owned, 2026-11-22 Vivado validation) | `MATCH_AS_IS` | N/A (package-owned) | None |
| 32 | `validation/validation.json` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/validation/validation.json` (package-owned; CRLF variant in old manifest) | `EOL_ONLY` | N/A (package-owned) | Update to LF SHA256 (`afcb7615d6ab8fdc6fb79a82c84410d49547c9fbff17609f77f0238b8c46f13c`) |
| 33 | `xgui/npu_zynq_v1_1.tcl` | `7a3ad64`..`ec2641b` `ip_package/npu_zynq_v1.1/xgui/npu_zynq_v1_1.tcl` (package-owned; CRLF variant in old manifest) | `EOL_ONLY` | N/A (package-owned) | Update to LF SHA256 (`24d009986a455d50fba84f465be93030bf4b387ba34f7e8d1a63f87bc8308057`) |
