# Phase E regression, step 2 (light items)

Revision of every run: `ca7e1bb0a2452c80d6e2a248874148568bb57713`, clean worktree at the start of each host item. RTL equals `4da1d20`, firmware sources equal `b60ff17`. Only the items below ran; everything else is NOT_RUN. No Verilator, Vivado, board or JTAG command was executed.

`<out>` is a git-ignored directory on drive D (TEMP and TMP were set there too). `<ref>` is an existing export of the frozen CIFAR reference; the runners check its SHA-256 values against `p3/05_cifar10_vgu/reports/goldens.json`. The last column is the SHA-256 of the complete stdout and stderr log, kept out of git. Tools: Python 3.12, GCC 16.1.0, ARM GCC 13.3.0, QuestaSim 10.7c.

## Executed

| Item | Command | Exit | Time | Result | Log SHA-256 |
|---|---|---:|---:|---|---|
| verify_trained | `python -B p3/04_trained_workloads/verify_trained.py --check` | 0 | 0s | PASS: 100 examples/model, three backends, normal and -O, 0 skips | `d5bde57f844db580a51f47129558b958b14390e5c904e2b95e60ba303c0fb040` |
| host_fw | `python -B p3/09_pool_pack/sysqual/run_host_fw.py <ref> <out>/host_fw` | 0 | 77s | PASS: 4 builds (2 host, 2 ARM), self-test 82/0 on host, DMA policy, refusal and fallback 17/17, 9 cells × (100 diagnostic + 1,000) images, 771/1,000 each | `b2e1962957e76e6b6057853a822698c4b247c59c5da711adeaba933909d63dcb` |
| test_pk_cells | `python -B p3/06_upgrade_profile/test_pk_cells.py -v` | 0 | 17s | PASS: 24/24, 0 skipped, with PK_PAIR_RUNS set to the host_fw output (4 real pairs) | `8fd4fe14b939f507648a33aba0c88df37624461a96f69623c681ef66e608b388` |
| run_b3_dry | `python -B p3/10_integration/run_b3.py` | 0 | 1s | PASS: dry run only, nothing simulated | `e8ae8e4eb7fc9252fd457695f37f9ce2cefa270c596f545e9df0e9d81bf569a7` |
| test_run_b3 | `python -B p3/10_integration/test_run_b3.py -v` | 0 | 14s | PASS: 16/16, no simulator | `0ca47636d2519c37a9ca4d8663a1fe22e441b858c3bb98fb88658f08ace34e53` |
| test_reference | `python -B p3/05_cifar10_vgu/test_reference.py -v` | 0 | 1s | PASS: 4/4 | `fa28b6b9b27ced7d04ae8a62e687fb18ce05a48fd3284115f92f23eb5afe4af7` |
| b3_test_run_dv | `python -B p3/08_window_gen/dv/tests/test_run_dv.py -v` | 0 | 12s | PASS: 1/1, 8 scenarios, simulator mocked | `c2879974498450fb93cb4c9fef6a1cd1e7ebbf58c238c2429f9c815dc3728dcb` |
| b1_golden | `python -B p3/08_window_gen/check_golden.py` | 2 | 0s | Wrong invocation (missing arguments); no check ran | `2451198b1b74ef4ea793e2180cc64425a04c6df9ee6444546bf50fc46adcf30b` |
| c1_golden | `python -B p3/09_pool_pack/check_golden.py` | 2 | 1s | Wrong invocation (missing arguments); no check ran | `e2413a95a668def237139659351e5de70f31d5cda038d3247baedbb70f9ed195` |
| b1_golden_r2 | `python -B p3/08_window_gen/check_golden.py <ref> <out>/b1_golden` | 0 | 82s | PASS: conv1..conv4, MNIST, generic | `c4cdf5f49deab8064c5a5d0bbfba31b18b087a515b31aeab1eaf1e2b228d9de5` |
| c1_golden_r2 | `python -B p3/09_pool_pack/check_golden.py <ref> <out>/c1_golden` | 0 | 35s | PASS: pool1/pool2 diagnostic and board, generic, negative controls | `28683741e26863925fa0aca52151fe6ae2ac02f816f7f6465680dec71bb09d16` |
| b_host_fw | `python -B p3/08_window_gen/sysqual/run_host_fw.py <ref> <out>/b_host_fw --skip-arm-build` | 0 | 65s | PASS: 8 cells × (100 + 1,000) images, 771/1,000 each (ARM build skipped, covered by host_fw) | `27c0c570a84c8b71d3d03ac5fde5f699cbef0958fd4f7d291ec3ac722a2009e3` |
| mnist_wg_build | `gcc -O2 -Wall -Wextra -Werror -DZEDBOARD_HOST_EMULATION -Ifpga/zedboard/sw fpga/zedboard/sw/zedboard_npu_driver.c p3/08_window_gen/sysqual/mnist_wg_host_test.c -o <out>/mnist_host/wg.exe` | 0 | 1s | PASS: empty log | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| mnist_wg_host | `<out>/mnist_host/wg.exe` | 0 | 0s | PASS: 8 modes × 100 images, CNN 97/100, 0 mismatches | `f9e169da5c9dd991306960263f58c49b62fc992cea87c8b1d7b77dace621a92e` |
| mnist_app_build | `gcc -O2 -DZEDBOARD_HOST_EMULATION -Ifpga/zedboard/sw fpga/zedboard/sw/zedboard_npu_driver.c fpga/zedboard/sw/zedboard_mnist_app.c -o <out>/mnist_host/app.exe` | 0 | 1s | PASS: empty log | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| mnist_app_host | `<out>/mnist_host/app.exe` | 0 | 0s | PASS: MLP 99/100, CNN 97/100, 0 mismatches | `aca1efa28775812bcd25faafd28bf1a7c4b4b04bf55466af41bb05f4b160909a` |
| q_subsys | `ZB_SIM_OUT=<out>/qs_subsys vsim -c -l <out>/q_subsys_session.log -do "do questa.do; quit -f" (in fpga/zedboard/sim/questa)` | 0 | 84s | PASS: 66 accepted / 9 rejected Gate 3b jobs, SVA_TOTAL 191, SVA_FAILS 0, 0 X/Z over 702,058 cycles, 0 errors; covers 43/48 hit (the 5 unhit include the 3 pool/pack covers, pk_en = 0) | `8f4161107ec0943ce0f2e4789b48053ce9bcea103bda7117629adb1026d4841c` |

