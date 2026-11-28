# Kiến trúc và nguyên lý hoạt động NPU SoC V0

Tài liệu giải thích implementation hiện hành, đối chiếu RTL và firmware đến
**18/11/2026**. Dùng cho phần thiết kế và nguyên lý hoạt động của đồ án.
[Status tổng](../../PROJECT_STATUS_REPORT.md),
[triển khai ZedBoard 100 MHz](../../fpga/zedboard/README.md),
[báo cáo quá trình thực hiện](../PROJECT_ENGINEERING_REPORT.md) và
[audit trước R2](../../PROJECT_STATUS_AUDIT.json) là nơi tra kết quả kiểm chứng.

Các sơ đồ mô tả cấu hình RTL simulation đang có. Trên VCU118, wrapper OOC và
toàn SoC R2 đạt timing 100 MHz ngày 16/11 (WNS +0,066 ns, hold +0,011 ns), CPU gate
đúng checkpoint PASS (chưa xuất bitstream VCU118). Trên **ZedBoard Zynq-7020 (`xc7z020clg484-1`)**,
nhánh tối ưu vi kiến trúc `fpga/zedboard` đạt **100,0 MHz** cho cả wrapper OOC (+0,561 ns WNS)
và toàn SoC PS+PL (build v2 20/11: +0,533 ns WNS, +0,035 ns WHS, 23,95% LUT, 3 DSP48E1, 3 RAMB36E1), đã xuất
`.bit`, `.xsa` và firmware ARM Cortex-A9 `.elf`, và đã chạy trên board thật (selftest 185/185, MNIST 10 000 ảnh bit-exact).
Trong ví dụ, index bắt đầu từ 0; “edge” là cạnh lên clock, “enabled edge” là cạnh mà CE cho phép tiến.

| Cần hiểu | Mục nên đọc |
| --- | --- |
| CPU/NPU chia việc và sơ đồ SoC | 1–2 |
| Tile/chunk, packing và bộ nhớ nội bộ | 3–4 |
| Controller, CSR, DMA, systolic, collector và IRQ | 5–10 |
| Ví dụ tính toán và flow hai mạng | 11–12 |
| Stall/fault/reset và cách đọc timing | 13–14 |
| Source/spec để dẫn trong đồ án | 15 |

## 1. Bài toán và cách chia việc giữa CPU với NPU

Core giải bài toán `C[M,N] = A[M,K] × B[K,N]`:

```text
C[m,n] = sum(A[m,k] * B[k,n], k = 0..K-1)
```

A/B là signed INT8, mỗi tích là signed 16 bit, cộng dồn thành raw signed INT32.
Với K≤4 096, biên trị tuyệt đối tích lũy không vượt 67 108 864, nằm trong INT32.
Core không cộng bias, không requant, không ReLU và không pooling.

| CPU/CVA6 đảm nhiệm | NPU đảm nhiệm |
| --- | --- |
| Chuẩn bị input, im2col, chuyển layout/packing | Đọc các packed A/B bằng DMA |
| Ghi địa chỉ, M/N/K và START qua HAL | Chia output tile/K chunk, điều phối stage |
| Chờ và xử lý IRQ/error/recovery | Tính GEMM qua 64 PE và accumulator |
| Unpack C, bias, requant, ReLU, pool, argmax | Collect và DMA ghi packed raw INT32 C |
| Cấp phát/giữ buffer đúng lifetime, đảm bảo uncached/fence | Giữ ownership, backpressure và fault state theo hợp đồng |

Lợi ích của ranh giới này là cùng một lõi GEMM dùng được cho FC và convolution
đã chuyển sang GEMM. Thêm mạng/quantization ở CPU không làm đổi ABI 1.0 hay
phép toán trong core. Nó chưa hàm ý mọi workload đều có speedup.

## 2. Kiến trúc toàn SoC: control, data và interrupt

```mermaid
flowchart TB
    subgraph SOC["Cấu hình SoC dùng trong RTL simulation"]
        CPU["CVA6: firmware RV64 + HAL + CPU operators"]
        FAB["Cheshire AXI interconnect / MMIO bridge"]
        PLIC["PLIC: source 58 → hart 0 M-mode"]
        CLINT["CLINT: timer/software interrupt"]
        subgraph NPU["NPU platform wrapper"]
            CSR["CSR 0x03010000: ABI 1.0 / 25 registers"]
            CTRL["Controller: tile / chunk / stage / owner"]
            COMP["A/B SRAM → systolic compute → C SRAM"]
            DMA["AXI DMA: data 64 / ID 0"]
            GASKET["Isolation gasket: giữ / drain / chặn response cũ"]
            SUP["Supervisor MMIO 0x03011000"]
        end
        DDR["Queued DDR target + commit/reset/generation guard"]
    end
    CPU <-->|"CPU load/store và MMIO"| FAB
    FAB -->|"MMIO decode"| CSR
    FAB -->|"Supervisor MMIO"| SUP
    FAB <-->|"PLIC registers"| PLIC
    FAB <-->|"CLINT registers"| CLINT
    CSR -->|"Snapshot + START"| CTRL
    CTRL -->|"Command / completion"| COMP
    CTRL -->|"Command / completion"| DMA
    COMP <-->|"Operand load / packed C store"| DMA
    DMA <--> GASKET
    GASKET <-->|"DMA master, addr 48 / data 64"| FAB
    FAB <--> DDR
    CSR -->|"DONE/ERROR IRQ"| PLIC
    PLIC -->|"MEIP"| CPU
    CLINT -.->|"MTIP/MSIP, không phải NPU DONE"| CPU
    SUP -.->|"Isolation / recovery"| GASKET
    SUP -.->|"Target reset / qualification"| DDR
    DDR -.->|"Retirement / idle / fence ACK"| SUP
```

