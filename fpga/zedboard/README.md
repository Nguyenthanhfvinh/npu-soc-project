# ZedBoard Zynq-7020 (PS + PL @ 100 MHz) — Triển khai & Tối ưu NPU SoC

> Cập nhật 22/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS; gói IP `npu_zynq:1.1` đã đóng gói lại với RTL v2. [Trạng thái và nguồn hiện hành](../../PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

Thư mục này chứa toàn bộ thiết kế phần cứng (RTL đã tối ưu vi kiến trúc, Vivado Block Design PS+PL, XDC, Bitstream `.bit`, Hardware Handoff `.xsa`) và phần mềm Bare-Metal ARM Cortex-A9 (`.elf`) cho board **ZedBoard (`xc7z020clg484-1`)**, tách biệt hoàn toàn để không làm thay đổi mã băm SHA-256 của baseline `p4/` và `fpga/vcu118/`.


---

## 1. Kết quả Timing & Tài nguyên trên `xc7z020clg484-1` (Trước vs. Sau tối ưu)

| Cấu hình & Chỉ tiêu | Baseline trước tối ưu (`reports/zedboard_feasibility`) | NPU Wrapper OOC đã tối ưu (`reports/ooc_100mhz`) | Toàn SoC PS + PL v1, 18/11 (`reports/soc_100mhz_v1_baseline`) | **Toàn SoC PS + PL v2, 20/11 — hiện hành (`reports/soc_100mhz`)** |
| :--- | :---: | :---: | :---: | :---: |
| **Tần số mục tiêu** | 100,0 MHz *(chỉ đạt 33,3 MHz)* | **100,0 MHz** | **100,0 MHz (`FCLK_CLK0`)** | **100,0 MHz (`FCLK_CLK0`)** |
| **Setup WNS / TNS** | `-12,075 ns` / `-25881,5 ns` (FAIL) | **`+0,561 ns` / `0,000 ns` (ĐẠT)** | **`+0,269 ns` / `0,000 ns` (ĐẠT)** | **`+0,533 ns` (ĐẠT)** |
| **Hold WHS / THS** | `+0,100 ns` / `0,000 ns` | **`+0,086 ns` / `0,000 ns` (ĐẠT)** | **`+0,029 ns` / `0,000 ns` (ĐẠT)** | **`+0,035 ns` (ĐẠT)** |
| **TNS Failing Endpoints** | 11.234 endpoints lỗi | **0** | **0** (trên 29.271 endpoints) | — |
| **Slice LUTs** | 10.996 (20,67%) | **10.784 (20,27%)** | **12.448 / 53.200 (23,40%)** *(gồm cả 2 AXI Interconnect)* | **12.744 / 53.200 (23,95%)** |
| **Slice Registers (FF)** | 6.056 (5,69%) | 8.355 (7,85%) | **10.439 / 106.400 (9,81%)** | **10.650 / 106.400 (10,01%)** |
| **Block RAM (`RAMB36E1`)** | 3 (2,14%) | 3 (2,14%) | **3 / 140 (2,14%)** | **3 / 140 (2,14%)** |
| **DSP (`DSP48E1`)** | 9 (4,09%) | **3 (1,36%)** | **3 / 220 (1,36%)** | **3 / 220 (1,36%)** |
| **Lỗi DRC / Bitstream** | N/A (OOC) | 0 lỗi DRC | **0 lỗi DRC — Đã xuất `.bit` (nén) & `.xsa`** | **0 lỗi DRC — `.bit` & `.xsa`, đã chạy board thật** |

---

## 2. Kiến trúc Hệ thống PS + PL & Các tối ưu cốt lõi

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

### 6 tối ưu phần cứng & đồng thiết kế phần mềm đã thực hiện
1. **Pipeline kiểm tra hợp lệ lệnh `START` bảo toàn chuẩn Isolation trong `rtl/npu_csr.sv`:** Chia chuỗi tổ hợp 34 tầng logic (`~25 ns`) thành pipeline `IDLE → VAL1 → VAL2 → ERROR / QUIESCE / BUSY` (`< 5 ns`/nhịp), gộp đại số `(tile_chunks * 512 - 1) = {tile_chunks - 1, 9'h1ff}`, chốt nguyên tử `a_broadcast_i` và tính đúng vùng nhớ `A` ở chế độ phát lặp (`m_tiles * chunks * 512`), đồng thời bảo toàn nghiêm ngặt giao thức cô lập khi `isolate_i` bật giữa `VAL1`/`VAL2`: job không hợp lệ vẫn báo đúng `ERROR (4)` + `ERROR_CODE`, còn job hợp lệ chuyển sang `QUIESCE (9)` mà không phát xung `start_o` (giữ quyền sở hữu cho đến khi nhận `RECOVER`).
2. **Khử toàn bộ 7 bộ nhân địa chỉ DSP48E1 trong `rtl/npu_controller.sv`:** Thay phép nhân tổ hợp `(tile*Q + chunk)*512 + base` bằng thanh ghi địa chỉ cộng tích lũy (`+512` / `+256`) và kích thước biên cập nhật tuần tự, giảm mạnh LUT điều khiển và giảm DSP của khối controller từ **7 xuống 0**.
3. **Nhân bản thanh ghi điều khiển theo hàng & Pipeline MAC/SRAM trong `rtl/npu_compute.sv`, `rtl/npu_pe.sv`:**
   * Tách 8 bản sao thanh ghi `row_active_q[0:7]`, `row_flush_q[0:7]`, `row_clear_q[0:7]` (xóa đường fanout 5.112 endpoints).
   * Chèn thanh ghi đệm sau đọc BRAM (`a_pipe_q, b_pipe_q`) cắt đường `RAMB36E1 → skew lane 0`.
   * Chèn thanh ghi tích cục bộ `prod_q <= a_i * b_i` bên trong mỗi PE Output-Stationary để tách nhân 8×8 khỏi cộng tích lũy 32-bit.
4. **LUTRAM, Cầu nối MMIO đăng ký & Thuộc tính DMA Non-Bufferable (`rtl/npu_axi_isolation.sv`, `rtl/npu_platform_wrapper.sv`, `rtl/zedboard_axil_bridge.sv`):** Chuyển mảng đệm ghi 16×72-bit sang Distributed LUTRAM kèm thanh ghi ngõ ra kênh `W`; đồng bộ hóa `recovery_ack_o` để triệt tiêu cảnh báo `LUTAR-1`; xuất `AWCACHE = 4'b0010` (`Normal Non-Cacheable Non-Bufferable`) để cổng `S_AXI_HP0` không trả `BVALID` sớm tại ngõ vào FIFO.
5. **Bộ đếm Hiệu năng Phần cứng Chu kỳ Chính xác (`+0x2000` trong `rtl/zedboard_npu_subsys.sv`):** Đếm trực tiếp ở xung nhịp 100 MHz trên PL số chu kỳ thuần `START → DONE`, `COMPUTE`, `DMA_READ`, `DMA_WRITE` và số chu kỳ **chồng lấp Ping-Pong R2 (`comp_active && read_pending`)**.
6. **Chế độ phần cứng `OPT_A_BROADCAST` + Trình điều khiển Bare-Metal chuẩn kiến trúc ARMv7-A (`sw/`):**
   * Phần cứng phát lặp dải hàng `A` qua mọi `N-tile` giúp giảm **92% lượng ghi `A`** cho lớp FC đầu của MLP.
   * Khởi tạo tường minh `VBAR = 0x0010_0000` (`SCTLR.V = 0`), tắt PL310 L2, bật `SCU` + `ACTLR.SMP|FW`, vô hiệu hóa toàn bộ L1 D-cache theo `CCSIDR` (`DCISW`) trước khi bật MMU, tách riêng vùng DDR3 Cached (`0x0010_0000`) và vùng DMA Non-Cacheable `XN=1` (`0x1000_0000` – 16 MiB).
   * Sau mỗi job NPU, driver kiểm tra `SLCR.FPGA_RST_CTRL (0xF8000240[0] == 0)` và chờ đồng thời cả **`AFI_WRDATAFIFO_LEVEL` (`0xF8008020[7:0] == 0`)** lẫn **`AFI_WRDEBUG.OutWriteCommands` (`0xF8008024[4:1] == 0`)** theo **UG585 Appendix B.3** kèm rào cản `DSB SY; ISB SY`, đảm bảo toàn bộ dữ liệu ghi từ PL đã thoát hết khỏi FIFO/ống lệnh `S_AXI_HP0` sang bộ chuyển mạch trung tâm `SAM/DDRI` trước khi CPU đọc kết quả `C` *(lưu ý: bộ điều khiển DDRC cứng của Zynq không xuất chân báo commit mức ô nhớ DRAM ra PL, xem `OPEN ADR-003`)*.

---

## 3. Bản đồ Bộ nhớ trên ZedBoard

| Địa chỉ vật lý | Kích thước | Thuộc tính MMU | Chức năng |
| :--- | :---: | :---: | :--- |
| `0x0010_0000 .. 0x0FFF_FFFF` | 255 MiB | Normal WBWA Shareable (`ACTLR.SMP=1`) | Vector table (`0x0010_0000`), mã lệnh ARM Cortex-A9, Stack 8-byte aligned, Bảng trang MMU |
| `0x1000_0000 .. 0x10FF_FFFF` | 16 MiB | Normal Non-Cacheable (`XN=1`) | Vùng DMA 64-bit đồng bộ giữa ARM và `S_AXI_HP0` (`AWCACHE=4'b0010` + xả `0xF8008020` / `0xF8008024`) + JTAG Mailbox (`0x10FF_FF00`) |
| `0x43C0_0000 .. 0x43C0_0FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | Thanh ghi điều khiển chuẩn **NPU CSR ABI 1.0** (25 thanh ghi) |
| `0x43C0_1000 .. 0x43C0_1FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | Thanh ghi **NPU Isolation Supervisor** |
| `0x43C0_2000 .. 0x43C0_2FFF` | 4 KiB | Strongly-Ordered (`XN=1`) | Thanh ghi mở rộng **`ZED1`**: `OPT_A_BROADCAST` & **PL Performance Counters** |
| `0x43C0_2100 .. 0x43C0_21FF` | 256 B | Strongly-Ordered (`XN=1`) | **Tensor Move Engine** (Concat/Slice/Upsample/Transpose/Reshape, DMA DDR→DDR) — [spec](spec/TENSOR_MOVE_ENGINE.md); chưa có trong bitstream hiện hành |

---

## 4. Hướng dẫn Chạy Kiểm chứng & Bring-Up Mạch ZedBoard Vật lý

### A. Chạy toàn bộ Regression mô phỏng (Verilator + SVA + VAL1/VAL2 Isolation + 100 ảnh MNIST) trong WSL
```bash
wsl python3 fpga/zedboard/sim/run_regression.py
```
Lần chạy gần nhất 22/11/2026 (sau khi thêm timeout IRQ vào driver): PASS — 20 vector golden, 21 ca CSR, 9 nhóm directed, SVA,
phân hệ AXI-Lite/HP0/IRQ/perf/broadcast, MNIST 99/100 và 97/100, 0 lệch bit ([verification.json](reports/verification.json)).

**Driver và timeout (22/11/2026):** ở chế độ IRQ, `zb_npu_run_gemm` đặt bộ so sánh Global Timer (PPI 27) tại hạn 2 s trước khi
phát START; nếu mất ngắt NPU, timer đánh thức WFI và hàm trả `-110` (chế độ polling vốn đã có hạn 2 s). Selftest G9 có thêm ca
mất ngắt. Mã nguồn biên dịch sạch với `-Werror` và regression mô phỏng ở trên PASS.

### A2. Chạy cùng testbench bằng QuestaSim 10.7c (mô phỏng 4 trạng thái + kiểm tra X/Z + waveform)
Dùng **cùng RTL, SVA và `zedboard_subsys_tb.sv`** như mục A. Bổ sung bộ giám sát [`sim/questa/zedboard_xcheck.sv`](sim/questa/zedboard_xcheck.sv): sau reset, mọi ngõ ra DUT và mọi payload đi kèm `VALID` phải là 0/1 (Verilator 2 trạng thái không thấy được X).
```powershell
fpga\zedboard\sim\questa\run.cmd            # batch: TB + SVA + X/Z, ghi build\zedboard.wlf
fpga\zedboard\sim\questa\run.cmd gui        # mở GUI kèm waves.do (AXI-Lite, CSR/FSM, DMA HP0, ping-pong, compute)
fpga\zedboard\sim\questa\run.cmd view       # xem lại waveform của lần batch gần nhất
fpga\zedboard\sim\questa\run.cmd selftest   # đối chứng âm: bơm X vào irq, bộ giám sát phải báo XCHECK FAIL
```
Kết quả 18/11/2026: 4 nhóm test PASS (CSR VAL1/VAL2, isolation, GEMM 3×20×140 ở 2 chế độ), số chu kỳ trùng với Verilator (`total=2019, comp=573, dma_rd=1224, dma_wr=108, ovl=414`), **132 assertion / 0 fail**, **0 sự kiện X/Z trên 4 376 chu kỳ**; selftest phát hiện X được bơm vào. RTL biên dịch `vlog -lint` 0 lỗi/0 cảnh báo; riêng testbench có cảnh báo phong cách `vlog-7061` (thanh ghi DDR responder vừa có giá trị khởi tạo lúc khai báo vừa được gán trong `always_ff`), nên script không bật `-lint` cho testbench.

### B. Tổng hợp lại Bitstream `.bit` & `.xsa` từ đầu bằng Vivado 2025.1
```powershell
python fpga/zedboard/scripts/rebuild_vivado_all.py
```
*(Sản phẩm đã được build sẵn tại `fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.bit` và `zedboard_soc_wrapper.xsa`).*

Dùng NPU như **IP Vivado** trong project khác: gói [`ip_package/npu_zynq_v1.1`](../../ip_package/npu_zynq_v1.1/README.md)
(VLNV `npu-soc:ip:npu_zynq:1.1`, interface `s_axil`/`m_axi_dma`/`irq_o`). SoC ZedBoard dựng lại từ IP này
cho kết quả trùng bản build v2 (+0,533/+0,035 ns, 12 744 LUT, 10 650 FF, DRC 0, bitstream PASS) theo lần đóng gói lại và
validate ngày 22/11/2026 (`package_ip.py --check` PASS).

Mở project trong Vivado GUI để xem (không build lại):
```powershell
fpga\zedboard\scripts\open_vivado.cmd           # project: sources, constraints, runs
fpga\zedboard\scripts\open_vivado.cmd bd        # mở thêm Block Design (PS7 + NPU + 2 AXI Interconnect)
fpga\zedboard\scripts\open_vivado.cmd routed    # checkpoint đã route: timing summary + device layout
```

### C. Biên dịch lại Firmware Bare-Metal ARM Cortex-A9 (`.elf`)
```powershell
python fpga/zedboard/sw/build_firmware.py
```
*(Tự động kiểm tra `_vector_table == 0x00100000`, xuất địa chỉ breakpoint `_zb_jtag_done` ra `zedboard_symbols.tcl`, kiểm tra căn lề 16 KiB bảng MMU, căn lề 64 byte các stack ABT/UND/FIQ/IRQ/SVC và biên dịch với `-Werror`).*

### D. Quy trình cắm mạch ZedBoard và Bring-Up qua XSDB *(đã chạy board; hướng dẫn tái lập)*

> **Một-click:** `fpga\zedboard\scripts\bringup.cmd` (preflight tool/hash/cáp/JTAG → nạp → chạy → ghi log UART + XSDB vào `reports/board_run/<timestamp>/`). Checklist phần cứng và xử lý sự cố: [BRINGUP_CHECKLIST.md](BRINGUP_CHECKLIST.md). Các bước thủ công bên dưới vẫn dùng được.

1. **Đặt Jumper Boot sang chế độ JTAG:** Đặt cả 5 jumper **`JP7, JP8, JP9, JP10, JP11 = GND`** (`MIO[6:2] = 00000`).
2. **Kết nối cáp:** Cắm cả **2 cáp Micro-USB** trên ZedBoard vào máy tính: cổng **PROG (`J17`)** (Digilent JTAG) và cổng **UART (`J14`)** (Cypress CY7C64225 USB-UART), sau đó gạt công tắc nguồn **`SW8 = ON`** (đèn xanh `LD13` sáng).
3. **Mở Serial Terminal:** Mở PuTTY / TeraTerm / MobaXterm ở cổng COM của ZedBoard UART với cấu hình **`115200 8N1, Flow Control = None`** (firmware tự động khởi tạo trực tiếp bộ chia baud UART1 từ xung `50 MHz` mà không cần FSBL).
4. **Chạy lệnh nạp & kiểm tra tự động qua XSDB:**
```powershell
& "C:\Xilinx\2025.1\Vitis\bin\xsdb.bat" fpga/zedboard/sw/program_zedboard.tcl
```
Script sẽ tự động: (1) reset hệ thống, (2) nạp bitstream PL nén `zedboard_soc_wrapper.bit`, (3) chạy `ps7_init` & `ps7_post_config` khởi tạo DDR3 `533 MHz` + `FCLK_CLK0 = 100 MHz` + mở Level Shifter, (4) nạp `zedboard_npu_mnist.elf`, đặt **ARMv7-A hardware breakpoint** tại `_zb_jtag_done` rồi cho Cortex-A9 `#0` chạy hoàn toàn tự do không bị JTAG chen ngang bus trong khi UART1 xuất bảng kết quả trực tiếp; ngay khi CPU chạm breakpoint dừng hẳn ở trạng thái Debug/Stopped (hoặc `stop` khi hết 30 s), script mới thực hiện lệnh `mrd 0x10FFFF00 14` trên nhân đã halt để đọc JTAG Mailbox và báo kết quả `PASS/FAIL` trên PowerShell. Trên mạch, 8 đèn LED (`LD0..LD7`, có mạch giữ xung 50 ms giúp mắt thường quan sát rõ) hiển thị trực tiếp: `LD0` nhịp tim 100 MHz, `LD1` Busy/Quiesce, `LD2` Done, `LD3` Error/Fault, `LD4` Compute, `LD5` AXI DMA, `LD6` Ping-Pong Overlap, `LD7` IRQ.
