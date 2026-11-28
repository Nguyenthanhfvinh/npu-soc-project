# Kết quả chạy trên ZedBoard: chỉ mục log và số liệu cho báo cáo (20/11/2026)

Phân tích chi tiết nằm trong [BOARD_EVALUATION_20261120.md](BOARD_EVALUATION_20261120.md).
File này dùng để tra nhanh: mỗi kết quả nằm ở thư mục nào, và nên chụp dòng nào để đưa vào báo cáo.

> Ghi chú 22/11/2026: sau các lượt chạy dưới đây, driver đã được thêm timeout 2 s ở chế độ IRQ và selftest có thêm ca mất ngắt
> (xem `fpga/zedboard/README.md` mục 4). Các log trong thư mục này ghi các lần chạy ngày 20/11.

Board: ZedBoard xc7z020clg484-1, boot qua JTAG, UART COM6 115200 8N1, PL 100 MHz (FCLK0), DDR3 533 MHz.

## 1. Phiên bản phần cứng và phần mềm

| Tên | Bitstream (SHA-256) | ELF | Ghi chú |
|---|---|---|---|
| **v1** (ABI 1.0) | `4ac73e3e…`, lưu ở `../soc_100mhz_v1_baseline/` | regression `22ed6015…` | Bản gốc |
| **v2** (DMA pipe + trim K) | `17d73d19…`, lưu ở `../soc_100mhz/` | regression `9c09be50…`, self-test `7360544c…` | Bản hiện tại |

Vivado v2: WNS +0,533 ns, WHS +0,035 ns; 12 744 LUT (24 %), 10 650 FF (10 %), 3 BRAM, 3 DSP; 0 lỗi DRC.
Nguồn: `../soc_100mhz/timing_summary.txt`, `utilization_summary.txt`, `drc.txt`.

## 2. Chỉ mục các lần chạy (theo thời gian)

| Thư mục | Bitstream | Nội dung | Kết quả | Nên chụp |
|---|---|---|---|---|
| `demo_20261120_111908_host/` | — (mô phỏng host) | 10 000 ảnh MNIST, không cần board | MLP 97,45 %, CNN 97,59 % | — |
| `20261120_135008/` | v1 | Phần A, regression | PASS | `uart.log`: bảng GEMM và MNIST |
| `demo_20261120_135219_board/` | v1 | Demo 100 ảnh | MLP 99, CNN 97, bit-exact 100/100 | `summary.json` |
| `20261120_135235/` | v1 | Phần A, lặp lại | PASS (lệch 0,03 %) | — |
| `20261120_135256/` | v1 | Phần A ở PL 50 MHz | PASS | `uart.log` (so với 100 MHz) |
| `demo_20261120_135512_board/` | v1 | **10 000 ảnh MNIST** | MLP 97,45 %, CNN 97,59 %, bit-exact 10 000/10 000 | `summary.json` |
| `demo_20261120_135846_board/` | v1 | 40 ảnh chữ viết tay | 37/40 cả hai mạng | ảnh `pre_*.png` |
| `web_20261120_140109_board/`, `web_..._140138_board/` | v1 | Web vẽ chữ số | dự đoán đúng | `*_drawn.png`, `*_pre28.png` |
| `demo_20261120_141409_board/` | v1 | Firmware CNN mới trên bitstream v1 | CNN 1 552 → 985 µs | — |
| `demo_20261120_142813_board/` | v1 | Firmware mới tự nhận ra bitstream cũ (`dma_opts=0x0`) | bit-exact | — |
| `20261120_143908/` | **v2** | Phần A trên v2 | PASS | `uart.log`: bảng GEMM v1 và v2 |
| `demo_20261120_143929_board/` | v2 | Demo 100 ảnh (`dma_opts=0xC`) | MLP 390 µs, CNN 656 µs | `summary.json` |
| `demo_20261120_144217_board/` | v2 | **10 000 ảnh MNIST** | 97,45 % / 97,59 %, bit-exact 10 000/10 000 | `summary.json` |
| `selftest_20261120_162041/` | v2 | Self-test lần 1 | 177/185 (8 fail do lỗi trong test) | — |
| `selftest_20261120_162450/` | v2 | **Self-test độ bền** | **185/185 PASS** | `uart.log`, `xsdb.log` |

Thư mục phần A và self-test có `uart.log` (output đầy đủ của firmware), `xsdb.log` (JTAG và mailbox) và `summary.json`.
Thư mục demo có `results.csv` (một dòng cho mỗi ảnh), `summary.json` và `xsdb_demo.log`.

Log mô phỏng nằm ở [`../sim_logs/`](../sim_logs/):

| File | Nội dung |
|---|---|
| `regression_20261120_after_sva_fix.log` | Regression đầy đủ: P4 golden, SVA, testbench subsystem (option × shape, latency + stall), 100 ảnh MNIST trên host. PASS |
| `vp_selftest_final_PASS_184.log` | Self-test chạy trên RTL qua Verilator (SystemC VP): 184/184 |
| `vp_selftest_run0_sva_failure.log` | Lần VP đầu: assertion `SVA_DMA_pipe_ar_stable` báo lỗi (đã sửa) |
| `vp_selftest_run2_iso_expectation.log` | VP: hành vi isolate về IDLE (kỳ vọng của test đã được sửa) |
| `vivado_v2_build.log` | Log build Vivado bản v2 |
| `../verification.json` | Hash SHA-256 của mọi input và kết quả regression |

## 3. Số liệu chính để đưa vào báo cáo

### 3.1 Tính đúng đắn