Notes:

* `b1_golden` and `c1_golden` (exit 2) were started without their two required arguments and stopped at argument parsing. The `_r2` rows are the real runs.
* Digests: `host_fw_sysqual.json` `7732c3e14e40be1daf1aabe67e9c77bbce8df569f2bd948fb32fbea9a41bda73`; Questa transcript `9a8ad680ced51677f2868b6e0b867499b194e20b0c13c47457d69f7256f164fd`. The board logits and argmax digests equal those in C_SYSQUAL.
* Source digests match the pins (`21c16cd8…`, `5881c4cd…`), but the rebuilt ELFs differ from the ELF hashes in C_SYSQUAL: `cifar10.elf` is `c544161224dd37e0d9d28699690ea584634c658ce19cc6fd2497fffbe3ea42a0` (was `ac7466fb…`), `vgutest.elf` is `e76334e866691602c21badf9dbc2250183fdfa697d4cc880e5c73be2187c80cf` (was `e3c40ded…`). Step 3 below explains the cause. A2 records the hash of the ELF it loads.
* The Questa item started with 3.68 GB free and never went below 3.39 GB.
* Host timings are host emulation and have no gate meaning. No result here covers the interactions of PLAN Section 3.

## NOT_RUN

The D2 GEMM trace (nominal and stalled) and the Questa directed VGU layer checks were held back in steps 2 and 3 (free RAM below 3.5 GB) and ran in step 4 below.

