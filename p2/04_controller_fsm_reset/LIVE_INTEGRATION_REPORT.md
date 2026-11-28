# P2-04 Live Integration — INT-01 đến INT-09

**Gate Python: PASS ở chế độ thường và `-O`, 9/9, không skip.** Đây là gate nối các model đã cài, không phải sign-off RTL hoặc chứng minh isolation phần cứng. P2-05 chưa được triển khai trong thay đổi này.

Repo trước thay đổi chưa có bảng gán tên INT-01…INT-09. Bảng ở mục 3 xác định chín nhóm kiểm thử cho gate này, truy vết về checklist P2-04 hiện có; không coi đây là bộ ID từ một tài liệu ngoài chưa được cung cấp.

## 1. Đã triển khai

- [controller_fsm_live_integration.py](controller_fsm_live_integration.py): adapter nhận job qua CSR thực, để FSM P2-04 quyết định nhận stage, chuyển payload đến các engine đã cài và trả completion từ kết quả engine.
- [test_controller_fsm_live.py](test_controller_fsm_live.py): chín nhóm INT, với nhiều subcase và dữ liệu GEMM thật; không mock FSM/DMA hoặc dùng SKIP thay cho phụ thuộc.
- [tests/test_live_integration.py](tests/test_live_integration.py): đưa chính chín nhóm này vào lệnh discovery hiện có. Tổng P2-04 discovery là **51 test = 42 unit R1 + 9 INT**; chạy riêng INT không cộng thêm chín test khác.
- Log text/JSON normal và optimized trong `reports/P2_04_LIVE_INT_RESULTS*`; baseline/discovery logs và checksum được cập nhật tại P2-04.

Source FSM R1 và các package P1/P2-01/02/03 không thay đổi. Không thêm một FSM, DMA, phép nhân hoặc bộ nhớ giả để thay thế chúng.

## 2. Binding và quyền sở hữu

| Thành phần dùng trực tiếp | Vai trò thực trong adapter |
|---|---|
| `controller_fsm_reference.Controller` | Sinh stage on-demand; giữ VALID/ownership; quyết định acceptance, QUIESCE, FAULT_HOLD và recovery gate |
| P2-01 `CSRController`, `Request`, `Completion`, `stage_interface.describe` | MMIO, validation snapshot/RAM, IRQ/W1C, action index/job count và chuyển payload ABI |
| P2-02 `TileWave` | PRIME, skew/PE, CE freeze, INT32 accumulator và collector thật |
| P2-03 `DMASession`, `Signals`, `protocol_trace_check`, `ImageMemory` | AXI beat-level data/handshake, lỗi/abort/quiesced, trace độc lập và DDR image thật |
| P1-03 packing/plan/golden | Oracle độc lập cho đủ năm trường action và toàn bộ output bytes |

CSR model vẫn giữ bộ đếm/plan hành vi có sẵn để kiểm view ABI, nhưng nó không phát việc xuống engine. Chỉ giá trị Action trả về từ **FSM.step(ready=True)** mới tạo DMASession/begin_chunk. Khi READY thấp, không có truy cập DDR hoặc engine mới. Mỗi action phải khớp cả live CSR action lẫn plan P1-03 trước khi chạm dữ liệu; token phải khớp owner của engine.

READ_A/B chỉ commit toàn buffer vào scratchpad khi session thành công, không dùng prefix của stage lỗi. WRITE_C lấy đúng C do TileWave.collect_packed trả về. Verify kiểm DDR C thực sự được ghi theo beat, A/B không đổi, số beat/command/index và token không trùng. Không replay một atomic DDR write để vượt scoreboard.

Completion matching ở RUN/QUIESCE không được inject từ bên ngoài nếu chưa có kết quả engine thật. Callback stale/wrong-kind chỉ được gửi để kiểm suppression; matching callback trong FAULT_HOLD đi qua FSM gốc và không được coi là isolation proof. Engine không chạy trên cạnh acceptance; không thể nhận và hoàn tất stage ngay cùng cạnh.

### MMIO và FAULT_HOLD

Mỗi step dùng CSRController.cycle với request và completion thật trên cùng cạnh để giữ pre-edge STATUS/START và set-dominant W1C. Soft reset được chuyển tới stage đang offer/owned trước khi engine tiến cạnh đó; không phát burst/stage kế tiếp.

FAULT_HOLD chưa có encoding riêng trong ABI 1.0. Adapter chiếu nó vào **các trường sẵn có**: STATUS=BUSY|QUIESCE, IRQ_STATUS.ERROR=1, ERROR_CODE=5/6 tương ứng DMA. Để làm binding này, adapter dùng `_raise_error` của CSR model và đặt phase QUIESCE; không thêm offset, bit hay error code. Vì fault source còn latched, W1C.ERROR bị set lại trên cùng cạnh, không mở lại START/config. Đây là chính sách projection được kiểm bởi INT-08, không phải một CSR implementation thay thế.

`report_verified_isolation(True)` gọi **gate có sẵn của FSM** với một stimulus xác nhận bên ngoài. Nó không sửa DMASession.quiesced thành True: session lỗi vẫn giữ protocol_fault/quiesced=False trong audit. Khi xác nhận, adapter mới bỏ ownership cũ và đồng bộ ERROR hoặc reset IDLE lên CSR. INT-08 chứng minh khóa/release theo giao diện stimulus này; không chứng minh fabric đã được isolate ngoài phần cứng.

