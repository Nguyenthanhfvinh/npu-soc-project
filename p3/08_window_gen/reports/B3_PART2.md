# Window generator independent verification, B3 Part 2

**Disposition: Gate 4 remains open.** The B3 adapter exercised the pinned ZedBoard subsystem across the complete 48-run matrix. The scoreboard accepted **7,536/7,536 descriptors** and credited every frozen functional bin in each run. The qualification wrapper accepted **0/48 runs**. The required AXI4-Lite stall antecedents did not close, and Questa found unknown stimulus values in two rejected VGU descriptors. The diagnostic mutation sweep killed 17/20 named mutant families on each simulator, with several requirements below 85%.

## Baseline and binding

- Integration base `610ea9d`. The RTL pin is `94e31ee88eba671ce90f81879515f04d375ecdb0`. `git diff --exit-code 94e31ee -- fpga/zedboard/rtl` exited 0 with no differences before and after execution.
- The adapter wires the subsystem MMIO, HP0 and IRQ ports directly. It observes physical scratch-A commits, the rising bit of the registered A-valid bitmap, accepted compute launch and the physical compute bank. A time-zero check guards the selected bank count. Questa uses a hierarchical parameter override. For Verilator single-bank only, the runner inserts one named parameter argument into a scratch copy of the platform wrapper. The project core assertions were compiled alongside the independent checker. [Adapter](../dv/adapter/wg_dut_adapter.sv)
- Both [oracle freezes](../dv/ORACLE_MANIFEST.md) regenerated with their recorded digests. Smoke has 75 descriptors and 91 bins. Full has 239 descriptors and 270 bins. The corrected wrapper's controlled exit/marker/coverage regression passed all eight scenarios, with eight process outcomes per scenario. The first Verilator compilation rejected a comment as a tool directive. After rewording it, both Verilator bank builds compiled and ran.

## Qualification matrix

Each row covers two native processes at the same configuration. Scores are **descriptor passes/failures**, and the property columns count antecedents exercised in each campaign. The values are identical for smoke and full at a given configuration. Native simulator exit was **0** in all 48 baseline runs. Each wrapper invocation exited **1** because required coverage and assertion checks remain mandatory. `Q` means QuestaSim 10.7c and `V` means WSL Verilator 5.032.

| Sim | Bank | AXI | Seed | Smoke pass/fail | Full pass/fail | Lite /20 | HP0 /22 | Required misses | SVA failures per run | Wrapper verdict, both |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Q | Single | Ideal | 1 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Single | Ideal | 2 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Single | Ideal | 3 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Single | Random | 1 | 75/0 | 239/0 | 16 | 20 | 1 | 120 | CHECK_FAILURE |
| Q | Single | Random | 2 | 75/0 | 239/0 | 15 | 20 | 2 | 120 | CHECK_FAILURE |
| Q | Single | Random | 3 | 75/0 | 239/0 | 16 | 20 | 1 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Ideal | 1 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Ideal | 2 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Ideal | 3 | 75/0 | 239/0 | 15 | 18 | 2 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Random | 1 | 75/0 | 239/0 | 16 | 20 | 1 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Random | 2 | 75/0 | 239/0 | 15 | 20 | 2 | 120 | CHECK_FAILURE |
| Q | Ping-pong | Random | 3 | 75/0 | 239/0 | 16 | 20 | 1 | 120 | CHECK_FAILURE |
| V | Single | Ideal | 1 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Single | Ideal | 2 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Single | Ideal | 3 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Single | Random | 1 | 75/0 | 239/0 | 16 | 20 | 1 | 0 | COVERAGE_MISS |
| V | Single | Random | 2 | 75/0 | 239/0 | 15 | 20 | 2 | 0 | COVERAGE_MISS |
| V | Single | Random | 3 | 75/0 | 239/0 | 16 | 20 | 1 | 0 | COVERAGE_MISS |
| V | Ping-pong | Ideal | 1 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Ping-pong | Ideal | 2 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Ping-pong | Ideal | 3 | 75/0 | 239/0 | 15 | 18 | 2 | 0 | COVERAGE_MISS |
| V | Ping-pong | Random | 1 | 75/0 | 239/0 | 16 | 20 | 1 | 0 | COVERAGE_MISS |
| V | Ping-pong | Random | 2 | 75/0 | 239/0 | 15 | 20 | 2 | 0 | COVERAGE_MISS |
| V | Ping-pong | Random | 3 | 75/0 | 239/0 | 16 | 20 | 1 | 0 | COVERAGE_MISS |

## Coverage and findings