| Item | Reason |
|---|---|
| B3 on `4da1d20` through `run_b3.py`: matrix, directed, burst, formal | Not to be run yet; only the dry run. Elaboration of the frozen adapter against `4da1d20` is unproven |
| CIFAR chains (PK+WG+VGU, raw+WG), D2 layer/chain cosim | Not to be run yet |
| Runner negative controls, perf estimate, chained MNIST RTL, Verilator full regression | Verilator not allowed in this step |
| C3 independent verification | Not merged; pending Gate 4 of C |
| Vivado route, endpoint query, BIT/XSA digests | Not allowed in this step |
| Board, JTAG, A2 measurement | Not authorized |

# Step 3: ARM ELF hash difference

Revision `f5a8435`, clean worktree. Only `build.py` and the ARM binutils of the same toolchain ran; no simulator. Sources, flags and the hashes recorded in C_SYSQUAL are unchanged.

Method: two fresh builds of each app with `python -B p3/05_cifar10_vgu/raw_baseline/build.py board <out>/rN_<app> --app <app>`, compared with the step 2 ELFs (`host_fw`) by section headers and section bytes (`readelf -S`, `readelf -s`), by `objdump -d` and by `objcopy -O binary`.

**Cause.** The ARM ELF hash changes on every build, even for the same tree, path and compiler. `boot_a9.S` is passed to `gcc` without `-g`, so the driver assembles it to a temporary object with a random name (`ccXXXXXX.o`) and the linker keeps that name as a `FILE` symbol in `.strtab`. Every pair of builds differs in exactly those 6 bytes (for example `ccmzXga7.o` in step 2 against `ccPkP1yb.o` and `ccYzGOD8.o` now). None of the other suspects causes it:

* Toolchain: the same Vitis 2025.1 compiler; the driver is `arm-none-eabi-gcc` and reports itself as `arm-xilinx-eabi-gcc (GCC) 13.3.0`, the banner C_SYSQUAL recorded.
* Flags: the same command line, from `build.py`.
* Paths: source paths are absolute, but nothing path-dependent reaches the ELF (no `-g`, no `.comment` or debug sections; the C `FILE` symbols are base names).
* Build-id: disabled (`-Wl,--build-id=none`).
* Timestamps: the ELF has none.

**Code sections.** The only differences between all rebuilt ELFs are in `.strtab`. File length, `.vectors`, `.text`, `.ARM.exidx`, `.ARM.attributes`, `.symtab`, `.shstrtab`, the section headers of `.bss`, `.mmu_tbl` and `.stack`, and the disassembly are all identical. The loadable images (`objcopy -O binary`) match across step 2 and both fresh builds:

| ELF | Loadable image SHA-256 (bytes) | Full ELF SHA-256 of the step 3 builds |
|---|---|---|
| `cifar10.elf` | `e16d3361c30777e1b681da90e1ed6287096f241745e027c2573657dc8b256e57` (53,840) | `81db406d…`, `a1a97833…` |
| `vgutest.elf` | `2ffc1a802e918ce5a8a4092d8d08bda4e2a920d7afbc61b712a351c3f364a89f` (19,992) | `0a40b120…`, `5dee74b4…` |

The C_SYSQUAL ELFs (`ac7466fb…`, `e3c40ded…`) were not kept, only their hashes. So their sections cannot be compared directly. Same sources, compiler and flags, and the behaviour above, make the same random name the most likely explanation, but this is not proven for those two files. The full ELF SHA-256 is not a reproducible identity for these builds. The loadable image hash or the source digest is.

# Step 4: remaining Questa items

Revision `4bfe51b`, clean worktree. Same `<out>`, `<ref>` and TEMP rules as step 2; log SHA-256 as before. Each job started only with at least 3.5 GB free (three readings 5 s apart) and a guard stopped its own process tree below 1.5 GB. A C3 simulator job from another worker ran in parallel in WSL. No Verilator, Vivado, board or JTAG command was executed.

