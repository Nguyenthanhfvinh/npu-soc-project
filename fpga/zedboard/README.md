# ZedBoard Zynq-7020 (PS + PL @ 100 MHz) — NPU SoC Implementation & Optimization

> Update on 22 November 2026: the board has run at 100 MHz, with selftest 185/185 and MNIST on 10,000 images. MLP 97.45%, CNN 97.59%; speedup 3.89× / 1.38×. P2–P4 and ZedBoard regressions rerun on 22 November: PASS; the `npu_zynq:1.1` IP package has been repackaged with RTL v2. [Current status and sources](../../PROJECT_STATUS_REPORT.md). Older figures/tables/exports below retain their original dates and scope and do not supersede the new results.

This directory contains the complete hardware design (RTL with microarchitecture optimizations, Vivado PS+PL Block Design, XDC, `.bit` bitstream, `.xsa` hardware handoff) and bare-metal ARM Cortex-A9 software (`.elf`) for the **ZedBoard (`xc7z020clg484-1`)**, kept fully separate to preserve the SHA-256 hashes of the `p4/` and `fpga/vcu118/` baselines.


---

## 1. Timing & Resource Results on `xc7z020clg484-1` (Before vs. After Optimization)

| Configuration & Metric | Baseline before optimization (`reports/zedboard_feasibility`) | Optimized NPU Wrapper OOC (`reports/ooc_100mhz`) | Full SoC PS + PL v1, 18 November (`reports/soc_100mhz_v1_baseline`) | **Full SoC PS + PL v2, 20 November — current (`reports/soc_100mhz`)** |
| :--- | :---: | :---: | :---: | :---: |
| **Target frequency** | 100.0 MHz *(achieved only 33.3 MHz)* | **100.0 MHz** | **100.0 MHz (`FCLK_CLK0`)** | **100.0 MHz (`FCLK_CLK0`)** |
| **Setup WNS / TNS** | `-12.075 ns` / `-25,881.5 ns` (FAIL) | **`+0.561 ns` / `0.000 ns` (PASS)** | **`+0.269 ns` / `0.000 ns` (PASS)** | **`+0.533 ns` (PASS)** |
| **Hold WHS / THS** | `+0.100 ns` / `0.000 ns` | **`+0.086 ns` / `0.000 ns` (PASS)** | **`+0.029 ns` / `0.000 ns` (PASS)** | **`+0.035 ns` (PASS)** |
| **TNS Failing Endpoints** | 11,234 failing endpoints | **0** | **0** (out of 29,271 endpoints) | — |
| **Slice LUTs** | 10,996 (20.67%) | **10,784 (20.27%)** | **12,448 / 53,200 (23.40%)** *(including 2 AXI Interconnects)* | **12,744 / 53,200 (23.95%)** |
| **Slice Registers (FF)** | 6,056 (5.69%) | 8,355 (7.85%) | **10,439 / 106,400 (9.81%)** | **10,650 / 106,400 (10.01%)** |
| **Block RAM (`RAMB36E1`)** | 3 (2.14%) | 3 (2.14%) | **3 / 140 (2.14%)** | **3 / 140 (2.14%)** |
| **DSP (`DSP48E1`)** | 9 (4.09%) | **3 (1.36%)** | **3 / 220 (1.36%)** | **3 / 220 (1.36%)** |
| **DRC errors / Bitstream** | N/A (OOC) | 0 DRC errors | **0 DRC errors — compressed `.bit` & `.xsa` exported** | **0 DRC errors — `.bit` & `.xsa`, run on physical hardware** |

---

## 2. PS + PL System Architecture & Core Optimizations

```mermaid
flowchart LR
    subgraph PS["Zynq-7020 PS (ARM Cortex-A9 @ 666.7 MHz)"]
        CPU["Cortex-A9 Core 0\nL1 Cache + VFPv3/NEON"]
        GIC["ScuGIC (ID 61)"]
        DDRC["PS DDR3 Controller\n512 MiB @ 533 MHz"]
        UART["UART1 (MIO 48..49)\n115200 8N1"]
    end
    subgraph PL["Zynq-7020 PL (FCLK_CLK0 = 100.0 MHz)"]
        GP_IC["AXI Interconnect\n+ RegSlices"]
        SUB["zedboard_npu_subsys\n• AXI4-Lite -> Regbus Bridge\n• NPU Core (8x8 Ping-Pong R2)\n• PerfCounters (+0x2000)\n• OPT_A_BROADCAST"]
        HP_IC["64-bit AXI Interconnect\n+ RegSlices"]
        LED["8x User LEDs\n(LD0..LD7)"]
    end
    CPU -->|"M_AXI_GP0 (0x43C0_0000)"| GP_IC --> SUB
    SUB -->|"64-bit AXI4 DMA (800 MB/s)"| HP_IC -->|"S_AXI_HP0"| DDRC
    SUB -->|"irq_o -> IRQ_F2P[0]"| GIC
    SUB --> LED
```

