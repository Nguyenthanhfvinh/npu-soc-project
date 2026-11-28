# Thiết kế và kiểm chứng NPU INT8 trong SoC RISC-V Cheshire/CVA6 và Zynq-7020

> Kết quả ZedBoard hiện hành (20/11/2026): 185/185 selftest và đủ 10.000 ảnh MNIST. Xem [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) và [trạng thái nghiệm thu](../../PROJECT_STATUS_REPORT.md). Các mục CVA6/VCU118 mô tả phạm vi lịch sử.

<!-- CURRENT_20261118 -->
Cập nhật R2 & ZedBoard: [kết quả hiện tại](../../PROJECT_STATUS_REPORT.md), [ZedBoard 100 MHz](../../fpga/zedboard/README.md).
Trên VCU118: toàn SoC Cheshire R2 đạt setup +0,066 ns, hold +0,011 ns (chưa bitstream).
Trên **ZedBoard Zynq-7020 (`xc7z020clg484-1`)**: tối ưu vi kiến trúc nâng tần số từ 33,3 MHz lên **100,0 MHz** cho cả wrapper OOC (+0,561 ns WNS) và **toàn SoC PS+PL (build v2 ngày 20/11: +0,533 ns WNS, 12 744 LUT = 23,95%, 3 DSP48E1, 3 RAMB36E1)**, xuất `.bit`, `.xsa`, `.elf`, vượt qua kiểm thử P4/SVA/MNIST và đã chạy trên board thật: selftest 185/185, MNIST 10 000 ảnh bit-exact (MLP 97,45%, CNN 97,59%). Bản v1 ngày 18/11 (+0,269 ns, 12 448 LUT) được giữ làm baseline so sánh.
ASIC synthesis 128 800 cell, 250 251,470 µm²; sau P&R 312 118 µm²; OpenRCX TT setup +5,412118462 ns,
hold +0,001536882 ns; DRC 0, EQY/PDR 648/648 partition PASS.
Slow setup −5,909521040 ns và fast hold −0,038408888 ns còn OPEN.
Các đoạn so sánh tối ưu CSR tháng 10 giữ số R1 và mốc lịch sử.

> Bản thuyết minh để biên tập thành báo cáo đồ án. Mốc trạng thái:
> **22/11/2026** (kết quả board 20/11). Ký hiệu nguồn `[N]`, `[R]`, `[E]` tra trong
> [NGUON_VA_TRUY_VET.md](NGUON_VA_TRUY_VET.md). Các phép tính và bảng số
> ở [PHU_LUC_SO_LIEU.md](PHU_LUC_SO_LIEU.md).

## Tóm tắt

Đồ án xây dựng NPU V0 chuyên thực hiện phép nhân ma trận số nguyên có dấu
`INT8 × INT8 → INT32` trong môi trường SoC RISC-V Cheshire/CVA6 và hệ thống
nhúng Zynq-7020 (ZedBoard). CPU ghi cấu hình qua thanh ghi ánh xạ bộ nhớ,
còn NPU tự đọc dữ liệu bằng AXI DMA, chia ma trận thành các ô đầu ra 8×8 và
các đoạn K tối đa 64 phần tử, xử lý bằng mảng 64 phần tử xử lý (PE), rồi ghi
kết quả INT32 về bộ nhớ. Bias, requantization, ReLU, pooling và argmax chạy
trên CPU. Cùng datapath GEMM phục vụ fully connected và convolution sau khi
CPU thực hiện im2col.

