# WP0 — Hash and source drift classification (audit 2026-12-09)

Base revision: `ec2641be9250f74aa82078078d340fbd0f3b8323` (branch `Nguyenthanhfvinh/audit-wA`).
All evidence was produced read-only from the worktree at that revision on 2026-12-09
(Windows 11, Python 3.12.10). Logs and helper scripts stay in the scratch area
`C:/Users/vinh/AppData/Local/Temp/npu_audit_20261209/A/` and are identified below by SHA256.

## Categories

Exactly one category per row:

| Category | Meaning |
|---|---|
| `MATCH_AS_IS` | The file on disk hashes to the recorded value byte for byte. |
| `EOL_ONLY` | The recorded value equals the hash of the current file after LF→CRLF conversion; the content is otherwise identical. Proven by recomputation, not assumed. |
| `SOURCE_CHANGED` | The content differs beyond line endings (no LF/CRLF variant of the current file matches). |
| `ARTIFACT_MISSING` | The recorded path does not exist in the tree. |

Method: for each row the current file was hashed raw, after CRLF→LF, and after LF→CRLF.
The baseline was searched in every revision reachable from `HEAD` (17 commits, `7a3ad64`..`ec2641b`),
then in every ref of the repository (399 commits), and finally in the working tree (any file whose
raw / LF / CRLF hash equals the recorded value).

## Background facts that drive the classification

- `fpga/zedboard/reports/verification.json` was produced on 2026-11-22 under WSL2
  (`started_utc` 2026-11-22T08:53:38Z). The repository history starts on 2026-11-28 (`7a3ad64`),
  so the verified sources predate git. The working copy hashed at that time used CRLF line endings
  for some files.
- `ip_package/npu_zynq_v1.1/SHA256SUMS.txt` was generated against CRLF copies. Commit `cdfc388`
  ("ip_package: drop ASIC content, add README, normalize to LF") converted the files to LF without
  resealing the manifest. `.gitattributes` enforces `* text=auto eol=lf`, so every checkout is LF.
- `fpga/zedboard/{rtl,sw,sim}` was already different from the IP v1.1 copies at the initial
  import `7a3ad64` (CNN INT8 post-process v1 work) and changed again in `01ef2ca`
  (CIFAR-10 upgrade). For every file listed as `SOURCE_CHANGED` below, the content at `01ef2ca`
  equals the content at `HEAD`.
- Content-identical snapshots of the 2026-11-22 sources survive inside the tree:
  `ip_package/npu_zynq_v1.1/` (raw or CRLF-equal), `fpga/zedboard/rtl_v1_baseline/` and
  `reports/cnn_int8_postprocess/rtl_before_v1/` (see `wp0_tree_search.log`).

## 1. `fpga/zedboard/reports/verification.json` — 31 inputs

Recomputed result: 16 `MATCH_AS_IS`, 3 `EOL_ONLY`, 10 `SOURCE_CHANGED`, 2 `ARTIFACT_MISSING` (16/31 match).
`verification.json` is a closed record of a past run; the proposed actions never rewrite its hashes.

