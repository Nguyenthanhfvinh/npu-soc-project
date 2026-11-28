# Phụ lục: công thức, số liệu và cách diễn giải

> Kết quả ZedBoard hiện hành (20/11/2026): 185/185 selftest và đủ 10.000 ảnh MNIST. Xem [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) và [trạng thái nghiệm thu](../../PROJECT_STATUS_REPORT.md). Các mục CVA6/VCU118 mô tả phạm vi lịch sử.

## Phân biệt các bộ số MNIST

Project có ba bộ số MNIST khác nhau. Không ghép accuracy hoặc speedup giữa các dòng, vì tập ảnh,
CPU và firmware khác nhau.

| Bộ số | Tập ảnh | Nền tảng chạy | Ngày | Accuracy | Speedup toàn mạng so với CPU | Nguồn |
| --- | --- | --- | --- | --- | --- | --- |
| P3-04 trained | 100 ảnh/model, chọn trước | Mô hình golden + backend (mô phỏng) | 18/10/2026, chạy lại 22/11/2026 | MLP 99/100, CNN 97/100 | — | [P3-04](../../p3/04_trained_workloads/reports/EXECUTION_SUMMARY.md) |
| App MNIST trên CVA6 | 10 ảnh, mỗi chữ số 1 ảnh | RTL CVA6/Cheshire mô phỏng, clock mô hình 100 MHz, CPU RV64 | 18–19/11/2026 | MLP 9/10, CNN 8/10 | MLP 2,194×, CNN 1,134× | [benchmark_real_mnist](../benchmark_real_mnist/README.md) |
| **Board ZedBoard v2 (hiện hành)** | **10 000 ảnh test** | **Board thật: ARM Cortex-A9 + NPU PL 100 MHz** | **20/11/2026** | **MLP 97,45%, CNN 97,59%** | **MLP 3,89×, CNN 1,38×** | [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) |

Ghi chú:
- Chạy `demo.cmd builtin` trên board với cùng 100 ảnh của P3-04 cho lại đúng MLP 99/100, CNN 97/100.
- Ở cả ba bộ, NPU bit-exact với CPU. Accuracy là đặc tính của model, không phải của phần cứng.
- Benchmark 15/11 (pha HAL submit → ISR tối đa 68,59×; end-to-end base/fast 1,00–3,40×) đo trên mô phỏng
  CVA6 với IRQ, là thí nghiệm riêng, không thuộc bảng này.

<!-- CURRENT_20261118 -->
**R2 & ZedBoard hiện tại:** [trạng thái](../../PROJECT_STATUS_REPORT.md), [benchmark](../benchmark_20261111/README.md), [ZedBoard 100 MHz](../../fpga/zedboard/README.md).
Trên VCU118: Wrapper WNS +1,209 ns, hold +0,028 ns (6 045 FF, 7 DSP, 3 RAMB36E2, `lut_cells_by_prefix=15376`); toàn SoC Cheshire R2 setup +0,066 ns, hold +0,011 ns.
Trên **ZedBoard Zynq-7020 (`xc7z020clg484-1`)**: tối ưu vi kiến trúc nâng tần số từ 33,3 MHz (−12,075 ns @ 100 MHz) lên **100,0 MHz** ở cả OOC (+0,561 ns WNS) và **toàn SoC PS+PL (build v2 ngày 20/11: +0,533 ns WNS, +0,035 ns WHS, 12 744 LUT = 23,95%, 10 650 FF = 10,01%, 3 RAMB36E1, 3 DSP48E1)**, xuất `.bit`/`.xsa`/`.elf` và đã chạy trên board thật. Bản v1 ngày 18/11: +0,269 ns WNS, 12 448 LUT.
Bảng 4.1 giữ so sánh CSR **R1 lịch sử**. R2 A/B mỗi SRAM 1 024 B (hai bank 512 B), C 256 B; tổng 2 304 B.
Layout DDR, T/Q/S và byte mỗi action giữ nguyên. MLP base/fast 1,62×/3,20×,
CNN 1,00×/3,40× trên image 0; pha HAL→ISR tối đa 68,59×.
ASIC: 128 800 cell, 250 251,470 µm² synthesis; 312 118 µm² sau P&R; 48 diode;
TT +5,412118462/+0,001536882 ns setup/hold; DRC 0; EQY 648/648;
slow setup −5,909521040 ns, fast hold −0,038408888 ns chưa đạt.