## 3. Ma trận acceptance

| ID | Nội dung và bằng chứng |
|---|---|
| INT-01 | FC 1x10x1352: full tuples, 136 stage, 90 DMA sessions, packed golden C và beat counts; 3,430 internal + 6,052 DMA = 9,482 modeled cycles |
| INT-02 | CNN 676x8x9/425 stage; tail 17x19x65, 1x10x9, K=4096; MAC count, clear một lần/tile và mọi C padding lane bằng zero |
| INT-03 | READY hold không phát engine; stale callback cùng acceptance vẫn nhận đúng một lần; CE giữ RAM/skew/PE/acc; random/periodic/dependent AWREADY stalls và base gần biên 4KiB giữ golden C |
| INT-04 | RRESP SLVERR/DECERR trong READ_A/B: drain đúng một burst, code 5, không commit buffer lỗi, không COMPUTE hay output writes tiếp theo |
| INT-05 | BRESP SLVERR/DECERR tại tile sau tile đầu: code 6, partial C không rollback nhưng inference invalid; không DONE hoặc tile kế tiếp |
| INT-06 | Reset khi VALID chưa được nhận, AR/R đang stall và compute đang CE-held: giữ offer/owner, drain stage/burst thật rồi reset IRQ masks/counters; không collector/store mới |
| INT-07 | Reset khi W trước AW, W bị stall, final B chưa có và collector đang accepted: giữ đúng ownership/handshake, không burst kế tiếp hoặc ghost DONE |
| INT-08 | Early/missing RLAST, kể cả có RRESP lỗi trước: giữ FAULT_HOLD và owner; callback quiesced=True/W1C/START/reset không tự re-arm; chỉ explicit recovery gate mới release |
| INT-09 | W1C/START/STATUS cùng final B, pre-edge read và sticky mask/rejection; callback chưa được chứng minh bị chặn; epoch sau ACK/reset, stale callback cùng new handshake; action mutation trước DDR và invalid START từ CSR |

Các kiểm thử dùng class thật (kiểm type identity), actual bus traces, actual wave state và independent golden. Thay đổi payload trong một subcase INT-09 chỉ là mutation test để chắc chắn adapter từ chối trước DDR; không thay engine của các bài kiểm chứng.

## 4. Cách chạy và kết quả

Từ root project, Python 3.10+, standard library:

```powershell
python p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -O p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python -O -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python p2/04_controller_fsm_reset/test_against_p103.py -v
python -O p2/04_controller_fsm_reset/test_against_p103.py -v
```

| Suite | Thường | -O | Skip |
|---|---:|---:|---:|
| INT-01…INT-09 riêng | 9/9 | 9/9 | 0 |
| P2-04 discovery, gồm 9 INT | 51/51 | 51/51 | 0 |
| P1-03 full tuple crosscheck | 5/5 | 5/5 | 0 |
| P2-01 Python/C baseline | 28/28 | 28/28 | 0 |
| P2-02 baseline | 38/38 | 38/38 | 0 |
| P2-03 baseline | 63/63 | 63/63 | 0 |

JSON normal/-O ghi kết quả từng INT và fingerprint source thực tế đã dùng; log text ghi invocation, phiên bản Python và unittest output. ABI generator và performance report --check phải khớp. Manifest P2-01/02/03 giữ nguyên; manifest P2-04 được tái sinh.

## 5. Giới hạn và việc chưa làm

Gate **Live Integration ở mức Python đã đóng** trong phạm vi trên. Adapter không gọi runner P2-03 cũ để giả lập kết quả với FSM khác; nó dùng trực tiếp các engine thật và để FSM mới điều khiển acceptance.

Collector của P2-02 hiện là hàm batch 32 write. Adapter giữ đúng hàm và cost 32 đó; một control step thực thi collector không được diễn giải thành một clock SRAM vật lý. `cycles` là số control edge của harness; `modeled_cycles` là ledger DMA + chi phí internal, không phải end-to-end latency CPU/SoC. Physical buffer port latency, cmd/done RTL BFM và arbitrary AXI ID traffic vẫn ngoài phạm vi.

Validation START sai được CSR chặn trước khi sequencer sở hữu job; FSM ở IDLE và IRQ/error của request đó do CSR quản lý. Numeric API chuẩn bị DDR từ matrix; verify_result yêu cầu job snapshot khớp matrix đã chuẩn bị. Không phải generic IOMMU/coherent host runtime.

RTL/SVA cần giữ: offered VALID ổn định qua reset; owner token/handshake không bị callback cũ nuốt; last B mới được DONE; FAULT_HOLD không được W1C hoặc timeout bypass; isolation proof phải đến từ thiết kế interconnect/reset thật. Các nghĩa vụ này đã có trong MAS/checklist nhưng chưa được chứng minh trên RTL. Không có FPGA/timing/cache/IRQ routing sign-off và chưa bắt đầu P2-05.


## Technical cleanup — 2026-10-18

The active recovery API is now IsolationPins/isolation_edge, not report_verified_isolation(True). INT-08 additionally rejects wrong owner, absent isolation/request/suppression, zero-count without reset acknowledgement and interrupted qualification. Fresh WSL structured 9 INT/51 discovery/5 crosscheck records replace mutable logs; original report/log bytes are preserved in the cleanup before snapshot. Physical proof producer is still a SoC gate.
