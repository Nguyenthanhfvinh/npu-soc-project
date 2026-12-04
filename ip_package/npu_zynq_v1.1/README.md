# npu_zynq v1.1 — gói IP Vivado cho Zynq-7000 (ZedBoard, 100 MHz)

IP **`npu-soc:ip:npu_zynq:1.1`** đóng gói nhánh RTL tối ưu [`fpga/zedboard`](../../fpga/zedboard/README.md)
thành IP chuẩn của **Vivado IP Catalog** (IP-XACT `component.xml` + GUI tùy biến `xgui/`).
Kéo thả vào Block Design như IP Xilinx; không cần script build của project.

| Gói | Dùng cho | RTL | Dạng |
|---|---|---|---|
| [`npu_v1.0`](../npu_v1.0/INTEGRATION_GUIDE.md) | Cheshire/CVA6, ASIC, tích hợp tổng quát (regbus/APB/AXI-Lite) | R2 chuẩn `p4/rtl` | Nguồn + Bender/FuseSoC |
| **`npu_zynq_v1.1`** | Zynq-7000 / Artix-7 `-1` qua Vivado IP Integrator | R2-ZedBoard `fpga/zedboard/rtl` (100 MHz trên `-1`) | **IP Catalog** |

## 1. Giao diện

| Interface | Loại | Ghi chú |
|---|---|---|
| `s_axil` | AXI4-Lite slave, 32-bit data, 16-bit addr | Cửa sổ điều khiển 64 KiB (`reg0`) |
| `m_axi_dma` | AXI4 master, 64-bit data, 32-bit addr, ID 2 bit, INCR ≤ 16 beat | Nối `S_AXI_HP0` (qua interconnect) |
| `irq_o` | Interrupt, level-high | Nối `IRQ_F2P[0]` → GIC ID 61 |
| `aclk` / `aresetn` | Clock / reset active-low | `aclk` gắn với `s_axil` và `m_axi_dma` |
| `leds_o[7:0]` | Tín hiệu debug (không phải interface) | LD0 nhịp tim, LD1 busy, LD2 done, LD3 lỗi, LD4 compute, LD5 DMA, LD6 overlap, LD7 IRQ |

**Bản đồ thanh ghi** (offset trong `reg0`): `0x0000` ABI 1.0 (25 CSR) · `0x1000` supervisor isolation ·
`0x2000` mở rộng `ZED1` (`OPT_A_BROADCAST`, bộ đếm chu kỳ). Details: architecture specification NPU_IP_HAS_v1.0, section 8 and appendix I (kept outside this repository).

**Tham số** (tab *Customize IP*): `CLK_FREQ_HZ` (mặc định 100 000 000), `DMA_ADDR_BITS` (32),
`DMA_FIRST` / `DMA_LAST` (cửa sổ DMA được phép, mặc định `0x1000_0000 .. 0x10FF_FFFF`).
DMA ngoài cửa sổ này bị từ chối với `ERROR_CODE = 9 DMA_ADDRESS_RANGE`.

## 2. Dùng trong Vivado

GUI: *Settings → IP → Repository → +* chọn thư mục `ip_package/npu_zynq_v1.1`, rồi trong Block Design
*Add IP* → gõ **NPU INT8 GEMM**. Hoặc Tcl:
```tcl
set_property ip_repo_paths [list D:/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/ip_package/npu_zynq_v1.1] [current_project]
update_ip_catalog
create_bd_cell -type ip -vlnv npu-soc:ip:npu_zynq:1.1 npu_0
```
Kết nối mẫu đầy đủ (PS7 preset ZedBoard, 2 AXI Interconnect có register slice, địa chỉ `0x43C0_0000`):
[`scripts/validate_ip.tcl`](scripts/validate_ip.tcl).
Lưu ý: dùng AXI Interconnect có register slice (`*_HAS_REGSLICE = 4`) như script mẫu để giữ 100 MHz.

## 3. Phần mềm (ARM Cortex-A9, bare-metal)