| # | Path | Expected SHA256 | Actual SHA256 | Baseline (revision + source path) | Category | Cause | Proposed action |
|---|---|---|---|---|---|---|---|
| 1 | `fpga/zedboard/constraints/zedboard.xdc` | `9fa3b53a34b92daa0e650fdfb0f0ca78366076c349e8a84d93a4fd1ab664bba2` | same | `7a3ad64`..`ec2641b` `fpga/zedboard/constraints/zedboard.xdc` (raw) | MATCH_AS_IS | — | None. |
| 2 | `fpga/zedboard/reports/ooc_100mhz/implementation.json` | `f781a5d5aaa8f28c29b2884cf51ed23e81fe5f714190e80ef9f4a12572c5d282` | `9a8edeb000f40c88849bec4a62f8924ce04f78935273c106d0925919d54a8443` | `7a3ad64`..`ec2641b` same path (CRLF variant) | EOL_ONLY | Hashed as CRLF in WSL working copy; stored LF in git. | Keep record; document that the input is content-identical. No rehash. |
| 3 | `fpga/zedboard/reports/soc_100mhz/implementation.json` | `01528af3a0708298801a95ff627e9faae57e4eef36d38166733e9c8f62704a6a` | `3226c99c78468b6287c6679e31661ec9ff00b9a5533de71ef2a7d6356feb4fc9` | `7a3ad64`..`ec2641b` same path (CRLF variant) | EOL_ONLY | As row 2. | As row 2. |
| 4 | `fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.bit` | `17d73d1938a72bd7627d4c10e49ce72fe1eb861ffdec5b7ce7dc6672f0edb04b` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 5 | `fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.xsa` | `24ce17e545ad3e1ba63687ffbabb0df3a5f81d3ce4a108643a77d44d2a8992f7` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 6 | `fpga/zedboard/rtl/npu_array.sv` | `b7e60bb1fe4077d2446b1c15a67cbe2c2bff331a4b9cf70008ff83a9962cb33b` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 7 | `fpga/zedboard/rtl/npu_axi_dma.sv` | `9f9de0130781cc2ba4d8563fea8477cd0b7e7c3695f43df3d705bb2e9af86219` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 8 | `fpga/zedboard/rtl/npu_axi_isolation.sv` | `dff42e39b962c257f4490c7dbb09896cc1c7d13f12c678d645163e922d27bd86` | `08813df1e6b8933fa37e924001d701cb15ac070009b3e2c2eb735245fb28f714` | `7a3ad64`..`ec2641b` same path (CRLF variant) | EOL_ONLY | CRLF at verification time, LF in git. | As row 2. |
| 9 | `fpga/zedboard/rtl/npu_collector.sv` | `e60d244ffa328b8a8afdcb82d811527f862f32ed917a120da0375bf17b0abae4` | `963a63a18b2146ae435c447bc95007352540a01fc0464474d3ae178c4c63fbba` | No git revision of this path matches. Content-equal snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_collector.sv`, `fpga/zedboard/rtl_v1_baseline/npu_collector.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/npu_collector.sv` (raw) | SOURCE_CHANGED | RTL edited before import (INT8 post-process v1) and in `01ef2ca` (CIFAR-10). | Record as superseded evidence. A fresh verification run of the current RTL is required; do not rehash the old record. |
| 10 | `fpga/zedboard/rtl/npu_compute.sv` | `a0928de5a6dc9b5a4c9b133297cc6dbede2b3fb78331e27de3ba947cc82b264a` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 11 | `fpga/zedboard/rtl/npu_controller.sv` | `5cdd7741d7baa7fd56720f11fe3376832c028ad4257033a7224748eaf6012a8d` | `1b2bf1d096cdebee9c0c7c5a1caaad0c4c92b39b7d39982662f1646415f978f4` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_controller.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/npu_controller.sv` (CRLF variant) | SOURCE_CHANGED | As row 9. | As row 9. |
| 12 | `fpga/zedboard/rtl/npu_csr.sv` | `eb36b24989ee247439d6e5a9574d53e151fb39511c5fca32c0a5503d0a13c3c4` | `5652e4a6a6259ffa728af5958290b38fce1bf98fee88c79ede3cdaf04afe9a74` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_csr.sv`, `fpga/zedboard/rtl_v1_baseline/npu_csr.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/npu_csr.sv` (raw) | SOURCE_CHANGED | As row 9. | As row 9. |
| 13 | `fpga/zedboard/rtl/npu_isolation_guard.sv` | `aebde8ec12ab2292e7980c83b7f24eb7d1e661507a279993c7bcae3464261a72` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 14 | `fpga/zedboard/rtl/npu_pe.sv` | `a445e4c02d865c029f3bf53555767ee5b467d7d10dd17f8cae65a95f4fb9f972` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 15 | `fpga/zedboard/rtl/npu_platform_wrapper.sv` | `1374f5e17d926148a83dc1654075b4c253e6a4a4b5a79c14598673eb9a4c70fc` | `775aac1e15ab2145f873ba93e2db9a2d6d168c022a841fb5e494897f8cdf565d` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_platform_wrapper.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/npu_platform_wrapper.sv` (raw) | SOURCE_CHANGED | As row 9. | As row 9. |
| 16 | `fpga/zedboard/rtl/npu_scratchpad.sv` | `77317362a526a12950577dd7af9532ef22402ff0da935cd3fed9142318ea0de6` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 17 | `fpga/zedboard/rtl/npu_skew.sv` | `1fee6d47a301492ca45b3f57046b02dbb7f732bafdbdac8a32cbbb1871acab1f` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 18 | `fpga/zedboard/rtl/npu_sram_macro.sv` | `5c41e1269051ed4c0201991fd0c49541eafb9da8cf98763a96a08cffa6996568` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 19 | `fpga/zedboard/rtl/npu_top.sv` | `d8c505f003aed95cbceef069745ba3b44213dcc1bc537c22de48e90aabdb834f` | `75b6d62d61b9e525808c9c1afba4e76947d8eba1d848608fd9cfdbbc329d9ded` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/npu_top.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/npu_top.sv` (CRLF variant) | SOURCE_CHANGED | As row 9. | As row 9. |
| 20 | `fpga/zedboard/rtl/zedboard_axil_bridge.sv` | `4c769d8667c4c261b98d72fca2736a20b99e1a8ef9a4324c47e49cb989a34527` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 21 | `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | `855a529f03677b28a6296b454a590c39863e2a38d4dc0569f23e8b0d1453d8c6` | `be809a4b54f5143cbf41dfc5bb1837b3419aa49cd3e3e91dbb11088f57704704` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/rtl/zedboard_npu_subsys.sv`, `reports/cnn_int8_postprocess/rtl_before_v1/zedboard_npu_subsys.sv` (CRLF variant) | SOURCE_CHANGED | As row 9. | As row 9. |
| 22 | `fpga/zedboard/rtl/zedboard_npu_subsys_v.v` | `d1b0e22945d61f2a8c03c5d4002e52a9c512680886b83c809a7cbecb5b8d1e46` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 23 | `fpga/zedboard/sim/zedboard_subsys_tb.sv` | `a0f79bad591d808e88ac22a75b207caf953628d3341457a5a2e4bfeaa4448653` | `3c7af857262cafb66ea5fc4cfe3322f2ce973f47bb17b8a3113c944997d06154` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/sim/zedboard_subsys_tb.sv` (CRLF variant) | SOURCE_CHANGED | Testbench edited before import and in `01ef2ca`. | As row 9. |
| 24 | `fpga/zedboard/sw/boot_a9.S` | `97f1c8e4423b9a9d13a0f020793c43d937f8e5ee10b74709282e8ea9dfd7c98d` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 25 | `fpga/zedboard/sw/build/zedboard_npu_mnist.elf` | `9c09be50ae797ebba4489cead7d2d3f3e3b354a20bf837899f3f2445f0d34b25` | absent | Never tracked (`fpga/zedboard/.gitignore`: `build/`). No file in the tree has this hash; `fpga/zedboard/reports/soc_100mhz_v1_baseline/zedboard_npu_mnist.elf` is `22ed601538d1861879bbc9154192b641e6845f47d156d77c9f5df9f0780832db` (a different build). | ARTIFACT_MISSING | Untracked build output, not retained. | Do not substitute the v1 baseline ELF. Mark as not retained; a future verification must rebuild and hash its own ELF. |
| 26 | `fpga/zedboard/sw/build/zedboard_symbols.tcl` | `58326035da213d6f89f755e81f76a660500684171a7c5b9837779841b94460eb` | absent | Never tracked. `ec2641b` `fpga/zedboard/reports/soc_100mhz_v1_baseline/zedboard_symbols.tcl` (`39e0f7fb58824597921c775bc06df929811d291d1e1d85250a7a75f99eb71b57`) matches after LF→CRLF. | ARTIFACT_MISSING | Untracked build output; an EOL-only copy is archived under `reports/soc_100mhz_v1_baseline/`. | Reference the archived copy as content-equal evidence; do not recreate the build path. |
| 27 | `fpga/zedboard/sw/program_zedboard.tcl` | `117257eaa5bf546bd15ff485470c0d4662456cbe62daede8c3185878b4f7e63d` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |
| 28 | `fpga/zedboard/sw/zedboard_mnist_app.c` | `d92a266ea66917395f56b2cd423e7a04561d1192295b59bccd4f9000055009c7` | `3b4cf282fe738860987c4dbc3f1735a047b05f7d73d1f293f319660101ad241f` | No revision in any ref and no file in the tree matches (raw, LF or CRLF). Path unchanged since `7a3ad64`. | SOURCE_CHANGED | Edited between 2026-11-22 and the initial import; the verified content is not recoverable. | As row 9; note that the baseline content is lost. |
| 29 | `fpga/zedboard/sw/zedboard_npu_driver.c` | `b2bcb18b9918fbd1180cb6496ea27fbe0441d273b162bb7f96a0d34944591028` | `4dbdd36aabbc34af7fb7135e379efbfe35d05bff610e99f2c0ae249e3d47e7e9` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/sw/zedboard_npu_driver.c` (CRLF variant) | SOURCE_CHANGED | Driver edited before import and in `01ef2ca`. | As row 9. |
| 30 | `fpga/zedboard/sw/zedboard_npu_driver.h` | `4751d588d37a4e5ef6a48c932b4c7123c71048cdb59671ee749c7e90d365e435` | `3502244315528519d7a9dc547af5b69cf819dee5079b7e625be1f3b63f9a10d9` | No git revision of this path matches. Snapshot: `ec2641b` `ip_package/npu_zynq_v1.1/sw/zedboard_npu_driver.h` (CRLF variant) | SOURCE_CHANGED | As row 29. | As row 9. |
| 31 | `fpga/zedboard/sw/zynq_ddr.ld` | `5979dd9a7a472575df2f3f990d745c6768042855b339eb43e363c6d94d117ae7` | same | `7a3ad64`..`ec2641b` same path (raw) | MATCH_AS_IS | — | None. |

## 2. `ip_package/npu_zynq_v1.1/SHA256SUMS.txt` — 33 lines

Recomputed result: 23 `MATCH_AS_IS`, 10 `EOL_ONLY`, 0 `SOURCE_CHANGED`, 0 `ARTIFACT_MISSING`.
The 10 mismatching lines are exactly the 10 expected by the task; each was verified to match after
LF→CRLF, and the git blob of the same path matches the recorded hash (CRLF variant) at every revision
`7a3ad64`..`ec2641b`, so the package content itself never changed. The current files contain zero CR bytes.
Baseline for every row: `ip_package/npu_zynq_v1.1/<path>` (`README.md`: `d585673`..`ec2641b`, resealed after translation; all others `7a3ad64`..`ec2641b`).

| # | Path | Expected SHA256 | Actual SHA256 | Baseline | Category | Cause | Proposed action |
|---|---|---|---|---|---|---|---|
| 1 | `component.xml` | `778034a5f42223f128be2b4618e2a2c19a8c38846b06b85e096bbc28d5e3c3ac` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 2 | `constraints/zedboard_leds_example.xdc` | `9fa3b53a34b92daa0e650fdfb0f0ca78366076c349e8a84d93a4fd1ab664bba2` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 3 | `package_ip.py` | `c4bb8d7552a9877c53242b6ed302b5b90c028189dcee65be342a1d4b100ebfb3` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 4 | `README.md` | `ef72a987c2b794a00abcc6bec52635098ce24fc45f02736c80d4d5ba11fb25ba` | same | `d585673`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 5 | `rtl/npu_array.sv` | `b7e60bb1fe4077d2446b1c15a67cbe2c2bff331a4b9cf70008ff83a9962cb33b` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 6 | `rtl/npu_axi_dma.sv` | `9f9de0130781cc2ba4d8563fea8477cd0b7e7c3695f43df3d705bb2e9af86219` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 7 | `rtl/npu_axi_isolation.sv` | `dff42e39b962c257f4490c7dbb09896cc1c7d13f12c678d645163e922d27bd86` | `08813df1e6b8933fa37e924001d701cb15ac070009b3e2c2eb735245fb28f714` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | Manifest sealed on CRLF copy; `cdfc388` normalized to LF without reseal. | WP7 LF reseal. |
| 8 | `rtl/npu_collector.sv` | `e60d244ffa328b8a8afdcb82d811527f862f32ed917a120da0375bf17b0abae4` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None (but see section 3: differs from its source). |
| 9 | `rtl/npu_compute.sv` | `a0928de5a6dc9b5a4c9b133297cc6dbede2b3fb78331e27de3ba947cc82b264a` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 10 | `rtl/npu_controller.sv` | `5cdd7741d7baa7fd56720f11fe3376832c028ad4257033a7224748eaf6012a8d` | `42d6645e3590e2621b07ba19f7de30c5f56bf564f127badf680a06690a52f9d1` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 11 | `rtl/npu_csr.sv` | `eb36b24989ee247439d6e5a9574d53e151fb39511c5fca32c0a5503d0a13c3c4` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None (but see section 3). |
| 12 | `rtl/npu_isolation_guard.sv` | `aebde8ec12ab2292e7980c83b7f24eb7d1e661507a279993c7bcae3464261a72` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 13 | `rtl/npu_pe.sv` | `a445e4c02d865c029f3bf53555767ee5b467d7d10dd17f8cae65a95f4fb9f972` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 14 | `rtl/npu_platform_wrapper.sv` | `1374f5e17d926148a83dc1654075b4c253e6a4a4b5a79c14598673eb9a4c70fc` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None (but see section 3). |
| 15 | `rtl/npu_scratchpad.sv` | `77317362a526a12950577dd7af9532ef22402ff0da935cd3fed9142318ea0de6` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 16 | `rtl/npu_skew.sv` | `1fee6d47a301492ca45b3f57046b02dbb7f732bafdbdac8a32cbbb1871acab1f` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 17 | `rtl/npu_sram_macro.sv` | `5c41e1269051ed4c0201991fd0c49541eafb9da8cf98763a96a08cffa6996568` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 18 | `rtl/npu_top.sv` | `d8c505f003aed95cbceef069745ba3b44213dcc1bc537c22de48e90aabdb834f` | `84ca39213b923dc9670f440b2a7bcab610f5a030aa7d4eba18e1a4180a4943e0` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 19 | `rtl/zedboard_axil_bridge.sv` | `4c769d8667c4c261b98d72fca2736a20b99e1a8ef9a4324c47e49cb989a34527` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 20 | `rtl/zedboard_npu_subsys.sv` | `855a529f03677b28a6296b454a590c39863e2a38d4dc0569f23e8b0d1453d8c6` | `c0be1ba8435bb12c90f2cc112d797dcf7c974118b9a39593b144875837ff2156` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 21 | `rtl/zedboard_npu_subsys_v.v` | `d1b0e22945d61f2a8c03c5d4002e52a9c512680886b83c809a7cbecb5b8d1e46` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 22 | `scripts/package_ip.tcl` | `351a0323dfe6ad81c2506d56bd873dd46ebdfa1131517f0ff6ce045669e45c54` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 23 | `scripts/validate_ip.tcl` | `d4f15893bc83568b77bb789a8a24aee1a7ac4318c08a8968697bc61291a81f16` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 24 | `sim/npu_assertions.sv` | `7836bb16c85e395bfb527badfad851a58d92bc8fe8b7a17c827483ddf547c2e5` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 25 | `sim/zedboard_subsys_tb.sv` | `a0f79bad591d808e88ac22a75b207caf953628d3341457a5a2e4bfeaa4448653` | `1b22c037c93101c2aa7f81fddd13557442cb4090b3f544279d3fc2b4ca849af9` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 26 | `sw/zedboard_npu_driver.c` | `b2bcb18b9918fbd1180cb6496ea27fbe0441d273b162bb7f96a0d34944591028` | `43a80f9ab6c489f6743da499f06ce581931fc8f62212f5b6fef25072d387f2ed` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 27 | `sw/zedboard_npu_driver.h` | `4751d588d37a4e5ef6a48c932b4c7123c71048cdb59671ee749c7e90d365e435` | `309e66a5e7607868620a36ff262cec5f6a10a8f5425015c9b1c802f0437a226b` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 28 | `validation/drc.txt` | `09b882499750a4bc939734e979ba72d5932373f146b2fc2fe32dc360f23571d7` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 29 | `validation/route_status.txt` | `89e0b9785a90ef88cace895176a61ec5ae23428b24e32d922c1706665f7a82f9` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 30 | `validation/timing_summary.txt` | `1ae7e5ee09c5809d356e36462aa0f849021b24c3f103df0e6ce66f514faab9fd` | `088db26af70c6b461a30cf3c0c193612e4a6384f68d4f8aa78ae06cd7533b647` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 31 | `validation/utilization_summary.txt` | `4c956cd6a82c207d90ededa9641f8ea8d1584332b7249bd11f6afb2432715e12` | same | `7a3ad64`..`ec2641b` raw | MATCH_AS_IS | — | None. |
| 32 | `validation/validation.json` | `cfcba888ac4180cb4607ed143933fb538ded03841dd0b189c5163ee0468bf843` | `afcb7615d6ab8fdc6fb79a82c84410d49547c9fbff17609f77f0238b8c46f13c` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |
| 33 | `xgui/npu_zynq_v1_1.tcl` | `18af994a54797a5ae2db274b403df6434502ad7a576a56384bf28fbdf90fe9a5` | `24d009986a455d50fba84f465be93030bf4b387ba34f7e8d1a63f87bc8308057` | `7a3ad64`..`ec2641b` CRLF variant | EOL_ONLY | As row 7. | WP7 LF reseal. |

## 3. `package_ip.py --check` — source-vs-package comparison

`package_ip.py --check` exits 1 with 19 reports: 9 from the source-vs-package comparison (`COPIES`)
and 10 from the manifest (section 2). They cover 13 unique files.

### 3a. The 9 source-vs-package reports

Expected = package copy in `ip_package/npu_zynq_v1.1/` (the frozen v1.1 content);
actual = current source in `fpga/zedboard/`. All 9 differ in content, not in line endings
(no CR bytes in either file; LF-normalized contents differ). The other 13 `COPIES` entries are byte-equal.

| # | Package path | Source path | Expected (package) SHA256 | Actual (source) SHA256 | Baseline | Lines +/- (pkg→src) | Category | Cause | Proposed action |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `rtl/npu_collector.sv` | `fpga/zedboard/rtl/npu_collector.sv` | `e60d244ffa328b8a8afdcb82d811527f862f32ed917a120da0375bf17b0abae4` | `963a63a18b2146ae435c447bc95007352540a01fc0464474d3ae178c4c63fbba` | Package at `7a3ad64`..`ec2641b`; source differed already at `7a3ad64`, current content since `01ef2ca` | +44 / −7 | SOURCE_CHANGED | Source evolved (INT8 post-process v1, CIFAR-10) after v1.1 was packaged. | Do not copy into v1.1 (frozen RTL). Decide: treat v1.1 as a frozen release and make `--check` compare against the pinned v1.1 baseline, or cut a new IP version. Coordinator/user decision. |
| 2 | `rtl/npu_csr.sv` | `fpga/zedboard/rtl/npu_csr.sv` | `eb36b24989ee247439d6e5a9574d53e151fb39511c5fca32c0a5503d0a13c3c4` | `5652e4a6a6259ffa728af5958290b38fce1bf98fee88c79ede3cdaf04afe9a74` | As row 1 | +201 / −22 | SOURCE_CHANGED | As row 1. | As row 1. |
| 3 | `rtl/npu_controller.sv` | `fpga/zedboard/rtl/npu_controller.sv` | `42d6645e3590e2621b07ba19f7de30c5f56bf564f127badf680a06690a52f9d1` | `1b2bf1d096cdebee9c0c7c5a1caaad0c4c92b39b7d39982662f1646415f978f4` | As row 1 | +7 / −3 | SOURCE_CHANGED | As row 1. | As row 1. |
| 4 | `rtl/npu_top.sv` | `fpga/zedboard/rtl/npu_top.sv` | `84ca39213b923dc9670f440b2a7bcab610f5a030aa7d4eba18e1a4180a4943e0` | `75b6d62d61b9e525808c9c1afba4e76947d8eba1d848608fd9cfdbbc329d9ded` | As row 1 | +119 / −19 | SOURCE_CHANGED | As row 1. | As row 1. |
| 5 | `rtl/npu_platform_wrapper.sv` | `fpga/zedboard/rtl/npu_platform_wrapper.sv` | `1374f5e17d926148a83dc1654075b4c253e6a4a4b5a79c14598673eb9a4c70fc` | `775aac1e15ab2145f873ba93e2db9a2d6d168c022a841fb5e494897f8cdf565d` | As row 1 | +23 / −1 | SOURCE_CHANGED | As row 1. | As row 1. |
| 6 | `rtl/zedboard_npu_subsys.sv` | `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | `c0be1ba8435bb12c90f2cc112d797dcf7c974118b9a39593b144875837ff2156` | `be809a4b54f5143cbf41dfc5bb1837b3419aa49cd3e3e91dbb11088f57704704` | As row 1 | +172 / −39 | SOURCE_CHANGED | As row 1. | As row 1. |
| 7 | `sw/zedboard_npu_driver.h` | `fpga/zedboard/sw/zedboard_npu_driver.h` | `309e66a5e7607868620a36ff262cec5f6a10a8f5425015c9b1c802f0437a226b` | `3502244315528519d7a9dc547af5b69cf819dee5079b7e625be1f3b63f9a10d9` | As row 1 | +88 / −1 | SOURCE_CHANGED | As row 1. | As row 1. |
| 8 | `sw/zedboard_npu_driver.c` | `fpga/zedboard/sw/zedboard_npu_driver.c` | `43a80f9ab6c489f6743da499f06ce581931fc8f62212f5b6fef25072d387f2ed` | `4dbdd36aabbc34af7fb7135e379efbfe35d05bff610e99f2c0ae249e3d47e7e9` | As row 1 | +457 / −33 | SOURCE_CHANGED | As row 1. | As row 1. |
| 9 | `sim/zedboard_subsys_tb.sv` | `fpga/zedboard/sim/zedboard_subsys_tb.sv` | `1b22c037c93101c2aa7f81fddd13557442cb4090b3f544279d3fc2b4ca849af9` | `3c7af857262cafb66ea5fc4cfe3322f2ce973f47bb17b8a3113c944997d06154` | As row 1 | +1201 / −11 | SOURCE_CHANGED | As row 1. | As row 1. |

