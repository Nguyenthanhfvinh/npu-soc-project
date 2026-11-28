# Hồ sơ tổng hợp để viết báo cáo NPU SoC V0

<!-- CURRENT_20261118 -->
**Hiện hành 18/11/2026:** [kết quả và record hiện tại](../PROJECT_STATUS_REPORT.md).
- **VCU118 (100 MHz):** R2 toàn SoC FPGA WNS +0,066 ns, hold +0,011 ns, DRC/blackbox 0; CPU gate đúng candidate PASS; Wrapper OOC +1,209/+0,028 ns (chưa tạo bitstream VCU118).
- **ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL, 100 MHz):** Nhánh tối ưu [`fpga/zedboard`](../fpga/zedboard/README.md) nâng tần số từ 33,3 MHz lên **100,0 MHz** cho toàn hệ thống ARM Cortex-A9 PS + AXI + NPU PL với WNS **+0,533 ns**, hold **+0,035 ns**, DRC 0 (build v2 20/11: 12 744 LUT = 23,95 %, 10 650 FF = 10,01 %, 3 RAMB36E1, 3 DSP48E1; OOC WNS **+0,561 ns**), đã xuất `.bit`, `.xsa` và firmware `.elf`, và đã chạy trên board thật ngày 20/11 (selftest 185/185; MNIST 10 000 ảnh bit-exact, MLP 97,45 %, CNN 97,59 %).
- **ASIC R2:** 128 800 cell; extracted TT +5,412118462/+0,001536882 ns; DRC 0; EQY/PDR 648/648 partition PASS; slow setup −5,909521040 ns, fast hold −0,038408888 ns OPEN.
Các diễn biến và số R1/tháng 10 bên dưới là lịch sử.

**Bộ tài liệu đồ án chi tiết đã được gom vào [một thư mục báo cáo](do_an_npu/README.md).**
Hãy dùng bản thuyết minh, phụ lục số liệu, nguồn và sơ đồ trong thư mục đó.

**Mốc rà soát tài liệu: 18/11/2026.** Đây là bản đồ nguồn và dàn ý viết báo cáo.
Xem [trạng thái tổng](../PROJECT_STATUS_REPORT.md), [hướng dẫn ZedBoard](../fpga/zedboard/README.md)
và [nguồn có hash](DOCUMENTATION_SOURCES.json). Các hồ sơ tháng 10/đầu tháng 11
bên dưới giữ vai trò lịch sử. Thời gian thực thi lấy từ record gốc; không lấy
tên thư mục hoặc ngày biên tập làm ngày chạy mô phỏng.

## 1. Cách đọc nhanh

Nếu chỉ có thời gian đọc bốn tài liệu, hãy đọc theo thứ tự sau:

1. [Kiến trúc và luồng hoạt động](architecture/ARCHITECTURE_AND_FLOW.md): nguồn
   chính cho chương thiết kế NPU, có công thức packing, ví dụ và sơ đồ.
2. [Báo cáo kỹ thuật](PROJECT_ENGINEERING_REPORT.md): quá trình triển khai,
   quyết định thiết kế, lỗi đã xử lý, môi trường và dàn ý báo cáo.
3. [Báo cáo timing wrapper NPU](csr_width_20261021/TIMING_REPORT.md): số liệu
   Vivado sau route và phạm vi của phép đo 100 MHz.
4. [Ghi chú tiến độ mới nhất](../fpga/vcu118/reports/WORK_IN_PROGRESS.md): điều
   kiện còn mở của toàn SoC và việc đã dừng theo yêu cầu.

Các link trong bảng dưới là tài liệu **đang dùng** theo từng tầng. Bản trong
`archive/`, tài liệu P0-R1 có fused output và các đoạn README viết ở thời điểm
chưa có RTL chỉ dùng để giải thích lịch sử, không thay thế V0 hiện hành.

