# CVA6 CPU versus CPU + NPU

Measured on the real CVA6/Cheshire RTL with a 100 MHz model clock. Not a board measurement.

B is a static weight matrix, prepacked offline. The NPU figure includes pack A, HAL/CSR, DMA, compute, polling and unpack C.
The CPU uses scalar C GEMM compiled with GCC -O2, with caches enabled. Each sample boots fresh; the golden check is outside the measured region.

| M × N × K | CPU cycles | CPU+NPU cycles | Speedup | Pack A | NPU + driver | Unpack |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 100 × 784 | 1,004,448 | 491,132 | 2.045× | 408,063 | 73,350 | 9,719 |
| 1 × 10 × 100 | 13,937 | 27,287 | 0.511× | 14,744 | 11,268 | 1,275 |
| 676 × 8 × 9 | 985,191 | 720,042 | 1.368× | 131,950 | 63,632 | 524,460 |
| 1 × 10 × 1352 | 166,747 | 191,729 | 0.870× | 164,926 | 25,528 | 1,275 |

3 runs/mode/case, bit-exact against the independent Python golden reference. Speedup = CPU cycles / CPU+NPU cycles.
1 cycle = 10 ns at the assumed clock. This comparison is for GEMM; it is not the whole-network MLP/CNN speedup.
The NPU uses polling, so the CPU instruction count does not represent CPU offload with IRQ/WFI. Firmware startup and weight prepacking are outside the measured region; caches are not warmed before measurement.
