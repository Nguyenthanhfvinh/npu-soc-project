# Danh mục nguồn và truy vết nhận định

> Kết quả ZedBoard hiện hành (20/11/2026): 185/185 selftest và đủ 10.000 ảnh MNIST. Xem [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md) và [trạng thái nghiệm thu](../../PROJECT_STATUS_REPORT.md). Các mục CVA6/VCU118 mô tả phạm vi lịch sử.

Mốc cập nhật: **18/11/2026**; nguồn nền tảng được rà soát từ 28/10. Mã trong ngoặc vuông ở bản thuyết minh chỉ đến
tài liệu **gốc** dưới đây. `README`/HAS/MAS mô tả hợp đồng và quá trình;
RTL chứng minh cấu trúc đã cài; JSON/log/checkpoint mới là record thực thi.
Không dùng một tài liệu kiến trúc để chứng minh phép đo vật lý.

## A. Hợp đồng, kiến trúc và phần mềm

| Mã | Nguồn gốc | Điều có thể dẫn |
| --- | --- | --- |
| N1 | [P0 V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) | Mục tiêu, INT8→INT32, CPU fallback, 14 yêu cầu và các giới hạn phạm vi |
| N2 | [P1-01 kiến trúc SoC](../../p1/01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md) | Bản HAS và sơ đồ kết nối logic |
| N3 | [P2-05 MAS](../../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md), [quyết định tích hợp](../../p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md) | Ranh giới module, lựa chọn platform và gate xác minh |
| N4 | [P2-01 ABI](../../p2/01_register_abi_interfaces/README.md), [C header](../../p2/01_register_abi_interfaces/include/npu_csr.h) | 25 thanh ghi, offset, bit/status/error và giới hạn job |
| N5 | [Tài liệu kiến trúc/flow](../architecture/ARCHITECTURE_AND_FLOW.md), [P1-02 PE](../../p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md), [P1-03 scratchpad/DMA](../../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) | Skew, tile/chunk, packing, memory và nguyên lý các stage |
| N6 | [Báo cáo kỹ thuật](../PROJECT_ENGINEERING_REPORT.md) | Quá trình triển khai, vấn đề/sửa lỗi, môi trường và giới hạn |
| N7 | [Cheshire profile/HAL](../../platform/cheshire_v0/README.md), [HAL C](../../platform/cheshire_v0/npu_hal.c), [boot suite](../../p4/soc_boot/README.md) | MMIO, cache carve-out, IRQ, firmware và scope boot simulation |
| N8 | [Quantized MLP/CNN contract](../../p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md), [format tensor](../../p3/02_quantized_mlp_cnn/ARTIFACT_FORMAT.md) | Rounding, bias, CPU operators, graph và tensor checkpoints |
| N9 | [Trained MNIST](../../p3/04_trained_workloads/README.md), [training provenance](../../p3/04_trained_workloads/artifacts/training.json) | 60 000 train, 512 calibration, subset 100/model, graph và accuracy |
| N10 | [P3-01 golden](../../p3/01_golden_model_vectors/README.md), [báo cáo vector](../../p3/01_golden_model_vectors/P3_01_IMPLEMENTATION_REPORT.md) | Golden độc lập và 20 vector |
| N11 | [SystemC/TLM VP](../../p3/03_systemc_tlm_vp/README.md) | Functional transaction model, phạm vi loosely timed |
| N12 | [Nguồn pin platform](../../platform/cheshire_v0/profile.json), [provenance RAM model](../../p4/platform_integration/UNISIM_COMPAT.json) | Revision/IP được dùng; tránh nhận phần IP bên ngoài là thiết kế tự làm |

## B. RTL phải đối chiếu khi mô tả phần cứng

| Mã | File RTL | Nhận định trực tiếp |
| --- | --- | --- |
| R1 | [Top NPU](../../p4/rtl/npu_top.sv), [platform wrapper](../../p4/rtl/npu_platform_wrapper.sv), [SRAM macro](../../p4/rtl/npu_sram_macro.sv) | Kết nối các khối và 3 RAMB36E2 theo technology mapping |
| R2 | [Controller](../../p4/rtl/npu_controller.sv) | `IDLE/OFFER/OWNED/HOLD`, tile/chunk, stage kind, bytes và completion |
| R3 | [CSR](../../p4/rtl/npu_csr.sv) | Validation, snapshot, phase, IRQ W1C, address/range/cap |
| R4 | [PE](../../p4/rtl/npu_pe.sv), [array](../../p4/rtl/npu_array.sv), [skew](../../p4/rtl/npu_skew.sv), [compute](../../p4/rtl/npu_compute.sv), [collector](../../p4/rtl/npu_collector.sv) | Signed MAC, routing A/B, CE hold, accumulator và 32 write C |
| R5 | [AXI DMA](../../p4/rtl/npu_axi_dma.sv), [gasket](../../p4/rtl/npu_axi_isolation.sv), [commit fence](../../p4/rtl/npu_ddr_commit_fence.sv) | Burst, AW/W, hold, physical boundary contract |
| R6 | [Isolation guard](../../p4/rtl/npu_isolation_guard.sv), [queued DDR model](../../p4/soc_boot/npu_ddr_queued_target.sv), [reset supervisor](../../p4/soc_boot/npu_target_reset_supervisor.sv) | Recovery/ACK và đối tượng đã được mô phỏng |