Nguồn sửa hình: [01_soc_architecture.mmd](diagrams/01_soc_architecture.mmd).

**Đường điều khiển:** CPU ghi MMIO qua interconnect/bridge tới CSR. CSR kiểm
job và chốt snapshot; controller phát command cho DMA, compute, collector.
Command/completion là tín hiệu nội bộ; không phải mỗi stage đều có CPU can thiệp.

**Đường dữ liệu:** CPU chuẩn bị packed buffers trong DDR; DMA master của NPU
đọc/ghi qua isolation gasket và fabric. CPU không ghi trực tiếp A/B SRAM nội bộ
bằng cửa sổ CSR. NPU DMA riêng này khác với DMA hệ thống tùy chọn của Cheshire.

**Đường ngắt:** CSR giữ pending DONE/ERROR và tạo `irq_o` theo mask. PLIC source
58 phát MEIP cho hart 0 M-mode. CLINT phục vụ timer/software interrupt, không
thay thế đường báo DONE của NPU.

**Đường an toàn:** supervisor ở MMIO riêng điều phối REQUEST/RECOVER/RELEASE.
ACK được tạo từ trạng thái boundary và DDR retirement/reset, không phải bit
software được tự ghi để tuyên bố đã an toàn.

| Giao tiếp | Implementation được chọn |
| --- | --- |
| CSR NPU | Base `0x03010000`, MMIO data 32 bit, full-word writes |
| Supervisor | Base `0x03011000`, cửa sổ riêng với core CSR |
| NPU DMA master | Platform addr 48 bit/data 64 bit/master ID 2 bit, fixed ID = 0 |
| DDR tensor carve-out | Uncached `[0x80400000,0x80800000)`, 4 MiB |
| PLIC / CLINT | `0x04000000` / `0x02040000` |
| Clock/reset | Common 100 MHz; async reset assert, hai edge sync deassert ở wrapper |

Core generic kiểm địa chỉ uint64; wrapper chỉ thu hẹp vật lý xuống 48 bit sau
các kiểm width/range. Trong fabric cấu hình boot, master prefix biến ID NPU 0
thành ID 8; không được hiểu ID bus đó là job ID hoặc epoch. Không có adapter CDC
bất đồng bộ trong profile này.

## 3. Chia ma trận thành output tile và K chunk

Mỗi PE(i,j) chịu một output của tile 8×8. Khi K dài, một output tile được xử lý
qua nhiều đoạn K có tối đa 64 phần tử:

```text
MT = ceil(M/8)             NT = ceil(N/8)
T  = MT * NT               Q  = ceil(K/64)
t  = mt * NT + nt          // mt ngoài, nt trong

rows    = min(8, M - 8*mt)
cols    = min(8, N - 8*nt)
valid_k = min(64, K - 64*q)
```

Với mỗi `(mt,nt)`, chunk q chạy từ 0 tới Q−1. Sau Q chunk, accumulator chứa
đủ tổng theo toàn K cho tile hiện tại. Controller mới collect/store rồi chuyển
đến output tile tiếp theo. R2 mặc định bật `ENABLE_PINGPONG=1`: COMPUTE chunk q
chạy nền khi READ_A/READ_B q+1 nạp bank còn lại. Đợi compute kết thúc trước
đổi bank đọc; lỗi/abort khi load phải drain cả compute nền trước retire.
COLLECT/WRITE_C chưa overlap qua tile. `ENABLE_PINGPONG=0` giữ lịch R1 tuần tự.

### 3.1. Layout DDR khác với ma trận row-major thông thường

CPU chuẩn bị image theo thứ tự output tile → K chunk → K-local word → lane.
Một A word chứa tám hàng tại cùng k; một B word chứa tám cột tại cùng k.
Với u là K-local 0..63 và lane i/j là 0..7:

```text
addr_A(t,q,u,i) = A_BASE + (t*Q + q)*512 + 8*u + i
addr_B(t,q,u,j) = B_BASE + (t*Q + q)*512 + 8*u + j
addr_C(t,i,j)   = C_BASE + t*256 + 4*(8*i + j)

A_byte = A[8*mt+i, 64*q+u]  nếu hợp lệ, ngược lại 0
B_byte = B[64*q+u, 8*nt+j]  nếu hợp lệ, ngược lại 0
```

Byte lane 0 ở bit [7:0]. C là little-endian INT32, row-major theo PE trong tile;
một word 64 bit chứa hai kết quả 32 bit liền nhau. Allocation của cả job là:

```text
A_BYTES = T*Q*512
B_BYTES = T*Q*512
C_BYTES = T*256
```

Packed A lặp qua N tiles; packed B lặp qua M tiles. V0 không tự nhận biết và
reuse operand qua các output tile, nên buffer/traffic có thể lớn hơn logical
matrix nhiều lần. Đây là trade-off đơn giản hóa planner và DMA, không phải
layout đã tối ưu bandwidth.

### 3.2. Tail và padding

DMA luôn nạp đủ 512 B cho A và 512 B cho B, kể cả `valid_k=1`. Compute chỉ
đọc `valid_k` words; row/column valid mask loại lane ngoài M/N. CPU tạo canonical
zero padding, nhưng correctness còn dựa vào valid masks: dirty padding không
được đóng góp MAC. Collector vẫn ghi đủ 256 B C, với lane output không hợp lệ
bằng zero. CPU unpack lấy đúng M×N kết quả, không trả padding cho ứng dụng.

