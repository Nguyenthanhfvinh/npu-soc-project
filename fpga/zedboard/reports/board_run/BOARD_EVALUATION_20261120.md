# Đánh giá chạy trên ZedBoard thật — 20/11/2026

Board: ZedBoard xc7z020clg484-1, boot JTAG (JP7..JP11 = GND), UART J14 = COM6.
Mục 1–6 dùng bản v1 (bitstream `4ac73e3e…`, ELF `22ed6015…`; được lưu ở `reports/soc_100mhz_v1_baseline/`).
Mục 7–8 dùng bản v2 (bitstream `17d73d19…`, ELF regression `9c09be50…`, ELF self-test `7360544c…`).
Hash khớp `reports/verification.json`. Chỉ mục toàn bộ log và số liệu tóm tắt nằm ở [README.md](README.md).

**Tóm tắt:** tính đúng đắn đạt (MNIST 10 000 ảnh bit-exact, self-test độ bền 185/185). Tối ưu v2 cho GEMM
nhanh hơn 1,5–1,8×, MLP 3,89× và CNN 1,38× so với CPU. Chưa kiểm tra: công suất và chạy liên tục thời gian dài.

## Các lần chạy

| Thư mục | Nội dung | PL clock | Kết quả |
|---|---|---|---|
| `20261120_135008/` | Phần A (người dùng chạy) | 100 MHz | PASS |
| `demo_20261120_135219_board/` | Phần B `demo.cmd builtin` | 100 MHz | MLP 99/100, CNN 97/100, bit-exact 100/100 |
| `20261120_135235/` | Phần A (lặp lại) | 100 MHz | PASS |
| `20261120_135256/` | Phần A, `-PlClockMHz 50` | 50 MHz | PASS |
| `demo_20261120_111908_host/` | Phần B mô phỏng WSL, 10 000 ảnh | — | MLP 97,45 %, CNN 97,59 %, bit-exact 10 000/10 000 |
| `demo_20261120_135512_board/` | Phần B, 10 000 ảnh (v1) | 100 MHz | MLP 97,45 %, CNN 97,59 %, bit-exact 10 000/10 000 |
| `demo_20261120_135846_board/` | Phần B, 40 ảnh chữ viết tay (v1) | 100 MHz | 37/40 cả hai mạng, bit-exact 40/40 |
| `20261120_143908/` | Phần A trên **v2** | 100 MHz | PASS, GEMM nhanh hơn 1,49–1,64× |
| `demo_20261120_143929_board/` | Phần B, 100 ảnh (v2) | 100 MHz | MLP 390 µs, CNN 656 µs, bit-exact 100/100 |
| `demo_20261120_144217_board/` | Phần B, 10 000 ảnh (v2) | 100 MHz | 97,45 % / 97,59 %, bit-exact 10 000/10 000 |
| `selftest_20261120_162450/` | Self-test độ bền (v2) | 100 MHz | 185/185 PASS |

Mỗi thư mục phần A có: `uart.log` (bảng benchmark đầy đủ), `xsdb.log`, `xsdb_stderr.log` (rỗng), `summary.json`
(kết quả, cổng COM, bộ chia FCLK0, hash artifact). Thư mục demo có: `results.csv` (từng ảnh), `summary.json`, `xsdb_demo.log`.

## 1. Tính đúng đắn: ĐẠT

- MLP 99/100, CNN 97/100, 0 sai khác bit so với golden model, IRQ 61 nhận đủ 4/4. Kết quả giống nhau ở 100 MHz và 50 MHz.
- Chạy lặp lại ổn định: số chu kỳ PL ở GEMM 256³ là 1 646 631 và 1 647 040 (lệch 0,03 %, do DDR refresh và tranh chấp bus).
- Đã xác nhận trên phần cứng: AXI-Lite/CSR, DMA HP0, mảng tính toán 8×8, ping-pong (có overlap > 0), A-broadcast,
  bộ đếm hiệu năng, IRQ, breakpoint và truyền dữ liệu qua JTAG của bản demo.