## C. Bằng chứng thực thi và vật lý

| Mã | Record/nguồn | Phát biểu được phép |
| --- | --- | --- |
| E1 | [P4 generic verification](../../p4/reports/verification.json), [P4 README](../../p4/README.md) | 70 RTL executions/mode; 20 vector; 21 CSR request; normal/-O PASS, SVA enabled |
| E2 | [P3-03 VP verification](../../p3/03_systemc_tlm_vp/reports/verification.json) | SystemC/TLM LT functional, không phải AXI/RTL cycle proof |
| E3 | [P3-04 trained record](../../p3/04_trained_workloads/reports/verification.json), [summary](../../p3/04_trained_workloads/reports/EXECUTION_SUMMARY.md) | 99/100 MLP, 97/100 CNN trên subset và tensor parity |
| E4 | [HAL/RTL record](../../p4/platform_integration/reports/verification.json), [HAL suite README](../../p4/platform_integration/README.md) | 20 vector, 7 reject, 2 recovery, 200 network/400 GEMM, 3 RAMB36, proof cận 40 clock |
| E5 | [CVA6/Cheshire boot record](../soc_boot_20261018/verification.json), [boot README](../../p4/soc_boot/README.md) | 223 boot/mode, firmware RV64/PLIC/IRQ và trained inference trên RTL simulation |
| E6 | [Timing wrapper NPU](../csr_width_20261021/TIMING_REPORT.md), [gate JSON](../csr_width_20261021/verification.json) | Routed OOC 100 MHz, WNS/hold/DRC/utilization của wrapper |
| E7 | [CSR equivalence report](../csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md), [composed proof record](../csr_width_20261021/composed_verification.json) | Directed/random/exhaustive và proof thành phần; không suy thành formal proof toàn SoC |
| E8 | [Firmware metrics](../soc_boot_20261018/metrics.json) | Chu kỳ/bus trong mô phỏng tại giả định 100 MHz; chưa phải số bo |
| E9 | [FPGA work notes](../../fpga/vcu118/reports/WORK_IN_PROGRESS.md), [timing comparison](../../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md), [resume acceptance 30/10](../../fpga/vcu118/reports/closure_queue_resume_explore_20261030_acceptance.json) | R2 hiện tại đạt setup +0,066 ns, hold +0,011 ns ngày 16/11; các lượt tháng 10 là lịch sử |
| E10 | [CPU CUT=1 verification](../../fpga/vcu118/reports/queue_cut_soc/verification.json) | Corpus thường/-O PASS cho đúng closure_queue_locality_r2_20261116; không chuyển checkpoint, chưa nghiệm thu bo |
| E11 | [ASIC status](../../asic/reports/STATUS.md), [đợt xử lý 30/10](../project_completion_20261030/STATUS.md) | Phân biệt baseline học thuật, fresh rebuild, mapping proof/PVT và các gate chưa đóng |
| E12 | [CDC inspection](../../fpga/vcu118/reports/cdc_postphys_20261030_execution.json), [constraint review](../project_completion_20261030/CONSTRAINTS_REVIEW.md) | Endpoint MIG reset CDC-10 đã truy được; inspection không tạo waiver hoặc CDC/RDC PASS |
| E13 | [Benchmark R1/R2](../benchmark_20261111/README.md), [record](../benchmark_20261111/benchmark_results.json) | Mcycle mô phỏng, fence phase; CPU vô hướng, HAL→ISR, e2e image 0 |
| E14 | [R2 acceptance](../../fpga/vcu118/reports/closure_queue_locality_r2_verified_20261116_acceptance.json), [execution](../../fpga/vcu118/reports/closure_queue_locality_r2_verified_20261116_execution.json) | Timing và CPU gate đúng candidate; chưa board |
| E15 | [R2 OOC](../pingpong_20261115/vivado_r4/implementation.json), [EQY](../../asic/reports/eqy_equivalence.json), [PVT](../../asic/reports/pvt.json) | OOC +1,209 ns; 648/648 partition; SS/FF OPEN |
| E16 | [ZedBoard 100 MHz README](../../fpga/zedboard/README.md), [OOC 100 MHz](../../fpga/zedboard/reports/ooc_100mhz/implementation.json), [SoC PS+PL 100 MHz v2](../../fpga/zedboard/reports/soc_100mhz/implementation.json), [SoC v1](../../fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json), [đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md), [regression](../../fpga/zedboard/reports/verification.json), [khả thi baseline](../zedboard_feasibility/implementation.json) | Nâng từ 33,3 MHz (−12,075 ns @ 100 MHz) lên 100,0 MHz OOC (+0,561 ns) và toàn SoC Zynq-7020 PS+PL (v2 20/11: +0,533 ns, 12 744 LUT, 3 DSP48E1, 3 RAMB36E1; v1 18/11: +0,269 ns, 12 448 LUT); đã sinh `.bit`, `.xsa`, `.elf`, PASS parity và đã chạy board thật (selftest 185/185, MNIST 10 000 ảnh bit-exact) |
| E17 | [IP validation](../../ip_package/npu_zynq_v1.1/validation/validation.json), [README gói IP](../../ip_package/npu_zynq_v1.1/README.md), [driver](../../fpga/zedboard/sw/zedboard_npu_driver.c), [ZedBoard regression](../../fpga/zedboard/reports/verification.json), [P2-05](../../p2/05_soc_integration_verification/reports/regression.json), [P3-04](../../p3/04_trained_workloads/reports/verification.json) | Sửa lỗi 22/11/2026: IP `npu_zynq:1.1` đóng gói lại RTL v2 (+0,533/+0,035 ns, DRC 0); driver có timeout 2 s ở chế độ IRQ; P2-05, P3-01…P3-04 và regression ZedBoard chạy lại PASS |
| P1 | [Phụ lục tính toán của bộ tài liệu này](PHU_LUC_SO_LIEU.md) | T, Q, S, packed bytes và tỷ lệ vị trí PE suy ra từ hợp đồng/RTL |
| P2 | [P1-05 phân tích hiệu năng](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md) | Ước lượng lý tưởng và giả định của mô hình, không phải benchmark |

