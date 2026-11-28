# Trạng thái NPU SoC V0 — P0 đến P4

Audit cập nhật lúc **2026-11-15T08:32:37.356806+00:00** (UTC; Bangkok = UTC+7).
Nguồn số liệu: [PROJECT_STATUS_AUDIT.json](PROJECT_STATUS_AUDIT.json).

**Đã chạy firmware RV64 trên mô phỏng RTL CVA6/Cheshire, điều khiển NPU và suy luận MLP/CNN.
Wrapper NPU đã đạt timing 100 MHz. Chưa có bitstream và chưa chạy trên board FPGA.**
Gate build toàn SoC VCU118: **PASS_ROUTED_TIMING_DRC**; phạm vi và bằng chứng ở mục 9.

Đọc theo nhu cầu:

- **Nắm tiến độ:** báo cáo này, mục 1–10.
- **Viết báo cáo đồ án:** [quá trình thiết kế, xử lý lỗi và dẫn chứng](reports/PROJECT_ENGINEERING_REPORT.md).
- **Hiểu kiến trúc/flow:** [packing, PE timing, DMA, CSR/IRQ và recovery](reports/architecture/ARCHITECTURE_AND_FLOW.md).
- **Tìm log/record:** [mục lục reports](reports/README.md).

Số nguyên trong bảng dùng khoảng trắng phân nhóm hàng nghìn; literal code/JSON giữ nguyên.
PASS luôn gắn với phạm vi kiểm chứng trong từng mục, không thay cho sign-off board.

## 1. Mục tiêu và hợp đồng V0

CVA6 điều khiển NPU qua CSR; NPU DMA dữ liệu và thực hiện GEMM. CPU làm packing,
im2col, bias, requantization, ReLU, pooling và argmax.

| Thành phần | Hợp đồng |
| --- | --- |
| Số học core | Signed INT8 × INT8 → raw signed INT32; zero-point = 0 |
| Compute | Array 8×8 output-stationary; K_TILE = 64; valid-K; giữ accumulator qua K chunk |
| Giới hạn | M≤1 024, N≤256, K≤4 096; action cap≤65 536 |
| Buffer | A 512 B, B 512 B, C 256 B; 64 accumulator INT32 |
| Giao tiếp | ABI 1.0/25 CSR; DMA 64-bit, căn 8 B, INCR, ≤16 beat, không qua 4 KiB; AW/W độc lập |