Mốc rà soát: **18/11/2026**. Các phép tính trong phụ lục được suy từ
[RTL controller](../../p4/rtl/npu_controller.sv),
[layout V0](../architecture/ARCHITECTURE_AND_FLOW.md) và
[P1-05 phân tích hiệu năng](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md).
Số đo/record riêng được dẫn ngay ở bảng. Tất cả byte ở đây dùng B = byte,
không phải bit; MHz và ns dùng đồng hồ giả định 100 MHz khi quy đổi cycle.

## 1. Định nghĩa và giới hạn job

```text
MT = ceil(M/8)                    số nhóm hàng output
NT = ceil(N/8)                    số nhóm cột output
T  = MT × NT                     số output tile
Q  = ceil(K/64)                   số chunk cho mỗi output tile
S  = T × (3Q + 2)                controller action/job
MAC_hữu_ích = M × N × K
A_packed = B_packed = T × Q × 512 B
C_packed = T × 256 B
DDR_packed = T × (1024Q + 256) B
beat_dữ_liệu = DDR_packed / 8
hiệu_suất_vị_trí_PE = (M × N) / (64 × T)
```

`S` đếm READ_A, READ_B, COMPUTE cho từng K chunk và COLLECT, WRITE_C
cho mỗi output tile. Nó không đếm AXI burst hoặc clock. `DDR_packed`
chỉ tính payload DMA của NPU; không tính CPU pack/unpack, instruction
fetch, tranh chấp bus hoặc metadata. Chỉ job thỏa đồng thời
`M≤1024`, `N≤256`, `K≤4096`, `S≤65536`, alignment/range/overlap
mới được chấp nhận. `hiệu_suất_vị_trí_PE` chỉ là phần tử output có ích
trong lưới tile; chưa tính K fill/drain, CE stall hoặc bus utilization.

Ví dụ giới hạn action: `M=128,N=256,K=2688` cho `T=16×32=512`,
`Q=42`, `S=512×128=65 536`. Đây là **biên action** nhưng A/B packed
mỗi buffer dài `512×42×512=11 010 048 B`, vượt carve-out 4 MiB của
platform, nên HAL/platform từ chối. Không dùng ví dụ này làm job đã
thực thi thành công trên DDR. [CSR RTL](../../p4/rtl/npu_csr.sv),
[HAL suite](../../p4/platform_integration/README.md).

## 2. Ví dụ số học và tail

Ví dụ GEMM nhỏ `M=2,N=3,K=5` trong tài liệu kiến trúc:

```text
A = [ 1 -2  3  0  4 ]       B = [ 1  0  2 ]
    [-1  2  0  1 -3 ]           [ 0  1 -1 ]
                                [ 2 -1  0 ]
                                [ 1  1  1 ]
                                [-1  2  1 ]

C = [ 3  3  8 ]
    [ 3 -3 -6 ]
```

Vì `T=Q=1`, controller chạy 5 action. Có 6 output logic, nhưng
A/B vẫn mỗi khối 512 B và C tile 256 B. PE(0,0) tính
`1×1 + (−2)×0 + 3×2 + 0×1 + 4×(−1) = 3`.
Sáu output INT32 logic chỉ cần 24 B sau unpack. Ví dụ này cho thấy
**đúng số học** và **hiệu quả traffic** là hai câu hỏi khác nhau.
[Kiến trúc mục 11.1](../architecture/ARCHITECTURE_AND_FLOW.md).

Ví dụ tail lớn hơn `17×19×65`:

| Đại lượng | Phép tính | Kết quả |
| --- | --- | ---: |
| M tiles / N tiles | `ceil(17/8)` / `ceil(19/8)` | 3 / 3 |
| Output tiles T | `3×3` | 9 |
| K chunks Q | `ceil(65/64)` | 2 |
| Action S | `9×(3×2+2)` | 72 |
| READ_A / READ_B / COMPUTE | Mỗi loại `T×Q` | 18 / 18 / 18 |
| COLLECT / WRITE_C | Mỗi loại `T` | 9 / 9 |
| A packed / B packed | Mỗi buffer `9×2×512` | 9 216 B / 9 216 B |
| C packed | `9×256` | 2 304 B |
| Tổng DMA payload | `9×(1024×2+256)` | 20 736 B |
| MAC hữu ích | `17×19×65` | 20 995 |

Chunk K cuối chỉ dùng một phần tử nhưng vẫn chuyển 512 B A và 512 B B
cho từng tile. Nếu ba base đều page-aligned, 36 stage read ×4 burst
và 9 stage write ×2 burst cho **162 burst**. Nếu base chỉ căn 8 B,
số burst có thể cao hơn ở biên 4 KiB. Burst count khác action count.
[Kiến trúc mục 11.2](../architecture/ARCHITECTURE_AND_FLOW.md).