### 6 Implemented Hardware Optimizations & Software Co-design Measures
1. **Pipelined `START` command validation preserving the isolation contract in `rtl/npu_csr.sv`:** Split the 34-level combinational logic chain (`~25 ns`) into an `IDLE → VAL1 → VAL2 → ERROR / QUIESCE / BUSY` pipeline (`< 5 ns`/cycle), simplify algebraically using `(tile_chunks * 512 - 1) = {tile_chunks - 1, 9'h1ff}`, atomically latch `a_broadcast_i` and correctly calculate the `A` memory region in broadcast mode (`m_tiles * chunks * 512`), while strictly preserving the isolation protocol when `isolate_i` asserts during `VAL1`/`VAL2`: invalid jobs still report the correct `ERROR (4)` + `ERROR_CODE`, while valid jobs transition to `QUIESCE (9)` without pulsing `start_o` (retaining ownership until `RECOVER` is received).
2. **Eliminated all 7 DSP48E1 address multipliers in `rtl/npu_controller.sv`:** Replace combinational multiplication `(tile*Q + chunk)*512 + base` with incrementing address registers (`+512` / `+256`) and sequentially updated boundary sizes, sharply reducing control LUTs and reducing controller DSP usage from **7 to 0**.
3. **Replicated Control Registers per Row & Pipelined MAC/SRAM in `rtl/npu_compute.sv`, `rtl/npu_pe.sv`:**
   * Create 8 register copies of `row_active_q[0:7]`, `row_flush_q[0:7]`, `row_clear_q[0:7]` (eliminating the fanout path to 5,112 endpoints).
   * Insert buffer registers after BRAM reads (`a_pipe_q, b_pipe_q`) to break the `RAMB36E1 → skew lane 0` path.
   * Insert a local product register `prod_q <= a_i * b_i` inside each output-stationary PE to separate 8×8 multiplication from 32-bit accumulation.
4. **LUTRAM, Registered MMIO Bridge & Non-Bufferable DMA Attributes (`rtl/npu_axi_isolation.sv`, `rtl/npu_platform_wrapper.sv`, `rtl/zedboard_axil_bridge.sv`):** Move the 16×72-bit write buffer array to distributed LUTRAM with a `W` channel output register; synchronize `recovery_ack_o` to eliminate the `LUTAR-1` warning; output `AWCACHE = 4'b0010` (`Normal Non-Cacheable Non-Bufferable`) so that `S_AXI_HP0` does not return `BVALID` early at the FIFO input.
5. **Cycle-Accurate Hardware Performance Counters (`+0x2000` in `rtl/zedboard_npu_subsys.sv`):** Count directly on the 100 MHz PL clock the raw cycles for `START → DONE`, `COMPUTE`, `DMA_READ`, `DMA_WRITE` and **Ping-Pong R2 overlap cycles (`comp_active && read_pending`)**.
6. **`OPT_A_BROADCAST` Hardware Mode + ARMv7-A-Compliant Bare-Metal Driver (`sw/`):**
   * Hardware broadcasts the `A` row range across all `N-tile`s, reducing **`A` writes by 92%** for the first MLP FC layer.
   * Explicitly initialize `VBAR = 0x0010_0000` (`SCTLR.V = 0`), disable PL310 L2, enable `SCU` + `ACTLR.SMP|FW`, invalidate the entire L1 D-cache using `CCSIDR` (`DCISW`) before enabling the MMU, and separate the cached DDR3 region (`0x0010_0000`) from the non-cacheable DMA region with `XN=1` (`0x1000_0000` – 16 MiB).
   * After each NPU job, the driver checks `SLCR.FPGA_RST_CTRL (0xF8000240[0] == 0)` and waits for both **`AFI_WRDATAFIFO_LEVEL` (`0xF8008020[7:0] == 0`)** and **`AFI_WRDEBUG.OutWriteCommands` (`0xF8008024[4:1] == 0`)** according to **UG585 Appendix B.3**, with `DSB SY; ISB SY` barriers, ensuring all PL write data has drained from the `S_AXI_HP0` FIFO/command pipeline into the `SAM/DDRI` central interconnect before the CPU reads result `C` *(note: the Zynq hard DDRC does not expose a DRAM-cell commit signal to PL; see `OPEN ADR-003`)*.

