# P4 — Synthesizable V0 RTL and local verification

The [real CVA6/Cheshire boot suite](soc_boot/README.md) adds the actual shared
fabric/PLIC/CLINT, RV64 startup/trap/ISR/HAL execution, post-fabric DDR queues,
supervised target reset and generation retirement. The RTL `external_fault_i`
input is driven by the target watchdog, latches FAULT_HOLD ownership and never
manufactures isolation ACK. Older generic/host-HAL suites tie it to zero.

`rtl/` contains the actual SystemVerilog CSR block, 64 registered PEs, lane
skew, synchronous A/B/C scratchpads, 32-word collector, AXI DMA, stage controller
and separate hardware isolation guard. `sim/simulator.cpp` is an independent
Verilator bus/memory responder, never a replacement numerical NPU. Expected
packed output/actions come from the independent P3-01 artifacts.

| Block | Contract |
|---|---|
| CSR | ABI1.0/25 registers; complete START snapshot, full-word MMIO, pre-edge read/legality, set-dominant W1C, shape/span/action cap |
| Compute | Signed INT8×INT8→INT32, 8×8 output-stationary, K_TILE64, valid-K, per-lane skew, CE-held SRAM/PE/skew/counters; accumulator retained between chunks |
| Memory | A/B each two 64×64-bit banks in one 128-word memory (bank = address MSB; 64 words when `ENABLE_PINGPONG=0`); C32×64-bit; synchronous read; collector32 sequential writes; portable backend for generic replay, explicit RAMB36E2 backend in platform wrapper (still one RAMB36E2 per scratchpad) |
| DMA | Actual beat-level AXI, ID0, aligned64-bit data, INCR, ≤16 beats, no4KiB crossing; independent AW/W, W-before-AW supported |
| Controller | On-demand tile/chunk stages; offered/accepted ownership, reset drains current burst/stage; no new work after abort; faults hold owner. `ENABLE_PINGPONG=1` (default): COMPUTE of a non-final chunk runs in the background while READ_A/READ_B of the next chunk load the other bank; an aborted/failed load retires only after that compute has finished. `ENABLE_PINGPONG=0`: serialized schedule, cycle-equal to the frozen R1 controller in `reference/` |
| Isolation | Separate supervisor window; two qualified fabric/reset/suppression samples; read/AW outstanding counters; hardware ACK before local reset/release |

The generic verification wrapper supports uint64 addresses and programmable
RAM allowlists/physical width for adversarial tests. The selected Cheshire
integration fixes48 address bits and the allowlist in
[the platform profile](../platform/cheshire_v0/README.md); external high bits
must be rejected before port narrowing. Global reset is a platform input:
assertion checks are disabled for global reset, never for soft reset. A physical
wrapper must isolate/reset the response domain before resetting a live source.

```bash
python p4/run_verification.py --run
python p4/run_verification.py --check
python -O p4/run_verification.py --check
```

The runner compiles with Verilator `--assert --coverage`, replays all20 GEMM
vectors and21 CSR request checkpoints, then exercises AW/W orders, page/stall/CE,
retained-offer reset, reset in each stage, read/write response errors, malformed
RLAST/FAULT_HOLD and supervisor recovery. Before the replay it builds
`tb/npu_controller_tb.sv`, which compares the controller with `ENABLE_PINGPONG=0`
against `reference/npu_controller_r1.sv` on every cycle and checks bank selection,
retire-after-drain and abort behaviour of the ping-pong schedule. Nine unittest groups run normal/-O
(many actual RTL subcases). Logs, per-execution traces, UTC/optimization/source
hashes and merged coverage data are in `reports/`. Yosys `check -assert` after
process/memory lowering establishes generic synthesizability, not mapped timing.

The12 P2-05 assertion obligation groups and the ping-pong group SVA-13 are implemented across
`assertions/npu_assertions.sv` and local engine assertions; see
[assertion mapping](ASSERTION_MAPPING.md). Simulation is bounded evidence,
not a formal proof of every input sequence. Safety checks do not impose finite
completion against a permanently unready target. Physical isolation, full
Cheshire elaboration, CVA6 boot/cache/IRQ, SRAM primitive mapping, post-route
timing and FPGA measurements remain separate gates. The new
[HAL-driven platform suite](platform_integration/README.md) implements the
actual isolation/suppression boundary, DDR commit fence, mapped SRAM and real
PLIC source 58. Its verification record is separate from the original 70-run
generic regression; neither record implies a booted CVA6 or board sign-off.
