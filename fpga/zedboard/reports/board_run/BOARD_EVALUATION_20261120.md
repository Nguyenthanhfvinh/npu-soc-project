# Evaluation of runs on the real ZedBoard — 20 November 2026

Board: ZedBoard xc7z020clg484-1, JTAG boot (JP7..JP11 = GND), UART J14 = COM6.
Sections 1–6 use the v1 build (bitstream `4ac73e3e…`, ELF `22ed6015…`; saved in `reports/soc_100mhz_v1_baseline/`).
Sections 7–8 use the v2 build (bitstream `17d73d19…`, regression ELF `9c09be50…`, self-test ELF `7360544c…`).
The hashes match `reports/verification.json`. The index of all logs and the summary figures are in [README.md](README.md).

**Summary:** correctness passed (MNIST 10,000 images bit-exact, robustness self-test 185/185). The v2 optimization makes GEMM
1.5–1.8× faster, and MLP 3.89× and CNN 1.38× faster than the CPU. Not yet tested: power and long-duration continuous operation.

## Runs

| Folder | Content | PL clock | Result |
|---|---|---|---|
| `20261120_135008/` | Part A (run by the user) | 100 MHz | PASS |
| `demo_20261120_135219_board/` | Part B `demo.cmd builtin` | 100 MHz | MLP 99/100, CNN 97/100, bit-exact 100/100 |
| `20261120_135235/` | Part A (repeat) | 100 MHz | PASS |
| `20261120_135256/` | Part A, `-PlClockMHz 50` | 50 MHz | PASS |
| `demo_20261120_111908_host/` | Part B WSL simulation, 10,000 images | — | MLP 97.45%, CNN 97.59%, bit-exact 10,000/10,000 |
| `demo_20261120_135512_board/` | Part B, 10,000 images (v1) | 100 MHz | MLP 97.45%, CNN 97.59%, bit-exact 10,000/10,000 |
| `demo_20261120_135846_board/` | Part B, 40 handwriting-style images (v1) | 100 MHz | 37/40 for both networks, bit-exact 40/40 |
| `20261120_143908/` | Part A on **v2** | 100 MHz | PASS, GEMM 1.49–1.64× faster |
| `demo_20261120_143929_board/` | Part B, 100 images (v2) | 100 MHz | MLP 390 µs, CNN 656 µs, bit-exact 100/100 |
| `demo_20261120_144217_board/` | Part B, 10,000 images (v2) | 100 MHz | 97.45% / 97.59%, bit-exact 10,000/10,000 |
| `selftest_20261120_162450/` | Robustness self-test (v2) | 100 MHz | 185/185 PASS |

Each part A folder contains: `uart.log` (full benchmark table), `xsdb.log`, `xsdb_stderr.log` (empty), `summary.json`
(results, COM port, FCLK0 divider, artifact hashes). Demo folders contain: `results.csv` (per image), `summary.json`, `xsdb_demo.log`.

## 1. Correctness: PASSED

- MLP 99/100, CNN 97/100, 0 bit differences against the golden model, IRQ 61 received 4/4. Results are identical at 100 MHz and 50 MHz.
- Repeated runs are stable: the PL cycle counts for GEMM 256³ are 1,646,631 and 1,647,040 (0.03% difference, due to DDR refresh and bus contention).
- Confirmed on hardware: AXI-Lite/CSR, HP0 DMA, the 8×8 compute array, ping-pong (overlap > 0), A-broadcast,
  performance counters, IRQ, breakpoints and the demo's data transfer over JTAG.
- Isolation supervisor, error paths, recovery after soft reset and size limits: tested in section 8.
- Not yet tested: power, long-duration continuous operation.

## 2. GEMM performance (100 MHz)

| Shape | CPU A9 | NPU | Speedup | MAC/cycle (peak 64) |
|---|---|---|---|---|
| 16×16×64 | 118 µs | 24.9 µs | 4.7× | 6.6 |
| 64×64×64 | 1,732 µs | 399 µs | 4.3× | 6.6 |
| 128×128×128 | 13.4 ms | 2.44 ms | 5.5× | 8.6 |
| 256×256×256 | 911 ms | 16.5 ms | (55×, not used) | 10.2 (≈16%) |