### 3b. The 13 unique files and the checks that report them

| # | File (package-relative) | Source-vs-package (3a) | Manifest line (section 2) |
|---|---|---|---|
| 1 | `rtl/npu_collector.sv` | SOURCE_CHANGED | MATCH_AS_IS |
| 2 | `rtl/npu_csr.sv` | SOURCE_CHANGED | MATCH_AS_IS |
| 3 | `rtl/npu_platform_wrapper.sv` | SOURCE_CHANGED | MATCH_AS_IS |
| 4 | `rtl/npu_controller.sv` | SOURCE_CHANGED | EOL_ONLY |
| 5 | `rtl/npu_top.sv` | SOURCE_CHANGED | EOL_ONLY |
| 6 | `rtl/zedboard_npu_subsys.sv` | SOURCE_CHANGED | EOL_ONLY |
| 7 | `sw/zedboard_npu_driver.h` | SOURCE_CHANGED | EOL_ONLY |
| 8 | `sw/zedboard_npu_driver.c` | SOURCE_CHANGED | EOL_ONLY |
| 9 | `sim/zedboard_subsys_tb.sv` | SOURCE_CHANGED | EOL_ONLY |
| 10 | `rtl/npu_axi_isolation.sv` | MATCH_AS_IS (byte-equal to source) | EOL_ONLY |
| 11 | `validation/timing_summary.txt` | not a copied source | EOL_ONLY |
| 12 | `validation/validation.json` | not a copied source | EOL_ONLY |
| 13 | `xgui/npu_zynq_v1_1.tcl` | not a copied source | EOL_ONLY |