| Item | Command | Exit | Time | Free RAM start / min | Result | Log SHA-256 |
|---|---|---:|---:|---|---|---|
| q_trace_nom | `python -B p3/07_gemm_trace/run_trace.py <ref> <out>/trace_nom` | 0 | 26s | 7.02 / 4.47 GB | PASS: 27 jobs, complete C spans and counter checks, Questa 0 errors. `trace.csv` is byte-identical to `p3/07_gemm_trace/hp0_nominal.csv` (`2d76c927…`) | `b91d02fbaec88a7d59e6783f035867f90bd7bb176dae1f38290d44378cc58885` |
| q_trace_stall | `python -B p3/07_gemm_trace/run_trace.py <ref> <out>/trace_stall --stall` | 0 | 26s | 4.50 / 4.11 GB | PASS: 27 jobs, complete C spans and counter checks, Questa 0 errors. `trace.csv` (`780be149…`) differs from `hp0_stalled.csv` (`e590c3ef…`), see below | `fb23cd6162e4b829943ac07a4d1b1d7330c2c43025b9d6f729a5b0dac3f084c5` |
| q_vgu_layers | `python -B p3/05_cifar10_vgu/qual/layer_cosim.py <ref> <out>/vgu_layers --images 0-99 --raw-images 0-9 --sim questa --dma-options on` | 1 | 253s | 4.40 / 1.42 GB | STOPPED by the guard (free RAM under 1.5 GB, WSL holding 2.35 GB). 186 of 540 jobs had finished, 0 errors so far; no result | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| q_vgu_layers_r2 | same command, `<out>/vgu_layers_r2` | 0 | 585s | 3.79 / 1.78 GB | PASS: 540 jobs, VGU layers 400/400, fc10 logits 100/100, argmax 100/100, Questa 0 errors | `cb2146d23735f1bff38d83b27a92e531bc6b01cc5a380f0e310e9e0e8ea0699f` |

Notes:

* `q_vgu_layers` was stopped by its own guard, which ended only its own process tree. Its log is empty because the runner writes its summary at the end. `q_vgu_layers_r2` is the real run. It uses the Questa scope of the D2 record (`q100-on`: 100 VGU images, 10 raw images, options on).
* `q_vgu_layers_r2` against the frozen records: all 540 output spans equal those in `p3/05_cifar10_vgu/reports/qual_evidence/layer_cosim_questa_100img.json`. Its cycle counts differ from that file because it predates the DMA options. Span size, total cycles and `dma_wr` cycles of all 540 jobs equal the D2 options-on counters in `p3/05_cifar10_vgu/reports/d2_evidence/verilator-on.txt`. The `layer_cosim.json` SHA-256 (`5a22a36e…`) differs from the D2 `q100-on` record because it carries times and paths. That original JSON is not in the repository.
* Stalled trace: the 27 jobs, their order, all byte and burst counts, MACs, histograms and span hashes equal `hp0_stalled.csv`. Only timing columns differ by small amounts: `cycles` in all 27 jobs (for example conv1 raw base 135,563 against 135,561), plus `a_wait`, `b_wait`, `repeat_wait`, `r_wait`, `r_wait_exposed`, `store_next`, `store_last` and `pe_cycles` in most jobs. The testbench, trace monitor and runner are unchanged since `06f41b0`, where the CSV was recorded, but the RTL changed between `06f41b0` and `4da1d20`. The stalled model's LFSR runs across job boundaries (TRACE_REPORT), so a small timing change shifts its stall pattern, while the nominal trace matches exactly. This is recorded as a difference, not a failure, and was not investigated further. The cycle figures in TRACE_REPORT stay those of `06f41b0`.

# Step 5: regression part A, stopped by lead decision

Revision `2f93e0f`, clean worktree at the start of each item. RTL equals `4da1d20`, firmware sources equal `b60ff17`. `<out>` and TEMP/TMP are a git-ignored directory on drive D; `<ref>` is the same reference export as in step 2. Each item started only with at least 3 GB free (three readings 5 s apart) and a guard stopped its own process tree, including its own WSL process group, below 1.2 GB, then retried once. A B3/C3 simulator job of another worker ran in parallel. No Vivado, board or JTAG command was executed.

## Lead decision (2026-12-04)