The 55× figure at 256³ should not be quoted as the speedup. The CPU runs 256³ 68 times slower than 128³, whereas theory predicts only about 8 times.
This difference comes from cache thrashing in the CPU reference code. The reliable speedup is about 4–5.5×.

## 3. Analysis by changing the frequency (DDR fixed at 533 MHz)

| Metric | 100 MHz | 50 MHz | Comment |
|---|---|---|---|
| PL cycles, GEMM 256³ | 1,646,631 | 1,452,176 | Only 12% lower, so most of the time is spent inside the PL, not in a DDR bandwidth bottleneck |
| MLP-Turbo, 100 images | 67.1 ms | 111.4 ms | About 66% of the time depends on the PL; 2.3× faster than the CPU |
| CNN-Turbo, 100 images | 155.8 ms | 205.2 ms | Only about 32% depends on the PL; about 106 ms is CPU-side cost |

Model used for the split: T = T_cpu + T_pl, where T_pl doubles when the PL runs at 50 MHz.

Conclusions:
- The 8×8 array is about 10–16% utilized. The bottleneck is tile loading and DMA in the PL. Ping-pong currently hides only about 14% of the cycles.
  The way to improve is to increase overlap and widen the DMA.
- CNN is slower than the CPU (0.58×) mainly because of software: im2col, cache maintenance, and CSR configuration for many small GEMMs.
  The way to improve is to batch, remove im2col from the CPU, and reduce the number of cache flushes.
- At 50 MHz, the firmware still prints "PL Clock = 100 MHz" because `PERF_CLK_HZ` is a constant in the bitstream.
  In that case the "NPU HW (us)" column must be multiplied by 2.

## 4. Part B on the board (`demo_20261120_135219_board/`)

Results: MLP 99/100, CNN 97/100, bit-exact 100/100.
- Time per image, MLP: NPU 674 µs (PL 605 µs), CPU 1,519 µs, 2.25× faster.
- Time per image, CNN: NPU 1,552 µs (PL 632 µs), CPU 908 µs, 0.58× the CPU.

## 5. Part B: all 10,000 MNIST test images on the board (`demo_20261120_135512_board/`)

| Network | Accuracy | Bit-exact against CPU | NPU / image (median) | CPU / image | Speedup |
|---|---|---|---|---|---|
| MLP 784→100→10 | **97.45%** (9,745) | 10,000/10,000 | 674 µs (PL 605 µs) | 1,520 µs | 2.25× |
| CNN Conv3x8→Pool→FC10 | **97.59%** (9,759) | 10,000/10,000 | 1,552 µs (PL 631 µs) | 910 µs | 0.59× |

- Compared with the host simulation (`demo_20261120_111908_host/`), the board's predictions are identical, with **0/10,000 images differing**,
  across all 4 columns: MLP/CNN, NPU/CPU.
- Times are very stable across the 10,000 images: MLP from 670.5 to 676.9 µs, CNN from 1,541 to 1,562 µs (±0.7% variation).
- The total run time is 72.5 s, including image transfer over JTAG (5 batches, at most 2,048 images per batch).

## 6. Part B: photos of handwriting-style digits (`demo_20261120_135846_board/`)

Test set: 40 JPEG images of 480×640 in `sw/demo/samples_handwritten/`. Each digit 0–9 was generated with 4 handwriting fonts
(Ink Free, Segoe Print, Lucida Handwriting, Segoe Script). The images have bold ink on white paper, uneven lighting,
±12° rotation, blur and added noise. These are synthetic images, not real photos.

| Network | Accuracy | Bit-exact against CPU |
|---|---|---|
| MLP | 37/40 (92.5%) | 40/40 |
| CNN | 37/40 (92.5%) | 40/40 |

The three misrecognized images are the same for both networks:
- `1_segoeprint` and `1_segoescript` are recognized as 2. This "1" has a base serif, a style almost absent from MNIST.
- `0_inkfree` is recognized as 9. The starting stroke has a hook at the top that looks like the tail of a 9.

This is a limitation of a model trained on MNIST, not a hardware error: the NPU is still bit-exact against the CPU on 40/40 images.
The preprocessed images are saved as `pre_*.png`.

