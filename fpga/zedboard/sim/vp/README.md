# ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform (`fpga/zedboard/sim/vp`)

Virtual Platform (VP) bằng **C++17 / SystemC / TLM-2.0** kết hợp **Verilator `--sc` RTL Co-Simulation**, sử dụng trực tiếp bản **SystemC đã cài sẵn trên máy** (`/opt/systemc-2.3.4` mặc định, và tương thích hoàn toàn với `SystemC 3.0.2` tại `/usr/lib/x86_64-linux-gnu/libsystemc-3.0.2.so`).

Mục tiêu cốt lõi của Virtual Platform này là **kiểm chứng toàn diện phần mềm Bare-Metal ARM Cortex-A9 thực tế (`zedboard_npu_driver.c` + `zedboard_mnist_app.c`), bản đồ thanh ghi MMIO, ngắt ScuGIC, hàng đợi `S_AXI_HP0` AFI FIFO, giao thức Isolation và JTAG Mailbox trước khi cắm mạch ZedBoard vật lý (pre-bring-up)** mà **không sửa đổi bất kỳ file RTL hay C firmware gốc nào** (bảo toàn 100% mã băm SHA-256 trong `fpga/zedboard/reports/verification.json`).

---

## 1. Tại sao cần SystemC Virtual Platform này trước khi Bring-Up xuống Board?

Trong nhánh host emulation cũ (`#ifdef ZEDBOARD_HOST_EMULATION` của `zedboard_npu_driver.c`), chương trình chỉ chạy một vòng lặp C thuần trên mảng `g_sim_ddr` và **bỏ qua toàn bộ trình điều khiển phần cứng thật (`#else`, dòng 153–590)**.

Với **ZedBoard SystemC Virtual Platform** này:
- Toàn bộ mã nguồn phần cứng thật trong nhánh `#else` của [`zedboard_npu_driver.c`](../../sw/zedboard_npu_driver.c) và [`zedboard_mnist_app.c`](../../sw/zedboard_mnist_app.c) được biên dịch trực tiếp (không bật `ZEDBOARD_HOST_EMULATION`).
- Mọi lệnh đọc/ghi thanh ghi `mmio_wr32(addr, val)` / `mmio_rd32(addr)` và lệnh hợp ngữ ARMv7-A (`wfi`, `cpsid i`, `cpsie i`, `dsb sy`, `isb sy`) của firmware đều đi qua **cổng TLM-2.0 Initiator (`M_AXI_GP0`)** của mô hình `ArmCortexA9Initiator` (`SC_THREAD`) tới **bus `ZynqAxiInterconnect`** và các khối ngoại vi SystemC của Zynq-7020.
- Hỗ trợ **2 Engine mô phỏng PL NPU** trên cùng một nền tảng SystemC Zynq-7020 PS:
  1. **Engine A (`--engine=tlm`) — SystemC/TLM-2.0 Cycle-Faithful Subsystem:** Mô phỏng tốc độ cao (< 0,5 giây cho toàn bộ 7 bài test chẩn đoán phần cứng + 4 kích thước GEMM benchmark tới `256×256×256` + 100 ảnh MNIST MLP `99/100` & CNN `97/100` ở cả 3 chế độ CPU / NPU-Std / NPU-Turbo + ngắt GIC SPI 61 `WFI`).
  2. **Engine B (`--engine=rtl`) — Cycle-Accurate SystemC + Verilator `--sc` RTL Co-Simulation:** Đóng gói trực tiếp toàn bộ 14 module RTL tổng hợp được ([`zedboard_npu_subsys.sv`](../../rtl/zedboard_npu_subsys.sv)) cùng **132 SystemVerilog Assertions (SVA)** thành `sc_module` (`Vzedboard_npu_subsys`), nối vào bus TLM-2.0 qua cầu nối `AXI4-Lite` và `64-bit AXI4 S_AXI_HP0` chính xác theo từng xung nhịp 100 MHz (`10 ns`).

---

## 2. Kiến trúc SystemC Virtual Platform & Bản đồ Địa chỉ Zynq-7020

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

## 3. Ba Giai đoạn Kiểm chứng Pre-Bring-Up trên Virtual Platform

