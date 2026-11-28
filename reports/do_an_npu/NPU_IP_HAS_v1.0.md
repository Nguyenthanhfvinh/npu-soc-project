# NPU SoC V0 — High-Level Architecture Specification

> Kết quả ZedBoard hiện hành (20/11/2026): 185/185 selftest và đủ 10.000 ảnh MNIST. Xem [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) và [trạng thái nghiệm thu](../../PROJECT_STATUS_REPORT.md). Các mục CVA6/VCU118 mô tả phạm vi lịch sử.

ĐẶC TẢ KIẾN TRÚC CẤP CAO IP NPU VÀ HỒ SƠ KỸ THUẬT DỰ ÁN

Mã tài liệu: NPU_IP_HAS • Phiên bản tài liệu: 1.0 • Phiên bản IP: V0 • ABI: 1.0

Ngày biên soạn: 28/10/2026; cập nhật 22/11/2026 (Asia/Bangkok). Đây là bản đặc tả kiến trúc duy nhất của project; đặc tả tiếng Anh `doc/spec.md` (DRAFT v0.6) đã được hợp nhất vào tài liệu này. Trạng thái: bản kỹ thuật để rà soát; chưa phê duyệt phát hành.

Người biên soạn và người duyệt chưa được khai báo; tài liệu chưa được phê duyệt phát hành.

## Kiểm soát tài liệu

| Thuộc tính | Giá trị |
| --- | --- |
| Đối tượng | Kỹ sư kiến trúc, RTL, DV, firmware, tích hợp SoC và người đánh giá đồ án |
| Phạm vi chính | Hợp đồng chức năng, kiến trúc, giao tiếp, thanh ghi và tích hợp NPU V0 |
| Phạm vi bổ sung | Toàn bộ luồng P0–P4, golden/VP, HAL, ứng dụng MLP/CNN, FPGA VCU118/ZedBoard, ASIC và bằng chứng |
| Ngôn ngữ | Tiếng Việt; giữ nguyên tên tín hiệu, thanh ghi và thuật ngữ cần tra cứu |
| Người biên soạn / người duyệt | Chưa khai báo / chưa chỉ định |
| Mốc trạng thái | 22/11/2026 (kết quả board 20/11); mỗi kết quả thực thi giữ ngày và phạm vi của record gốc |
| Nguồn chuẩn | RTL, ABI JSON, profile platform và record thực thi trong repository |

### Lịch sử phiên bản — Revision History

| Phiên bản | Ngày | Nội dung | Duyệt |
| --- | --- | --- | --- |
| 1.0 | 28/10/2026 | Soạn HAS cho IP NPU theo 11 mục HAS; bổ sung phụ lục dự án, phần mềm, số liệu và truy vết | Chưa phê duyệt |
| 1.0, cập nhật | 30/10/2026 | Làm mới chuỗi P2/P3, bổ sung nguồn ASIC và hồ sơ xử lý sau rà soát; xem trạng thái thực thi ở S18–S19 | Chưa phê duyệt |
| 1.0, biên tập | 15/11/2026 | Bỏ phụ thuộc template Word bên ngoài; builder tự sinh styles; nội dung kỹ thuật giữ nguyên | Chưa phê duyệt |
| 1.0, R2 | 16/11/2026 | Hai bank A/B và overlap COMPUTE/LOAD; benchmark fenced; FPGA R2 và ASIC R2, EQY 648/648, PVT mới | Chưa phê duyệt |
| 1.0, R2-ZedBoard | 18/11/2026 | Tối ưu vi kiến trúc 100,0 MHz trên ZedBoard Zynq-7020 PS+PL (+0,269 ns WNS, `.bit`/`.xsa`/`.elf`, `+0x2000` cycle counters, `OPT_A_BROADCAST`, CSR `VAL1/VAL2` isolation-safe, xả `S_AXI_HP0` UG585) [S25] | Chưa phê duyệt |
| 1.0, hợp nhất | 22/11/2026 | Hợp nhất đặc tả tiếng Anh `doc/spec.md` (DRAFT v0.6) vào bản này, thành một phiên bản duy nhất. Thêm build v2 (`OPT_DMA_PIPE`, `OPT_TRIM_K`; +0,533 ns WNS), kết quả chạy ZedBoard thật 20/11 (selftest 185/185, MNIST 10 000 ảnh), phụ lục J về quyết định thiết kế và mục mở; thêm 19 sơ đồ kỹ thuật từ `deliverables/` (mục 4, 6, 9, D, I); bỏ nguồn VCU118 không còn trong workspace [S25, S26] | Chưa phê duyệt |
| 1.0, sửa lỗi sau đánh giá | 22/11/2026 | Đóng gói lại IP `npu_zynq:1.1` với RTL v2 (dựng từ IP Catalog: +0,533/+0,035 ns, DRC 0) và chặn validate báo PASS khi timing/DRC trượt; thêm timeout 2 s cho driver ZedBoard ở chế độ IRQ; chạy lại P2-05, P3-01…P3-04 và regression ZedBoard (PASS); ghi rõ giới hạn isolation tới DDR (mục 9.2, 10.4, I.5, J.4) [S27] | Chưa phê duyệt |

### Tóm tắt điều hành

NPU V0 là IP tăng tốc phép nhân ma trận số nguyên có dấu, thực hiện GEMM INT8 × INT8 → raw INT32 bằng mảng systolic 8×8. CPU cấu hình NPU qua thanh ghi ánh xạ bộ nhớ; NPU chủ động truyền tensor qua AXI DMA, xử lý từng tile và phát ngắt khi hoàn tất hoặc có lỗi. CPU thực hiện packing, im2col, bias, requantization, ReLU, pooling và argmax. Phân chia này cho phép dùng cùng datapath GEMM để chạy fully connected và convolution của các mạng mẫu trên cả nền RISC-V CVA6/Cheshire và ARM Cortex-A9 Zynq-7020. [S01–S07, S25]

Repository đã có reference model, ABI, mô hình theo chu kỳ, SystemC/TLM, RTL tổng hợp được, HAL C11, firmware RV64 trên RTL CVA6/Cheshire và firmware bare-metal Cortex-A9 cho ZedBoard. Trên VCU118 (số liệu lịch sử; record gốc `fpga/vcu118` không còn trong workspace nên chưa xác minh lại), wrapper R2 OOC đạt chu kỳ 10 ns với setup WNS +1,209 ns, hold +0,028 ns; toàn SoC Cheshire R2 ngày 16/11 đạt setup +0,066 ns, hold +0,011 ns, DRC/blackbox 0 và CPU gate đúng checkpoint (chưa xuất bitstream). Trên **ZedBoard Zynq-7020 (`xc7z020clg484-1`)**, nhánh tối ưu vi kiến trúc (`fpga/zedboard`) nâng tần số từ 33,3 MHz (−12,075 ns WNS @ 100 MHz ở bản chưa pipeline) lên **100,0 MHz** cho cả wrapper OOC (+0,561 ns WNS) và toàn SoC PS+PL (build v2 ngày 20/11: **+0,533 ns WNS, +0,035 ns WHS, 12 744 LUT = 23,95%, 10 650 FF = 10,01%, 3 RAMB36E1, 3 DSP48E1**; bản v1 ngày 18/11: +0,269 ns, 12 448 LUT), đồng thời xuất bitstream `.bit`, phần cứng `.xsa` và ứng dụng `.elf` đã vượt qua toàn bộ kiểm thử P4/SVA/MNIST và đã chạy trên board thật ngày 20/11 (selftest 185/185; MNIST 10 000 ảnh bit-exact, MLP 97,45%, CNN 97,59%). [S10–S16, S25]

MLP và CNN đã huấn luyện được kiểm trên 100 ảnh MNIST/model, cho accuracy tương ứng 99/100 và 97/100. Tensor/logit parity giữa các backend xác nhận tính đúng của triển khai trên corpus đã kiểm. Accuracy subset, tính đúng RTL và timing vật lý là ba tiêu chí riêng. [S09–S13]

Ngày 15/11/2026, baseline ASIC học thuật Nangate45 R2 đã chạy lại synthesis, route, OpenRCX, streamout và DRC với 48 diode antenna; EQY/PDR đạt 648/648 partition. Full-chip flat DRC hiện không còn marker; đây là kết quả của block NPU với standard-cell memory, chưa phải nghiệm thu foundry hoặc toàn SoC. Chi tiết và gate còn mở ở phụ lục G, S18–S19.

## 1. Overview — Tổng quan

### 1.1. Introduction — Giới thiệu

Các lớp fully connected và convolution cần nhiều phép nhân cộng trên tensor. NPU V0 đưa phần GEMM có tính lặp cao sang datapath phần cứng, trong khi CPU tiếp tục quản lý chương trình và các toán tử còn lại. Mục tiêu của dự án là xây dựng một IP có hợp đồng rõ ràng từ phần mềm tới bus và PE, kiểm chứng xuyên suốt từ golden đến RTL, đồng thời chuẩn bị tích hợp lên FPGA.

Với A có kích thước M×K và B có kích thước K×N, kết quả logic C có kích thước M×N:

```text
C[m,n] = sum(A[m,k] * B[k,n]), k = 0 .. K-1
A, B: signed INT8; C: signed INT32; zero-point = 0
```

Đầu ra raw INT32 chưa chứa bias hoặc phép đổi thang lượng tử. Biên tuyệt đối bảo thủ của tổng khi K≤4096 là 4096×128×128 = 67 108 864, nằm trong miền INT32. Đây là suy luận theo giới hạn V0, không áp dụng cho cấu hình mở rộng tùy ý. [S01, S02]

Tài liệu giữ cấu trúc HAS của mẫu: overview, supported/unsupported features, block diagram, parameters, functions, interfaces, registers, operation, verification notes và integration. Các phụ lục mở rộng phạm vi để mô tả cả project mà vẫn giữ phần đặc tả IP dễ tra cứu. Tên APB/UART và các ví dụ trong mẫu được thay bằng giao tiếp thực của NPU.

### 1.2. Compliances — Hợp đồng và phạm vi tương thích

**Quy ước:** “phải” chỉ điều kiện bắt buộc của hợp đồng V0 hoặc trách nhiệm tích hợp; “đã kiểm” chỉ phạm vi có record; “mục tiêu” và “đề xuất” chưa phải chức năng hoặc kết quả đã nghiệm thu.

| Hạng mục | Hợp đồng sử dụng | Phạm vi kết luận |
| --- | --- | --- |
| Số học | Signed INT8 đầu vào, raw INT32 đầu ra, zero-point 0 | GEMM nguyên; không phải thực thi toàn bộ graph/framework |
| ABI NPU | ABI 1.0, 25 CSR 32 bit, cửa sổ 256 B | Offset/bit/reset theo JSON ABI và RTL [S02, S04] |
| CSR bus | Regbus đồng bộ, zero-wait; ghi đủ word | Không có APB slave trực tiếp trong npu_top |
| DMA | Profile giao dịch AXI INCR, data 64 bit, ID cố định 0 | Các tình huống đã kiểm trong suite; không tuyên bố chứng nhận toàn bộ AMBA |
| CPU/platform | CVA6 RV64 trên Cheshire revision pin | Firmware bare-metal trong RTL simulation [S07, S13] |
| FPGA | AMD/Xilinx VCU118, xcvu9p-flga2104-2L-e | Wrapper OOC đạt timing; full SoC/board còn mở [S14, S16] |
| Công nghệ SRAM | RAMB36E2 cho cấu hình SRAM_TECH=1 | Phải giữ semantics đọc đồng bộ và byte mask khi thay macro |

HAS này không tuyên bố tuân thủ đầy đủ ONNX, LiteRT, AXI coherency hoặc quy trình sign-off ASIC. Các interface được mô tả theo profile đã cài và đã kiểm trong repository.

## 2. Supported Features — Tính năng hỗ trợ

| ID | Tính năng | Hành vi/giới hạn |
| --- | --- | --- |
| F01 | GEMM signed INT8 → INT32 | 64 PE; accumulator giữ tại PE theo output-stationary |
| F02 | Tile và K chunk | Output tile 8×8; K chunk tối đa 64; giữ partial sum giữa chunk |
| F03 | Tail M/N/K | Mask hàng/cột và valid-K; CPU pack padding; DMA vẫn dùng block cố định |
| F04 | DMA tự vận hành | A/B mỗi stage đọc 512 B; C mỗi tile ghi 256 B |
| F05 | AXI backpressure | Giữ VALID/payload khi stall; AW/W độc lập, có W-before-AW |
| F06 | Kiểm request | Dimension, action cap, alignment, overflow, overlap, address width và RAM allowlist |
| F07 | Snapshot cấu hình | Chốt A/B/C/M/N/K khi nhận START hợp lệ |
| F08 | Theo dõi job | STATUS, ERROR_CODE, ACTION_INDEX/COUNT, JOB_COUNT và busy-start rejection |
| F09 | Ngắt level | DONE/ERROR mask được; pending W1C; event mới ưu tiên giữ pending |
| F10 | Soft reset/quiesce | Ngừng phát việc mới, xử lý ownership và completion đang tồn tại |
| F11 | Isolation/recovery | Supervisor riêng, ACK do phần cứng đủ điều kiện; có FAULT_HOLD |
| F12 | Ứng dụng mẫu | MLP và CNN quantized với CPU tiền/hậu xử lý; golden/tensor checkpoints |

F11 có bằng chứng tại các boundary và mô hình DDR được kiểm; tích hợp ACK với MIG/DDR vật lý còn mở. Không diễn giải chức năng recovery ở mức RTL simulation thành khả năng tự phục hồi đã nghiệm thu trên bo. [S04–S16]

## 3. Unsupported Features — Tính năng ngoài phạm vi V0

| Nhóm | Chưa hỗ trợ trong V0 | Tác động đối với hệ thống |
| --- | --- | --- |
| Số học | FP16/FP32, zero-point khác 0, fused bias/requant/ReLU | CPU phải chuẩn bị dữ liệu và hậu xử lý |
| Toán tử | Convolution trực tiếp, pooling, softmax, training trên NPU | Convolution qua im2col+GEMM; phần còn lại chạy CPU nếu graph yêu cầu |
| Lập lịch | Nhiều job đồng thời, command queue, overlap qua tile | Một job tại một thời điểm; R2 double-buffer A/B, COMPUTE overlap LOAD chunk kế; COLLECT/STORE cuối tile |
| DMA | Coherent cache, scatter-gather tổng quát, nhiều outstanding burst ở DMA core | Cần packed buffer liên tục trong allowlist và không có cached alias |
| Phần mềm | Graph compiler tổng quát, runtime ONNX/LiteRT đầy đủ, driver Linux | HAL bare-metal và workload đã định nghĩa là phạm vi hiện tại |
| Vật lý | ASIC PPA/sign-off, board boot/inference VCU118 đã nghiệm thu | Chỉ công bố phạm vi có record tương ứng |
| Đánh giá | Speedup CPU-only, công suất thực, accuracy toàn bộ test set | Cần phép đo/đánh giá bổ sung cùng điều kiện |

Kích thước ma trận tối đa không có nghĩa mọi tổ hợp cực đại đều hợp lệ. Ví dụ M=1024, N=256, K=4096 vượt action cap dù từng dimension nằm trong giới hạn. Bộ cấp phát cũng phải đáp ứng kích thước packed thực tế, không chỉ số byte của tensor logic. [S01–S03]

## 4. Block Diagram — Kiến trúc khối

### 4.1. Kiến trúc hệ thống

![Hình 4-1. Ranh giới CPU, Cheshire, NPU, DDR và ngắt.](has_assets/soc.png)

CPU chuẩn bị dữ liệu ở vùng DMA uncached và ghi CSR qua đường MMIO của Cheshire. NPU xuất AXI master để đọc A/B và ghi C; IRQ đi qua PLIC source 58 đến hart 0 M-mode. Wrapper và boundary isolation nằm giữa core NPU và fabric/DDR; clock/reset, việc chặn giao dịch cũ và điều kiện ACK là trách nhiệm phối hợp của IP với platform. Đường dữ liệu DDR không đi qua CPU theo từng phép MAC. [S05–S07]

### 4.2. Kiến trúc bên trong IP