Kiểm chứng gồm golden model độc lập, mô hình Python/SystemC, mô phỏng RTL,
HAL C11, firmware RV64 trên RTL CVA6/Cheshire và firmware bare-metal ARM Cortex-A9
cho phân hệ ZedBoard. Mỗi mode RTL generic có 70 lần thực thi; suite HAL/RTL
chạy 200 mạng đã huấn luyện với 400 job GEMM. Trên VCU118, wrapper NPU R2 OOC
đạt setup WNS `+1,209 ns` ở chu kỳ `10 ns` và toàn SoC R2 đạt timing + CPU gate
đúng checkpoint ngày 16/11 (chưa tạo bitstream). Trên **ZedBoard (`xc7z020clg484-1`)**,
nhánh tối ưu vi kiến trúc (`fpga/zedboard`) khắc phục triệt để giới hạn 33,3 MHz
của bản chưa pipeline để đạt **100,0 MHz** trên toàn SoC PS+PL (build v2 ngày 20/11: setup WNS `+0,533 ns`,
hold `+0,035 ns`, 23,95% LUT, 3 DSP48E1, 3 RAMB36E1), tạo hoàn chỉnh `.bit`, `.xsa`
và `.elf` và đã chạy trên ZedBoard thật ngày 20/11. Accuracy 99/100 MLP và 97/100 CNN chỉ áp dụng cho
tập 100 ảnh MNIST được chọn trước cho mỗi mạng; trên đủ 10 000 ảnh test, board đạt MLP 97,45%, CNN 97,59%. [E1], [E3], [E4], [E6], [E9], [E16].

**Từ khóa:** NPU; GEMM; systolic array; INT8; AXI DMA; RISC-V; CVA6;
RTL; FPGA; lượng tử hóa.

## Chương 1. Bài toán, mục tiêu và phạm vi

### 1.1. Bài toán

Các lớp fully connected và convolution chứa nhiều phép nhân cộng. GEMM
cho phép dùng một lõi tính chung: fully connected dùng phép nhân ma trận
trực tiếp; convolution được CPU ánh xạ sang GEMM qua im2col. Với
`A ∈ INT8^(M×K)` và `B ∈ INT8^(K×N)`, NPU tính:

```text
C[m,n] = Σ A[m,k] × B[k,n], k = 0..K−1
C ∈ INT32^(M×N)
```

Đầu ra là **raw signed INT32**. Core không cộng bias, không requantize,
không ReLU hoặc pooling. V0 dùng zero-point bằng 0; không tuyên bố tương
thích tự động với mọi graph LiteRT/ONNX. Với `K ≤ 4096`, biên trên trị
tuyệt đối của tổng là `4096 × 128 × 128 = 67 108 864`, còn nằm trong
INT32. [N1], [N4].

### 1.2. Mục tiêu và tiêu chí

Các tiêu chí chức năng gồm: GEMM bit-exact so với golden độc lập; đúng ở
đuôi M/N/K; chỉ nhận request hợp lệ; truyền dữ liệu qua DMA; báo
DONE/ERROR qua CSR/IRQ; và chạy MLP/CNN với CPU đảm nhiệm các toán tử
ngoài GEMM. Mục tiêu vật lý riêng wrapper NPU là chu kỳ 10 ns trên part
VCU118 được chọn. Nghiệm thu vật lý **toàn SoC** là gate riêng. [N1], [N6].

Phần đóng góp của đồ án là hợp đồng V0, kiến trúc PE/array, layout packed,
scratchpad, DMA, CSR/controller, xử lý lỗi/reset, RTL và các test/runner.
Cheshire, CVA6, PLIC, primitive Xilinx và dữ liệu MNIST là thành phần
ngoài có nguồn pin và cần ghi công. V0 không gồm FP16/FP32, softmax,
training trên NPU, graph compiler tổng quát hoặc driver Linux. [N1],
[N3], [N12].

## Chương 2. Kiến trúc và nguyên lý hoạt động của NPU

### 2.1. Ranh giới CPU, NPU và bộ nhớ

Xem [Hình 1: kiến trúc hệ thống](HINH_01_SOC.mmd).

CPU CVA6 chuẩn bị tensor và ghi 25 thanh ghi CSR của NPU qua MMIO. NPU
nhận địa chỉ A/B/C cùng M/N/K, chốt snapshot khi START hợp lệ rồi tự
thực hiện các stage. AXI master 64 bit của NPU là đường dữ liệu tới bộ
nhớ. DONE/ERROR đi qua PLIC source 58 đến CPU; CPU không điều khiển từng
MAC hoặc truy cập trực tiếp A/B SRAM qua CSR. Profile Cheshire được chọn
đặt CSR tại `0x03010000`, supervisor tại `0x03011000` và vùng DMA
uncached `[0x80400000,0x80800000)` dài 4 MiB. Đây là địa chỉ platform;
core generic nhận tham số base/range. [N3], [N7], [R1].