[`sw/zedboard_npu_driver.h`](sw/zedboard_npu_driver.h) / `.c`: `zb_npu_init()`, `zb_npu_run_gemm()`,
`zb_npu_set_a_broadcast()`, `zb_npu_read_perf()`. Base mặc định `ZB_NPU_BASE_ADDR = 0x43C00000`;
đổi macro này nếu gán địa chỉ khác. Vùng DMA phải là **Non-Cacheable** (hoặc flush/invalidate cache).
Ứng dụng mẫu đầy đủ: [`fpga/zedboard/sw/zedboard_mnist_app.c`](../../fpga/zedboard/sw/zedboard_mnist_app.c).

## 4. Nội dung gói

| Đường dẫn | Nội dung |
|---|---|
| `component.xml`, `xgui/` | Định nghĩa IP do `ipx::package_project` sinh |
| `rtl/` | 16 file SystemVerilog + wrapper Verilog `zedboard_npu_subsys_v.v` (top) |
| `sw/` | Driver C |
| `sim/` | Testbench `zedboard_subsys_tb.sv` + SVA `npu_assertions.sv` (chỉ cho mô phỏng, không đóng vào IP) |
| `constraints/zedboard_leds_example.xdc` | Ví dụ gán chân LED ZedBoard (ràng buộc cấp board, không thuộc IP) |
| `scripts/`, `package_ip.py` | Đóng gói lại / kiểm chứng |
| `validation/` | Báo cáo của lần dựng SoC từ IP |
| `SHA256SUMS.txt` | Hash mọi file của gói |

## 5. Đóng gói lại và kiểm chứng

```powershell
python ip_package\npu_zynq_v1.1\package_ip.py              # chép nguồn từ fpga/zedboard + đóng gói + manifest
python ip_package\npu_zynq_v1.1\package_ip.py --validate   # + dựng SoC ZedBoard từ IP tới bitstream (~8 phút)
python ip_package\npu_zynq_v1.1\package_ip.py --check      # nguồn còn khớp fpga/zedboard và manifest?
```
Nguồn sự thật duy nhất là `fpga/zedboard/rtl` và `fpga/zedboard/sw`; sửa ở đó rồi đóng gói lại.

## 6. Kết quả kiểm chứng

Ngày 22/11/2026 gói được đóng gói lại từ RTL v2 (`OPT_DMA_PIPE`, `OPT_TRIM_K`) và driver có timeout ở chế độ IRQ.
`package_ip.py --validate` dựng SoC ZedBoard PS+PL **từ IP Catalog** (không dùng module reference, không đặt
define `SYNTHESIS` toàn cục) tới bitstream, so với bản build gốc v2 đã chạy trên board
[`fpga/zedboard/reports/soc_100mhz`](../../fpga/zedboard/reports/soc_100mhz/implementation.json):

| Chỉ tiêu (`xc7z020clg484-1`, 100 MHz) | Bản gốc v2 (module reference) | **Từ IP `npu_zynq:1.1`** |
|---|---|---|
| Setup WNS / Hold WHS | +0,533 / +0,035 ns | **+0,533 / +0,035 ns** |
| Slice LUT / FF | 12 744 / 10 650 | **12 744 / 10 650** |
| DSP48E1 / RAMB36E1 | 3 / 3 | **3 / 3** |
| Net được route / lỗi route | — | **21 056 / 0** |
| DRC Error / Critical Warning | 0 / — | **0 / 0** |
| Bitstream | có | **có** (`PASS_BITSTREAM_FROM_PACKAGED_IP`) |

`package_ip.py --check` PASS: 22 file nguồn khớp `fpga/zedboard` và `p4/assertions`, 33 hash manifest đúng.
Từ 22/11, `validate_ip.tcl` thoát mã 2 khi trạng thái không phải `PASS_BITSTREAM_FROM_PACKAGED_IP`, và
`package_ip.py` xóa `validation.json` cũ rồi đọc lại trạng thái mới; timing/DRC trượt không còn được coi là thành công.

Check_timing chỉ còn 8 cổng `leds_o` không có output delay (đã khai báo false path). Testbench chức năng
của RTL này (Verilator + SVA, QuestaSim + kiểm tra X/Z, 100 ảnh MNIST bit-exact) xem
[`fpga/zedboard/README.md`](../../fpga/zedboard/README.md) mục 4. Kết quả board thật ngày 20/11 (bản module-reference v2):
[đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md). Bitstream dựng từ IP chưa được nạp lên board;
driver trong gói đã có timeout ở chế độ IRQ.