- **Functional cover.** Each smoke run scored 91/91 bins, and each full run scored 270/270. Each credited bin has an actual clean scoreboard witness in the corresponding frozen manifest. The witness definitions and conditional exclusions are in [COVERAGE.md](../dv/COVERAGE.md). The testbench gives this credit independently of the assertion verdict.
- **HP0.** The random matrix reached the 20 exercised-property threshold. `P_R_STABLE` and `P_B_STABLE` had zero antecedents in all runs. `P_AR_STABLE` and `P_AW_STABLE` also had zero antecedents in ideal mode. The current coverage policy exempts these zero counts in the corresponding configurations. W stalls occurred even in ideal mode.
- **AXI4-Lite.** The union reached 16 exercised properties. `P_AXIL_AW_STABLE`, `P_AXIL_W_STABLE` and `P_AXIL_AR_STABLE` had zero antecedents throughout and are exempt in the current per-run count. `P_AXIL_R_STABLE` had zero antecedents throughout. `P_AXIL_B_STABLE` had zero antecedents in all ideal runs and randomized seed 2. The last two are required. With the current peer and delays, AXI4-Lite remains below 20 exercised properties. The separate pinned protocol checker integration remains open.
- **Bank and transport witnesses.** For full, ping-pong, random seed 1, Questa logged 306,481 scratch commits during active compute and 32,301 cycles at four outstanding reads. Verilator logged 306,482 and 32,301 respectively. Both logged 822 page-ending AR bursts, 63 one-beat AR bursts, 31,819 16-beat AR bursts, and 14,436 straddling commits. `P_A_NO_WRITE_ACTIVE_BANK` has no legal single-bank overlap witness. `P_SINGLE_BANK` is inapplicable in ping-pong. Their zero antecedents follow the documented configuration exclusions.
- **F-01, confirmed harness defect.** The frozen oracle emits coefficient records only for legal VGU descriptors. The testbench still writes the coefficient arrays if VGU is staged. In Questa, unknown write payloads trigger `P_AXIL_WDATA_KNOWN` on 96 writes in `e_vgu_n33` and 24 in `e_vgu_and_fixed`. Both focused VCDs show the first unknown payload sampled at 2,935 ns to coefficient address `0x2400`. Each isolated replay has native exit 0 and the expected rejection status with no descriptor scoreboard errors. Verilator's two-state execution does not expose those X values. Both seed-1 randomized Questa traces and logs are retained. A proposed follow-up is to supply defined, otherwise valid coefficients to these negative jobs and repeat the matrix after approval. [Oracle emission](../dv/oracle/wg_oracle.py#L414) · [Testbench job setup](../dv/tb/wg_tb_top.sv#L481)
- **F-02, coverage shortfall.** The failing Lite response-stall counters are reproducible on both simulators. The frozen Lite driver's delays do not guarantee a held slave response. Add directed stalls that observe VALID before releasing READY, then exercise the three request-stall antecedents or bring their disposition to the lead. This needs specific approval for the frozen harness.
- **F-03, mixed address priority.** Three mixed combinations differ from the oracle's category-first reading. The current RTL observations agree with testing alignment then wrap within each operand in A/B/C order. The classification below is separate from the baseline and single-fault verdicts. No production change is proposed pending Gate 4.

## Supplemental regression

| Campaign | Evidence |
|---|---|
| WG/VGU/D2 controls | 16/16 per simulator and bank, 64/64 total at randomized seed 1. Crossed WG off/on, VGU off/on, TRIM_K off/on and DMA_PIPE off/on with matched inputs. WG-off descriptors carried invalid staged geometry. Each run hit 30/30 supplemental bins and reported zero checker failures. |
| Address faults | 12/12 per simulator and bank, 48/48 total at randomized seed 1. Each A/B/C operand had separate alignment, wrap and aperture vectors, plus all three pairwise overlaps. Each run hit 5/5 bins. The matcher required the chosen error, geometry reason, error IRQ and quiet rejection. |
| Abort and restart | The full and smoke matrices include `abort_mid` and `after_abort` at the same addresses. All 48 pairs scored clean for the implemented drain, no-DONE and restart checks. The focused Verilator seed-1 ping-pong traces cover the mid-job reset and a standalone replay of the successor. The epoch mutation control additionally executes `pat_a`, `pat_a_inv`, `abort_mid` and `after_abort` consecutively. |
| Bypass compatibility | The frozen suites include RAW, then WG, then RAW, and fixed legacy/WG differential jobs. The original ZedBoard subsystem bench was also replayed on the pin. Its legacy/TME/VGU transport evidence is listed below. |

The original ZedBoard subsystem regression completed with native exit 0 and its terminal PASS banner on both simulators. Each reported 66 accepted VGU-suite jobs and nine rejected jobs. Questa reported 47 VGU and 19 raw with 63,360 compared C bytes. Verilator reported 46 VGU and 20 raw with 54,720 compared C bytes. Both exercised TME ABORT and restart, malformed early RLAST, TME/NPU overlap, and the VGU soft reset during collect. These cases exercise the existing WG-off paths.

