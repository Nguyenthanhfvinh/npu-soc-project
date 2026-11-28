# P2-01 verification record

Environment: Windows, Python 3.12.10, GCC 16.1.0 (host C11); standard-library Python only. The regression logs record the actual execution output. References are loaded from the installed sibling P1 packages; no source packages are copied or replaced.

| Gate | Evidence |
|---|---|
| Register ABI/reset consistency | All 25 reset readbacks; P1-04 offset/limit/error comparison; generated JSON-to-header/table byte checks and CLI `--check` |
| Bus access semantics | Aligned/decode errors, RO writes, all 15 invalid strobe values, reserved bits, W1P and nonzero CSR mapping |
| Lifecycle/software contract | Atomic START snapshot, config rejection, terminal acknowledgement, second job, IRQ masking, count wrap and exact 65,536-action limit |
| Concurrent edge rules | W1C vs DONE/ERROR, START vs final completion, pre-edge readback, bus error vs completion, enable vs error, reset priority |
| Fault/reset behavior | QUIESCE drain event, no ghost DONE, malformed simulator events before mutation, P1-03 bridge failure/reset cases |
| Platform DMA guard | Entire buffer span checked in RAM region; narrow-address rejection; accepted address above 4GiB under 64-bit region |
| Internal descriptor contract | M/N/K tails, stage wire widths, zero sentinel encoding, exactly one clear per tile, mutated address/size/index rejected |
| Numeric/data integration | Installed DDR bridge compares golden packed C for 1x10x1352, 17x19x65 and full CNN 676x8x9; input buffers preserved |
| Software header | GCC `-std=c11 -Wall -Wextra -Werror -pedantic`, static ABI assertions and host array MMIO address helpers |

Both normal and `-O` regressions: **28 tests, OK, zero skips**. The C smoke test is included in each count. The array used by the C smoke test is ordinary host RAM: it validates header compilation and helper addressing, not device access semantics or RISC-V fences.

The schema/header check is reproducible with `python generate_abi.py --check`. Normal/optimized tests use `python [-O] -m unittest discover -s tests -v` from this folder. `SHA256SUMS.txt` covers package files except itself, bytecode and caches. Test logs include runner elapsed time and need not be byte-identical on regeneration.

Unverified: RTL implementation of these interfaces, Regbus/AXI signal timing, cmd/done backpressure, physical memory/controller behavior, real reset isolation, RISC-V compilation/execution, IRQ routing, cache maintenance and FPGA performance. Python direct `.write()`/`.complete()` APIs used by cross-stage tests are internal behavioral helpers; bus error and edge-order assertions specifically exercise `.cycle()`.