| Thành phần | Vai trò trong một job |
| --- | --- |
| HAL/firmware | Cấp phát và giữ buffer, pack tensor, ghi CSR, fence, chờ IRQ, unpack C và xử lý layer sau |
| CSR | Validate request, snapshot, giữ STATUS/ERROR/IRQ W1C và action count |
| Controller | Sinh tile/chunk/stage, nhận completion, giữ owner khi stall/fault |
| DMA | Đọc A/B, ghi C qua AXI, xử lý burst/page/response |
| A/B SRAM | R2 mỗi SRAM hai bank 512 B; DMA/compute dùng bank khác nhau, đọc đồng bộ một enabled edge |
| 8×8 PE array | Nhân signed INT8 và cộng dồn INT32 tại vị trí output |
| Collector/C SRAM | Đóng gói 64 accumulator thành 32 word 64 bit trước DMA write |
| Isolation boundary | Giữ frame đã expose, chặn response muộn, chỉ ACK theo điều kiện đủ |

### 2.2. Chia tile, K chunk và trình tự stage

Đầu ra chia thành các tile tối đa 8×8; K chia thành chunk tối đa 64.
Đặt `T = ceil(M/8)×ceil(N/8)` và `Q = ceil(K/64)`. Mỗi tile chạy
`READ_A → READ_B → COMPUTE` cho từng chunk, rồi `COLLECT → WRITE_C`.
Tổng controller action là `S = T×(3Q+2)`. Action không phải số burst
hoặc số MAC. RTL đòi đồng thời `1≤M≤1024`, `1≤N≤256`, `1≤K≤4096`
và `S≤65536`; một shape đạt từng cực đại riêng vẫn có thể vượt action
cap. [N4], [R2].

Controller R2 có `IDLE`, `OFFER`, `OWNED`, `DRAIN`, `HOLD`. `DRAIN` chờ compute
nền khi DMA lỗi/abort; owner giữ tới khi compute đã retire. `OFFER` chỉ thành
`OWNED` khi stage và engine cùng ready; payload giữ ổn định khi stall.
`OWNED` đợi completion đúng engine. Action index chỉ tăng sau completion
thành công, đã quiesced và không abort. Đây là FSM **khác** với phase
`IDLE/BUSY/DONE/ERROR/QUIESCE/HOLD` mà CPU đọc qua CSR. [R2], [R3].

### 2.3. PE, skew và output-stationary

Xem [Hình 2: datapath NPU](HINH_02_NPU.mmd).

Mỗi PE(i,j) giữ accumulator cho một phần tử C của tile. A đi ngang,
B đi dọc qua các hop đã đăng ký. Lane A hàng i bị trễ i enabled edge;
lane B cột j bị trễ j edge. Hai token cùng chỉ số K nhờ đó gặp nhau
tại PE(i,j) ở thời điểm tương đối `k+i+j`. PE chỉ MAC khi cả hai valid;
tích signed 8×8 cho 16 bit được sign-extend trước khi cộng vào 32 bit.
Accumulator đứng tại PE, nên đây là dataflow **output-stationary**.
[N5], [R4].

Sau COMPUTE acceptance, RTL dùng một cạnh PRIME cho SRAM đồng bộ,
`valid_k` lượt token và 14 cạnh drain cho mesh 8×8. Nếu CE thấp,
counters, SRAM response, skew, PE forwarding/valid và accumulator cùng
giữ trạng thái. Accumulator xóa khi COMPUTE chunk đầu được nhận; chunk
sau giữ partial sum. Collector chỉ chạy sau chunk K cuối. Budget này
chưa gồm DMA, dispatch, IRQ hoặc CPU. [N5], [R4].

### 2.4. Scratchpad và packing DDR