## 7. v2 optimization: pipelined DMA + trimmed reads + CNN firmware (`20261120_143908/`, `demo_20261120_143929_board/`)

Changes:
- RTL (bit `17d73d19…`). Added `OPT_DMA_PIPE`: allows up to 4 read bursts to wait for responses at once, and writes C at 1 beat per cycle.
  Added `OPT_TRIM_K`: when reading A/B, only `valid_k*8` bytes are fetched. The two options are enabled with bits 2 and 3 of `EXT_CTRL`.
  Both are off by default, in which case the engine is cycle-for-cycle identical to ABI 1.0.
- Firmware. Reads C in 32 B bursts. Runs max-pool first and then requant: 1,352 requant operations instead of 5,408,
  and the result is still bit-exact because M0 > 0. Requant writes directly into the A buffer of the FC layer.
- Vivado: WNS +0.533 ns, WHS +0.035 ns, 12,744 LUT (up 296), 10,650 FF (up 211), BRAM and DSP unchanged, 0 DRC errors.
- Regression: P4 golden (run in v1 mode), VAL1/VAL2, the subsystem testbench with a matrix of 6 options × 3 shapes
  with random latency and stalls, and 100 MNIST images on the host. All PASS.

GEMM on the board. Both modes were checked bit-exact against the CPU:

| Shape | v1 PL cycles | v2 PL cycles | v2 faster than v1 |
|---|---|---|---|
| 16×16×64 | 2,498 | 1,675 | 1.49× |
| 64×64×64 | 39,909 | 26,854 | 1.49× |
| 128×128×128 | 243,086 | 155,251 | 1.57× |
| 256×256×256 | 1,640,846 | 998,419 | 1.64× (reaches 16.8 MAC/cycle, previously 10.2) |

About the CPU baseline: the new firmware uses an i-k-j loop. The old i-j-k loop is faster for the small shapes
(118 / 1,732 / 13,410 µs) but slow at 256³ (911 ms, i-k-j 254 ms). Taking the better CPU of the two,
NPU v2 is 7.1× / 6.5× / 8.6× / 25× faster. Both CPU baselines are scalar -O2 code without NEON.

MNIST, Turbo run on 100 images:

| | v1 (before) | v2 | Improvement |
|---|---|---|---|
| MLP, 100 images | 67.1 ms | **38.8 ms** | 1.73× (3.95× faster than the CPU) |
| CNN, 100 images | 155.8 ms | **66.3 ms** | 2.35× (1.37× faster than the CPU; previously slower than the CPU) |
| Demo MLP / image | 674 µs (PL 605) | **390 µs** (PL 330) | 1.73× |
| Demo CNN / image | 1,552 µs (PL 631) | **656 µs** (PL 302) | 2.37× |

Accuracy is unchanged: MLP 99/100, CNN 97/100, bit-exact 100/100, IRQ 4/4.
The v1 bitstream for comparison is saved in `reports/soc_100mhz_v1_baseline/`.

### 7b. v2 on all 10,000 MNIST images (`demo_20261120_144217_board/`)

| Network | Accuracy | Bit-exact | NPU / image (v1 → v2) | Versus CPU |
|---|---|---|---|---|
| MLP | 97.45% | 10,000/10,000 | 674 → **391 µs** | 3.89× |
| CNN | 97.59% | 10,000/10,000 | 1,552 → **654 µs** | 1.38× |

Compared with the v1 run (`demo_20261120_135512_board/`), the predictions (MLP/CNN, NPU/CPU) differ on none of the 10,000 images.

## 8. Robustness self-test: error paths, recovery, limits (`selftest_20261120_162450/`): PASSED 185/185

Uses the separate ELF `zedboard_npu_selftest.elf`, run with the same v2 bitstream `17d73d19…`, total time 6.3 s.
Rerun with `scripts\selftest.cmd`. The firmware installs its own data abort handler, so accesses
rejected by the hardware with SLVERR are counted instead of hanging the CPU.

