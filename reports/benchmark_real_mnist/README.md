# Demo MNIST dữ liệu thật — cập nhật 19/11/2026

> Cập nhật 21/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. [Trạng thái và nguồn hiện hành](../../PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

Mỗi chữ số 0–9 lấy ảnh đầu tiên trong subset có sẵn, không lọc theo dự đoán hoặc tốc độ.
MLP/CNN chạy 3 fresh boot/mode/ảnh: 120 boot inference, cộng 24 boot cho 4 GEMM.
CPU và NPU khớp golden bit-for-bit. Đây là cycle RTL CVA6/Cheshire tại clock mô hình
100 MHz, không phải phép đo board. CPU dùng scalar C GCC `-O2`; trọng số nạp trước,
dynamic packing, DMA, polling, unpack và các toán tử CPU nằm trong thời gian toàn mạng.

| Model | Khoảng speedup toàn mạng (median 3 lần) | Accuracy trên 10 ảnh |
|---|---:|---:|
| MLP | 2.1940–2.1944× | 9/10 |
| CNN | 1.1339–1.1340× | 8/10 |

Accuracy 10 ảnh và kết quả 100 ảnh/model trong báo cáo trạng thái project là hai tập đánh giá khác nhau.
PASS số học không đồng nghĩa dự đoán luôn đúng nhãn. FC nhỏ có thể chậm hơn trên NPU.
10 test app, 2 test giả ảnh/trọng số (kể cả cập nhật checksum), audit không nạp đáp án
và kiểm tra phụ thuộc trọng số đã PASS.
Xem [kết quả từng ảnh](../../demos/mnist_app/benchmarks/20261118_164611/RESULTS.md) và [cách chạy](../../demos/README.md).
Benchmark 15/11 lịch sử giữ phạm vi HAL submit→ISR và base/fast riêng;
không ghép với phép đo polling của app để suy ra mức tăng tốc R1/R2.


## GEMM từ activation và trọng số thật

Các operand lấy từ ảnh chữ số 0 trong bộ demo; CNN dùng im2col/activation
được golden model tính từ cùng ảnh. Mỗi dòng là median 3 lần/mode.

| Lớp | M × N × K | CPU cycle | CPU+NPU cycle | Speedup |
|---|---|---:|---:|---:|
| mlp_fc1 | 1 × 100 × 784 | 1,004,448 | 491,132 | 2.045× |
| mlp_fc2 | 1 × 10 × 100 | 13,937 | 27,287 | 0.511× |
| cnn_conv | 676 × 8 × 9 | 985,191 | 720,042 | 1.368× |
| cnn_fc | 1 × 10 × 1352 | 166,747 | 191,729 | 0.870× |

Speedup = CPU cycle / CPU+NPU cycle; nhỏ hơn 1 nghĩa là NPU chậm hơn CPU.
Pha NPU+driver gồm HAL/CSR, DMA, compute và polling, không phải compute thuần.
Min/max và từng lần đo lưu trong JSON. 1 ms tương ứng 100.000 cycle ở 100 MHz.

## Nguồn dữ liệu và bằng chứng

Ảnh/model INT8 từ `p3/04_trained_workloads/artifacts`, model huấn luyện bằng
60.000 ảnh MNIST, calibration chỉ dùng dữ liệu train. Provenance lưu URL, SHA256
dataset và chỉ số ảnh test gốc. Không huấn luyện lại hoặc tạo ảnh ngẫu nhiên cho bảng này.
Checker tái tạo cả bốn cặp operand từ ảnh/model gốc; checksum tự sửa không đủ để qua kiểm tra.
Audit chạy không nạp golden vào firmware, cố ý làm sai golden, thay trọng số NPU
và từ chối simulator chưa được xác minh. Mọi tensor/logit phải khớp golden độc lập.

- [Kết quả mạng](../../demos/mnist_app/benchmarks/20261118_164611/summary.json)
- [Kết quả GEMM](../../demos/mnist_app/benchmarks/20261118_164611/gemm/results.json)
- [Kiểm chứng app](../../demos/mnist_app/APP_VALIDATION.json)
- [Audit độc lập](../../demos/mnist_app/audit_20261118_234140/AUDIT.json)
- [Hai test chống giả dữ liệu](../../demos/npu_speedup/REAL_DATA_TESTS.json)

[Danh sách record và SHA256](../DOCUMENTATION_SOURCES.json). Ngày thư mục là UTC; đợt chạy đi qua nửa đêm 18–19/11 tại Asia/Bangkok.