A SRAM và B SRAM mỗi khối R2 chứa hai bank × 64 word × 64 bit = 1 024 B.
Mỗi stage DMA vẫn nạp 512 B; C SRAM chứa
32 word × 64 bit = 256 B. Có 64 accumulator INT32 riêng, tổng 256 B.
Payload SRAM R2 là 2 304 B, không cộng trùng với accumulator. Platform FPGA
ánh xạ ba SRAM production sang ba RAMB36E2. Reset xóa validity/owner,
không xóa toàn bộ bit primitive. [N5], [R1], [E6].

Mỗi word A chứa tám hàng ở cùng K-local; mỗi word B chứa tám cột.
Layout DDR khác row-major logic. Với tile `t`, chunk `q`, word local
`u` và lane `i/j`:

```text
addr_A(t,q,u,i) = A_BASE + (t×Q+q)×512 + 8u + i
addr_B(t,q,u,j) = B_BASE + (t×Q+q)×512 + 8u + j
addr_C(t,i,j)   = C_BASE + t×256 + 4×(8i+j)
```

CPU tạo zero padding; mask valid của RTL vẫn chặn lane ngoài M/N/K.
DMA đọc **đủ 512 B** cho A và B dù K tail chỉ có một giá trị, compute
chỉ dùng valid K. Collector ghi **đủ 256 B** C tile; CPU unpack M×N
phần tử logic. Packed A lặp cho từng N tile, packed B lặp cho từng M
tile, nên traffic có thể lớn hơn dữ liệu logic. [N5], [P1].

Ví dụ `M=17, N=19, K=65`: `T=9`, `Q=2`, `S=72`; A/B mỗi buffer
`9×2×512=9 216 B`, C `9×256=2 304 B`. Chunk K thứ hai chỉ có một
phần tử hợp lệ nhưng vẫn nạp 512 B cho mỗi operand. [P1].

### 2.5. CSR, DMA và IRQ

CPU ghi A/B/C bằng cặp low/high, M/N/K, IRQ mask rồi START. CSR kiểm
shape/action cap; căn 8 B; tràn địa chỉ uint64 bằng carry 65 bit;
overlap A/B/C; chiều rộng địa chỉ và RAM allowlist. START hợp lệ chốt
snapshot. Ghi config khi BUSY bị từ chối; START khi BUSY chỉ ghi sticky
rejection, không tạo job thứ hai. IRQ_STATUS là W1C; event cùng cạnh
giữ pending. [N4], [R3].

DMA dùng AXI INCR, beat 8 B, tối đa 16 beat/burst, không qua 4 KiB.
Số beat là `min(bytes_left/8,16,(4096−page_offset)/8)`. AW/W có
handshake độc lập, hỗ trợ W-before-AW; stall phải giữ VALID/payload.
Read kiểm RID/RRESP/RLAST; write chỉ hoàn tất sau BRESP hợp lệ. Lỗi read
có thể đã ghi prefix SRAM nhưng controller không phát COMPUTE với stage
lỗi. Lỗi write có thể để lại C một phần; phần mềm không xem đó là
inference thành công. [R5], [N5].

Xem [Hình 3: trình tự job](HINH_03_JOB.mmd). WRITE_C cuối thành công
mới đặt DONE. `irq_o` là OR của các bit IRQ_STATUS đang enable. Trong
mô phỏng firmware, MEIP đưa CPU vào ISR; firmware claim PLIC source 58,
đọc STATUS/ERROR, W1C bit đã thấy, complete source và `mret`. FENCE
đảm bảo thứ tự MMIO; vùng DMA cần uncached vì fence không làm sạch
cached alias tùy ý. [N7], [E5].

### 2.6. Reset, isolation và phạm vi bằng chứng an toàn

Soft reset không xóa một AXI source còn sở hữu burst. Controller ngừng
nhận việc mới, drain việc đã expose hoặc vào HOLD khi chưa chứng minh
quiescence. Supervisor yêu cầu isolation, chặn admission và đợi boundary
cùng endpoint xác nhận sạch trước hardware ACK. Trong mô hình DDR queue,
target reset và generation retirement loại giao dịch cũ; timeout chỉ
kích hoạt xử lý lỗi, **không tự tạo ACK an toàn**. [R6], [E5].

