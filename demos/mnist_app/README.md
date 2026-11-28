# MNIST · NPU Lab

**Benchmark R2 với dữ liệu thật:** xem [hướng dẫn chung](../README.md).
Launcher nằm ngay trong project: `demos\mnist_app\run.cmd`.
Các lệnh `build`, `benchmark`, `check` lần lượt dựng lại simulator, đo 10 ảnh
MLP/CNN (3 lần/mode) cùng 4 GEMM thật, và kiểm tra kết quả mới nhất.
Simulator cũ được lưu trong `build_history`; cache lệch RTL bị từ chối.

App desktop chạy cục bộ trên Windows, dùng Python/Tkinter có sẵn. Không cần
pip, Internet hoặc board FPGA để chạy thử. Model lấy từ bộ MNIST INT8 đã
huấn luyện trong dự án; không huấn luyện lại khi mở app.

## Mở app

Nhấp đúp **`demos\mnist_app\run.cmd`**, hoặc từ terminal tại thư mục gốc project:

```powershell
.\demos\mnist_app\run.cmd
```

App mở với ảnh mẫu số 7, kết quả nhận dạng và số đo RTL đã thực thi cho đúng
ảnh/model đó. Các lần đo mới được lưu trong `runs/`; chỉ dùng lại khi input,
model, nguồn và artifact hash còn khớp. Dòng “Số đo đã lưu” có ngày giờ chạy.

## Chạy thử

1. Chọn **MLP** hoặc **CNN**.
2. Chọn số 0–9 rồi bấm **Ảnh mẫu / Mẫu kế**, hoặc bấm **Xóa** và dùng chuột
   vẽ một số lớn ở giữa khung. Có thể **Mở ảnh…** PNG, GIF, PGM hoặc PPM.
3. Bấm **Nhận dạng**. App chạy model INT8 tham chiếu trên CPU máy tính,
   hiển thị số dự đoán và ba logit lớn nhất. Logit là điểm INT32 thô,
   không phải xác suất hay độ tin cậy đã hiệu chuẩn.
4. Bấm **Đo CPU / NPU · RTL** để đo mới toàn mạng cho chính ảnh hiện tại.
   Mỗi lần có thể mất vài phút do phải mô phỏng CPU/phần cứng. App vẫn phản
   hồi; nút **Hủy đo** dừng công việc và giữ log. Đóng app cũng yêu cầu dừng
   phép đo đang chạy.
5. Dùng **Lưu JSON…** để xuất ảnh đầu vào, dự đoán và bằng chứng đo hiện có.
   Nếu chưa đo RTL, trường `rtl` trong báo cáo là `null`, không tạo số giả.

Ảnh mẫu dùng nguyên tensor đã có. Nét vẽ/ảnh nhập được thu về bounding box
20 pixel, căn giữa theo tâm khối lượng trong khung 28×28 rồi chuyển INT8
theo `pixel >> 1`. Model học trên MNIST nên nét viết tự do hoặc ảnh chụp
khác phân bố có thể bị nhận dạng sai.

## Ba loại thời gian được phân biệt

- **Tham chiếu INT8 trên PC**: thời gian chạy Python golden trên máy tính;
  chỉ để kiểm tra ảnh và model nhanh, không dùng làm baseline speedup NPU.
- **CPU CVA6 / CPU + NPU**: cycle `rdcycle` từ firmware RISC-V thực chạy
  trên RTL CVA6/Cheshire, quy đổi ở clock mô hình 100 MHz.
- **Thời gian chờ mô phỏng trên PC**: thời gian người dùng chờ compiler và
  simulator. Đây không phải latency của mạng trên FPGA.

Phép đo RTL chạy hai lần boot riêng với cùng input/model:

| Mode | GEMM | Các phần còn lại |
|---|---|---|
| CPU | C scalar GCC `-O2` trên CVA6 | CPU thực hiện toàn bộ |
| CPU + NPU | RTL NPU INT8 × INT8 → INT32 | CPU thực hiện im2col, bias, requant, ReLU, pooling và argmax |

Thời gian đo bao gồm toàn mạng từ tensor 28×28 đã chuẩn bị: im2col (CNN),
GEMM1, hậu xử lý, GEMM2, bias và argmax. Ở mode NPU, GEMM đã tính cả
pack A, HAL/CSR, DMA, polling và unpack C. Trọng số logical cho CPU và B đã
pack cho NPU đều được nạp trước, ngoài vùng đo. Khởi động, khởi tạo HAL,
vẽ/chuẩn hóa ảnh, golden comparisons và truyền file qua WSL không nằm trong
latency inference. Chưa đo công suất, thời gian trên board hoặc CPU dùng
thư viện GEMM/SIMD tối ưu.

Firmware xuất 5 tensor: raw lớp đầu, ReLU lớp đầu, đầu vào FC cuối, raw FC
cuối và logits. Backend so từng byte với golden độc lập, kiểm prediction,
counter và traffic NPU (CPU-only không được ghi qua NPU). Kết quả chỉ PASS
khi cả hai mode và cả 5 tensor đều khớp.

## Kết quả hiện tại — 18–19/11/2026

Ảnh mẫu số 7 (`validation_i8.bin`, index 70), full-network RTL:

| Model | CPU CVA6 | CPU + NPU | CPU / NPU |
|---|---:|---:|---:|
| MLP 784 → 100 → 10 | 1.051.196 cycle / 10,512 ms | 479.041 cycle / 4,790 ms | **2,194×** |
| CNN Conv3 valid 8 → ReLU → Pool2 → FC10 | 2.810.709 cycle / 28,107 ms | 2.478.650 cycle / 24,787 ms | **1,134×** |

Đây là median 3 lần/mode cho ảnh số 7. Bộ đầy đủ dùng 10 ảnh cố định, mỗi
chữ số một ảnh, gồm 120 boot inference và 24 boot GEMM, tất cả PASS số học.
Accuracy trên 10 ảnh là MLP 9/10, CNN 8/10; khác bộ đánh giá 100 ảnh của P3.
Xem [báo cáo tiếng Việt](../../reports/benchmark_real_mnist/README.md) và
[kết quả từng ảnh/lớp](benchmarks/20261118_164611/RESULTS.md).
Hai test ảnh/trọng số giả (kể cả cập nhật checksum), 10 test app và audit độc lập PASS.
Trường hợp CNN cho thấy phần xử lý CPU và truyền/đóng gói dữ liệu có thể
chiếm phần lớn tổng thời gian; không dùng số GEMM 6,27× để thay cho speedup
toàn mạng. App giữ nguyên cả kết quả NPU chậm hơn CPU nếu gặp trường hợp đó.

Các record hiện tại:

- [MLP sample 7](runs/validation_mlp/result.json)
- [CNN sample 7](runs/validation_cnn/result.json)
- [Kiểm luồng GUI → WSL → CPU/NPU → GUI và hủy đo](INTERACTIVE_VALIDATION.json)

## Môi trường và chẩn đoán

- Python 3.12 + Tk 8.6 trên Windows đã kiểm tra. Nhận dạng nhanh dùng Python
  standard library và model artifacts sẵn có.
- Đo RTL dùng Ubuntu WSL, `riscv64-unknown-elf-gcc` và simulator sạch tại
  `rtl_build/npu_cheshire` trong thư mục app. `rtl_build/manifest.json` gắn
  SHA256 binary với nguồn RTL, harness và snapshot đầu vào upstream.
- NPU RTL là core hiện có qua simulator CVA6 baseline; không phải mô phỏng
  netlist post-route CUT=1 hoặc đo board. Firmware app nằm riêng ở
  `firmware.c`, không ghi đè firmware regression cũ.
- Nếu lỗi, xem `app.log`, `runs/<lượt đo>/worker.log`, `compile.log`,
  `cpu.log`, `npu.log` và `result.json`. App vẫn có thể nhận dạng nhanh trên
  PC khi WSL không sẵn sàng.

```powershell
# Mở có console để xem lỗi Python
.\MO_APP_MNIST.cmd console
# Các test preprocessing, binding model, cache, ảnh PNG, export và trạng thái UI
.\MO_APP_MNIST.cmd test
# Kiểm lại một record RTL; không chạy lại simulation
python .\NPU_SoC_P0_Starter_Kit\demos\mnist_app\rtl_backend.py --check .\NPU_SoC_P0_Starter_Kit\demos\mnist_app\runs\validation_mlp\result.json
```

Nguồn model, provenance huấn luyện và giấy phép dữ liệu:
[P3-04 trained MNIST](../../p3/04_trained_workloads/README.md).
Subset MNIST của Yann LeCun và Corinna Cortes giữ attribution và điều khoản
CC BY-SA 3.0 như bộ dữ liệu gốc trong dự án.

## Xác minh đường RTL và chống nhận nhầm kết quả tham chiếu

Sau audit độc lập, app chỉ chấp nhận binary của clean build hiện hành.
Cache kiểm cả nguồn RTL NPU/SoC, binary simulator, ELF, dữ liệu đầu vào,
5 tensor, counter nhị phân và JSON thực thi. Những record trước khi siết
kiểm tra được giữ làm lịch sử; không cập nhật hash bằng tay để cho PASS.
Mở lại app sau khi cập nhật mã để dùng bộ kiểm tra mới.

Giao diện ghi rõ **Python tham chiếu trên PC** khi chỉ bấm Nhận dạng.
Sau phép đo/cached result đã xác minh, chữ số hiển thị lấy từ trường
prediction do firmware NPU xuất ra và nhãn đổi thành **Kết quả NPU RTL đã
xác minh**. Số MAC được đếm tại các PE RTL, không suy từ thời gian chờ UI.

MLP phải có đúng 79.400 MAC, CNN 62.192 MAC ở mode NPU; mode CPU phải có
0 MAC của NPU. Cả hai mode phải retire 6 lệnh rdcycle và 2 rdinstret.
Demo dùng polling nên không có ISR claim/complete; firmware xuất các trường
này bằng 0. Ranh giới đo vẫn là toàn mạng, trước bước so golden và export.

`LATEST_AUDIT.txt` trỏ tới bộ audit gồm chạy mới từ RTL, inference không nạp
golden vào CPU/NPU, cố ý làm sai golden, đổi riêng trọng số packed NPU và
thử đưa vào một simulator chưa được xác minh. Báo cáo kết luận và log từng
đối chứng được giữ bên cạnh mã app. Đây là bằng chứng thực thi mô phỏng có
phạm vi, không phải proof cho mọi input hoặc nghiệm thu bo FPGA.