Focused WSL waveforms were sampled on the rising edge at ping-pong, randomized seed 1. These samples check the sequence against the prose requirements. [Specification](../SPEC.md)

| Job | Observed sequence |
|---|---|
| `g02_t1p1` | The two passes of the first straddling word reached the final generator pipeline at 11,295 and 11,305 ns. The scratch committed address 0 once at 11,315 ns. |
| `cin057` | Compute accepted chunk 0 on bank 0 at 10,635 ns. Chunk 1 committed address 0 on bank 1 at 10,695 ns while bank 0 was busy. |
| `addr_ff8` | At 4,065 ns, AR accepted one beat at `0x10010ff8`. At 4,105 ns, AR accepted 16 beats at `0x10011000`. A later 16-beat request stalled at 6,485 ns. |
| `abort_mid` | The last commit occurred at 13,895 ns. The abort sampled at 13,905 ns and the waveform showed zero following commits and zero asserted IRQ samples. The paired campaign checked the successor's output after recovery. |

### Mixed-fault readback

Randomized seed 1, four simulator/bank combinations, **44 observations**. Each combination was rejected with error IRQ and no DMA or scratch activity. Values are `ERROR_CODE / wg_sts.reason`. The comparison column applies the category-first literal used by the oracle for WG-V-02. The lead owns the precedence decision.

| Combination | Category-first | RTL |
|---|---|---|
| A wrap, B misaligned | 2 / 0 | **3 / 0** |
| A wrap, C misaligned | 2 / 0 | **3 / 0** |
| B wrap, A misaligned | 2 / 0 | 2 / 0 |
| B wrap, C misaligned | 2 / 0 | **3 / 0** |
| C wrap, A misaligned | 2 / 0 | 2 / 0 |
| C wrap, B misaligned | 2 / 0 | 2 / 0 |
| A, B and C wrap | 3 / 0 | 3 / 0 |
| A, B and C misaligned | 2 / 0 | 2 / 0 |
| A/B overlap outside the aperture | 4 / 0 | 4 / 0 |
| A/B misaligned, overlapping and outside the aperture | 2 / 0 | 2 / 0 |
| Geometry M mismatch, A wrap and B misaligned | 1 / 3 | 1 / 3 |

## Source-level mutation

One mutation per build, separate scratch sources, both simulators, ping-pong and randomized seed 1. Each targeted replay had a clean unmodified control with the same frozen job files, stimulus seed, and checker. The focused replays omit whole-campaign coverage gating. A kill requires its named diagnostic. Some existing core assertions cause a native Verilator stop before the independent summary, with the first assertion and waveform retained.

| ID | Final result on both | First targeted checker or survivor analysis |
|---|---|---|
| M01 | Killed | `g02_t0p0` reported reversed `CHK_A_DATA`. |
| M02 | Killed | `g20_t0p0` tap-0 impulse reported `CHK_A_DATA`. |
| M03 | Killed | `cin013` reported `CHK_A_DATA` when channel iteration used padded width. |
| M04 | Killed | `g02_t1p1` reported `CHK_A_DATA` at the first straddling M tile. |
| M05 | Killed | `tails2` reported `CHK_A_DATA` for nonzero masked lanes. |
| M06 | Killed | `tails1` reported `CHK_A_DATA` when N residue fed the A extent. |
| M07 | Killed | `cin057` reported an A-address or commit-count discontinuity. |
| M08 | Killed | `cin031` reported wrong-bank commits in Questa. Verilator stopped on the controller's `PP_bank_hazard`. |
| M09 | Survived | `cin025` accepted A-valid at the first commit. The monitor only requires a nonempty stage, and the controller still waits for actual A/B completion. Exact ready-at-vk coverage is needed. |
| M10 | Survived | The epoch sequence refetched rows before reuse after the reset of the fetch cursor. Removing tag clearing alone left the expected results intact. Equivalence across all recovery paths is open. |
| M11 | Killed | The final fast-path scatter word in `addr_pages` was zeroed, producing `CHK_A_DATA`. The first trial used a slow-path geometry and survived. |
| M12 | Killed | `g03_t1p1` reported `CHK_SRC_BEATS` when an unaligned row's first covering beat was skipped. |
| M13 | Killed | `addr_ff8` activated the removed page splitter. Questa hit `P_AR_4K`, and Verilator stopped on core `SVA_04_geometry`. The first `addr_pages` replay had burst-aligned starts and survived. |
| M14 | Killed | `tails3` reported `P_AW_IN_C` and data/guard errors when WG redirected C writes to A. |
| M15 | Killed | `legacy_raw` reported `CHK_CSR_RESET_CTRL` when WG reset enabled. |
| M16 | Killed | `restage_busy` reported `CHK_A_DATA` when active WG consumed staged geometry. |
| M17 | Survived | Subtracting seven from the rounded A endpoint leaves the start of the same final aligned beat. With 8-byte bases and the configured beat-aligned aperture, the comparison still finds the overlap in `b_in_suffix`. This is a candidate for equivalence review on the configured address map. It remains in the denominator. |
| M18 | Killed | `g04_t1p1` reported `CHK_B_BYTES` when B ignored trim. |
| M19 | Killed | `tails4` reported action index 53 vs 50 in Questa. Verilator stopped on core `SVA_11_cap` after extra private-row credits. |
| M20 | Killed | `tails5` triggered `SVA_06_last_b` with early DONE in both simulators. |