| Kiểm tra | Kết quả |
|---|---|
| MNIST 10 000 ảnh, v1 và v2 | MLP **97,45 %**, CNN **97,59 %**, bit-exact với CPU **10 000/10 000**; v1, v2 và host cho cùng dự đoán |
| GEMM 16³ … 256³ | Bit-exact ở cả v1 và v2 |
| Self-test độ bền (v2) | **185/185**: 43 truy cập sai bị SLVERR; 19 job sai báo đúng mã lỗi; soft reset 14/14; isolation 13/13; giới hạn M=1024, N=256, K=4096 và 65 536 action; 40 job ngẫu nhiên; giá trị cực trị; IRQ |
| Ảnh chữ viết tay | 37/40 (92,5 %); 3 ảnh sai là do mô hình, phần cứng vẫn bit-exact 40/40 |

### 3.2 Hiệu năng GEMM (chu kỳ PL ở 100 MHz; nguồn `20261120_143908/uart.log`)

| Shape | v1 | v2 | v2 nhanh hơn v1 | v2 so với CPU tốt nhất |
|---|---|---|---|---|
| 16×16×64 | 2 498 | 1 675 | 1,49× | 7,1× |
| 64×64×64 | 39 909 | 26 854 | 1,49× | 6,5× |
| 128×128×128 | 243 086 | 155 251 | 1,57× | 8,6× |
| 256×256×256 | 1 640 846 | 998 419 | 1,64× | 25× |

256³ đạt 16,8 MAC/chu kỳ (v1 đạt 10,2), so với đỉnh 64 của mảng 8×8.
"CPU tốt nhất" là vòng lặp vô hướng nhanh hơn trong hai cách i-j-k và i-k-j, biên dịch -O2, chưa dùng NEON.

Job lớn nhất trong self-test (`selftest_20261120_162450/uart.log`, nhóm G6):

| Shape | v1 | v2 | v2 nhanh hơn v1 |
|---|---|---|---|
| 1024×8×4096 | 27,3 ms | 15,5 ms | 1,76× |
| 512×256×640 (65 536 action) | 73,1 ms | 42,1 ms | 1,74× |

### 3.3 Suy luận MNIST, mỗi ảnh (trung vị trên 10 000 ảnh)

| Mạng | CPU A9 | NPU v1 | NPU v2 | v2 so với CPU |
|---|---|---|---|---|
| MLP 784→100→10 | 1 520 µs | 674 µs | **391 µs** | 3,89× |
| CNN Conv3×8→Pool→FC10 | 904 µs | 1 552 µs | **654 µs** | 1,38× (v1 chậm hơn CPU, 0,58×) |

### 3.4 Các lỗi tìm được nhờ test

| Lỗi | Phát hiện bằng | Cách xử lý |
|---|---|---|
| Assertion v2 `SVA_DMA_pipe_ar_stable/w_stable` chặt hơn hợp đồng P4 | Self-test chạy trên VP | Sửa assertion; không phải lỗi phần cứng, bitstream không đổi |
| Test isolate in UART giữa START và ISOLATE, nên job v2 xong trước khi bị isolate | Board, self-test lần 1 | Bỏ lệnh in, chạy lại 185/185 |
| Baseline CPU i-k-j chậm hơn i-j-k ở shape nhỏ, làm cột "v2 Spd" trên UART bị thổi phồng | Phân tích | Báo cáo dùng CPU tốt nhất (mục 3.2) |

## 4. Gợi ý ảnh chụp cho báo cáo

1. **Self-test PASS:** cuối `selftest_20261120_162450/uart.log` (dòng `SELFTEST SUMMARY: 185 passed, 0 failed`) và cuối `xsdb.log` (`SELFTEST HARDWARE RESULT : PASS`).
2. **Truy cập sai bị SLVERR:** nhóm G1 trong `uart.log` (các dòng `[PASS] W ... (read-only)`).
3. **Mã lỗi validation:** nhóm G2, các dòng `status=4 ERROR_CODE=… (exp …)`.
4. **Soft reset và isolation:** nhóm G4/G5, các dòng `abort at action … -> status 16, HP0 drained … rerun bit-exact`.
5. **Bảng GEMM v1 và v2:** `20261120_143908/uart.log`, phần `[1] PURE GEMM BENCHMARK`.
6. **MNIST 10 000 ảnh:** `demo_20261120_144217_board/summary.json`, hoặc output terminal của `demo.cmd mnist --count 10000`.
7. **Timing và tài nguyên FPGA:** `../soc_100mhz/timing_summary.txt` (Design Timing Summary) và `utilization_summary.txt`.
8. **Web demo:** chụp trình duyệt khi chạy `scripts\web.cmd`, kèm ảnh `web_*/000x_drawn.png`.

## 5. Cách chạy lại (mỗi lệnh đều nạp board)

```bat
fpga\zedboard\scripts\bringup.cmd                          :: phần A, regression
fpga\zedboard\scripts\demo.cmd mnist --count 10000         :: phần B, 10 000 ảnh
fpga\zedboard\scripts\selftest.cmd                         :: self-test độ bền
fpga\zedboard\scripts\web.cmd                              :: web vẽ chữ số
```
Chạy không cần board: `wsl python3 fpga/zedboard/sim/run_regression.py`; self-test trên VP xem mục 4b của `BRINGUP_CHECKLIST.md`.

## 6. Chưa kiểm tra

- Chạy liên tục thời gian dài (soak), nhiệt độ.
- Công suất: chưa đo dòng; có thể dùng Vivado power report làm ước lượng.
- Firmware chưa tự chọn CPU baseline tốt nhất cho từng shape; báo cáo đã dùng số đã hiệu chỉnh.