- Isolation supervisor, các đường lỗi, phục hồi sau soft reset và giới hạn kích thước: đã kiểm tra ở mục 8.
- Chưa kiểm tra: công suất, chạy liên tục thời gian dài.

## 2. Hiệu năng GEMM (100 MHz)

| Shape | CPU A9 | NPU | Speedup | MAC/chu kỳ (đỉnh 64) |
|---|---|---|---|---|
| 16×16×64 | 118 µs | 24,9 µs | 4,7× | 6,6 |
| 64×64×64 | 1 732 µs | 399 µs | 4,3× | 6,6 |
| 128×128×128 | 13,4 ms | 2,44 ms | 5,5× | 8,6 |
| 256×256×256 | 911 ms | 16,5 ms | (55×, không dùng) | 10,2 (≈16 %) |

Không nên trích con số 55× ở 256³ làm speedup. CPU chạy 256³ chậm hơn 128³ tới 68 lần, trong khi lý thuyết chỉ khoảng 8 lần.
Phần chênh này đến từ cache thrashing trong code tham chiếu trên CPU. Speedup đáng tin là khoảng 4–5,5×.

## 3. Phân tích bằng cách đổi tần số (DDR cố định 533 MHz)

| Chỉ số | 100 MHz | 50 MHz | Nhận xét |
|---|---|---|---|
| Chu kỳ PL, GEMM 256³ | 1 646 631 | 1 452 176 | Chỉ giảm 12 %, nên phần lớn thời gian nằm trong PL, không phải nghẽn băng thông DDR |
| MLP-Turbo, 100 ảnh | 67,1 ms | 111,4 ms | Khoảng 66 % thời gian phụ thuộc PL; nhanh hơn CPU 2,3× |
| CNN-Turbo, 100 ảnh | 155,8 ms | 205,2 ms | Chỉ khoảng 32 % phụ thuộc PL; khoảng 106 ms là chi phí phía CPU |

Mô hình dùng để tách: T = T_cpu + T_pl, trong đó T_pl tăng gấp đôi khi PL chạy 50 MHz.

Kết luận:
- Mảng 8×8 đang được dùng khoảng 10–16 %. Nút thắt là nạp tile và DMA trong PL. Ping-pong mới che được khoảng 14 % số chu kỳ.
  Hướng cải thiện là tăng overlap và mở rộng DMA.
- CNN chậm hơn CPU (0,58×) chủ yếu vì phần mềm: im2col, bảo trì cache, và cấu hình CSR cho nhiều GEMM nhỏ.
  Hướng cải thiện là gộp batch, bỏ im2col trên CPU, và giảm số lần flush cache.
- Ở 50 MHz, firmware vẫn in "PL Clock = 100 MHz" vì `PERF_CLK_HZ` là hằng số trong bitstream.
  Khi đó cột "NPU HW (us)" phải nhân 2.

## 4. Phần B trên board (`demo_20261120_135219_board/`)

Kết quả: MLP 99/100, CNN 97/100, bit-exact 100/100.
- Thời gian mỗi ảnh, MLP: NPU 674 µs (PL 605 µs), CPU 1 519 µs, nhanh hơn 2,25×.
- Thời gian mỗi ảnh, CNN: NPU 1 552 µs (PL 632 µs), CPU 908 µs, bằng 0,58× CPU.

## 5. Phần B: toàn bộ 10 000 ảnh test MNIST trên board (`demo_20261120_135512_board/`)

| Mạng | Độ chính xác | Bit-exact với CPU | NPU / ảnh (trung vị) | CPU / ảnh | Speedup |
|---|---|---|---|---|---|
| MLP 784→100→10 | **97,45 %** (9 745) | 10 000/10 000 | 674 µs (PL 605 µs) | 1 520 µs | 2,25× |
| CNN Conv3x8→Pool→FC10 | **97,59 %** (9 759) | 10 000/10 000 | 1 552 µs (PL 631 µs) | 910 µs | 0,59× |