Ví dụ K=65: chunk 0 có 64 K hợp lệ; chunk 1 có 1 K hợp lệ nhưng vẫn chiếm
512 B A và 512 B B trong DDR. Không được tính thêm 63 K padding trong chunk cuối.

## 4. Datapath bên trong NPU và vai trò buffer

```mermaid
flowchart LR
    DMA_R["DMA read: READ_A / READ_B"]
    A["A SRAM R2: 2 bank × 64 × 64 bit = 1024 B"]
    B["B SRAM R2: 2 bank × 64 × 64 bit = 1024 B"]
    SA["A row skew: lane i trễ i enabled edge"]
    SB["B column skew: lane j trễ j enabled edge"]
    PE["8×8 registered PE mesh: A sang phải, B đi xuống"]
    ACC["64 accumulator INT32 trong PE: giữ output tại chỗ"]
    COL["Collector: 32 write × 64 bit"]
    C["C SRAM: 32 × 64 bit = 256 B"]
    DMA_W["DMA write: WRITE_C"]
    CTRL["Controller + compute CE / valid / first-chunk clear"]
    DMA_R -->|"64 beat cho mỗi buffer"| A
    DMA_R -->|"64 beat cho mỗi buffer"| B
    A -->|"Sync read: 8 INT8 / enabled edge"| SA
    B -->|"Sync read: 8 INT8 / enabled edge"| SB
    SA --> PE
    SB --> PE
    PE -->|"MAC: acc += signed A × signed B"| ACC
    ACC -->|"Sau K chunk cuối"| COL
    COL --> C
    C -->|"32 beat, có SRAM read latency"| DMA_W
    CTRL -.-> A
    CTRL -.-> B
    CTRL -.-> SA
    CTRL -.-> SB
    CTRL -.-> PE
    CTRL -.-> COL
```

Nguồn sửa hình: [02_npu_datapath.mmd](diagrams/02_npu_datapath.mmd).

| Thành phần | Dung lượng/đường truy cập | Lifetime của nội dung |
| --- | --- | --- |
| A SRAM | R2: hai bank × 64 word × 64 bit = 1 024 B; DMA/compute dùng bank khác nhau | Hai K chunk cùng tile |
| B SRAM | R2: hai bank × 64 word × 64 bit = 1 024 B; DMA/compute dùng bank khác nhau | Hai K chunk cùng tile |
| PE accumulator | 64 × INT32 = 256 B register | Toàn bộ Q chunk của một output tile |
| C SRAM | 32 word × 64 bit = 256 B; collector ghi, DMA đọc | Sau collect tới khi WRITE_C hoàn tất |

A/B/C logical storage R2 tổng 2 304 B; 256 B accumulator là riêng, không phải
một C SRAM khác. Platform map ba SRAM vào ba RAMB36E2; logical dung lượng dùng
không bằng toàn bộ capacity vật lý của ba primitive.

A/B có hai read port độc lập, mỗi buffer một port, nên compute nhận được tám
INT8 A và tám INT8 B cùng một enabled edge. Đây không phải một port 64 bit dùng
chung cho cả hai toán hạng. SRAM đọc synchronous một enabled edge, có rvalid;
CE thấp giữ response. Storage không bị xóa toàn bộ khi reset: reset loại
validity/ownership, lần đọc hợp lệ sau mới được dùng dữ liệu.

Primitive wrapper có byte write masks; đường scratchpad hiện dùng mask `0xff`
cho full word. DMA C cũng ghi đủ tám byte/beat, không dùng byte strobes để bỏ
lane M/N padding. R2 cho DMA ghi bank khác bank compute đang đọc; assertion
kiểm collision và bank ownership. R1 giữ lịch serialized khi ENABLE_PINGPONG=0.

## 5. Controller: phát stage, nhận stage và hoàn tất stage

| Kind | Stage | Engine | Bytes trong payload | Khi nào thành công |
| ---: | --- | --- | ---: | --- |
| 0 | READ_A | DMA read | 512 | Toàn LOAD_A thành công và quiesced |
| 1 | READ_B | DMA read | 512 | Toàn LOAD_B thành công và quiesced |
| 2 | COMPUTE | Compute | 0 | Đọc đủ valid K và drain mesh xong |
| 3 | COLLECT | Collector | 256 | Word C số 31 đã ghi |
| 4 | WRITE_C | DMA write | 256 | Tất cả burst ghi, gồm final B hợp lệ, đã hoàn tất |

Stage còn có tile, chunk, address, rows, cols, valid_k và các cờ clear/last.
READ_A/B lấy address `(t*Q+q)*512`; WRITE_C lấy `t*256`.

Controller RTL có các trạng thái **IDLE → OFFER → OWNED**, DRAIN khi DMA lỗi/abort
phải chờ compute nền kết thúc, và HOLD khi không thể xác nhận quiescence.
R2 giữ owner cả khi compute nền còn chạy hoặc completion còn pending.
Đây khác các phase STATUS trong CSR; không ghép hai
tập state thành một FSM giả khi vẽ báo cáo.

```text
stage_accept = stage_valid && stage_ready && engine_ready

Mỗi tile:
    thứ tự nhận mỗi q: READ_A → READ_B → COMPUTE
    R2: COMPUTE q chạy nền khi nhận READ_A / READ_B q+1 vào bank kia
    rồi:   COLLECT → WRITE_C

S = T * (3*Q + 2)
```

