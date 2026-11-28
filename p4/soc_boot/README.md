# Real CVA6 / Cheshire bare-metal NPU integration

This suite instantiates the actual pinned `cheshire_soc` and CVA6 RTL, its AXI
crossbar, MMIO bridge, internal 64-source PLIC and CLINT. It boots an RV64 ELF
image compiled from `platform/cheshire_v0/firmware/crt0.S`, `main.c`, linker
script, actual `npu_hal.c` and independent C11 quantized CPU operators.
The C++ harness supplies memory array storage and observes retired instructions;
it does not interpret RISC-V instructions or perform any NPU arithmetic.

Simulation selects direct entry at `0x80000000`, bypassing the optional LLC and
boot ROM. UART/I2C/SPI/GPIO/bus-error peripherals are disabled; private CVA6
caches and the patched PMA carve-out are enabled. This is an actual Cheshire
simulation configuration, not a production boot-ROM or full FPGA BSP acceptance.
Code/BSS/noinit lie below `0x80100000`, immutable inputs at `0x80100000`, stack
below `0x80400000`; the linker reserves the entire uncached 4 MiB DMA interval.
No-init tensor buffers are always fully produced before comparison/use.

M-mode `mtvec` saves/restores integer caller registers, checks `mcause=MEIP`,
claims PLIC source 58, calls actual HAL IRQ/W1C, completes the PLIC and executes
`mret`. The wait loop uses `wfi` with the standard local-enable/global-mask
sequence to avoid a lost wake-up. Actual retirement counts distinguish exact
`fence iorw,iorw` encoding, WFI and MRET. Firmware compares every intermediate
byte/word against preloaded independent golden tensors; expected bytes are
used solely by the comparator. Static weights are prepacked artifacts; firmware
packs dynamic A, programs jobs, unpacks C and runs C11 post-processing itself.

## DDR queues and target reset

`npu_ddr_queued_target.sv` sits after the real shared fabric. It contains four
burst slots plus three elastic beat stages; B is generated after the final
array retirement, not enqueue. Retirement updates the C++ backing array only
on the actual RTL handshake. NPU request ID 0 acquires master prefix 8 at this
three-master crossbar. Queue entries retain their admission epoch. Old entries
are cancelled at the physical retirement gate after target reset, while terminal
AXI errors retire the fabric's old routing state. Unrelated CPU traffic remains
available. W-before-AW cannot authorize ACK: the actual gasket remains owned
until the complete AW/W/B frame is retired.

Supervisor extension `0x03011014`: full-word write 1 requests target reset while
isolated; read bit 0 is reset active, bit 1 reset complete. A hardware 4,096-cycle
NPU target watchdog also requests FAULT_HOLD/isolation, because CPU code fetch
can itself be blocked by a hung shared DDR target. Isolation starts a controlled
target reset and epoch retirement. **Timeout never proves safety or produces
ACK**: repeated target-idle plus gasket-idle observations and actual receiver
reset qualify ACK. The core retains its owner in HOLD until RECOVER. Firmware
still executes REQUEST/RECOVER/RECOVER_ACK/RELEASE using the existing HAL.

The replay injection port represents a tagged response still inside the trusted
controller generation domain. Retired generations are discarded even while new
ID=0 work runs. A malicious responder attached *after* this trusted epoch guard
cannot be distinguished using fixed ID 0; this is not a proof against arbitrary
Byzantine fabric hardware or a physical DDR reset implementation.

`replay_guard_tb.sv` also exercises positive controls through the actual R/B
outputs for both current generations, independent R/B backpressure, a real read
queued behind the injection and rejection of old replay while new traffic runs.
Read epoch metadata is captured at AR admission, not reconstructed at response.
`target_reset_tb.sv` verifies two consecutive isolation episodes with a held
request, a hung target, clean qualification and no repeated reset inside an
episode. Automatic reset is re-armed on every RELEASE, not just at power-on.

Direct NPU/DDR/reset SVA stays enabled. Upstream `common_cells` assertion macros
use `ASSERTS_OFF` because Verilator 5.032 cannot parse their `throughout`/temporal
constructs; upstream FPU disjoint-array driver warnings use `-Wno-BLKANDNBLK`.
No claim is made that those upstream assertions were verified. Yosys induction
proves the tagged NPU retirement gate and reset authority with payload abstraction;
the complete firmware/queue/recovery path is exercised in simulation.

## Reproduction in native WSL

```bash
python3 tools/soc_milestone/prepare.py
python3 platform/cheshire_v0/verify_platform.py
python3 p4/soc_boot/run_verification.py --run
python3 p4/soc_boot/run_verification.py --check
python3 -O p4/soc_boot/run_verification.py --check
```

Preparation applies both overlays to the actual pinned source tree and native
build checkout, then resolves Bender.lock and required cache/FPU submodules.
Records include source/native dependency hashes, compiler invocations, actual
CPU counters, logs and optimization. Both modes run 20 relocated golden jobs,
seven HAL rejection cases, two permanent-target reset/recovery scenarios and
all 100 held-out trained examples/model with every intermediate comparison.

The 100 MHz target has an explicit 10 ns constraint. Yosys `synth_xilinx -family
xcup` provides cell estimates, including NPU's three RAMB36E2; they are not
Vivado placed utilization. The installed Windows Vivado is invoked through WSL
interop but currently lacks the `xcvu9p` device family, so VCU118 route/timing is
BLOCKED. Install the Virtex UltraScale+ device support and rerun
`python3 tools/soc_milestone/run_vivado.py`; no substitute FPGA is used.

Cycle and bus-beat bandwidth observations include real CPU instructions,
firmware/ISR, interconnect and the stated DDR model. They are simulation metrics,
not a measurement of physical DDR bandwidth or FPGA inference latency.
