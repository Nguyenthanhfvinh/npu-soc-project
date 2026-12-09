# NPU SoC Independent Audit Report (Corrected Draft — 2026-12-09)

**Base revision:** `ec2641be9250f74aa82078078d340fbd0f3b8323` (`origin/main`)  
**Document status:** Draft (WP5). Pre-fix and post-fix live test figures and final remediation statuses are marked `TBD(WP6b)` and will be populated after WP6b completes.  
**Scope & immutability:** Read-only evidence audit against the repository checkout. Historical ledgers (`reports/project_completion_20261030/**`, `PROJECT_STATUS_REPORT.md`, `PROJECT_STATUS_AUDIT.json`, closed verification JSONs, and past logs) were not modified. No board access, JTAG, or XSDB load was performed.

---

## 1. Executive Completion Assessment

The following scope-accurate wording supersedes informal "complete" claims:

| Workstream | Scope-Accurate Status | Primary Evidence |
|---|---|---|
| **GEMM / MNIST (ZedBoard)** | **Prototype demonstrated within the recorded hardware campaign scope** (20 November 2026, 100 MHz PL, 10,000-image MNIST MLP/CNN and 185-case board self-test). Avoid describing the platform as "complete": open items include DDR write-commit fence evidence (`ADR-003`), CDC/RDC/reset sign-off, and long-term robustness testing. | `PROJECT_STATUS_REPORT.md` (lines 25–58), `fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json`, `fpga/zedboard/reports/board_run/selftest_20261120_162450/summary.json` |
| **CIFAR-10 (VGU + WG + PK)** | **Simulation/host qualification, timing-closed route, and approved 26-load A2 plan; board measurements and nine cross-block integration scenarios are `NOT_RUN`.** Final 100 MHz route passed (`WNS +0.170 ns`, `WHS +0.024 ns`, `DRC 0`, 22,999 Slice LUTs, 16,640 FFs, 4 RAMB36E1, 14 DSP48E1). Gate 5 (signed off 6 December 2026) **approves the plan only and authorizes no JTAG load**; each load requires separate authorization. | `p3/10_integration/VIVADO_FINAL.md` (lines 89–133), `p3/10_integration/E_SUMMARY.md` (lines 21–52), `p3/06_upgrade_profile/A2.md` (lines 3, 255–267) |
| **Vivado IP `npu_zynq:1.1`** | **Keep baseline scope; fix provenance/checker drift against that baseline.** Not containing CIFAR-10 is an intentional baseline scope (pre-CIFAR-10 RTL v2). Do not overwrite `npu_zynq_v1.1` with CIFAR-10 RTL; a new IP version should only be created if CIFAR-10 is handed off as a separate effort. | `ip_package/npu_zynq_v1.1/package_ip.py` (lines 1–74), `ip_package/npu_zynq_v1.1/validation/validation.json`, `ip_package/npu_zynq_v1.1/SHA256SUMS.txt` |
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

### 4.2 Windows `st_ctime` / `st_ctime_ns` Hash-Cache Correctness Defect
- **Location:** `asic/summarize.py` (`command_hash_cache`, lines 50–76; `signature()` at lines 59–61).
- **Defect:** `command_hash_cache` caches SHA-256 digests under the key `(path, st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns)` under the assumption (stated in the docstring, lines 54–55) that `st_ctime_ns` is POSIX metadata change time. On Windows with Python 3.12, `st_ctime` / `st_ctime_ns` is **file creation time**, which does not change when file content is overwritten in place. If a file is modified to the same byte size and its `mtime` is restored, `command_hash_cache` can silently reuse a stale digest. This is a **correctness defect of the hash checker**, not merely a test incompatibility.
- **Non-defect contrast:** `reports/project_completion_20261030/check_auxiliary.py` (`identity()` at lines 27–29; verification loop at lines 59–62) also reads `st_ctime_ns`, but it **rehashes every bound file unconditionally** via `sha(path)` (line 61) and only uses `identity()` snapshots to detect concurrent file changes during verification. It does **not** suffer from the stale-cache defect.