| Tầng | Tài liệu nên dẫn | Dùng cho phần báo cáo |
| --- | --- | --- |
| Mục tiêu | [P0 baseline V0](../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) | Bài toán, phạm vi INT8 GEMM, 14 yêu cầu có mã định danh và việc CPU/NPU chia nhau |
| Kiến trúc hệ thống | [P1-01 HAS](../p1/01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md) | Sơ đồ kết nối và ranh giới Cheshire/CVA6/NPU |
| PE và systolic | [P1-02 HAS](../p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md) | Toán học, output-stationary, 8×8 PE, skew và K chunk |
| Bộ nhớ và đóng gói | [P1-03 HAS](../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) | A/B/C scratchpad, layout DDR, tail/padding và DMA |
| CSR/điều khiển | [P1-04 HAS](../p1/04_control_csr_integration/P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md) | START, trạng thái, IRQ, trình tự tile/chunk |
| Hiệu năng dự tính | [P1-05 review](../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md) | Công thức traffic/cycle **phân tích**, giả định và giới hạn; không phải số đo FPGA |
| Giao diện chính xác | [P2-01 ABI](../p2/01_register_abi_interfaces/README.md), [C header](../p2/01_register_abi_interfaces/include/npu_csr.h) | 25 thanh ghi, offset, trạng thái và mã lỗi |
| Vi kiến trúc | [P2-02 compute](../p2/02_compute_timing_feeder/README.md), [P2-03 AXI DMA](../p2/03_axi_dma/README.md), [P2-04 FSM/reset](../p2/04_controller_fsm_reset/README.md) | Timing theo cạnh, handshake AXI, ownership và phục hồi |
| Hợp đồng tích hợp | [P2-05 MAS](../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md), [quyết định platform](../p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md) | Yêu cầu truy vết và cấu hình chọn cho hệ thống |
| Oracle | [P3-01 golden](../p3/01_golden_model_vectors/README.md), [báo cáo triển khai](../p3/01_golden_model_vectors/P3_01_IMPLEMENTATION_REPORT.md) | 20 vector GEMM độc lập, packed output, trường hợp biên |
| Ứng dụng | [P3-02 quantized profile](../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md), [P3-04 trained MNIST](../p3/04_trained_workloads/README.md) | Luồng MLP/CNN, CPU operators, bộ dữ liệu và phạm vi accuracy |
| Virtual platform | [P3-03 SystemC/TLM](../p3/03_systemc_tlm_vp/README.md) | Mức trừu tượng transaction; phân biệt với RTL theo chu kỳ |
| RTL hiện thực | [P4 RTL](../p4/README.md), [mã nguồn](../p4/rtl/npu_top.sv) | Block thật được tổng hợp và mô phỏng |
| Software | [HAL/Cheshire profile](../platform/cheshire_v0/README.md), [boot CVA6](../p4/soc_boot/README.md) | MMIO, PLIC 58, firmware RV64 và giới hạn mô phỏng SoC |
| Kiểm chứng vật lý | [NPU OOC timing](csr_width_20261021/TIMING_REPORT.md), [FPGA status](../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md) | Tách timing riêng NPU khỏi timing toàn SoC |

## 2. Nội dung kỹ thuật NPU có thể dùng trong báo cáo

### 2.1. Bài toán và phạm vi

NPU V0 tính `C[M,N] = A[M,K] × B[K,N]`, với `A` và `B` là signed INT8,
đầu ra thô `C` là signed INT32. Core không thực hiện bias, requantization,
ReLU, pooling hoặc softmax. CPU chạy các phép này trong phần mềm. Giới hạn
phần cứng là `1 ≤ M ≤ 1024`, `1 ≤ N ≤ 256`, `1 ≤ K ≤ 4096` **và** tối đa
65 536 controller action cho một job; các điều kiện phải đồng thời đúng.
Giới hạn `K` bảo đảm tổng các tích signed INT8 vẫn nằm trong INT32. Nguồn:
[P0 baseline](../p0/requirements/NPU_SoC_P0_V0_BASELINE.md),
[RTL validation](../p4/rtl/npu_csr.sv).

### 2.2. Chia tile, luồng dữ liệu và bộ nhớ