OFFER giữ payload cho tới handshake. OWNED giữ quyền stage, đợi completion
đúng engine. CSR ACTION_INDEX chỉ tăng khi completion thành công,
quiesced và không abort. Không nhận rồi hoàn tất cùng một edge trong đường
engine registered đang dùng. Action count chốt từ đầu job; nó không phải số
burst AXI và không phải số MAC. Controller `index_o` là ordinal của stage foreground,
có thể tiến khi COMPUTE được phóng chạy nền; không đồng nhất với CSR ACTION_INDEX.
Nếu completion nền trùng completion foreground, xung `stage_advance_o` cho nền
được hoãn một cycle qua `bg_pending_q` để mỗi action chỉ được đếm một lần.

`clear_o` trong descriptor đánh dấu READ_A đầu tile để mô tả ownership của
việc clear. **RTL thật clear accumulator khi nhận COMPUTE đầu tile**, qua
`start_i && clear_acc_i`, với `clear_acc_i=(chunk==0)` ở `npu_top`. Các COMPUTE
chunk sau chỉ flush forwarding-valid/skew, giữ accumulator. Không diễn giải
cờ descriptor thành một extra SRAM-clear clock hoặc clear sau mỗi chunk.

## 6. CPU/HAL ghi CSR và bắt đầu job

Các offset dưới tính từ CSR base `0x03010000`:

| Nhóm | Offset / vai trò |
| --- | --- |
| ID, CONTROL, STATUS | `0x00`, `0x04`, `0x08`; CONTROL START=1, SOFT_RESET=2 |
| IRQ và lỗi | IRQ_ENABLE `0x0c`, IRQ_STATUS `0x10`, ERROR_CODE `0x14`, REJECT_STATUS `0x18` |
| Version | ABI_VERSION `0x1c` |
| A/B/C bases | A_LO/HI `0x20/0x24`; B `0x28/0x2c`; C `0x30/0x34` |
| Shape | M `0x38`, N `0x3c`, K `0x40` |
| Progress | ACTION_INDEX `0x44`, ACTION_COUNT `0x48`, JOB_COUNT `0x4c` |
| Capability/limits | `0x50` tới `0x60`; tổng cộng 25 registers |

Luồng submit:

1. HAL kiểm dimension/action cap, alignment, mọi span trong carve-out 4 MiB
   và không overlap. Đây là lớp software; CSR vẫn kiểm độc lập.
2. Khi IDLE và không isolation, CPU ghi A/B/C low/high và M/N/K. CPU bật IRQ
   nếu chọn interrupt path. Buffer phải đã được chuẩn bị xong.
3. `fence iorw,iorw` trước START để bảo đảm ordering. Carve-out phải uncached,
   không có cached alias; fence không thay thao tác clean/invalidate cache.
4. Trên edge chấp nhận START hợp lệ, CSR chốt snapshot, count/job ID và vào BUSY;
   `start_o` là pulse registered. Controller thấy pulse ở edge tiếp theo rồi
   offer READ_A; engine nhận ở edge sau khi ready. Không khẳng định DMA bắt đầu
   trên chính edge CPU ghi START.
5. Ghi config khi BUSY bị từ chối. START khi BUSY đặt sticky rejection, không
   ghi đè snapshot hoặc phát job thứ hai. STATUS read dùng trạng thái pre-edge;
   đọc cùng edge completion có thể vẫn thấy BUSY.

Validation giữ thứ tự lỗi: dimension/cap → A alignment/overflow → B → C →
overlap → width/RAM allowlist. Vì vậy cùng một request có nhiều lỗi vẫn phải
ra đúng mã ưu tiên. Số học nội bộ CSR đã thu hẹp nhưng vẫn kiểm raw dimensions
đủ 32 bit và địa chỉ uint64/carry 65 bit.

## 7. DMA: burst, handshake và dữ liệu được phép dùng

Một beat = 8 B. Mỗi burst được tách theo:

```text
beats = min(bytes_left/8, 16, (4096 - (address mod 4096))/8)
AXLEN = beats - 1, AXSIZE = 3, AXBURST = INCR
```

16 beat là giới hạn của project V0, không phải khẳng định AXI chỉ hỗ trợ 16.
Ví dụ 512 B bắt đầu tại page offset `0xff8`: burst đầu một beat tới cuối trang,
sau đó lần lượt 16, 16, 16, 15 beat. Tổng vẫn 64 beat nhưng có năm burst;
base page-aligned thì LOAD 512 B dùng bốn burst 16 beat.

**Read:** DMA đưa ARVALID/payload; giữ ổn định tới ARREADY. Sau AR handshake,
nhận R, kiểm RRESP, RID và RLAST đúng vị trí. Beat tốt có thể được ghi vào SRAM
ngay khi nhận. Nếu stage lỗi, SRAM có thể đã chứa prefix nhưng controller không
được phát COMPUTE dùng prefix đó; chỉ completion toàn READ_A/B thành công mới
cấp validity cho stage tiếp theo. Không mô tả physical SRAM load là atomic write.

**Write:** DMA đọc C SRAM synchronous, chốt WDATA/WLAST rồi giữ khi WREADY thấp.
AW và W tiến độc lập: nhận W trước AW hoặc AW trước W đều phải hợp lệ. SRAM read
response và thanh ghi giữ WDATA tạo khoảng trống giữa W beats trong RTL hiện tại;
không mặc định mỗi clock đều phát một beat.

