> Historical initial Windows delivery report below. Current native WSL PASS is authoritative in reports/verification.json and reports/DELIVERY_STATUS.json; original blocked bytes are retained in the root technical-cleanup before snapshot. References to mutable FAIL/normal logs below describe the earlier Windows run, not current execution.

# Báo cáo P3-02 — Synthetic quantized MLP/CNN V0 R0

Ngày triển khai: **18/10/2026**. Người dùng chốt profile review + synthetic/LCG32. Phạm vi: network reference chức năng trên model Python NPU và CPU C11 host, không trained-model accuracy hoặc hardware sign-off.

**Trạng thái bàn giao: BLOCKED_APPLICATION_CONTROL; full verification chưa PASS.** Người dùng đã chọn nhận code và báo cáo BLOCKED thay vì thay/né chính sách Windows. Chi tiết có cấu trúc tại [DELIVERY_STATUS.json](reports/DELIVERY_STATUS.json).

## Đã triển khai

- Golden Python độc lập cho im2col, weight reshape, bias, requant, ReLU, pool và argmax; GEMM dùng golden P3-01.
- CPU implementation C11 riêng với INT64 checked arithmetic, host GCC/ctypes; không gọi toán tử golden. C headers/kernels có thể làm đầu vào cho firmware, nhưng chưa chạy trên CVA6.
- MLP784→100→10 batch1/13 và CNN NHWC28x28x1→Conv8→ReLU→Pool→FC10. Logits cuối INT32, tie lấy index nhỏ nhất.
- 57 artifact files, 33 expected intermediate tensors, 44 C arrays, fixed seeds/M0/S/rational scales, checksums và byte regeneration.
- Live network chạy GEMM bằng đúng các module FSM/CSR/compute/DMA hiện có; CPU xử lý actual raw output và cấp actual activation cho layer tiếp theo. Không fake C/golden completion.
- 43 unittest và 5 full network runs mỗi mode; optional dequantized-synthetic float diagnostics, tách khỏi integer PASS.

## Kết quả xác nhận

[reports/verification.json](reports/verification.json) là record thực thi authoritative, với timestamp per command, Python mode, compiler/source/log hashes, fingerprints và kết quả. Lệnh đọc tính mới: `python p3/02_quantized_mlp_cnn/run_verification.py --check`.

Record cuối hiện ghi **FAIL**, không được mô tả là 43/43 normal/-O PASS. Nguyên nhân được giữ nguyên:

- Baseline P2-01 `-O` chạy 28 test nhưng C11 header executable bị `WinError 4551: An Application Control policy has blocked this file`; suite có 1 error. Chain P2-05/P3-01 refresh vì vậy FAIL.
- Khi thu independent local record, P3-02 normal thực thi 21 test, sau đó `setUpClass` của OperatorTests bị cùng lỗi khi nạp DLL C; 22 operator methods chưa được thực thi trong lần thu này. Suite FAILED, không skip để vượt gate.
- Trong phiên trước block đã quan sát standalone normal 42 test OK (trước khi bổ sung 1 diagnostic-schema test), standalone `-O` 43 test OK, và CLI 3 complete standard networks khớp mọi intermediate. Các output đó nằm trong phiên làm việc; không được giả tạo thành full runner JSON mới, không thay cho lần thu normal bị lỗi.
- Full 5-run normal/optimized matrix chưa được thu đầy đủ. Các dòng coverage bên dưới là **yêu cầu**, không phải kết quả đã đạt của record cuối.

[Log baseline bị chặn](reports/blocked_baseline/P201_optimized_WinError4551.txt), [record baseline FAIL](reports/blocked_baseline/P205_failed_regression.json), [log P3-02 normal](reports/unit_normal.txt) và [unit record normal](reports/unit_normal.json) được bảo toàn. Không retry native sau khi người dùng chọn bàn giao BLOCKED. Các data-only generator/golden/diagnostic checks vẫn có thể chạy; chúng không đóng gate C/native còn thiếu.

| Nhóm | Yêu cầu mỗi chế độ thường/-O | Phạm vi |
|---|---:|---|
| Unittest | 43, zero skips | 22 operator + 15 artifact + 6 network/comparator |
| Standard complete networks | 3 | MLP batch 1, MLP batch 13, CNN batch 1 |
| Extra stalled network executions | 2 | MLP batch 1, CNN batch 1; actual stage/CE/AXI stalls |
| Actual GEMM jobs trong 5 runs | 10 | Không coi network run là unit test |
| Intermediate comparisons | 56 | 33 distinct expected tensors; tất cả shape/dtype/value phải khớp |
| Artifact byte regeneration | 57 files | Source/seed/coefficients cố định |
| Host C11 array representation | 44 arrays | Compiler+FNV theo byte LE trong unittest |

Bảng là coverage R0 cần đạt; trạng thái PASS/FAIL và tính mới theo record/log thực tế. Không cộng các nhóm chồng nhau thành số test độc lập. Các run baseline đã thử được ghi FAIL do policy, không dùng snapshot PASS cũ để gọi chúng là PASS hiện tại.

Fixed distributions (không phải accuracy): MLP batch 1 ReLU có 10/100 nonzero, 11 giá trị; batch 13 có 143/1 300 nonzero, 57 giá trị; CNN có 1 744/5 408 nonzero, 37 giá trị. Endpoint quant lần lượt 5/100, 111/1 300, 0/5 408, đều dưới threshold 1/4. Không có runtime scale tuning để đạt test.

## Giữ nguyên và giới hạn

Không đổi ABI1.0/25 CSR, profile GEMM/core, source/test/log/manifest P1/P2-01…04. P2-05/P3-01 source và artifacts giữ nguyên; evidence/log/manifest refresh vì navigation thay đổi. Snapshot audit P3-01 trước refresh được bảo toàn byte, kể cả timeline UTC/Bangkok và coverage7/9 manifest.

Synthetic weights chỉ kiểm phép tính/graph/layout, chưa chứng minh model hữu ích hoặc độ chính xác phân loại. Float numbers chỉ diagnostic của dequantized synthetic network, không phải trained float model. Cycle ledger mỗi layer loại CPU/BSP/cache/DDR thật và không phải end-to-end latency; không có speedup claim.

VP SystemC/TLM, RTL/SVA, firmware CVA6/cache/IRQ, SRAM/isolation vật lý và FPGA vẫn OPEN. Để đóng gate P3-02, cần môi trường/quản trị cho phép các test C hợp lệ, rồi chạy lại full `run_verification.py --run` và `--check` thường/-O, không thay đổi chính sách bảo vệ từ agent. Sau gate đó mới tiếp tục VP; trained accuracy cần artifacts/dataset provenance riêng.