Xem [Hình 4: lỗi và recovery](HINH_04_RECOVERY.mmd). Suite platform
có commit fence ở ingress DDR và proof SAT giới hạn 40 clock với payload
abstraction. Đây là bằng chứng safety có cận, chưa chứng minh MIG vật lý
hoặc liveness khi target stall vĩnh viễn. Fixed AXI ID 0 cũng không tự
phân biệt response giả chèn sau trusted generation guard. [E4], [E5].

## Chương 3. Phần mềm và ứng dụng suy luận

### 3.1. HAL và firmware

HAL C11 kiểm request trước MMIO, giữ buffer tới khi job hoàn tất hoặc
recovery an toàn. Firmware RV64 trong mô phỏng CVA6 khởi tạo dữ liệu,
submit job, chờ PLIC/WFI, xử lý IRQ, unpack C rồi chạy CPU operators.
Boot suite dùng direct entry `0x80000000`, bypass boot ROM và LLC tùy
chọn; đây là cấu hình mô phỏng đã kiểm, không phải flow boot sản phẩm
trên FPGA. [N7], [E5].

### 3.2. MLP

Graph đã huấn luyện là `784 → 100 → 10`. GEMM thứ nhất có shape
`1×100×784`, trả raw INT32; CPU cộng bias, requantize theo quy tắc
half-away-from-zero, clamp về INT8 và ReLU. Kết quả thực được pack làm
đầu vào GEMM thứ hai `1×10×100`; CPU cộng bias thành logits INT32 rồi
argmax. NPU không tự chạy ReLU hay tính xác suất. [N8], [N9].

### 3.3. CNN

Ảnh NHWC `28×28×1` được CPU chuyển thành ma trận `676×9` bằng im2col.
Weights convolution đổi thành B[K,N], tạo GEMM `676×8×9`. CPU bias,
requantize, ReLU và max-pool 2×2 để thu `13×13×8`; flatten NHWC thành
1 352 INT8 rồi chạy GEMM `1×10×1352`. CPU cộng bias và argmax. Mỗi
tensor trung gian có checkpoint để phát hiện lỗi layout im2col, thứ tự
kênh hoặc weights dù nhãn cuối tình cờ đúng. [N8], [N9].

Mô hình train với 60 000 ảnh MNIST train, MLP 8 epoch, CNN 6 epoch;
calibration dùng 512 ảnh train. Tập đánh giá cố định có 100 ảnh test
cho mỗi mạng, 10 ảnh mỗi lớp. Accuracy MLP 99/100 và CNN 97/100 chỉ
thuộc tập này; không đại diện cho toàn bộ 10 000 ảnh test. [N9], [E3].

## Chương 4. Phương pháp và kết quả kiểm chứng

### 4.1. Từ oracle độc lập tới RTL

Golden Python độc lập cho GEMM/packing tạo 20 vector bao phủ signed
extremes, K tail, M/N tail, dirty padding, địa chỉ hơn 4 GiB và rìa
uint64. Mô hình Python P1/P2 kiểm toán học, CSR/FSM, trace và AXI beat.
SystemC/TLM P3 là mô hình transaction loosely timed; nó kiểm chức năng
nhưng không thay thế handshake theo cạnh. RTL P4 chạy Verilator với
assertion và responder bus/memory riêng; expected C lấy từ golden,
không nạp sẵn vào DUT. [N10], [E1], [E2].

| Tầng | Nội dung nổi bật | Số đã ghi cho mỗi mode | Phạm vi |
| --- | --- | ---: | --- |
| P4 generic RTL | GEMM/CSR, stall, AW/W, RLAST, reset, fault | 70 actual RTL executions; 20 vector và 21 CSR request | NPU RTL với bus responder; normal và `-O` PASS [E1] |
| HAL-driven wrapper | HAL C11, SRAM, PLIC 58, reject/recovery, trained workloads | 20 vector; 7 reject; 2 recovery; 200 mạng/400 GEMM/2 300 tensor | Host HAL điều khiển RTL; normal và `-O` PASS [E4] |
| CVA6/Cheshire RTL | Firmware RV64, FENCE/WFI/MEIP/MRET, DDR queue/reset | 223 boot, gồm 200 mạng; 400 GEMM/2 300 tensor | CPU/SoC RTL simulation; normal và `-O` PASS [E5] |

