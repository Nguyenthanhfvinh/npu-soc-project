# Trạng thái NPU SoC — 04/12/2026

## Current progress / Tiến trình hiện tại

Rà soát tài liệu ngày 04/12/2026 theo bản tích hợp đã xuất bản trên GitHub. Các kết quả dưới đây là **bằng chứng được lưu từ các lần chạy trước**; lần cập nhật tài liệu này không chạy lại simulator, synthesis, implementation hoặc board (**NOT_RUN**). Không có gate nào được tự phê duyệt.

| Workstream | Recorded evidence | Open work |
|---|---|---|
| CIFAR-10 integration | VGU, window generator and pool/pack integrated; lead decisions recorded in [Phase E](p3/10_integration/E_SUMMARY.md) | Nine complete cross-block scenarios remain NOT_RUN; reused and skipped runs are listed in [REGRESSION](p3/10_integration/REGRESSION.md) |
| Final FPGA route | Final 04 December entry in [VIVADO_FINAL](p3/10_integration/VIVADO_FINAL.md): PASS, 100 MHz, setup +0.170 ns, hold +0.024 ns, 22,999 Slice LUTs, 16,640 FFs, 4 RAMB36, 14 DSPs, DRC 0 | BIT/XSA/ps7_init hashes recorded; stage matching files before A2 |
| CIFAR-10 performance | [C_SYSQUAL](p3/09_pool_pack/reports/C_SYSQUAL.md) models 11.21 → 4.54 → 4.14 ms/image across successive configurations | Physical latency NOT_RUN; model estimates are not board measurements |
| Board preparation | [A2](p3/06_upgrade_profile/A2.md) and [integration plan](p3/10_integration/PLAN.md) define remaining work | Select 26/29/32 loads, resolve O5 (`pool2` timer attribution), reconcile scripts and digests, obtain Gate 5 and per-load authorization |
| Trace viewer | [Offline viewer](demos/systolic_viewer/README.md): recorded 3×3 and 8×8 baseline traces and scalar GEMM comparison | Source-hash checks require the pinned baseline; viewer validation NOT_RUN in this update |

**Điểm tiếp tục:** [CIFAR-10 handoff](reports/CIFAR10_RUN_HANDOFF.md). Final route và truy vấn endpoint đã hoàn thành theo phần cuối `VIVADO_FINAL.md`; các đoạn “deferred” trước đó trong báo cáo Phase E là lịch sử. Build block-design trên máy này phải do lead khởi chạy từ terminal thông thường theo ghi nhận trong báo cáo.

## Historical baseline / Baseline ngày 22/11/2026

Các số liệu và trạng thái PASS bên dưới giữ phạm vi chiến dịch tháng 11; không xác nhận lại RTL CIFAR-10 hiện tại.

Giới hạn nguồn khi rà soát 04/12: đường dẫn lịch sử `fpga/zedboard/sim/questa/build_run.log` bên dưới không có trong checkout này. Không thể kiểm chứng lại tuyên bố 132 assertion từ log đó trong lần rà soát này (**NOT_RUN**); tham chiếu gốc được giữ để truy tìm bằng chứng.

Ngày 22/11 đã chạy lại trên WSL các regression P2-05, P3-01, P3-02, P3-03, P3-04 và regression ZedBoard (đều PASS), đóng gói lại và validate IP Vivado. Không chạy lại board.

## Đã hoàn thành

Core GEMM INT8 8×8 output-stationary, INT32 accumulation, K_TILE=64; ping-pong scratchpad, AXI DMA 64-bit, CSR ABI 1.0, IRQ, isolation/recovery. CPU làm packing/im2col, bias, requantization, ReLU, pooling và argmax.

ZedBoard PS + PL đã chạy thật ở 100 MHz. Build 20/11: setup +0,533 ns, hold +0,035 ns, DRC 0; 12.744 LUT, 10.650 FF, 3 BRAM, 3 DSP. Có BIT/XSA/ELF.

| Model — 10.000 ảnh trên board | Accuracy | Parity CPU/NPU | CPU trung bình | NPU path trung bình | Speedup |
|---|---:|---:|---:|---:|---:|
| MLP | 97,45% (9.745) | 10.000/10.000 | 1.519,86 µs | 390,75 µs | 3,89× |
| CNN | 97,59% (9.759) | 10.000/10.000 | 904,03 µs | 654,25 µs | 1,38× |

