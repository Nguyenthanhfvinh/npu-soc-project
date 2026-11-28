# Selected Cheshire/CVA6 NPU baseline

Both overlays are now applied to the pinned Cheshire tree and native build
checkout. [The CPU boot suite](../../p4/soc_boot/README.md) executes real RV64
firmware, M-mode PLIC ISR and C11 operators on actual CVA6/Cheshire RTL. Its
simulation configuration bypasses optional LLC/boot ROM; physical DDR and FPGA
acceptance remain separate. The earlier host-HAL evidence below is retained
as a distinct gate, not a substitute for CPU execution.

This is an integration contract and source overlay, not a claim that Cheshire
has booted with the NPU. See `profile.json` and the P2-05 decision register.
Apply `cache_uncached_dma.patch` to an isolated checkout at the pinned revision
and select `cheshire_npu_cfg_pkg::npu_cfg()`. The patch is required: `fence` alone
does not clean or invalidate cache lines. Reserve `[0x80400000,0x80800000)` from
the linker heap/stack and allocator. Code/stack must fit the cached region.

NPU CSR is `0x03010000`, supervisor isolation control is `0x03011000` (separate
256-byte windows). Core ABI remains 1.0/25 registers. DMA addresses are checked
at 48 bits before physical narrowing. AXI master ID=0 (2 bits), USER=0 (2 bits),
INCR/SIZE3, ≤16 beats, one outstanding burst; AW/W independent. Common clock is
100 MHz; no asynchronous CDC adapter is selected. Global reset asserts
asynchronously and deasserts through two synchronizer stages. Soft reset never
resets a live AXI source.

`intr_ext_i[0]` is PLIC source 58, machine hart-0 context 0. Apply
`plic_64_sources.patch` and regenerate the pinned upstream PLIC with 64 sources
and two contexts; the original 58-source configuration only supports 0..57.
The actual generated PLIC is exercised in the HAL-driven RTL suite. CLINT base
`0x02040000`, PLIC `0x04000000`. BSP sets priority, enable and threshold, claims,
captures NPU ERROR_CODE, acknowledges only observed W1C bits, then completes the
PLIC claim. Supervisor ACK is hardware-only; software cannot create proof by
writing a boolean. See [isolation protocol](ISOLATION_PROTOCOL.md). A stuck
target needs reset/isolation at the response domain beyond graceful drain.

`npu_hal.c/.h` implement MMIO, validation, polling, timeout buffer retention,
W1C IRQ acknowledgement, soft reset and supervised recovery. Direct MMIO emits
RV64 `fence iorw,iorw`; cross-compilation does not prove execution on CVA6.
Caller provides a single-owner lock and retains buffers until safe completion.

The [platform wrapper suite](../../p4/platform_integration/README.md) connects
the HAL to actual RTL/PLIC and explicitly mapped SRAM, including a DDR-ingress
commit fence and response suppression. Its simulated commit point must be
implemented by the board memory controller before physical isolation can be
accepted. 100 MHz XDC is a target; full Cheshire elaboration/boot, external
DRAM build and timing/board measurements retain separate acceptance gates.

Primary sources: [pinned Cheshire](https://github.com/pulp-platform/cheshire/tree/292d2c091ffed3e194b0f437b5b3460813905e26),
[pinned AXI isolation](https://github.com/pulp-platform/axi/blob/78831b6feba265d5ee2683bbf42b4150f8a35c43/src/axi_isolate.sv).
