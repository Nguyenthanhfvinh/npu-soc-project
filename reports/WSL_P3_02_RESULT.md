# P3-02 — Kết quả WSL/Linux

**PASS functional gate ở normal và `-O`, không skip.** Đã kiểm tra record thực tế từ `/home/vinh/npu-tests/p302-V3rKHS`, chạy lại hai freshness check read-only và lưu snapshot vào workspace Windows. Không chạy lại native C trên Windows và không thay log BLOCKED cũ.

Môi trường: Python 3.14.4, GCC 15.2.0 trên WSL Ubuntu. Full run cuối kết thúc **18/10/2026 lúc 16:11:27.368800 Bangkok (09:11:27.368800 UTC)**. Người dùng chạy full runner hai lần; snapshot lưu kết quả lần cuối, không cộng gộp test hai lần.

| Bộ kiểm chứng | Kết quả mỗi chế độ |
|---|---|
| P2-05 baseline chain | 200 lượt test, PASS, zero skips |
| P3-01 | 38 test, 23 live GEMM, 21 request checkpoint, PASS |
| P3-02 unit | 43/43 PASS, zero skips |
| P3-02 full networks | 5/5 PASS = 3 case chuẩn + 2 lượt có stall |
| Actual GEMM / intermediate | 10 GEMM jobs, 56/56 so tensor PASS |
| Artifact generation | Byte check PASS |
| Freshness `--check` | PASS normal và `-O` |

Snapshot bằng chứng:

- [Capture record](verification_snapshots/wsl_p302_20261018T091127Z/CAPTURE.json): môi trường, thời gian, command/output hai freshness check và so sánh source Windows.
- [P3-02 verification](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/verification.json).
- [Live normal](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/live_normal.json) và [live optimized](verification_snapshots/wsl_p302_20261018T091127Z/p3/02_quantized_mlp_cnn/reports/live_optimized.json).
- [P3-01 verification](verification_snapshots/wsl_p302_20261018T091127Z/p3/01_golden_model_vectors/reports/verification.json), [P2-05 regression](verification_snapshots/wsl_p302_20261018T091127Z/p2/05_soc_integration_verification/reports/regression.json).
- [Snapshot manifest](verification_snapshots/wsl_p302_20261018T091127Z/SHA256SUMS.txt): 341 file, gồm ba package được giữ nguyên byte và capture record. Cache không được đóng gói.

Input hashes của lần WSL khớp source/spec/artifacts trên Windows. Chỉ hai manifest evidence P2-05/P3-01 khác nhau, vì các package Windows còn giữ log thực thi FAIL còn WSL có log PASS. Các đường dẫn tuyệt đối bên trong JSON giữ nguyên đường dẫn invocation WSL. Đây là archive bằng chứng; không chuyển nguyên thư mục snapshot sang nơi khác rồi coi đường dẫn invocation cũ là một lần chạy mới.

Các file DELIVERY_STATUS/DELIVERY_SUMMARY và implementation report cũ trong package/snapshot vẫn mô tả lần bàn giao Windows BLOCKED. Record thực thi PASS và báo cáo này ghi kết quả Linux mới, không sửa lịch sử đó.

Windows native vẫn **BLOCKED_APPLICATION_CONTROL**; không kết luận policy Windows đã được sửa. Synthetic functional PASS chưa chứng minh trained-model accuracy, firmware CVA6, SystemC/TLM, RTL, physical isolation hay FPGA. Bước tiếp theo là triển khai VP theo hợp đồng P2 và vector/golden P3.