| Group | Content | Result |
|---|---|---|
| G1 Invalid MMIO | 28 accesses: writes to read-only registers, invalid command values, nonexistent offsets, pages 0x3000/0xFFFC, byte writes (WSTRB≠0xF), out-of-order ISO commands | All 28 return SLVERR; NPU state unchanged (43 aborts caught over the whole test) |
| G2 Validation | 19 invalid jobs: M/N/K = 0 or over the limit, 71,680 actions, misaligned addresses, 64-bit overflow, overlapping buffers, outside the DMA window, B_HI≠0, A inside the code region | Error codes 1/2/3/4/9 correct, IRQ_STATUS bit 1 set, JOBS not incremented, no memory writes. A_BROADCAST changes the size of the A region: with the same set of addresses, ABI mode reports error 4 and broadcast mode accepts |
| G3 While BUSY | START while BUSY or DONE is rejected (REJECT=1). Writes to M/A/K while BUSY get SLVERR and the values are unchanged. Changing EXT_CTRL midway does not affect the job | The 256³ job is still bit-exact |
| G4 Soft reset | While IDLE (clears the configuration), while DONE, and mid-job at 4 points in time × 3 modes (v1, TRIM+PIPE, BCAST+TRIM+PIPE) | Always returns to IDLE, HP0 empty, no hanging reads/writes, no writes beyond C, the next job bit-exact |
| G5 Isolation | While IDLE and mid-job at 4 points in time × 3 modes: ISOLATE → ACK (epoch +1) → SOFT_RESET cannot get through → START rejected → RELEASE before RECOVER gets SLVERR → RECOVER (0x7) → START before RELEASE rejected → RELEASE | 13/13 PASS; the job rerun afterwards is bit-exact |
| G6 Limits | 1×1×1, odd shapes (7×9×63, 9×7×65, 13×27×300, 33×17×129), 1×256×1, M=1024, 8×256×4096, 1024×8×4096, 1024×256×64, 1023×255×255, 512×256×640 (exactly 65,536 actions) | Bit-exact in every mode |
| G7 Random | 40 jobs with random shapes and modes and B/C addresses offset by 8 B so that bursts cross the 4 KB boundary | Bit-exact |
| G8 Extreme values | K=4096: A=B=-128 gives +67,108,864; A=-128, B=127 gives -66,584,576 | Bit-exact, the int32 accumulator does not overflow |
| G9 Interrupts | Completion IRQ, error IRQ (driver returns -1), exactly one IRQ per job | 3/3 |

Largest jobs (measured in PL cycles):

| Shape | v1 | v2 (TRIM+PIPE) | v2 faster than v1 |
|---|---|---|---|
| 1024×8×4096 | 27.3 ms | 15.5 ms | 1.76× |
| 1024×256×64 | 25.6 ms | 17.2 ms | 1.49× |
| 1023×255×255 (broadcast) | 66.3 ms | 39.3 ms | 1.68× |
| 512×256×640 (broadcast, 65,536 actions) | 73.1 ms | 42.1 ms | 1.74× |

Behavior worth recording: when isolate lands while the engine is in a stage that does not use the bus (COLLECT/COMPUTE), the abort
completes immediately and the CSR returns to **IDLE**. This case occurred 1/13 times on the board. If the running stage is DMA,
the CSR stays in **QUIESCE** until RECOVER (12/13 times). Both are safe: START is still rejected until RELEASE.
This behavior dates from ABI 1.0, because the controller is unchanged.

Bugs found and fixed along the way:
- A prior run on the VP (`sim/vp`, `zedboard_vp_selftest`, RTL through Verilator with exactly this firmware, 184 tests,
  without the byte-write tests) found that the assertion `SVA_DMA_pipe_ar_stable/w_stable` written for v2 was stricter than the P4
  contract `SVA_04`: it did not allow AR/W to be withdrawn once the gasket had ACKed isolation. The assertion was fixed. This is not a hardware bug,
  because SVA is not synthesized, so the bitstream is unchanged. The regression was rerun and PASSes.
- The first board run (`selftest_20261120_162041/`) had 177/185 PASS. 8 isolate tests in PIPE mode failed because
  the firmware printed to UART for about 4 ms between START and ISOLATE, long enough for the PIPE job to finish first. This was a test bug;
  the print was removed and the rerun got 185/185.