`T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
128×256×2 688 đạt đúng 65 536 action; K=2 689 sinh 67 072 nên bị loại.
Tổ hợp 1 024×256×4 096 sinh 794 624 action nên không hợp lệ.
Baseline: [P0 V0](p0/requirements/NPU_SoC_P0_V0_BASELINE.md),
[MAS toàn NPU](p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md).

## 2. Tiến độ theo giai đoạn

| Giai đoạn | Sản phẩm đã có | Mức xác nhận |
| --- | --- | --- |
| P0 | Reference/config raw-only V0, bỏ fused/K≤2 048 cũ | 20 test/mode, WSL chạy lại |
| P1-01 | Kiến trúc SoC, HAS, diagram, manifest | Tài liệu/hash; chưa là build SoC |
| P1-02 | Systolic math/reference R1 | 19 test/mode |
| P1-03 | Packing, planner, addressed DDR | 29 test + 32-shape crosscheck/mode |
| P1-04 | CSR/controller/DDR | 28 unit + 11 integration/mode |
| P1-05 | Cycle/traffic budget có giả định | 15 test/mode |
| P2-01/02/03 | ABI, compute timing và beat DMA | 28/38/63 test/mode |
| P2-04 | Live FSM/reset/isolation | 51 discovery = 42 unit + 9 INT; 5 crosscheck/mode |
| P2-05 | MAS, traceability và quyết định platform | 200 lượt test/mode; 9 active manifests |
| P3-01 | Golden và vector độc lập | 38 test; 20 vector; 23 live = 20 + 3 stall; 21 request/mode |
| P3-02 | Synthetic MLP/CNN, C11 CPU path | 43 test; 5 networks/10 GEMM/56 tensors mỗi mode |
| P3-03 | SystemC/TLM LT VP | 24 directed test Release và Debug+UBSan; normal/-O |
| P3-04 | Trained MNIST và backend parity | 100 ảnh/model; từng tensor/logit khớp, normal/-O |
| P4 | RTL, HAL, PLIC, SRAM macro, CVA6/Cheshire boot | RTL/HAL/CPU simulation PASS; wrapper route 100 MHz PASS |

Các suite có phạm vi chồng nhau; không cộng các hàng thành số yêu cầu/test độc lập.
P1-02/03/04 đã được chạy lại trên WSL với metadata, không chỉ dựa vào log text cũ.

## 3. Bằng chứng và tính toàn vẹn

Trạng thái audit: `SOC_CPU_RTL_PASS_VCU118_BUILD_INCOMPLETE`.

| Kiểm tra | Kết quả hiện hành |
| --- | --- |
| Active manifests P1-01…05, P2-01…04 | **9/9 khớp hash**, gồm P1-02 logs |
| Chuỗi freshness | **20/20 lệnh PASS**: 10 verifier × thường/-O |
| Hash mismatch / skip | **0 / 0** |
| Tương đương validation CSR | Directed, random, exhaustive và proof thành phần PASS |
| Cycle trước/sau thu hẹp CSR | 223 execution CPU/mode khớp mọi observable/cycle |
| Physical sign-off | **OPEN** |

[Structured P0/P1 audit](reports/technical_cleanup_20261018/p0_p1_regression.json)
và các record ở mục 4 lưu invocation, optimization, UTC, kết quả/skip và SHA-256.
Hash xác nhận toàn vẹn/tính mới local, không phải chữ ký hay bằng chứng phần cứng.
`--run` thực thi; `--check` kiểm freshness, không được tính là lượt test mới.

## 4. Record thực thi và thời gian

| Record | started_utc | finished_utc | Bằng chứng |
| --- | --- | --- | --- |
| P205 | 2026-11-15T08:16:38.674173+00:00 | 2026-11-15T08:16:51.722025+00:00 | [record](p2/05_soc_integration_verification/reports/regression.json) |
| P301 | 2026-11-15T08:16:34.182597+00:00 | 2026-11-15T08:17:27.211102+00:00 | [record](p3/01_golden_model_vectors/reports/verification.json) |
| P302 | 2026-11-15T08:16:33.291777+00:00 | 2026-11-15T08:20:17.257341+00:00 | [record](p3/02_quantized_mlp_cnn/reports/verification.json) |
| P303 | 2026-11-15T08:20:51.618000+00:00 | 2026-11-15T08:22:37.927372+00:00 | [record](p3/03_systemc_tlm_vp/reports/verification.json) |
| trained | 2026-10-18T11:12:24.834326+00:00 | 2026-10-18T11:17:56.234402+00:00 | [record](p3/04_trained_workloads/reports/verification.json) |
| RTL | 2026-10-21T13:12:01.337753+00:00 | 2026-10-21T13:13:01.787879+00:00 | [record](p4/reports/verification.json) |
| platform | 2026-10-18T15:59:18.779917+00:00 | 2026-10-18T15:59:19.316551+00:00 | [record](platform/cheshire_v0/reports/verification.json) |
| HAL_RTL | 2026-10-21T13:13:57.598998+00:00 | 2026-10-21T13:17:52.101161+00:00 | [record](p4/platform_integration/reports/verification.json) |
| CPU_RTL | 2026-10-21T13:24:53.705610+00:00 | 2026-10-21T14:45:39.759735+00:00 | [record](reports/soc_boot_20261018/verification.json) |
| VCU118_WRAPPER | 2026-11-15T08:23:45.736247+00:00 | 2026-11-15T08:32:36.867143+00:00 | [record](reports/csr_width_20261021/verification.json) |
| VCU118_SOC_BUILD | 2026-11-02T05:09:03.920043+00:00 | 2026-11-02T05:14:38.333231+00:00 | [record](fpga/vcu118/reports/verification.json) |

Thời gian giữ nguyên từ từng runner. P3-02 refresh P3-01/P2-05 nên các khoảng
thực thi có thể lồng nhau; không dùng chênh lệch hai `finished_utc` để tính runtime.
Record `platform` là host/cross-compile; bằng chứng CPU thực thi ở `CPU_RTL` riêng.
Record `VCU118_WRAPPER` là gate tổng hợp; giờ Vivado thực chạy nằm trong
[execution.json](reports/csr_width_20261021/vivado/execution.json).

## 5. Mạng mẫu và kết quả suy luận

| Mạng | Profile | Accuracy subset | Tensor/mode |
| --- | --- | ---: | ---: |
| MLP | 784→100→10 | 99/100 = 99% | 1 000 |
| CNN | 28×28×1 NHWC → Conv 3×3 valid, 8 kênh → ReLU → Pool 2×2 → FC 10 | 97/100 = 97% | 1 300 |

Huấn luyện trên 60 000 MNIST train examples, MLP 8 epochs/CNN 6 epochs;
calibration dùng 512 ảnh train. Evaluation chọn trước 100 ảnh test/model, 10/class.
Weights/scales pin trong [artifacts và provenance](p3/04_trained_workloads/README.md).

Golden, live GEMM+C11, SystemC+C11, HAL-driven RTL và firmware CVA6 đều có
bằng chứng tensor/logit parity trong suite tương ứng. Mỗi backend inference
chạy 200 networks/400 GEMM/2 300 tensor mỗi mode; không cộng thành số ảnh khác nhau.
Per-tensor, bias trước half-away requant, ReLU/pool ở CPU, final logits INT32.
Accuracy chỉ áp dụng subset; chưa phải toàn bộ 10 000 ảnh test hay kết quả FPGA.

## 6. Platform và firmware

| Thành phần | Cấu hình được chọn |
| --- | --- |
| NPU CSR / supervisor | `0x03010000` / `0x03011000` |
| DMA uncached | `[0x80400000,0x80800000)`; 4 MiB; HAL kiểm toàn span/overlap |
| AXI platform | Addr 48/data 64/master ID 2, fixed ID = 0; common 100 MHz |
| IRQ / timer | PLIC `0x04000000`, source 58, hart 0-M context 0; CLINT `0x02040000` |
| SRAM | A/B/C map vào 3 RAMB36E2; synchronous read một enabled edge, byte mask/CE hold |

Overlay cache carve-out và PLIC 64 nguồn đã **APPLIED** vào checkout Cheshire pin
và checkout native dùng build. CVA6 thực thi MMIO, `fence iorw,iorw`, `wfi`, MEIP,
PLIC claim/complete 58, W1C, `mtvec` ISR và `mret` trong mô phỏng RTL.

Boot trực tiếp tại `0x80000000`, bypass LLC/boot ROM tùy chọn, tắt một số peripheral;
chưa là production ROM/BSP. DMA không được có cached alias; FENCE chỉ ordering.
Fixture exact-cap có mỗi A/B dài 11 010 048 B nên HAL từ chối trên carve-out 4 MiB,
kể cả sau relocation. Đây là giới hạn platform, không phải lỗi action-count.
Chi tiết: [PLAT-01…08](p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md),
[HAL](platform/cheshire_v0/npu_hal.h), [CPU boot suite](p4/soc_boot/README.md).

## 7. RTL, validation và timing

| Bộ kiểm | Phạm vi mỗi mode | Kết quả |
| --- | --- | --- |
| RTL generic | 9 nhóm, 70 executions; 20 vector, 21 request; 12 SVA groups, 4 cover có hit | PASS |
| HAL-driven RTL | 20 vector, 7 reject, 2 recovery, 200 trained networks/400 GEMM | PASS |
| CPU CVA6/Cheshire | 223 boot: 20 vector + 1 boot kiểm 7 reject + 2 recovery + 200 networks | PASS |
| CSR lockstep baseline | 264 881 job; 4 443 455 clock | PASS |
| CSR validation bổ sung | 561 ca biên + 40 000 random jobs/4 seed; 527 293 clock | PASS |

Hai chế độ đều không skip. SVA bổ sung so trực tiếp `validation_error` cũ/mới;
baseline còn vét cạn 262 144 tổ hợp tile/chunk và chạy 1 000 000 chu kỳ bus ngẫu nhiên.
Proof thành phần kiểm quotient, địa chỉ/overflow/overlap/priority và dimension invalid.
SAT đơn khối timeout 120 s không được tính PASS. ABI, START/snapshot và latency giữ nguyên.

**Vivado 2025.1, `xcvu9p-flga2104-2L-e`, 10.000 ns / 100 MHz, wrapper OOC:**

| Chỉ số sau route | Trước thu hẹp CSR | Hiện tại |
| --- | ---: | ---: |
| Setup WNS | -0.207 ns | **+0.885 ns** |
| Setup TNS | -40.448 ns | **0.000 ns** |
| Setup failing endpoints | 334 | **0** |
| Hold WHS | +0.043 ns | **+0.027 ns** |
| LUT | 11 216 | **10 680** |
| FF | 6 055 | **6 038** |
| DSP48E2 | 23 | **7** |
| RAMB36E2 | 3 | **3** |

TNS hiện bằng 0, DRC 0 error. Cùng boundary budget 1 ns và false-path reset ngoài;
HD.CLK_SRC/clock tree ngoài chưa pin theo full-SoC placement.
Yosys mapping riêng: 12 698 LUT, 6 462 FF, 74 DSP48E2,
3 RAMB36E2; 0 check error. Không trộn số Yosys với utilization Vivado.

| Firmware kiểm chứng | Cycle thấp nhất | Trung vị | Cao nhất | Bus MB/s trung vị |
| --- | ---: | ---: | ---: | ---: |
| vectors | 16 228 | 17 734 | 69 996 | 46.989 |
| mlp | 507 201 | 507 372 | 507 532 | 72.059 |
| cnn | 2 767 120 | 2 768 537 | 2 770 132 | 22.067 |

Cycle gồm CPU/ISR/packing/post-processing và so với golden; bus MB/s dùng beat count
và giả định 100 MHz của simulation. Chưa là production inference latency, DDR silicon
bandwidth hoặc speedup. Không đồng nhất với ledger P1/P2.

Chi tiết: [timing](reports/csr_width_20261021/TIMING_REPORT.md),
[validation](reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md),
[RTL record](p4/reports/verification.json),
[HAL record](p4/platform_integration/reports/verification.json).

## 8. Các vấn đề đã xử lý và report hiện hành

| Vấn đề | Cách xử lý / nơi xem |
| --- | --- |
| P0 fused/K≤2 048 cũ | Đồng bộ raw INT32/K≤4 096 |
| Thiếu manifest, log P1 không có metadata | 9/9 manifest; structured WSL records |
| Windows Application Control chặn C executable/DLL | Chạy native WSL; chuỗi kiểm chứng hiện hành PASS |
| PLIC gốc chỉ 58 nguồn | Overlay 64 nguồn, source 58 claim/complete đã chạy |
| CSR validation gây setup fail | Thu hẹp số học theo bound; giữ địa chỉ uint64/carry 65 bit; equivalence và wrapper OOC timing PASS; timing toàn SoC ở mục 9 |
| Target treo / response cũ | Target reset + epoch/retirement guard trong RTL simulation; phạm vi vật lý ở mục 9 |
| Benchmark tính chi phí flush D-cache vào pha NPU | `fence iorw,iorw` tại mọi mốc đo, xóa perf word lúc boot; chạy lại 15/11/2026 ([benchmark](reports/benchmark_20261111/README.md)) |
| R2 ping-pong controller: đổi bank đọc khi compute còn chạy, deadlock khi abort/lỗi DMA lúc overlap | Sửa RTL, thêm testbench lockstep với R1 và kiểm bank/drain ([IP package](ip_package/npu_v1.0/INTEGRATION_GUIDE.md)) |
| Spec HAS v0.1 có số liệu và mô tả không khớp RTL/record | Viết lại thành [HAS v0.2](doc/spec.md) theo RTL, ABI 1.0 và record hiện hành |

Chỉ duy trì report hiện hành. Các bản sao report cũ, thư mục `before`, snapshot
và log của lượt thử đã được thay thế được dọn bỏ. Log thực thi đang làm bằng chứng
PASS và đầu vào cố định cho kiểm thử tương đương vẫn được giữ để tái lập kết quả.
Một số đường dẫn snapshot trong tài liệu package cũ chỉ còn chuyển hướng đến
record hiện hành, không chứa bản sao report.

Nguyên nhân, cách sửa và bài kiểm tương ứng:
[báo cáo kỹ thuật](reports/PROJECT_ENGINEERING_REPORT.md).

## 9. Phần còn mở và điều kiện đóng

**ASIC NPU riêng:** PASS_EDUCATIONAL_BASELINE; route, extracted typical-corner STA, GDS và FreePDK45 full-chip DRC đã được verifier kiểm lại. Đây là baseline học thuật với standard-cell memory; foundry/PDK, LVS, DFT, multi-RC/multi-mode, IR/EM và power theo workload còn các gate riêng. Xem [ASIC status](asic/reports/STATUS.md) và [đợt xử lý 30/10](reports/project_completion_20261030/STATUS.md). Mapping equivalence: **PASS_EQY_PDR**; đọc giả định trong [proof record](asic/reports/eqy_equivalence.json). Trạng thái này không xác nhận initial/reset synchronization hoặc physical ECO. Ba thư viện PVT TT/SS/FF: **TIMING_OPEN_THREE_PVT_SAME_RC**; xem [record](asic/reports/pvt.json). Cả ba dùng cùng RC trích xuất của route; đây chưa phải multi-RC, multi-mode hoặc foundry sign-off.

Bộ CPU CUT=1 riêng đã PASS cho **`closure_queue_locality_explore_20261101`**: 223 boot, 200 mạng và 2 300 lần so tensor mỗi mode thường/`-O`, gắn đúng checkpoint của candidate. Đây là cùng corpus đã dùng ở baseline, không phải mẫu độc lập mới; kết quả không chuyển sang candidate khác hoặc đóng timing/board. Xem [record](fpga/vcu118/reports/queue_cut_soc/verification.json).

Đã triển khai [bộ build toàn SoC VCU118](fpga/vcu118/README.md), gồm top
Cheshire + NPU, DDR4 MIG, chuyển bus/CDC, clock 100 MHz và reset chờ calibration.
Gate build hiện tại: **PASS_ROUTED_TIMING_DRC**; xem
[kết quả thực thi](fpga/vcu118/reports/EXECUTION_SUMMARY.md).
Hai lượt kiểm freshness FPGA thường/-O được lưu riêng trong audit, ngoài chuỗi
20 lệnh legacy. Kết quả synthesis không thay thế routed timing hoặc boot board.

Timing toàn SoC từ [acceptance `closure_queue_locality_verified_20261102`](fpga/vcu118/reports/closure_queue_locality_verified_20261102_acceptance.json),
tách riêng khỏi kết quả wrapper OOC ở mục 7:

| Setup WNS | Hold WHS | DRC errors |
| --- | --- | --- |
| +0.004 ns | +0.010 ns | 0 |

Gate timing đạt khi setup và hold WNS không âm và không có DRC error. Cảnh báo
CDC/reset và kiểm chứng trên board vẫn cần review riêng.

Lượt `closure_queue_locality_verified_20261102` hoàn tất: WNS +0.004 ns, TNS +0.000 ns, 0 endpoint setup lỗi; 243 271/243 271 net đã route. Bus-skew: 14 constraint, kết quả True. Xem các đường chậm và DRC/CDC trong bộ report của chính candidate này.



Timing coverage của `closure_queue_locality_verified_20261102`: `no_clock = 0`, `unconstrained_internal_endpoints = 0`, `no_input_delay = 1`, `no_output_delay = 1`, `partial_input_delay = 1`. Các crossing Critical/Unknown ở JTAG/MIG và release/reset vật lý vẫn cần review riêng.

Phương án giảm macro FDCPE về FF một ngõ reset khi ngõ còn lại buộc inactive
đã có [proof primitive](fpga/vcu118/reports/reset_macro_equivalence/verification.json):
32 biến thể INIT/polarity, 256 chuyển trạng thái directed, 20 000 chuyển trạng
thái ngẫu nhiên và quy nạp Yosys dùng model AMD. Negative control bị từ chối đúng.
Đã áp dụng ECO lên checkpoint riêng: `closure_baseline_locality_r1_20261101`: 64 macro, `closure_reset_preserve`: 64 macro. INIT/polarity, constant pin và kết nối được audit trực tiếp; xem execution record và report timing của candidate. Phép rút gọn này chưa đóng CDC/reset hoặc recovery DDR trên board.

Attachment FPGA chưa có tín hiệu xác nhận retirement/reset nội bộ MIG nên giữ
physical isolation ACK bằng 0; FAULT_HOLD không được tự recovery. Cấu hình
board nối đủ 64 nguồn PLIC, giữ NPU ở source 58 và buộc source 59–63 về 0.

| Gate | Đã có | Cần thêm để đóng |
| --- | --- | --- |
| Full-SoC FPGA build | PASS_ROUTED_TIMING_DRC | Timing và DRC đã đạt; còn review coverage/CDC/reset, xuất bitstream và boot board |
| Isolation vật lý | DDR 4 burst slot/3 stage; reset/epoch guard; simulated recovery PASS | Tích hợp commit/reset/response guard vào DDR controller trên board |
| Boot trên board | RV64 + ISR thực thi trong RTL simulation | ROM/BSP, khởi tạo DDR, bitstream và boot VCU118 |
| Coverage/formal | Local SVA, bounded 40-clock gasket proof và control induction | Các macro SVA upstream đang ASSERTS_OFF; chưa proof toàn fabric/liveness |
| Hiệu năng | [Benchmark CPU vs NPU](reports/benchmark_20261111/README.md) trên mô phỏng RTL: pha NPU 0,92–62,6× so với vòng lặp CPU vô hướng; mạng end-to-end 1,00–3,38×; dùng tối đa 9,3 % mảng PE | Đo trên board; so với CPU kernel tối ưu; bộ đếm cycle START→DONE trong NPU; tích hợp R2 ping-pong |
| Đánh giá model | 100 ảnh/model, mọi tensor/logit khớp | Evaluation toàn test set nếu muốn công bố accuracy rộng hơn |

Timeout không tạo isolation ACK. ACK dựa trên queue/gasket/reset qualification;
firmware dùng REQUEST → ACK → RECOVER → RECOVER_ACK → RELEASE. Beat đã commit
trước lỗi không rollback, inference lỗi invalid. Fixed ID = 0 không chống được
response giả mang epoch hiện hành chèn sau trusted guard. Chưa có FPGA/board sign-off.

## 10. Cách dùng tài liệu và tái lập

Khi viết đồ án, dùng [báo cáo kỹ thuật](reports/PROJECT_ENGINEERING_REPORT.md) cho
thiết kế/quá trình/debug; lấy kết quả từ record và report cụ thể qua [mục lục](reports/README.md).

Kiểm tra chỉ đọc trong WSL từ root:

```bash
python tools/csr_width/verify.py --check
python tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

Khi đổi RTL, dependency order của `--run` là platform contracts
(`platform/cheshire_v0/verify_platform.py`) → `p4/run_verification.py` →
`p4/platform_integration/run_verification.py` → `p4/soc_boot/run_verification.py`.
Refresh các gate P0/P1/P2/P3 trước đó nếu input của chúng đổi; proof/equivalence
và Vivado là các gate riêng. `--check` không build hay chạy lại corpus.

Gate build toàn SoC hiện tại: **PASS_ROUTED_TIMING_DRC**. Timing và DRC đã đạt; còn review coverage/CDC/reset, xuất bitstream và boot board.
Regression RTL/firmware giữ timestamp thực thi đã ghi; các lượt build FPGA mới
có record và hash riêng. Việc xuất bitstream không thay thế physical recovery,
CDC/reset review hoặc board validation.
