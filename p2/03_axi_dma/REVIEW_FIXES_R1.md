# Báo cáo sửa và tích hợp P2-03 R1

Đã xử lý các lỗi phát hiện trong lượt review và nối mô hình DMA vào controller/compute đang dùng. Phạm vi hoàn thành là MAS và mô hình Python; chưa triển khai hay kiểm chứng RTL.

## 1. Đã sửa gì

| Vấn đề R0 | Thay đổi R1 | Bằng chứng kiểm thử |
|---|---|---|
| AW handshake xong mới phát WVALID, có thể deadlock | Điều khiển AW và W độc lập; theo dõi riêng địa chỉ đã nhận và số beat W đã nhận | Slave chờ WVALID trước AWREADY chạy xong; AW trước W, W trước AW và cùng clock đều pass |
| Chỉ có một dòng channel mỗi clock, không biểu diễn AW/W đồng thời | Ghi đủ năm channel theo cùng cycle; giữ burst index trước cạnh clock | Checker theo từng channel, bắt thay đổi AW trong khi W vẫn tiến |
| Checker trả True cho trace thiếu BRESP/đọc chưa xong | Mặc định kiểm tra giao dịch kết thúc và không còn VALID bị giữ; prefix phải bật require_complete=False rõ ràng | Trace thiếu B, đọc dở, AW bị stall đều bị từ chối khi kiểm hoàn chỉnh |
| Không kiểm giới hạn burst/biên 4KiB trong checker độc lập | Kiểm payload địa chỉ ngay khi VALID: uint64, căn 8 B, INCR, SIZE=3, 1..16 beat, không qua trang | Các trace tái hiện burst 17 beat và qua 4KiB bị từ chối |
| Chỉ bắt response sai khi handshake, chưa bắt VALID sớm | Kiểm RVALID sau AR và BVALID sau cả AW/WLAST, kể cả READY thấp | Test response VALID sớm nhưng READY=0 |
| README trỏ 03_axi_dma_timing không tồn tại | Sửa lệnh/path về p2/03_axi_dma và cập nhật tài liệu cha | Các lệnh discovery và --check chạy từ root project |
| ByteMemory cho phép length âm trở thành Python slice | Kiểm kiểu, length dương, phạm vi uint64, payload bytes và quyền ghi boolean | Input âm/zero/bool/sai kiểu đều ValueError; không làm thay đổi memory |
| Signal/injection sai kiểu có thể bị dùng như boolean hoặc lỗi muộn | Kiểm boolean, vị trí fault, response code và abort_cycle trước khi tiến clock | Invalid Signals không tăng cycle, không tạo trace hoặc ghi DDR |
| RLAST sai có thể kết thúc theo số beat kỳ vọng rồi được hiểu là đã drain | Latch protocol_fault riêng; quiesced=False và bridge giữ ownership, yêu cầu recovery thay vì xác nhận reset sạch | Test RRESP lỗi trước rồi thiếu RLAST; controller không advance, không ghost DONE |

## 2. Đã tích hợp gì

Thêm [controller_dma_integration.py](controller_dma_integration.py), dùng CSRController P2-01 và TimingDDRRunner P2-02 hiện có. Mỗi action thực tế được đối chiếu với kế hoạch P1-03 rồi mới truy cập DDR. READ_A/B chỉ giao dữ liệu cho compute sau khi toàn stage thành công; output thật từ collector được đưa vào WDATA và ghi theo beat. Không ghi lại một tile giả để vượt qua scoreboard.

Đã kiểm chứng kết quả packed C và A/B không bị thay đổi cho FC 1x10x1352, CNN 676x8x9, tail 17x19x65, 8x8x1 và hai workload GEMM trong báo cáo. Có ca stall ngẫu nhiên/định kỳ, base gần biên trang, chờ final B, lỗi đọc/ghi, partial C, reset trước và trong DMA, action bị sửa và completion cũ sau reset.

Reset mềm dừng sau burst đang được giao; không phát burst kế tiếp, không chạy compute/collect mới và không phát DONE. Trường hợp RLAST sai được cô lập ở mức mô hình, chưa có cơ chế recovery vật lý. Snapshot identity chỉ là bảo vệ ownership Python, không phải tag bus mới.

## 3. Cập nhật số chu kỳ

AW và W có thể handshake cùng cạnh clock nên WRITE_C 256 B không stall giảm **36 → 34** clock; READ 512 B giữ 68 clock. Cập nhật MAS, Mermaid, JSON và thêm [generate_reports.py](generate_reports.py) để sinh/kiểm tra byte báo cáo.

| Workload | Tổng serial R0 | Tổng serial R1 |
|---|---:|---:|
| 1x10x1352 | 9,486 | **9,482** |
| 676x8x9 | 19,465 | **19,295** |
| 32x16x128 | 3,992 | **3,976** |
| 64x64x64 | 18,176 | **18,048** |

Đây là clock của mô hình với responder lý tưởng, base page-aligned và stage nối tiếp; chưa gồm CSR/dispatch/software hoặc latency DDR thực tế, không phải đo trên FPGA. Chi phí compute/collector P2-02 được giữ nguyên, không cộng collector hai lần.

## 4. Kết quả xác nhận

- P2-03: **63/63 test**, thường và -O, không skip: 34 test cũ được điều chỉnh cho AW/W đồng thời + 15 regression + 12 integration + 2 report checks.
- P2-01: **28/28 test Python/C** mỗi chế độ, không skip, gồm GCC C11 header smoke test.
- P2-02: **38/38 test** mỗi chế độ, không skip.
- ABI generator --check và performance report --check khớp file đã lưu.
- Log mới nằm trong reports/. Source, manifest và log cũ của P1/P2-01/P2-02 được giữ nguyên; các README điều hướng cha được cập nhật.
- 10 file R0 gốc, gồm manifest và log, được lưu trong [archive/R0](archive/README.md). Manifest R1 bao gồm cả archive và không đóng gói cache.

## 5. Còn chưa xác nhận

Chưa có RTL/VIP, cấu hình AXI ID/width/clock thật của Cheshire, timing SRAM vật lý, cmd/done backpressure, reset isolation/outstanding recovery, RISC-V cache/IRQ hoặc FPGA validation. Bước tiếp theo là P2-04 — controller phần cứng và reset/drain thực tế. Không có thay đổi ABI 1.0 hay tuyên bố sign-off phần cứng.