**Gasket:** boundary buffer toàn write burst trước khi expose ra fabric. Nó vẫn
nhận AW/W độc lập; sau khi đủ address + W words, phát AW/W xuống fabric mà không
buộc WVALID phải chờ AWREADY. B bình thường trả về core còn phải đợi
`commit_idle_i` của endpoint; B sai ID báo fault sớm. Do có gasket, trace trên
AXI master phía fabric có thể khác timing trace ngay ở DMA core.

**Completion:** WRITE_C chưa xong chỉ vì AW hoặc WLAST đã handshake. DMA còn
chờ B hợp lệ của mọi burst. Controller chỉ job_done sau WRITE_C cuối thành công.
Queued target trong SoC simulation phát B sau actual array retirement; board
DDR phải cung cấp commit/idle/fence contract thật, không chỉ tín hiệu enqueue.

## 8. Systolic compute: vì sao A/B phải skew

PE(i,j) giữ accumulator của `C[8*mt+i,8*nt+j]`. A đi sang phải qua từng PE;
B đi xuống. Từng hop registered tốn một enabled edge. Nếu bơm mọi lane cùng
lúc mà không skew, A/B của cùng K có thể đến PE ở các edge khác nhau.

Vì vậy A lane i bị trễ i edge trước khi vào hàng i; B lane j bị trễ j edge
trước khi vào cột j. A đi thêm j hop, B đi thêm i hop, nên cả hai token cùng K
gặp nhau ở cùng PE vào cùng enabled edge:

```text
thời điểm gặp nhau tương đối = k_local + i + j
acc[i,j] += sign_extend_32(signed8(A) * signed8(B))
```

Đây là **output-stationary**: partial sum đứng yên trong PE. A/B di chuyển,
accumulator không chạy qua array. Valid đi cùng dữ liệu; MAC chỉ khi cả A-valid
và B-valid. Tối đa 64 PE có thể MAC đồng thời khi mesh đầy và đủ valid lanes,
nhưng tail, fill/drain và DMA làm giảm utilization thực tế.

### 8.1. Các edge trong `npu_compute.sv`

Gọi E0 là edge COMPUTE được nhận, giả sử sau đó CE luôn bằng 1:

| Edge | Diễn biến |
| --- | --- |
| E0 | Latch rows/cols/valid_k; flush forwarding/skew valid; clear accumulator nếu chunk 0 |
| E1 | SRAM nhận read word 0; response xuất hiện sau edge; chưa MAC token 0 |
| E2 | PE(0,0) MAC token K-local 0; skew bắt đầu truyền các lane sau |
| E3 | PE(0,0) nhận token 1 nếu có; PE(0,1)/PE(1,0) nhận token 0 nếu lane hợp lệ |
| E(k_local+i+j+2) | PE(i,j) MAC token K-local tương ứng |
| E(valid_k+15) | Kết thúc budget full 8×8 mesh; done được giữ để controller nhận |

Compute active sau acceptance có `valid_k+15` enabled edge: một SRAM-prime edge,
`valid_k` lượt token và 14 edge drain. 14 là `(8−1)+(8−1)`. Với full tile,
PE(7,7) làm MAC cuối ở edge cuối; với M/N tail, phép tính hữu ích cuối có thể
sớm hơn nhưng RTL vẫn giữ full-mesh drain. PRIME/WAVE là cách giải thích lịch,
không phải tên enum được thêm vào RTL; implementation dùng active/counters.

`done_o` chưa đồng nghĩa collector đã chạy hoặc job DONE. Controller còn phải
consume completion, phát COLLECT rồi WRITE_C. Không cộng edge table này thành
latency CPU/SoC mà bỏ qua dispatch, ready/done, SRAM C và AXI latency.

### 8.2. Khi CE thấp

Trong active compute, CE thấp giữ issued/tick counters, SRAM read/response,
lane-skew, PE forwarding/valid và accumulator. Chỉ freeze PE mà để feeder/RAM
tiến sẽ làm mất hoặc lặp token. Khi CE trở lại 1, tiếp tục đúng token cũ.
CE này không freeze toàn CSR/controller/DMA. Platform wrapper hiện buộc
`compute_ce_i=1` và `stage_ready_i=1`; các port hold là giao diện core/test,
không phải CSR clock-gate mới cho firmware.

## 9. Collector, packed C và IRQ hoàn tất

Collector chỉ chạy sau COMPUTE của chunk cuối. Nó đọc vector 64 accumulator
và ghi 32 word vào C SRAM, một word/edge; `words=31` là lần ghi cuối. Word w
chứa lane `2*w` ở 32 bit thấp và lane `2*w+1` ở 32 bit cao; lane tuyến tính
`i*8+j`. Lane ngoài rows/cols giữ accumulator zero từ clear và valid masks.

Sau COLLECT completion, DMA đọc C và ghi đủ 256 B/tile. CPU không được đọc
kết quả job như một inference hợp lệ khi mới collect xong hoặc mới ghi được
một tile. Chỉ terminal DONE thành công cho phép dùng output đầy đủ.

```text
irq_o = OR(IRQ_ENABLE & IRQ_STATUS)
IRQ_STATUS.DONE = bit 0; IRQ_STATUS.ERROR = bit 1
```

IRQ_STATUS sticky, W1C; một event mới cùng edge W1C thắng clear. Trong firmware:
MEIP → `mtvec` → kiểm `mcause` → PLIC claim 58 → HAL đọc STATUS/ERROR trước ACK,
fence và W1C các bit đã quan sát → PLIC complete 58 → `mret`.
PLIC không tự clear pending bên trong NPU. Nếu FAULT_HOLD vẫn BUSY, HAL không
nhả buffers; firmware có thể mask IRQ để tránh lặp trap trong khi recovery.

