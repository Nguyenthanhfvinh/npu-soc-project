# ZedBoard Run Results: Log and Data Index for the Report (20 November 2026)

Detailed analysis is in [BOARD_EVALUATION_20261120.md](BOARD_EVALUATION_20261120.md).
This file is a quick reference: which directory contains each result, and which lines to capture for the report.

> Note on 22 November 2026: after the runs below, a 2 s timeout was added to the driver in IRQ mode, and a lost-interrupt case was added to the selftest
> (see section 4 of `fpga/zedboard/README.md`). The logs in this directory record runs from 20 November.

Board: ZedBoard xc7z020clg484-1, JTAG boot, UART COM6 115200 8N1, PL 100 MHz (FCLK0), DDR3 533 MHz.

## 1. Hardware and Software Versions

| Name | Bitstream (SHA-256) | ELF | Notes |
|---|---|---|---|
| **v1** (ABI 1.0) | `4ac73e3e…`, stored in `../soc_100mhz_v1_baseline/` | regression `22ed6015…` | Original version |
| **v2** (DMA pipe + trim K) | `17d73d19…`, stored in `../soc_100mhz/` | regression `9c09be50…`, self-test `7360544c…` | Current version |

Vivado v2: WNS +0.533 ns, WHS +0.035 ns; 12,744 LUT (24 %), 10,650 FF (10 %), 3 BRAM, 3 DSP; 0 DRC errors.
Sources: `../soc_100mhz/timing_summary.txt`, `utilization_summary.txt`, `drc.txt`.

## 2. Run Index (Chronological)

| Directory | Bitstream | Contents | Results | Suggested capture |
|---|---|---|---|---|
| `demo_20261120_111908_host/` | — (host simulation) | 10,000 MNIST images, no board required | MLP 97.45 %, CNN 97.59 % | — |
| `20261120_135008/` | v1 | Part A, regression | PASS | `uart.log`: GEMM and MNIST tables |
| `demo_20261120_135219_board/` | v1 | 100-image demo | MLP 99, CNN 97, bit-exact 100/100 | `summary.json` |
| `20261120_135235/` | v1 | Part A, repeated | PASS (0.03 % variation) | — |
| `20261120_135256/` | v1 | Part A at PL 50 MHz | PASS | `uart.log` (compared with 100 MHz) |
| `demo_20261120_135512_board/` | v1 | **10,000 MNIST images** | MLP 97.45 %, CNN 97.59 %, bit-exact 10,000/10,000 | `summary.json` |
| `demo_20261120_135846_board/` | v1 | 40 handwritten images | 37/40 for both networks | `pre_*.png` images |
| `web_20261120_140109_board/`, `web_..._140138_board/` | v1 | Digit-drawing web app | correct predictions | `*_drawn.png`, `*_pre28.png` |
| `demo_20261120_141409_board/` | v1 | New CNN firmware on v1 bitstream | CNN 1,552 → 985 µs | — |
| `demo_20261120_142813_board/` | v1 | New firmware automatically detects the old bitstream (`dma_opts=0x0`) | bit-exact | — |
| `20261120_143908/` | **v2** | Part A on v2 | PASS | `uart.log`: GEMM v1 and v2 tables |
| `demo_20261120_143929_board/` | v2 | 100-image demo (`dma_opts=0xC`) | MLP 390 µs, CNN 656 µs | `summary.json` |
| `demo_20261120_144217_board/` | v2 | **10,000 MNIST images** | 97.45 % / 97.59 %, bit-exact 10,000/10,000 | `summary.json` |
| `selftest_20261120_162041/` | v2 | Self-test run 1 | 177/185 (8 failures due to test bugs) | — |
| `selftest_20261120_162450/` | v2 | **Robustness self-test** | **185/185 PASS** | `uart.log`, `xsdb.log` |

Part A and self-test directories contain `uart.log` (full firmware output), `xsdb.log` (JTAG and mailbox) and `summary.json`.
Demo directories contain `results.csv` (one row per image), `summary.json` and `xsdb_demo.log`.

Simulation logs are in [`../sim_logs/`](../sim_logs/):

| File | Contents |
|---|---|
| `regression_20261120_after_sva_fix.log` | Full regression: P4 golden, SVA, subsystem testbench (option × shape, latency + stall), 100 MNIST images on the host. PASS |
| `vp_selftest_final_PASS_184.log` | Self-test on RTL through Verilator (SystemC VP): 184/184 |
| `vp_selftest_run0_sva_failure.log` | First VP run: assertion `SVA_DMA_pipe_ar_stable` reports an error (fixed) |
| `vp_selftest_run2_iso_expectation.log` | VP: isolate behavior returns to IDLE (test expectation corrected) |
| `vivado_v2_build.log` | Vivado v2 build log |
| `../verification.json` | SHA-256 hashes of all inputs and regression results |

## 3. Key Figures for the Report

### 3.1 Correctness

