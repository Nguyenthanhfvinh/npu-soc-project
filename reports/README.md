# Mục lục báo cáo NPU SoC V0

> Cập nhật 22/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS; gói IP `npu_zynq:1.1` đã đóng gói lại với RTL v2. [Trạng thái và nguồn hiện hành](../PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

Đọc theo thứ tự dưới đây để tách trạng thái hiện hành, nội dung dùng viết đồ án
và bằng chứng thực thi. Tên thư mục có ngày là mốc tạo milestone; thời gian chạy
thực tế lấy từ `started_utc`/`finished_utc` trong record, không suy từ tên thư mục.

## 1. Tài liệu nên mở trước

| Cần tìm | Tài liệu |
| --- | --- |
| App và benchmark MNIST thật, cập nhật 19/11: 144 boot, speedup toàn mạng/lớp, accuracy đúng tập ảnh | [Báo cáo dữ liệu thật](benchmark_real_mnist/README.md), [chạy demo](../demos/README.md) |
| Nguồn bản cập nhật 18/11, SHA-256 record R2 + ZedBoard 100 MHz | [DOCUMENTATION_SOURCES.json](DOCUMENTATION_SOURCES.json) |
| Triển khai ZedBoard Zynq-7020 PS + PL 100 MHz (`.bit`, `.xsa`, `.elf`) | [fpga/zedboard/README.md](../fpga/zedboard/README.md) |
| Bộ tài liệu đồ án NPU: thuyết minh, số liệu, nguồn và sơ đồ trong một thư mục | [do_an_npu/README.md](do_an_npu/README.md) |
| Đã làm tới đâu, còn gì mở | [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md) |
| Quá trình thực hiện, kiến trúc, quyết định và xử lý lỗi | [PROJECT_ENGINEERING_REPORT.md](PROJECT_ENGINEERING_REPORT.md) |
| Kiến trúc và flow chi tiết: packing, PE timing, DMA, CSR/IRQ, reset, ví dụ | [ARCHITECTURE_AND_FLOW.md](architecture/ARCHITECTURE_AND_FLOW.md) |
| Audit trước R2 (15/11 08:32 UTC), giữ hash báo cáo cũ | [PROJECT_STATUS_AUDIT.json](../PROJECT_STATUS_AUDIT.json) |
| Đặc tả kiến trúc HAS — bản duy nhất (tiếng Việt, đã gộp spec tiếng Anh) | [NPU_IP_HAS_v1.0](do_an_npu/NPU_IP_HAS_v1.0.md), [Word](do_an_npu/NPU_IP_HAS_v1.0.docx), [PDF](do_an_npu/NPU_IP_HAS_v1.0.pdf) |
| Gói IP, adapter APB/AXI4-Lite, khối R2 và testbench | [INTEGRATION_GUIDE.md](../ip_package/npu_v1.0/INTEGRATION_GUIDE.md) |

## 2. Bằng chứng hiện hành theo loại

| Loại bằng chứng | Record / báo cáo |
| --- | --- |
| ASIC Nangate45: route, extracted timing, GDS và DRC sau sửa antenna | [ASIC status](../asic/reports/STATUS.md), [antenna](../asic/reports/ANTENNA_FINDINGS.md) |
| Tổng hợp CSR/ABI/latency/timing hiện hành | [CSR gate](csr_width_20261021/verification.json) |
| Setup/hold, utilization và constraint Vivado | [TIMING_REPORT.md](csr_width_20261021/TIMING_REPORT.md) |
| Directed boundary, random và regression sau sửa RTL | [Validation report](csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md) |
| Tương đương tổ hợp qua proof thành phần | [Composed equivalence](csr_width_20261021/composed_verification.json) |
| Regression RTL/SVA generic | [P4 record](../p4/reports/verification.json) |
| HAL → wrapper/PLIC/SRAM RTL | [HAL/RTL record](../p4/platform_integration/reports/verification.json) |
| Firmware RV64 thực thi trên CVA6/Cheshire RTL | [CPU/RTL record](soc_boot_20261018/verification.json) |
| Cycle và bus occupancy trong mô phỏng | [metrics.json](soc_boot_20261018/metrics.json) |
| CPU-only so với NPU trên CVA6/Cheshire RTL (đo lại 15/11/2026, mốc đo có fence) | [Benchmark](benchmark_20261111/README.md) |
| Trained MNIST/backend parity và provenance | [P3-04](../p3/04_trained_workloads/README.md) |
| P0/P1 chạy lại có metadata | [Structured cleanup record](technical_cleanup_20261018/p0_p1_regression.json) |
| Build FPGA toàn SoC Zynq-7020 PS + PL 100 MHz (ZedBoard) | [ZedBoard build](../fpga/zedboard/README.md), [SoC record](../fpga/zedboard/reports/soc_100mhz/implementation.json), [verification](../fpga/zedboard/reports/verification.json) |

Các `normal.json`/`optimized.json` và log mà record dẫn tới là kết quả thực thi;
`freshness/` ghi lần kiểm `--check`. Không cộng chúng thành các lần test mới.
Yosys cell estimate và Vivado routed utilization là hai flow riêng.

Nguồn hình dùng cho chương kiến trúc:
[SoC](architecture/diagrams/01_soc_architecture.mmd),
[datapath](architecture/diagrams/02_npu_datapath.mmd),
[job sequence](architecture/diagrams/03_job_sequence.mmd),
[fault/recovery](architecture/diagrams/04_fault_recovery.mmd).
Nội dung hình trong tài liệu flow được kiểm khớp với các file Mermaid này.

## 3. Quy tắc lưu report

Chỉ giữ bản hiện hành. Không tạo `before`, bản sao audit hoặc snapshot report
mỗi lần biên tập. Các record JSON, log thực thi đang dùng để xác nhận PASS,
checkpoint routed và đầu vào kiểm thử tương đương vẫn là bằng chứng cần thiết.

- `architecture/`: kiến trúc, nguyên lý hoạt động và sơ đồ Mermaid.
- `csr_width_20261021/`: bằng chứng tương đương CSR, kiểm tra freshness và routed timing hiện hành.
- `soc_boot_20261018/`: log boot CVA6/Cheshire, firmware, kết quả normal/-O và proof DDR/reset hiện hành.
- `technical_cleanup_20261018/p0_p1_regression.json`: record thực thi P0/P1 hiện hành.
- [Đầu vào kiểm thử tương đương](../tools/csr_width/reference/README.md): RTL gốc và kết quả kỳ vọng cố định, không phải bản sao report.

Hai đường dẫn snapshot còn được tài liệu package tham chiếu chỉ chứa chuyển
hướng đến record hiện hành; không giữ dữ liệu report cũ.

## 4. Phạm vi cập nhật tài liệu 18/11/2026

Bản tổng hợp hiện tại lấy số từ [PROJECT_STATUS_REPORT.md](../PROJECT_STATUS_REPORT.md)
và danh sách record có hash trong [DOCUMENTATION_SOURCES.json](DOCUMENTATION_SOURCES.json)
(bao gồm cả các record OOC/SoC/regression 100 MHz của nhánh [fpga/zedboard](../fpga/zedboard/README.md)).
P0–P3 HAS/MAS, approved contract và các reference model giữ đúng baseline đã được
kiểm chứng; không thay mô hình tuần tự bằng cycle đo R2. Các mục archive, R1,
review và worklog giữ mốc lịch sử. Tài liệu tổng quan, kiến trúc hiện tại, bộ đồ án,
đặc tả tiếng Anh, hướng dẫn IP và tóm tắt thực thi đã được đồng bộ hoặc ghi rõ
kết quả nào đã được thay thế. Không sửa timestamp/log thực thi để cập nhật tài liệu.

Sinh lại bảng trạng thái sau khi các verifier hoàn tất:

```powershell
python tools/update_documentation.py
python reports/do_an_npu/build_has.py
powershell -NoProfile -File reports/do_an_npu/export_has_pdf.ps1
python reports/do_an_npu/build_has.py --finalize
python reports/do_an_npu/build_has.py --check
```

Từ 22/11/2026 chỉ còn một bản đặc tả: NPU_IP_HAS_v1.0 (revision "1.0, hợp nhất" ngày 22/11, PDF 68 trang, 23 hình).
Nội dung đặc tả tiếng Anh và bản xuất `NPU_HAS_v0.2` đã được hợp nhất vào [NPU_IP_HAS_v1.0](do_an_npu/NPU_IP_HAS_v1.0.md).
Audit JSON trước R2 vẫn là hồ sơ của bản xuất bản cũ; bản cập nhật tài liệu không
biến hash audit cũ thành một gate PASS mới.