Các tầng tái sử dụng corpus, không cộng số hàng thành số mẫu độc lập.
`--check` chỉ kiểm nguồn/artifact còn khớp hash, không chạy simulation
mới. Assertion trong suite có phạm vi hữu hạn; một số upstream macro
Cheshire bị tắt vì hạn chế parser Verilator, không được ghi là đã kiểm.
[E1], [E5].

### 4.2. CSR validation và bằng chứng tương đương

Để rút đường tổ hợp dài, phép tính nội bộ ceil(M/8), ceil(N/8),
ceil(K/64), tile/action được thu hẹp theo bound thật. Raw dimension vẫn
kiểm đủ 32 bit; địa chỉ giữ 64 bit và tổng cuối dùng 65 bit để bắt
overflow. Hành vi cũ/mới được so bằng directed, exhaustive và random:
baseline 264 881 job/4 443 455 clock; follow-up 561 ca biên cộng
40 000 random job; 223 execution firmware được so observable/cycle.
Attempt SAT toàn khối timeout không được tính là PASS; proof thành phần
có phạm vi riêng. [E7].

### 4.3. Kết quả ứng dụng

Golden, Python-live, SystemC, HAL/RTL và firmware so từng tensor/logit.
Trong suite HAL/RTL, mỗi mode có 200 network, 400 GEMM và 2 300 tensor
comparison. Accuracy MLP 99/100, CNN 97/100 là đặc tính model và
quantization trên mẫu chọn. Bit-exact tensor parity là phép kiểm tính
đúng implementation; hai chỉ tiêu này phải ghi riêng. [N9], [E3], [E4].

## Chương 5. Timing, tài nguyên và hiệu quả

### 5.1. Kết quả Vivado cho riêng wrapper NPU

Vivado 2025.1 route wrapper NPU trên `xcvu9p-flga2104-2L-e` với chu kỳ
`10 ns` (100 MHz), boundary input/output delay 1 ns. Sau tối ưu CSR,
setup WNS đổi từ `−0,207` thành `+0,885 ns`, failing endpoint từ 334
còn 0, TNS về 0. Hold WHS `+0,027 ns`, DRC 0. Utilization routed:
10 680 LUT, 6 038 FF, 7 DSP48E2 và 3 RAMB36E2. Đây là **số Vivado
out-of-context**; không trộn với Yosys estimate của flow khác. Đường
setup chậm nhất sau sửa đi từ CSR config tới CE thanh ghi địa chỉ A,
34 mức logic và data delay 9,009 ns. [E6], [E7].

### 5.2. Traffic và khai thác PE

Trần toán học của 64 PE tại 100 MHz là `6,4×10^9 MAC/s` nếu tất cả PE
MAC mỗi clock. Đây là **upper bound suy ra**, không phải throughput đo.
Một job chuyển `T×(1024Q+256)` byte packed DDR; A/B bị lặp theo tile,
R2 overlap compute với DMA load chunk kế; COLLECT/STORE chưa overlap qua tile. Bottleneck có thể ở traffic, bus latency,
CPU packing hoặc vị trí PE rảnh ở tile nhỏ. MLP batch 1 FC1 dùng một
hàng trong mỗi tile: `100/(13×64)=12,0%` vị trí output. CNN Conv
`676×8×9` dùng `676/(85×8)=99,4%` vị trí output, nhưng K=9 vẫn
chuyển 512 B mỗi operand/tile và chịu fill/drain. Bảng tính từng layer
ở [phụ lục](PHU_LUC_SO_LIEU.md). [P1], [P2].

### 5.3. Chu kỳ mô phỏng và điều chưa đo

Record firmware ghi median 507 372 cycle/MLP và 2 768 537 cycle/CNN.
Nếu **quy đổi giả định 100 MHz**, chúng bằng khoảng 5,074 ms và
27,685 ms. Đây là thời gian mô phỏng gồm firmware, CPU operators,
giao tiếp, NPU và mô hình DDR; không phải latency PE hoặc đo trên bo.
Benchmark có fence tại ranh giới phase đã chạy 15/11: MLP base/fast e2e
1,62×/3,20×; CNN 1,00×/3,40× trên image 0. Pha HAL submit → ISR nhanh tối đa
68,59× so CPU vô hướng, hiệu suất PE tối đa 10,2 % trên khoảng đo này.
Chưa đo điện năng hoặc băng thông DDR trên bo. [E5], [E8], [E13].

