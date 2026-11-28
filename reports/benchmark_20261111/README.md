# CPU-only vs. NPU benchmark on the CVA6/Cheshire RTL simulator

This is the historical 15 November IRQ/base/fast experiment. For the current
desktop app with real MNIST images, 3 repetitions and polling firmware, use the
[18–19 November real-data report](../benchmark_real_mnist/README.md).
The two experiments have different firmware and measurement paths; do not combine
their speedups or substitute HAL-submit-to-ISR speedup for whole-network speedup.

`run_benchmark.py` (WSL/Linux) builds `bench_main.c` with `riscv64-unknown-elf-gcc -O2`, runs it on
the Verilator model of Cheshire + CVA6 + NPU, and writes `benchmark_results.json` plus one log per
case. Every case checks NPU results bit-exactly against the CPU path and the Python golden model.
All cycles are simulated `mcycle` at a modelled 100 MHz; they are not board or silicon measurements.

| File | RTL | Run (UTC) |
| --- | --- | --- |
| `benchmark_results.json` | R2: ping-pong schedule (`ENABLE_PINGPONG = 1`) | 2026-11-15 09:44–10:09 |
| `benchmark_results_r1_serialized.json` | R1: serialized stages | 2026-11-14 18:24–18:37 |
| `benchmark_results_20261114_unfenced_superseded.json` | R1, before the measurement fix | superseded |

## What each number means

| Field | Interval |
| --- | --- |
| `pack_a_cycles` | CPU packs A into the uncached DMA window (byte-wise reference code) |
| `npu_hw_cycles` | HAL submit → NPU job → IRQ → ISR return. Includes HAL validation, MMIO, PLIC and WFI, so it is an upper bound of the accelerator time |
| `unpack_c_cycles` | CPU reads packed C from the uncached window into a row-major INT32 array |
| `npu_e2e_cycles` | pack + hw + unpack |
| `fast_*` | Same job with the optimised 64-bit pack/unpack routines; `fast_npu_hw_cycles` is the second, identical NPU submit |
| `cpu_only_cycles` | Scalar C triple loop on cached memory (`-O2`, rv64imac); not a SIMD- or cache-blocked CPU kernel |

## Measurement fix (2026-11-15)

Every phase boundary executes `fence iorw, iorw` before reading `mcycle`, and the perf words are
zeroed at boot. On this CVA6 configuration FENCE writes back dirty D-cache lines; without the fence
at the boundary, the dirty data left by one phase (for example the INT32 output array written by
`unpack_c`) was written back by the HAL's FENCE before START of the *next* NPU submit and was
charged to that NPU phase. On R1 the second submit of cnn_conv1 measured 421 566 cycles before the
fix and 65 944 after it (first submit: 66 421). The superseded file also contained uninitialised
perf words (`0xCDCD…`).

## Results (R2, ping-pong)

| Case | MACs | CPU-only | NPU hw R1 | NPU hw R2 | R2 vs R1 | MAC/cycle (PE use) | HW speedup | Base e2e | Fast e2e |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| mlp_fc1 1×100×784 | 78 400 | 891 179 | 88 585 | 76 105 | −14.1 % | 1.03 (1.6 %) | 11.71× | 1.75× | 3.55× |
| mlp_fc2 1×10×100 | 1 000 | 13 041 | 14 206 | 14 046 | −1.1 % | 0.07 (0.1 %) | 0.93× | 0.54× | 0.38× |
| cnn_conv1 676×8×9 | 48 672 | 622 853 | 66 421 | 66 421 | 0 % | 0.73 (1.1 %) | 9.38× | 0.84× | 1.05× |
| cnn_fc 1×10×1352 | 13 520 | 170 285 | 31 630 | 28 270 | −10.6 % | 0.48 (0.8 %) | 6.02× | 1.57× | 0.70× |
| tile 8×8×64 | 4 096 | 50 136 | 12 716 | 12 716 | 0 % | 0.32 (0.5 %) | 3.94× | 1.67× | 1.52× |
| square 16×16×256 | 65 536 | 723 642 | 20 041 | 19 081 | −4.8 % | 3.44 (5.4 %) | 37.93× | 5.38× | 7.03× |
| square 32×32×256 | 262 144 | 2 762 730 | 44 117 | 40 277 | −8.7 % | 6.51 (10.2 %) | 68.59× | 6.89× | 12.58× |
| square 64×64×64 | 262 144 | 2 721 341 | 56 501 | 56 501 | 0 % | 4.64 (7.3 %) | 48.16× | 4.10× | 6.34× |

| Network (image 0) | CPU-only | NPU base | NPU fast | NPU hw R1 → R2 | Base speedup | Fast speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MLP 784→100→10 | 913 631 | 563 334 | 285 546 | 102 345 → 89 705 | 1.62× | 3.20× |
| CNN conv3×3×8 → pool → FC10 | 2 545 017 | 2 536 480 | 748 606 | 97 608 → 94 248 | 1.00× | 3.40× |

## Findings

- Ping-pong shortens the NPU phase by 5–14 % when a tile has several K chunks and changes nothing
  for single-chunk jobs (conv layer, 8×8×64, 64×64×64). The gain is smaller than at the RTL
  testbench (15–34 %) because on the SoC a 16-beat read burst costs about 45 cycles, so READ_A +
  READ_B dominate each chunk and COMPUTE (79 cycles) is the smaller part that is now hidden.
- A job costs about 12 000 cycles even when the hardware work is tiny (tile 8×8×64: 12 716 cycles
  for 5 stages). HAL checks, MMIO, PLIC and the interrupt path dominate small jobs; an NPU-internal
  START→DONE cycle counter would separate hardware time from this overhead.
- The PE array reaches at most 10.2 % utilisation (6.5 of 64 MAC/cycle). The DMA keeps one burst
  of at most 16 beats in flight, re-reads A for every N tile and B for every M tile, and issues one
  write beat every three cycles. Longer or pipelined read bursts are the next lever.
- End to end, CPU work on uncached memory dominates: packing A and unpacking C cost more than the
  NPU phase in every case except mlp_fc2, and for the CNN conv layer the base NPU path is slower
  than the CPU.
- `pack_a_fast` helps when M ≥ 8 or N is large (fc1, conv1, square cases) but is slower than the
  reference pack for M = 1 with few N tiles (fc2, cnn_fc).
- The CPU baseline is a plain scalar loop; speedups against an optimised CPU kernel would be lower.

## Re-run

```sh
python3 reports/benchmark_20261111/run_benchmark.py     # WSL, ~15 min; needs the Cheshire sim build
```