- So với bản mô phỏng host (`demo_20261120_111908_host/`), dự đoán của board giống hệt ở **0/10 000 ảnh khác nhau**,
  xét cả 4 cột: MLP/CNN, NPU/CPU.
- Thời gian rất ổn định trên 10 000 ảnh: MLP từ 670,5 đến 676,9 µs, CNN từ 1 541 đến 1 562 µs (dao động ±0,7 %).
- Tổng thời gian chạy là 72,5 s, gồm cả việc truyền ảnh qua JTAG (5 lô, mỗi lô tối đa 2 048 ảnh).

## 6. Phần B: ảnh chụp chữ số kiểu viết tay (`demo_20261120_135846_board/`)

Bộ thử: 40 ảnh JPEG 480×640 trong `sw/demo/samples_handwritten/`. Mỗi chữ số 0–9 được tạo bằng 4 font viết tay
(Ink Free, Segoe Print, Lucida Handwriting, Segoe Script). Ảnh có mực đậm trên giấy trắng, ánh sáng không đều,
xoay ±12°, làm mờ và thêm nhiễu. Đây là ảnh tổng hợp, chưa phải ảnh chụp thật.

| Mạng | Độ chính xác | Bit-exact với CPU |
|---|---|---|
| MLP | 37/40 (92,5 %) | 40/40 |
| CNN | 37/40 (92,5 %) | 40/40 |

Ba ảnh sai giống nhau ở cả hai mạng:
- `1_segoeprint` và `1_segoescript` bị nhận thành 2. Chữ "1" có gạch chân đế, kiểu này hầu như không có trong MNIST.
- `0_inkfree` bị nhận thành 9. Nét bắt đầu có móc ở đỉnh trông giống đuôi số 9.

Đây là giới hạn của mô hình được huấn luyện trên MNIST, không phải lỗi phần cứng: NPU vẫn bit-exact với CPU ở 40/40 ảnh.
Ảnh sau tiền xử lý được lưu là `pre_*.png`.

## 7. Tối ưu v2: DMA pipelined + đọc trimmed + firmware CNN (`20261120_143908/`, `demo_20261120_143929_board/`)

Thay đổi:
- RTL (bit `17d73d19…`). Thêm `OPT_DMA_PIPE`: cho phép tối đa 4 read burst cùng chờ phản hồi, ghi C 1 beat mỗi chu kỳ.
  Thêm `OPT_TRIM_K`: khi đọc A/B chỉ lấy `valid_k*8` byte. Hai option được bật bằng bit 2 và 3 của `EXT_CTRL`.
  Mặc định cả hai đều tắt, khi đó engine giống ABI 1.0 đến từng chu kỳ.
- Firmware. Đọc C theo burst 32 B. Chạy max-pool trước rồi mới requant: 1 352 phép requant thay vì 5 408,
  kết quả vẫn bit-exact vì M0 > 0. Requant ghi thẳng vào buffer A của lớp FC.
- Vivado: WNS +0,533 ns, WHS +0,035 ns, 12 744 LUT (tăng 296), 10 650 FF (tăng 211), BRAM và DSP giữ nguyên, 0 lỗi DRC.
- Regression: golden P4 (chạy ở chế độ v1), VAL1/VAL2, testbench subsystem với ma trận 6 option × 3 shape
  có latency và stall ngẫu nhiên, cùng 100 ảnh MNIST trên host. Tất cả PASS.

GEMM trên board. Cả hai chế độ đều được kiểm tra bit-exact với CPU:

| Shape | v1 PL cycle | v2 PL cycle | v2 nhanh hơn v1 |
|---|---|---|---|
| 16×16×64 | 2 498 | 1 675 | 1,49× |
| 64×64×64 | 39 909 | 26 854 | 1,49× |
| 128×128×128 | 243 086 | 155 251 | 1,57× |
| 256×256×256 | 1 640 846 | 998 419 | 1,64× (đạt 16,8 MAC/cycle, trước là 10,2) |