A WP7 LF reseal clears the 10 manifest reports only. The 9 `SOURCE_CHANGED` reports remain until the
v1.1-vs-source policy decision in 3a is taken; they must not be cleared by copying sources into the package.

## Manifest lines eligible for LF reseal (WP7)

Only these 10 lines of `ip_package/npu_zynq_v1.1/SHA256SUMS.txt` are proven `EOL_ONLY` against the
baseline (git blob of the same path at `7a3ad64`..`ec2641b` hashes to the recorded value after LF→CRLF;
the current file hashes to the new value below). WP7 may update only these lines, to exactly these values:

| Manifest path | Old (CRLF) SHA256 | New (LF, current file) SHA256 |
|---|---|---|
| `rtl/npu_axi_isolation.sv` | `dff42e39b962c257f4490c7dbb09896cc1c7d13f12c678d645163e922d27bd86` | `08813df1e6b8933fa37e924001d701cb15ac070009b3e2c2eb735245fb28f714` |
| `rtl/npu_controller.sv` | `5cdd7741d7baa7fd56720f11fe3376832c028ad4257033a7224748eaf6012a8d` | `42d6645e3590e2621b07ba19f7de30c5f56bf564f127badf680a06690a52f9d1` |
| `rtl/npu_top.sv` | `d8c505f003aed95cbceef069745ba3b44213dcc1bc537c22de48e90aabdb834f` | `84ca39213b923dc9670f440b2a7bcab610f5a030aa7d4eba18e1a4180a4943e0` |
| `rtl/zedboard_npu_subsys.sv` | `855a529f03677b28a6296b454a590c39863e2a38d4dc0569f23e8b0d1453d8c6` | `c0be1ba8435bb12c90f2cc112d797dcf7c974118b9a39593b144875837ff2156` |
| `sim/zedboard_subsys_tb.sv` | `a0f79bad591d808e88ac22a75b207caf953628d3341457a5a2e4bfeaa4448653` | `1b22c037c93101c2aa7f81fddd13557442cb4090b3f544279d3fc2b4ca849af9` |
| `sw/zedboard_npu_driver.c` | `b2bcb18b9918fbd1180cb6496ea27fbe0441d273b162bb7f96a0d34944591028` | `43a80f9ab6c489f6743da499f06ce581931fc8f62212f5b6fef25072d387f2ed` |
| `sw/zedboard_npu_driver.h` | `4751d588d37a4e5ef6a48c932b4c7123c71048cdb59671ee749c7e90d365e435` | `309e66a5e7607868620a36ff262cec5f6a10a8f5425015c9b1c802f0437a226b` |
| `validation/timing_summary.txt` | `1ae7e5ee09c5809d356e36462aa0f849021b24c3f103df0e6ce66f514faab9fd` | `088db26af70c6b461a30cf3c0c193612e4a6384f68d4f8aa78ae06cd7533b647` |
| `validation/validation.json` | `cfcba888ac4180cb4607ed143933fb538ded03841dd0b189c5163ee0468bf843` | `afcb7615d6ab8fdc6fb79a82c84410d49547c9fbff17609f77f0238b8c46f13c` |
| `xgui/npu_zynq_v1_1.tcl` | `18af994a54797a5ae2db274b403df6434502ad7a576a56384bf28fbdf90fe9a5` | `24d009986a455d50fba84f465be93030bf4b387ba34f7e8d1a63f87bc8308057` |