### 5.4. Trạng thái toàn SoC FPGA (VCU118 và ZedBoard Zynq-7020)

- **Trên VCU118 (`xcvu9p-flga2104-2L-e`, Cheshire/CVA6):** Wrapper R2 đạt WNS `+1,209 ns`,
  hold `+0,028 ns` ở 100 MHz. Toàn SoC R2 `closure_queue_locality_r2_verified_20261116`
  đạt setup `+0,066 ns`, hold `+0,011 ns`, DRC/blackbox 0; CPU gate 223 boot/mode
  đã gắn đúng checkpoint. Chưa có bitstream hoặc board boot trên VCU118; các candidate
  thất bại tháng 10 là lịch sử, không đại diện kết quả hiện tại. [E9], [E10], [E14].
- **Trên ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL):** Khi tổng hợp bản chưa pipeline,
  chip Artix-7 `-1` chỉ đạt 33,3 MHz (`−12,075 ns` WNS ở 100 MHz). Sau khi tối ưu vi kiến trúc
  ở nhánh `fpga/zedboard` (pipeline 3 chặng ở `npu_csr`, khử toàn bộ 7 DSP nhân địa chỉ ở
  `npu_controller` kèm cờ `OPT_A_BROADCAST`, thêm tầng pipeline BRAM + tích 16-bit ở `npu_pe`,
  nhân bản thanh ghi điều khiển theo từng hàng PE, chuyển `wbuf` sang LUTRAM và đăng ký cầu nối
  AXI4-Lite + thanh ghi đếm chu kỳ phần cứng `+0x2000`), wrapper OOC đạt **100,0 MHz** với WNS
  `+0,561 ns` và toàn SoC Zynq-7020 PS+PL đạt **100,0 MHz**. Bản v1 (18/11) có setup WNS `+0,269 ns`, 12 448 LUT;
  bản v2 hiện hành (20/11, thêm `OPT_DMA_PIPE` và `OPT_TRIM_K`) có setup WNS **`+0,533 ns`**,
  hold **`+0,035 ns`**, DRC 0, sử dụng **12 744 LUT (23,95%)**, **10 650 FF (10,01%)**,
  **3 RAMB36E1 (2,14%)** và **3 DSP48E1 (1,36%)**. Luồng triển khai đã sinh đầy đủ bitstream
  (`zedboard_soc_wrapper.bit`), gói phần cứng (`zedboard_soc_wrapper.xsa`) và firmware ARM Cortex-A9
  (`zedboard_npu_mnist.elf`), đồng thời vượt qua toàn bộ kiểm thử P4/SVA, subsystem TB và parity
  100 ảnh MNIST. Ngày 20/11 bản v2 đã chạy trên ZedBoard thật: selftest 185/185 PASS, MNIST 10 000 ảnh
  bit-exact với CPU, MLP 97,45% (nhanh hơn CPU 3,89×), CNN 97,59% (1,38×). [E16].

## Chương 6. Thảo luận và kết luận

### 6.1. Điều đã đạt

NPU V0 có RTL GEMM signed INT8→INT32 cùng CSR, controller, DMA và
scratchpad thật; nhiều tầng kiểm chứng đối chiếu golden từng tensor;
firmware RV64 trên mô phỏng CVA6/Cheshire điều khiển NPU qua MMIO/IRQ;
toàn SoC Cheshire/VCU118 đạt timing 100 MHz sau route; và nhánh ZedBoard
Zynq-7020 PS+PL đã hoàn tất tối ưu vi kiến trúc đạt 100,0 MHz (v2: `+0,533 ns` WNS)
cùng trọn bộ `.bit`/`.xsa`/`.elf`, đã chạy trên board thật với selftest 185/185 và MNIST
10 000 ảnh bit-exact. Các kết luận đều gắn chặt với record và phạm vi thực thi; chưa đo
công suất và chưa chạy liên tục thời gian dài. [E1], [E4], [E5], [E6], [E14], [E16].