Về CPU baseline: firmware mới dùng vòng lặp i-k-j. Vòng i-j-k cũ nhanh hơn ở các shape nhỏ
(118 / 1 732 / 13 410 µs) nhưng chậm ở 256³ (911 ms, i-k-j 254 ms). Nếu lấy CPU tốt nhất trong hai cách,
NPU v2 nhanh hơn 7,1× / 6,5× / 8,6× / 25×. Cả hai CPU baseline đều là code vô hướng -O2, chưa dùng NEON.

MNIST, chạy Turbo trên 100 ảnh:

| | v1 (trước) | v2 | Cải thiện |
|---|---|---|---|
| MLP, 100 ảnh | 67,1 ms | **38,8 ms** | 1,73× (nhanh hơn CPU 3,95×) |
| CNN, 100 ảnh | 155,8 ms | **66,3 ms** | 2,35× (nhanh hơn CPU 1,37×; trước đây chậm hơn CPU) |
| Demo MLP / ảnh | 674 µs (PL 605) | **390 µs** (PL 330) | 1,73× |
| Demo CNN / ảnh | 1 552 µs (PL 631) | **656 µs** (PL 302) | 2,37× |

Độ chính xác giữ nguyên: MLP 99/100, CNN 97/100, bit-exact 100/100, IRQ 4/4.
Bitstream v1 để so sánh được lưu ở `reports/soc_100mhz_v1_baseline/`.

### 7b. v2 trên toàn bộ 10 000 ảnh MNIST (`demo_20261120_144217_board/`)

| Mạng | Độ chính xác | Bit-exact | NPU / ảnh (v1 → v2) | So với CPU |
|---|---|---|---|---|
| MLP | 97,45 % | 10 000/10 000 | 674 → **391 µs** | 3,89× |
| CNN | 97,59 % | 10 000/10 000 | 1 552 → **654 µs** | 1,38× |

So với lượt chạy v1 (`demo_20261120_135512_board/`), các dự đoán (MLP/CNN, NPU/CPU) không khác nhau ở ảnh nào trong 10 000 ảnh.

## 8. Self-test độ bền: đường lỗi, phục hồi, giới hạn (`selftest_20261120_162450/`): ĐẠT 185/185

Dùng ELF riêng `zedboard_npu_selftest.elf`, chạy cùng bitstream v2 `17d73d19…`, tổng thời gian 6,3 s.
Chạy lại bằng `scripts\selftest.cmd`. Firmware cài một handler data abort riêng, nên những truy cập
bị phần cứng từ chối bằng SLVERR được đếm lại thay vì làm treo CPU.