## D. Tài liệu ngoài cần ghi công trong luận văn

Các tài liệu dưới đây phục vụ phần nền tảng và ghi công. Chúng **không** là
bằng chứng rằng NPU V0 tương thích đầy đủ với framework hoặc có kết quả
FPGA. Link được đối chiếu với trang chính thức ngày 28/10/2026.

1. PULP Platform, [Cheshire Architecture](https://pulp-platform.github.io/cheshire/um/arch/): khả năng cấu hình CPU, AXI/Regbus và interrupt của SoC.
2. UC Berkeley, [Gemmini project](https://github.com/ucb-bar/gemmini): tham khảo chung về systolic array và scratchpad; không dùng RTL Gemmini trong NPU này.
3. ONNX, [MatMulInteger operator](https://onnx.ai/onnx/operators/onnx__MatMulInteger.html): kiểu toán tử INT8/UINT8 và output INT32; không suy ra V0 hỗ trợ toàn bộ ONNX.
4. Google AI Edge, [LiteRT INT8 quantization specification](https://developers.google.com/edge/litert/quantization/quantization_spec): tham khảo dạng dữ liệu/zero-point; V0 cố định zero-point 0 và profile riêng.
5. LeCun, Cortes và Burges, MNIST database; [mục dữ liệu MNIST trong TensorFlow Datasets](https://www.tensorflow.org/datasets/catalog/mnist) ghi tác giả và quy mô bộ dữ liệu. [P3-04 README](../../p3/04_trained_workloads/README.md) ghi archive pin, cách chọn subset và điều khoản attribution của bản phân phối thực dùng. Trang gốc của tác giả được dẫn trong P0 nhưng không truy cập được khi rà soát này.

Khi biên tập theo IEEE/APA, thay nhãn `[N1]`... bằng số mục tài liệu tham khảo
phù hợp mẫu trường. Trong bảng kết quả, ghi tên tool, constraint, mode, ngày
thực thi và scope ngay gần chỉ tiêu; không dẫn một README lịch sử thay record
JSON hiện hành. Trong lúc producer đang chạy, top-level status/audit có thể
chưa được chốt lại; đọc trạng thái từng execution ở `[E9]`–`[E12]` và hồ sơ
xử lý, không coi tài liệu lịch sử là acceptance của candidate mới.