Đã đếm lại CSV: 10.000 dòng, không mismatch. XSDB ghi 10 batch thành công. Backend board, turbo, PL 100 MHz; host transfer/wall time là phạm vi riêng.

Selftest board: 185 PASS, 0 FAIL, 43 SLVERR abort bắt đúng, 3 IRQ đúng kỳ vọng. Bao gồm MMIO/job lỗi, BUSY/DONE, reset giữa job, isolation/recovery, shape biên/ngẫu nhiên và toán hạng cực trị.

## Nguồn kiểm chứng

- [Build FPGA](fpga/zedboard/reports/soc_100mhz/implementation.json).
- [MNIST summary](fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json), [CSV](fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv), [XSDB](fpga/zedboard/reports/board_run/demo_20261120_144217_board/xsdb_demo.log).
- [Selftest UART](fpga/zedboard/reports/board_run/selftest_20261120_162450/uart.log), [XSDB](fpga/zedboard/reports/board_run/selftest_20261120_162450/xsdb.log), [hash artifact](fpga/zedboard/reports/board_run/selftest_20261120_162450/summary.json). SHA256 bitstream hiện có khớp record board.
- [Questa](fpga/zedboard/sim/questa/build_run.log): 132 assertion, 0 fail, không X/Z trong 4.376 chu kỳ.
- [RTL](p4/reports/verification.json), [HAL](p4/platform_integration/reports/verification.json), [CPU RTL](reports/soc_boot_20261018/verification.json): PASS theo phạm vi record.
- Chạy lại 22/11 trên WSL, `--check` PASS: [P2-05](p2/05_soc_integration_verification/reports/regression.json), [P3-01](p3/01_golden_model_vectors/reports/verification.json), [P3-02](p3/02_quantized_mlp_cnn/reports/verification.json), [P3-03](p3/03_systemc_tlm_vp/reports/verification.json), [P3-04](p3/04_trained_workloads/reports/verification.json) (MNIST 99/100, 97/100, ba backend bit-exact), [ZedBoard regression](fpga/zedboard/reports/verification.json).
- [IP `npu_zynq:1.1`](ip_package/npu_zynq_v1.1/validation/validation.json): đóng gói lại RTL v2, dựng SoC từ IP Catalog đạt +0,533/+0,035 ns, 12 744 LUT, DRC 0; `package_ip.py --check` PASS.
- Driver ZedBoard có timeout 2 s ở chế độ IRQ từ 22/11 (Global Timer PPI 27 đánh thức WFI, trả `-110`; selftest G9 có ca mất ngắt), kiểm bằng biên dịch `-Werror` và regression mô phỏng.

## Còn mở

- Isolation trên ZedBoard chỉ xác nhận biên AXI/HP0 idle: `ddr_fence_ack_i` lấy từ `bnd_idle_w`, `ddr_idle_i`=1, `ddr_commit_i`=0. Chưa có bằng chứng mọi lệnh ghi cũ đã hoàn tất trong DDR (ADR-003).
- ASIC Nangate45 có synthesis, gate simulation, P&R, SPEF, GDS, DRC và EQY/PDR. Typical đạt; slow setup −5,910 ns và fast hold −0,0384 ns còn mở. Chưa có SRAM macro/foundry sign-off, LVS, DFT/ATPG, IR/EM, power workload. [ASIC status](asic/reports/STATUS.md).
- VCU118 được nhắc trong tài liệu lịch sử nhưng thư mục fpga/vcu118 không có trong workspace hiện tại; chưa xác minh artifact.
- Cần qualification CDC/RDC/reset, độ bền dài hạn và đồng bộ bản xuất tài liệu. Kiểm thử hữu hạn không bao phủ mọi chuỗi giao dịch.

Prototype FPGA và demo MNIST đã có bằng chứng chạy thật. Theo record ngày 22/11, các suite P2–P4 và ZedBoard đều PASS khi `--check`; IP `npu_zynq:1.1` khớp RTL v2 tại baseline đó. ASIC chưa sẵn sàng tapeout. Benchmark RTL CVA6 cũ có nền tảng và phạm vi đo riêng, không trộn với board ARM.