Các địa chỉ PLIC của profile đang dùng: priority 58=`0x040000e8`, enable word
chứa source 58=`0x04002004` bit 26, threshold=`0x04200000`, claim/complete=
`0x04200004`. Chúng là map của profile pin này, không phải mọi RISC-V platform.
Vòng WFI trong firmware có xử lý cửa sổ enable/global mask để không mất wake-up.

## 10. Flow end-to-end của một job

```mermaid
sequenceDiagram
    participant CPU as CVA6 / HAL
    participant CSR as CSR / IRQ
    participant CTL as Controller R2
    participant DMA as AXI DMA
    participant MEM as DDR target
    participant BUF as A/B two-bank SRAM + C
    participant PE as Compute / collector
    participant PLIC as PLIC
    CPU->>MEM: Pack A/B vào uncached DMA window
    CPU->>CSR: A/B/C, M/N/K, IRQ mask; fence; START
    CSR->>CTL: Validate + snapshot hợp lệ
    loop Mỗi output tile
        CTL->>DMA: READ_A / READ_B chunk 0 vào bank 0
        DMA->>MEM: AR; nhận R / RLAST / RRESP
        DMA->>BUF: Nạp đủ operand chunk
        loop Mỗi K chunk q
            CTL->>PE: COMPUTE q, bank q mod 2, valid_k
            par Compute chunk q
                PE->>BUF: Sync read bank q mod 2
                BUF-->>PE: A/B vectors, lane skew, registered hops
                PE-->>CTL: Compute done sau full-mesh drain
            and Prefetch nếu q+1 còn trong tile
                CTL->>DMA: READ_A / READ_B q+1 vào bank còn lại
                DMA->>MEM: AR; R / RLAST / RRESP
                DMA->>BUF: Ghi bank khác compute, kiểm lỗi
                DMA-->>CTL: Load done + quiesced
            end
            Note over CTL,PE: Chỉ đổi bank đọc sau compute done; abort/lỗi phải drain compute nền
        end
        CTL->>PE: COLLECT sau chunk cuối
        PE->>BUF: 32 packed C writes
        CTL->>DMA: WRITE_C 256 B
        DMA->>MEM: AW/W độc lập; đợi B hợp lệ
        Note over DMA,MEM: Completion target model có commit fence; DDR MIG vật lý còn OPEN
    end
    CTL->>CSR: job_done sau WRITE_C cuối
    CSR->>PLIC: DONE sticky, IRQ nếu enable
    PLIC-->>CPU: MEIP / trap
    CPU->>PLIC: Claim 58
    CPU->>CSR: Đọc status/error, fence, W1C
    CPU->>PLIC: Complete 58
    CPU->>MEM: Fence, unpack C, CPU post-processing
```

Nguồn sửa hình: [03_job_sequence.mmd](diagrams/03_job_sequence.mmd).

CPU chỉ submit một job và nhận một terminal completion/IRQ, không nhận IRQ cho
mỗi READ_A/B/COMPUTE. DMA nhiều burst hoặc controller nhiều stage vẫn là một job.
Trong network nhiều layer, CPU lấy raw C, làm post-processing rồi submit GEMM
mới cho layer sau. Stage completion và job completion phải ghi riêng trong báo cáo.

## 11. Ví dụ minh họa từ số học tới traffic

### 11.1. GEMM nhỏ 2×3×5

```text
A = [ 1 -2  3  0  4 ]       B = [ 1  0  2 ]
    [-1  2  0  1 -3 ]           [ 0  1 -1 ]
                                [ 2 -1  0 ]
                                [ 1  1  1 ]
                                [-1  2  1 ]

C = [ 3  3  8 ]
    [ 3 -3 -6 ]
```

T=1, Q=1, rows=2, cols=3, valid_k=5, S=5. Chỉ sáu PE có output hữu ích.
A word 0 có byte `[1,-1,0,0,0,0,0,0]`, biểu diễn
`0x000000000000ff01`; B word 0 có `[1,0,2,0,0,0,0,0]`, biểu diễn
`0x0000000000020001`. PE(0,0) cộng `1*1 + (-2)*0 + 3*2 + 0*1 + 4*(-1) = 3`.

DMA vẫn đọc 512 B A + 512 B B, compute chỉ đọc năm words mỗi SRAM, rồi ghi
256 B packed C. C word 0=`0x0000000300000003`; word 1=`0x0000000000000008`;
word 4=`0xfffffffd00000003` chứa C[1,0]=3 và C[1,1]=−3.
CPU unpack chỉ lấy sáu INT32, tức 24 B logical output, không trả toàn 256 B padding.

### 11.2. Tail case 17×19×65

MT=3, NT=3, T=9; Q=2; K tail=1, M tail=1, N tail=3. Mỗi tile có tám stage:
`RA0 → RB0 → COMP0 → RA1 → RB1 → COMP1 → COLLECT → WRITE_C`, tổng S=72.

| Đại lượng | Tính theo layout | Kết quả |
| --- | --- | ---: |
| A packed | 9×2×512 | 9 216 B |
| B packed | 9×2×512 | 9 216 B |
| C packed | 9×256 | 2 304 B |
| Stage DMA / compute / collect | 45 / 18 / 9 | Tổng 72 stage |

