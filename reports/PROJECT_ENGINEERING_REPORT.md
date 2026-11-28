# Báo cáo kỹ thuật NPU SoC V0 — tài liệu nền cho đồ án

<!-- CURRENT_20261118 -->
**Hiện hành 22/11/2026:** [kết quả và record R2 + ZedBoard](../PROJECT_STATUS_REPORT.md).
- **Sửa lỗi sau đánh giá (22/11):** gói IP `npu_zynq:1.1` đóng gói lại với RTL v2 và validate đạt +0,533/+0,035 ns, DRC 0; `validate_ip.tcl` không còn thoát mã 0 khi timing/DRC trượt. Driver ZedBoard có timeout 2 s ở chế độ IRQ (Global Timer đánh thức WFI), đã qua regression mô phỏng. P2-05, P3-01…P3-04 và regression ZedBoard chạy lại trên WSL đều PASS. Isolation trên ZedBoard chỉ xác nhận biên HP0 idle, chưa tới DDR (ADR-003).
- **VCU118 (`xcvu9p`, 100 MHz):** R2 toàn SoC FPGA WNS +0,066 ns, hold +0,011 ns, DRC/blackbox 0; CPU gate đúng candidate PASS. Wrapper OOC +1,209/+0,028 ns setup/hold (chưa tạo bitstream VCU118).
- **ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL, 100 MHz):** Từ kết quả khả thi ban đầu trên RTL chưa pipeline (`-12,075 ns` @ 100 MHz, chỉ đạt 33,3 MHz), nhánh tối ưu [`fpga/zedboard`](../fpga/zedboard/README.md) (pipeline CSR 3 chặng bảo toàn Isolation, khử 7 DSP nhân địa chỉ ở controller, nhân bản thanh ghi theo hàng PE, pipeline BRAM/MAC, LUTRAM gasket, cầu nối AXI4-Lite đăng ký và bộ đếm chu kỳ `+0x2000`) đã đạt **100,0 MHz** trên cả OOC wrapper (WNS `+0,561 ns`, hold `+0,086 ns`) và **toàn SoC PS + PL** (build v2 20/11: WNS **`+0,533 ns`**, hold **`+0,035 ns`**, DRC 0; 12 744 LUT = 23,95 %, 10 650 FF = 10,01 %, 3 RAMB36E1, 3 DSP48E1; bản v1 18/11: +0,269 ns, 12 448 LUT), xuất hoàn chỉnh `.bit`, `.xsa` và firmware ARM Cortex-A9 `.elf`, và đã chạy trên board thật ngày 20/11: selftest 185/185, MNIST 10 000 ảnh bit-exact (MLP 97,45 %, CNN 97,59 %).
- **ASIC Nangate45 R2:** 128 800 cell; extracted TT +5,412118462/+0,001536882 ns; DRC 0; EQY/PDR 648/648 partition PASS; slow setup −5,909521040 ns, fast hold −0,038408888 ns OPEN.
Các diễn biến và số R1/tháng 10 bên dưới giữ vai trò lịch sử thiết kế.

**Bổ sung 30/10/2026:** [hồ sơ xử lý sau rà soát](project_completion_20261030/STATUS.md)
ghi các lần chạy mới, sửa freshness/audit, route sửa antenna và các gate FPGA
đang tiếp tục. Baseline ASIC học thuật đã chạy lại DRC full-chip với 0 marker
và extracted typical-corner STA đạt. Phần lịch sử thiết kế dưới đây giữ mốc
kỹ thuật ban đầu; không dùng nó thay thế record hiện hành của ASIC/FPGA.

Phạm vi tổng hợp: kết quả đến **21/10/2026**, từ P0 đến RTL/firmware simulation
và implementation wrapper P4. Trạng thái và timestamp audit hiện hành xem
[PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) và
[PROJECT_STATUS_AUDIT.json](../PROJECT_STATUS_AUDIT.json).

Tài liệu này ghi quá trình thực hiện, quyết định, vấn đề và dẫn chứng để viết
báo cáo đồ án. Các giai đoạn dưới đây là thứ tự phát triển theo dependency;
không phải bảng chấm công hoặc lịch bắt đầu/kết thúc suy đoán.

## 1. Mục tiêu, phạm vi và kết quả chính

Mục tiêu là xây NPU GEMM INT8 được CVA6 trong Cheshire điều khiển qua MMIO,
tự DMA dữ liệu và kết hợp CPU post-processing để chạy MLP/CNN. Phạm vi số học
của core là signed INT8 × INT8 → raw signed INT32; bias/ReLU/requant không nằm
trong core. Cách tách này giữ một hợp đồng GEMM dùng chung qua golden, VP và RTL.

Sản phẩm đã xây gồm đặc tả V0/HAS/MAS, mô hình tham chiếu và tích hợp Python,
golden độc lập, vector, quantized C11 operators, trained artifacts, SystemC/TLM
LT VP, RTL NPU, wrapper/isolation, HAL, firmware RV64 và các runner kiểm chứng.
IP Cheshire/CVA6/PLIC và UNISIM được dùng từ nguồn pin; không coi các IP này là
khối tự thiết kế của đồ án. Revision và nguồn pin ở mục 8.

Đã chứng minh bằng mô phỏng RTL rằng firmware trên CVA6/Cheshire có thể lập job,
chờ ngắt, đọc C, xử lý CPU và chạy hai mạng trained khớp golden. Wrapper NPU
đã route đạt 100 MHz trong flow OOC. Full-SoC FPGA/board acceptance vẫn mở.

## 2. Kiến trúc và luồng dữ liệu

