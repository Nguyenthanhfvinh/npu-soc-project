# P3-02 — Quantized MLP/CNN V0 R0, synthetic functional profile

Người dùng đã chốt profile review và synthetic + LCG32 của P3-01. Increment này triển khai golden integer, CPU C11 độc lập và đường network live; giữ ABI 1.0/core GEMM hiện có. Đây là kiểm chứng chức năng trên dữ liệu synthetic, không phải trained-model accuracy hay VP/RTL/SoC/FPGA sign-off.

Bằng chứng hiện tại được tái sinh native WSL/Linux: xem [verification record](reports/verification.json) và [delivery status](reports/DELIVERY_STATUS.json). Windows WinError4551 là lịch sử được bảo toàn tại `reports/technical_cleanup_20261018/before/` ở root. Không thay đổi chính sách Windows. Source/profile synthetic vẫn giữ nguyên; workload đã huấn luyện được kiểm riêng ở [P3-04](../04_trained_workloads/README.md).

| Thành phần | File |
|---|---|
| Quyết định đã chốt | [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md) |
| Golden độc lập | [golden_ops.py](golden_ops.py), [golden_network.py](golden_network.py); GEMM reuse P3-01 độc lập |
| CPU path C11 thật | [cpu_ops.c](cpu_ops.c), [cpu_ops.h](cpu_ops.h), [cpu_path.py](cpu_path.py); host GCC + ctypes |
| Actual live models | [live_network.py](live_network.py), [crosscheck_networks.py](crosscheck_networks.py) |
| Artifacts tái lập | [network_fixtures.py](network_fixtures.py), [generator](generate_artifacts.py), [index](artifacts/index.json), [format](ARTIFACT_FORMAT.md) |
| Firmware arrays | [header](artifacts/firmware_vectors.h), [C smoke](artifacts/firmware_smoke.c), [checker](verify_firmware_arrays.py) |
| Verification | [plan/mapping](VERIFICATION.md), [runner](run_verification.py), [report](P3_02_IMPLEMENTATION_REPORT.md), [record](reports/verification.json) |
| Optional diagnostics | [float_diagnostics.py](float_diagnostics.py); không tham gia ngưỡng PASS integer |
| Lịch sử trước khi chốt | [draft](P3_02_QUANTIZATION_NETWORKS_DRAFT.md), [review](REVIEW_NOTES.md) |

Ba case: MLP batch 1, MLP batch 13 và CNN batch 1. Golden export **33 tensor expected**, 6 GEMM job tương ứng. Runner được cấu hình chạy 3 case chuẩn và 2 case chạy lại với stall: **5 network run / 10 actual GEMM job / 56 lần so tensor mỗi chế độ** nếu hoàn tất. Lần thu log cuối chưa đi tới full matrix này do block C; số tensor/run khác số unittest.

Từ root project, Python3.10+ standard library, **GCC trên PATH bắt buộc** cho CPU C11 và array gate; thiếu compiler/module là lỗi, không SKIP:

```powershell
python p3/02_quantized_mlp_cnn/generate_artifacts.py --check
python -m unittest discover -s p3/02_quantized_mlp_cnn/tests -v
python -O -m unittest discover -s p3/02_quantized_mlp_cnn/tests -v
python p3/02_quantized_mlp_cnn/run_verification.py --run
python p3/02_quantized_mlp_cnn/run_verification.py --check
python -O p3/02_quantized_mlp_cnn/run_verification.py --check
```

Expected R0: 43 unittest mỗi chế độ, 5 complete network run và mọi intermediate khớp bit-exact, no-skip. `--run` tái lập chain P3-01/P2-05 rồi kiểm P3-02 thường/-O; chỉ chạy lại native sau khi môi trường cho phép. `--check` sẽ trả lỗi với record FAIL hiện tại. `--collect-local` có thể thu local tests mà giữ baseline FAIL, nhưng vẫn thực thi C và không được dùng để né block. `--check-local` cũng không chứng nhận suite normal chỉ chạy được 21 test. Record có start/end UTC + elapsed từng command; không rewrite log cũ thành PASS.

Sinh lại artifacts bằng generator không `--check`; output tùy chọn `--out PATH` phải trống hoặc chỉ chứa file do generator quản lý. Không tự xóa file lạ. 57 file bundle gồm JSON/binary/C arrays. 15 quyết định quantization đã chốt; layer parameters/seeds và rational scales pin trong artifacts, không tính lại từ float khi inference.

Source/test/log/manifest P1 và P2-01…04 giữ nguyên. P2-05/P3-01 source không đổi; chỉ evidence/log/manifest được refresh do README root/P3 thay đổi. [Snapshot review P3-01 cũ](../../reports/status_snapshots/p3_01_review_20261018/README.md) bảo toàn byte các record được audit trước đó. Firmware arrays/CPU kernels host-test không xác nhận driver/cache/IRQ trên CVA6. Trained datasets/weights, VP và hardware còn mở.