Mảng 8×8 gồm 64 PE; mỗi PE giữ một accumulator INT32 tại vị trí đầu ra.
Một output tile có tối đa 8 hàng và 8 cột; mỗi K chunk có tối đa 64 phần tử.
A đi sang phải, B đi xuống qua các PE đã đăng ký. Skew theo hàng/cột đưa cùng
chỉ số K tới PE(i,j) đúng thời điểm. Accumulator xóa ở chunk đầu và giữ qua
các chunk tiếp theo. [Sơ đồ và mô tả chi tiết](architecture/ARCHITECTURE_AND_FLOW.md),
[RTL PE](../p4/rtl/npu_pe.sv), [RTL array](../p4/rtl/npu_array.sv),
[RTL compute](../p4/rtl/npu_compute.sv).

```text
T = ceil(M/8) × ceil(N/8)           số output tile
Q = ceil(K/64)                      số K chunk / output tile
S = T × (3Q + 2)                   số controller action
A_packed = B_packed = T × Q × 512 byte
C_packed = T × 256 byte
```

Trong mỗi chunk, controller chạy `READ_A → READ_B → COMPUTE`; sau chunk cuối
chạy `COLLECT → WRITE_C`. A và B mỗi khối có 64 word × 64 bit = 512 B; C có
32 word × 64 bit = 256 B. Collector chuyển 64 kết quả INT32 thành 32 word C.
Các giai đoạn này chạy tuần tự, không có ping-pong buffer hoặc overlap giữa
LOAD/COMPUTE/STORE. NPU chỉ dùng `valid_k` và mask hàng/cột hợp lệ để loại
padding; DMA vẫn chuyển đủ 512 B cho mỗi A/B chunk và ghi 256 B cho C tile.
Ví dụ `M=17, N=19, K=65` cho `T=9`, `Q=2`, `S=72`, mỗi A/B packed 9 216 B,
C packed 2 304 B. Đây là traffic theo **layout V0**, không phải kích thước
ma trận logic. Nguồn: [mô tả packing](architecture/ARCHITECTURE_AND_FLOW.md),
[controller RTL](../p4/rtl/npu_controller.sv), [collector RTL](../p4/rtl/npu_collector.sv).

### 2.3. Điều khiển, DMA và phần mềm

CPU ghi địa chỉ A/B/C và M/N/K qua CSR, sau đó ghi START. CSR kiểm tra shape,
căn 8 B, tràn uint64, vùng A/B/C chồng lấn, chiều rộng địa chỉ và allowlist
trước khi chốt cấu hình job. Controller phát stage khi engine nhận việc, đợi
completion, rồi mới chuyển stage. DONE chỉ xuất hiện khi ghi C cuối cùng đã
hoàn tất; ERROR/FAULT_HOLD giữ lỗi để HAL xử lý. [ABI](../p2/01_register_abi_interfaces/include/npu_csr.h),
[CSR RTL](../p4/rtl/npu_csr.sv), [FSM RTL](../p4/rtl/npu_controller.sv).

DMA master dùng bus dữ liệu AXI 64 bit, ID 0, INCR burst tối đa 16 beat,
không vượt ranh giới 4 KiB; AW và W được handshake độc lập. Một burst đang
được sở hữu phải được drain/retire hoặc giữ trong trạng thái lỗi theo giao
thức; timeout không tự tạo ACK an toàn. Profile Cheshire dùng CSR
`0x03010000`, supervisor `0x03011000`, vùng DMA uncached
`[0x80400000,0x80800000)` và PLIC source 58. Các địa chỉ này là cấu hình
platform, không phải tham số cố định của core generic. Nguồn:
[DMA RTL](../p4/rtl/npu_axi_dma.sv),
[platform profile](../platform/cheshire_v0/README.md),
[isolation boundary](../p4/platform_integration/README.md).

### 2.4. MLP/CNN và ranh giới CPU

MLP được đánh giá với graph `784 → 100 → 10`. CNN nhận ảnh NHWC 28×28×1,
chuyển convolution 3×3 valid/8 kênh thành GEMM, sau đó ReLU, pooling 2×2
và FC10. Mỗi mạng dùng hai GEMM do NPU thực hiện. CPU chuẩn bị packed A/B,
thực hiện im2col, cộng bias INT32, requantization, ReLU/pooling và argmax.
Đầu ra thực từ GEMM đầu được dùng làm đầu vào cho layer sau; golden chỉ dùng
để so sánh. Nguồn: [hợp đồng quantized](../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md),
[trained workload](../p3/04_trained_workloads/README.md),
[firmware boot suite](../p4/soc_boot/README.md).