Phần này là bản diễn giải kiến trúc để đưa vào báo cáo. Công thức packing,
edge timing và ví dụ đầy đủ ở [Kiến trúc và nguyên lý flow](architecture/ARCHITECTURE_AND_FLOW.md),
kèm bốn sơ đồ Mermaid có file nguồn riêng trong `reports/architecture/diagrams/`.

### 2.1. Ranh giới CPU, interconnect và NPU

Sơ đồ dưới mô tả ranh giới trong cấu hình mô phỏng SoC đã kiểm chứng:

```mermaid
flowchart LR
    CPU["CVA6: firmware RV64 + HAL"] -->|"MMIO"| FAB["Cheshire interconnect"]
    FAB --> CSR["CSR ABI 1.0 + controller"]
    CSR --> COMP["A/B SRAM → feeder/skew → array 8×8 → collector/C SRAM"]
    CSR --> DMA["AXI DMA"]
    COMP <--> DMA
    DMA <--> ISO["Isolation gasket + supervisor"]
    ISO <--> FAB
    FAB <--> DDR["Queued DDR target + retirement/reset guard"]
    CSR -->|"IRQ"| PLIC["PLIC source 58"]
    PLIC -->|"MEIP"| CPU
    CPU -->|"REQUEST / RECOVER / RELEASE"| ISO
```

Một output tile chạy READ_A → READ_B → COMPUTE cho từng K chunk; sau chunk cuối
chạy COLLECT → WRITE_C. R2 overlap COMPUTE q với READ_A/READ_B q+1 vào bank kia;
chỉ đổi bank đọc sau compute done. Accumulator chỉ clear đầu output tile và giữ qua các
chunk. Stage phải được handshake mới tạo công việc; payload và owner giữ khi
stall. DONE phải đợi lần ghi C cuối hoàn tất thành công.

| Khối | Trách nhiệm | Nguồn chính |
| --- | --- | --- |
| CSR/controller | Validation, snapshot, START/BUSY, W1C/IRQ, sequencer/reset | [CSR](../p4/rtl/npu_csr.sv), [controller](../p4/rtl/npu_controller.sv) |
| Compute | MAC INT8→INT32, skew, enabled-edge timing, accumulator | [Compute](../p4/rtl/npu_compute.sv), [array](../p4/rtl/npu_array.sv), [PE](../p4/rtl/npu_pe.sv) |
| Buffer/collector | R2 A/B mỗi SRAM 2 bank × 512 B, C 256 B; byte masks, 32 packed writes | [Scratchpad](../p4/rtl/npu_scratchpad.sv), [SRAM macro](../p4/rtl/npu_sram_macro.sv), [collector](../p4/rtl/npu_collector.sv) |
| DMA/boundary | Beat-level AXI, burst/page, AW/W độc lập, response/ownership | [DMA](../p4/rtl/npu_axi_dma.sv), [gasket](../p4/rtl/npu_axi_isolation.sv) |
| Recovery | Qualified isolation ACK, commit fence, target reset/generation | [Platform wrapper](../p4/rtl/npu_platform_wrapper.sv), [queued target](../p4/soc_boot/npu_ddr_queued_target.sv), [reset supervisor](../p4/soc_boot/npu_target_reset_supervisor.sv) |
| Firmware | MMIO/fence, packing, ISR/PLIC, C11 operators và tensor comparison | [HAL](../platform/cheshire_v0/npu_hal.c), [main](../platform/cheshire_v0/firmware/main.c), [crt0](../platform/cheshire_v0/firmware/crt0.S) |

CPU không điều khiển từng phép MAC. CPU chuẩn bị packed DDR images và submit
một job qua CSR. NPU controller tự đi qua các tile/chunk/stage; chỉ terminal
DONE/ERROR mới báo cho software. MMIO là control plane; AXI DMA là data plane;
PLIC là interrupt plane. CPU không truy cập trực tiếp A/B/C SRAM nội bộ qua CSR.

### 2.2. Từ logical matrix đến packed tile/chunk

Với C=A×B, output chia thành tile 8×8. K chia thành chunk tối đa 64. Tile order
là M-tile ngoài, N-tile trong; chunk tăng dần. Một A word 64 bit chứa tám hàng
tại cùng k, một B word chứa tám cột tại cùng k. Địa chỉ controller sinh:

```text
T = ceil(M/8)*ceil(N/8); Q = ceil(K/64)
A_stage = A_BASE + (tile*Q + chunk)*512
B_stage = B_BASE + (tile*Q + chunk)*512
C_stage = C_BASE + tile*256
```

DMA nạp đủ 512 B A/B dù chunk cuối ngắn; compute chỉ đọc valid K. Tail M/N
mask lane ngoài kích thước. Collector ghi đủ 256 B packed C, còn CPU unpack
chỉ lấy M×N INT32. Layout này lặp A qua N tiles và lặp B qua M tiles;
V0 chưa có operand reuse/double buffering giữa các output tile.

Ví dụ 17×19×65 có T=9, Q=2. Mỗi tile chạy tám stage, tổng 72:
`RA0 → RB0 → COMP0 → RA1 → RB1 → COMP1 → COLLECT → WRITE_C`.
A/B mỗi allocation 9 216 B; C 2 304 B. Stage/action khác số burst và số MAC.

### 2.3. Bên trong systolic array

A đi sang phải, B đi xuống qua các PE registered. A row i được skew i enabled
edge, B column j được skew j edge, để token cùng k gặp nhau tại PE(i,j) vào
thời điểm tương đối `k+i+j`. PE giữ accumulator tại chỗ, cộng signed INT8
product đã sign-extend vào INT32: đây là output-stationary.