No other manifest line may change in WP7. The 23 `MATCH_AS_IS` lines are already correct.
`verification.json` is not a WP7 target.

## WP6a pre-fix evidence

Common context for all runs: cwd `D:/orca/workspaces/NPU_SoC_P0_Starter_Kit/audit-wA` (repo root),
`git rev-parse HEAD` = `ec2641be9250f74aa82078078d340fbd0f3b8323`, `Python 3.12.10`,
`TEMP`/`TMP` = `C:/Users/vinh/AppData/Local/Temp/npu_audit_20261209/A/tmp`, `python -B`.
Log directory: `C:/Users/vinh/AppData/Local/Temp/npu_audit_20261209/A/logs/`.
`git status --porcelain -uall` was empty after every command.

| # | Command | UTC start | Exit | Log | Log SHA256 | Pass / fail / error / skipped | Expected? |
|---|---|---|---|---|---|---|---|
| 1 | `python -B p3/10_integration/run_b3.py` | 2026-12-09T15:16:53Z | 2 | `cmd1.log` | `8b8f3ce2e88ed35af987bfc6e22955b3e881276ceafe136167fbae3441cf651a` | n/a (`CHECK FAILED: 4da1d20c12e3284a5757608cc72ddfe12b1c003c is not an ancestor of HEAD`) | EXPECTED |
| 2 | `python -B -m unittest discover -s p3/10_integration -p "test_run_b3.py" -v` | 2026-12-09T15:16:53Z | 1 | `cmd2.log` | `1a2a6e3757fb4cfad4f6c618458d3817ab40d1507e64e918cff17aa1424c09ed` | 0 / 16 / 0 / 0 (16 run) | EXPECTED (all 16 fail with "… is not an ancestor of HEAD"; the pinned commits `4da1d20`, `94e31ee` exist only on side branches, not in `HEAD` history) |
| 3 | `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` | 2026-12-09T15:17:01Z | 1 | `cmd3.log` | `24e929d3db09fb1a39753cc798b7eaee57ca1c00e2a81f85febef7156a3baf57` | 19 reports over 13 unique files, 0 unlisted | EXPECTED |
| 4 | `python -B -m unittest discover -s p1/05_performance_has_review/tests -v` | 2026-12-09T15:17:02Z | 1 | `cmd4.log` | `cf81ba8ef3dc4b9e6df346e7c0d0fb339d6d3fc8de06c745ce5265bb23674d65` | 14 / 1 / 0 / 0 (15 run; failing: `test_tracked_reports_match_current_model` subtest `P1_05_BUDGET.csv`, CRLF vs LF) | EXPECTED |
| 5 | `python -B -m unittest discover -s asic/tests -p "test_evidence_hash_cache.py" -v` | 2026-12-09T15:17:02Z | 1 | `cmd5.log` | `17e1c78ed9d954a8a8cb6352d61236ed1ed33e867d929bc0a7f686cad9b6623e` | 4 / 1 / 0 / 0 (5 run; failing: `test_detects_edit_even_with_restored_mtime`) | EXPECTED that it fails; the claim "2 tests fail on Windows" is NOT reproduced: only 1 fails, stable over 3 runs (re-runs `cmd5b.log` `83c5189000c2fe369d92557c57ebd9e370ead4f04a94935f9b99d1785e50c92f`, `cmd5c.log` `f1beda9369ef98b03321a3d85cf955f397d9a6782a7bb1d1d55af0c3f6299b59`) |
| 6 | `python -B -I <scratch>/scripts/wp6a_cmd6_verify_inputs.py .` | 2026-12-09T15:17:23Z | 1 | `cmd6.log` | `71c595083793910eec62acd7e97c01054aa5928f96242f5cbf5b777c3519840f` | 16 / 31 inputs match (13 mismatch, 2 missing) | EXPECTED |
| 7 | `python -B -I <scratch>/scripts/wp6a_cmd7_p105_csv.py . <scratch>/tmp/p105_out` | 2026-12-09T15:27:50Z | 1 | `cmd7.log` | `6d80f31190e5018255832e9e8634e4cce3acab8e3003adc3b0ddb572347a4710` | Not byte-identical (generated 1822 bytes / 8 CRLF, tracked 1814 bytes / 0 CRLF); identical after CRLF→LF | EXPECTED |