| Nhóm | Nội dung | Kết quả |
|---|---|---|
| G1 MMIO sai | 28 truy cập: ghi vào thanh ghi chỉ đọc, giá trị lệnh không hợp lệ, offset không tồn tại, trang 0x3000/0xFFFC, ghi từng byte (WSTRB≠0xF), lệnh ISO sai thứ tự | Cả 28 trả SLVERR; trạng thái NPU không đổi (43 abort bị bắt trong toàn bộ test) |
| G2 Validation | 19 job sai: M/N/K = 0 hoặc vượt giới hạn, 71 680 action, địa chỉ lệch, tràn 64-bit, buffer chồng nhau, ngoài vùng DMA, B_HI≠0, A nằm trong vùng code | Mã lỗi 1/2/3/4/9 đúng, IRQ_STATUS bit 1 bật, JOBS không tăng, không ghi vào bộ nhớ. A_BROADCAST làm thay đổi kích thước vùng A: cùng bộ địa chỉ, chế độ ABI báo lỗi 4, chế độ broadcast được nhận |
| G3 Khi đang BUSY | START khi BUSY hoặc DONE bị từ chối (REJECT=1). Ghi M/A/K khi BUSY bị SLVERR, giá trị không đổi. Đổi EXT_CTRL giữa chừng không ảnh hưởng job | Job 256³ vẫn bit-exact |
| G4 Soft reset | Khi IDLE (xoá cấu hình), khi DONE, và giữa job ở 4 thời điểm × 3 chế độ (v1, TRIM+PIPE, BCAST+TRIM+PIPE) | Lần nào cũng về IDLE, HP0 trống, không còn đọc/ghi treo, không ghi tràn khỏi C, job kế tiếp bit-exact |
| G5 Isolation | Khi IDLE và giữa job ở 4 thời điểm × 3 chế độ: ISOLATE → ACK (epoch +1) → SOFT_RESET không vượt qua được → START bị từ chối → RELEASE trước RECOVER bị SLVERR → RECOVER (0x7) → START trước RELEASE bị từ chối → RELEASE | 13/13 PASS; job chạy lại sau đó bit-exact |
| G6 Giới hạn | 1×1×1, các shape lẻ (7×9×63, 9×7×65, 13×27×300, 33×17×129), 1×256×1, M=1024, 8×256×4096, 1024×8×4096, 1024×256×64, 1023×255×255, 512×256×640 (đúng 65 536 action) | Bit-exact ở mọi chế độ |
| G7 Ngẫu nhiên | 40 job với shape, chế độ ngẫu nhiên và địa chỉ B/C lệch 8 B để burst cắt qua biên 4 KB | Bit-exact |
| G8 Cực trị | K=4096: A=B=-128 cho +67 108 864; A=-128, B=127 cho -66 584 576 | Bit-exact, accumulator int32 không tràn |
| G9 Ngắt | IRQ báo hoàn thành, IRQ báo lỗi (driver trả -1), mỗi job đúng một IRQ | 3/3 |

Job lớn nhất (đo bằng chu kỳ PL):

| Shape | v1 | v2 (TRIM+PIPE) | v2 nhanh hơn v1 |
|---|---|---|---|
| 1024×8×4096 | 27,3 ms | 15,5 ms | 1,76× |
| 1024×256×64 | 25,6 ms | 17,2 ms | 1,49× |
| 1023×255×255 (broadcast) | 66,3 ms | 39,3 ms | 1,68× |
| 512×256×640 (broadcast, 65 536 action) | 73,1 ms | 42,1 ms | 1,74× |

Hành vi cần ghi lại: khi isolate rơi vào lúc engine đang ở stage không dùng bus (COLLECT/COMPUTE), quá trình abort
tự xong ngay và CSR về **IDLE**. Trường hợp này gặp 1/13 lần trên board. Nếu stage đang chạy là DMA,
CSR giữ **QUIESCE** đến khi RECOVER (12/13 lần). Cả hai đều an toàn: START vẫn bị từ chối cho tới khi RELEASE.
Hành vi này có từ ABI 1.0, vì controller không thay đổi.

Các lỗi tìm được và đã sửa trong quá trình làm:
- Chạy trước trên VP (`sim/vp`, `zedboard_vp_selftest`, RTL qua Verilator với đúng firmware này, 184 test,
  không có test ghi từng byte) phát hiện assertion `SVA_DMA_pipe_ar_stable/w_stable` viết cho v2 chặt hơn hợp đồng
  P4 `SVA_04`: nó không cho rút AR/W khi gasket đã ACK isolation. Đã sửa assertion. Không phải lỗi phần cứng,
  vì SVA không được tổng hợp nên bitstream giữ nguyên. Regression chạy lại PASS.
- Lần chạy board đầu (`selftest_20261120_162041/`) có 177/185 PASS. 8 test isolate ở chế độ PIPE fail vì
  firmware in UART khoảng 4 ms giữa START và ISOLATE, đủ lâu để job PIPE chạy xong trước. Đây là lỗi của test;
  đã bỏ lệnh in và chạy lại được 185/185.