![Hình 4-2. Datapath và đường điều khiển NPU V0.](has_assets/npu.png)

| Khối | Chức năng | RTL chủ đạo |
| --- | --- | --- |
| CSR | Decode MMIO, validate, snapshot, trạng thái và IRQ | npu_csr.sv |
| Controller | Lập thứ tự tile/chunk, dispatch và ownership của stage | npu_controller.sv |
| DMA | Chia burst, handshake, đọc/ghi SRAM và xử lý response | npu_axi_dma.sv |
| A/B scratchpad | Hai khối operand 64×64 bit, đọc đồng bộ | npu_scratchpad.sv; npu_sram_macro.sv |
| Compute/feeder | PRIME, phát token valid-K và drain | npu_compute.sv |
| Skew/array/PE | Căn token, truyền A ngang/B dọc, MAC tại 64 PE | npu_skew.sv; npu_array.sv; npu_pe.sv |
| Collector/C SRAM | Thu 64 accumulator, đóng gói 32 word 64 bit | npu_collector.sv; npu_scratchpad.sv |
| Isolation | Giữ/retire frame, qualification ACK và recovery | npu_isolation_guard.sv; npu_axi_isolation.sv |
| DDR commit fence | Giữ ownership tới điều kiện commit đã quy định | npu_ddr_commit_fence.sv |

CSR nhận START hợp lệ rồi controller lần lượt phát READ_A, READ_B, COMPUTE cho từng K chunk. Sau chunk cuối của tile, collector ghi C SRAM và DMA thực hiện WRITE_C. WRITE_C của tile cuối hoàn tất thành công mới tạo DONE. Sơ đồ biểu diễn kết nối chức năng; V0 không thực hiện đồng thời ba phase LOAD/COMPUTE/STORE. [S04–S06]

![Hình 4-3. Sơ đồ khối NPU trên ZedBoard: đường điều khiển qua AXI4-Lite và đường dữ liệu DDR ↔ DMA ↔ SRAM ↔ mảng PE ↔ SRAM C.](has_assets/so_do/01_kien_truc_NPU.png)

### 4.3. Ranh giới trách nhiệm

| Bên chịu trách nhiệm | Điều phải bảo đảm |
| --- | --- |
| Firmware/HAL | Đúng layout; span đủ lớn; không overlap; giữ buffer tới completion/recovery an toàn; đọc lỗi trước W1C |
| NPU core | Validation, snapshot, phép tính, handshake và state/IRQ theo ABI |
| Cheshire/adapter | Decode đúng địa chỉ, routing AXI/IRQ, ordering và cache attributes |
| DDR boundary/target | Định nghĩa commit đúng, chặn response cũ, cung cấp reset/retirement qualification |
| Luồng FPGA | Clock, reset, CDC, timing, pin/DDR calibration và bằng chứng theo đúng candidate |

## 5. Parameters — Tham số và giới hạn

### 5.1. Hằng số kiến trúc V0

Các giá trị dưới đây là cấu hình kiến trúc đang được cài, không phải tất cả đều là parameter Verilog có thể thay tùy ý. Đổi kích thước array, K_TILE hoặc ABI đòi cập nhật RTL, packing, firmware và toàn bộ kiểm chứng.

| Tham số | Giá trị | Ý nghĩa |
| --- | --- | --- |
| ARRAY_ROWS / ARRAY_COLS | 8 / 8 | 64 PE, output tile 8×8 |
| INPUT_BITS / ACC_BITS | 8 / 32 | Signed INT8 và signed INT32 |
| K_TILE | 64 | Số K tối đa trong một chunk |
| MAX_M / MAX_N / MAX_K | 1024 / 256 / 4096 | Dimension phải lớn hơn 0 |
| MAX_ACTIONS | 65536 | Giới hạn tổng action trong một job |
| A SRAM / B SRAM | 1 024 B / 1 024 B | R2 mỗi SRAM hai bank × 64 word × 64 bit; R1 mỗi SRAM 512 B |
| ENABLE_PINGPONG | 1 mặc định | COMPUTE q overlap READ_A/READ_B q+1; 0 giữ lịch R1 |
| C SRAM | 256 B | 32 word × 64 bit |
| Accumulator storage | 256 B | 64×32 bit; riêng với SRAM |
| DMA data / alignment | 64 bit / 8 B | Một beat truyền 8 B |
| Burst tối đa | 16 beat | INCR, không qua biên 4 KiB |
| DMA outstanding | 1 burst | Theo profile core được chọn |
| CSR data / window | 32 bit / 256 B | 25 offset hợp lệ từ 0x000 đến 0x060 |

### 5.2. Parameter RTL và profile tích hợp

| Tên | Giá trị mặc định/chọn | Phạm vi và lưu ý |
| --- | --- | --- |
| npu_top.CSR_BASE | Generic 0; Cheshire 0x03010000 | 64 bit; base của cửa sổ CSR |
| npu_top.ISO_BASE | Generic 0x1000; Cheshire 0x03011000 | 64 bit; supervisor riêng |
| npu_top.SRAM_TECH | Generic 0 | 0: portable memory; 1: RAMB36E2 |
| npu_platform_wrapper.SRAM_TECH | 1 | Platform FPGA dùng macro explicit |
| npu_sram_macro.WORDS / AW | 64 / clog2(WORDS) | C SRAM dùng WORDS=32 |
| DMA address width | Core port 64; platform 48 bit | CSR giữ đầy đủ địa chỉ 64 bit và kiểm range trước phát bus |
| Master ID / USER | 2 bit / 2 bit; giá trị 0 | Xbar có thể mở rộng ID để routing |
| NPU clock | Mục tiêu 100 MHz | Cùng miền SoC tại boundary NPU; MIG/JTAG có miền riêng |
| RAM allowlist | 0x80400000–0x807FFFFF | 4 MiB; biểu diễn half-open [0x80400000,0x80800000) |

dma_addr_bits_i, ram_first_i, ram_last_i và ram_region_valid_i là đầu vào hợp đồng tích hợp của core, không phải các CSR phần mềm. Core có tối đa ba RAM region; mỗi buffer phải nằm trọn trong một region hợp lệ. [S04, S05]

### 5.3. Công thức lập lịch và kích thước buffer

```text
MT = ceil(M/8); NT = ceil(N/8)
T = MT * NT                   // output tiles
Q = ceil(K/64)                // K chunks per tile
S = T * (3*Q + 2)             // controller actions
A_bytes = B_bytes = T * Q * 512
C_bytes = T * 256
DMA_payload_bytes = T * (1024*Q + 256)
```

Action gồm READ_A/READ_B/COMPUTE cho mỗi chunk và COLLECT/WRITE_C cho mỗi tile. Action count khác clock count, burst count và MAC count. Ví dụ 17×19×65 cho T=9, Q=2, S=72; A và B mỗi buffer 9216 B, C 2304 B. Ví dụ 128×256×2688 đạt đúng 65536 action nhưng A/B mỗi buffer 11 010 048 B, vượt vùng DMA 4 MiB nên không hợp lệ trên platform này. [S02–S04]

## 6. Functions — Đặc tả chức năng

### 6.1. Clock

Core hoạt động trên cạnh lên clk_i. Profile NPU/Cheshire dùng clock 100 MHz tại boundary được chọn. compute_ce_i điều khiển tiến trình compute; khi CE thấp, counter, response SRAM, skew, forwarding/valid và accumulator phải giữ trạng thái tương thích để không làm lệch token. stage_ready_i điều khiển admission của stage. Wrapper production nối cả hai điều kiện enable/ready này lên 1; các test có thể tạo stall. [S04, S05]

Không có CDC bên trong datapath NPU đang mô tả. Nhận định này không áp dụng cho toàn SoC FPGA: bus tới DDR MIG và debug/JTAG có crossing cần constraint và review riêng. [S07, S16]

### 6.2. Reset

rst_ni là reset active-low. Wrapper dùng chuỗi hai flip-flop đồng bộ nhả reset về clk_i; core reset đi theo core_reset_n. Reset khởi tạo state, valid, counter và ownership. Nội dung bit của SRAM macro không được xóa; dữ liệu chỉ được dùng sau khi stage đọc/ghi tương ứng đã tạo validity hợp lệ. [S04, S05]

SOFT_RESET là lệnh phần mềm riêng. Tại trạng thái không bận và không HOLD, lệnh đưa CSR về IDLE và xóa cấu hình, pending, mask, lỗi và counter theo RTL. Khi còn công việc đang sở hữu bus, reset chuyển sang QUIESCE, ngừng phát việc mới và đợi điều kiện reset completion. Khi FAULT_HOLD, SOFT_RESET không thay thế recovery có isolation. [S04]

Không được dùng việc reset riêng source để giả định các write đã được target nhận cũng biến mất. Giao dịch đang ở fabric/DDR phải được drain hoặc retire theo hợp đồng endpoint; dữ liệu đã commit không rollback. [S06]

### 6.3. Nhận job và validation

START chỉ chấp nhận khi phase CSR là IDLE, isolation chưa active và request hợp lệ. A/B/C/M/N/K được chốt thành snapshot của job; JOB_COUNT tăng cho START được nhận. Firmware phải ghi cả low/high của địa chỉ trước START. Các thanh ghi cấu hình chỉ cho ghi trong IDLE. [S02, S04]

Trình tự ưu tiên validation trong RTL: (1) dimension/action cap; (2) alignment rồi overflow của A, B, C theo thứ tự; (3) overlap giữa ba span; (4) address width và RAM allowlist. Span tính trên packed bytes và địa chỉ cuối inclusive; phép cộng giữ carry 65 bit để phát hiện tràn uint64. Khi đồng thời có nhiều lỗi, ERROR_CODE phản ánh lỗi ưu tiên đầu tiên của trình tự này.

START không hợp lệ về dữ liệu tại IDLE tạo ERROR/IRQ_ERROR, không phát DMA. START lúc không IDLE hoặc đang isolate đặt REJECT_STATUS.BUSY_START, không tạo job mới. Truy cập MMIO sai loại/offset/strobe là lỗi bus riêng với lỗi validation job. [S04]

![Hình 6-1. CSR và bộ điều khiển tile: chấp nhận lệnh qua VAL1/VAL2 và năm giai đoạn của một tile.](has_assets/so_do/02_CSR_controller.png)

![Hình 6-2. Máy trạng thái CSR và giá trị STATUS CPU đọc được (IDLE 0x10, BUSY 0x01, DONE 0x02, ERROR 0x04, QUIESCE/HOLD 0x09).](has_assets/so_do/13_may_trang_thai_CSR.png)

### 6.4. Tile planner và controller

Tile đi theo nhóm hàng và nhóm cột của C. Với mỗi tile, controller duyệt Q chunk K, sinh address/bytes/valid rows/cols/valid-K và cờ clear/last. Accumulator chỉ xóa khi COMPUTE chunk đầu được nhận; các chunk sau cộng vào partial sum hiện có.

| State controller | Hành vi |
| --- | --- |
| IDLE | Chưa sở hữu stage; chờ job hoặc chuyển tiếp theo logic điều khiển |
| OFFER | Đưa stage và payload ra; giữ ổn định tới acceptance |
| OWNED | Engine đã nhận stage; đợi completion tương ứng |
| DRAIN | R2 đợi compute nền retire sau lỗi/abort DMA; chưa phát ERROR/reset ACK trước khi drain xong |
| HOLD | Giữ ownership/lỗi tới recovery đủ điều kiện |

Action index tăng khi stage hoàn tất thành công, đã quiesced và không abort. Không được tăng chỉ vì đã offer hoặc vì nhận response lỗi. FSM controller này khác phase CSR mà CPU quan sát. [S04]

![Hình 6-3. Lịch action trong một job, ví dụ 17 × 19 × 65: 9 tile × (2 × 3 + 2) = 72 action; ping-pong nạp đoạn K kế tiếp trong lúc mảng tính.](has_assets/so_do/15_lich_action_pingpong.png)

### 6.5. Phép tính PE và dataflow

PE(i,j) giữ accumulator C của vị trí output tương ứng. A truyền ngang, B truyền dọc qua các hop có thanh ghi. Skew làm lane A hàng i trễ i enabled edge, lane B cột j trễ j enabled edge. Token cùng chỉ số k gặp nhau tại PE(i,j) ở thời điểm tương đối k+i+j. PE chỉ MAC khi cả hai valid; tích signed 8×8 được mở rộng dấu trước khi cộng vào INT32. [S03, S04]

Sau acceptance, compute dùng một cạnh PRIME cho SRAM đồng bộ, valid_k token và 14 cạnh drain của mesh 8×8. Budget tiến trình nội bộ tương ứng valid_k+15 enabled edge sau acceptance trong RTL hiện hành; không bao gồm dispatch, DMA, collector, stall hoặc IRQ. CE stall kéo dài thời gian thực nhưng không đổi kết quả.

![Hình 6-4. Datapath của một đoạn K: SRAM A/B → thanh ghi pipeline → skew → mảng PE 8 × 8 → bộ gom.](has_assets/so_do/05_datapath_compute.png)

![Hình 6-5. Bộ skew căn dữ liệu theo làn: làn i đi qua i thanh ghi trước khi vào mảng.](has_assets/so_do/06_feeder_skew.png)

![Hình 6-6. Hai hướng truyền trên mảng systolic: A dùng lại theo hàng, B theo cột, PE(3,4) giữ tổng acc[28].](has_assets/so_do/07_systolic_array.png)

![Hình 6-7. Sơ đồ nguyên lý một PE: tích INT16 chốt ở prod_q, mở rộng dấu rồi cộng dồn vào acc_o INT32.](has_assets/so_do/08_PE_MAC.png)

![Hình 6-8. PE(0,2) nhân và cộng dồn qua từng cạnh clock trong mô phỏng RTL ZedBoard; CE = 0 giữ nguyên thanh ghi.](has_assets/so_do/19_PE_tinh_theo_tung_clock.png)

![Hình 6-9. Bộ gom chọn hai accumulator mỗi nhịp, ghi 32 từ 64 bit (256 B) vào SRAM C cho mỗi tile.](has_assets/so_do/09_collector.png)

### 6.6. Packing và scratchpad

Địa chỉ logic row-major không được truyền trực tiếp cho DMA nếu chưa chuyển sang layout packed V0. Gọi t=mt×NT+nt, q là K chunk, u=0..63 là K-local, i/j=0..7 là lane:

```text
packed_A[(t*Q+q)*512 + 8*u+i] = A[8*mt+i, 64*q+u]
packed_B[(t*Q+q)*512 + 8*u+j] = B[64*q+u, 8*nt+j]
packed_C[t*256 + 4*(8*i+j)]   = C[8*mt+i, 8*nt+j] (INT32)
```

Vị trí ngoài dimension logic được CPU pad bằng 0. Mỗi word A chứa tám hàng ở cùng K; mỗi word B chứa tám cột ở cùng K. Byte lane thấp nằm ở địa chỉ thấp; C đóng gói little-endian INT32. A được lặp theo N tile, B được lặp theo M tile. DMA luôn đọc đủ block 512 B dù valid-K ngắn; collector ghi đủ 256 B cho mỗi C tile, rồi CPU unpack phần M×N hợp lệ. [S03, S04]

SRAM dùng đọc đồng bộ một enabled edge, CE hold và byte write mask. Không dựa vào dữ liệu power-up hoặc read-during-write cùng địa chỉ; suite có assertion kiểm collision. R2 có 2 304 B payload SRAM và 256 B accumulator riêng. Ba RAMB36E2 là footprint công nghệ, không đồng nghĩa payload sử dụng hết dung lượng primitive. [S05, S14, S24]

![Hình 6-10. Cổng đọc/ghi scratchpad: SRAM A 128 × 64 bit, bit 6 chọn bank, DMA ghi bank này trong lúc PE đọc bank kia.](has_assets/so_do/04_scratchpad.png)

### 6.7. DMA, backpressure và completion

DMA chia mỗi stage thành burst có số beat:

```text
beats = min(bytes_left/8, 16, (4096 - page_offset)/8)
AxLEN = beats - 1; AxSIZE = 3; AxBURST = INCR
```

