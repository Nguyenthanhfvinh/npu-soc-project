# Demo CPU CVA6 và CPU + NPU

**Luồng mới dùng dữ liệu MNIST thật:** xem [hướng dẫn chung](../README.md).
Chạy `..\mnist_app\run.cmd benchmark` để đo cả toàn mạng và 4 GEMM từ
activation/trọng số đã huấn luyện. Các ma trận sinh theo công thức trong
`run_benchmark.py` là kiểm tra tổng hợp. Kết quả 03/11 dưới đây là lịch sử;
checker sẽ từ chối nếu firmware hiện tại khác bản đã đo.

Số đo demo dưới đây giữ mốc 03/11 và phạm vi riêng. Benchmark R2 lịch sử
ngày 15/11 có fence tại ranh giới phase: [phương pháp và kết quả](../../reports/benchmark_20261111/README.md).
Không gộp hai bộ số đo thành một phép so sánh R1/R2.

Đã thiết lập và chạy trên máy ngày **03/11/2026**: benchmark firmware RISC-V
trên RTL CVA6/Cheshire thực và waveform NPU trong **QuestaSim 10.7c**.
NPU dùng nguyên core V0 hiện có: INT8 × INT8 → INT32, mảng 8×8 PE, DMA/CSR/IRQ.

## Kết quả đã đo

| GEMM M × N × K | CPU-only | CPU + NPU | CPU / NPU |
|---|---:|---:|---:|
| 1 × 8 × 64 | 7.942 cycle | 17.616 cycle | 0,451× |
| 8 × 8 × 64 | 52.456 cycle | 25.915 cycle | **2,024×** |
| 13 × 10 × 65 | 106.380 cycle | 53.836 cycle | **1,976×** |
| 16 × 16 × 128 | 386.631 cycle | 81.548 cycle | **4,741×** |
| 32 × 32 × 128 | 1.533.917 cycle | 244.641 cycle | **6,270×** |

Đã chạy 2 lần cho mỗi mode/case: **20 boot CPU**, kết quả bit-exact với golden
Python độc lập và cycle lặp lại khớp. Với clock mô hình 100 MHz, ca lớn nhất
tương ứng **15,339 ms → 2,446 ms**. Ca nhỏ chậm hơn vì chi phí gọi NPU;
tile đầy và nhiều phép MAC tận dụng tốt hơn 64 PE.

Số đo CPU+NPU **đã gồm pack A, HAL/CSR, DMA, compute, polling và unpack C**.
Trọng số B tĩnh được prepack offline, như pipeline inference hiện có. CPU-only
dùng GEMM C scalar GCC `-O2`, cache bật, dữ liệu logical giống nhau. Mỗi mẫu
boot mới; không đưa khởi tạo HAL, xuất kết quả và so golden vào thời gian đo.
Không phải phép so sánh với CPU dùng thư viện GEMM tối ưu/SIMD. Đây là GEMM
trong mô phỏng RTL và mô hình DDR đã nêu, chưa phải speedup toàn mạng hoặc
thời gian đo trên FPGA. Các pha riêng ở [RESULTS.md](results/RESULTS.md).

## Mở waveform ngay

Từ terminal tại `D:\Study\doan2\npu`:

```powershell
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd gui
```

Hoặc mở thư mục demo trong Explorer, gõ `cmd` vào thanh địa chỉ và chạy
`run.cmd gui`. Không cần thay đổi PowerShell ExecutionPolicy.

Questa tự compile RTL, chạy ca 8×8×64 rồi giữ cửa sổ waveform. Các nhóm đã thêm:

1. **Clock and result**: clock 10 ns, status, IRQ, `passed`.
2. **DMA and controller**: LOAD_A → LOAD_B → COMPUTE → COLLECT → STORE_C;
   tín hiệu AXI đọc/ghi.
3. **64 PEs computing in parallel**: accumulator PE(0,0), (0,1), (1,0), (7,7).
   Zoom đoạn `comp_active=1` để thấy dữ liệu chạy qua mảng systolic.
4. **Collect and store**: gom accumulator và ghi C về bộ nhớ.

Transcript phải có `PASS: production NPU RTL ...`, `64 exact outputs`,
`reads=128 writes=32` và `PASS: NPU SVA failure count = 0`.
`passed` lên 1 và IRQ DONE bật. Ca này dùng memory AXI đơn giản để nhìn
datapath: **358 cycle** từ giao dịch START của testbench tới DONE; không dùng
số này thay cho latency firmware CVA6 trong bảng trên.

Wave đã tạo nằm tại `questa_build/npu_demo.wlf`. Để chạy lại trong cùng phiên,
gõ `restart -f` rồi `run -all` trong Transcript.

## Chạy lại phép so sánh

```powershell
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd benchmark
```

Lệnh dùng Ubuntu WSL, compiler `riscv64-unknown-elf-gcc` và simulator có sẵn
`/home/vinh/npu-tests/cheshire-boot-build/npu_cheshire`. Chạy mất vài phút;
ghi lại ELF, disassembly, fixture, counters, log và SHA256 trong `results/`.
Firmware benchmark riêng, không ghi đè firmware/bằng chứng regression cũ.

Các lệnh khác:

```powershell
# Compile và chạy Questa dạng batch
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd questa
# Kiểm hash, kết quả và phép tính speedup, không chạy lại CPU
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd check
# Chạy Questa, benchmark và kiểm kết quả
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd all
# Kiểm kết quả và chạy lại Questa, kiểm cả đường dẫn waveform/SVA
python .\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\verify_setup.py
```

Hai lần lặp dùng fresh boot và cùng thứ tự phép đo, không phải thống kê hiệu
năng phần cứng. Phần NPU+driver trong bảng chi tiết gồm submit tới HAL poll
xác nhận xong; không công bố riêng số đó thành thời gian compute thuần.

## Trạng thái dự án và giới hạn còn lại

[Review 30/10](../../reports/project_review_20261030/REVIEW.md) là bản trước
xử lý. [Hồ sơ cập nhật](../../reports/project_completion_20261030/STATUS.md)
đã ghi FPGA CUT=1 đạt timing 100 MHz và regression CPU đúng checkpoint PASS.
Benchmark demo này dùng simulator CVA6 baseline đã có, **không phải** mô phỏng
netlist post-route hay tái nghiệm thu checkpoint FPGA CUT=1.

Việc hoàn tất trên máy ở đây là chạy được NPU và chứng minh tăng tốc GEMM.
Boot/đo trên VCU118, qualification reset/DDR vật lý và các gate ASIC chính
thức còn thuộc [phần cần phần cứng/PDK](../../reports/project_completion_20261030/EXTERNAL_QUALIFICATION.md).
Chưa xuất/nạp bitstream hoặc thay đổi timing constraints trong đợt demo này.
