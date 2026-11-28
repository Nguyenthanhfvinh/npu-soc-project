# Báo cáo cập nhật P2-04 R1 vào project

Nguồn: `C:/Users/vinh/Downloads/NPU_SoC_P2_04_Controller_FSM_Reset_V0_R1`. Đã cập nhật riêng thư mục `p2/04_controller_fsm_reset/`, giữ source P1 và P2-01/02/03 hiện có.

**Tài liệu lịch sử của lần nhập R1.** Sau lần nhập này, [P2-04 Live Integration](LIVE_INTEGRATION_REPORT.md) đã được triển khai: 9/9 INT thường và -O, discovery 51/51. Gate Python từng để mở bên dưới đã đóng trong phạm vi live report; các gate RTL/isolation vật lý vẫn mở.

## Nội dung đã cập nhật

- Nhập model, 42 unit test, MAS, Mermaid, checklist và báo cáo sửa R1 từ gói cung cấp; không sửa logic model hoặc test của R1.
- Xác nhận bốn sửa lỗi: completion stale không nuốt handshake mới; giữ pending VALID qua soft reset; giữ ownership trong FAULT_HOLD đến recovery gate; tách acknowledge W1C khỏi reset để giữ IRQ mask/rejection đúng phạm vi.
- Kiểm tra manifest nguồn: root 34 mục, module 30 mục, R0 13 mục đều khớp. Cả 11 file P2-04 cũ trong project trùng archive R0 đi kèm, nên bản cũ được bảo toàn nguyên byte.
- Giữ metadata R1 gốc trong archive; cập nhật README cha theo R1 42+5, thay thông tin R0/25 test còn sót trong gợi ý README của gói nguồn.
- Sửa đường dẫn checklist từ tên JSON giả định `abi_v1.json` sang file thực tế `spec/npu_csr_abi.json`; cập nhật tình trạng truy cập source tại project.
- Tái sinh log unit/crosscheck và manifest local. Các tên log cũ ở reports/ là bản sao kết quả R1 mới; log R0 gốc nằm trong archive.

## Kiểm thử đã chạy tại project

| Bộ kiểm thử | Thường | -O | Skip |
|---|---:|---:|---:|
| P2-04 unit | 42/42 | 42/42 | 0 |
| P2-04 so full tuple với P1-03 | 5/5 | 5/5 | 0 |
| P2-01 Python/C | 28/28 | 28/28 | 0 |
| P2-02 | 38/38 | 38/38 | 0 |
| P2-03 | 63/63 | 63/63 | 0 |

P1-03 crosscheck gồm FC, CNN, tail, K tối đa và một nhóm 32 shape xác định. ABI generator và báo cáo P2-03 `--check` khớp file đã lưu. Log được lưu trong `reports/`; các package trước vẫn giữ source, log và manifest của chúng.

## Trạng thái tại thời điểm nhập R1 (đã có cập nhật live)

Tại thời điểm nhập, R1 là FSM sự kiện độc lập; baseline P2-01/02/03 chưa nối FSM mới vào data path. Gate này sau đó được đóng bằng controller_fsm_live_integration.py dùng trực tiếp CSRController, TileWave, DMASession và ImageMemory; không thay thế FSM/DMA. Xem live report cho traceability INT-01…INT-09 và giới hạn recovery stimulus.

`report_verified_isolation(True)` vẫn là stimulus mô phỏng, không phải cơ chế isolation phần cứng. RTL, reset vật lý, outstanding recovery, cache/IRQ và FPGA timing chưa được kiểm chứng. P2-05 tiếp tục chờ, chưa được triển khai trong thay đổi đóng gate Python này.