AW và W có handshake độc lập; frame write phải được theo dõi ngay cả khi W tới trước AW. VALID và payload đã expose phải ổn định trong backpressure. Read kiểm RID/RRESP/RLAST; write kiểm BID/BRESP và kết thúc frame. DONE của job chỉ được tạo sau WRITE_C cuối hoàn tất thành công; việc phát AW hoặc WLAST đơn lẻ chưa đủ. [S04, S05]

Lỗi read có thể đã ghi một prefix SRAM nhưng stage lỗi không được tiếp tục sang COMPUTE. Lỗi write có thể đã cập nhật một phần C ngoài DDR; toàn kết quả job phải bị xem là invalid. Không có rollback transactional cho DDR.

### 6.8. IRQ và xử lý cạnh tranh W1C

irq_o = OR(IRQ_STATUS AND IRQ_ENABLE). DONE dùng bit 0, ERROR dùng bit 1. IRQ_STATUS là sticky W1C; IRQ_ENABLE chỉ mask đầu ra, không xóa pending. Đọc STATUS không acknowledge ngắt. Nếu event đến cùng cạnh với W1C, event mới được giữ pending theo thứ tự cập nhật RTL. [S02, S04]

Khi xóa pending tương ứng của DONE hoặc ERROR, phase CSR có thể về IDLE và ERROR_CODE/action counter được xóa theo RTL. Vì vậy ISR/HAL phải chụp STATUS, ERROR_CODE và thông tin cần debug trước W1C. PLIC claim/complete là bước khác với việc xóa pending tại NPU.

### 6.9. Isolation và recovery

![Hình 6-11. Điều kiện phục hồi và quyền sở hữu buffer.](has_assets/recovery.png)

REQUEST chặn admission mới và bắt đầu epoch yêu cầu của supervisor. ACK chỉ do phần cứng tạo khi egress/boundary và target đáp ứng điều kiện sạch; qualification cần các mẫu liên tiếp theo implementation. Timeout, W1C hoặc ghi SOFT_RESET không tự chứng minh isolation. Bộ đếm pending bằng 0 cũng không đủ nếu đã phát hiện protocol fault. [S06]

Trình tự phần mềm là REQUEST → chờ ACK → RECOVER → chờ RECOVER_ACK → RELEASE. REQUEST_ID của supervisor và traffic epoch của wrapper có thời điểm tăng khác nhau, không được hoán đổi ý nghĩa. Nếu target stall vĩnh viễn mà không có reset/retirement authority hợp lệ, hệ thống được phép ở HOLD vô hạn.

Mô hình DDR trong boot suite có bốn burst slot, ba beat stage, generation tracking và target reset để retire giao dịch cũ. Bằng chứng này không xác nhận MIG vật lý đã cung cấp tín hiệu tương đương. Attachment FPGA hiện giữ physical isolation ACK ở 0 khi thiếu qualification, nên chưa cho phép tự recovery từ FAULT_HOLD trên bo. [S06, S13, S16]

![Hình 6-12. Isolation guard chỉ cấp ACK khi điều kiện an toàn đúng ở hai mẫu clock liên tiếp; sau đó firmware RECOVER rồi RELEASE.](has_assets/so_do/10_isolation.png)

## 7. Interfaces — Giao tiếp

### 7.1. CSR/Regbus

Hướng tín hiệu trong bảng được nhìn từ npu_top. Wrapper giảm địa chỉ ngoài xuống 48 bit, zero-extend vào core 64 bit. Giao dịch được chấp nhận trên cạnh clk_i khi valid_i và ready_o; ready_o được nối 1 trong RTL hiện hành. [S04, S05]

| Tín hiệu | Hướng | Rộng | Chức năng |
| --- | --- | --- | --- |
| csr_valid_i / csr_write_i | In | 1 / 1 | Yêu cầu hợp lệ; 1=write, 0=read |
| csr_addr_i | In | 64 | Byte address; căn word 4 B |
| csr_wdata_i / csr_wstrb_i | In | 32 / 4 | Write data; strobe bắt buộc 0xF cho write |
| csr_ready_o | Out | 1 | Zero-wait, luôn 1 |
| csr_error_o | Out | 1 | Offset/loại write/strobe hoặc reserved value không hợp lệ |
| csr_rdata_o | Out | 32 | Read data; CONTROL đọc 0 |
| irq_o | Out | 1 | Level IRQ của pending đã enable |

Không dùng partial write. Ghi RO, ghi reserved bits, địa chỉ không căn word hoặc offset không được định nghĩa phải bị từ chối. CONTROL chỉ nhận giá trị 0, 1 hoặc 2; giá trị 3 không hợp lệ dù hai bit thấp đều là command bit. [S02, S04]

### 7.2. AXI master DMA

| Kênh/nhóm | Tín hiệu chủ đạo | Rộng/profile |
| --- | --- | --- |
| AR | araddr, arlen, arsize, arburst, arid, arvalid/arready | Addr core 64/platform 48; LEN 8; SIZE 3; BURST 2; ID 2 bit |
| R | rdata, rresp, rid, rlast, rvalid/rready | DATA 64; RESP/ID 2 bit; LAST 1 |
| AW | awaddr, awlen, awsize, awburst, awid, awvalid/awready | Như AR; không phụ thuộc handshake W |
| W | wdata, wstrb, wlast, wvalid/wready | DATA 64; STRB 8; LAST 1 |
| B | bresp, bid, bvalid/bready | RESP/ID 2 bit |
| Sideband wrapper | lock/cache/prot/qos/region/user | Nối 0 trong profile đã chọn |

Master ID cố định 0; mỗi DMA core chỉ có một outstanding burst theo profile. ID mở rộng ở xbar thuộc routing platform. Cơ chế ID này không tự loại được response giả thuộc epoch cũ bị chèn sau trusted guard. [S05–S07]

### 7.3. Điều khiển tích hợp và quan sát

| Nhóm | Tín hiệu | Hợp đồng |
| --- | --- | --- |
| Clock/reset | clk_i, rst_ni | Cạnh lên; active-low reset; wrapper đồng bộ nhả |
| Điều tiết | stage_ready_i, compute_ce_i | Cho admission/compute tiến; wrapper nối 1 |
| Address policy | dma_addr_bits_i; ram_first_i/ram_last_i; ram_region_valid_i | Width 7; 3×64; 3 bit; inclusive bounds |
| Fault | external_fault_i | Yêu cầu giữ lỗi/isolation theo state controller |
| Core isolation | fabric_isolated_i, domain_reset_done_i, old_responses_blocked_i | Chứng cứ phần cứng; không do firmware tự ghi |
| Output recovery | isolate_req_o, isolation_ack_o, recovery_ack_o | Handshake giữa core/boundary/supervisor |
| Wrapper DDR | ddr_fence_ack_i, ddr_idle_i, ddr_commit_i/address/epoch | Qualification dựa trên commit/retirement thực |
| Monitor | mon_stage_*, mon_kind/tile/chunk, mon_status/error và các counter | Phục vụ assertion/debug; không thay cho ABI phần mềm |

### 7.4. Bản đồ địa chỉ platform

| Vùng | Địa chỉ | Mục đích |
| --- | --- | --- |
| NPU CSR | 0x03010000; window 0x100 B | ABI 1.0, 25 thanh ghi |
| Isolation supervisor | 0x03011000; window 0x100 B | Control/status recovery riêng |
| DMA uncached | [0x80400000,0x80800000) | 4 MiB cho các span packed |
| PLIC | 0x04000000 | NPU source 58, hart 0-M context 0 |
| CLINT | 0x02040000 | Timer của platform |
| Direct firmware entry | 0x80000000 | Cấu hình boot simulation; chưa là production ROM boot |

Profile PLIC dùng 64 nguồn; source 59–63 được buộc 0 ở cấu hình board hiện tại. Không đồng nhất địa chỉ synthetic trong unit test với bản đồ Cheshire này. [S07, S13, S16]

## 8. Registers — Thanh ghi

### 8.1. Register Symbol — Quy ước truy cập

| Ký hiệu | Ý nghĩa |
| --- | --- |
| RO | Chỉ đọc; write trả lỗi bus |
| RW | Đọc/ghi theo write mask và điều kiện hợp lệ |
| RW_IDLE | Chỉ ghi khi phase CSR=IDLE |
| W1P | Ghi 1 phát lệnh; CONTROL đọc trả 0 |
| W1C | Ghi 1 xóa bit; ghi 0 giữ nguyên |
| Reset | Giá trị sau hardware reset; các reset/recovery khác theo mục 6.2 |

Tất cả offset tính từ NPU CSR base. Bảng được sinh trực tiếp từ spec/npu_csr_abi.json để tránh sai lệch offset, access và reset. Các bit không mô tả là reserved; không ghi 1 vào reserved bit. [S02]

### 8.2. Register Table — Danh sách 25 thanh ghi

<!-- ABI_TABLE -->

| Offset | Tên | Access | Reset (hex) | Ý nghĩa |
| --- | --- | --- | --- | --- |
| 0x000 | ID | RO | 0x4E505530 | Định danh ASCII NPU0 |
| 0x004 | CONTROL | W1P | 0x00000000 | START / SOFT_RESET |
| 0x008 | STATUS | RO | 0x00000010 | Phase phần mềm nhìn thấy |
| 0x00C | IRQ_ENABLE | RW | 0x00000000 | Mask DONE/ERROR |
| 0x010 | IRQ_STATUS | W1C | 0x00000000 | Pending DONE/ERROR |
| 0x014 | ERROR_CODE | RO | 0x00000000 | Mã lỗi terminal |
| 0x018 | REJECT_STATUS | W1C | 0x00000000 | Sticky BUSY_START |
| 0x01C | ABI_VERSION | RO | 0x00010000 | ABI major 1, minor 0 |
| 0x020 | A_LO | RW_IDLE | 0x00000000 | A base [31:0] |
| 0x024 | A_HI | RW_IDLE | 0x00000000 | A base [63:32] |
| 0x028 | B_LO | RW_IDLE | 0x00000000 | B base [31:0] |
| 0x02C | B_HI | RW_IDLE | 0x00000000 | B base [63:32] |
| 0x030 | C_LO | RW_IDLE | 0x00000000 | C base [31:0] |
| 0x034 | C_HI | RW_IDLE | 0x00000000 | C base [63:32] |
| 0x038 | M | RW_IDLE | 0x00000000 | Số hàng A/C |
| 0x03C | N | RW_IDLE | 0x00000000 | Số cột B/C |
| 0x040 | K | RW_IDLE | 0x00000000 | Chiều tích vô hướng |
| 0x044 | ACTION_INDEX | RO | 0x00000000 | Tiến độ stage |
| 0x048 | ACTION_COUNT | RO | 0x00000000 | Tổng action snapshot |
| 0x04C | JOB_COUNT | RO | 0x00000000 | Số START được nhận |
| 0x050 | CAPABILITIES | RO | 0x0000000F | Raw/packed/IRQ/full-word |
| 0x054 | MAX_M | RO | 0x00000400 | Giới hạn M = 1024 |
| 0x058 | MAX_N | RO | 0x00000100 | Giới hạn N = 256 |
| 0x05C | MAX_K | RO | 0x00001000 | Giới hạn K = 4096 |
| 0x060 | MAX_ACTIONS | RO | 0x00010000 | Giới hạn action = 65536 |

<!-- END_ABI_TABLE -->

### 8.3. Các trường điều khiển và trạng thái

| Thanh ghi | Bit/trường | Hành vi |
| --- | --- | --- |
| CONTROL | [0] START; [1] SOFT_RESET | Mỗi lần chỉ một command; 0=no-op; 3=bus error |
| STATUS | [0] BUSY; [1] DONE; [2] ERROR; [3] QUIESCE; [4] IDLE | Giá trị theo phase: IDLE 0x10, BUSY 0x01, DONE 0x02, ERROR 0x04, QUIESCE/HOLD 0x09 |
| IRQ_ENABLE | [0] DONE; [1] ERROR | RW; reset 0; không xóa pending khi mask |
| IRQ_STATUS | [0] DONE; [1] ERROR | W1C; event cùng cạnh thắng clear |
| REJECT_STATUS | [0] BUSY_START | Sticky rejection; clear W1C, không hủy job đang chạy |
| CAPABILITIES | [0] RAW_INT32; [1] PACKED_TILES; [2] LEVEL_IRQ; [3] FULL_WORD_WRITES | Reset/read 0x0000000F |
| A/B/C_LO, HI | [31:0] mỗi nửa | Địa chỉ = HI<<32 OR LO; hai write không atomic |
| M/N/K | [31:0] dimension | Kiểm toàn bộ 32 bit trước khi dùng arithmetic thu hẹp |
| ACTION_INDEX | [31:0] tiến độ stage | Tăng theo completion hợp lệ, không theo bus beat |
| ACTION_COUNT | [31:0] S | Số action snapshot của job |
| JOB_COUNT | [31:0] accepted job count | Tăng khi START hợp lệ; reset theo hợp đồng CSR |

HOLD không có bit CSR riêng: STATUS=0x09 cũng dùng cho QUIESCE. Chẩn đoán cần kết hợp ERROR_CODE và supervisor/monitor phù hợp, không tự diễn giải bit mới ngoài ABI. Firmware cần lấy progress trước W1C vì acknowledge terminal state có thể đưa count/index về 0. [S04]

### 8.4. ERROR_CODE

| Mã | Tên | Diễn giải |
| --- | --- | --- |
| 0 | NONE | Không có lỗi được ghi nhận |
| 1 | BAD_DIM | Dimension bằng 0/vượt giới hạn hoặc action cap vượt 65536 |
| 2 | BAD_ALIGN | A/B/C không căn 8 B |
| 3 | ADDRESS_OVERFLOW | Span packed tràn uint64 |
| 4 | ADDRESS_OVERLAP | Span A/B/C giao nhau |
| 5 | DMA_READ_ERROR | Stage đọc DMA lỗi |
| 6 | DMA_WRITE_ERROR | Stage ghi DMA lỗi |
| 7 | COMPUTE_ERROR | Lỗi engine compute theo hợp đồng |
| 8 | COLLECT_ERROR | Lỗi collector theo hợp đồng |
| 9 | DMA_ADDRESS_RANGE | Sai address width hoặc span ngoài RAM allowlist |

Việc có mã lỗi trong ABI không có nghĩa mọi mã đã được kích thích trên phần cứng vật lý. Coverage phải tra test và record theo scope. Validation ưu tiên theo mục 6.3. [S02, S04, S11]

### 8.5. Thanh ghi supervisor riêng

Các offset sau tính từ 0x03011000, không nằm trong 25 CSR của ABI NPU.

| Offset | Tên | Access | Nội dung |
| --- | --- | --- | --- |
| 0x00 | ISO_CONTROL | W1P | REQUEST=1, RECOVER=2, RELEASE=4; một lệnh/write |
| 0x04 | ISO_STATUS | RO | [0] REQUEST; [1] ISOLATED_ACK; [2] RECOVER_ACK |
| 0x08 | REQUEST_ID | RO | Epoch yêu cầu của supervisor; không phải traffic epoch |
| 0x0C | READ_PENDING | RO | Quan sát số read đang chờ |
| 0x10 | WRITE_PENDING | RO | Quan sát số write đang chờ |
| 0x14 | TARGET_RESET | Extension | Mô hình SoC boot: write 1 khi REQUEST; read ACTIVE bit 0, DONE bit 1 |

TARGET_RESET là extension ở target domain của boot model, không có trong npu_isolation_guard core hoặc fixture HAL standalone cũ. Không ghi địa chỉ này trên platform chưa triển khai extension tương ứng. RECOVER chỉ hợp lệ với ACK đủ điều kiện; RELEASE chỉ sau RECOVER_ACK. [S06, S07, S13]

## 9. Operation — Trình tự vận hành

### 9.1. Initial Sequence — Khởi tạo và submit