Phase E skips the Verilator reruns, because the integrated RTL equals `4da1d20`, which has already been simulated on both engines:

* C3 R4 and its addendum: [C3_PART2_R4.md](../09_pool_pack/reports/C3_PART2_R4.md) (production RTL pinned at `4da1d20`, 48-run matrix on Questa and Verilator, single and ping-pong banks) and [C3_R4_ADDENDUM.md](../09_pool_pack/reports/C3_R4_ADDENDUM.md) (same pin, Verilator watchdog replays and isolation witness).
* [C_SYSQUAL.md](../09_pool_pack/reports/C_SYSQUAL.md) (RTL `4da1d20`, `git diff 4da1d20 -- fpga/zedboard/rtl` empty): runner negative controls 6/6, CIFAR PK+WG+VGU chains (dual-bank and single-bank, ideal and stalled), chained MNIST RTL (1,600 Verilator + 16 Questa jobs) and the perf estimate.

The running list was stopped on that decision (driver and its children stopped by PID; afterwards no process of this run remained on Windows or in WSL). Items it had not finished are SKIPPED_BY_LEAD, not PASS.

## Items started

| Item | Command | Exit | Time | Free RAM start / min | Result | Log SHA-256 |
|---|---|---:|---:|---|---|---|
| vl_regression | `wsl: ZB_SIM_OUT=<out>/zb_reg python3 -B fpga/zedboard/sim/run_regression.py` | 137 | 24s | 3.42 / 0.92 GB | STOPPED by the guard during the first Verilator build (`npu_top`, `-j 4`); no check ran | `2609f81f71e82bda2d1911699fbcf3264e89378f3447386bdc7a32601d02071f` |
| vl_regression_r2 | same command, `<out>/zb_reg_r2` | 137 | 28s | 3.50 / 1.17 GB | STOPPED by the guard at the same step; retry used, no result | `d004a853a8f244e4fa514a0d609ff27bae99a00a2f71d4fa6ee331cda489ee35` |
| mnist_chain | `python -B p3/09_pool_pack/sysqual/run_mnist_reg.py <out>/mnist --questa-subset 2` | killed | — | ≥ 3 GB at start | STOPPED by the lead decision, incomplete, no summary JSON: host steps PASS (verify_trained, mnist_app MLP 99/100 CNN 97/100, demo raw/fused 100/100, WG host 8 modes) and 7 of 8 Verilator RTL modes PASS (100/100 exact, CNN 97/100); `fused_d2on_wgon` and the 16 Questa jobs did not run | `1cfe89d0125349f4acdc2a391249e3d26a6806346a89d6646ba0c90fd2952d09` |

Against the frozen reference: the seven completed `mnist_chain` modes give conv/fc cycles `30,260 / 22,100 / 26,308 / 18,148 / 14,280 / 10,030 / 15,768` and `7,304` (D2 off) / `6,280` (D2 on), equal to C_SYSQUAL Section 7 to the clock. No difference. This partial run is not a PASS of the item.

## SKIPPED_BY_LEAD

| Item (PLAN Section 2) | Prior evidence at `4da1d20` | Remark |
|---|---|---|
| Verilator legacy regression (`run_regression.py`) | Covered in part by C_SYSQUAL MNIST and C3 R4 | The tracked `fpga/zedboard/reports/verification.json` (`7a3ad64`) was produced on an earlier RTL, not `4da1d20` |
| Chained MNIST RTL (`run_mnist_reg.py`) | C_SYSQUAL Section 7 | Partial rerun above |
| D2 Verilator layer cosim off/on, chain cosim | Questa layer checks at `4da1d20` in step 4 (`q_vgu_layers_r2`) | The Verilator D2 records (`d2_qualification.md`) predate WG and PK RTL |
| Runner negative controls (`run_neg_controls.py --sim both`) | C_SYSQUAL Section 3 | — |
| CIFAR PK+WG+VGU chains (`p3/09_pool_pack/sysqual/run_cifar_chain.py`, 6 commands) | C_SYSQUAL Sections 4–5 | — |
| CIFAR raw+WG chains (`p3/08_window_gen/sysqual/run_cifar_chain.py`, Verilator and Questa) | None at `4da1d20` | B_SYSQUAL ran on RTL `94e31ee`; PLAN notes this runner as the only raw+WG 100-image chain coverage |
| Perf estimate (`run_perf_estimate.py --sim verilator`) | C_SYSQUAL Section 8 | — |