## 3. Trained workload: cấu trúc, tải và mức dùng PE

Các số dưới đây suy từ shape và công thức mục 1. Đây là **traffic layout
được yêu cầu**, không phải băng thông Vivado/bo đo được. MLP dưới đây là
graph trained `784→100→10`; tài liệu P1-05 có một ví dụ MLP hidden 128
cũ, không được lấy bảng của hidden 128 làm số đo của mạng trained này.
[P3-04](../../p3/04_trained_workloads/README.md).

| Layer | M×N×K | T | Q | Action S | MAC hữu ích | A packed | B packed | C packed | Tổng B | Vị trí PE hữu ích |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MLP FC1 | 1×100×784 | 13 | 13 | 533 | 78 400 | 86 528 | 86 528 | 3 328 | 176 384 | 12,0% |
| MLP FC2 | 1×10×100 | 2 | 2 | 16 | 1 000 | 2 048 | 2 048 | 512 | 4 608 | 7,8% |
| CNN Conv | 676×8×9 | 85 | 1 | 425 | 48 672 | 43 520 | 43 520 | 21 760 | 108 800 | 99,4% |
| CNN FC | 1×10×1352 | 2 | 22 | 136 | 13 520 | 22 528 | 22 528 | 512 | 45 568 | 7,8% |

Tổng hai GEMM của MLP: **79 400 MAC**, **180 992 B** packed DMA payload.
Tổng hai GEMM của CNN: **62 192 MAC**, **154 368 B**. NPU không xử lý
CPU bias/requant/ReLU/pool/im2col trong các con số MAC này. CNN Conv gần
đầy vị trí output nhưng `K=9`, nên mỗi A/B chunk chỉ dùng 9/64 word
trong SRAM sau khi đã chuyển đủ 512 B. MLP batch 1 ít hàng output,
vì vậy nhiều PE không có output logic để tính. Đây là phân tích hiệu
quả **không gian**; muốn có utilization theo thời gian phải đo waveform
hoặc counter với định nghĩa rõ. [P1-05](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md).

## 4. Số đo thời gian và tài nguyên

### 4.1. Wrapper NPU Vivado out-of-context

Nguồn: [timing report](../csr_width_20261021/TIMING_REPORT.md),
[record](../csr_width_20261021/verification.json). Clock 10 ns,
part `xcvu9p-flga2104-2L-e`, Vivado 2025.1.

| Chỉ tiêu sau route | Trước tối ưu CSR | Sau tối ưu CSR |
| --- | ---: | ---: |
| Setup WNS | −0,207 ns | **+0,885 ns** |
| Setup TNS | −40,448 ns | **0,000 ns** |
| Setup failing endpoints | 334 | **0** |
| Hold WHS | +0,043 ns | **+0,027 ns** |
| Hold failing endpoints | 0 | **0** |
| DRC errors | 0 | **0** |
| LUT | 11 216 | **10 680** |
| FF | 6 055 | **6 038** |
| DSP48E2 | 23 | **7** |
| RAMB36E2 | 3 | **3** |

Số này thuộc **wrapper NPU riêng**, không phải toàn SoC. `WNS>0` chỉ
cho biết các đường setup được constrain trong flow này đạt chu kỳ đã
đặt; nó không đo số MAC/s thực, băng thông DDR hoặc speedup. Việc DSP
sau route là 7 không có nghĩa array chỉ còn 7 PE; 64 PE là cấu trúc
RTL, còn DSP/LUT là ánh xạ công nghệ. Không trộn resource Vivado với
Yosys estimate `12 698 LUT, 6 462 FF, 74 DSP48E2, 3 RAMB36E2`
trong flow khác. [Báo cáo kỹ thuật](../PROJECT_ENGINEERING_REPORT.md).

### 4.2. Chu kỳ firmware trong mô phỏng

Nguồn: [metrics.json](../soc_boot_20261018/metrics.json). Dùng
`1 cycle = 10 ns` chỉ để quy đổi theo giả định 100 MHz của mô hình.

| Workload | Median cycle | Quy đổi giả định | Điều đã bao gồm |
| --- | ---: | ---: | --- |
| MLP trained | 507 372 | ≈5,074 ms | Firmware, CPU operators, bus/NPU và DDR model |
| CNN trained | 2 768 537 | ≈27,685 ms | Firmware, CPU im2col/pool, bus/NPU và DDR model |