1. Hoàn tất reset/clock của platform; bảo đảm DDR và vùng DMA đã sẵn sàng theo môi trường thực thi.
2. Đọc ID=0x4E505530 và ABI_VERSION=0x00010000; kiểm capabilities và giới hạn.
3. Xác nhận IDLE và không còn isolation request chưa RELEASE; không tái sử dụng buffer job cũ chưa an toàn.
4. Tính T/Q/S và packed span bằng arithmetic đủ rộng; cấp phát ba vùng căn 8 B, không overlap, nằm trong DMA uncached.
5. Pack A/B, pad tail; dành đủ C packed. Giữ quyền sở hữu các vùng này trong suốt job.
6. Cấu hình PLIC source 58/context 0, ISR và IRQ_ENABLE theo cách chờ được chọn.
7. Ghi A/B/C low và high, M/N/K; thực hiện ordering fence phù hợp trước START.
8. Ghi CONTROL=1; chờ DONE/ERROR bằng poll hoặc IRQ. Timeout chuyển sang quy trình xử lý lỗi, không tự giải phóng buffer.
9. Khi thành công, fence theo HAL, unpack C và chạy hậu xử lý CPU; chỉ tái sử dụng buffer khi ownership đã được trả.

HAL thực tế nằm trong platform/cheshire_v0/npu_hal.c. Cặp write low/high không atomic nên phải thực hiện trong IDLE trước START; snapshot bảo đảm job đang chạy không đọc nửa địa chỉ mới/nửa cũ. FENCE chỉ bảo đảm ordering, không thay cache clean; profile đang dùng vùng uncached. [S07]

### 9.2. Interrupt Sequence — Trình tự ngắt

![Hình 9-1. Trình tự job và xử lý IRQ thành công.](has_assets/sequence.png)

1. NPU đặt pending DONE hoặc ERROR; irq_o lên mức 1 nếu bit tương ứng được enable.
2. PLIC source 58 đưa MEIP tới CPU; handler claim source.
3. Handler chụp IRQ_STATUS, STATUS và ERROR_CODE trước acknowledge. Với source khác phải xử lý theo handler platform.
4. Ghi W1C đúng các pending bit đã quan sát; không dùng đọc STATUS để clear.
5. Complete source tại PLIC; bảo đảm thứ tự MMIO theo HAL/firmware rồi trở về bằng mret.
6. Nếu event mới đến cùng W1C, pending được giữ; CPU phải phục vụ lần ngắt tiếp theo.

Hàm npu_hal_irq chụp lỗi và xóa pending NPU, không tự complete PLIC claim. Boot suite đã thực thi fence iorw,iorw, wfi, MEIP, claim/complete 58, mtvec ISR và mret trên RTL CVA6. [S07, S13]

![Hình 9-2. Trình tự driver ZedBoard zb_npu_run_gemm: cấu hình, START, WFI chờ ngắt GIC ID 61, xóa IRQ_STATUS rồi đọc C. Từ 22/11, Global Timer (PPI 27) đánh thức WFI tại hạn 2 s; mất ngắt thì driver trả -110.](has_assets/so_do/14_trinh_tu_driver_GEMM.png)

Trên ZedBoard, NPU báo ngắt qua `IRQ_F2P[0]` tới GIC SPI 61 thay cho PLIC. Ở chế độ IRQ, `zb_npu_run_gemm` che ngắt CPU (`cpsid i`), đặt bộ so sánh của ARM Global Timer tại thời điểm hiện tại cộng 2 s (666 666 666 tick ở 333 MHz) và bật ngắt PPI 27, rồi mới phát START. CPU chờ bằng WFI; WFI thức dậy khi có ngắt NPU hoặc khi tới hạn. Sau vòng chờ, driver tắt bộ so sánh. Nếu không có ngắt NPU, hàm trả `-110`; NPU giữ DONE/ERROR pending để phần mềm W1C hoặc soft reset trước job kế tiếp. Chế độ polling vốn đã có hạn 2 s. Selftest G9 có ca che SPI 61 để kiểm đường này. [S26, S27]

### 9.3. DMA Sequence — Trình tự một tile

1. Với q=0..Q−1, READ_A tải 512 B vào A SRAM; chỉ hoàn tất khi read stage hợp lệ và quiesced.
2. READ_B tải 512 B vào B SRAM với cùng tile/chunk.
3. COMPUTE chấp nhận rows/cols/valid_k; clear accumulator nếu q=0, giữ partial sum nếu q>0. R2 giữ compute q chạy nền trong khi READ_A/READ_B q+1 nạp bank kia; chỉ đổi bank đọc sau compute done. Lỗi/abort phải drain compute nền trước retire; COLLECT/WRITE_C chưa overlap qua tile.
4. Sau chunk cuối, COLLECT ghi 64 accumulator thành 32 word 64 bit ở C SRAM.
5. WRITE_C chuyển 256 B của tile ra DDR; đợi write response/completion hợp lệ.
6. Chuyển sang tile kế tiếp hoặc DONE nếu đã xong tile cuối.

Nếu base page-aligned, một stage read 512 B cần bốn burst 16 beat, stage write 256 B cần hai burst. Nếu chỉ căn 8 B, việc tách ở 4 KiB có thể tăng số burst. Đối với 17×19×65, có 18 READ_A, 18 READ_B, 18 COMPUTE, 9 COLLECT, 9 WRITE_C; tổng 72 action và 162 burst khi các base page-aligned. [S03, S04]

### 9.4. Abort, lỗi và recovery

| Tình huống | Hành động và quyền sở hữu |
| --- | --- |
| Validation reject trước DMA | Đọc lỗi; acknowledge; sửa request; không xem là job đã thực thi |
| DMA/compute/collect error | Lưu diagnostic; kết quả C invalid; xử lý state và quiescence trước tái sử dụng buffer |
| Poll/IRQ timeout | Giữ buffer; gọi abort/isolation theo HAL; timeout không chứng minh target đã dừng |
| FAULT_HOLD | REQUEST/chờ ACK; nếu target-reset extension được hỗ trợ thì dùng đúng handshake; RECOVER/chờ ACK/RELEASE |
| ACK không xuất hiện | Giữ isolation/buffer; báo lỗi lên tầng quản lý; không ép ACK bằng phần mềm |

Các beat đã commit trước fault được giữ nguyên. Ứng dụng phải chạy lại inference trên bộ dữ liệu hợp lệ sau recovery; không ghép phần C trước và sau lỗi để tạo kết quả. [S06, S07]

## 10. Verification Notes — Ghi chú kiểm chứng

### 10.1. Chiến lược và nguồn expected

Golden model P3-01 độc lập tạo expected GEMM/packing. P1/P2 kiểm hợp đồng toán học, planner, CSR, FSM và AXI theo mức trừu tượng tương ứng. SystemC/TLM loosely timed kiểm chức năng ở mức transaction. P4 dùng RTL thật với Verilator, bus responder và assertions; HAL/RTL và CPU/Cheshire kiểm thêm phần mềm, IRQ, SRAM macro và boundary. Không nạp expected C sẵn vào DUT để giả lập compute. [S08–S13]

Pass của TLM không chứng minh timing/handshake RTL; pass của RTL simulation không chứng minh timing FPGA. Các mode thường và Python -O kiểm hành vi runner/model khi assert Python bị tối ưu; không tương đương hai cấu hình điện áp/tần số của chip.

### 10.2. Ma trận truy vết chức năng

| Yêu cầu HAS | Ca kiểm chủ đạo | Nguồn chứng cứ |
| --- | --- | --- |
| F01/F02: GEMM/chunk | Signed extremes, accumulation qua K chunk, clear tại tile mới | P3-01 golden; P4 vector replay [S08, S11] |
| F03: tail/packing | M/N/K tail, dirty padding, K=1/64/65 và rìa hợp đồng | Vector corpus, packing crosscheck [S03, S08, S11] |
| F04/F05: DMA | Stall, 4 KiB split, AW/W độc lập, W-before-AW, RLAST/response lỗi | P2 DMA contract và P4 executions [S03, S11] |
| F06/F07: CSR | Illegal MMIO, dimension/cap, uint64 overflow, overlap, busy START, snapshot | ABI tests; CSR equivalence [S02, S04, S15] |
| F08/F09: IRQ | Counter, W1C/event cùng cạnh, claim/complete source 58 | Generic RTL, HAL/RTL, CPU boot [S11–S13] |
| F10/F11: reset | Abort khi còn owner, malformed response, HOLD, late commit/response | Boundary assertions, HAL recovery, DDR queued target [S06, S12, S13] |
| F12: network | Mọi tensor/logit thay vì chỉ nhãn cuối | Trained workload và backend parity [S09, S12, S13] |

### 10.3. Các góc kiểm bắt buộc khi thay đổi RTL

Phải giữ valid/payload khi stall; không advance action vì completion sai engine; không COMPUTE từ operand stage lỗi; không COLLECT trước đủ K chunk; không báo DONE trước write cuối; không cho token skew dịch khi CE bị giữ. Validation phải giữ raw dimension đủ 32 bit để tránh giá trị lớn alias thành dimension nhỏ sau thu hẹp arithmetic. [S04, S15]

Kiểm reset khi chỉ AW hoặc chỉ W đã expose, khi read thiếu LAST, khi B tới sớm, khi có commit muộn ở DDR và khi event trùng W1C. Recovery phải giữ ownership tới hardware qualification; firmware không được tạo ACK bằng timeout. SRAM thay công nghệ phải giữ latency, byte mask, CE hold và quy tắc collision. [S05, S06, S12]

### 10.4. Kết quả đã ghi nhận

| Suite | Kết quả/phạm vi mỗi mode | Ngày record UTC |
| --- | --- | --- |
| P3-01 golden | 20 vector; oracle số học/packing độc lập | 22/11/2026 |
| P3-03 SystemC/TLM | 24 directed test Release và Debug+UBSan theo suite | 22/11/2026 |
| P3-04 trained | 100 ảnh/model; 99/100 MLP, 97/100 CNN; tensor parity ba backend, normal/-O | 22/11/2026 |
| P2-05 / P3-02 | P2-05: 6 suite × 2 mode, 200 test/mode, 22 dòng truy vết; P3-02: 43 test + 5 mạng tổng hợp, 56 tensor/mode | 22/11/2026 |
| ZedBoard RTL + phân hệ | 20 vector, 21 CSR, 9 nhóm directed, SVA, AXI-Lite/HP0/IRQ/perf/broadcast, MNIST 99/100 và 97/100 với driver có timeout (host) | 22/11/2026 |
| IP `npu_zynq:1.1` từ IP Catalog | SoC PS+PL 100 MHz: +0,533/+0,035 ns, 12 744 LUT, 10 650 FF, DRC 0, có bitstream | 22/11/2026 |
| P4 generic RTL | 70 actual executions, 20 vector, 21 CSR request; normal/-O PASS | 15/11/2026 |
| HAL-driven RTL | 20 vector, 7 reject, 2 recovery, 200 network/400 GEMM/2300 tensor; PASS | 15/11/2026 |
| CVA6/Cheshire CPU RTL | 223 boot: 20 vector + 1 boot kiểm 7 reject + 2 recovery + 200 network; PASS | 15/11/2026 |
| NPU wrapper OOC R2 | 100 MHz, WNS +1,209 ns, WHS +0,028 ns, DRC 0 | 15/11/2026 |

Số network/vector được tái sử dụng giữa các backend; không cộng các hàng thành số mẫu độc lập. Hash/freshness --check không phải simulation mới. Tài liệu này tổng hợp record hiện có, không chạy lại regression hay Vivado. P3-04: lượt 19/11 ghi FAIL vì bị chạy trên Windows (script yêu cầu WSL nên dừng trước lệnh đầu tiên); ngày 22/11 đã chạy lại trên WSL và PASS, cùng kết quả 99/100 và 97/100 như lượt 18/10. P2-05, P3-01, P3-02, P3-03 cũng được chạy lại ngày 22/11 và `--check` PASS. [S08–S14]






### 10.5. Coverage, formal và giới hạn kết luận

Generic RTL suite ghi 13 nhóm SVA (thêm SVA-13 ping-pong) và bốn cover có hit. Proof boundary 40 clock có abstraction payload chứng minh thuộc tính safety trong mô hình có cận. CSR validation có directed, random, exhaustive và proof thành phần; attempt SAT đơn khối timeout 120 s không được tính PASS. Một số upstream macro SVA dùng ASSERTS_OFF do hạn chế môi trường nên không được kể là đã kiểm. [S11–S15]

Không có kết luận unbounded formal toàn fabric/liveness, tổng code coverage đạt 100%, hoặc fault tolerance vật lý. Candidate CUT=1 của full-SoC FPGA còn thiếu CPU validation gắn với đúng biến thể/checkpoint; kết quả CPU baseline không tự đóng gate này. [S13, S16]

## 11. Integration — Tích hợp

### 11.1. Primitive Modules — Primitive và công nghệ

| Hạng mục | Cài đặt hiện tại | Yêu cầu khi tích hợp/chuyển công nghệ |
| --- | --- | --- |
| A/B/C SRAM | npu_sram_macro, TECH=1 → 3 RAMB36E2 | Đọc đồng bộ một enabled edge, byte mask, CE hold; không reset toàn memory |
| MAC/accumulator | Signed multiply/add và thanh ghi RTL | Tool tự map LUT/DSP; không suy số PE từ số DSP sau route |
| Reset release | Hai FF có async_reg tại wrapper | Placement/CDC/reset review theo công nghệ đích |
| Clock/DDR FPGA | Clocking IP, DDR4 MIG và adapter/CDC của platform | Giữ pin, clock, calibration, reset và constraint đúng candidate |
| PLIC/interconnect/CVA6 | IP upstream theo revision pin | Ghi công; kiểm overlay cache/IRQ và compatibility |

ASIC integration cần macro SRAM, thư viện cell, STA/CDC/reset và kiểm chứng mới. Thay RAMB36E2 bằng memory behavioral không đủ để công bố sign-off công nghệ khác. [S05, S07, S14]

### 11.2. SDC/XDC Constraint — Ràng buộc thời gian

Constraint OOC wrapper đã dùng chu kỳ 10 ns, input/output budget 1 ns và false path từ reset ngoài. Trích trực tiếp từ constraints.xdc của record wrapper: [S14]

```tcl
create_clock -name npu_clk -period 10.000 [get_ports clk_i]
set_input_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == IN && NAME != clk_i && NAME != rst_ni}]
set_output_delay 1.000 -clock npu_clk [get_ports -filter {DIRECTION == OUT}]
set_false_path -from [get_ports rst_ni]
```

Đây là boundary budget OOC, không phải constraint đầy đủ cho board. Khi tích hợp phải kiểm root/generated clocks, I/O delay thực, reset release, CDC, bus-skew của Gray bus và coverage của endpoint. Không dùng blanket false path để che datapath chưa review. Miền NPU chung clock không loại bỏ các crossing SoC↔MIG hoặc JTAG. [S14, S16]

### 11.3. Cache, DDR và IRQ

Cache carve-out overlay giới hạn cached DDR để vùng [0x80400000,0x80800000) được dùng uncached cho DMA. HAL kiểm toàn span và overlap. Không tạo cached alias tới các buffer này; FENCE không tự clean/invalidate cache tùy ý. Nếu thay policy cache phải thêm cơ chế maintenance/coherency phù hợp và kiểm lại visibility CPU↔DMA. [S07]

PLIC phải có source 58 khả dụng và routing tới context 0 hart 0 M-mode; profile dùng 64 nguồn. Firmware phải làm cả acknowledge tại NPU và complete tại PLIC. Target reset/commit signals phải phản ánh sự kiện ở endpoint DDR, không chỉ enqueue hoặc phát B response. [S06, S07, S13]

### 11.4. Kết quả vật lý và điều kiện nghiệm thu

| Scope | Kết quả được ghi | Kết luận |
| --- | --- | --- |
| NPU wrapper OOC R2 | Setup WNS +1,209 ns; WHS +0,028 ns; DRC 0 | Đạt timing OOC 100 MHz |
| Full SoC R2 verified 16/11 | Setup +0,066 ns; hold +0,011 ns; DRC/blackbox 0; CPU gate đúng checkpoint PASS | Đạt timing 100 MHz, chưa bitstream/board |
| Lịch sử R1: closure_queue_full | WNS −0,394 ns; TNS −695,250 ns; 5294 setup endpoint lỗi; WHS +0,006 ns; DRC 0 | Route hoàn tất; setup 10 ns chưa đạt |
| Lịch sử route/skew candidate R1 trên | 243397/243397 net routed; 14 bus-skew constraint PASS | Không thay thế gate setup/CDC/reset |
| Lịch sử floorplan closure_queue_spread_ui_r2 | Dừng theo yêu cầu sau placement/physopt; không có final routed acceptance | Không có kết quả timing cuối để nghiệm thu |
| VCU118 board | Chưa có execution record xác nhận boot/inference | Board sign-off còn mở |

