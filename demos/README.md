# Demo tăng tốc NPU với dữ liệu thật

> Cập nhật 22/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS; gói IP `npu_zynq:1.1` đã đóng gói lại với RTL v2. [Trạng thái và nguồn hiện hành](../PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

Chạy từ thư mục gốc project, trên Windows + Ubuntu WSL:

```powershell
# Dựng simulator CVA6/Cheshire + NPU R2 từ nguồn hiện tại
.\demos\mnist_app\run.cmd build
# 10 ảnh thật (mỗi chữ số một ảnh), MLP + CNN, 3 lần/mode
# Sau đó đo riêng 4 GEMM dùng activation và trọng số thật
.\demos\mnist_app\run.cmd benchmark
# Kiểm tra lại bằng chứng mới nhất, không chạy lại inference
.\demos\mnist_app\run.cmd check
# Mở app tương tác: chọn ảnh/model, xem số đo hoặc đo ảnh mới
.\demos\mnist_app\run.cmd
```

Kết quả mới nằm tại `mnist_app/benchmarks/<UTC>/RESULTS.md` và `summary.json`.
`mnist_app/LATEST_BENCHMARK.txt` chỉ tới bộ kết quả hoàn tất mới nhất.
App tự tìm số đo khớp input/model/nguồn, không dùng lại cache đã lệch RTL.
Rebuild giữ simulator cũ trong `mnist_app/build_history/`.
Bộ đầy đủ gồm 120 boot inference và 24 boot GEMM, có thể mất hàng chục phút
do mô phỏng toàn SoC. Thời gian chờ trên PC không phải latency inference.

## Phép đo

- Ảnh MNIST thật và model INT8 có sẵn trong `p3/04_trained_workloads/artifacts`;
  có checksum dataset, chỉ số ảnh gốc và provenance huấn luyện. Không tải lại hoặc huấn luyện lại.
- Chọn ảnh đầu tiên có sẵn cho từng nhãn 0–9, không chọn theo dự đoán hay tốc độ.
- CPU baseline: scalar C GCC `-O2` trên CVA6, không phải Python trên PC.
- NPU: CPU đóng gói A, HAL/CSR, AXI DMA, systolic INT8, polling, unpack C;
  bias/requant/ReLU/pooling/argmax vẫn trên CPU và nằm trong thời gian toàn mạng.
- Trọng số logical và trọng số NPU prepack đều nạp trước vùng đo. Boot, GUI,
  tiền xử lý nét vẽ và so sánh golden nằm ngoài vùng đo.
- Cycle lấy từ lệnh `rdcycle` thực thi trên CPU RTL, có fence ở ranh giới.
  3 fresh boots/mode, báo cáo median, min/max và từng lần đo.
- `speedup = CPU cycles / CPU+NPU cycles`; nhỏ hơn 1 nghĩa là NPU chậm hơn.
  Thời gian ms quy đổi tại 100 MHz là latency mô phỏng, không phải đo trên board.

## Bằng chứng

Mỗi lần chạy lưu ELF, input, weights, output, log, hash và counter thực thi.
Toàn mạng kiểm tra 5 tensor với golden độc lập; GEMM so mọi phần tử INT32.
Đếm START, DMA và MAC tại PE để xác nhận NPU thật sự tính toán.
`FAIL`/`CANCELLED` không được trình bày như số đo thành công.

Benchmark GEMM ma trận sinh theo công thức vẫn có tại `npu_speedup`; đó là
kiểm tra tổng hợp, không gọi là dữ liệu MNIST thật. Các bảng lịch sử 03/11 và
15/11 giữ riêng, không thay cho bằng chứng R2 mới.

## Chạy chọn lọc trong WSL

```bash
python3 demos/mnist_app/benchmark_suite.py --digits 7 --repetitions 1
python3 demos/mnist_app/benchmark_suite.py --jobs 12
python3 demos/mnist_app/benchmark_suite.py --check demos/mnist_app/benchmarks/<UTC>/summary.json
python3 demos/npu_speedup/check_results.py --out demos/mnist_app/benchmarks/<UTC>/gemm
python3 demos/npu_speedup/test_real_data.py --out demos/mnist_app/benchmarks/<UTC>/gemm
```

Lệnh chọn lọc chỉ xác minh tập ảnh được chọn; không thay thế bộ mặc định 10 ảnh.