## Stalled trace reference (step 4 difference)

Question: are the stalled timing references expected to change with the RTL revision? **Yes.** Answered from sources only; no simulation was run and `hp0_stalled.csv` is unchanged.

* Where it was produced: `p3/07_gemm_trace/hp0_stalled.csv` and `hp0_nominal.csv` were committed in `06f41b0` (2026-11-30) with [TRACE_REPORT.md](../07_gemm_trace/TRACE_REPORT.md). The RTL in that tree is that of `5c62d93` (last `fpga/zedboard/rtl` commit before it), which has no window generator or pool/pack unit. Eight RTL commits separate it from `4da1d20` (`dc8967e` … `4da1d20`); the testbench, trace monitor and runner are unchanged since `06f41b0`.
* Why stalled timing moves while nominal does not: the stall model in `fpga/zedboard/sim/vgu_layer_tb.sv` (lines 67–72) is an LFSR clocked on every `aclk` from time zero, never reset per job, and gates AR/R/AW/W. The stall pattern a job sees therefore depends on the absolute cycle at which it starts, i.e. on every cycle spent before it, including AXI-Lite programming. TRACE_REPORT states this dependence ("Its LFSR runs across job boundaries, so job order affects its results"). The nominal model has no stalls, so per-job counters are phase-independent and matched exactly.
* A concrete source of such a shift: `4b8e64f` registers `ctrl_req_q` in `zedboard_npu_subsys.sv`, so every access routed through `ctrl_sel` (EXT_CTRL at `0x2000` and the coefficient table at `0x2400`–`0x257F`) takes an extra cycle. `vgu_layer_tb.sv` writes these before every job (lines 216–222). This changes absolute job start times without changing any job's internal nominal timing, which matches the observed result (all bytes, bursts, MACs and span hashes equal; only timing columns differ by a few cycles). This identifies a sufficient mechanism; it was not isolated by a bisect run.
* Consequence: the stalled cycle figures are bound to the RTL (and job order) they were recorded on, here `06f41b0`/`5c62d93`; they are not an invariant across RTL revisions, so the difference is expected and is not a failure. The functional columns and the nominal trace remain the cross-revision checks.

## Not run in this step

Vivado, board, JTAG and B3/C3 matrices (another worker) were not part of this step.

# Step 6: Questa items with no prior run at `4da1d20`

Lead decision (follow-up to step 5): keep Questa for items with no prior run at `4da1d20`, one job at a time. Revision `122c96c`, clean worktree; RTL equals `4da1d20`, firmware sources equal `b60ff17`. Same `<out>`, `<ref>`, TEMP and RAM guard as step 5 (start with at least 3 GB free, stop below 1.2 GB). A B3 Questa job of another worker ran in parallel. No Verilator, Vivado, board or JTAG command was executed.

| Item | Command | Exit | Time | Free RAM start / min | Result | Log SHA-256 |
|---|---|---:|---:|---|---|---|
| wg_chain_qs | `python -B p3/08_window_gen/sysqual/run_cifar_chain.py <ref> <out>/wg_chain_qs --sim questa --images 0-2` | 0 | 167s | 4.35 / 3.56 GB | PASS: 4 cells (`d2off_wgoff`, `d2off_wgon`, `d2on_wgoff`, `d2on_wgon`) × raw/VGU × 3 images × 5 layers = 120 RTL jobs; per cell 15 raw + 11 VGU logical boundaries and 4 packed C spans exact; cross-cell digests identical; Questa 0 errors in all 20 simulations | `d9126daefd332c8cd59c9677b0b8950045d1e63bd0021abc8aa28b4d1043da43` |