A/B SRAM độc lập, mỗi buffer cấp tám INT8/edge; không phải một read port dùng
chung. Sau acceptance COMPUTE có một synchronous-read PRIME edge, K hợp lệ và
14 edge full-mesh drain. Tail M/N không rút ngắn drain. CE hold phải giữ đồng
thời RAM response, feeder/skew, forwarding/valid, counter và accumulator.

RTL clear accumulator tại COMPUTE đầu tiên của tile. Cờ clear ở READ_A đầu
tile là descriptor/ownership contract; không phải một lệnh MAC-clear riêng.
Chunk sau flush forwarding-valid nhưng giữ partial sums. Khi chunk cuối xong,
collector ghi 32 word C, rồi DMA mới đọc C để WRITE_C. Lịch giữa các stage là
serialized; pipeline đồng thời chỉ nằm bên trong compute và các handshake.

### 2.4. Command/completion và trình tự job

1. HAL kiểm buffer/range và ghi địa chỉ, M/N/K khi IDLE; fence rồi START.
2. CSR validation/snapshot thành công tạo START pulse; controller phát READ_A.
3. Với mỗi chunk, nhận LOAD_A/LOAD_B completion thành công rồi mới COMPUTE.
   SRAM có thể đã nhận prefix theo beat; prefix của LOAD lỗi không được dùng.
4. COMPUTE done của chunk cuối cho phép COLLECT. COLLECT done chỉ chứng minh
   C SRAM xong, chưa phải DDR C đã được ghi.
5. WRITE_C phải hoàn tất các burst và final B hợp lệ; tile cuối mới tạo job_done.
6. CSR giữ sticky pending, PLIC source 58 tạo MEIP. ISR claim → đọc error/status,
   fence/W1C ở NPU → complete PLIC → mret. CPU unpack và post-process để chạy layer sau.

Controller dùng OFFER/OWNED để phân biệt stage đang mời nhận và stage đã có
engine sở hữu. Payload giữ khi stall; index chỉ tăng khi completion đúng,
thành công/quiesced và không abort. START khi BUSY không tạo job mới.

### 2.5. DMA, reset và an toàn dữ liệu

DMA dùng beat 8 B; burst=min(bytes còn lại/8, 16, số beat còn tới biên 4 KiB).
AW/W độc lập; giữ WDATA/WLAST khi stalled. Gasket buffer đủ write burst trước
khi expose ra fabric và giữ normal B cho tới endpoint commit-idle. DDR target
mô phỏng phát B sau array retirement. Bảo đảm này phải được nối thật trên board.

RRESP/BRESP lỗi frame đúng cho phép drain phần đã giao rồi báo ERROR. Protocol
fault như RLAST sai làm mất căn cứ quiescence, giữ FAULT_HOLD và owner. Soft
reset không rút VALID hoặc xóa owner tùy ý; timeout không tự giải phóng buffer.
Recovery phải theo REQUEST → qualified ACK → RECOVER → RECOVER_ACK → RELEASE,
có retirement/reset/generation guard ở endpoint. Beat đã commit không rollback;
inference lỗi bị invalid. Chi tiết sequence và từng lớp completion ở tài liệu flow.

## 3. Các quyết định thiết kế cần trình bày

| Quyết định | Cách chọn trong V0 và ý nghĩa |
| --- | --- |
| Array 8×8, output-stationary | Giữ 64 accumulator INT32; cộng dồn qua K chunk; xử lý tail M/N bằng packing/mask |
| K_TILE = 64, valid-K | A/B mỗi buffer 512 B; chunk cuối chỉ tính K hợp lệ, không tự tính đủ 64 slot |
| Core raw INT32 | CPU chịu bias, requant, activation và pool; ABI/core không đổi khi thêm mạng mẫu |
| Action cap | `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`; S≤65 536 ngoài các giới hạn M/N/K |
| SRAM synchronous | Một enabled-edge read latency; CE thấp giữ response/state; A/B/C dùng 3 RAMB36E2 trong flow Xilinx |
| AXI DMA | Data 64 bit, căn 8 B, INCR, tối đa 16 beat, không qua 4 KiB; một outstanding burst; AW/W độc lập |
| MMIO | ABI 1.0/25 CSR; full-word writes, pre-edge STATUS, set-dominant W1C, snapshot khi nhận START |
| DMA uncached | Carve-out `[0x80400000,0x80800000)`; không cached alias; fence không thay clean/invalidate |
| Reset/recovery | Soft reset giữ offer/owner; malformed response giữ FAULT_HOLD; timeout không tạo isolation ACK |

Ví dụ action boundary: 128×256×2 688 đạt đúng 65 536; tăng K lên 2 689 làm
Q tăng, sinh 67 072 action và bị loại. Tổ hợp cực đại 1 024×256×4 096 sinh
794 624 action. Vì vậy không suy từ “đúng giới hạn M/N/K” thành “job hợp lệ”.

Phần integer quantization tuân theo [approved contract](../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md):
zero-point = 0; per-tensor; network weights `[-127,127]`; activation INT8 đầy đủ;
bias INT32 trước requant; half-away-from-zero; clamp INT8 rồi ReLU/pool.
Final logits giữ INT32, argmax hòa chọn index nhỏ nhất. `(M0,S)` trong artifact
là nguồn bit-exact, không tái tính từ float khi inference. Giới hạn weights
của mạng không thu hẹp tập signed INT8 mà core/P3-01 hỗ trợ.

## 4. Quá trình phát triển và đầu ra từng bước

