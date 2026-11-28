# CPU CVA6 so với CPU + NPU

Đo RTL CVA6/Cheshire thực, clock mô hình 100 MHz. Không phải số đo trên bo.

B là trọng số tĩnh, prepack offline. NPU tính cả pack A, HAL/CSR, DMA, compute, polling và unpack C.
CPU dùng GEMM C scalar GCC -O2, cache bật. Mỗi mẫu boot mới; kiểm golden nằm ngoài vùng đo.

| M × N × K | CPU cycles | CPU+NPU cycles | Tăng tốc | Pack A | NPU + driver | Unpack |
|---|---:|---:|---:|---:|---:|---:|
| 676 × 8 × 9 | 985,191 | 720,042 | 1.368× | 131,950 | 63,632 | 524,460 |

1 lần/mode/case, bit-exact với golden Python độc lập. Speedup = CPU cycles / CPU+NPU cycles.
1 cycle = 10 ns tại clock giả định. So sánh này dành cho GEMM; chưa phải speedup toàn mạng MLP/CNN.
NPU dùng polling nên số lệnh CPU chưa đại diện cho CPU offload bằng IRQ/WFI. Khởi động firmware và prepack trọng số không nằm trong vùng đo; cache chưa được làm nóng trước phép đo.
