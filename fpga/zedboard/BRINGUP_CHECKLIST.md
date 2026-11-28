# ZedBoard Bring-Up Checklist

Dùng cùng script một-click [`scripts/bringup.cmd`](scripts/bringup.cmd). Script không sửa
`sw/program_zedboard.tcl` hay artifact nào, nên hash trong `reports/verification.json` vẫn hợp lệ.

## 1. Phần cứng (tắt nguồn khi chỉnh jumper)

| Mục | Giá trị | Ghi chú |
|---|---|---|
| Boot mode `JP7..JP11` (MIO2..MIO6) | **cả 5 về GND** | JTAG boot, cascade JTAG, dùng PLL |
| `JP6` | giữ nguyên mặc định (đã cắm) | |
| Nguồn | adapter 12 V vào `J20`, `SW8 = ON` | LED xanh `LD13` sáng |
| JTAG | Micro-USB vào **`J17` PROG** | Digilent/FTDI, driver đã có trên máy |
| UART | Micro-USB vào **`J14` UART** | Cypress CY7C64225, 115200 8N1 |
| VADJ (`J18`) | không ảnh hưởng | LED nằm ở bank 33, cố định 3,3 V |
| Thẻ SD | rút ra (tùy chọn) | tránh nhầm boot mode |

Trước khi chạy: đóng Vivado Hardware Manager và mọi phiên PuTTY/TeraTerm đang mở cổng UART.

## 2. Chạy

```powershell
fpga\zedboard\scripts\bringup.cmd -PreflightOnly   # chỉ kiểm tra tool, hash, cáp, JTAG
fpga\zedboard\scripts\bringup.cmd                  # preflight + nạp .bit + ps7_init + chạy .elf
fpga\zedboard\scripts\bringup.cmd -ComPort COM7    # chỉ định cổng UART nếu không tự nhận
fpga\zedboard\scripts\bringup.cmd -NoUart          # chạy không cần UART (chỉ đọc mailbox JTAG)
```

### Hạ tần số PL (không cần build lại bitstream)

```powershell
fpga\zedboard\scripts\bringup.cmd -PlClockMHz 50   # 50 MHz (1000/5/4); cũng dùng được 66.67, 33.33, 25, 10...
```

Sau `ps7_post_config`, script giữ PL ở trạng thái reset, đổi bộ chia `FCLK0_CTRL (0xF8000170)` rồi thả reset
([set_fclk0.tcl](scripts/set_fclk0.tcl)). Bản sao `program_zedboard_fclk.tcl` chứa hook được sinh trong thư mục log;
file gốc không bị sửa. Chỉ cho phép tần số ≤ 100 MHz, vì timing chỉ đóng ở 100 MHz.
Lưu ý khi đọc kết quả: thanh ghi `PERF_CLK_HZ` là hằng 100 MHz nằm trong bitstream, nên cột `NPU HW (us)` của bảng GEMM
phải nhân thêm `100/f`. `PL Cycles` và thời gian MNIST (đo bằng global timer của ARM) vẫn đúng.

Log được ghi vào `reports/board_run/<timestamp>/`: `xsdb.log`, `uart.log`, `summary.json`
(kết quả + hash artifact đã nạp). Đây là bằng chứng để đóng cổng `OPEN P2`.

## 3. Kết quả mong đợi

- XSDB in `ZEDBOARD HARDWARE RESULT : PASS`, MLP 99/100, CNN 97/100, 0 mismatch, 4 IRQ.
- UART in bảng GEMM benchmark rồi kết quả 100 ảnh MNIST.
- LED: `LD0` nháy (heartbeat), `LD4/LD5/LD6` chớp trong lúc chạy, `LD2` Done, `LD3` phải tắt.

## 4. Phần B: demo suy luận qua JTAG (chạy sau khi phần A PASS)

Firmware riêng [`sw/zedboard_demo_app.c`](sw/zedboard_demo_app.c) (ELF regression giữ nguyên) chạy vòng lặp:
dừng ở breakpoint `zb_demo_sync` → XSDB ghi lô ảnh vào DDR non-cacheable → NPU chạy MLP/CNN
(Turbo) + CPU đối chiếu bit-exact → XSDB đọc kết quả. XSDB chỉ truy cập bộ nhớ khi CPU đang dừng.
Giao thức: [`sw/zedboard_demo_protocol.h`](sw/zedboard_demo_protocol.h), server: [`scripts/demo_server.tcl`](scripts/demo_server.tcl).