## 3. Bảng kết quả có thể trích dẫn

| Bằng chứng | Kết quả đã ghi | Cách phát biểu đúng |
| --- | --- | --- |
| Golden/P3 | 20 vector GEMM độc lập, gồm tail, cực trị, địa chỉ và packing | Oracle để đối chiếu, không phải kết quả FPGA. [P3-01](../p3/01_golden_model_vectors/P3_01_IMPLEMENTATION_REPORT.md) |
| RTL generic | 70 actual RTL executions/mode, 20 vector GEMM, 21 ca CSR, 12 nhóm assertion; normal và Python `-O` PASS | Chứng minh các kịch bản mô phỏng đã chạy trên RTL thật. [Record](../p4/reports/verification.json) |
| HAL + RTL + PLIC | 20 vector, 7 ca từ chối, 2 ca fault/recovery; 200 mạng/400 GEMM và 2 300 lần so tensor mỗi mode PASS | Có HAL C11, NPU RTL và PLIC trong mô phỏng; chưa phải bo thật. [Record](../p4/platform_integration/reports/verification.json) |
| Firmware CVA6/Cheshire | 223 boot/mode, gồm 200 mạng đã huấn luyện và các ca directed, PASS | Firmware RV64 chạy trên mô phỏng RTL CPU/SoC; cấu hình boot chọn direct entry và bypass boot ROM/LLC tùy chọn. [Record](soc_boot_20261018/verification.json) |
| Accuracy tập chọn | MLP 99/100; CNN 97/100 trên 100 ảnh MNIST test/model, chọn trước 10 ảnh/class | Là accuracy của mô hình trên subset; không phải phần trăm phép tính NPU đúng hoặc toàn bộ 10 000 ảnh. [Nguồn dữ liệu](../p3/04_trained_workloads/README.md) |
| Wrapper NPU sau route | 100 MHz (`10,000 ns`); setup WNS `+0,885 ns`, hold `+0,027 ns`, TNS 0, DRC 0; 10 680 LUT, 6 038 FF, 3 RAMB36E2, 7 DSP48E2 | Kết quả Vivado **out-of-context** của wrapper NPU, không phải timing toàn SoC. [Báo cáo](csr_width_20261021/TIMING_REPORT.md) |
| Mô phỏng firmware theo 100 MHz | Median MLP `507 372` cycle ≈ `5,074 ms`; CNN `2 768 537` cycle ≈ `27,685 ms` | Bao gồm CPU, firmware, interconnect và mô hình DDR; không phải latency NPU thuần hoặc phép đo trên VCU118. [Metrics](soc_boot_20261018/metrics.json) |

Các suite dùng lại cùng vector/workload ở các tầng khác nhau. Không cộng các
hàng của bảng thành số lượng mẫu độc lập. `--check` xác minh hash/freshness
của lần chạy cũ; không phải một lần mô phỏng mới. Ngày 28/10/2026 đã kiểm
freshness NPU generic/HAL normal và `-O` cùng đầu vào/artifact timing wrapper;
không chạy lại simulation/timing trong lần kiểm tra trạng thái đó.

## 4. Phân tích hiệu năng và giới hạn

64 PE ở 100 MHz có trần lý thuyết `64 × 100 triệu = 6,4 tỷ MAC/s` khi tất cả
PE đều nhận dữ liệu hợp lệ mỗi clock. Đây **không** là throughput ứng dụng đã
đo: stage DMA/compute/collect tuần tự, tile biên dùng ít hơn 64 PE, K tail vẫn
chuyển block 512 B và packed layout lặp A qua N tiles, B qua M tiles. Nên dùng
[P1-05](../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md)
để trình bày mô hình traffic/cycle và [metrics mô phỏng CPU](soc_boot_20261018/metrics.json)
để trình bày thời gian hệ thống; phải ghi rõ hai nguồn có giả định khác nhau.
Chưa có số liệu speedup so với CPU-only, công suất/điện năng hay băng thông DDR
trên bo VCU118.