Trạng thái hiện tại lấy từ execution/acceptance R2 ngày 16/11 và CPU gate đúng checkpoint. Các dòng tháng 10 là lịch sử; audit tổng cũ chưa phản ánh R2. Cần review CDC/reset và coverage constraint; hoàn thiện qualification isolation MIG; rồi tạo và kiểm bitstream/boot theo quy trình được chấp thuận. [S16]

## Phụ lục A. Acronyms — Thuật ngữ

| Viết tắt | Diễn giải |
| --- | --- |
| ABI | Application Binary Interface; hợp đồng phần mềm/phần cứng |
| AXI | Advanced eXtensible Interface; giao tiếp truyền dữ liệu của profile DMA |
| CDC | Clock Domain Crossing; giao tiếp qua các miền clock |
| CE | Clock Enable; điều kiện cho state tiến tại cạnh clock |
| CSR | Control and Status Register; thanh ghi điều khiển/trạng thái |
| DMA | Direct Memory Access; truyền dữ liệu bộ nhớ chủ động |
| GEMM | General Matrix Multiplication; nhân ma trận |
| HAS / MAS | High-Level / Micro-Architecture Specification |
| HAL | Hardware Abstraction Layer; lớp phần mềm truy cập thiết bị |
| INT8 / INT32 | Số nguyên có dấu 8 / 32 bit |
| IRQ / ISR | Interrupt Request / Interrupt Service Routine |
| MAC | Multiply-Accumulate; nhân và cộng dồn |
| MIG | Memory Interface Generator; IP điều khiển bộ nhớ FPGA |
| MMIO | Memory-Mapped I/O; truy cập thiết bị qua địa chỉ bộ nhớ |
| NPU / PE | Neural Processing Unit / Processing Element |
| OOC | Out-of-Context; triển khai riêng một khối |
| PLIC | Platform-Level Interrupt Controller |
| RTL / SVA | Register Transfer Level / SystemVerilog Assertions |
| TLM / VP | Transaction-Level Modeling / Virtual Platform |
| W1C / W1P | Write-One-to-Clear / Write-One-Pulse |
| WNS / TNS / WHS | Worst Negative Slack / Total Negative Slack / Worst Hold Slack |

## Phụ lục B. Review — Hồ sơ rà soát

Bảng dưới là trạng thái kỹ thuật tổng hợp để phục vụ review, không phải biên bản đã ký hoặc phê duyệt của một cá nhân/tổ chức.

| ID | Nội dung rà soát | Trạng thái và hành động |
| --- | --- | --- |
| RV01 | Hợp đồng raw INT32 và CPU fallback | Đã mô tả nhất quán với baseline V0 |
| RV02 | ABI 25 CSR và supervisor riêng | Bảng sinh từ schema; cần reviewer xác nhận khi phát hành |
| RV03 | Packing/tail/accumulator | Đã đối chiếu reference/RTL; regression có record theo scope |
| RV04 | IRQ/W1C/reset/ownership | Có simulation evidence; physical recovery chưa đóng |
| RV05 | Wrapper timing 100 MHz | OOC PASS; không mở rộng kết luận sang full SoC |
| RV06 | Full-SoC setup và candidate parity | R2 PASS 16/11: setup +0,066 ns, hold +0,011 ns, CPU gate đúng checkpoint; chưa board |
| RV07 | CDC/reset/MIG qualification | OPEN; cần bằng chứng đúng endpoint và candidate |
| RV08 | Board inference/hiệu năng/công suất | Chưa đo; cần quy trình đo riêng |
| RV09 | Thông tin hành chính và chữ ký | Người biên soạn/người duyệt/đơn vị sở hữu chưa khai báo |
| RV10 | Quyết định phát hành HAS | Chưa phê duyệt; người duyệt điền sau review |

## Phụ lục C. Tổng thể project và sản phẩm bàn giao

### C.1. Lộ trình kỹ thuật P0–P4

| Giai đoạn | Mục đích | Sản phẩm chủ đạo |
| --- | --- | --- |
| P0 | Chốt yêu cầu và baseline V0 | Requirements, config, golden raw INT32 và giới hạn |
| P1-01 | Kiến trúc hệ thống | SoC HAS, ranh giới CPU/NPU, sơ đồ và manifest |
| P1-02 | Compute engine | PE/array math, output-stationary, tail/chunk |
| P1-03 | Scratchpad/DMA | Packing DDR, planner, traffic và address model |
| P1-04 | Điều khiển | CSR/controller/IRQ và reference kết nối |
| P1-05 | Performance/HAS review | Cycle/traffic budget, giả định và quyết định bàn giao |
| P2-01 | ABI và interface | Schema 25 CSR, C header, access/handshake contract |
| P2-02 | Compute timing | Feeder, PRIME/drain, CE/SRAM semantics |
| P2-03 | DMA beat-level | Burst, 4 KiB, AW/W, response và fault contract |
| P2-04 | Live controller | FSM, reset, ownership và integration tests |
| P2-05 | System MAS | Traceability, platform decisions và regression gate |
| P3-01 | Oracle độc lập | Vector format, 20 vector, expected và replay |
| P3-02 | Quantized operators | C11 CPU path, synthetic MLP/CNN, tensor artifact |
| P3-03 | Virtual platform | SystemC/TLM LT, directed tests và backend integration |
| P3-04 | Trained workload | MNIST artifacts/provenance, calibration và parity |
| P4 | RTL và software/SoC verification | Core, wrapper, assertions, HAL, PLIC, CVA6 boot và FPGA flow |

Tài liệu package lịch sử mô tả trạng thái tại thời điểm phát hành package. Khi đánh giá trạng thái hiện tại, đọc record và ghi chú mới nhất đúng scope; không ghép PASS chức năng của baseline với timing của candidate khác. [S01–S17]

### C.2. Bản đồ repository

| Thư mục | Vai trò và điểm vào |
| --- | --- |
| p0/ | Requirements V0 và reference số học |
| p1/ | Các package kiến trúc, PE, memory, control, performance |
| p2/ | ABI/interface, timing, DMA/FSM, system MAS và traceability |
| p3/ | Golden, quantized networks, SystemC VP và trained workload |
| p4/rtl/ | RTL core, wrapper, SRAM, isolation và assertions |
| p4/platform_integration/ | HAL-driven RTL và primitive/boundary checks |
| p4/soc_boot/ | Firmware RV64, CVA6/Cheshire RTL và queued DDR target |
| platform/cheshire_v0/ | Profile pin, HAL, overlay và isolation protocol |
| fpga/vcu118/ | Build toàn SoC Cheshire/CVA6, constraints, checkpoint và live status |
| fpga/zedboard/ | Triển khai tối ưu 100 MHz toàn SoC Zynq-7020 PS+PL, RTL pipelined, `.bit`/`.xsa`/`.elf` và regression |
| tools/csr_width/ | Equivalence, width optimization và publish/check tooling |
| reports/ | Engineering report, architecture, metrics và evidence index |
| reports/do_an_npu/ | HAS này, bản Word, bản thuyết minh và phụ lục |

Workspace ngoài starter kit còn có các checkout cheshire, rocket-chip và SCALE-Sim. Platform được chọn của bản tài liệu này là Cheshire/CVA6 theo profile pin. Việc có repository Rocket Chip hoặc SCALE-Sim trong workspace không chứng minh chúng là CPU/benchmark backend đã dùng trong chuỗi nghiệm thu hiện hành. [S07, S17]

### C.3. Đóng góp của dự án và thành phần ngoài

Đóng góp được mô tả trong repository gồm hợp đồng NPU V0, PE/array, layout packed, SRAM/controller/DMA/CSR, boundary recovery, RTL, HAL, golden/vector, runner và chuỗi đối chiếu. Cheshire, CVA6, PLIC/interconnect, primitive AMD/Xilinx, bộ công cụ mô phỏng/tổng hợp và dữ liệu MNIST là thành phần bên ngoài. Hồ sơ phải giữ revision, provenance và ghi công tương ứng. [S07, S09, S17]

Profile pin ghi Cheshire revision 292d2c091ffed3e194b0f437b5b3460813905e26, CVA6 revision 4c02b24fe7c04690f626776a92274da24f80d1da và AXI revision 78831b6feba265d5ee2683bbf42b4150f8a35c43. Đây là cấu hình nguồn lựa chọn, không thay thế hash của artifact build cụ thể. [S07]

### C.4. Tái lập và bảo toàn bằng chứng

Chạy công cụ từ root NPU_SoC_P0_Starter_Kit. Lệnh kiểm ABI dưới đây dùng Python standard library; --check so artifact với input mà không tái tạo kết quả simulation:

