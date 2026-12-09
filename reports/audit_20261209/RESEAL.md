# IP v1.1 manifest reseal (WP7), 2026-12-09

## Scope

This reseal updates 11 lines of `ip_package/npu_zynq_v1.1/SHA256SUMS.txt` so the manifest
describes the bytes the repository currently distributes. It is **not** a re-run of the
package validation: no RTL, SW, TB, xgui or validation file of the package changed, and
the validation evidence keeps its original meaning.

- 10 lines: files proven `EOL_ONLY` against the baseline in
  [WP0_CLASSIFICATION.md](WP0_CLASSIFICATION.md). The recorded hash was taken on CRLF bytes;
  the repository distributes LF (`.gitattributes`: `* text=auto eol=lf`). Each old hash was
  re-verified before the update: SHA256 of the current file converted to CRLF equals the
  old manifest hash.
- 1 line: `package_ip.py`, changed by WP4 (integrity and source-drift checks split).

No file was removed from the manifest and no check was relaxed. The other 22 lines are
unchanged.

| File | Old SHA256 (CRLF bytes) | New SHA256 (LF bytes) | Reason |
|---|---|---|---|
| `package_ip.py` | `c4bb8d7552a9877c53242b6ed302b5b90c028189dcee65be342a1d4b100ebfb3` | `a6985a641c31d51c0656f0128fb9797837234c768e2c3177b5b209b7d803d5bb` | WP4 checker change |
| `rtl/npu_axi_isolation.sv` | `dff42e39b962c257f4490c7dbb09896cc1c7d13f12c678d645163e922d27bd86` | `08813df1e6b8933fa37e924001d701cb15ac070009b3e2c2eb735245fb28f714` | EOL only |
| `rtl/npu_controller.sv` | `5cdd7741d7baa7fd56720f11fe3376832c028ad4257033a7224748eaf6012a8d` | `42d6645e3590e2621b07ba19f7de30c5f56bf564f127badf680a06690a52f9d1` | EOL only |
| `rtl/npu_top.sv` | `d8c505f003aed95cbceef069745ba3b44213dcc1bc537c22de48e90aabdb834f` | `84ca39213b923dc9670f440b2a7bcab610f5a030aa7d4eba18e1a4180a4943e0` | EOL only |
| `rtl/zedboard_npu_subsys.sv` | `855a529f03677b28a6296b454a590c39863e2a38d4dc0569f23e8b0d1453d8c6` | `c0be1ba8435bb12c90f2cc112d797dcf7c974118b9a39593b144875837ff2156` | EOL only |
| `sim/zedboard_subsys_tb.sv` | `a0f79bad591d808e88ac22a75b207caf953628d3341457a5a2e4bfeaa4448653` | `1b22c037c93101c2aa7f81fddd13557442cb4090b3f544279d3fc2b4ca849af9` | EOL only |
| `sw/zedboard_npu_driver.c` | `b2bcb18b9918fbd1180cb6496ea27fbe0441d273b162bb7f96a0d34944591028` | `43a80f9ab6c489f6743da499f06ce581931fc8f62212f5b6fef25072d387f2ed` | EOL only |
| `sw/zedboard_npu_driver.h` | `4751d588d37a4e5ef6a48c932b4c7123c71048cdb59671ee749c7e90d365e435` | `309e66a5e7607868620a36ff262cec5f6a10a8f5425015c9b1c802f0437a226b` | EOL only |
| `validation/timing_summary.txt` | `1ae7e5ee09c5809d356e36462aa0f849021b24c3f103df0e6ce66f514faab9fd` | `088db26af70c6b461a30cf3c0c193612e4a6384f68d4f8aa78ae06cd7533b647` | EOL only |
| `validation/validation.json` | `cfcba888ac4180cb4607ed143933fb538ded03841dd0b189c5163ee0468bf843` | `afcb7615d6ab8fdc6fb79a82c84410d49547c9fbff17609f77f0238b8c46f13c` | EOL only |
| `xgui/npu_zynq_v1_1.tcl` | `18af994a54797a5ae2db274b403df6434502ad7a576a56384bf28fbdf90fe9a5` | `24d009986a455d50fba84f465be93030bf4b387ba34f7e8d1a63f87bc8308057` | EOL only |

## Result

`python -B ip_package/npu_zynq_v1.1/package_ip.py --check` after the reseal:

- `[INTEGRITY] PASS: 33/33 manifest raw-byte SHA256 hashes OK, 0 missing, 0 unlisted`, exit 0.
- `[SOURCE DRIFT] INFO: 9/22` package files differ from the development source. This is
  expected for the frozen v1.1 baseline (WP0: genuine `SOURCE_CHANGED`); a package built
  from the current source would be a new IP version, handled as a separate effort.

## Not changed

- `fpga/zedboard/reports/verification.json` is recorded as stale (16/31 inputs match);
  its hashes are historical and were not changed.
- Historical reports and logs were not modified.

## Caution

Running `package_ip.py` without a flag copies the current development sources over the
package and rewrites the manifest. That would replace the frozen v1.1 baseline. Use only
`--check` or `--check-drift` on v1.1.