Đếm đúng theo kind: READ_A=18, READ_B=18, COMPUTE=18, COLLECT=9,
WRITE_C=9; tổng 72. DMA gồm 36 read + 9 write = 45 stage; không được cộng
9 write lần nữa. Nếu A/B/C base page-aligned: 144 read burst + 18 write burst
=162 burst, khác số stage/action. Đây là phép tính layout, không phải test mới.

### 11.3. Các GEMM trong hai mạng đã chọn

| Layer | M×N×K | T | Q | K cuối | Action |
| --- | --- | ---: | ---: | ---: | ---: |
| MLP FC1 | 1×100×784 | 13 | 13 | 16 | 533 |
| MLP FC2 | 1×10×100 | 2 | 2 | 36 | 16 |
| CNN Conv | 676×8×9 | 85 | 1 | 9 | 425 |
| CNN FC | 1×10×1 352 | 2 | 22 | 8 | 136 |

Với CNN FC, T×Q=44: READ_A=44, READ_B=44, COMPUTE=44, COLLECT=2,
WRITE_C=2, tổng 136. Tổng số READ là 88; T×Q đếm riêng mỗi loại READ_A hoặc
READ_B. Tổng A/B mỗi buffer là 22 528 B và C là 512 B.

## 12. Flow MLP/CNN và ranh giới quantization

**MLP:** input 784 INT8 → pack A, dùng prepacked weights B → GEMM 1×100×784
→ unpack 100 INT32 → bias → half-away requant/clamp INT8 → ReLU → pack A mới
→ GEMM 1×10×100 → unpack 10 INT32 → bias → logits INT32 → argmax.

**CNN:** input 28×28×1 NHWC → CPU im2col 676×9 → GEMM 676×8×9 → raw Conv
26×26×8 → bias/requant/ReLU → max pool 2×2 stride 2 → 13×13×8 → flatten NHWC
1 352 INT8 → GEMM 1×10×1 352 → bias → logits INT32 → argmax.

im2col hàng theo `(oh,ow)` row-major; K theo `(kh,kw,cin)` với cin nhanh nhất.
Weights Conv logical `[Cout][kh][kw][Cin]` đổi thành B[K,N]. FC flatten phải
giữ NHWC cùng thứ tự weights. Thay nhầm layout có thể tạo số hợp lệ kiểu INT8
nhưng sai inference, nên các tensor này có checkpoint riêng.

Trong firmware hiện hành, weights B được prepack vào artifacts/load image;
CPU tự pack dynamic A và unpack C. Pool → flatten có thể dùng cùng vùng bytes
vì flatten chỉ đổi view; hai checkpoint logic không có nghĩa là hai lần MAC.
Input artifact INT8 đi trực tiếp vào inference. Adapter ảnh `pixel >> 1` là bước
riêng; không được quantize input INT8 lại một lần nữa.

## 13. Stall, lỗi, reset và isolation recovery

```mermaid
flowchart TB
    FAULT["Protocol fault / external target watchdog"]
    HOLD["FAULT_HOLD: giữ owner và buffer lifetime; không DONE"]
    REQ["Isolation REQUEST: chặn admission mới, giữ frame đã expose"]
    DRAIN{"Target và boundary có thể drain sạch?"}
    RESET["Reset target/response domain; retire generation; chặn old commits/replays"]
    CLEAN["Queue/gasket sạch + commit fence ACK + không commit"]
    QUAL["Qualification qua các sample clock liên tiếp"]
    ACK["Hardware ISOLATED_ACK"]
    REC["HAL gửi RECOVER; core recovery ACK khi còn isolated"]
    REL["HAL thấy RECOVER_ACK rồi gửi RELEASE"]
    IDLE["IDLE: cấp lại ownership cho job mới"]
    WAIT["Chờ / báo recovery chưa đạt; timeout không tạo ACK"]
    FAULT --> HOLD --> REQ --> DRAIN
    DRAIN -->|"Có"| CLEAN
    DRAIN -->|"Treo hoặc drain không tin cậy"| RESET
    RESET --> CLEAN
    CLEAN --> QUAL --> ACK --> REC --> REL --> IDLE
    QUAL -->|"Điều kiện chưa đủ"| WAIT
    WAIT --> CLEAN
```

Nguồn sửa hình: [04_fault_recovery.mmd](diagrams/04_fault_recovery.mmd).
Đây là workflow phối hợp nhiều module, không phải enum của một FSM RTL duy nhất.

| Tình huống | Hành vi cần giữ |
| --- | --- |
| Stage VALID nhưng chưa READY | Giữ payload, không phát engine mới trước acceptance |
| AR/AW/W bị stall | Giữ VALID/payload đến handshake; WDATA/WLAST không được thay theo counter đang tiến |
| CE thấp khi compute active | Giữ cả RAM response/counters/skew/PE/acc, rồi tiếp tục token cũ |
| RRESP SLVERR/DECERR, frame đúng | Drain burst đã giao; không phát burst kế tiếp; không COMPUTE dùng buffer lỗi; error đọc code 5 |
| BRESP lỗi, frame đúng | Error ghi code 6; C có thể đã ghi một phần; không DONE/tile kế tiếp |
| Early/missing RLAST, wrong ID, response không đúng frame | Protocol fault; không tin đã drain; FAULT_HOLD giữ owner |
| Soft reset có stage/frame đang offer/owned | Không rút VALID tùy ý; hoàn tất/drain phần đã nhận, không chạy stage/burst mới rồi mới ACK reset |
| Poll timeout | Trả timeout nhưng giữ buffer ownership; không coi như transaction đã dừng |
| W1C/START/soft reset trong FAULT_HOLD | Không tự bỏ owner/re-arm; cần qualified isolation/recovery |