### 6.2. Hạn chế V0

R2 dùng một job tại một thời điểm; hai bank A/B cho phép overlap COMPUTE
với LOAD chunk kế tiếp, nhưng COLLECT/STORE chưa overlap qua tile. Fixed 512 B operand chunk khiến K tail
ngắn tốn băng thông; batch 1 dùng ít hàng PE. Trên bản baseline `p4/rtl`, packed A/B lặp qua
output tile; trên nhánh `fpga/zedboard`, cờ `OPT_A_BROADCAST` đã cho phép tái sử dụng ma trận A
giữa các cột N-tile không cần nhân bản dữ liệu. CPU vẫn làm im2col và hậu xử lý, nên thời gian ứng dụng
không bằng thời gian PE. Fixed AXI ID 0 và recovery vật lý còn phụ
thuộc hợp đồng DDR endpoint. Trên ZedBoard, `ddr_fence_ack_i` lấy từ trạng thái idle của biên AXI, `ddr_idle_i`
nối 1 và `ddr_commit_i` nối 0, nên ACK isolation chỉ xác nhận HP0 không còn giao dịch treo; selftest G5 13/13
chứng minh trình tự cô lập/phục hồi, chưa chứng minh mọi lệnh ghi cũ đã hoàn tất trong DDR. Driver ZedBoard
được thêm timeout 2 s ở chế độ IRQ ngày 22/11 (Global Timer đánh thức WFI, trả `-110`); bản này đã biên dịch
và qua regression mô phỏng. Đây là giới hạn thiết kế được ghi trong
source, không phải lỗi số học được phát hiện. [N5], [R5], [E4], [E16].

### 6.3. Điều kiện để kết luận hoàn tất trên phần cứng FPGA thực tế

Trên **ZedBoard**, thiết kế PS+PL 100 MHz đã chạy trên board thật qua JTAG + UART ngày 20/11:
selftest 185/185 PASS (43 truy cập sai bị SLVERR, isolation/recovery đúng), MNIST 10 000 ảnh bit-exact,
số chu kỳ đọc từ các thanh ghi `+0x2000`. Phần còn lại là đo công suất và chạy liên tục thời gian dài.
Trên **VCU118**, full SoC R2 đã đạt setup/hold/DRC và corpus chức năng đúng candidate, nhưng cần
hoàn thiện review CDC/reset/constraint, chứng minh commit/retirement của MIG/DDR4 thật trước hardware
isolation ACK, tạo bitstream và ghi log boot/inference. Accuracy trên tập test đầy đủ 10 000 ảnh MNIST
đã được đo trên ZedBoard: MLP 97,45%, CNN 97,59%. [E9], [E16].

### Kết luận có thể dùng sau khi hiệu đính theo mẫu trường

Đồ án đã hiện thực và kiểm chứng NPU GEMM INT8→INT32 có mảng 8×8 PE,
scratchpad hai bank ping-pong, AXI DMA, CSR/IRQ và phần mềm điều khiển trên cả hai nền tảng
Cheshire/CVA6 (RISC-V) và ZedBoard Zynq-7020 (ARM Cortex-A9 PS + PL).
Các kiểm thử RTL và firmware xác nhận kết quả tính toán bit-exact cùng các tình
huống giao tiếp/lỗi trong phạm vi mô phỏng; hai mạng MLP/CNN chạy qua
NPU và CPU hậu xử lý khớp hoàn toàn tensor golden trên tập đánh giá đã chọn.
Toàn SoC R2 trên VCU118 và toàn SoC PS+PL trên ZedBoard đều đạt chu kỳ 10 ns (100 MHz) sau route,
trong đó bản ZedBoard đã tăng tốc xung nhịp 3,0× (từ 33,3 MHz lên 100,0 MHz) và đã chạy trên
board thật: MNIST 10 000 ảnh bit-exact (MLP 97,45%, CNN 97,59%; nhanh hơn CPU 3,89× và 1,38×), selftest 185/185.