Điều kiện còn mở là timing full SoC, chứng cứ chức năng trên **đúng candidate
FPGA mới**, commit/isolation của MIG vật lý, reset/CDC/JTAG board review và boot
trên bo. Full RTL queue candidate đã route có WNS `-0,394 ns` tại chu kỳ 10 ns;
thử nghiệm `closure_queue_spread_ui_r2` dừng theo yêu cầu sau placement/physopt,
không có routed acceptance. Đây là vấn đề tích hợp vật lý SoC, không phủ định
kết quả mô phỏng số học NPU hoặc timing riêng wrapper. Nguồn mới nhất:
[FPGA work notes](../fpga/vcu118/reports/WORK_IN_PROGRESS.md) và
[timing comparison](../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md).

*(Lưu ý cập nhật 18/11/2026: Đoạn tháng 10 ở trên là lịch sử trước khi hoàn tất R2. Hiện tại cả toàn SoC Cheshire R2 trên VCU118 [+0,066 ns WNS] lẫn toàn SoC Zynq-7020 PS+PL trên ZedBoard [v2 +0,533 ns WNS, đã chạy trên board thật 20/11] đều đã đạt timing 100 MHz sau route; các điều kiện còn mở là commit/retirement của DDR cứng và multi-corner ASIC — xem [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md)).*

## 5. Dàn ý báo cáo đề xuất

| Chương | Nội dung nên viết | Hình/bảng nên lấy |
| --- | --- | --- |
| 1. Giới thiệu | Động cơ tăng tốc GEMM, mục tiêu V0 và ranh giới CPU/NPU | Bảng yêu cầu từ [P0](../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) |
| 2. Cơ sở và thiết kế | INT8/INT32, output-stationary, tile/chunk, layout DDR, AXI/CSR/IRQ | [Sơ đồ kiến trúc](architecture/diagrams/01_soc_architecture.mmd), [datapath](architecture/diagrams/02_npu_datapath.mmd), [job sequence](architecture/diagrams/03_job_sequence.mmd) |
| 3. Hiện thực | PE/skew, SRAM, controller, DMA, CSR, HAL, firmware, tối ưu 100 MHz ZedBoard | Bảng đối chiếu khối RTL trong [báo cáo kỹ thuật](PROJECT_ENGINEERING_REPORT.md) và [fpga/zedboard](../fpga/zedboard/README.md) |
| 4. Kiểm chứng | Golden → mô hình → RTL → HAL → firmware; các trường hợp tail/stall/reset/lỗi | Bảng mục 3 ở trên và record gốc cho mỗi tầng |
| 5. Đánh giá | Accuracy subset, timing/tài nguyên VCU118 & ZedBoard, benchmark R2, giới hạn | [Trạng thái hiện hành](../PROJECT_STATUS_REPORT.md), [benchmark](benchmark_20261111/README.md), [ZedBoard](../fpga/zedboard/README.md) |
| 6. Kết luận | Đã đạt chức năng mô phỏng, timing 100 MHz toàn SoC VCU118 & ZedBoard (kèm `.bit`/`.xsa`/`.elf`); nêu kết quả board ZedBoard (10 000 ảnh, selftest 185/185) và các gate còn mở (ASIC, P3-04, công suất) | [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) |

Sơ đồ `.mmd` là nguồn chỉnh sửa được. Chú thích dưới mỗi hình phải ghi nó mô
tả kiến trúc RTL simulation hay kết quả phần cứng, vì hai phạm vi không giống
nhau. Mẫu câu kết luận phù hợp hiện nay: **“NPU V0 thực hiện GEMM INT8→INT32 đúng trên
các bộ kiểm thử RTL/firmware đã ghi; toàn SoC R2 trên VCU118 (+0,066 ns WNS) và
toàn SoC Zynq-7020 PS+PL trên ZedBoard (+0,533 ns WNS)
đều đạt timing 100 MHz sau route; trên ZedBoard thật, MNIST 10 000 ảnh chạy bit-exact với CPU
(MLP 97,45 %, CNN 97,59 %) và selftest đạt 185/185.”** Không viết “đã đo 6,4 GMAC/s” hoặc
“accuracy 99%/97% trên toàn bộ 10 000 ảnh MNIST” (99/97 là tập 100 ảnh; trên 10 000 ảnh là 97,45/97,59) khi
chưa đính kèm phép đo tương ứng.
