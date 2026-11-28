# P1 — Hardware Architecture Specification (HAS)

Đầu vào: [P0 baseline V0](../p0/requirements/NPU_SoC_P0_V0_BASELINE.md). V0 dùng GEMM INT8 × INT8 → raw INT32; bias, requantization và activation được xử lý trên CPU.

| Bước | Nội dung | Trạng thái |
|---|---|---|
| [P1-01](01_system_architecture/README.md) | SoC Architecture & Interface | Có HAS R0 và sơ đồ; chưa build hoặc simulation |
| [P1-02](02_pe_array_dataflow/README.md) | PE, MAC, Systolic Array & Dataflow | Có HAS R1; 19/19 test Python pass ở chế độ thường và -O |
| [P1-03](03_scratchpad_dma/README.md) | Scratchpad Memory & DMA Architecture | R1 — Python verified (29/29 tests; AXI/RTL pending) |
| [P1-04](04_control_csr_integration/README.md) | Control, CSR, Interrupt & System Integration | Có HAS R1; 28 unit + 11 integration test pass ở chế độ thường và -O |
| [P1-05](05_performance_has_review/README.md) | Performance Analysis & HAS Review | Có review R1, 7 workload; 15 test pass ở chế độ thường và -O; chưa sign-off phần cứng |

P1-02 đã có model output-stationary với validation INT8, K≤4096, multi-output tiling và giữ accumulator qua K chunk. Xem [báo cáo sửa R1](02_pe_array_dataflow/REVIEW_FIXES_R1.md) và [HAS R1](02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md).

P1-03 R1 đã có valid-mask M/N/K, packed DDR layout và scoreboard đọc/ghi theo địa chỉ; 29 test pass ở chế độ thường và -O, cùng 32 ca đối chiếu P1-02. Xem [HAS R1](03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) và [báo cáo sửa R1](03_scratchpad_dma/REVIEW_FIXES_R1.md).

P1-04 R1 đã có CSR/FSM/IRQ và bridge dùng action thực tế của controller để điều khiển DDR từng bước. Shape CNN M=676,N=8,K=9 được chấp nhận; các test mutation, lỗi và reset đều pass ở mức mô hình hành vi. Xem [HAS R1](04_control_csr_integration/P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md) và [báo cáo sửa R1](04_control_csr_integration/REVIEW_FIXES_R1.md).

P1-05 R1 đã có [review HAS và phân tích hiệu năng](05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md), CSV/JSON cho 7 workload và 15 test đối chiếu các mô hình trước. MLP/CNN có số cộng các stage NPU, chưa gồm CPU fallback hoặc chi phí bus thực tế.

[P2-01 — register ABI và interfaces](../p2/01_register_abi_interfaces/README.md) đã được triển khai ở mức MAS/Python: ABI 1.0, 25 thanh ghi, schema JSON/C header và 28 test Python/C pass thường và `-O`. [P2-02 R1 — timing compute/feeder và SRAM](../p2/02_compute_timing_feeder/README.md) đã nối mô hình từng cạnh CE với controller P2-01 và DDR tham chiếu; 38 test pass ở cả hai chế độ, không skip. [P2-03 R1 — AXI DMA](../p2/03_axi_dma/README.md) đã nối toàn chuỗi GEMM qua AXI model, sửa AW/W độc lập và checker; 63 test pass mỗi chế độ. Bước tiếp theo là P2-04 — controller phần cứng và reset/drain. AXI/Regbus RTL, reset isolation, IRQ routing và full-system timing vẫn là các gate còn mở; chưa có bằng chứng sign-off P1 phần cứng hoặc FPGA validation. Checklist gốc được giữ ở [P1 → P2 handoff](05_performance_has_review/P2_HANDOFF_DECISIONS.md).