### 4.3 IP `npu_zynq:1.1` Manifest and Checker Drift
- **Location:** `ip_package/npu_zynq_v1.1/package_ip.py` (`check()` at lines 63–73) and `ip_package/npu_zynq_v1.1/SHA256SUMS.txt`.
- **Observation:** Running `python -B ip_package/npu_zynq_v1.1/package_ip.py --check` exits with code **1** and reports **19 failures across 13 unique files**:
  - **9 source-copy diffs** (`COPIES` comparison against `fpga/zedboard/`, line 64): `rtl/npu_collector.sv`, `rtl/npu_csr.sv`, `rtl/npu_controller.sv`, `rtl/npu_top.sv`, `rtl/npu_platform_wrapper.sv`, `rtl/zedboard_npu_subsys.sv`, `sw/zedboard_npu_driver.h`, `sw/zedboard_npu_driver.c`, `sim/zedboard_subsys_tb.sv`. These differ because `fpga/zedboard/` evolved for CIFAR-10 (VGU/WG/PK), whereas `npu_zynq:1.1` intentionally preserves the pre-CIFAR-10 RTL v2 baseline.
  - **10 manifest mismatches** (`SHA256SUMS.txt` comparison, line 69): `rtl/npu_axi_isolation.sv`, `rtl/npu_controller.sv`, `rtl/npu_top.sv`, `rtl/zedboard_npu_subsys.sv`, `sim/zedboard_subsys_tb.sv`, `sw/zedboard_npu_driver.c`, `sw/zedboard_npu_driver.h`, `validation/timing_summary.txt`, `validation/validation.json`, `xgui/npu_zynq_v1_1.tcl`. **All 10 manifest mismatches are EOL-only (CRLF in the recorded hashes vs LF in the current checkout; 0 content diffs).**
- **Remediation direction:** Preserve the `npu_zynq:1.1` baseline content; do not overwrite it with CIFAR-10 RTL. Fix provenance/checker drift against the v1.1 baseline.

### 4.4 Git History / Pinned-Commit Ancestry and `run_b3.py`
- **Location:** `p3/10_integration/run_b3.py` (lines 30–32, `check_pins()` at lines 77–82).
- **Observation:**
  - `HEAD` (`ec2641be9250f74aa82078078d340fbd0f3b8323`, `ec2641b`) equals `origin/main`.
  - The three commits pinned in `run_b3.py` — `PIN` (`4da1d20c12e3284a5757608cc72ddfe12b1c003c`), `B3_PIN` (`94e31ee88eba671ce90f81879515f04d375ecdb0`), and `DV_PIN` (`53e91deadffd44bef7869e45433a40fc8613c575`) — exist as local commit objects in this repository, but **none is an ancestor of `HEAD`** and **none is contained in any remote branch**.
  - Because `check_pins()` requires `git merge-base --is-ancestor <rev> HEAD`, running `python -B p3/10_integration/run_b3.py` fails immediately with **exit code 2** (`CHECK FAILED: 4da1d20c12e3284a5757608cc72ddfe12b1c003c is not an ancestor of HEAD`).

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

| Check / Suite | Command | Timestamp (UTC) | Exit | Pass / Fail / Error / Skipped | Log Path | Log SHA-256 |
|---|---|---|---:|---|---|---|
| WP6a baseline suite | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` |

### 7.2 Post-Fix Verification Checks (WP6b)

| Check / Suite | Command | Timestamp (UTC) | Exit | Pass / Fail / Error / Skipped | Log Path | Log SHA-256 |
|---|---|---|---:|---|---|---|
| WP6b post-fix suite | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` | `TBD(WP6b)` |

### 7.3 Read-Only Diagnostic Checks Executed During WP5 Draft

The following read-only checks were executed directly at `ec2641b` on Windows (Python 3.12, `python -B`, logs stored under `<scratch>/D/` outside git, where `<scratch>` is `%TEMP%/../npu_audit_20261209`):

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
| **WP0** | Audit remediation baseline, rules, and worktree setup | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP1** | P1-05 `csv.DictWriter` LF line-ending fix (`performance_reference.py`) | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP2** | Windows `st_ctime` / `command_hash_cache` fix (`asic/summarize.py`) | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP3** | IP `npu_zynq:1.1` provenance / checker drift fix (keeping v1.1 baseline scope) | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP4** | `run_b3.py` / pinned-commit ancestry handling | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP5** | Corrected evidence-linked audit report (`reports/audit_20261209/AUDIT.md`) | `TBD(WP6b)` | Draft committed; awaiting WP6b figures |
| **WP6a / WP6b** | Pre-fix baseline and post-fix live verification runs with logged hashes | `TBD(WP6b)` | `TBD(WP6b)` |
| **WP7** | Integration, final audit document update, and closure review | `TBD(WP6b)` | `TBD(WP6b)` |
