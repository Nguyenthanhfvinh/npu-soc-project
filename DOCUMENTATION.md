# Tài liệu nên đọc / Documentation guide — 04/12/2026

> Hiện tại: CIFAR-10 đã tích hợp VGU, window generator và pool/pack. Final route ngày 04/12 đã có kết quả và hash artifact; A2, Gate 5 và phép đo CIFAR-10 trên board còn mở. Xem [tiến trình hiện tại](PROJECT_STATUS_REPORT.md) và [handoff](reports/CIFAR10_RUN_HANDOFF.md). Đoạn bên dưới mô tả baseline tháng 11.

> Cập nhật 22/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS; gói IP `npu_zynq:1.1` đã đóng gói lại với RTL v2. [Trạng thái và nguồn hiện hành](PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

| Mục đích | Tài liệu hiện hành |
|---|---|
| CIFAR-10 integration and remaining board work | [Phase E](p3/10_integration/E_SUMMARY.md) · [Final implementation](p3/10_integration/VIVADO_FINAL.md) · [Handoff](reports/CIFAR10_RUN_HANDOFF.md) |
| Window generator: specification and recorded gates | [Specification](p3/08_window_gen/SPEC.md) · [Gate B](p3/08_window_gen/GATE_B_DECISIONS.md) · [Gate 4](p3/08_window_gen/GATE4_DECISIONS.md) |
| Pool/pack: specification and qualification | [Specification](p3/09_pool_pack/SPEC.md) · [System qualification](p3/09_pool_pack/reports/C_SYSQUAL.md) |
| Explore recorded PE operations and waveforms offline | [Systolic trace viewer](demos/systolic_viewer/README.md) |
| Trạng thái project và các gate còn mở | [Báo cáo trạng thái](PROJECT_STATUS_REPORT.md) |
| Kết quả MNIST và selftest trên ZedBoard | [Đánh giá board](fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) |
| Mở app, chạy lại và kiểm tra benchmark | [Hướng dẫn demo](demos/README.md) |
| Kiến trúc, datapath, DMA, CSR và recovery | [Kiến trúc và flow](reports/architecture/ARCHITECTURE_AND_FLOW.md) |
| **Đặc tả kiến trúc (bản duy nhất)** | [NPU_IP_HAS_v1.0](reports/do_an_npu/NPU_IP_HAS_v1.0.md) — [Word](reports/do_an_npu/NPU_IP_HAS_v1.0.docx), [PDF](reports/do_an_npu/NPU_IP_HAS_v1.0.pdf) |
| Báo cáo đồ án tiếng Việt, phụ lục số liệu, nguồn | [Bộ tài liệu đồ án](reports/do_an_npu/README.md) |
| Gói IP RTL và cách tích hợp | [Integration guide](ip_package/npu_v1.0/INTEGRATION_GUIDE.md) |
| ZedBoard 100 MHz, bitstream và firmware | [ZedBoard](fpga/zedboard/README.md) |
| ASIC Nangate45 và giới hạn sign-off | [ASIC status](asic/reports/STATUS.md) |

## Các tài liệu tên V0/R0/R1 còn lại

V0 là phiên bản sản phẩm GEMM INT8; P0–P4 là các giai đoạn đặc tả, mô hình và RTL.
Chúng mô tả các tầng khác nhau, không phải các phiên bản thay thế của cùng báo cáo.
Một số file trong `p1/*/archive` và `p2/*/archive` được test hoặc manifest SHA256
sử dụng. Các nguồn trong manifest HAS cũng cần giữ để kiểm tra Word/PDF đã xuất.
Đó là đầu vào/bằng chứng, không phải tài liệu cần đọc khi bắt đầu project.

Từ 22/11/2026 chỉ còn một bản đặc tả kiến trúc: `reports/do_an_npu/NPU_IP_HAS_v1.0` (md/docx/pdf).
Nội dung đặc tả tiếng Anh và bản xuất `NPU_HAS_v0.2` đã hợp nhất vào đó. Benchmark ngày 15/11 là thí nghiệm
IRQ/base/fast riêng; bộ MNIST mới dùng polling. Không trộn hai bộ số liệu.

## Đã dọn

Đã xóa 14 bản trùng/backup/export lỗi thời. Đường dẫn, hash và dung lượng trước
khi xóa lưu trong [nhật ký dọn tài liệu](reports/DOCUMENT_CLEANUP.json).
Các record thực thi, model, RTL và dữ liệu benchmark hiện hành được giữ nguyên.
