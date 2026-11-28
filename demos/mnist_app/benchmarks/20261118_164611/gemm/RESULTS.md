# CPU CVA6 so với CPU + NPU

Đo RTL CVA6/Cheshire thực, clock mô hình 100 MHz. Không phải số đo trên bo.

B là trọng số tĩnh, prepack offline. NPU tính cả pack A, HAL/CSR, DMA, compute, polling và unpack C.
CPU dùng GEMM C scalar GCC -O2, cache bật. Mỗi mẫu boot mới; kiểm golden nằm ngoài vùng đo.

| M × N × K | CPU cycles | CPU+NPU cycles | Tăng tốc | Pack A | NPU + driver | Unpack |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 100 × 784 | 1,004,448 | 491,132 | 2.045× | 408,063 | 73,350 | 9,719 |
| 1 × 10 × 100 | 13,937 | 27,287 | 0.511× | 14,744 | 11,268 | 1,275 |
| 676 × 8 × 9 | 985,191 | 720,042 | 1.368× | 131,950 | 63,632 | 524,460 |
| 1 × 10 × 1352 | 166,747 | 191,729 | 0.870× | 164,926 | 25,528 | 1,275 |

3 lần/mode/case, bit-exact với golden Python độc lập. Speedup = CPU cycles / CPU+NPU cycles.
1 cycle = 10 ns tại clock giả định. So sánh này dành cho GEMM; chưa phải speedup toàn mạng MLP/CNN.
NPU dùng polling nên số lệnh CPU chưa đại diện cho CPU offload bằng IRQ/WFI. Khởi động firmware và prepack trọng số không nằm trong vùng đo; cache chưa được làm nóng trước phép đo.
