# ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform (`fpga/zedboard/sim/vp`)

A Virtual Platform (VP) in **C++17 / SystemC / TLM-2.0** combined with **Verilator `--sc` RTL Co-Simulation**, using the **SystemC already installed on the machine** directly (`/opt/systemc-2.3.4` by default, and fully compatible with `SystemC 3.0.2` at `/usr/lib/x86_64-linux-gnu/libsystemc-3.0.2.so`).

The core goal of this Virtual Platform is to **comprehensively verify the real bare-metal ARM Cortex-A9 software (`zedboard_npu_driver.c` + `zedboard_mnist_app.c`), the MMIO register map, ScuGIC interrupts, the `S_AXI_HP0` AFI FIFO queue, the Isolation protocol and the JTAG Mailbox before plugging in the physical ZedBoard (pre-bring-up)**, **without modifying any original RTL or C firmware file** (preserving 100% of the SHA-256 hashes in `fpga/zedboard/reports/verification.json`).

---

## 1. Why is this SystemC Virtual Platform needed before bring-up on the board?

In the old host emulation branch (`#ifdef ZEDBOARD_HOST_EMULATION` of `zedboard_npu_driver.c`), the program only ran a plain C loop over the `g_sim_ddr` array and **skipped the entire real hardware driver (`#else`, lines 153–590)**.

With this **ZedBoard SystemC Virtual Platform**:
- All of the real hardware source code in the `#else` branch of [`zedboard_npu_driver.c`](../../sw/zedboard_npu_driver.c) and [`zedboard_mnist_app.c`](../../sw/zedboard_mnist_app.c) is compiled directly (without enabling `ZEDBOARD_HOST_EMULATION`).
- Every `mmio_wr32(addr, val)` / `mmio_rd32(addr)` register read/write and every ARMv7-A assembly instruction (`wfi`, `cpsid i`, `cpsie i`, `dsb sy`, `isb sy`) of the firmware goes through the **TLM-2.0 Initiator port (`M_AXI_GP0`)** of the `ArmCortexA9Initiator` model (`SC_THREAD`) to the **`ZynqAxiInterconnect` bus** and the Zynq-7020 SystemC peripheral blocks.
- Supports **2 PL NPU simulation engines** on the same SystemC Zynq-7020 PS platform:
  1. **Engine A (`--engine=tlm`) — SystemC/TLM-2.0 Cycle-Faithful Subsystem:** High-speed simulation (< 0.5 seconds for all 7 hardware diagnostic tests + 4 GEMM benchmark sizes up to `256×256×256` + 100 MNIST images MLP `99/100` & CNN `97/100` in all 3 modes CPU / NPU-Std / NPU-Turbo + GIC SPI 61 `WFI` interrupt).
  2. **Engine B (`--engine=rtl`) — Cycle-Accurate SystemC + Verilator `--sc` RTL Co-Simulation:** Directly wraps all 14 synthesizable RTL modules ([`zedboard_npu_subsys.sv`](../../rtl/zedboard_npu_subsys.sv)) together with **132 SystemVerilog Assertions (SVA)** into an `sc_module` (`Vzedboard_npu_subsys`), connected to the TLM-2.0 bus through `AXI4-Lite` and `64-bit AXI4 S_AXI_HP0` bridges, accurate to every 100 MHz clock cycle (`10 ns`).

---

## 2. SystemC Virtual Platform Architecture & Zynq-7020 Address Map

```mermaid
flowchart LR
    subgraph PS["SystemC Zynq-7020 PS Virtual Platform"]
        CPU["ArmCortexA9Initiator (SC_THREAD)\nRuns UNMODIFIED Bare-Metal Firmware:\nzedboard_npu_driver.c (#else HW path)\n+ zedboard_mnist_app.c"]
        BUS["ZynqAxiInterconnect\n(TLM-2.0 Address Decoder)"]
        UART["ZynqUart1Target\n0xE000_1000 (50 MHz -> 115207 Bd 8N1)"]
        GTIM["ZynqGlobalTimerTarget\n0xF8F0_0200 (333.333 MHz PERIPHCLK)"]
        GIC["ZynqScuGicTarget\nGICC 0xF8F0_0100 / GICD 0xF8F0_1000\nSPI ID 61 Active-HIGH Level"]
        AFI["ZynqSlcrAfiTarget\nSLCR 0xF800_0240 (FPGA0_OUT_RST)\nAFI_HP0 0xF800_8020 / 0xF800_8024"]
        DDR["ZynqDdr3Target (16 MiB DMA + DMI)\n0x1000_0000 .. 0x10FF_FFFF\n+ XSDB JTAG Mailbox @ 0x10FF_FF00"]
    end
    subgraph PL["SystemC PL NPU Subsystem @ 100 MHz (0x43C0_0000)"]
        NPU["Selectable Engine:\n• Engine A (--engine=tlm): ZedboardNpuTlmSubsys\n• Engine B (--engine=rtl): ZedboardNpuRtlSubsys\n  (Verilator --sc Vzedboard_npu_subsys + 132 SVAs)"]
    end
    CPU -->|"TLM-2.0 b_transport (MMIO)"| BUS
    BUS -->|"0xE000_1000"| UART
    BUS -->|"0xF8F0_0200"| GTIM
    BUS -->|"0xF8F0_0100 / 0xF8F0_1000"| GIC
    BUS -->|"0xF800_0240 / 0xF800_8020"| AFI
    BUS -->|"0x43C0_0000 .. 0x43C0_2FFF"| NPU
    NPU -->|"S_AXI_HP0 64-bit DMA (<=128 B, 4K split)"| DDR
    DDR -.->|"Write Burst Occupancy"| AFI
    NPU -->|"sc_signal<bool> irq_f2p_61"| GIC
    GIC -.->|"irq_asserted_ev (WFI wakeup)"| CPU
```