**Per simulator:** 17 killed, 3 survived, 0 excluded as equivalent, 0 unresolved in the final named-family results. Initial and targeted reruns are retained separately. The rates below use only each requirement's planned mutant mappings. These are source-level diagnostic rates. No RTM requirements are signed off.

| Requirement(s) | Killed / mapped on each simulator | Rate |
|---|---:|---:|
| WG-T-01, WG-A-03, WG-F-01, WG-F-02 | 2/2 each | 100% |
| WG-A-02 | 3/3 | 100% |
| WG-T-02, WG-T-03, WG-A-01, WG-C-01/02/03, WG-I-01/02 | 1/1 each | 100% |
| WG-A-04 | 2/3 | 66.7% |
| WG-R-01 | 1/2 | 50% |
| WG-R-02, WG-V-01, WG-V-02 | 0/1 each | 0% |
| WG-S-01/02, WG-P-01 | NOT_RUN | No mapped plan mutations |

## Reproduction and evidence locations

From the repository root in PowerShell:

```powershell
$dv = 'p3/08_window_gen/dv'
python -B "$dv/tests/test_run_dv.py" -v
python -B "$dv/run_subsystem.py" --sim questa --build-dir "$dv/build/part2"
python -B "$dv/run_subsystem.py" --sim verilator --build-dir "$dv/build/part2_vl"
```

The 48 matrix logs are `run_<sim>_<campaign>_pp<bank>_s<seed>_bp<mode>.log` in the respective build directories. `matrix.json` records native exit, marker and wrapper verdict per execution. Use either build directory and its simulator below. Repeat supplemental jobs for `--pp 0` and `--pp 1`.

```powershell
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/part2" --sim questa --pp 0 --campaign mixed_address --trace
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/part2" --sim questa --pp 0 --campaign single_address
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/part2" --sim questa --pp 0 --campaign compat
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/part2" --sim questa --pp 0 --campaign smoke --case e_vgu_n33 --trace
python -B "$dv/replay_subsystem.py" --build-dir "$dv/build/part2" --sim questa --pp 1 --campaign smoke --case e_vgu_and_fixed --trace
python -B "$dv/mutate_subsystem.py" --baseline "$dv/build/part2" --build-dir "$dv/build/part2_mut_repro" --sim questa --jobs 4
python -B "$dv/mutate_subsystem.py" --baseline "$dv/build/part2_vl" --build-dir "$dv/build/part2_mut_repro" --sim verilator --jobs 2
python -B "$dv/run_legacy.py" --sim questa --build-dir "$dv/build/part2_legacy_questa"
python -B "$dv/run_legacy.py" --sim verilator --build-dir "$dv/build/part2_legacy_verilator_fast"
```

Mutation evidence from this run is under `part2_mut`, `part2_mut_retry`, `part2_mut_final` and `part2_mut_final19` under `dv/build/`. Each replay keeps its simulator output and VCD under the mutant's directory. The corrected detector recognizes the targeted pre-existing Verilator assertions for M08, M13 and M19. Mixed observations are recorded in `mixed_<sim>_pp<bank>_s1_bp1.json` and matching logs and VCD files. Focused baseline VCDs for border/straddle, q transition, page crossing, abort and successor are under `part2_vl`. Logs and waves remain local in the ignored build tree.

## Open and NOT_RUN

- Complete Gate 3/3b review, the full AXI4-Lite exercise target, both required Lite response-stall antecedents, and the surviving mutation dispositions. The qualification wrapper remains failing.
- WG-specific phase-by-phase reset and protocol-fault injections, malformed-ID/response HOLD and recovery in the independent harness, and simultaneous WG/TME ownership stress are **NOT_RUN**. The independent harness implements descriptor faults and a mid-job soft reset. The legacy bench exercises a different WG-off path. A cycle-by-cycle comparison of all required waveform scenarios to approved WaveJSON is **NOT_RUN**.
- Yosys mutation, firmware/system qualification, new FPGA/ASIC implementation, STA, physical sign-off and board execution are **NOT_RUN** in this work.