Global reset của NPU khi fabric còn giao dịch phải được hệ thống phối hợp
isolation/reset domain đúng contract. Kéo riêng reset NPU để quên counters không
thay thế graceful drain hoặc qualified recovery. Target reset ở workflow dưới
là thao tác có guard/retirement, khác việc reset tùy ý source AXI đang live.

CSR STATUS biểu diễn IDLE=`0x10`, BUSY=`0x01`, DONE=`0x02`, terminal ERROR=`0x04`.
QUIESCE và FAULT_HOLD cùng view BUSY|QUIESCE=`0x09`; ABI không cấp bit HOLD mới.
Không được thấy ERROR pending mà tự suy buffer đã an toàn: HAL còn kiểm BUSY.

Supervisor CONTROL offset 0: REQUEST=1, RECOVER=2, RELEASE=4; STATUS offset 4
báo request/isolated ACK/recover ACK; REQUEST_ID offset 8 là request counter.
Target reset extension `+0x14`: ghi 1 khi REQUEST đang active, đọc active/done.
Lệnh này có thể cần trước ACK để xử lý target treo; không chờ ACK rồi mới reset.
REQUEST_ID khác traffic epoch của wrapper: request counter tăng khi REQUEST,
traffic epoch đổi khi qualified ACK. Không có field epoch mới trên AXI chuẩn.

Gasket chặn admission mới và giữ/drain frame đã expose. DDR target simulation có
bốn burst slot và ba beat stage; entries mang generation từ admission tới array
retirement. Target reset hủy entry generation cũ và retire routing state bằng
terminal response; guard chặn commit/replay cũ. ACK còn đợi boundary/commit
qualification qua các sample, không lấy “đã timeout” hoặc “counter bằng zero”
làm bằng chứng khi protocol đã hỏng. Watchdog 4 096 clock chỉ yêu cầu fault/isolation.

Các beat đã commit trước lỗi không rollback. Core giữ owner đến RECOVER_ACK;
sau RELEASE mới cho job sạch dùng lại buffers. Bảo đảm này cần endpoint reset/
retirement/response guard thật khi đưa lên board. Fixed ID = 0 không nhận biết
response giả mang metadata epoch hiện hành chèn sau trusted guard.

## 14. Những mốc thời gian không được trộn

| Mốc | Ý nghĩa |
| --- | --- |
| START accepted | CSR đã nhận snapshot, chưa phải đã có output |
| COMPUTE done | Chunk đã drain, còn chunk khác hoặc collect/store |
| COLLECT done | C SRAM xong, chưa chắc DDR C đã ghi |
| Final WRITE_C completion | Core có thể tạo job_done khi không error/abort |
| Qualified isolation ACK | Boundary + endpoint state an toàn theo contract, không phải job DONE |
| IRQ serviced | CPU đã xử lý pending và PLIC, khác thời điểm core kết thúc |

Ledger P2 internal `T*(33+K+15Q)+stall_edges` chỉ là modeled compute/collector
budget. Ví dụ CNN FC là 3 430, CNN Conv là 4 845 internal cycles theo model đó.
RTL/SoC còn dispatch, completion, SRAM C read, AW/W gaps, gasket, fabric/DDR,
CPU packing/ISR/post-processing và cost so golden. Dùng
[CPU metrics](../soc_boot_20261018/metrics.json) cho phạm vi firmware simulation,
[timing report](../csr_width_20261021/TIMING_REPORT.md) cho clock closure wrapper;
không suy speedup hoặc DDR bandwidth thực từ ledger.

## 15. Dẫn chứng khi viết chương kiến trúc

| Nội dung | Nguồn để dẫn |
| --- | --- |
| Core/SoC contract | [MAS hợp nhất](../../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md) |
| Packing/address/padding | [P1-03 HAS](../../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) |
| Enabled-edge/skew/CE model | [P2-02 MAS](../../p2/02_compute_timing_feeder/P2_02_COMPUTE_TIMING_MAS_V0.md) |
| Physical implementation flow | [RTL top](../../p4/rtl/npu_top.sv), [controller](../../p4/rtl/npu_controller.sv), [compute](../../p4/rtl/npu_compute.sv) |
| DMA/boundary | [DMA](../../p4/rtl/npu_axi_dma.sv), [gasket](../../p4/rtl/npu_axi_isolation.sv) |
| CPU/IRQ/tensor path | [HAL](../../platform/cheshire_v0/npu_hal.c), [firmware](../../platform/cheshire_v0/firmware/main.c) |
| Isolation protocol | [Protocol](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md), [CPU boot configuration](../../p4/soc_boot/README.md) |
| Verification và giới hạn | [SVA mapping](../../p4/ASSERTION_MAPPING.md), [validation evidence](../csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md), [status](../../PROJECT_STATUS_REPORT.md) |
| Triển khai tối ưu 100 MHz trên ZedBoard Zynq-7020 | [ZedBoard README](../../fpga/zedboard/README.md), [SoC record](../../fpga/zedboard/reports/soc_100mhz/implementation.json), [verification](../../fpga/zedboard/reports/verification.json) |

Các ví dụ số học/traffic trong tài liệu là minh họa suy ra từ layout/RTL, không
được cộng thành test execution mới. Khi trích kết quả PASS, dùng record của suite
tương ứng và giữ rõ phạm vi model, RTL simulation, wrapper OOC hoặc board.
