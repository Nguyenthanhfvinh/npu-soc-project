# NPU SoC Independent Audit Report (Corrected — 2026-12-09)

**Base revision:** `ec2641be9250f74aa82078078d340fbd0f3b8323` (`origin/main` when the audit started)  
**Integrated post-fix revision (WP6b):** `02a24a9fcf1a7f0d2afe057627c1fa74bf2d5c43`  
**Document status:** WP0 classification, WP6 verification and the [WP7 manifest reseal](RESEAL.md) are complete. The fresh-clone check passed after fetching the three published evidence tags. [PR #11](https://github.com/Nguyenthanhfvinh/npu-soc-project/pull/11) merged into `main` at `ae014ca`.  
**Reading note:** Section 4 describes each defect as found at the base revision; line numbers refer to `ec2641b`. Each subsection ends with its remediation status.  
**Evidence logs:** paths written `<scratch>/...` are relative to the audit scratch area `%TEMP%/npu_audit_20261209` (`C:/Users/vinh/AppData/Local/Temp/npu_audit_20261209`), which is not durable. A copy of all logs and helper scripts, with the hashes listed here, is kept outside the repository at `D:/npu_archive/audit_20261209/`.
**Scope & immutability:** Read-only evidence audit against the repository checkout. Historical ledgers (`reports/project_completion_20261030/**`, `PROJECT_STATUS_REPORT.md`, `PROJECT_STATUS_AUDIT.json`, closed verification JSONs, and past logs) were not modified. No board access, JTAG, or XSDB load was performed.

---

## 1. Executive Completion Assessment

The following scope-accurate wording supersedes informal "complete" claims:

| Workstream | Scope-Accurate Status | Primary Evidence |
|---|---|---|
| **GEMM / MNIST (ZedBoard)** | **Prototype demonstrated within the recorded hardware campaign scope** (20 November 2026, 100 MHz PL, 10,000-image MNIST MLP/CNN and 185-case board self-test). Avoid describing the platform as "complete": open items include DDR write-commit fence evidence (`ADR-003`), CDC/RDC/reset sign-off, and long-term robustness testing. | `PROJECT_STATUS_REPORT.md` (lines 25–58), `fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json`, `fpga/zedboard/reports/board_run/selftest_20261120_162450/summary.json` |
| **CIFAR-10 (VGU + WG + PK)** | **Simulation/host qualification, timing-closed route, and approved 26-load A2 plan; board measurements and nine cross-block integration scenarios are `NOT_RUN`.** Final 100 MHz route passed (`WNS +0.170 ns`, `WHS +0.024 ns`, `DRC 0`, 22,999 Slice LUTs, 16,640 FFs, 4 RAMB36E1, 14 DSP48E1). Gate 5 (signed off 6 December 2026) **approves the plan only and authorizes no JTAG load**; each load requires separate authorization. | `p3/10_integration/VIVADO_FINAL.md` (lines 89–133), `p3/10_integration/E_SUMMARY.md` (lines 21–52), `p3/06_upgrade_profile/A2.md` (lines 3, 255–267) |
| **Vivado IP `npu_zynq:1.1`** | **Frozen baseline; keep baseline scope and fix provenance/checker drift against that baseline.** Manifest has 23 `MATCH_AS_IS` + 10 `EOL_ONLY` lines; the 9 source-vs-package differences are genuine `SOURCE_CHANGED` of the development tree (informational only). Do not overwrite `npu_zynq_v1.1`; a new IP version is a separate effort. | `ip_package/npu_zynq_v1.1/package_ip.py` (lines 1–74), `ip_package/npu_zynq_v1.1/validation/validation.json`, `ip_package/npu_zynq_v1.1/SHA256SUMS.txt`, `reports/audit_20261209/WP0_CLASSIFICATION.md` (`4107a08`) |
| **ASIC (Nangate45)** | **Academic RTL-to-GDS flow evidence; no tapeout sign-off; ASIC is out of project scope.** Typical corner meets post-route timing (`setup +5.412 ns`, `hold +0.0015 ns`, FreePDK45 DRC 0), while slow setup (`-5.910 ns`) and fast hold (`-0.0384 ns`) remain open and foundry PDK, SRAM macros, LVS, DFT/ATPG, IR/EM, and workload power are absent. | `asic/reports/STATUS.md` (lines 5–66), `PROJECT_STATUS_REPORT.md` (line 54) |

---

## 2. Verification JSON Inventory and Hash Integrity

An earlier audit count of 13 verification JSONs omitted one record; there are **14** verification/regression JSON records covering P0–P4, Cheshire, and SoC boot:

1. `p0/reference/reports/verification.json`
2. `p1/02_pe_array_dataflow/reports/verification.json`
3. `p1/03_scratchpad_dma/reports/verification.json`
4. `p1/04_control_csr_integration/reports/verification.json`
5. `p2/04_controller_fsm_reset/reports/verification.json`
6. `p2/05_soc_integration_verification/reports/regression.json`
7. `p3/01_golden_model_vectors/reports/verification.json`
8. `p3/02_quantized_mlp_cnn/reports/verification.json`
9. `p3/03_systemc_tlm_vp/reports/verification.json`
10. `p3/04_trained_workloads/reports/verification.json`
11. `p4/reports/verification.json`
12. `p4/platform_integration/reports/verification.json`
13. `platform/cheshire_v0/reports/verification.json`
14. `reports/soc_boot_20261018/verification.json`

**What was verified directly in this checkout:**
- All 14 JSON files were parsed and every recorded log/result/build-artifact path-hash pair pointing to a file in the repository was recomputed with SHA-256:
  - **113** `<key>` / `<key>_sha256` path-hash pairs of present logs and results matched with **0 mismatches**.
  - An additional **6** `result` / `sha256` pairs in `p2/04_controller_fsm_reset/reports/verification.json` and **2** `compile_commands` / `compile_sha256` pairs in `p3/03_systemc_tlm_vp/reports/verification.json` (121 present log/result/build-artifact pairs in total) were also checked and matched with **0 mismatches**.
- **2** external path-hash references could not be checked on Windows because they point to Linux host libraries recorded during the WSL run:
  - `/usr/lib/x86_64-linux-gnu/libsystemc-3.0.2.so` (`systemc_library` / `systemc_library_sha256`) in `p3/03_systemc_tlm_vp/reports/verification.json` (`builds[0]` release and `builds[1]` debug_ubsan).

### 2.1 ZedBoard `fpga/zedboard/reports/verification.json` — Recorded as `STALE` (User Decision)

- **Decision:** `fpga/zedboard/reports/verification.json` (produced 2026-11-22 under WSL2) is recorded as **`STALE`**. Its recorded hashes are **not** modified because it is a closed historical verification ledger (AG-09). A new ZedBoard verification run is a separate future effort.
- **WP0 input classification** (`reports/audit_20261209/WP0_CLASSIFICATION.md`, commit `4107a0865fc8802324ddccab6b38f58945c5420f`, 31 recorded inputs):
  - **16 `MATCH_AS_IS`**: byte-identical to the recorded hashes.
  - **3 `EOL_ONLY`**: content-identical after LF→CRLF conversion (`fpga/zedboard/reports/ooc_100mhz/implementation.json`, `fpga/zedboard/reports/soc_100mhz/implementation.json` and `fpga/zedboard/rtl/npu_axi_isolation.sv`).
  - **10 `SOURCE_CHANGED`**: genuine source evolution after 2026-11-22 (including `fpga/zedboard/sw/zedboard_mnist_app.c`, which no longer matches the 2026-11-22 baseline and whose originally verified content is not recoverable in git history or the working tree).
  - **2 `ARTIFACT_MISSING`**: untracked build outputs not retained under `fpga/zedboard/sw/build/` (`fpga/zedboard/sw/build/zedboard_npu_mnist.elf` and `fpga/zedboard/sw/build/zedboard_symbols.tcl`).

---

## 3. MNIST Board Latency Recomputation and Export Precision

Source records for the 10,000-image ZedBoard hardware run (20 November 2026, 100 MHz PL, `turbo` path):
- Per-image CSV: `fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv` (10,000 data rows; latency columns `mlp_cpu_us`, `mlp_npu_us`, `cnn_cpu_us`, `cnn_npu_us` exported at **1 decimal place**, e.g. `1504.8`, `389.1`).
- Run summary: `fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json` (means stored as full IEEE-754 double-precision floats computed prior to CSV 1-decimal formatting).

| Metric (µs) | Computed from `results.csv` (1-decimal export) | Taken from `summary.json` (full float, 6-decimal display) | Delta (µs) | Reported 2-Decimal Figure |
|---|---:|---:|---:|---:|
| **MLP CPU** | `1519.862790` | `1519.861680` (`1519.8616803198618`) | `+0.001110` | `1,519.86` |
| **MLP NPU** | `390.752970` | `390.752693` (`390.7526931907527`) | `+0.000277` | `390.75` |
| **CNN CPU** | `904.030290` | `904.029888` (`904.02988800403`) | `+0.000402` | `904.03` |
| **CNN NPU** | `654.254830` | `654.254313` (`654.2543133542544`) | `+0.000517` | `654.25` |

**Correction:** The earlier phrasing "full CSV recomputation matches exactly" is dropped because `results.csv` rounds per-image latencies to 0.1 µs before export, introducing a 0.0003–0.0011 µs difference in the 10,000-row arithmetic mean relative to `summary.json`. All conclusions, 2-decimal figures, speedups (`3.89×` MLP, `1.38×` CNN), accuracies (`97.45%` / 9,745 MLP; `97.59%` / 9,759 CNN), and CPU/NPU bit-exact parity (`10,000/10,000` for both models) in `PROJECT_STATUS_REPORT.md` (lines 31–36) remain unchanged.

---

## 4. Technical Defects Identified

### 4.1 P1-05 CSV Line-Ending Defect (`lineterminator`)
- **Location:** `p1/05_performance_has_review/performance_reference.py` (lines 128–131, specifically line 129).
- **Defect:** `csv.DictWriter(f, fieldnames=list(entries[0]))` omits `lineterminator="\n"`, so Python's `csv` module writes `\r\n` (CRLF) line endings. The repository `.gitattributes` (line 1: `* text=auto eol=lf`) enforces LF line endings, and the sibling JSON writer on line 132 writes explicit LF (`"\n"`).
- **Test inventory:** The P1-05 test suite under `p1/05_performance_has_review/tests/` contains **15 tests total**: **11** in `p1/05_performance_has_review/tests/test_performance.py` and **4** in `p1/05_performance_has_review/tests/test_cross_stage.py`.
- **Status:** fixed in WP3b (`5818644`): `lineterminator="\n"`; WP6b `#4` 15/0/0/0 and `#7` byte-identical CSV.

### 4.2 Windows `st_ctime` / `st_ctime_ns` Hash-Cache Correctness Defect
- **Location:** `asic/summarize.py` (`command_hash_cache`, lines 50–76; `signature()` at lines 59–61).
- **Defect:** `command_hash_cache` caches SHA-256 digests under the key `(path, st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns)` under the assumption (stated in the docstring, lines 54–55) that `st_ctime_ns` is POSIX metadata change time. On Windows with Python 3.12, `st_ctime` / `st_ctime_ns` is **file creation time**, which does not change when file content is overwritten in place. If a file is modified to the same byte size and its `mtime` is restored, `command_hash_cache` can silently reuse a stale digest. This is a **correctness defect of the hash checker**, not merely a test incompatibility.
- **Pre-fix failure count correction:** Before the fix, **only 1 test fails** in `asic/tests/test_evidence_hash_cache.py` — `test_detects_edit_even_with_restored_mtime` (4 pass, 1 fail, 0 error, 0 skipped out of 5 tests) — **not 2** as earlier claimed. This 1-failure result was stably reproduced across 3 consecutive runs in WP6a (`reports/audit_20261209/WP0_CLASSIFICATION.md`, commit `4107a0865fc8802324ddccab6b38f58945c5420f`, logs `cmd5.log`, `cmd5b.log`, `cmd5c.log`) and independently confirmed during WP2 remediation.
- **Non-defect contrast:** `reports/project_completion_20261030/check_auxiliary.py` (`identity()` at lines 27–29; verification loop at lines 59–62) also reads `st_ctime_ns`, but it **rehashes every bound file unconditionally** via `sha(path)` (line 61) and only uses `identity()` snapshots to detect concurrent file changes during verification. It does **not** suffer from the stale-cache defect.
- **Status:** fixed in WP2 (`fed2b02`): Windows always rehashes, other platforms keep the cache; WP6b `#5` 5/0/0/0. The non-Windows cache path was not run natively.

### 4.3 IP `npu_zynq:1.1` Manifest and Checker Drift
- **Location:** `ip_package/npu_zynq_v1.1/package_ip.py` (`check()` at lines 63–73) and `ip_package/npu_zynq_v1.1/SHA256SUMS.txt`.
- **Observation & WP0 classification** (`reports/audit_20261209/WP0_CLASSIFICATION.md`, commit `4107a0865fc8802324ddccab6b38f58945c5420f`): Running `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` exits with code **1** and reports **19 failures across 13 unique files**:
  - **Manifest (`SHA256SUMS.txt`, 33 lines total):** **23 `MATCH_AS_IS` + 10 `EOL_ONLY`** (0 `SOURCE_CHANGED`, 0 `ARTIFACT_MISSING`). The 10 mismatching lines (`rtl/npu_axi_isolation.sv`, `rtl/npu_controller.sv`, `rtl/npu_top.sv`, `rtl/zedboard_npu_subsys.sv`, `sim/zedboard_subsys_tb.sv`, `sw/zedboard_npu_driver.c`, `sw/zedboard_npu_driver.h`, `validation/timing_summary.txt`, `validation/validation.json`, `xgui/npu_zynq_v1_1.tcl`) were sealed on CRLF copies and normalized to LF in commit `cdfc388` without resealing; all 10 match byte-for-byte after LF→CRLF conversion.
  - **Source-vs-package comparison (`COPIES` vs `fpga/zedboard/`, 9 reports):** `rtl/npu_collector.sv`, `rtl/npu_csr.sv`, `rtl/npu_controller.sv`, `rtl/npu_top.sv`, `rtl/npu_platform_wrapper.sv`, `rtl/zedboard_npu_subsys.sv`, `sw/zedboard_npu_driver.h`, `sw/zedboard_npu_driver.c`, `sim/zedboard_subsys_tb.sv`. All 9 are genuine **`SOURCE_CHANGED`** of the development source (which evolved for INT8 post-process v1 and CIFAR-10 after v1.1 was packaged) and are **informational only**.
- **Policy & remediation direction:** `npu_zynq:1.1` remains the **frozen baseline**; do not copy development sources into `npu_zynq_v1.1` or overwrite it. Fix manifest/checker drift against the frozen v1.1 baseline; cutting a new IP version is a separate future effort.
- **Status:** fixed in WP4 (`f8e0178`, checker split into raw-byte integrity and informational drift) and WP7 (`1999466`, 11 manifest lines resealed, see [RESEAL.md](RESEAL.md)); `package_ip.py --check` INTEGRITY PASS 33/33.

### 4.4 Git History / Pinned-Commit Ancestry and `run_b3.py`
- **Location:** `p3/10_integration/run_b3.py` (lines 30–32, `check_pins()` at lines 77–82).
- **Observation:**
  - `HEAD` (`ec2641be9250f74aa82078078d340fbd0f3b8323`, `ec2641b`) equals `origin/main`.
  - The three commits pinned in `run_b3.py` — `PIN` (`4da1d20c12e3284a5757608cc72ddfe12b1c003c`), `B3_PIN` (`94e31ee88eba671ce90f81879515f04d375ecdb0`), and `DV_PIN` (`53e91deadffd44bef7869e45433a40fc8613c575`) — exist as local commit objects in this repository, but **none is an ancestor of `HEAD`** and **none is contained in any remote branch**.
  - Because `check_pins()` requires `git merge-base --is-ancestor <rev> HEAD`, running `python -B p3/10_integration/run_b3.py` fails immediately with **exit code 2** (`CHECK FAILED: 4da1d20c12e3284a5757608cc72ddfe12b1c003c is not an ancestor of HEAD`).
- **Status:** fixed in WP1 (`8aa0d60`): the pins are verified through the annotated tags `evidence/b3-rtl-pin`, `evidence/integrated-rtl-pin` and `evidence/b3-dv-pin`, published on `origin`; see `p3/10_integration/EVIDENCE_REFS.md`. Clones that do not fetch these tags (single-branch, `--no-tags`, shallow) must fetch them explicitly.

---

## 5. A2 Provenance Digests and ELF Reproducibility

In `p3/06_upgrade_profile/A2.md` (lines 68–74) and `p3/05_cifar10_vgu/raw_baseline/build.py` (lines 47–53, 186, 209–212), the three pinned SHA-256 digests have distinct meanings (all three were recomputed against the current checkout and match):

| Digest (SHA-256) | Exact Identity | Verified Source |
|---|---|---|
| `21c16cd83ee79ebf5f2b6392cafe370a0b2fb7da331b7ab45f1accd56d214a8c` | Benchmark firmware **source-set** digest (`baseline.c` + `FIRMWARE_SOURCES`, line-endings normalized to LF) | `p3/05_cifar10_vgu/raw_baseline/build.py` (lines 29–31, 47–53, 186) |
| `5881c4cdb0edf60ef87cc9232dec8431bcfbc18a16c4ea5261b1009fc85564ec` | Self-test firmware **source-set** digest (`vgu_selftest.c` + `FIRMWARE_SOURCES`, line-endings normalized to LF) | `p3/05_cifar10_vgu/raw_baseline/build.py` (lines 29–31, 47–53, 186) |
| `ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2` | Quantized model checkpoint file hash (`p3/05_cifar10_vgu/artifacts/int8.npz`) | `p3/05_cifar10_vgu/raw_baseline/build.py` (lines 16, 34–36, 210) |

**Scope limit:** These digests establish source and model provenance only; they do **not** prove byte-for-byte ELF reproducibility. Proving built-binary identity requires recording `executable_sha256` (`build.py` line 209), the compiler version string (`compiler`, line 211), and the exact compiler/linker flags (`command`, line 212) emitted in `build.json`. As documented in `p3/10_integration/REGRESSION.md` (lines 50–71), the full ARM ELF SHA-256 changes across builds because `arm-none-eabi-gcc` embeds a random temporary object filename (`ccXXXXXX.o`) in `.strtab` when assembling `boot_a9.S`, while the loadable binary (`objcopy -O binary`) remains byte-identical.

---

## 6. Reading Append-Only Reports (Historical FAIL Entries)

> **Reading note:** For append-only engineering reports in this repository, **always read the latest conclusion**. Historical `FAIL` or `DEFERRED` sections followed by a newer `PASS` section represent chronological execution history, not contradictions. Never delete or edit historical `FAIL` entries.

Examples in this repository:
- `p3/10_integration/VIVADO_FINAL.md`: Records four failed block-design attempts and a deferral decision (lines 3–87), followed by `## Final route, 2026-12-04: PASS` (lines 89–133) with passing timing, zero DRC, endpoint queries, and BIT/XSA/`ps7_init.tcl` digests.
- `p3/10_integration/E_SUMMARY.md`: Retains the earlier deferral summary (lines 37–44), followed by `## Remaining path to the board` (lines 45–52) recording completion of the final route, 26-load / O5 lead decisions, and Gate 5 plan sign-off.

---

## 7. Live Verification

All live test results must report explicit **Pass / Fail / Error / Skipped** counts (never shorthand such as `"52/52, skip 21"`), together with exact command, UTC timestamp, exit code, log path, and log SHA-256.

### 7.1 Pre-Fix Baseline Checks (WP6a)

Recorded in `reports/audit_20261209/WP0_CLASSIFICATION.md` (commit `4107a0865fc8802324ddccab6b38f58945c5420f`) at `HEAD` = `ec2641be9250f74aa82078078d340fbd0f3b8323` on Windows 11, Python 3.12.10 (`python -B`, `TEMP`/`TMP` = `<scratch>/A/tmp`, logs in `<scratch>/A/logs/`, clean `git status --porcelain -uall` after every command):

| # | Command | Timestamp (UTC) | Exit | Pass / Fail / Error / Skipped (or Outcome) | Log Path | Log SHA-256 |
|---|---|---|---:|---|---|---|
| 1 | `python -B p3/10_integration/run_b3.py` | `2026-12-09T15:16:53Z` | `2` | Not a unittest suite (`CHECK FAILED: 4da1d20c12e3284a5757608cc72ddfe12b1c003c is not an ancestor of HEAD`) | `<scratch>/A/logs/cmd1.log` | `8b8f3ce2e88ed35af987bfc6e22955b3e881276ceafe136167fbae3441cf651a` |
| 2 | `python -B -m unittest discover -s p3/10_integration -p "test_run_b3.py" -v` | `2026-12-09T15:16:53Z` | `1` | `0 pass / 16 fail / 0 error / 0 skipped` (16 run; all fail on pinned commit ancestry) | `<scratch>/A/logs/cmd2.log` | `1a2a6e3757fb4cfad4f6c618458d3817ab40d1507e64e918cff17aa1424c09ed` |
| 3 | `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` | `2026-12-09T15:17:01Z` | `1` | Not a unittest suite (19 reports over 13 unique files, 0 unlisted) | `<scratch>/A/logs/cmd3.log` | `24e929d3db09fb1a39753cc798b7eaee57ca1c00e2a81f85febef7156a3baf57` |
| 4 | `python -B -m unittest discover -s p1/05_performance_has_review/tests -v` | `2026-12-09T15:17:02Z` | `1` | `14 pass / 1 fail / 0 error / 0 skipped` (15 run; failing: `test_tracked_reports_match_current_model` subtest `P1_05_BUDGET.csv`, CRLF vs LF) | `<scratch>/A/logs/cmd4.log` | `cf81ba8ef3dc4b9e6df346e7c0d0fb339d6d3fc8de06c745ce5265bb23674d65` |
| 5 | `python -B -m unittest discover -s asic/tests -p "test_evidence_hash_cache.py" -v` | `2026-12-09T15:17:02Z` | `1` | `4 pass / 1 fail / 0 error / 0 skipped` (5 run; failing: `test_detects_edit_even_with_restored_mtime`; stable over 3 runs: re-runs `cmd5b.log` `83c5189000c2fe369d92557c57ebd9e370ead4f04a94935f9b99d1785e50c92f` and `cmd5c.log` `f1beda9369ef98b03321a3d85cf955f397d9a6782a7bb1d1d55af0c3f6299b59`) | `<scratch>/A/logs/cmd5.log` | `17e1c78ed9d954a8a8cb6352d61236ed1ed33e867d929bc0a7f686cad9b6623e` |
| 6 | `python -B -I <scratch>/A/scripts/wp6a_cmd6_verify_inputs.py .` | `2026-12-09T15:17:23Z` | `1` | Not a unittest suite (`fpga/zedboard/reports/verification.json`: 16 / 31 inputs match, 13 mismatch, 2 missing) | `<scratch>/A/logs/cmd6.log` | `71c595083793910eec62acd7e97c01054aa5928f96242f5cbf5b777c3519840f` |
| 7 | `python -B -I <scratch>/A/scripts/wp6a_cmd7_p105_csv.py . <scratch>/A/tmp/p105_out` | `2026-12-09T15:27:50Z` | `1` | Not a unittest suite (generated CSV 1,822 B / 8 CRLF vs tracked 1,814 B / 0 CRLF; byte-identical after CRLF→LF, SHA-256 `164d4ca3...`) | `<scratch>/A/logs/cmd7.log` | `6d80f31190e5018255832e9e8634e4cce3acab8e3003adc3b0ddb572347a4710` |

### 7.2 Post-Fix Verification Checks (WP6b)

Executed at integrated revision `02a24a9fcf1a7f0d2afe057627c1fa74bf2d5c43` on Windows 11, Python 3.12.10 (`python -B`, UTC `2026-12-09 15:37`, logs under `<scratch>/A/wp6b/logs/`). Helper scripts `#6` (`0b64ef4af104be5a87ecf35daefc3208a37ac6674a305fcb87395762bdc49b9d`) and `#7` (`1111ad083d9396a4f26eaf1dc523f8337e995431b4fedd92b9a18fd1b8049879`) are identical to WP6a. **Unexpected outcomes: 0.**

| # | Command | Timestamp (UTC) | Exit | Pass / Fail / Error / Skipped (or Outcome) | Verdict | Log Path | Log SHA-256 |
|---|---|---|---:|---|---|---|---|
| 1 | `python -B p3/10_integration/run_b3.py` | `2026-12-09T15:37:13Z` | `0` | Not a unittest suite (`DRY RUN PASS: inputs checked, nothing simulated`; preflight only, **not** a regression PASS) | `FIXED` | `<scratch>/A/wp6b/logs/cmd1.log` | `5ad547591122a33446b7267cbd774dc0682583006f2a3568b8d15d8c97699531` |
| 2 | `python -B -m unittest discover -s p3/10_integration -p "test_run_b3.py" -v` | `2026-12-09T15:37:29Z` | `0` | `20 pass / 0 fail / 0 error / 0 skipped` (20 run) | `FIXED` | `<scratch>/A/wp6b/logs/cmd2.log` | `cc26320bbc024e0584cd6c6967329cbc43e79eed6649c1ad71415517465b9048` |
| 3 | `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` | `2026-12-09T15:37:30Z` | `1` | Not a unittest suite (`INTEGRITY` mismatched=11: 10 `EOL_ONLY` + `package_ip.py`, missing=0, unlisted=0; `SOURCE DRIFT` 9/22) | `APPROVED_REMAINING_MISMATCH` (resolved by WP7 reseal) | `<scratch>/A/wp6b/logs/cmd3.log` | `be3f4036adeaa18273ad2b798dd07a5444298f861236a3466492645cc5a2cd52` |
| 3b | `python -B ip_package/npu_zynq_v1.1/package_ip.py --check-drift` | `2026-12-09T15:37:30Z` | `2` | Not a unittest suite (`SOURCE DRIFT` 9/22 informational against development tree) | `APPROVED_REMAINING_MISMATCH` (informational; v1.1 stays frozen baseline) | `<scratch>/A/wp6b/logs/cmd3b.log` | `9469dba7a2fdf2c146db947d0c0bdc74b9e83084b28fbaa42c7acb0670b40384` |
| 4 | `python -B -m unittest discover -s p1/05_performance_has_review/tests -v` | `2026-12-09T15:37:31Z` | `0` | `15 pass / 0 fail / 0 error / 0 skipped` (15 run) | `FIXED` | `<scratch>/A/wp6b/logs/cmd4.log` | `0cd9c8b078fa58071b01ff424621c956093a90a84fb260b1ea4731431d7870bd` |
| 5 | `python -B -m unittest discover -s asic/tests -p "test_evidence_hash_cache.py" -v` | `2026-12-09T15:37:31Z` | `0` | `5 pass / 0 fail / 0 error / 0 skipped` (5 run) | `FIXED` | `<scratch>/A/wp6b/logs/cmd5.log` | `753132e6fc576ebe0f7e4ecdae52902efe0e0b3bb7501ea837b504ada2fcb9a3` |
| 6 | `python -B -I <scratch>/A/scripts/wp6a_cmd6_verify_inputs.py .` | `2026-12-09T15:37:32Z` | `1` | Not a unittest suite (`fpga/zedboard/reports/verification.json`: 16 / 31 inputs match; log byte-identical to WP6a) | `APPROVED_REMAINING_MISMATCH` (record `STALE` by user decision) | `<scratch>/A/wp6b/logs/cmd6.log` | `71c595083793910eec62acd7e97c01054aa5928f96242f5cbf5b777c3519840f` |
| 7 | `python -B -I <scratch>/A/scripts/wp6a_cmd7_p105_csv.py . <scratch>/A/wp6b/tmp/p105_out` | `2026-12-09T15:37:32Z` | `0` | Not a unittest suite (regenerated `P1_05_BUDGET.csv` byte-identical to tracked file without EOL conversion, SHA-256 `164d4ca3f16c315ef97feda9a374c068a65133509db703cb29782eb96e43f517`) | `FIXED` | `<scratch>/A/wp6b/logs/cmd7.log` | `f62fd64d57644fb526cc8343e11d2d4b2f7281a13a69ffbd13a55ced2355ede2` |

**WP6b notes:**
- Command `#1` (`run_b3.py`): preflight check only, **not** a simulation/regression PASS. Informational observation: 8/9 oracle manifest digests match; `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` differs only by the added sheet `PK_C1_PROPOSAL` (earlier sheets remain byte-identical), and the script concludes `DRY RUN PASS`.
- Commands `#3` and `#3b`: the 11 manifest mismatches (10 `EOL_ONLY` + `package_ip.py`) are cleared by the WP7 reseal; the 9/22 source-drift reports reflect genuine evolution of `fpga/zedboard/` while `npu_zynq:1.1` remains the frozen baseline.

### 7.3 Read-Only Diagnostic Checks Executed During WP5 Draft

The following read-only checks were executed directly at `ec2641b` on Windows (Python 3.12, `python -B`, logs stored under `<scratch>/D/` outside git, where `<scratch>` is `%TEMP%/npu_audit_20261209`):

| Check | Command | Exit | Outcome Summary | Log Path | Log SHA-256 |
|---|---|---:|---|---|---|
| IP v1.1 integrity check | `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` | `1` | Expected pre-fix failure: 19 reports over 13 unique files (9 source-copy diffs vs `fpga/zedboard/`, 10 EOL-only manifest diffs) | `<scratch>/D/package_ip_check.log` | `8c452341719fc9578221357052a0b678f245d65b8a14649595ee4aafcfdb1f47` |
| B3 pin dry-run check | `python -B p3/10_integration/run_b3.py` | `2` | Expected pre-fix failure: `4da1d20c... is not an ancestor of HEAD` | `<scratch>/D/run_b3.log` | `4063d0dc91559097104641365dd2972e05d221e328b1c7b73b1b211c6d7f560b` |
| 14 verification JSON hash audit | `python -B <scratch>/D/verify_14_jsons.py` | `0` | 14 JSONs checked; 0 mismatches on all present log/result pairs; 2 `/usr/lib/...` SystemC library refs unchecked on Windows | `<scratch>/D/verify_14_jsons.log` | `e62361e3796334e6b5215b0198ddac63c46a1b396ffb892a934bb18cd419bee8` |
| CSV/summary, P1-05, A2, IP, Git audit | `python -B <scratch>/D/verify_facts.py` | `0` | Verified MNIST CSV vs `summary.json` means, 15 P1-05 tests (11+4), 3 A2 digests, 19/13 IP v1.1 drift (10 EOL-only), and git ancestry | `<scratch>/D/verify_facts.log` | `b65f60019cc1dd45add0e011b87e93d91b52fc6f1c9df31d6bf3610df17d9453` |

---

## 8. Remediation Summary (WP0–WP7)

| Work Package | Scope | Status | Notes / Evidence |
|---|---|---|---|
| **WP0** | Audit remediation baseline, hash/source drift classification (`WP0_CLASSIFICATION.md`) | `Done` (`4107a08`) | `fpga/zedboard/reports/verification.json` recorded `STALE` (16 `MATCH_AS_IS`, 3 `EOL_ONLY`, 10 `SOURCE_CHANGED`, 2 `ARTIFACT_MISSING`); IP v1.1 manifest 23 `MATCH_AS_IS` + 10 `EOL_ONLY` and 9 `SOURCE_CHANGED` source-vs-package diffs |
| **WP1** | `run_b3.py` validation of pinned commits and evidence tags | `Done` (`8aa0d60`) | Three annotated tags published to `origin`: `evidence/b3-rtl-pin`, `evidence/integrated-rtl-pin` and `evidence/b3-dv-pin`. The reported fresh-clone check fetched all three tags from GitHub, B3 dry-run exited `0`, and 20/20 B3 unit tests passed. B3 simulation was `NOT_RUN` during this check. |
| **WP2** | Windows `st_ctime` / `command_hash_cache` fix (`asic/summarize.py`) | `Done` (`fed2b02`) | WP6b `#5` 5 pass / 0 fail / 0 error / 0 skipped on Windows; native non-Windows cache branch `NOT_RUN` |
| **WP3a / WP3b** | CSV writer inventory (WP3a) and P1-05 `csv.DictWriter` LF fix (`performance_reference.py`, WP3b) | `Done` (`5818644`) | WP6b `#4` 15/0/0/0, `#7` byte-identical CSV (`164d4ca3...`); WP3a inventory found 2 active writers (`p3/05_cifar10_vgu/raw_baseline/run.py:172`, `p3/06_upgrade_profile/test_pk_cells.py:80`) that still emit CRLF with no LF output contract (left unchanged) |
| **WP4** | IP `npu_zynq:1.1` checker update (`--check` vs `--check-drift`, keeping v1.1 frozen baseline) | `Done` (`f8e0178`) | WP6b `#3` reports 11 manifest mismatches (10 `EOL_ONLY` + `package_ip.py`) + 9/22 source drift; `#3b` `--check-drift` exits 2 (9/22 informational) |
| **WP5** | Corrected evidence-linked audit report (`reports/audit_20261209/AUDIT.md`) | `Done` | This document |
| **WP6a / WP6b** | Pre-fix baseline and post-fix live verification runs with logged hashes | `Done` | WP6a recorded at `4107a08` (Section 7.1); WP6b recorded at integrated revision `02a24a9` (Section 7.2, 0 unexpected) |
| **WP7** | IP v1.1 manifest reseal and final checks | `Done` (`1999466`) | 11 manifest entries resealed (10 `EOL_ONLY` and `package_ip.py`). `package_ip.py --check` exited `0` with 33/33 hashes matching. Source drift was 9/22 and informational. The three evidence tags were published and PR #11 merged into `main` at `ae014ca`. |