---

## 3. Three Pre-Bring-Up Verification Phases on the Virtual Platform

1. **Phase 1 — 7 Board-Level Hardware Protocol Diagnostics (`[PRE-BRING-UP PHASE 1]`):**
   - **Diag 1 (PS7 UART1 / Global Timer / GP0 IDs):** Checks that the driver initializes the UART1 baud divider correctly (`BAUDGEN=62, BAUDDIV=6` → `115,207 Hz`, `0` bytes transmitted before `TXEN` is enabled), that the 64-bit Global Timer counter increases monotonically at `333.333 MHz`, and that the 3 hardware identifiers are read correctly over `M_AXI_GP0` (`NPU0 = 0x4E505530`, `ABI = 0x00010000`, `ZED1 = 0x5A454431`, `CLK_HZ = 100 MHz`).
   - **Diag 2 (`VAL1 → VAL2` Validation Pipeline & `OPT_A_BROADCAST` Memory Region):** Checks detection of the errors `BAD_DIM (-1)`, `UNALIGNED (-2)`, `ADDRESS_OVERLAP (-4)` when `OPT_A_BROADCAST=0`, acceptance as valid (`0`) when buffer `B` is placed immediately after `MT*Q*512` bytes in `OPT_A_BROADCAST=1` mode, and catching `OUT_OF_WINDOW (-9)` when an address lies outside `0x1000_0000..0x10FF_FFFF`.
   - **Diag 3 (Isolation Supervisor `0x43C0_1000`):** Checks the hardware isolation cycle `REQUEST (1) → RESET (2) → RELEASE (4)`, the `EPOCH` increment, and the return of `STATUS` to `IDLE (16)`.
   - **Diag 4 (`S_AXI_HP0` AFI FIFO Write Queue Drain & `SLCR` Reset Flag):** Checks that `drain_hp0_wbufs()` waits for both `AFI_WRDATAFIFO_LEVEL (0xF8008020[7:0])` and `AFI_WRDEBUG.OutWriteCommands (0xF8008024[4:1])` to drain to `0`, and checks that fault injection `SLCR.FPGA_RST_CTRL[0] = 1` returns the correct error code `-111`.
   - **Diag 5 (GEMM `3×20×140` Multi-Tile/Multi-Chunk & 100 MHz Performance Counters):** Bit-exact match and exact per-cycle match with the RTL testbench (`total=2019, comp=573, dma_rd=1224, dma_wr=108, ovl=414` cycles) in both Standard and `OPT_A_BROADCAST=1` modes.
   - **Diag 6 (ScuGIC SPI ID 61 `WFI` Interrupt & `W1C` Clear before `EOIR`):** Checks the configuration of `GICD_ICFGR3` (level high `0b01`), `IPRIORITYR (0xA0)`, `ITARGETSR (CPU0)`, the `WFI` wakeup, reading `GICC_IAR (61)`, the `W1C` clear of the `NPU_REG_IRQ_STATUS` register together with a `M_AXI_GP0` bus-flushing read **before** writing `GICC_EOIR (61)` (`PrematureEOIR = 0`).
   - **Diag 7 (64-bit `S_AXI_HP0` DMA 4 KiB Boundary & Cache Attributes):** Checks for `0` 4 KiB boundary violations and confirms `AWCACHE = 4'b0010` (`Normal Non-Cacheable Non-Bufferable`), `ARCACHE = 4'b0011`.
2. **Phase 2 — Running the Real Firmware (`zedboard_mnist_app.c` + `zedboard_npu_driver.c`):**
   - Pure GEMM benchmark (`16×16×64` .. `256×256×256`) and inference on **100 trained MNIST images** with MLP (`99/100`) & CNN (`97/100`) with **0 bit-exact mismatches** between CPU Scalar, NPU Standard ABI 1.0 and NPU Turbo (`OPT_A_BROADCAST=1`), plus a check of 4 GIC SPI 61 interrupts in `WFI` mode.
3. **Phase 3 — Simulating the XSDB JTAG Mailbox Reader (`mrd 0x10FFFF00 14`) & the State of the 8 LEDs (`LD0..LD7`):**
   - Outputs a table of 14 32-bit memory words at `0x10FF_FF00`, identical to the `mrd 0x10FFFF00 14` command in [`program_zedboard.tcl`](../../sw/program_zedboard.tcl), together with the state of the 8 LEDs (`LD0..LD7`).

---

## 4. How to Run on Windows & WSL

### Option 1: Run directly from Windows PowerShell / CMD
```powershell
fpga\zedboard\sim\vp\run.cmd          # Run both engines: SystemC TLM-2.0 (100 MNIST images) + SystemC/Verilator RTL Co-Sim
fpga\zedboard\sim\vp\run.cmd tlm      # Run only the SystemC TLM-2.0 VP (< 1 second for 100 MNIST images)
fpga\zedboard\sim\vp\run.cmd rtl      # Run only the SystemC + Verilator (--sc) RTL Co-Simulation
fpga\zedboard\sim\vp\run.cmd sc302    # Verify with SystemC 3.0.2 (/usr) instead of the default SystemC 2.3.4 (/opt/systemc-2.3.4)
```

### Option 2: Run directly in WSL
```bash
wsl python3 fpga/zedboard/sim/vp/run_vp.py --engine all
wsl python3 fpga/zedboard/sim/vp/run_vp.py --engine rtl --rtl-images 10
```

Detailed JSON reports are exported automatically to:
- `fpga/zedboard/sim/vp/reports/vp_verification.json`
- `fpga/zedboard/sim/vp/reports/vp_tlm_report.json`
- `fpga/zedboard/sim/vp/reports/vp_rtl_cosim_report.json`