Notes:

* Against the frozen reference, B_SYSQUAL Section 3.1 (same command, RTL `94e31ee`): same scope (120 jobs, 30 per cell), all cells PASS, cross-cell parity exact. `chain_sysqual.json` records the frozen manifest `581bd4da…` and model `ee39c15b…`. No difference. Its own SHA-256 is `3feeb19d4a38d4afb3257e2298ba22ba9cbd35e5a9ed8e828afe296c1f85dac3` (it carries times, so it is not comparable by hash).
* Warnings: compile 22 (`vlog-2583`, informational SVCHK notes) and 3 `vopt-13314` port-kind notes in the first simulation's optimization (`npu_tensor_mover.sv`, `npu_window_linebuf.sv`); no error or fatal.
* D2 chain cosim: `p3/05_cifar10_vgu/qual/chain_cosim.py` builds and runs Verilator only and has no Questa mode, so no Questa D2 chain cosim exists and none ran.
* D2 layer cosim: the Questa `layer_cosim.py` run at `4da1d20` (step 4, `q_vgu_layers_r2`: 540 jobs PASS, options on, 100 VGU + 10 raw images) covers the D2 layer part on the integrated RTL.

## Remaining gaps (SKIPPED_BY_LEAD, unchanged)

* Raw+WG CIFAR chains: no Verilator run at `4da1d20` (the 4,000-job 100-image Verilator chain of B_SYSQUAL ran on `94e31ee`); only the 120-job Questa subset above ran at `4da1d20`.
* D2 cosim: no Verilator layer cosim (off/on, 900 jobs each) and no chain cosim at `4da1d20`; the Verilator D2 records in `d2_qualification.md` predate the WG and PK RTL. The D2 layer part is covered on Questa only (step 4).
* Legacy Verilator regression (`run_regression.py`): no run at `4da1d20`; the tracked `fpga/zedboard/reports/verification.json` (`7a3ad64`) predates `4da1d20`.

# Step 7: B3 on the integrated RTL (Questa only, by lead decision)

Run by another worker in a separate clean checkout of revision `2f93e0f`; recorded here from its summary. RTL equals `4da1d20` (23 RTL files under `fpga/zedboard/rtl/`, including `npu_pool_pack.sv`; `pk_en = 0` throughout B3), `p4/assertions/npu_assertions.sv` unchanged, B3 DV files equal `53e91de`, and `run_b3.py` was neither edited nor wrapped. `<out>` was a git-ignored directory on drive D with TEMP, TMP and WSL `TMPDIR` under it. Each job started with at least 3 GiB free RAM and ran under a 1.2 GiB floor, which never triggered. Tools: Python 3.12, QuestaSim 10.7c, Yosys 0.52 in WSL. No Verilator, Vivado, board or JTAG command was executed.

| Item | Command | Exit | Time | Free RAM start / min | Result | Log SHA-256 |
|---|---|---:|---:|---|---|---|
| b3_matrix_questa | `python -B p3/10_integration/run_b3.py --stage matrix --sim questa --out <out>/b3` | 0 | 436s | 3.82 / 3.71 GiB | PASS: the frozen `wg_dut_adapter.sv` elaborates against `4da1d20` with 0 errors (single bank and ping-pong); 24/24 Questa cells PASS (PP=0/1 × BP=0/1 × seeds 1–3 × smoke/full), 3,768/3,768 frozen descriptors + 48/48 `ready_aux` prelude jobs, 0 job, scoreboard or SVA failures (SVA_TOTAL 58, SVA_UNEXERCISED 0), coverage 91/91 smoke and 270/270 full | `d49b9abbca17eb162774daefcdccfef532172611a58335d44a20ba865b75f508` |
| b3_formal | `python -B p3/10_integration/run_b3.py --stage formal --out <out>/b3` | 1 | 164s | 4.83 / 2.17 GiB | As in B3 R3: `check_hp0.py` defaults (depth 20, combined read/write, solver timeout 120 s): `serial` proved to depth 20, `tme` proved to depth 20, `pipe` hit the 120 s solver timeout (exit 1), which makes the stage return 1 | `99d2b55095622691a4209c52c5dfb8cc34cb1cf59acf486ca5999986057b1262` |