Các số này không phải latency NPU thuần hoặc phép đo bo. Muốn tính
speedup cần CPU-only baseline chạy cùng tensor, cùng phạm vi đo và cùng
môi trường. Trần lý thuyết riêng mảng PE tại 100 MHz là
`64 MAC/clock × 100 triệu clock/s = 6,4 GMAC/s` **nếu** 64 PE đều
MAC mỗi clock; DMA, overhead CPU/HAL và collector làm tốc độ job thấp
hơn trần đó. Không ghi 6,4 GMAC/s là benchmark đã đo.

### 4.3. Toàn SoC FPGA trên VCU118 (Cheshire/CVA6)

Nguồn: [execution R2](../../fpga/vcu118/reports/closure_queue_locality_r2_verified_20261116_execution.json),
[acceptance](../../fpga/vcu118/reports/closure_queue_locality_r2_verified_20261116_acceptance.json).
R2 hiện tại đạt WNS +0,066 ns, hold +0,011 ns, DRC/blackbox 0 ở 100 MHz;
CPU gate đúng checkpoint PASS, 223 boot/mode, thường và -O. Chưa bitstream/board.
`closure_queue_spread_ui_r2` tháng 10 là tên lượt floorplan cũ, không phải
revision ping-pong R2 hiện tại.

### 4.4. Triển khai và tối ưu 100 MHz trên ZedBoard Zynq-7020 (`xc7z020clg484-1`)

Nguồn: [ZedBoard README](../../fpga/zedboard/README.md),
[OOC 100 MHz](../../fpga/zedboard/reports/ooc_100mhz/implementation.json),
[SoC PS+PL 100 MHz](../../fpga/zedboard/reports/soc_100mhz/implementation.json),
[regression](../../fpga/zedboard/reports/verification.json),
[khả thi baseline](../zedboard_feasibility/implementation.json).
Vivado 2025.1, part `xc7z020clg484-1`, chu kỳ 10,0 ns (100,0 MHz).

| Cấu hình triển khai | Tần số | Setup WNS | Hold WHS | Slice LUT | FF | RAMB36E1 | DSP48E1 | Trạng thái |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline chưa pipeline (OOC) | 100,0 MHz | −12,075 ns | +0,100 ns | 10 996 | 6 056 | 3 | 9 | Không đạt |
| Baseline chưa pipeline (OOC) | 33,3 MHz | +3,401 ns | +0,105 ns | 11 101 | 6 045 | 3 | 7 | Đạt ở 33,3 MHz |
| **Wrapper NPU tối ưu (OOC)** | **100,0 MHz** | **+0,561 ns** | **+0,086 ns** | **10 784** | **8 355** | **3** | **3** | **Đạt 100 MHz (DRC 0)** |
| Toàn SoC Zynq-7020 PS+PL, v1 (18/11) | 100,0 MHz | +0,269 ns | +0,029 ns | 12 448 (23,40%) | 10 439 (9,81%) | 3 (2,14%) | 3 (1,36%) | Baseline, đã chạy board |
| **Toàn SoC Zynq-7020 PS+PL, v2 (20/11, hiện hành)** | **100,0 MHz** | **+0,533 ns** | **+0,035 ns** | **12 744 (23,95%)** | **10 650 (10,01%)** | **3 (2,14%)** | **3 (1,36%)** | **Đã chạy board thật** |

Nhánh `fpga/zedboard/` giữ nguyên giao diện phần mềm ABI 1.0 (25 CSR ở `0x43C0_0000`), cửa sổ Isolation (`0x43C0_1000`) và mở rộng thêm trang `ZED1` (`0x43C0_2000`) chứa thanh ghi `OPT_A_BROADCAST` cùng 4 bộ đếm chu kỳ phần cứng 100 MHz (`CYCLES_LAST_JOB`, `CYCLES_COMPUTE`, `CYCLES_DMA`, `CYCLES_OVERLAP`). Do thêm tầng pipeline BRAM + thanh ghi tích 16-bit ở `npu_pe`, pha `COMPUTE` mỗi K-chunk là `valid_k + 16` chu kỳ (80 chu kỳ khi `valid_k = 64`, tăng 1 chu kỳ so với 79 chu kỳ của `p4/rtl`, đổi lại tần số xung nhịp tăng `3,0×` từ 33,3 MHz lên 100,0 MHz).

## 5. Ma trận bằng chứng và cách gọi đúng