```powershell
python fpga\zedboard\sw\build_demo_firmware.py --host      # build ELF demo (+ bản mô phỏng WSL)
fpga\zedboard\scripts\demo.cmd builtin                     # 100 ảnh có sẵn trong firmware
fpga\zedboard\scripts\demo.cmd images so7.png anh_3.jpg    # ảnh chữ số của bạn (giấy trắng/mực đen OK)
fpga\zedboard\scripts\demo.cmd mnist --count 10000         # toàn bộ tập test MNIST (~5 lô x 2048)
fpga\zedboard\scripts\demo.cmd --host mnist                # không cần board: mô phỏng trong WSL
```

**Web vẽ chữ số:** chạy `fpga\zedboard\scripts\web.cmd`, trình duyệt sẽ mở http://127.0.0.1:8000.
Vẽ một chữ số, nhấc bút là ảnh tự gửi qua JTAG; khứ hồi khoảng 0,1 s. Trang hiển thị dự đoán MLP/CNN,
logits, cờ bit-exact và thời gian NPU/CPU. Mỗi ảnh vẽ được lưu vào `reports/board_run/web_<thời gian>_board/`.
Thêm `--host` để chạy không cần board. Phím tắt: Enter để chạy, Esc để xoá, phím 0–9 để chọn đáp án.
Nhấn Ctrl+C để dừng server. Không chạy song song với `bringup.cmd` hay `demo.cmd`, vì cả hai cùng dùng JTAG.

Tuỳ chọn (đặt trước tên chế độ): `--nets mlp,cnn`, `--no-cpu-ref`, `--std` (đường ABI 1.0 thay vì Turbo),
`--pl-mhz 50`, `--batch N`. Kết quả: `reports/board_run/demo_<thời gian>_<board|host>/` gồm `results.csv`,
`summary.json`, `xsdb_demo.log` và ảnh đã tiền xử lý `pre_*.png`.

Kết quả mô phỏng host đã kiểm tra (20/11/2026): 100 ảnh có sẵn MLP 99, CNN 97; **toàn bộ 10 000 ảnh test
MLP 97,45 %, CNN 97,59 %**, bit-exact 10 000/10 000 với CPU. Thời gian ở chế độ `--host` là đồng hồ PC, không phải board.

## 4b. Self-test độ bền (đường lỗi, phục hồi, giới hạn kích thước)

```bat
python fpga\zedboard\sw\build_selftest_firmware.py
fpga\zedboard\scripts\selftest.cmd
```

Lệnh này nạp cùng bitstream nhưng chạy ELF riêng `zedboard_npu_selftest.elf`, mất khoảng 10–30 s.
Bộ test gồm 10 nhóm:
- G0: kiểm tra cơ bản.
- G1: truy cập MMIO sai, mong đợi SLVERR.
- G2: lỗi validation, mã lỗi 1/2/3/4/9.
- G3: hành vi khi NPU đang BUSY.
- G4: soft reset giữa job.
- G5: isolation, gồm ISOLATE, ACK, RECOVER, RELEASE.
- G6: giới hạn M=1024, N=256, K=4096 và đúng 65 536 action.
- G7: 40 job ngẫu nhiên.
- G8: giá trị cực trị.
- G9: ngắt GIC.

Kết quả lưu ở `reports/board_run/selftest_<thời gian>/uart.log`; mỗi test in một dòng `[PASS]` hoặc `[FAIL]`.
Firmware tự bắt data abort do SLVERR gây ra, nên các dòng "W ... (read-only)" PASS nghĩa là phần cứng đã từ chối đúng.

Muốn chạy thử không cần board (firmware này chạy trên RTL qua Verilator, khoảng 1–3 phút):
```bash
cd fpga/zedboard/sim/vp && cmake -S . -B ~/.cache/zb_vp_selftest_build && cmake --build ~/.cache/zb_vp_selftest_build --target zedboard_vp_selftest && ~/.cache/zb_vp_selftest_build/zedboard_vp_selftest
```

## 5. Xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp |
|---|---|
| `No Digilent/FTDI JTAG device` | Cáp vào nhầm `J14`, cáp chỉ sạc, nguồn tắt |
| `Cypress USB-UART present but no COM port` | Thiếu driver Cypress USB-Serial: Device Manager > Update driver (Windows Update) |
| `JTAG probe failed` | Jumper boot sai, Vivado HW Manager đang giữ cáp, cần tắt/bật nguồn board |
| `MAILBOX NOT INITIALIZED` | Firmware không chạy tới `main` (ps7_init lỗi DDR): tắt/bật nguồn, chạy lại |
| `CPU EXCEPTION ... PC/FSR/FAR` | Abort trong firmware: tra PC bằng `arm-none-eabi-addr2line -e sw/build/zedboard_npu_mnist.elf <PC>` |
| UART im lặng nhưng XSDB PASS | Sai cổng COM: dùng `-ComPort` |
| Treo ở `fpga -file` | Dùng cáp USB khác / cổng USB 2.0, tắt/bật nguồn |
