# Báo cáo P3-01 — Golden V0 và bộ vector dùng chung

Ngày xây dựng: 2026-10-18. Phạm vi: golden chức năng độc lập và đối chiếu các model Python/C đã cài; chưa triển khai VP SystemC/TLM, RTL hoặc firmware CVA6.

## Nội dung thực hiện

1. Thêm golden dot-product signed INT8 → raw INT32, K≤4096; packing/unpacking theo công thức byte offset và oracle validation/action/burst thuần dữ liệu. Golden không import P0/P1/P2 và không có FSM/DMA mới.
2. Xuất20 ca GEMM, mỗi ca gồm matrix/expected C JSON,6 binary streams và action/wire/burst JSON. Có checkpoint tính tay, tail, dirty padding, FC/CNN GEMM, max K, page edge, >4GiB và uint64 end. Bundle có163 file, index/checksum và định dạng địa chỉ hex để giữ chính xác64-bit.
3. Xuất21 request checkpoint, gồm error priority và exact65536 action cap; đối chiếu bằng CSRController.cycle thật. Request-only lớn không được mô tả là một GEMM đã thực thi.
4. Dùng trực tiếp FSM/CSR/compute/DMA/ImageMemory P2-01…04; đưa A/B export vào RAM thật trước START và kiểm C được ghi theo beat. Chạy20 vector +3 lượt stall mỗi chế độ. Không ghi expected C vào DDR, không sửa golden/engine hoặc inject completion thành công.
5. Thêm38 test về số học, layout, nguồn độc lập, tái sinh, dữ liệu lỗi và contract crosschecks; thêm32 seed shape nhỏ để đối chiếu ngoài bộ export. Tài liệu hướng dẫn consumer VP/RTL, test mapping, runner, log/fingerprint/manifest và README điều hướng đi kèm.

## Bằng chứng

[reports/verification.json](reports/verification.json) lưu kết quả thực tế, timestamp UTC, môi trường, lệnh chạy, hash và trạng thái phạm vi. Các log/unit JSON và live JSON riêng normal/optimized nằm trong reports/. Xác minh tính mới bằng `python p3/01_golden_model_vectors/run_verification.py --check`.

Lần xác nhận local ngày2026-10-18: **gate P3-01 PASS ở cả hai chế độ, không skip**. Byte generator, live data/action/trace scoreboard và baseline P2-05 đều đạt. Kết quả/fingerprint cụ thể do JSON và log lưu lại.

| Hạng mục xác nhận | Thường | -O |
|---|---:|---:|
| P3-01 unittest | 38/38 PASS | 38/38 PASS |
| Golden vector byte/file check | PASS, 20 GEMM +21 request | PASS, cùng byte chuẩn |
| Actual live GEMM | 23/23 PASS | 23/23 PASS |
| Actual CSR request checkpoints | 21/21 PASS | 21/21 PASS |
| P2-05 baseline tái lập | 200/200 lượt PASS | 200/200 lượt PASS |

Bảng ghi nhận lần xác nhận này; report/log và `--check` xác định tính mới. Các nhóm có phạm vi chồng nhau, không cộng thành test/yêu cầu độc lập. INT-01…09 được chạy lại trong baseline51 của P2-04. `--check` từ chối dữ liệu stale/corrupt thay vì suy ra PASS từ số lượng.

## Giữ nguyên và giới hạn

Source/test/log/manifest P1 và P2-01…04 được giữ nguyên. P2-05 source/spec không đổi; log/fingerprint/manifest tái sinh sau cập nhật README root để bằng chứng không stale. Các lỗi/reset/FAULT_HOLD vẫn do engine và baseline hiện có xử lý. Dirty A/B được kiểm bằng scoreboard ngoài vì snapshot canonical của helper cũ không đại diện fixture padding bẩn; không chỉnh helper để làm test pass.

P3-01 cung cấp golden/vector đầu vào cho VP/RTL, không xác nhận full P3 hoặc P2 phần cứng. Bước tiếp theo là đặc tả/golden quantized MLP/CNN (weights/scales/rounding/fallback), rồi VP theo cùng ABI/vector; các PLAT-01…08 và gate RTL/SoC/FPGA tiếp tục OPEN. Runtime/inference end-to-end và timing vật lý chưa được chứng minh.
