# CPU CVA6 so với CPU + NPU

Đo RTL CVA6/Cheshire thực, clock mô hình 100 MHz. Không phải số đo trên bo.

B là trọng số tĩnh, prepack offline. NPU tính cả pack A, HAL/CSR, DMA, compute, polling và unpack C.
CPU dùng GEMM C scalar GCC -O2, cache bật. Mỗi mẫu boot mới; kiểm golden nằm ngoài vùng đo.

| M × N × K | CPU cycles | CPU+NPU cycles | Tăng tốc | Pack A | NPU + driver | Unpack |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 8 × 64 | 7,942 | 17,616 | 0.451× | 7,020 | 9,411 | 1,185 |
| 8 × 8 × 64 | 52,456 | 25,915 | 2.024× | 9,863 | 9,411 | 6,641 |
| 13 × 10 × 65 | 106,380 | 53,836 | 1.976× | 27,660 | 13,045 | 13,131 |
| 16 × 16 × 128 | 386,631 | 81,548 | 4.741× | 43,206 | 13,293 | 25,049 |
| 32 × 32 × 128 | 1,533,917 | 244,641 | 6.270× | 119,627 | 26,871 | 98,143 |

2 lần/mode/case, bit-exact với golden Python độc lập. Speedup = CPU cycles / CPU+NPU cycles.
1 cycle = 10 ns tại clock giả định. So sánh này dành cho GEMM; chưa phải speedup toàn mạng MLP/CNN.
NPU dùng polling nên số lệnh CPU chưa đại diện cho CPU offload bằng IRQ/WFI. Khởi động firmware và prepack trọng số không nằm trong vùng đo; cache chưa được làm nóng trước phép đo.
