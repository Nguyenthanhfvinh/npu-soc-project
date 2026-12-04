# CVA6 CPU versus CPU + NPU

Measured on the real CVA6/Cheshire RTL with a 100 MHz model clock. Not a board measurement.

B is a static weight matrix, prepacked offline. The NPU figure includes pack A, HAL/CSR, DMA, compute, polling and unpack C.
The CPU uses scalar C GEMM compiled with GCC -O2, with caches enabled. Each sample boots fresh; the golden check is outside the measured region.

| M × N × K | CPU cycles | CPU+NPU cycles | Speedup | Pack A | NPU + driver | Unpack |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 8 × 64 | 7,942 | 17,616 | 0.451× | 7,020 | 9,411 | 1,185 |
| 8 × 8 × 64 | 52,456 | 25,915 | 2.024× | 9,863 | 9,411 | 6,641 |
| 13 × 10 × 65 | 106,380 | 53,836 | 1.976× | 27,660 | 13,045 | 13,131 |
| 16 × 16 × 128 | 386,631 | 81,548 | 4.741× | 43,206 | 13,293 | 25,049 |
| 32 × 32 × 128 | 1,533,917 | 244,641 | 6.270× | 119,627 | 26,871 | 98,143 |

2 runs/mode/case, bit-exact against the independent Python golden reference. Speedup = CPU cycles / CPU+NPU cycles.
1 cycle = 10 ns at the assumed clock. This comparison is for GEMM; it is not the whole-network MLP/CNN speedup.
The NPU uses polling, so the CPU instruction count does not represent CPU offload with IRQ/WFI. Firmware startup and weight prepacking are outside the measured region; caches are not warmed before measurement.