Digests: `matrix.json` `5a78043860cf3770ebd2ef0ca24341966979391648893f4cef0ed42254a634be`; Questa compile logs `9651e2b703bbb1cde0084c7e4972964a0cb264fe756c97bfadd6189acc5330fd` (pp=0), `a90afccb05dfc26391b1f2a447155067c2197f0c75c1c32785df6ff4e6544498` (pp=1); formal logs `serial` `62156af7b9de87054e2282a1513f1444c3f6fb374a1d2a8ba5d6cef9e5dd007f`, `pipe` `6e74a7ded51cd2c78fdcdcd1dab721312a4e00b4ab5bbbca7b83e6140f818665`, `tme` `39fb5fbfc7db098203e03a0820602480e1936a248cbd4c5bf42f88ff6bf2e594`. The 24 cell logs were hashed individually in the source summary (kept with the run, out of git).

Against the frozen references:

* Matrix: equal to the Questa half of B3 R5 on `94e31ee` (48/48 PASS across both simulators). The regenerated oracles match `p3/08_window_gen/dv/ORACLE_MANIFEST.md` (smoke `92c212b5…`, 75 descriptors, 91 bins; full `7dfecc2a…`, 239 descriptors, 270 bins). Interface counters equal B3 R3/R4 exactly: `P_LEGAL_R_READY` antecedents 126,116 to 527,471 and `P_LEGAL_B_READY` 2,576 to 5,452 across the 24 runs, all `fail=0`; `B3_READY_WITNESS` `tme_r=512 tme_b=32 iso_r=18 abort_pending=1` in every run; read-credit levels 0–4 all reached; 20/20 AXI4-Lite properties exercised; 23/27 HP0 properties in ideal runs and 25/27 in randomized runs, with `P_R_STABLE` and `P_B_STABLE` at 0 antecedents under the Gate B legal-response exclusion. No difference.
* Formal: identical to the combined depth-20 row of `B3_PART2_R3.md` (serial and tme proved, pipe timeout at 120 s). The three RTL files of `hp0_ready_formal.sv` (`npu_axi_dma.sv`, `npu_axi_isolation.sv`, `npu_tensor_mover.sv`) are byte-identical between `94e31ee` and `4da1d20`. `pipe` was not retuned. No difference.
* C3 was not rerun: `p3/09_pool_pack/dv/` and `dv_review/` at `2f93e0f` equal the Gate 4 evidence commit `1387b49`, already qualified on `4da1d20` (C3_PART2_R4, GATE4_DECISIONS).

## NOT_RUN at `4da1d20` (B3 pass)

| Item | Reason |
|---|---|
| B3 Verilator matrix (24 of 48 cells) | Lead decision 2026-12-04: Questa only |
| B3 `--stage directed` (`run_r5.py`: 168 directed, 22 negative controls, 40 R4 supplemental, 32 B/C trace pairs) | `run_b3.py` accepts `--sim questa` only for the matrix stage and `run_r5.py` runs both simulators; omitted by lead decision (no wrappers or edits) |
| B3 `--stage burst` (`run_r5_burst.py`: 12 three-offer `premature_b` replays) | Same reason |
| B3 R5 legacy mode, observations, local AXI protocol checker, firmware predicate probe, source and Yosys mutations | Not stages of `run_b3.py`; omitted by lead decision |
| `check_hp0.py --split --depth 16` and `check_hp0.py --pdr` (part of the accepted Gate B formal reference) | Not exposed by `run_b3.py`; the three underlying RTL files equal `94e31ee` |
| C3 matrix, endpoints, READY controls, Questa peer suite, mutations | Lead decision: evidence at `1387b49` already on `4da1d20` |
| PLAN Section 3 cross-block interactions | Accepted as known limitations by lead decision 2026-12-03 |
| Board, JTAG | Not authorized |