```bash
python p2/01_register_abi_interfaces/generate_abi.py --check
python tools/csr_width/verify.py --check
python tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

Các gate native được thiết lập trong WSL/Linux theo README của từng suite. Khi đổi input, thứ tự dependency của phần platform/RTL là verify_platform.py → p4/run_verification.py → p4/platform_integration/run_verification.py → p4/soc_boot/run_verification.py; phải refresh các gate P0–P3 liên quan trước đó. Equivalence và Vivado là gate riêng. Các lệnh trên là hướng dẫn tái lập, không phải lượt chạy được thực hiện để soạn tài liệu này. [S17]

Record cần invocation, tool/mode, thời gian thực thi, pass/fail/skip và hash input/output. SHA-256 chứng minh đối chiếu byte trong phạm vi record, không phải chữ ký phê duyệt hoặc bằng chứng silicon. Không chỉnh log/JSON/checkpoint gốc để làm báo cáo trông hoàn tất.

## Phụ lục D. Phần mềm và ứng dụng suy luận

### D.1. HAL API

| API | Vai trò |
| --- | --- |
| npu_hal_init | Khởi tạo context/callback MMIO cho platform hoặc fixture |
| npu_hal_validate | Kiểm job và packed span trước truy cập thiết bị |
| npu_hal_submit | Ghi cấu hình, submit và quản lý owns_buffers |
| npu_hal_poll / wait | Chờ terminal state; giới hạn polling không phải isolation proof |
| npu_hal_irq | Chụp error/pending và W1C; PLIC complete do lớp ngoài |
| npu_hal_abort | Yêu cầu dừng theo giao thức, vẫn phải theo dõi ownership |
| npu_hal_recover | REQUEST/ACK/RECOVER/RELEASE theo điều kiện hardware |
| npu_hal_reset_target | Extension target reset chỉ dùng khi platform hỗ trợ |
| npu_hal_fence | Ordering; không tự thay cache maintenance |

Mã trả về gồm NPU_OK=0, NPU_EINVAL=−1, NPU_EBUSY=−2, NPU_ETIME=−3, NPU_EHW=−4 và NPU_EISOLATION=−5. Firmware không được giải phóng buffer chỉ dựa vào mã timeout. Callback MMIO cho phép dùng cùng HAL trong test host; default callback chỉ phù hợp bare-metal platform pin. [S07]

### D.2. Pipeline lượng tử và MLP

Profile sử dụng quantization per-tensor và zero-point 0. CPU cộng bias trước requantization, làm tròn half-away-from-zero theo contract, áp dụng activation và chuyển kiểu phù hợp. Final logits dùng INT32. NPU chỉ nhận GEMM raw. [S09]

MLP trained có graph 784→100→10. FC1 ánh xạ GEMM M=1, N=100, K=784; sau bias/requant/ReLU, FC2 dùng M=1, N=10, K=100. CPU xử lý bias cuối và argmax. Batch 1 chỉ sử dụng một hàng của array trong mỗi tile nên tỷ lệ vị trí output hữu ích thấp; đúng số học không đồng nghĩa sử dụng đầy 64 PE.

### D.3. CNN và im2col

CNN nhận ảnh 28×28×1 NHWC, convolution valid 3×3 với tám kênh, tạo 26×26×8. CPU im2col biến 676 vị trí cửa sổ thành ma trận A kích thước 676×9; NPU chạy GEMM 676×8×9. CPU bias/requant/ReLU và max-pool 2×2 đưa tensor về 13×13×8=1352 phần tử; FC cuối chạy GEMM 1×10×1352, sau đó CPU bias/argmax. [S09]

Tensor checkpoint giữa các bước giúp bắt lỗi thứ tự kênh, im2col, weights hoặc rounding dù nhãn cuối tình cờ đúng. So logits/tensor bit-exact là tiêu chí kiểm implementation; accuracy là tiêu chí chất lượng model trên tập đánh giá.

![Hình D-1. Phân chia phần cứng/phần mềm khi suy luận MLP và CNN: NPU chỉ làm GEMM, CPU làm im2col, pooling, requant và argmax.](has_assets/so_do/16_phan_chia_HW_SW.png)

### D.4. Huấn luyện và đánh giá

| Thuộc tính | MLP | CNN |
| --- | --- | --- |
| Dữ liệu train | 60000 ảnh MNIST train | 60000 ảnh MNIST train |
| Epoch | 8 | 6 |
| Calibration | 512 ảnh train | 512 ảnh train |
| Evaluation | 100 ảnh test chọn trước, 10/class | 100 ảnh test chọn trước, 10/class |
| Accuracy subset | 99/100 = 99% | 97/100 = 97% |
| Tensor comparisons mỗi mode/model | 1000 | 1300 |

Weights/scales và provenance được pin trong artifacts. Các backend tái dùng cùng mẫu; 200 network/mode gồm 100 MLP và 100 CNN, không phải 200 ảnh khác nhau cho từng model. Chưa đánh giá toàn bộ 10000 ảnh test trong phạm vi kết quả này. [S09, S12, S13]

## Phụ lục E. Phân tích số liệu và hiệu năng

### E.1. Tải GEMM của mạng đã huấn luyện

| Layer | M×N×K | T / Q | Action | MAC hữu ích | DMA payload |
| --- | --- | --- | --- | --- | --- |
| MLP FC1 | 1×100×784 | 13 / 13 | 533 | 78400 | 176384 B |
| MLP FC2 | 1×10×100 | 2 / 2 | 16 | 1000 | 4608 B |
| CNN Conv | 676×8×9 | 85 / 1 | 425 | 48672 | 108800 B |
| CNN FC | 1×10×1352 | 2 / 22 | 136 | 13520 | 45568 B |

Các số trên suy từ shape và công thức mục 5.3, chưa phải băng thông đo. MLP có tổng 79400 MAC và 180992 B payload; CNN có 62192 MAC và 154368 B payload. Không tính CPU im2col/pack/unpack, instruction fetch, post-processing hoặc contention trong payload DMA này. [S03, S09]

Tỷ lệ vị trí output PE hữu ích là M×N/(64T): MLP FC1 khoảng 12,0%, FC2 7,8%, CNN Conv 99,4%, CNN FC 7,8%. Chỉ số này không bao gồm fill/drain, valid-K, CE stall hoặc DMA. CNN Conv có K=9 nên vẫn chuyển block operand 512 B dù mỗi block chỉ dùng chín word K.

### E.2. Trần tính toán và các nút thắt

Ở giả định 100 MHz, 64 PE có trần toán học 64×100 triệu = 6,4 GMAC/s nếu mọi PE MAC mỗi clock. Nếu quy ước một MAC gồm một multiply và một add thì bằng 12,8 GOP/s lý thuyết. Hai con số đều là upper bound suy ra, không phải benchmark measured của NPU hay SoC.

Throughput ứng dụng chịu ảnh hưởng bởi DMA một burst outstanding, packing lặp A/B theo tile, tail ngắn vẫn truyền block cố định, fill/drain, bus latency và CPU operators. R2 đã double-buffer A/B và overlap COMPUTE với LOAD chunk kế. Reuse operand, overlap qua tile, burst pipeline và batching vẫn là hướng phát triển. [S24]

### E.3. Tài nguyên và cải thiện CSR timing

| Chỉ tiêu Vivado OOC | Trước tối ưu CSR | Sau tối ưu CSR |
| --- | --- | --- |
| Setup WNS | −0,207 ns | +0,885 ns |
| Setup TNS | −40,448 ns | 0,000 ns |
| Setup failing endpoints | 334 | 0 |
| Hold WHS | +0,043 ns | +0,027 ns |
| LUT | 11216 | 10680 |
| FF | 6055 | 6038 |
| DSP48E2 | 23 | 7 |
| RAMB36E2 | 3 | 3 |

Vivado 2025.1, part xcvu9p-flga2104-2L-e, chu kỳ 10 ns, boundary budget 1 ns. Arithmetic tile/chunk/action trong CSR được thu hẹp theo bound thật để giảm đường tổ hợp; dimension raw vẫn kiểm 32 bit, địa chỉ vẫn 64 bit và cộng span 65 bit. [S14, S15]

Baseline lockstep ghi 264881 job/4443455 clock; follow-up có 561 ca biên và 40000 random job/4 seed; suite CPU có 223 execution/mode được đối chiếu observable/cycle. Các proof thành phần hỗ trợ phép biến đổi nhưng không biến timeout SAT toàn khối thành PASS. Số DSP sau route phản ánh technology mapping, không đổi kiến trúc 64 PE. [S15]

### E.4. Chu kỳ firmware trong mô phỏng

| Workload | Median cycle | Quy đổi giả định 100 MHz | Phạm vi |
| --- | --- | --- | --- |
| MLP trained | 507372 | 5,07372 ms | Firmware kiểm chứng, CPU operators, bus/NPU và DDR model |
| CNN trained | 2768537 | 27,68537 ms | Firmware kiểm chứng, im2col/pool, bus/NPU và DDR model |

Đây là cycle của môi trường mô phỏng có cả phần kiểm chứng/golden comparison trong firmware theo suite, không phải latency inference production hoặc latency PE thuần. Chưa có baseline CPU-only cùng phạm vi để kết luận speedup; chưa đo công suất hoặc DDR bandwidth thực trên bo. [S13]

## Phụ lục F. Nguồn và truy vết

### F.1. Quy tắc sử dụng nguồn

Mọi đường dẫn dưới đây tương đối với root NPU_SoC_P0_Starter_Kit. Mã [Sxx] dùng xuyên suốt tài liệu. Tài liệu kiến trúc xác định hợp đồng; RTL xác nhận cấu trúc/hành vi cài đặt; JSON/log/report thực thi xác nhận kết quả trong scope của nó. Nếu trạng thái tổng hợp và ghi chú FPGA khác nhau, ưu tiên ghi chú/record mới nhất của đúng candidate.

<!-- SOURCES_TABLE -->

### S01. Baseline và yêu cầu V0

- [p0/requirements/NPU_SoC_P0_V0_BASELINE.md](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md)

- [p0/requirements/P0_NPU_SOC_REQUIREMENTS.md](../../p0/requirements/P0_NPU_SOC_REQUIREMENTS.md)



### S02. ABI và thanh ghi

- [p2/01_register_abi_interfaces/spec/npu_csr_abi.json](../../p2/01_register_abi_interfaces/spec/npu_csr_abi.json)

- [p2/01_register_abi_interfaces/include/npu_csr.h](../../p2/01_register_abi_interfaces/include/npu_csr.h)

- [p2/01_register_abi_interfaces/P2_01_REGISTER_ABI_INTERFACES_V0.md](../../p2/01_register_abi_interfaces/P2_01_REGISTER_ABI_INTERFACES_V0.md)



### S03. Kiến trúc, packing và performance model

- [reports/architecture/ARCHITECTURE_AND_FLOW.md](../../reports/architecture/ARCHITECTURE_AND_FLOW.md)

- [p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md](../../p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md)

- [p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md](../../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md)

- [p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md)



### S04. RTL core và control/datapath

- [p4/rtl/npu_top.sv](../../p4/rtl/npu_top.sv)

- [p4/rtl/npu_csr.sv](../../p4/rtl/npu_csr.sv)

- [p4/rtl/npu_controller.sv](../../p4/rtl/npu_controller.sv)

- [p4/rtl/npu_compute.sv](../../p4/rtl/npu_compute.sv)

- [p4/rtl/npu_pe.sv](../../p4/rtl/npu_pe.sv)

- [p4/rtl/npu_array.sv](../../p4/rtl/npu_array.sv)

- [p4/rtl/npu_skew.sv](../../p4/rtl/npu_skew.sv)

- [p4/rtl/npu_collector.sv](../../p4/rtl/npu_collector.sv)

- [p4/rtl/npu_axi_dma.sv](../../p4/rtl/npu_axi_dma.sv)



### S05. Wrapper, SRAM và boundary

- [p4/rtl/npu_platform_wrapper.sv](../../p4/rtl/npu_platform_wrapper.sv)

- [p4/rtl/npu_sram_macro.sv](../../p4/rtl/npu_sram_macro.sv)

- [p4/rtl/npu_scratchpad.sv](../../p4/rtl/npu_scratchpad.sv)

- [p4/rtl/npu_axi_isolation.sv](../../p4/rtl/npu_axi_isolation.sv)

- [p4/rtl/npu_ddr_commit_fence.sv](../../p4/rtl/npu_ddr_commit_fence.sv)



### S06. Isolation/recovery

- [platform/cheshire_v0/ISOLATION_PROTOCOL.md](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md)

- [p4/rtl/npu_isolation_guard.sv](../../p4/rtl/npu_isolation_guard.sv)

- [p4/soc_boot/npu_ddr_queued_target.sv](../../p4/soc_boot/npu_ddr_queued_target.sv)

- [p4/soc_boot/npu_target_reset_supervisor.sv](../../p4/soc_boot/npu_target_reset_supervisor.sv)



### S07. Platform pin và HAL

- [platform/cheshire_v0/profile.json](../../platform/cheshire_v0/profile.json)

- [platform/cheshire_v0/README.md](../../platform/cheshire_v0/README.md)

- [platform/cheshire_v0/npu_hal.h](../../platform/cheshire_v0/npu_hal.h)

- [platform/cheshire_v0/npu_hal.c](../../platform/cheshire_v0/npu_hal.c)

- [p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md](../../p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md)



### S08. Golden và vector

- [p3/01_golden_model_vectors/README.md](../../p3/01_golden_model_vectors/README.md)

- [p3/01_golden_model_vectors/reports/verification.json](../../p3/01_golden_model_vectors/reports/verification.json)



### S09. Quantization và trained MNIST

- [p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md](../../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md)

- [p3/04_trained_workloads/README.md](../../p3/04_trained_workloads/README.md)

- [p3/04_trained_workloads/artifacts/training.json](../../p3/04_trained_workloads/artifacts/training.json)

- [p3/04_trained_workloads/reports/EXECUTION_SUMMARY.md](../../p3/04_trained_workloads/reports/EXECUTION_SUMMARY.md)

- [p3/04_trained_workloads/reports/verification.json](../../p3/04_trained_workloads/reports/verification.json)



### S10. SystemC/TLM

- [p3/03_systemc_tlm_vp/README.md](../../p3/03_systemc_tlm_vp/README.md)

- [p3/03_systemc_tlm_vp/reports/verification.json](../../p3/03_systemc_tlm_vp/reports/verification.json)



### S11. Generic RTL verification

- [p4/README.md](../../p4/README.md)

- [p4/ASSERTION_MAPPING.md](../../p4/ASSERTION_MAPPING.md)

- [p4/reports/verification.json](../../p4/reports/verification.json)



### S12. HAL-driven RTL verification

- [p4/platform_integration/README.md](../../p4/platform_integration/README.md)

- [p4/platform_integration/reports/verification.json](../../p4/platform_integration/reports/verification.json)



### S13. CPU boot, firmware metrics

- [p4/soc_boot/README.md](../../p4/soc_boot/README.md)

- [reports/soc_boot_20261018/verification.json](../../reports/soc_boot_20261018/verification.json)

- [reports/soc_boot_20261018/metrics.json](../../reports/soc_boot_20261018/metrics.json)



### S14. Vivado NPU wrapper OOC

- [reports/csr_width_20261021/TIMING_REPORT.md](../../reports/csr_width_20261021/TIMING_REPORT.md)

- [reports/csr_width_20261021/verification.json](../../reports/csr_width_20261021/verification.json)

- [reports/csr_width_20261021/vivado/constraints.xdc](../../reports/csr_width_20261021/vivado/constraints.xdc)



### S15. CSR validation equivalence

- [reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md](../../reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md)

- [reports/csr_width_20261021/composed_verification.json](../../reports/csr_width_20261021/composed_verification.json)



### S16. Full SoC FPGA VCU118: candidate và gate (record gốc fpga/vcu118 không còn trong workspace, chưa xác minh lại)



### S17. Toàn dự án và engineering history

- [PROJECT_STATUS_REPORT.md](../../PROJECT_STATUS_REPORT.md)

- [reports/PROJECT_ENGINEERING_REPORT.md](../../reports/PROJECT_ENGINEERING_REPORT.md)

- [p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md](../../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md)

- [reports/do_an_npu/NGUON_VA_TRUY_VET.md](../../reports/do_an_npu/NGUON_VA_TRUY_VET.md)



### S18. ASIC Nangate45 và sửa antenna

- [asic/README.md](../../asic/README.md)

- [asic/reports/STATUS.md](../../asic/reports/STATUS.md)

- [asic/reports/physical.json](../../asic/reports/physical.json)

- [asic/reports/postroute_timing.json](../../asic/reports/postroute_timing.json)

- [asic/reports/drc.json](../../asic/reports/drc.json)

- [asic/reports/pvt.json](../../asic/reports/pvt.json)



### S19. Đợt xử lý sau rà soát 30/10/2026

- [reports/project_completion_20261030/STATUS.md](../../reports/project_completion_20261030/STATUS.md)

- [reports/project_completion_20261030/EXTERNAL_QUALIFICATION.md](../../reports/project_completion_20261030/EXTERNAL_QUALIFICATION.md)

- [reports/project_completion_20261030/CONSTRAINTS_REVIEW.md](../../reports/project_completion_20261030/CONSTRAINTS_REVIEW.md)



### S20. Mapping proof và provenance PVT học thuật

- [asic/reports/eqy_equivalence.json](../../asic/reports/eqy_equivalence.json)

- [asic/toolchain/nangate45_corners/provenance.json](../../asic/toolchain/nangate45_corners/provenance.json)



### S21. Inspection CDC và reset cone thực (record gốc fpga/vcu118 không còn trong workspace; tóm tắt trong constraints review)

- [reports/project_completion_20261030/CONSTRAINTS_REVIEW.md](../../reports/project_completion_20261030/CONSTRAINTS_REVIEW.md)



### S22. Lint tĩnh hai cấu hình memory

- [reports/project_completion_20261030/RTL_LINT_REVIEW.md](../../reports/project_completion_20261030/RTL_LINT_REVIEW.md)

- [reports/project_completion_20261030/RTL_LINT_EXECUTION.json](../../reports/project_completion_20261030/RTL_LINT_EXECUTION.json)

- [reports/project_completion_20261030/RTL_MAPPED_LINT_EXECUTION.json](../../reports/project_completion_20261030/RTL_MAPPED_LINT_EXECUTION.json)



### S24. Kết quả R2 hiện tại: benchmark, FPGA và ASIC

- [PROJECT_STATUS_REPORT.md](../../PROJECT_STATUS_REPORT.md)

- [reports/DOCUMENTATION_SOURCES.json](../../reports/DOCUMENTATION_SOURCES.json)

- [reports/benchmark_20261111/README.md](../../reports/benchmark_20261111/README.md)

- [reports/benchmark_20261111/benchmark_results.json](../../reports/benchmark_20261111/benchmark_results.json)

- [reports/pingpong_20261115/vivado_r4/implementation.json](../../reports/pingpong_20261115/vivado_r4/implementation.json)

- [asic/reports/eqy_equivalence.json](../../asic/reports/eqy_equivalence.json)



### S23. Freshness hồ sơ CDC/reset và lint

- [reports/project_completion_20261030/check_auxiliary.py](../../reports/project_completion_20261030/check_auxiliary.py)

- [reports/project_completion_20261030/auxiliary_check_0.log](../../reports/project_completion_20261030/auxiliary_check_0.log)

- [reports/project_completion_20261030/auxiliary_check_1.log](../../reports/project_completion_20261030/auxiliary_check_1.log)



### S25. Triển khai và tối ưu 100 MHz trên ZedBoard Zynq-7020 PS+PL

- [fpga/zedboard/README.md](../../fpga/zedboard/README.md)

- [fpga/zedboard/reports/ooc_100mhz/implementation.json](../../fpga/zedboard/reports/ooc_100mhz/implementation.json)

- [fpga/zedboard/reports/soc_100mhz/implementation.json](../../fpga/zedboard/reports/soc_100mhz/implementation.json)

- [fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json](../../fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json)

- [fpga/zedboard/reports/verification.json](../../fpga/zedboard/reports/verification.json)

- [reports/zedboard_feasibility/implementation.json](../../reports/zedboard_feasibility/implementation.json)



### S26. Chạy trên ZedBoard thật 20/11/2026: MNIST 10 000 ảnh và selftest

- [fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md)

- [fpga/zedboard/reports/board_run/README.md](../../fpga/zedboard/reports/board_run/README.md)

- [fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json)

- [fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv)

- [fpga/zedboard/reports/board_run/selftest_20261120_162450/uart.log](../../fpga/zedboard/reports/board_run/selftest_20261120_162450/uart.log)

- [fpga/zedboard/rtl/zedboard_npu_subsys.sv](../../fpga/zedboard/rtl/zedboard_npu_subsys.sv)

- [fpga/zedboard/rtl/npu_axi_dma.sv](../../fpga/zedboard/rtl/npu_axi_dma.sv)



### S27. Sửa lỗi sau đánh giá 22/11/2026: IP v2, timeout driver, regression chạy lại

- [ip_package/npu_zynq_v1.1/validation/validation.json](../../ip_package/npu_zynq_v1.1/validation/validation.json)

- [ip_package/npu_zynq_v1.1/README.md](../../ip_package/npu_zynq_v1.1/README.md)

- [ip_package/npu_zynq_v1.1/scripts/validate_ip.tcl](../../ip_package/npu_zynq_v1.1/scripts/validate_ip.tcl)

- [ip_package/npu_zynq_v1.1/package_ip.py](../../ip_package/npu_zynq_v1.1/package_ip.py)

- [fpga/zedboard/sw/zedboard_npu_driver.c](../../fpga/zedboard/sw/zedboard_npu_driver.c)

- [fpga/zedboard/sw/zedboard_selftest_app.c](../../fpga/zedboard/sw/zedboard_selftest_app.c)

- [fpga/zedboard/reports/verification.json](../../fpga/zedboard/reports/verification.json)

- [p2/05_soc_integration_verification/reports/regression.json](../../p2/05_soc_integration_verification/reports/regression.json)

- [p3/04_trained_workloads/reports/verification.json](../../p3/04_trained_workloads/reports/verification.json)



<!-- END_SOURCES_TABLE -->

### F.2. Cấu trúc tài liệu

| Phần | Nội dung trong HAS NPU |
| --- | --- |
| Trang bìa, kiểm soát tài liệu | Mục lục, lịch sử phiên bản, danh mục bảng/hình |
| Mục 1–3 | Tổng quan, chức năng hỗ trợ và ngoài phạm vi của NPU V0 |
| Mục 4–5 | Sơ đồ SoC/core; phân biệt hằng số kiến trúc với parameter |
| Mục 6–7 | Compute/DMA/CSR/IRQ/reset; Regbus và AXI |
| Mục 8–9 | 25 CSR, cửa sổ supervisor riêng và trình tự phần mềm |
| Mục 10–11 | Ghi chú kiểm chứng, primitive, constraints và gate tích hợp |
| Phụ lục A–B | Thuật ngữ và trạng thái review |
| Phụ lục C–H | Toàn project P0–P4, HAL/workload, số liệu, nguồn, ASIC và benchmark R2 |
| Phụ lục I | ZedBoard Zynq-7020 100 MHz: tối ưu vi kiến trúc, build v1/v2, kết quả chạy board thật, sửa lỗi sau đánh giá 22/11 |
| Phụ lục J | Quyết định thiết kế (ADR-001..003), danh sách mục mở và sơ đồ timing giao tiếp |

## G. ASIC R2 và hồ sơ kiểm chứng cập nhật 16/11/2026

Lượt R2 ngày 15/11 đã chạy lại synthesis/P&R, extracted TT, GDS và
full-chip DRC. Hồ sơ thời gian và mã kết thúc thật nằm ở S19; các lượt
thử nghiệm thất bại được giữ riêng, không dùng làm kết quả nghiệm thu.

### G.1. Nangate45 R2 sau sửa antenna

Nhánh ASIC triển khai riêng IP NPU, giữ số học và ABI V0. Scratchpad A/B/C
được map thành flip-flop/mux của standard-cell library, dung lượng logic
2 304 byte (A/B mỗi SRAM hai bank 512 B, C 256 B). Clock mục tiêu 10 ns, I/O budget 1 ns và uncertainty 0,1 ns
là giả định thiết kế khám phá. P&R tối ưu TT; timing steady-state không
bao gồm qualification reset release, multi-RC hoặc multi-mode. [S18]

| Bằng chứng thực thi | Kết quả và phạm vi |
| --- | --- |
| Synthesis | 128 800 cell; cell area 250 251,470 µm² theo Liberty |
| Physical R2 | 2 833 hold buffer; 48 ANTENNA_X1; router violation 0 |
| Cell area sau P&R | 312 118 µm² theo OpenROAD; không phải diện tích die hoặc số đo silicon |
| Extracted TT | Setup WNS +5,412118462 ns; hold +0,001536882 ns; TNS 0, chu kỳ 10 ns |
| Streamout | GDS dùng cell library thật, đọc lại top và không thiếu cell |
| Full-chip flat DRC | PASS, 0 marker trong deck FreePDK45 học thuật đã pin |

Fresh driver chỉ xóa net GROUND rỗng hoàn toàn khi không có pin, wire hoặc
special wire; legalize/check placement sau khi chèn diode, yêu cầu log
router hoàn tất và violation cuối bằng 0. Checkpoint, source, library,
netlist/SDC, SPEF, GDS và report được bind hash. Baseline diode trước rebuild
được archive ở S19; bản ba marker antenna trước sửa giữ trong
`asic/reports/archive_pre_antenna_diode_20261029`. [S18–S19]

### G.1a. Ba PVT trên cùng extracted RC

STA thực đã chạy với ba Liberty Nangate45 có provenance riêng, cùng netlist,
SDC và SPEF của route TT; không phải model delay nhân hệ số. [S18–S20]

| Corner | Điện áp / nhiệt độ | Setup WNS (ns) | Hold WNS (ns) | Kết luận |
| --- | --- | --- | --- | --- |
| TT | 1,10 V / 25 °C | +5,412118462 | +0,001536882 | Đạt |
| SS | 0,95 V / 125 °C | −5,909521040 | +0,108547285 | Setup chưa đạt |
| FF | 1,25 V / 0 °C | +6,478652909 | −0,038408888 | Hold chưa đạt |

Trạng thái là `TIMING_OPEN_THREE_PVT_SAME_RC`; mã trả về 1 được giữ nguyên.
TT baseline PASS không được mở rộng thành ba corner PASS. Lượt thử tối ưu
đồng thời ba corner trước đó tạo 50 422 hold buffer nhưng chưa sửa hết hold,
được dừng và archive là thất bại; fresh V4 trở lại TT để có baseline tái lập.
Cần tiếp tục thay đổi timing/implementation để đóng SS/FF, đồng thời cần
RC corner và mode hợp lệ của công nghệ đích cho sign-off. [S19–S20]

### G.2. Giới hạn nghiệm thu và quy trình bằng chứng

DRC học thuật sạch không thay thế foundry DRC/LVS, antenna của công nghệ đích,
IR/EM, DFT/ATPG, memory test, workload power hoặc extracted multi-corner STA.
Chưa có PDK/library và bo VCU118 của lab trong đợt xử lý này. Bằng chứng
equivalence phải được đọc cùng giả định và phạm vi của proof; gate replay
zero-delay không thay proof. R2 hiện có EQY/PDR 648/648 PASS dưới semantics HDL undef-aware và async2sync; chưa qualification initial/reset hoặc physical ECO/DFT. [S18–S19]

P2-05/P3-01/P3-02/P3-03 đã được thực thi lại thay cho thay hash README trong
record cũ. Delivery metadata trỏ tới đúng record P3-02 mới; VP được kiểm lại
sau thay đổi manifest. Audit tổng phải được tạo từ các verifier PASS hiện
hành, giữ timestamp thực thi riêng của RTL/HAL/CPU khi chúng không chạy lại.
Simulator CUT=1 đã có build riêng; việc build không thay thế corpus CPU gắn
với đúng implementation candidate hoặc nghiệm thu timing FPGA. [S19]

### G.3. Lịch sử CPU CUT=1 và hai lượt route 30/10

Corpus CPU cho đúng `closure_queue_full` đã chạy xong thường và `-O`, mỗi
mode 223 boot, 200 mạng, 2 300 so sánh tensor, skip 0. Độ chính xác subset
MLP 99/100, CNN 97/100; đây là cùng corpus baseline, không phải mẫu độc lập
mới. Checkpoint/hash của candidate được giữ trong verification record;
kết quả lịch sử không chuyển sang candidate khác. R2 hiện tại có corpus riêng ngày 16/11 và đã gắn gate vào checkpoint locality R2. [S16, S24]

| Candidate route 30/10 | Setup WNS/TNS (ns) | Endpoint lỗi | Hold WNS (ns) | DRC / blackbox | Bus-skew |
| --- | --- | --- | --- | --- | --- |
| Queue postphys | −0,378 / −438,138 | 4 403 | +0,001 | 0 / 0 | 14/14 PASS |
| Queue resume Explore | −0,455 / −506,510 | 4 040 | +0,001 | 0 / 0 | 14/14 PASS |

Cả hai vẫn OPEN setup tại 100 MHz. Worst path của resume Explore nằm trong
CVA6, hgatp VMID tới cache enable, 30 mức logic; logic 2,409 ns và routing
7,759 ns. Các thử nghiệm floorplan tiếp theo cần execution/timing riêng;
không thay clock hoặc thêm waiver để biến kết quả âm thành PASS. [S16–S19]

### G.4. Inspection CDC/reset trên checkpoint đã route

Inspection chỉ đọc xác định crossing SoC → sys_clk tại
`rst_input_async_reg[0]/PRE` của MIG, được tool báo CDC-9 Info và CDC-10
Critical, User Ignored/False Path. Cone thực có hai nguồn reset: port
`sys_reset` và VIO thuộc clock 100 MHz; LUT2 INIT `4'hE` thực hiện OR trước
PRE của FDPE tầng đầu. Report, checkpoint và execution đều có hash. [S21]