| Bước | Công việc và đầu ra | Điều kiện chuyển bước |
| --- | --- | --- |
| P0 | Chốt scope V0, limits, numeric/CPU split và requirement IDs | Có baseline để các model dùng chung |
| P1 | HAS, systolic reference, packing/planner, CSR/IRQ và budget | Numerical/packing/control crosscheck có bằng chứng |
| P2 | Chốt ABI, enabled-edge compute, beat DMA, FSM/reset; live integration | Engine thật trong model đi xuyên CSR → DMA → compute → C/IRQ |
| P3-01 | Golden GEMM độc lập và vector/CSR fixtures | Không lấy DUT làm oracle cho chính nó |
| P3-02 | Quantization, synthetic networks, independent C11 CPU path | So mọi tensor trung gian, không chỉ final argmax |
| P3-03 | SystemC/TLM LT VP, Release và Debug+UBSan | Cùng ABI/vector và parity với golden |
| P3-04 | Huấn luyện MNIST, calibration và held-out evaluation | Artifacts pin; trained tensor/logit parity giữa backend |
| P4 RTL | CSR/compute/DMA/controller, SVA, SRAM macro, wrapper/HAL | Actual RTL replay và synthesis checks |
| SoC simulation | Apply overlays; boot RV64 trên CVA6/Cheshire; IRQ, fault/reset/DDR queues | CPU instruction/ISR và trained networks thực sự chạy |
| Implementation | Route wrapper XCVU9P, xử lý critical path CSR | Timing 100 MHz PASS, không đổi ABI hoặc cycle |

Các mốc này không thay bảng timestamp thực thi. Bảng timestamp nguyên bản ở
mục 4 của status và record từng suite; suite refresh có thể lồng nhau.

## 5. Vấn đề đã gặp, nguyên nhân và cách xử lý

| Vấn đề | Nguyên nhân / ảnh hưởng | Xử lý và dẫn chứng |
| --- | --- | --- |
| Baseline P0 cũ lệch V0 | K≤2 048 và fused output không khớp raw INT32/K≤4 096 | [P0 active reference](../p0/reference/README.md) đồng bộ; structured P0/P1 regression |
| Manifest/log không đầy đủ | Không đủ fingerprint hoặc metadata để biết kết quả còn khớp source | 9/9 active manifests; log có optimization, UTC, skip, SHA-256; [cleanup audit](technical_cleanup_20261018/p0_p1_regression.json) |
| Deadlock AW/W | Chờ AW handshake mới phát WVALID không đáp ứng slave chờ WVALID | Điều khiển AW/W độc lập, test AW trước W/W trước AW/đồng thời; [P2-03 fixes](../p2/03_axi_dma/REVIEW_FIXES_R1.md) |
| Trace checker nhận giao dịch chưa xong | Thiếu BRESP/RLAST có thể bị hiểu là pass | Kiểm complete mặc định, address geometry và early response; [P2-03 fixes](../p2/03_axi_dma/REVIEW_FIXES_R1.md) |
| Completion stale/reset ownership | Callback cũ có thể đụng handshake/job mới; reset sớm làm mất owner | FSM token/epoch, giữ offer/owner qua reset; [live INT report](../p2/04_controller_fsm_reset/LIVE_INTEGRATION_REPORT.md) là bằng chứng milestone, protocol hiện hành ở platform |
| Windows WinError 4551 | Application Control chặn C executable/DLL tạm, khiến chuỗi host tests BLOCKED | Chạy native Linux trong WSL; [record hiện hành](../p3/02_quantized_mlp_cnn/reports/verification.json) |
| Synthetic-only evaluation | Tensors giả chỉ kiểm chức năng, không cho accuracy mạng trained | MNIST training/artifacts và 100 held-out/model; [training record](../p3/04_trained_workloads/artifacts/training.json) |
| PLIC source 58 không tồn tại ở cấu hình gốc | PLIC gốc có 58 nguồn, chỉ index 0..57 | Overlay lên 64 nguồn/hai context; claim/complete source 58 đã chạy trong RTL/CPU |
| RLAST sai/target treo | Không thể suy drain sạch chỉ bằng số beat hoặc timeout | FAULT_HOLD, qualified reset/retirement guard, replay suppression; [CPU suite](../p4/soc_boot/README.md) |
| Vivado thiếu xcvu9p | Không tạo được project đúng target khi chưa cài device support | Đã bổ sung UltraScale+ và route đúng part; kết quả thiếu device là lịch sử |
| CSR setup fail | Số học shape/action/span 64 bit tạo critical path validation đến snapshot enable | Thu hẹp theo bound, giữ address/carry; xem mục 6 và [timing report](csr_width_20261021/TIMING_REPORT.md) |
| SAT đơn khối timeout | Bài toán multiplier/address validation tổng hợp quá nặng trong limit 120 s | Chia proof quotient/address/invalid và exhaustive arithmetic; không tính attempt timeout là PASS |

Sửa lỗi đọc không commit prefix sai vào compute. Lỗi ghi có thể để lại partial C;
không rollback các beat đã commit, nhưng toàn inference bị invalid và không phát DONE.
Đây là semantics cần mô tả rõ khi viết phần xử lý lỗi.

## 6. Tối ưu CSR và bằng chứng không đổi hành vi

Chỉ thu hẹp số học nội bộ: ceil(M/8) 8 bit, ceil(N/8) 6 bit, tiles 13 bit,
K chunks 7 bit, action product 20 bit. Product phải chứa cả 794 624 ứng viên
trước khi kiểm cap, không được cắt còn 17 bit chỉ vì job nhận tối đa 65 536.
A/B length 28 bit chứa tối đa 2^27 B; C length 21 bit chứa tối đa 2^20 B.
Dimension vẫn kiểm đủ 32 bit để loại high-bit alias. Địa chỉ giữ uint64;
cộng 65 bit lấy carry overflow, dùng chung inclusive ends cho các kiểm tiếp theo.

Port/parameter, MMIO decode, START/snapshot `always_ff` giữ nguyên; state update
chỉ thay biểu thức action count đã đối chiếu tương đương. Không thêm pipeline.

