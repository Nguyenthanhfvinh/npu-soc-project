# HAL-driven Cheshire boundary verification

This suite drives the actual C11 `npu_hal` callbacks into Verilated physical
MMIO addresses. The production NPU CSR/FSM/DMA/PEs and technology SRAM wrappers
execute each job; there is no C++ numerical NPU or replacement PLIC.

The pinned upstream OpenTitan/PULP PLIC is generated with **64 sources and two
contexts**. The old Cheshire configuration had 58 sources (indices 0..57),
which cannot carry NPU source 58. Apply `plic_64_sources.patch` and regenerate
PLIC in a board build. Priority/enable/threshold, claim 58, NPU W1C and PLIC
complete all travel over the physical MMIO bridge. The host waits for the
device level to traverse the PLIC synchronizer before completing the claim.

## Hardware boundary and proof scope

`npu_platform_wrapper.sv` fixes CSR `0x03010000`, isolation `0x03011000`, AXI
48-bit address/64-bit data/2-bit ID=0 and uncached DMA `[0x80400000,0x80800000)`.
AXI INCR/SIZE3, USER/cache/protection/QoS defaults and synchronized reset
deassertion are explicit. `npu_axi_isolation.sv` buffers the complete write
burst before fabric exposure, preserves independent AW/W handshakes and drains
every already-exposed frame. Missing LAST retains ownership until an actual
tail terminator is received; a permanent stall never unlocks through timeout.

`npu_ddr_commit_fence.sv` must sit **at the NPU write ingress to DDR, after all
fabric queues**. Its commit handshake is the backing-memory visibility point,
not an AXI B response. The wrapper derives qualified ACK from both boundary
retirement and the actual endpoint fence. Software cannot set proof pins.
An epoch advances only after that empty boundary is acknowledged. Late R/B
frames while isolated are consumed and suppressed. This does not add an AXI
epoch tag: fixed ID 0 cannot distinguish a Byzantine old response deliberately
replayed inside a future legitimate response frame. The fabric must honor
frame retirement. A board DDR controller must supply the same commit guarantee;
simulated endpoint proof does not establish that a physical controller does so.

Executable SVA checks ACK/commit exclusion, retired epochs, request/payload
stability, byte-enable/CE behavior and qualified recovery. A composed Yosys SAT
proof covers 40 clocks with arbitrary AW/W ordering, burst lengths 1..16,
commit stalls and early B; constant payload abstraction removes irrelevant RAM
bits. This is bounded safety, not unbounded formal/liveness sign-off.

## SRAM technology mapping

Production A/B/C instantiate three Xilinx UltraScale+ RAMB36E2 primitives,
72-bit SDP mode (64 payload bits), unregistered output, one enabled read edge,
eight byte write masks and no storage reset. With the ping-pong schedule the A and B
primitives hold two 64-word banks (128 of 512 words, bank = address MSB). Reset invalidates ownership and
visible responses. Yosys checks the real primitive hierarchy and counts three
instances; the testbench adds a fourth for independent mask/CE/read tests.
This is technology mapping, not place-route/timing validation.

The complete pinned Xilinx UNISIM model is preserved in `platform/.../vendor`.
`unisim_compat.py` generates a deterministic simulation copy which lowers only
Z-sensitive input pull defaults and `tri0` startup to binary-driven wires.
All primitive inputs are explicitly driven 0/1. Memory, collision and timing
logic remain vendor code. `UNISIM_COMPAT.json` records input/output hashes and
transformation counts; floating primitive inputs are unsupported in this copy.

## Native WSL execution

Run from the project root, with GCC/G++, Verilator 5.032 and Yosys 0.52:

```bash
python3 p4/platform_integration/run_verification.py --run
python3 p4/platform_integration/run_verification.py --check
python3 -O p4/platform_integration/run_verification.py --check
```

The runner builds C11 HAL and an asserted Verilated shared library in native
Linux storage. Both Python modes replay all 20 relocated P3-01 vectors, seven
HAL rejection cases, two hardware fault/recovery scenarios, and the complete
P3-04 held-out subset (100 MLP + 100 CNN networks, 400 actual GEMM jobs/mode).
Every intermediate tensor is compared to independent trained golden results;
CPU operators are the independent compiled C11 path. The exact-cap fixture
128x256x2688 is rejected: each A/B span is 11,010,048 bytes, exceeding 4 MiB,
even after relocation. Source/UTC/optimization/log hashes are recorded.

No full Cheshire elaboration/boot, CVA6 execution, DDR silicon behavior,
cache coherence, post-route timing or FPGA results are claimed.