Kết quả xác định cấu trúc gây cảnh báo, chưa phải CDC/RDC sign-off. Chưa có
waiver mới; pulse width, metastability, release/reset protocol, nhóm JTAG
unknown và hành vi DDR trên bo vẫn cần qualification đúng cấu hình. [S19–S21]

### G.5. Lint tĩnh theo cấu hình memory

Verilator 5.032 đã lint top ASIC TECH=0: mã trả về 0, 75 warning
(40 port để trống, 6 generate chưa đặt tên, 28 unused signal, 1 reset dùng
cùng enable SRAM). Không có warning latch, multiple-driver, loop hoặc width
trong lượt này; reset/RDC vẫn cần qualification riêng. [S22]

Fixture mapped wrapper TECH=1 dùng model RAMB36E2 đã pin, `--timing` và
global startup GSR/GTS=0 như harness HAL hiện có. Lượt cuối trả mã 0 với
272 warning, trong đó 181 nằm trong model primitive. Danh sách đầy đủ và
hai lỗi setup ban đầu được giữ trong record/log, không coi warning là đã
waiver hoặc startup/CDC toàn SoC đã PASS. Không sửa RTL để làm sạch log. [S22]

Hai inspection CDC/reset và hai record lint đã được kiểm freshness thường
và `-O`: 735 file nguồn, output và log khớp các binding; không có producer
bị thiếu. Đây là PASS integrity của hồ sơ, giữ nguyên warning và các gate
CDC/RDC/board/PDK chưa nghiệm thu. [S23]


## H. Benchmark R2 và phạm vi số liệu hiện tại

Nguồn S24: đo mcycle trong mô phỏng CVA6/Cheshire, giả định 100 MHz,
ngày 15/11; CPU là vòng lặp C vô hướng -O2. Mỗi ranh giới phase có
fence iorw,iorw. Pha NPU hw bao gồm HAL submit, MMIO, PLIC/WFI và ISR,
không phải cycle START→DONE thuần accelerator. [S24]

| Chỉ tiêu | Kết quả |
| --- | --- |
| Speedup pha HAL submit → ISR trên GEMM | 0,93–68,59× |
| Hiệu suất PE tốt nhất trên khoảng đo này | 6,51/64 MAC/cycle = 10,2 % |
| MLP image 0, e2e base / fast packing | 1,62× / 3,20× |
| CNN image 0, e2e base / fast packing | 1,00× / 3,40× |
| R2 so R1, pha NPU khi nhiều K chunk | Giảm khoảng 5–14 %; single-chunk không đổi |
| Wrapper R2 OOC | 6 045 FF, 7 DSP, 3 RAMB36E2; LUT prefix cell count 15 376 |
| Full SoC R2 ngày 16/11 | Setup +0,066 ns, hold +0,011 ns, DRC/blackbox 0; CPU gate PASS |
| ASIC EQY/PDR R2 | 648/648 partition PASS; chưa physical ECO/DFT, initial/reset qualification |

Số LUT prefix không thay utilization LUT Vivado R1 ở phụ lục E. Gói IP
rtl/core và p4/rtl đều bật R2 mặc định; các ví dụ rtl/r2_extensions vẫn stand-alone.
Metadata synthesis.json còn mô tả 1 280 B theo R1; dung lượng R2 thực tế
theo RTL là 2 304 B. Không sửa record thực thi để thay mô tả này.
Chưa bitstream trên VCU118, foundry sign-off hoặc full MNIST test set.


## I. Triển khai và tối ưu 100 MHz trên ZedBoard Zynq-7020 (PS + PL)

### I.1. Nút thắt timing ở RTL baseline và giải pháp vi kiến trúc

Khi tổng hợp bản RTL R2 chưa pipeline (`p4/rtl`) lên chip Artix-7 speed grade `-1` của mạch ZedBoard (`xc7z020clg484-1`), thiết kế chỉ đạt **33,3 MHz** (setup WNS +3,401 ns; trượt −12,075 ns ở 100 MHz và −0,213 ns ở 40 MHz) do chuỗi tổ hợp kiểm tra CSR ~22,6 ns, 7 DSP nhân địa chỉ ở `npu_controller` và fanout cao tại mảng 64 PE. Nhánh `fpga/zedboard/` tối ưu triệt để đường găng để đạt trọn vẹn **100,0 MHz** mà vẫn giữ nguyên `p4/rtl` đóng băng và hợp đồng ABI 1.0: [S25]

- **Pipeline 3 chặng bảo toàn Isolation trong `npu_csr` (`IDLE → VAL1 → VAL2 → ERROR / QUIESCE / BUSY`):** tách kiểm tra kích thước/căn lề, tính span dạng `{tile_chunks - 1, 9'h1ff}` không dùng bộ nhân, và kiểm tra tràn/chồng lấp/vùng RAM theo trang 4 KiB thành các chu kỳ riêng; khi `isolate_i` xuất hiện giữa `VAL1`/`VAL2`, job lỗi vẫn vào `ERROR (4)` còn job hợp lệ vào `QUIESCE (9)` (chặn `start_o` và giữ quyền sở hữu tới `RECOVER`).
- **Controller không bộ nhân (0 DSP) và `OPT_A_BROADCAST`:** thay toàn bộ phép nhân địa chỉ `base + index × bytes` bằng thanh ghi cộng dồn từng bước (+512 B cho A/B, +256 B cho C), giảm 100% DSP của controller (từ 7 xuống 0) và 75,8% LUT khối điều khiển; đồng thời hỗ trợ tái sử dụng ma trận A qua các cột N-tile khi bật `OPT_A_BROADCAST`.
- **Pipeline BRAM, mảng PE và Gasket:** chèn thanh ghi đầu ra `RAMB36E1` (`a_pipe_q`/`b_pipe_q`), tách thanh ghi tích 16-bit (`prod_q`) khỏi thanh ghi cộng dồn 32-bit trong `npu_pe` (pha `COMPUTE` là `valid_k + 16` chu kỳ, tăng 1 chu kỳ cho mỗi K-chunk đổi lấy xung nhịp tăng 3,0×), nhân bản thanh ghi điều khiển riêng cho từng hàng PE, chuyển `wbuf` trong `npu_axi_isolation` sang Distributed LUTRAM và đăng ký kênh `W` cùng cầu nối AXI4-Lite.

### I.2. Kết quả vật lý Vivado 2025.1 và phân hệ Zynq-7020 PS + PL

Hệ thống SoC tích hợp ARM Cortex-A9 PS7 (`FCLK_CLK0 = 100,0 MHz`), cổng điều khiển `M_AXI_GP0` (`0x43C0_0000` cho 25 thanh ghi ABI 1.0, `0x43C0_1000` cho Isolation, `0x43C0_2000` cho trang mở rộng `ZED1` gồm `OPT_A_BROADCAST` và 4 thanh ghi đếm chu kỳ phần cứng 100 MHz `CYCLES_LAST_JOB` / `CYCLES_COMPUTE` / `CYCLES_DMA` / `CYCLES_OVERLAP`), cổng dữ liệu `S_AXI_HP0` 64-bit kết nối vùng DDR3 Non-Cacheable 16 MiB `[0x1000_0000, 0x1100_0000)`, ngắt `IRQ_F2P[0]` (GIC ID 61) và 8 đèn LED (`LD0..LD7`). [S25]

| Cấu hình trên `xc7z020clg484-1` | Tần số | Setup WNS / Hold WHS | Tài nguyên chính | Trạng thái và sản phẩm |
| --- | --- | --- | --- | --- |
| Baseline R2 chưa pipeline (OOC) | 100,0 MHz | −12,075 ns / +0,100 ns | 10 996 LUT, 6 056 FF, 9 DSP48E1, 3 RAMB36E1 | Không đạt 100 MHz (chỉ đạt 33,3 MHz) |
| Wrapper NPU tối ưu (OOC) | 100,0 MHz | +0,561 ns / +0,086 ns | 10 784 LUT, 8 355 FF, 3 DSP48E1, 3 RAMB36E1 | PASS, DRC 0 |
| Toàn SoC Zynq-7020 PS + PL, v1 (18/11) | 100,0 MHz | +0,269 ns / +0,029 ns | 12 448 LUT (23,40%), 10 439 FF (9,81%), 3 DSP48E1 (1,36%), 3 RAMB36E1 (2,14%) | PASS, DRC 0; baseline so sánh |
| **Toàn SoC Zynq-7020 PS + PL, v2 (20/11, hiện hành)** | **100,0 MHz** | **+0,533 ns / +0,035 ns** | **12 744 LUT (23,95%), 10 650 FF (10,01%), 3 DSP48E1 (1,36%), 3 RAMB36E1 (2,14%)** | **PASS, DRC 0; đã chạy trên board thật** |

Kiểm chứng hồi quy của nhánh ZedBoard đạt `PASS` trên toàn bộ 9 nhóm test P4/SVA, testbench phân hệ `zedboard_subsys_tb` (gồm cả `OPT_A_BROADCAST` và đếm chu kỳ phần cứng) cùng kiểm tra bit-exact ứng dụng C bare-metal trên 100 ảnh MNIST (MLP 99/100, CNN 97/100, 0 sai khác bit). Ngày 20/11, bản v2 đã được nạp qua JTAG và chạy trên ZedBoard thật: selftest 185/185 PASS, MNIST 10 000 ảnh bit-exact (MLP 97,45%, CNN 97,59%; nhanh hơn CPU 3,89× và 1,38×). [S25]