| Mức bằng chứng | Phạm vi mỗi mode |
| --- | --- |
| Baseline directed | 2 225 ca biên dimension/cap/address/priority |
| Exhaustive arithmetic | 262 144 tổ hợp tile/chunk trên chính RTL cũ/mới |
| Baseline random jobs | 512 job |
| Baseline arbitrary cycles | 1 000 000 chu kỳ bus ngẫu nhiên |
| Tổng baseline | 264 881 job, 4 443 455 clock; JSON `directed_jobs` chứa cả exhaustive/random job |
| Follow-up | 561 ca biên + 40 000 random jobs, bốn seed; 527 293 clock |
| Direct function check | SVA `gold.validation_error == narrow.validation_error` trên mỗi cạnh; public outputs so trước/sau cạnh |
| CPU parity | 223 execution/mode giữ nguyên mọi observable/cycle; firmware.bin và ELF ALLOC/entry không đổi |

Mỗi seed follow-up phải có đủ kết quả 0, 1, 2, 3, 4, 9; kiểm cả job nhận lẫn
job bị từ chối. Formal thành phần kiểm quotient cho raw dimensions, address/error
priority và invalid dimensions; không tuyên bố unbounded sequential proof toàn SoC.
ELF toàn file có thể khác `.strtab` không load; không gọi đó là thay firmware chạy.
Nguồn, seed, invocation và SHA-256: [validation report](csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md).

## 7. Phương pháp thực nghiệm và cách đọc kết quả

Golden numerical/packing độc lập là oracle. CPU C11 operators cài riêng để tránh
so một hàm với chính nó. Các backend phải dùng output layer trước làm input layer
sau và so từng tensor/logit, không chỉ nhãn cuối. Trained artifacts không được
huấn luyện lại trong inference runner.

Trained MNIST: 60 000 ảnh train, MLP 8 epochs, CNN 6 epochs, NumPy Adam;
calibration dùng 512 ảnh train. Evaluation cố định 100 ảnh test/model, 10/class,
không dùng để train/calibrate/chọn scale. MLP đúng 99/100, CNN 97/100. Mỗi
backend chạy 200 networks/400 GEMM/2 300 intermediate tensors mỗi mode.
Đây là accuracy subset; bit-exact parity và accuracy là hai tiêu chí khác nhau.

| Tầng thực nghiệm | Bằng chứng tiêu biểu | Không được suy thành |
| --- | --- | --- |
| Python/C11 | Contracts, numerical/packing/control, unit/cross-stage tests | Timing hay IRQ phần cứng |
| SystemC/TLM LT | ABI/network parity; Release và Debug+UBSan | AXI cycle-accurate hoặc pin-level DDR |
| RTL generic | 70 executions/mode, 12 SVA groups, 4 cover hit | Proof mọi schedule hoặc board validation |
| HAL-driven RTL | Wrapper/PLIC/SRAM, 20 vector/7 reject/2 recovery/200 networks | CPU instructions đã thực thi trong suite này |
| CVA6/Cheshire RTL | 223 boot/mode; fence/WFI/MRET/PLIC ISR và trained inference thực sự chạy | Production ROM/BSP hoặc FPGA boot |
| Vivado wrapper OOC | Routed setup/hold/utilization dưới constraint đã nêu | Timing/resources của toàn Cheshire hoặc DDR board |

Sau tối ưu CSR, Vivado routed WNS −0.207 → +0.885 ns; TNS −40.448 → 0.000 ns;
334 → 0 setup failing endpoints; hold WHS +0.027 ns. LUT 11 216 → 10 680;
FF 6 055 → 6 038; DSP 23 → 7; RAMB36E2 giữ 3. Cùng clock 10.000 ns/100 MHz,
boundary budget 1 ns và external-reset false path. Không nới constraint để bỏ
critical path. Raw reports và checkpoint ở [Vivado result](csr_width_20261021/TIMING_REPORT.md).

Yosys estimate hiện là 12 698 LUT, 6 462 FF, 74 DSP48E2, 3 RAMB36E2;
đó là flow khác, không trộn với routed Vivado utilization. Cảnh báo methodology
về wide multiplier, asynchronous drivers, IO min/max và HD.CLK_SRC còn được ghi
trong timing report để review khi xây full-SoC top.

Cycle firmware gồm boot/CPU/ISR, pack/unpack, NPU, bus/DDR model và cả việc so
tensor với golden. Bus MB/s lấy beat count × 8 B chia thời gian giả định 100 MHz.
Không dùng số này làm DDR silicon bandwidth, latency inference production hoặc
speedup. Muốn kết luận speedup cần baseline CPU cùng bài toán/phạm vi đo.

## 8. Môi trường, source pin và cách tái lập

| Thành phần | Cấu hình / nguồn truy vết |
| --- | --- |
| Verification host | Native WSL2/Linux; Python 3.14.4; GCC/G++ C11/C++ host path |
| RTL tools | Verilator 5.032, Yosys 0.52; version trong [P4 record](../p4/reports/verification.json) |
| VP | CMake/SystemC/TLM; Release và Debug+UBSan trong [P3-03 record](../p3/03_systemc_tlm_vp/reports/verification.json) |
| RV64 firmware | `riscv64-unknown-elf-gcc`, `rv64imac_zicsr_zifencei`, ABI `lp64`; [build script](../tools/soc_milestone/build_boot.py) |
| FPGA flow | Vivado 2025.1 trên Windows, gọi qua WSL interop; target `xcvu9p-flga2104-2L-e` |
| Cheshire | `292d2c091ffed3e194b0f437b5b3460813905e26` |
| CVA6 | `4c02b24fe7c04690f626776a92274da24f80d1da` |
| AXI | `78831b6feba265d5ee2683bbf42b4150f8a35c43` |