---

## 3. ZedBoard Memory Map

| Physical address | Size | MMU attributes | Function |
| :--- | :---: | :---: | :--- |
| `0x0010_0000 .. 0x0FFF_FFFF` | 255 MiB | Normal WBWA Shareable (`ACTLR.SMP=1`) | Vector table (`0x0010_0000`), ARM Cortex-A9 code, 8-byte-aligned stack, MMU page table |
| `0x1000_0000 .. 0x10FF_FFFF` | 16 MiB | Normal Non-Cacheable (`XN=1`) | 64-bit DMA region synchronized between ARM and `S_AXI_HP0` (`AWCACHE=4'b0010` + drain `0xF8008020` / `0xF8008024`) + JTAG Mailbox (`0x10FF_FF00`) |
| `0x43C0_0000 .. 0x43C0_0FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | Standard **NPU CSR ABI 1.0** control registers (25 registers) |
| `0x43C0_1000 .. 0x43C0_1FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | **NPU Isolation Supervisor** registers |
| `0x43C0_2000 .. 0x43C0_2FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | **`ZED1`** extension registers: `OPT_A_BROADCAST` & **PL Performance Counters** |
| `0x43C0_2100 .. 0x43C0_21FF` | 256 B | Strongly-Ordered (`XN=1`) | **Tensor Move Engine** (Concat/Slice/Upsample/Transpose/Reshape, DMA DDR→DDR) — [spec](spec/TENSOR_MOVE_ENGINE.md); not yet in the current bitstream |

---

## 4. Verification & Physical ZedBoard Bring-Up Guide

### A. Run the Full Simulation Regression (Verilator + SVA + VAL1/VAL2 Isolation + 100 MNIST Images) in WSL
```bash
wsl python3 fpga/zedboard/sim/run_regression.py
```
Latest run on 22 November 2026 (after adding the driver IRQ timeout): PASS — 20 golden vectors, 21 CSR cases, 9 directed groups, SVA,
AXI-Lite/HP0/IRQ/perf/broadcast subsystem, MNIST 99/100 and 97/100, 0 bit mismatches ([verification.json](reports/verification.json)).

**Driver and timeout (22 November 2026):** in IRQ mode, `zb_npu_run_gemm` sets the Global Timer comparator (PPI 27) to a 2 s deadline before
issuing START; if the NPU interrupt is lost, the timer wakes WFI and the function returns `-110` (polling mode already had a 2 s deadline). Selftest G9 includes an added
lost-interrupt case. The source compiles cleanly with `-Werror`, and the simulation regression above is PASS.

### A2. Run the Same Testbench with QuestaSim 10.7c (4-State Simulation + X/Z Checks + Waveforms)
Uses **the same RTL, SVA and `zedboard_subsys_tb.sv`** as section A. Adds the [`sim/questa/zedboard_xcheck.sv`](sim/questa/zedboard_xcheck.sv) monitor: after reset, every DUT output and every payload accompanied by `VALID` must be 0/1 (2-state Verilator cannot detect X).
```powershell
fpga\zedboard\sim\questa\run.cmd            # batch: TB + SVA + X/Z, writes build\zedboard.wlf
fpga\zedboard\sim\questa\run.cmd gui        # opens GUI with waves.do (AXI-Lite, CSR/FSM, DMA HP0, ping-pong, compute)
fpga\zedboard\sim\questa\run.cmd view       # reviews waveforms from the latest batch run
fpga\zedboard\sim\questa\run.cmd selftest   # negative control: injects X into irq; the monitor must report XCHECK FAIL
```
Results on 18 November 2026: 4 test groups PASS (CSR VAL1/VAL2, isolation, GEMM 3×20×140 in 2 modes), cycle counts match Verilator (`total=2019, comp=573, dma_rd=1224, dma_wr=108, ovl=414`), **132 assertions / 0 failures**, **0 X/Z events over 4,376 cycles**; selftest detects the injected X. RTL compiles with `vlog -lint` with 0 errors/0 warnings; the testbench alone has a `vlog-7061` style warning (DDR responder registers have both declaration initializers and assignments in `always_ff`), so the script does not enable `-lint` for the testbench.

### B. Rebuild the `.bit` Bitstream & `.xsa` from Scratch with Vivado 2025.1
```powershell
python fpga/zedboard/scripts/rebuild_vivado_all.py
```
*(Prebuilt artifacts are available at `fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.bit` and `zedboard_soc_wrapper.xsa`).*

Use the NPU as **Vivado IP** in another project: package [`ip_package/npu_zynq_v1.1`](../../ip_package/npu_zynq_v1.1/README.md)
(VLNV `npu-soc:ip:npu_zynq:1.1`, interfaces `s_axil`/`m_axi_dma`/`irq_o`). The ZedBoard SoC rebuilt from this IP
matches the v2 build (+0.533/+0.035 ns, 12,744 LUT, 10,650 FF, DRC 0, bitstream PASS), according to the repackaging and
validation on 22 November 2026 (`package_ip.py --check` PASS).

Open the project in the Vivado GUI for inspection (without rebuilding):
```powershell
fpga\zedboard\scripts\open_vivado.cmd           # project: sources, constraints, runs
fpga\zedboard\scripts\open_vivado.cmd bd        # also opens Block Design (PS7 + NPU + 2 AXI Interconnect)
fpga\zedboard\scripts\open_vivado.cmd routed    # routed checkpoint: timing summary + device layout
```

### C. Recompile Bare-Metal ARM Cortex-A9 Firmware (`.elf`)
```powershell
python fpga/zedboard/sw/build_firmware.py
```
*(Automatically checks `_vector_table == 0x00100000`, exports the `_zb_jtag_done` breakpoint address to `zedboard_symbols.tcl`, checks 16 KiB alignment of the MMU table and 64-byte alignment of the ABT/UND/FIQ/IRQ/SVC stacks, and compiles with `-Werror`).*

### D. ZedBoard Connection and Bring-Up Procedure via XSDB *(already run on the board; reproduction instructions)*

> **One-click:** `fpga\zedboard\scripts\bringup.cmd` (tool/hash/cable/JTAG preflight → program → run → write UART + XSDB logs to `reports/board_run/<timestamp>/`). Hardware checklist and troubleshooting: [BRINGUP_CHECKLIST.md](BRINGUP_CHECKLIST.md). The manual steps below remain usable.

1. **Set the Boot Jumpers to JTAG Mode:** Set all 5 jumpers **`JP7, JP8, JP9, JP10, JP11 = GND`** (`MIO[6:2] = 00000`).
2. **Connect the Cables:** Connect the **2 Micro-USB cables** from the ZedBoard to the computer: **PROG (`J17`)** (Digilent JTAG) and **UART (`J14`)** (Cypress CY7C64225 USB-UART), then set the power switch to **`SW8 = ON`** (the green `LD13` LED lights up).
3. **Open a Serial Terminal:** Open PuTTY / TeraTerm / MobaXterm on the ZedBoard UART COM port with **`115200 8N1, Flow Control = None`** (the firmware automatically initializes the UART1 baud divider directly from the `50 MHz` clock without an FSBL).
4. **Run Automated Programming & Checks through XSDB:**
```powershell
& "C:\Xilinx\2025.1\Vitis\bin\xsdb.bat" fpga/zedboard/sw/program_zedboard.tcl
```
The script automatically: (1) resets the system, (2) loads the compressed PL bitstream `zedboard_soc_wrapper.bit`, (3) runs `ps7_init` & `ps7_post_config` to initialize DDR3 at `533 MHz` + `FCLK_CLK0 = 100 MHz` + enable the level shifters, (4) loads `zedboard_npu_mnist.elf`, sets an **ARMv7-A hardware breakpoint** at `_zb_jtag_done`, then lets Cortex-A9 `#0` run freely without JTAG bus interference while UART1 outputs the results table live; only once the CPU hits the breakpoint and fully halts in Debug/Stopped state (or after `stop` at the 30 s timeout) does the script execute `mrd 0x10FFFF00 14` on the halted core to read the JTAG Mailbox and report `PASS/FAIL` in PowerShell. On the board, 8 LEDs (`LD0..LD7`, with a 50 ms pulse-hold circuit for visibility) directly display: `LD0` 100 MHz heartbeat, `LD1` Busy/Quiesce, `LD2` Done, `LD3` Error/Fault, `LD4` Compute, `LD5` AXI DMA, `LD6` Ping-Pong Overlap, `LD7` IRQ.