![Hình I-1. Hệ thống NPU trên Zynq-7020: GP0 điều khiển, HP0 truyền dữ liệu, IRQ_F2P báo ngắt (GIC ID 61), PL 100 MHz.](has_assets/so_do/12_he_thong_zynq7020.png)

![Hình I-2. Cầu AXI4-Lite, IRQ và ba cửa sổ địa chỉ từ 0x43C0_0000: CSR, supervisor và trang mở rộng EXT với bộ đếm hiệu năng.](has_assets/so_do/11_bridge_irq_perf.png)

### I.3. Build v2: `OPT_DMA_PIPE` và `OPT_TRIM_K`

Build v2 ngày 20/11 (bitstream `17d73d19…`) thêm hai tùy chọn hiệu năng cho DMA và controller. Cả hai được bật qua thanh ghi `EXT_CTRL` ở trang `ZED1` (`0x43C0_2000`). Khi cả hai tắt (mặc định), engine giống ABI 1.0 đến từng chu kỳ, và đây là chế độ chạy golden P4. [S25, S26]

| Bit `EXT_CTRL` | Tên | Ý nghĩa |
| --- | --- | --- |
| 0 | `OPT_A_BROADCAST` | Tái sử dụng dải A đã pack qua các N-tile (có từ v1) |
| 1 | `PERF_CLEAR` | Xung xóa 4 bộ đếm chu kỳ phần cứng |
| 2 | `OPT_TRIM_K` | `READ_A`/`READ_B` chỉ đọc `valid_k × 8` byte thay vì 512 B, ví dụ 72 B cho chunk K = 9 của lớp conv |
| 3 | `OPT_DMA_PIPE` | Cho tối đa 4 read burst cùng chờ phản hồi (AXI ID 0, trả theo thứ tự); ghi C 1 beat mỗi chu kỳ thay vì 1 beat mỗi 3 chu kỳ |

Bit 2 và 3 đọc lại đúng giá trị đã ghi. Bitstream v1 đọc hai bit này là 0, nên firmware dùng chúng để tự nhận biết phiên bản phần cứng. Khi có abort hoặc lỗi, DMA ngừng phát AR mới nhưng vẫn xả hết các burst đã phát trước khi kết thúc. Gasket `npu_axi_isolation` theo dõi độ dài từng burst để kiểm `RLAST`, và chỉ báo sạch khi không còn read nào đang chờ. Hai tùy chọn được lấy mẫu khi job bắt đầu.

Firmware v2 đọc C theo burst 32 B, chạy max-pool trước requant (1 352 phép requant thay vì 5 408; vẫn bit-exact vì M0 > 0) và ghi kết quả requant thẳng vào buffer A của lớp FC.

| GEMM trên board | v1 (PL cycle) | v2 (PL cycle) | v2 / v1 |
| --- | ---: | ---: | ---: |
| 16×16×64 | 2 498 | 1 675 | 1,49× |
| 64×64×64 | 39 909 | 26 854 | 1,49× |
| 128×128×128 | 243 086 | 155 251 | 1,57× |
| 256×256×256 | 1 640 846 | 998 419 | 1,64× (16,8 MAC/cycle) |

![Hình I-3. Hai đường truyền trong AXI DMA ở chế độ OPT_DMA_PIPE: FIFO 4 độ dài burst cho đường đọc, FIFO 2 mục cho đường ghi C.](has_assets/so_do/03_DMA_AXI.png)

![Hình I-4. Hiệu suất mảng (MAC/chu kỳ PL) đo trên ZedBoard 100 MHz: v2 đạt 16,8 MAC/chu kỳ ở 256³, tức 26% đỉnh 64.](has_assets/so_do/17_hieu_suat_mang_MAC.png)

### I.4. Kết quả chạy trên ZedBoard thật (20/11/2026)

Board boot qua JTAG, log qua UART, PL clock 100 MHz. Hash bitstream và ELF trong log khớp `fpga/zedboard/reports/verification.json`. [S26]

| Lượt chạy | Kết quả |
| --- | --- |
| MNIST 10 000 ảnh, v2 | MLP 97,45% (9 745), CNN 97,59% (9 759); bit-exact CPU/NPU 10 000/10 000 cho cả hai mạng |
| Thời gian trung bình mỗi ảnh, v2 | MLP: CPU 1 519,86 µs, NPU path 390,75 µs (3,89×). CNN: CPU 904,03 µs, NPU path 654,25 µs (1,38×) |
| So với v1 trên cùng 10 000 ảnh | Không ảnh nào đổi dự đoán; NPU path mỗi ảnh MLP 674 → 391 µs, CNN 1 552 → 654 µs |
| 100 ảnh builtin (cùng tập P3-04) | MLP 99/100, CNN 97/100, bit-exact 100/100, IRQ 4/4 |
| Selftest độ bền, v2 | 185 PASS, 0 FAIL: 43 truy cập sai bị SLVERR, mã lỗi validation đúng, reset giữa job, isolation/recovery, shape biên và ngẫu nhiên, toán hạng cực trị; 3 IRQ đúng kỳ vọng |

Chưa kiểm tra công suất và chạy liên tục thời gian dài. CPU baseline là code C vô hướng `-O2`, chưa dùng NEON.

![Hình I-5. Phân rã thời gian mỗi ảnh, trung bình 10 000 ảnh MNIST trên ZedBoard (µs): CNN có 54% thời gian nằm ngoài bộ đếm PL.](has_assets/so_do/18_phan_ra_thoi_gian_anh.png)

### I.5. Sửa lỗi sau đánh giá (22/11/2026)

Một lượt rà soát sau khi chạy board nêu bốn vấn đề. Cả bốn đã được kiểm lại trực tiếp trên mã nguồn, log và lệnh `--check`. [S27]

| Vấn đề | Nguyên nhân đã xác minh | Xử lý | Trạng thái |
| --- | --- | --- | --- |
| Gói Vivado `npu_zynq:1.1` còn bản v1 | `package_ip.py --check` lệch 6 file RTL, 2 file driver, 1 testbench và README; `validate_ip.tcl` thoát mã 0 cả khi trạng thái `TIMING_OR_DRC_OPEN` | Đóng gói lại từ `fpga/zedboard`; validate thoát mã 2 khi không PASS; `package_ip.py` xóa `validation.json` cũ và đọc lại trạng thái | Xong: dựng từ IP đạt +0,533/+0,035 ns, 12 744 LUT, 10 650 FF, DRC 0, 0 critical warning; `--check` PASS (22 nguồn, 33 hash) |
| Driver thiếu timeout ở chế độ IRQ | Vòng `while (!g_irq_fired)` với `wfi` không có hạn; nhánh polling có hạn 2 s | Global Timer (PPI 27) đánh thức WFI tại hạn 2 s, trả `-110`; thêm ca mất ngắt vào selftest G9 | Xong: biên dịch `-Werror` cho ba firmware và bản host; regression ZedBoard PASS |
| Isolation chưa xác nhận tới DDR | `ddr_fence_ack_i` lấy từ `bnd_idle_w`, `ddr_idle_i` = 1, `ddr_commit_i` = 0 | Không sửa được bằng RTL vì DDR Zynq không có tín hiệu retire; ghi rõ phạm vi bằng chứng | Mở (ADR-003): ACK chỉ xác nhận HP0 idle; G5 13/13 chứng minh trình tự |
| Hồ sơ regression chưa đồng bộ | `README.md` gốc nằm trong hash đầu vào và đã đổi; P3-03 lệch ba manifest phụ thuộc; P3-04 lượt 19/11 chạy trên Windows nên dừng trước lệnh đầu tiên | Chạy lại trên WSL theo thứ tự P2-05 → P3-01 → P3-02 → P3-03, rồi P3-04 | Xong: cả năm `--check` PASS; P3-04 cho lại 99/100 và 97/100 |

Các số đo trên board ở mục I.4 dùng đường polling của driver, không phụ thuộc vào thay đổi ở chế độ IRQ.

## J. Quyết định thiết kế và mục mở

Phụ lục này giữ lại các nội dung trước đây chỉ có trong đặc tả tiếng Anh `doc/spec.md`.

### J.1. ADR-001: Mảng systolic 8×8 output-stationary, K_TILE = 64

Các phương án đã xét: (A) chỉ dùng CPU vô hướng; (B) engine 1-D 8 MAC đọc toán hạng trực tiếp qua AXI, không được hiện thực; (C) mảng 8×8 output-stationary, K_TILE = 64, SRAM tile 1,25 KiB ở R1 (2,25 KiB với hai bank R2) và DMA burst.

| Tiêu chí | A: CPU vô hướng | B: 1-D 8 MAC (không build) | C: mảng 8×8 OS |
| --- | --- | --- | --- |
| MAC/cycle đỉnh | < 0,1 (đo 10,4–13,0 cycle/MAC) | 8 | 64 |
| GEMM tốt nhất đã đo | 2 762 730 cycle cho 32×32×256 | — | 40 277 cycle cho 32×32×256 (68,6×), 6,5 MAC/cycle |
| Tái sử dụng toán hạng | Phụ thuộc cache | Mỗi byte A/B đọc 1 lần mỗi nhóm MAC | Tổng riêng nằm trong PE suốt 64 bước K |
| Diện tích (wrapper FPGA, R1) | 0 | — | 10 680 LUT, 6 038 FF, 7 DSP48E2, 3 RAMB36E2 |

Quyết định: chọn C. Trên mô phỏng CVA6, pha NPU nhanh hơn CPU từ 0,9× (1×10×100) tới 68,6× (32×32×256); job nhỏ bị chi phối bởi khoảng 12 000 cycle overhead mỗi job. Ở `p4/rtl`, chỉ một burst AXI ≤16 beat được phát mỗi lúc nên mảng đạt tối đa 10,2% của 64 MAC/cycle. Trên ZedBoard, `OPT_DMA_PIPE` nâng mức này lên 16,8 MAC/cycle ở 256³ (mục I.3).

### J.2. ADR-002: Thu hẹp số học kiểm tra biên CSR

Phương án A tính T, Q, S và span với chiều 32 bit đầy đủ và tích 64 bit. Phương án B kiểm tra chiều thô 32 bit trước, sau đó tính số tile và span với độ rộng vừa đủ cho giới hạn hợp lệ (8 bit M-tile, 6 bit N-tile, 7 bit chunk, 20 bit tổng action), giữ số học địa chỉ 64 bit với carry 65 bit để bắt tràn.

| Chỉ số (Vivado 2025.1, `xcvu9p`, wrapper OOC, 10 ns) | A | B (R1) |
| --- | --- | --- |
| Setup WNS / TNS | −0,207 ns / −40,448 ns | +0,885 ns / 0,000 ns |
| Endpoint setup lỗi | 334 | 0 |
| Hold WHS | +0,043 ns | +0,027 ns |
| LUT / FF | 11 216 / 6 055 | 10 680 / 6 038 |
| DSP48E2 / RAMB36E2 | 23 / 3 | 7 / 3 |

Tương đương B với A: mô phỏng lockstep 264 881 job, 561 trường hợp biên, 40 000 job ngẫu nhiên, duyệt hết 262 144 tổ hợp tile/chunk, 1 000 000 chu kỳ bus ngẫu nhiên và chứng minh SAT theo thành phần [S15]. Quyết định: chọn B. Nhánh ZedBoard tách tiếp phần kiểm tra này thành pipeline `VAL1`/`VAL2` (mục I.1).

### J.3. ADR-003: Isolation fail-closed và hoàn tất theo commit (còn mở)

Yêu cầu: không báo DONE trước khi lần ghi C cuối đã tới bộ nhớ, và không ghi vào buffer sau khi phần mềm đã thu hồi nó do lỗi hoặc timeout. Phương án A dựa vào B response phía master và timeout phần mềm. Phương án B giữ B response cho tới khi commit fence của bộ nhớ rảnh, và chỉ trả buffer sau ACK isolation do phần cứng xác nhận cùng bắt tay RECOVER/RELEASE (mục 6.9).

Phương án B đã hiện thực trong RTL và được kiểm với mô hình DDR có hàng đợi; assertion platform kiểm không có commit nào trong cửa sổ DMA sau ACK và mọi commit mang đúng epoch [S06, S12, S13]. DDR thật không cung cấp tín hiệu retirement, nên trên board đường ACK isolation vật lý được nối cố định. Quyết định: còn mở; mặc định là phương án B với commit fence mô phỏng.

### J.4. Danh sách mục mở

| Mã | Nội dung | Trạng thái hiện tại |
| --- | --- | --- |
| ADR-003 | Tín hiệu commit/retirement của DDR thật và recovery trên board | Mở. Trên ZedBoard, `ddr_fence_ack_i` lấy từ trạng thái idle của biên AXI (`bnd_idle_w`), `ddr_idle_i` nối 1 và `ddr_commit_i` nối 0 (`zedboard_npu_subsys.sv`). ACK isolation vì vậy chỉ xác nhận HP0 không còn giao dịch treo; selftest G5 13/13 chứng minh trình tự cô lập/phục hồi, chưa chứng minh mọi lệnh ghi cũ đã hoàn tất trong DDR |
| K1 | Mở rộng overlap: prefetch chunk đầu của tile kế tiếp trong lúc COLLECT/WRITE_C | Ping-pong chỉ trong một tile (R2) |
| K2 | Tích hợp khối bias/requant/ReLU sau collector | Xuất INT32 thô, CPU hậu xử lý |
| K3 | Hiệu năng: burst dài/pipeline, 1 W beat mỗi chu kỳ, tái sử dụng toán hạng, bộ đếm chu kỳ | Đã làm trên ZedBoard: `OPT_A_BROADCAST`, `OPT_DMA_PIPE`, `OPT_TRIM_K`, bộ đếm `+0x2000`; `p4/rtl` giữ nguyên |
| P1 | ASIC sign-off: slow setup −5,910 ns, fast hold −0,038 ns, LVS, DFT, RC đa corner, SRAM macro thật | Mở; Nangate45 học thuật ở corner typical |
| P2 | Chạy trên board FPGA thật | ZedBoard: đã xong 20/11 (mục I.4). VCU118: record không còn trong workspace, chưa xác minh |
| P3 | Accuracy trên đủ 10 000 ảnh MNIST | Đã xong 20/11: MLP 97,45%, CNN 97,59% |
| P3-04 | Record `p3/04_trained_workloads/reports/verification.json` | Đã xong 22/11: chạy lại trên WSL, PASS (99/100, 97/100, ba backend bit-exact) |
| IP-1 | Gói Vivado `npu_zynq:1.1` còn RTL v1; validate có thể báo thành công khi timing/DRC trượt | Đã xong 22/11: đóng gói lại RTL v2, dựng từ IP Catalog đạt +0,533/+0,035 ns, 12 744 LUT, DRC 0; validate thoát lỗi khi không PASS |
| Q1 | CDC/RDC/reset qualification, chạy dài hạn, đo công suất | Mở |
| DRV-1 | Timeout của driver ZedBoard ở chế độ IRQ (yêu cầu V0: error code và timeout) | Đã xong 22/11: Global Timer (PPI 27) đánh thức WFI tại hạn 2 s, driver trả `-110`; selftest G9 có ca mất ngắt; kiểm bằng biên dịch và regression mô phỏng |

### J.5. Sơ đồ timing giao tiếp

Hai sơ đồ dạng sóng (nguồn WaveDrom trong `doc/figures/`) minh họa giao tiếp ở mức tín hiệu. Chúng không nhúng vào bản Word để giữ đúng bốn hình kiến trúc của HAS:

- [Thực thi và hoàn tất một job, Q = 1](../../doc/figures/npu_wave_job.svg): ghi cấu hình, START và xung snapshot, năm stage với `ACTION_INDEX`, B response cuối chờ commit, ngắt DONE và W1C đưa pha về IDLE.
- [Isolation fail-closed và recovery](../../doc/figures/npu_wave_isolation.svg): FAULT_HOLD và yêu cầu isolation tự động, xả các frame đang mở, ACK sau hai mẫu hợp lệ, RECOVER với reset engine và `recovery_ack_o`, rồi RELEASE.

Sơ đồ khối chi tiết dạng draw.io: [npu_top](../../doc/figures/npu_top.svg), [datapath](../../doc/figures/npu_datapath.svg), [isolation](../../doc/figures/npu_isolation.svg).