| Bằng chứng | Kết quả đã ghi | Ngày record UTC | Câu phát biểu đúng |
| --- | --- | --- | --- |
| [P3-01 golden](../../p3/01_golden_model_vectors/reports/verification.json) | 20 vector độc lập | 22/11/2026 | Oracle số học/packing |
| [P3-04 trained](../../p3/04_trained_workloads/reports/verification.json) | 100 ảnh/model, 99/100 MLP, 97/100 CNN | 22/11/2026 | Accuracy subset và tensor parity backend |
| [P4 generic RTL](../../p4/reports/verification.json) | 70 actual RTL executions/mode; 20 vector, 21 CSR request | 15/11/2026 | RTL generic R2 PASS thường/-O |
| [HAL/RTL](../../p4/platform_integration/reports/verification.json) | 20 vector; 7 reject; 2 recovery; 200 mạng/400 GEMM/mode | 15/11/2026 | HAL điều khiển wrapper/PLIC/SRAM RTL PASS |
| [CPU/Cheshire](../soc_boot_20261018/verification.json) | 223 boot/mode, 400 trained GEMM và 2 300 tensor/mode | 15/11/2026 | Firmware RV64 chạy trên RTL simulation PASS |
| [Vivado NPU OOC](../csr_width_20261021/verification.json) | WNS +0,885 ns, hold +0,027 ns, DRC 0 | 23/10/2026 UTC | Wrapper riêng R1 trên VCU118 đạt 100 MHz |
| [ZedBoard 100 MHz v2](../../fpga/zedboard/reports/soc_100mhz/implementation.json) | SoC WNS +0,533 ns, hold +0,035 ns, `.bit`/`.xsa`/`.elf` | 20/11/2026 UTC | Toàn SoC Zynq-7020 PS+PL đạt 100 MHz |
| [Board ZedBoard](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) | Selftest 185/185; MNIST 10 000 ảnh, bit-exact 10 000/10 000; MLP 97,45%, CNN 97,59%; 3,89× / 1,38× | 20/11/2026 | Đã chạy trên board thật ở 100 MHz |
| [ZedBoard regression](../../fpga/zedboard/reports/verification.json) | 20 vector, 21 CSR, 9 nhóm, SVA, phân hệ, MNIST 99/100 và 97/100, 0 lệch bit | 22/11/2026 | RTL ZedBoard và driver có timeout PASS trong mô phỏng |
| [IP `npu_zynq:1.1`](../../ip_package/npu_zynq_v1.1/validation/validation.json) | Dựng SoC từ IP Catalog: +0,533/+0,035 ns, 12 744 LUT, 10 650 FF, DRC 0 | 22/11/2026 | Gói IP khớp RTL v2 đã chạy board; bitstream dựng từ IP chưa nạp board |

P3/P4/CVA6 tái dùng các vector và 200 network; không cộng thành số
mẫu khác nhau. Một `--check` sau ngày chạy là kiểm hash/freshness,
không phải mô phỏng mới. Proof SAT 40 clock của boundary có payload
abstraction, không phải unbounded safety/liveness của toàn SoC.

## 6. Quy tắc trình bày đồ án

| Câu cần viết | Cách ghi |
| --- | --- |
| “NPU đúng” | “Bit-exact trên bộ vector và tensor đã kiểm trong mô phỏng RTL/firmware” |
| “100 MHz” | “Wrapper NPU và các bản SoC sau route đạt setup/hold tại chu kỳ 10 ns” |
| “99%/97%” | “Accuracy trên 100 ảnh MNIST test đã chọn trước cho mỗi mạng” |
| “Cycle MLP/CNN” | “Chu kỳ môi trường mô phỏng CPU+NPU+DDR model tại giả định 100 MHz” |
| “6,4 GMAC/s” | “Trần lý thuyết từ 64 PE × 100 MHz; chưa đo throughput” |
| “SoC FPGA VCU118” | “R2 toàn SoC đạt setup +0,066 ns, hold +0,011 ns và CPU gate đúng checkpoint; chưa bitstream/board boot” |
| “SoC FPGA ZedBoard” | “Toàn SoC Zynq-7020 PS+PL đạt 100,0 MHz (WNS +0,533 ns, 23,95% LUT) và đã chạy trên board thật: selftest 185/185, MNIST 10 000 ảnh bit-exact, MLP 97,45%, CNN 97,59%” |

Các tài liệu thuộc từng thời điểm có thể ghi trạng thái cũ. Khi số liệu
khác nhau, ưu tiên record của đúng scope và ghi chú FPGA ngày 28/10;
không ghép kết quả chức năng của candidate này với timing của candidate
khác. [Danh mục nguồn](NGUON_VA_TRUY_VET.md).