1. **Giai đoạn 1 — 7 Bài Chẩn đoán Giao thức Phần cứng Cấp Board (`[PRE-BRING-UP PHASE 1]`):**
   - **Diag 1 (PS7 UART1 / Global Timer / GP0 IDs):** Kiểm tra trình điều khiển khởi tạo đúng bộ chia baud UART1 (`BAUDGEN=62, BAUDDIV=6` → `115.207 Hz`, `0` byte phát trước khi bật `TXEN`), bộ đếm 64-bit Global Timer tăng đơn điệu ở `333,333 MHz`, và đọc đúng 3 mã định danh phần cứng qua `M_AXI_GP0` (`NPU0 = 0x4E505530`, `ABI = 0x00010000`, `ZED1 = 0x5A454431`, `CLK_HZ = 100 MHz`).
   - **Diag 2 (Pipeline Kiểm tra Hợp lệ `VAL1 → VAL2` & Vùng nhớ `OPT_A_BROADCAST`):** Kiểm tra phát hiện lỗi `BAD_DIM (-1)`, `UNALIGNED (-2)`, `ADDRESS_OVERLAP (-4)` khi `OPT_A_BROADCAST=0`, chấp nhận hợp lệ (`0`) khi đặt buffer `B` sát ngay sau `MT*Q*512` byte ở chế độ `OPT_A_BROADCAST=1`, và bắt lỗi `OUT_OF_WINDOW (-9)` khi địa chỉ nằm ngoài `0x1000_0000..0x10FF_FFFF`.
   - **Diag 3 (Isolation Supervisor `0x43C0_1000`):** Kiểm tra chu trình cô lập phần cứng `REQUEST (1) → RESET (2) → RELEASE (4)`, tăng `EPOCH`, và khôi phục `STATUS` về `IDLE (16)`.
   - **Diag 4 (Xả Hàng đợi Ghi `S_AXI_HP0` AFI FIFO & Cờ Reset `SLCR`):** Kiểm tra `drain_hp0_wbufs()` chờ cả `AFI_WRDATAFIFO_LEVEL (0xF8008020[7:0])` và `AFI_WRDEBUG.OutWriteCommands (0xF8008024[4:1])` xả về `0`, đồng thời kiểm tra bơm lỗi `SLCR.FPGA_RST_CTRL[0] = 1` trả về đúng mã lỗi `-111`.
   - **Diag 5 (GEMM `3×20×140` Multi-Tile/Multi-Chunk & Bộ đếm Hiệu năng 100 MHz):** Khớp bit-exact và khớp tuyệt đối từng chu kỳ với RTL testbench (`total=2019, comp=573, dma_rd=1224, dma_wr=108, ovl=414` chu kỳ) ở cả hai chế độ Standard và `OPT_A_BROADCAST=1`.
   - **Diag 6 (Ngắt ScuGIC SPI ID 61 `WFI` & Chốt `W1C` trước `EOIR`):** Kiểm tra cấu hình `GICD_ICFGR3` (mức cao `0b01`), `IPRIORITYR (0xA0)`, `ITARGETSR (CPU0)`, đánh thức `WFI`, đọc `GICC_IAR (61)`, xóa `W1C` thanh ghi `NPU_REG_IRQ_STATUS` kèm đọc xả bus `M_AXI_GP0` **trước khi** ghi `GICC_EOIR (61)` (`PrematureEOIR = 0`).
   - **Diag 7 (DMA 64-bit `S_AXI_HP0` 4 KiB Boundary & Thuộc tính Cache):** Kiểm tra `0` vi phạm biên 4 KiB và xác nhận `AWCACHE = 4'b0010` (`Normal Non-Cacheable Non-Bufferable`), `ARCACHE = 4'b0011`.
2. **Giai đoạn 2 — Chạy Firmware Thực tế (`zedboard_mnist_app.c` + `zedboard_npu_driver.c`):**
   - Benchmark GEMM thuần (`16×16×64` .. `256×256×256`) và suy luận **100 ảnh MNIST đã huấn luyện** trên MLP (`99/100`) & CNN (`97/100`) với **0 sai lệch bit-exact** giữa CPU Scalar, NPU Standard ABI 1.0 và NPU Turbo (`OPT_A_BROADCAST=1`), kèm kiểm tra 4 ngắt GIC SPI 61 ở chế độ `WFI`.
3. **Giai đoạn 3 — Mô phỏng Bộ đọc XSDB JTAG Mailbox (`mrd 0x10FFFF00 14`) & Trạng thái 8 Đèn LED (`LD0..LD7`):**
   - Xuất bảng 14 từ nhớ 32-bit tại `0x10FF_FF00` giống hệt lệnh `mrd 0x10FFFF00 14` trong [`program_zedboard.tcl`](../../sw/program_zedboard.tcl) cùng trạng thái 8 đèn LED (`LD0..LD7`).

---

## 4. Hướng dẫn Chạy trên Windows & WSL

### Cách 1: Chạy trực tiếp từ Windows PowerShell / CMD
```powershell
fpga\zedboard\sim\vp\run.cmd          # Chạy cả 2 engine: SystemC TLM-2.0 (100 ảnh MNIST) + SystemC/Verilator RTL Co-Sim
fpga\zedboard\sim\vp\run.cmd tlm      # Chỉ chạy SystemC TLM-2.0 VP (< 1 giây cho 100 ảnh MNIST)
fpga\zedboard\sim\vp\run.cmd rtl      # Chỉ chạy SystemC + Verilator (--sc) RTL Co-Simulation
fpga\zedboard\sim\vp\run.cmd sc302    # Chạy kiểm chứng với SystemC 3.0.2 (/usr) thay vì mặc định SystemC 2.3.4 (/opt/systemc-2.3.4)
```

### Cách 2: Chạy trực tiếp trong WSL
```bash
wsl python3 fpga/zedboard/sim/vp/run_vp.py --engine all
wsl python3 fpga/zedboard/sim/vp/run_vp.py --engine rtl --rtl-images 10
```

Báo cáo JSON chi tiết được tự động xuất ra tại:
- `fpga/zedboard/sim/vp/reports/vp_verification.json`
- `fpga/zedboard/sim/vp/reports/vp_tlm_report.json`
- `fpga/zedboard/sim/vp/reports/vp_rtl_cosim_report.json`