| Check | Results |
|---|---|
| MNIST on 10,000 images, v1 and v2 | MLP **97.45 %**, CNN **97.59 %**, bit-exact with CPU **10,000/10,000**; v1, v2 and host produce the same predictions |
| GEMM 16³ … 256³ | Bit-exact on both v1 and v2 |
| Robustness self-test (v2) | **185/185**: 43 invalid accesses receive SLVERR; 19 invalid jobs report the correct error code; soft reset 14/14; isolation 13/13; limits M=1,024, N=256, K=4,096 and 65,536 actions; 40 random jobs; extreme values; IRQ |
| Handwritten images | 37/40 (92.5 %); the 3 incorrect images are due to the model, while the hardware remains bit-exact 40/40 |

### 3.2 GEMM Performance (PL Cycles at 100 MHz; Source `20261120_143908/uart.log`)

| Shape | v1 | v2 | v2 speedup over v1 | v2 vs. best CPU |
|---|---|---|---|---|
| 16×16×64 | 2,498 | 1,675 | 1.49× | 7.1× |
| 64×64×64 | 39,909 | 26,854 | 1.49× | 6.5× |
| 128×128×128 | 243,086 | 155,251 | 1.57× | 8.6× |
| 256×256×256 | 1,640,846 | 998,419 | 1.64× | 25× |

256³ achieves 16.8 MAC/cycle (v1 achieves 10.2), compared with the peak of 64 for the 8×8 array.
"Best CPU" means the faster of the two scalar loop orders, i-j-k and i-k-j, compiled with -O2, without NEON.

Largest jobs in the self-test (`selftest_20261120_162450/uart.log`, group G6):

| Shape | v1 | v2 | v2 speedup over v1 |
|---|---|---|---|
| 1024×8×4096 | 27.3 ms | 15.5 ms | 1.76× |
| 512×256×640 (65,536 actions) | 73.1 ms | 42.1 ms | 1.74× |

### 3.3 MNIST Inference per Image (Median over 10,000 Images)

| Network | CPU A9 | NPU v1 | NPU v2 | v2 vs. CPU |
|---|---|---|---|---|
| MLP 784→100→10 | 1,520 µs | 674 µs | **391 µs** | 3.89× |
| CNN Conv3×8→Pool→FC10 | 904 µs | 1,552 µs | **654 µs** | 1.38× (v1 slower than CPU, 0.58×) |

### 3.4 Issues Found through Testing

| Issue | Detected by | Resolution |
|---|---|---|
| v2 assertion `SVA_DMA_pipe_ar_stable/w_stable` is stricter than the P4 contract | Self-test on VP | Corrected the assertion; not a hardware bug, bitstream unchanged |
| The isolate test prints to UART between START and ISOLATE, so the v2 job finishes before isolation | Board, self-test run 1 | Removed the print statement, reran with 185/185 |
| CPU i-k-j baseline is slower than i-j-k for small shapes, inflating the UART "v2 Spd" column | Analysis | Report uses the best CPU (section 3.2) |

## 4. Suggested Screenshots for the Report

1. **Self-test PASS:** end of `selftest_20261120_162450/uart.log` (`SELFTEST SUMMARY: 185 passed, 0 failed` line) and end of `xsdb.log` (`SELFTEST HARDWARE RESULT : PASS`).
2. **Invalid accesses receive SLVERR:** group G1 in `uart.log` (`[PASS] W ... (read-only)` lines).
3. **Validation error codes:** group G2, `status=4 ERROR_CODE=… (exp …)` lines.
4. **Soft reset and isolation:** groups G4/G5, `abort at action … -> status 16, HP0 drained … rerun bit-exact` lines.
5. **GEMM v1 and v2 tables:** `20261120_143908/uart.log`, `[1] PURE GEMM BENCHMARK` section.
6. **MNIST on 10,000 images:** `demo_20261120_144217_board/summary.json`, or terminal output from `demo.cmd mnist --count 10000`.
7. **FPGA timing and resources:** `../soc_100mhz/timing_summary.txt` (Design Timing Summary) and `utilization_summary.txt`.
8. **Web demo:** capture the browser while running `scripts\web.cmd`, with `web_*/000x_drawn.png` images.

## 5. How to Rerun (Each Command Programs the Board)

```bat
fpga\zedboard\scripts\bringup.cmd                          :: part A, regression
fpga\zedboard\scripts\demo.cmd mnist --count 10000         :: part B, 10,000 images
fpga\zedboard\scripts\selftest.cmd                         :: robustness self-test
fpga\zedboard\scripts\web.cmd                              :: digit-drawing web app
```
Run without a board: `wsl python3 fpga/zedboard/sim/run_regression.py`; for self-test on VP, see section 4b of `BRINGUP_CHECKLIST.md`.

## 6. Not Yet Checked

- Long-duration continuous operation (soak), temperature.
- Power: current has not been measured; a Vivado power report could provide an estimate.
- Firmware does not yet select the best CPU baseline for each shape automatically; the report uses corrected figures.
