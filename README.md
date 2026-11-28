# NPU SoC V0

NPU GEMM INT8 8×8, AXI DMA, ping-pong scratchpad, CSR, IRQ và isolation/recovery.

Cập nhật 21/11/2026: đã chạy ZedBoard 100 MHz; selftest 185/185 PASS. MNIST 10.000 ảnh: MLP 97,45%, CNN 97,59%, parity CPU/NPU 100%; speedup toàn mạng 3,89× / 1,38×.

Build 20/11: setup +0,533 ns, hold +0,035 ns, DRC 0. ASIC còn gate sign-off. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS.

- [Trạng thái và bằng chứng](PROJECT_STATUS_REPORT.md)
- [Mục lục tài liệu](DOCUMENTATION.md)
- [ZedBoard](fpga/zedboard/README.md)
- [Đặc tả kiến trúc NPU_IP_HAS_v1.0](reports/do_an_npu/NPU_IP_HAS_v1.0.md) ([PDF](reports/do_an_npu/NPU_IP_HAS_v1.0.pdf))
- [RTL](p4/README.md)
- [IP Vivado](ip_package/npu_zynq_v1.1/README.md)
- [ASIC](asic/reports/STATUS.md)