Notes:
- #5 cause: the test edits a file without changing its size and restores its mtime; on Windows the
  cache key apparently does not observe the change. This is one failure, not two.
- #7 cause: `write_report` opens the CSV with `newline=""` and `csv.DictWriter` uses its default
  `\r\n` line terminator, so the generator emits CRLF on every platform; the tracked file is LF.
  Generated SHA256 `990d0f07a11d8259b1c3356defd43c28c666a75fb632f8e1695bb0627da7ad23`,
  generated-after-LF SHA256 = tracked SHA256 `164d4ca3f16c315ef97feda9a374c068a65133509db703cb29782eb96e43f517`.

Helper scripts (scratch, not tracked):

| Script | SHA256 | Purpose |
|---|---|---|
| `scripts/run_cmd.sh` | `61db984ff5493700f69055039d478b0f21491183f9f534e798dc7a7d13e7d2b0` | Runs one command, records UTC, exit code, log SHA256. |
| `scripts/wp6a_cmd6_verify_inputs.py` | `0b64ef4af104be5a87ecf35daefc3208a37ac6674a305fcb87395762bdc49b9d` | Command #6. |
| `scripts/wp6a_cmd7_p105_csv.py` | `1111ad083d9396a4f26eaf1dc523f8337e995431b4fedd92b9a18fd1b8049879` | Command #7. |
| `scripts/wp0_baseline_search.py` | `44f8da4ae7cb7d23f1eb109bf96949e843b516da740c3c7240bec98be18a2041` | Baseline search over `HEAD` history. |
| `scripts/wp0_baseline_search_all.py` | `0a73976e334a056ba73745c0ffe1c4c350b3fb6625446e401e1ce62b9935464c` | Baseline search over all refs. |
| `scripts/wp0_tree_search.py` | `050b3d9c5d58ae034015814ded0394370555db3e97150c886cc3864c5babcb79` | Working-tree search for recorded hashes. |
| `scripts/wp0_ip_manifest.py` | `a553f5c808aa50be392f87bc5e090ece456e8a8d7e675aaf879442e3d77b4261` | IP v1.1 manifest and `COPIES` classification. |
| `scripts/wp0_tables.py` | `d44b85979128f196351fee3bf6133485c6c0b9f84e092854fb732e4985d008ab` | Full-hash table dump. |

Classification logs (scratch): `wp0_vj_baseline.log` `5936ac51302abcd181dcacdabc9161a395dbf20d9afe2d20e88a8388f6abbc9c`,
`wp0_vj_baseline_all.log` `c57f1e3e147e6b0453705e02c92b7432d7a58f53f74bf4a5fd4ea877dd3c2e66`,
`wp0_tree_search.log` `e4d7ad99fd66ed6010ce083078e84980883672b43cf1094fe1ba108348f6e2eb`,
`wp0_ip_manifest.log` `b4b1629e5b6579e49bfc7b6c8c81201abfcd8ba697d6e153118975b9ca5e21e3`,
`wp0_tables.log` `bc47175e3f84af373c48ded0d20265668c9eb784bdeb84a64f252de6e41523ab`.