Pin và upstream source attribution ở [platform profile](../platform/cheshire_v0/profile.json).
Dataset/training provenance, hash và attribution ở [P3-04](../p3/04_trained_workloads/README.md)
và [training.json](../p3/04_trained_workloads/artifacts/training.json).
Đồ án cần ghi nguồn IP/dataset/tool riêng với phần thiết kế và kiểm chứng tự làm.

Để kiểm số liệu trước khi viết, chạy trong WSL từ root:

```bash
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

Để chạy lại sau thay đổi RTL: refresh input dependencies trước, rồi platform
contract → `p4/run_verification.py --run` →
`p4/platform_integration/run_verification.py --run` →
`p4/soc_boot/run_verification.py --run`. Equivalence/formal và Vivado chạy riêng;
sau đó publisher kiểm freshness và liên kết audit. Đừng chạy lại toàn corpus chỉ
để đổi cách trình bày tài liệu. `--check` không phải lượt regression mới.

Mọi kết quả dùng trong bảng phải kèm record/log, mode, timestamp UTC, scope và
hash. Thư mục `soc_boot_20261018` có các execution ngày 21/10; tên mốc thư mục
không phải thời gian chạy. Chỉ duy trì report hiện hành; log thực thi và đầu vào
kiểm thử tương đương được giữ để tái lập kết quả.

## 9. Giới hạn và công việc tiếp theo

Bộ [FPGA VCU118 toàn SoC](../fpga/vcu118/README.md) đã được bổ sung riêng để
không thay đổi nguồn của suite CPU mô phỏng. Nó tái sử dụng DDR4 MIG và wrapper
AXI/CDC của Cheshire đã pin, đổi SoC clock sang 100 MHz và giữ CPU/NPU trong
reset tới khi clock lock và calibration được đồng bộ. Xem
[record hiện hành](../fpga/vcu118/reports/verification.json) và
[báo cáo build](../fpga/vcu118/reports/EXECUTION_SUMMARY.md) để phân biệt kết quả
synthesis, routed timing và phần còn mở.

Lượt tối ưu ngày 24/10 giữ nguyên RTL/ABI/latency: route ban đầu WNS -0.406 ns,
postroute -0.358 ns; thử placement `ExtraTimingOpt` cho kết quả xấu hơn
(-1.197 ns), còn `AggressiveFanoutOpt` từ checkpoint tốt cải thiện đến -0.333 ns.
Ở lượt này còn 1 906 endpoint setup lỗi, chưa xuất bitstream đạt acceptance.
Path giới hạn phân bố ở AXI atomics, CPU cache/issue/FPU và NPU CSR; không thể
dùng kết quả timing wrapper OOC để công bố toàn SoC đạt 100 MHz.

Đã ràng buộc và đo đủ 10 bus con trỏ Gray SoC/MIG ở giới hạn skew 3 ns;
report 14 constraint gồm thêm bốn bus debug-hub đều đạt, slack nhỏ nhất
+2.913 ns. Các gate coverage/reset/CDC còn mở được ghi riêng trong báo cáo build.
Proof FDCPE → FDCE/FDPE dưới điều kiện một ngõ async inactive đã PASS bằng
simulation và quy nạp. Ngày 26/10 đã áp dụng ECO trên checkpoint riêng: 63 FDCE
và một FDPE thay 64 macro reset-vector CVA6, giữ INIT/polarity và kiểm trực tiếp
kết nối. Lượt [route bảo toàn](../fpga/vcu118/reports/closure_reset_preserve_execution.json)
đã route đủ 246 547 net, DRC zero; `no_clock` giảm 2→0 và endpoint nội bộ chưa
constrain giảm 63→0. Setup vẫn -0.333 ns, hold +0.001 ns; đây chưa phải gate
timing hoặc reset/CDC vật lý PASS.

Lượt [Explore tiếp tục từ refine](../fpga/vcu118/reports/closure_explore_execution.json)
ngày 26/10 có WNS -0.322 ns, TNS -328.332 ns, 1 892 endpoint setup lỗi. Runner
tiếp tục mới nhận cả checkpoint `refine` và các candidate đã hoàn tất, giữ riêng
từng kết quả và kiểm hash trước/sau. Runner bitstream cũng chọn trong các
candidate đạt đầy đủ timing/routing/DRC và 14 constraint bus skew. Các lượt bị
dừng được ghi [lý do riêng](../fpga/vcu118/reports/closure_attempt_notes.json),
không thay thế bằng chứng implementation đã hoàn tất.

Sau reset, `closure_reset_replicate` có WNS -0.322 ns, TNS -328.520 ns,
1 893 endpoint setup lỗi, hold +0.001 ns; coverage clock nội bộ vẫn zero.
Biến thể AXI riêng bật `CUT_OUP_POP_INP_GNT=1` trên B-status queue để cắt
đường tổ hợp pop→grant. Kiểm thử queue đã PASS 50 035 chu kỳ; khi queue đầy,
backpressure có thể thêm một chu kỳ, nên không dùng bằng chứng CPU baseline
để xác nhận biến thể này. Lượt `closure_queue_full` đã hoàn tất synthesis/place/route
từ toàn RTL trong project riêng: WNS -0.394 ns, TNS -695.250 ns,
5 294 endpoint setup lỗi; hold +0.006 ns, DRC/blackbox zero, route đủ
243 397 net và cả 14 constraint bus skew đạt (slack nhỏ nhất +2.806 ns).
Đây là kết quả timing chưa đạt, không phải implementation PASS.
Ngày 27/10/2026, lượt `closure_queue_spread_ui_r2` được khởi chạy từ
checkpoint normalized đã niêm phong, dùng SSI/UI locality và giữ 10 ns.
Lượt r1 trước đó bị ngắt, không có acceptance hoặc routed checkpoint cuối;
bằng chứng trung gian được giữ nguyên. Xem
[bảng so sánh đang cập nhật](../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md).
Khi candidate đạt timing/hold/DRC, cần chạy đầy đủ corpus CPU thường/-O
và gắn hash overlay/checkpoint vào gate trước khi xuất bitstream. Các lượt ghép
netlist OOC không đạt đã được loại khỏi tập candidate được phép xuất.

Lượt synthesis đầu phát hiện PLIC 64 nguồn nhưng vector interrupt chỉ có 59 bit.
Cấu hình FPGA nối đủ `NumExtPlicIntrs`, buộc các nguồn ngoài chưa dùng về 0;
NPU vẫn ở source 58. Không đổi ABI hoặc số học NPU. Attachment mới kiểm MMIO,
GEMM packed, stall và IRQ/W1C bằng RTL thực ở cả thường/-O.

DDR4 MIG không lộ tín hiệu array-retirement/reset-generation như target model
của testbench CPU. Vì vậy completion thường chỉ dựa trên R/B thật; physical
isolation ACK vẫn khóa và target-reset extension trả lỗi. Không dùng trạng thái
AXI idle, timeout hay calibration để giả làm proof cho phép tái sử dụng buffer.
Đây là khác biệt giữa môi trường board và queued DDR model cần trình bày rõ
trong phần giới hạn đồ án.

| Gate còn mở | Sản phẩm / bằng chứng cần có để đóng |
| --- | --- |
| Full-Cheshire FPGA | Top BSP/clock/pin/DDR thật; build/route toàn SoC; timing và resource reports |
| Physical DDR recovery | Commit fence tại retirement thật, target/response-domain reset và epoch guard trong board DDR controller |
| Boot VCU118 | ROM/BSP, DDR initialization, bitstream và log boot/ISR/inference trên board |
| Verification rộng hơn | Xử lý các upstream assertion macro đang ASSERTS_OFF; mở rộng proof toàn fabric/liveness theo scope chốt |
| Hiệu năng thực | Đo cycles/latency/bandwidth trên board; tách chi phí harness; baseline CPU tương đương |
| Accuracy rộng hơn | Evaluation toàn test set nếu cần kết luận ngoài subset 100 ảnh/model |

ACK isolation phải dựa trên queue/gasket/reset trạng thái thật. Timeout không
chứng minh an toàn. Fixed ID = 0 không phân biệt response giả mang epoch hiện
hành chèn sau trusted guard. Proof hiện tại có abstraction/bounded scope; không
phải proof chống mọi Byzantine fabric hoặc proof vật lý DRAM.

### 9.1. Triển khai và tối ưu 100 MHz trên ZedBoard Zynq-7020 (18/11/2026)

Khi tổng hợp thẳng RTL R2 baseline (`p4/rtl`) lên chip Artix-7 speed grade `-1`
của ZedBoard (`xc7z020clg484-1`, [record khả thi](zedboard_feasibility/implementation.json)),
thiết kế chỉ đạt **33,3 MHz** (WNS `+3,401 ns`; trượt `−12,075 ns` ở 100 MHz và `−0,213 ns` ở 40 MHz).
Phân tích critical path xác định 5 nút thắt tổ hợp nối tiếp trên tiến trình 28 nm `-1`:
(1) chuỗi kiểm tra hợp lệ CSR `M/N/K` + nhân kích thước + cộng 65-bit + kiểm tra chồng lấp trong 1 chu kỳ (~22,6 ns);
(2) 7 bộ nhân DSP tính địa chỉ `stage_addr = base + index × bytes` trong `npu_controller`;
(3) fanout cao của tín hiệu clear/active/flush tới 64 PE × 32 bit kèm đường đọc đồng bộ `RAMB36E1` đi thẳng vào bộ nhân cộng `npu_pe`;
(4) buffer ghi 16 beat bằng mảng FF rời rạc trong `npu_axi_isolation` và decode tổ hợp `recover_req_o`;
(5) nhánh Regbus zero-wait đi xuyên từ cầu nối AXI4-Lite tới `npu_csr`.

Nhánh [`fpga/zedboard/`](../fpga/zedboard/README.md) giải quyết triệt để cả 5 nút thắt mà không đụng tới RTL đóng băng `p4/rtl/`:
- **CSR pipeline 3 chặng (`IDLE → VAL1 → VAL2 → BUSY/ERROR`):** tách kiểm tra biên/căn lề, tính tích kích thước không dùng phép nhân (`{tile_chunks - 1, 9'h1ff}`) và kiểm tra tràn/chồng lấp/vùng RAM theo trang 4 KiB thành các tầng thanh ghi độc lập.
- **Controller không bộ nhân (0 DSP):** thay toàn bộ phép nhân địa chỉ bằng thanh ghi tích lũy cộng dồn (`+512` B cho A/B chunk, `+256` B cho C tile) và hỗ trợ cờ `OPT_A_BROADCAST` tái sử dụng ma trận `A` qua các cột `N-tile`. Tiết kiệm toàn bộ 7 DSP của controller và giảm 75,8% LUT khối điều khiển.
- **Pipeline mảng Systolic & BRAM:** bổ sung thanh ghi đệm sau cổng đọc `RAMB36E1` (`a_pipe_q`/`b_pipe_q`), tách tích số 16-bit (`prod_q`) khỏi thanh ghi cộng dồn 32-bit trong từng `npu_pe` (kéo dài drain thêm 1 chu kỳ thành `valid_k + 16`), và nhân bản thanh ghi điều khiển riêng cho từng hàng trong 8 hàng PE để triệt tiêu routing fanout.
- **Tối ưu Gasket & Regbus Slice:** ánh xạ `wbuf` sang Distributed LUTRAM (`ram_style = "distributed"`), đăng ký kênh `W` ngõ ra và chèn 2-stage Regbus slice + cầu nối AXI4-Lite đăng ký (`zedboard_axil_bridge`).
- **Tích hợp toàn SoC Zynq-7020 PS + PL (`fpga/zedboard/vivado/` & `sw/`):** nối ARM Cortex-A9 PS7 `FCLK_CLK0 = 100.0 MHz`, `M_AXI_GP0` (`0x43C0_0000` ABI 1.0, `0x43C0_1000` Isolation, `0x43C0_2000` `ZED1` extension + bộ đếm chu kỳ phần cứng 100 MHz), `S_AXI_HP0` 64-bit DDR3 (vùng DMA Non-Cacheable `0x1000_0000` 16 MiB), ngắt `IRQ_F2P[0]` (GIC ID 61) và 8 đèn LED trạng thái (`LD0..LD7`).

| Cấu hình trên `xc7z020clg484-1` | Tần số | Setup WNS | Hold WHS | Slice LUT | FF | RAMB36E1 | DSP48E1 | Sản phẩm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline chưa pipeline (OOC) | 100,0 MHz | −12,075 ns | +0,100 ns | 10 996 | 6 056 | 3 | 9 | Không đạt timing |
| **NPU Wrapper tối ưu (OOC)** | **100,0 MHz** | **+0,561 ns** | **+0,086 ns** | **10 784** | **8 355** | **3** | **3** | [ooc_100mhz/implementation.json](../fpga/zedboard/reports/ooc_100mhz/implementation.json) |
| Toàn SoC Zynq PS + PL, v1 (18/11) | 100,0 MHz | +0,269 ns | +0,029 ns | 12 448 (23,40%) | 10 439 (9,81%) | 3 (2,14%) | 3 (1,36%) | baseline ([soc_100mhz_v1_baseline/implementation.json](../fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json)) |
| **Toàn SoC Zynq PS + PL, v2 (20/11, hiện hành)** | **100,0 MHz** | **+0,533 ns** | **+0,035 ns** | **12 744 (23,95%)** | **10 650 (10,01%)** | **3 (2,14%)** | **3 (1,36%)** | `.bit`, `.xsa`, `.elf`, đã chạy board ([soc_100mhz/implementation.json](../fpga/zedboard/reports/soc_100mhz/implementation.json)) |

Toàn bộ 9 nhóm regression P4/SVA, testbench phân hệ AXI-Lite/AXI4 + `OPT_A_BROADCAST` và ứng dụng C bare-metal 100 ảnh MNIST (`MLP 99/100`, `CNN 97/100`, 0 sai khác bit) đều đạt `PASS` ([verification.json](../fpga/zedboard/reports/verification.json)). Ngày 20/11 bản v2 đã chạy trên ZedBoard thật: selftest 185/185, MNIST 10 000 ảnh bit-exact; xem [đánh giá board](../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md).

## 10. Gợi ý bố cục báo cáo đồ án và hình/bảng cần lấy

| Chương đề xuất | Nội dung | Tài liệu/hình/bảng dùng làm căn cứ |
| --- | --- | --- |
| 1. Đặt vấn đề và mục tiêu | GEMM acceleration, scope CPU/NPU, giới hạn V0 | Baseline P0 và mục 1–3 tài liệu này |
| 2. Kiến trúc hệ thống | Cheshire/CVA6, ZedBoard Zynq-7020, array/dataflow, memory/DMA/CSR | [MAS](../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md), [fpga/zedboard](../fpga/zedboard/README.md), sơ đồ mục 2 |
| 3. Thiết kế và triển khai | RTL blocks, tối ưu pipeline 100 MHz, quantization/CPU path, HAL, reset/isolation | Mục 3–6, mục 9.1, source map, [SVA mapping](../p4/ASSERTION_MAPPING.md) |
| 4. Phương pháp kiểm chứng | Golden độc lập, test matrix, random/boundary, fault injection, formal scope | [Traceability](../p2/05_soc_integration_verification/REQUIREMENTS_TRACEABILITY.md), [verification plan](../p2/05_soc_integration_verification/VERIFICATION_PLAN.md), validation report |
| 5. Kết quả và đánh giá | Bit-exact/accuracy subset, timing/utilization VCU118 & ZedBoard, cycle với giới hạn đo | Status mục 1–5, raw JSON/log và timing report |
| 6. Kết luận và hướng phát triển | Kết quả thực sự đạt; board execution/ASIC sign-off gates chưa đóng | [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) và mục 9 tài liệu này |

Các hình nên có: kiến trúc tổng; lịch tile/K chunk và skew; stage/ownership;
AW/W độc lập; reset/isolation sequence; pipeline MLP/CNN; critical path trước/sau.
Các bảng nên có: contract V0; memory map; test/requirement traceability; danh sách
lỗi và cách sửa; parity/accuracy; utilization/timing và phạm vi đo cycle/bandwidth.

Khi kết luận, mô tả đúng: “NPU và firmware đã chạy end-to-end trên mô phỏng RTL
CVA6/Cheshire; toàn SoC Cheshire/VCU118 đạt timing 100 MHz sau route; nhánh ZedBoard
Zynq-7020 PS+PL đạt 100 MHz (+0,533 ns WNS) và đã chạy trên board thật: MNIST 10 000 ảnh bit-exact, MLP 97,45 %, CNN 97,59 %.”
Khi trích kết quả board, dẫn kèm log JTAG/UART tương ứng trong `fpga/zedboard/reports/board_run/`.
