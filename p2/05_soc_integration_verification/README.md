# P2-05 — Whole-NPU MAS & Verification Handoff (V0, R0)

P2-05 hợp nhất hợp đồng P2-01…04 và lập kế hoạch xác minh toàn NPU. Đây là **bản bàn giao MAS/verification candidate**, không phải phê duyệt P2 phần cứng. Gate live Python P2-04 là đầu vào; các gate RTL, SystemC/TLM VP, SoC/software và FPGA vẫn mở.

| Tài liệu | Nội dung |
|---|---|
| [MAS toàn NPU](P2_05_NPU_SOC_MAS_V0.md) | Phạm vi V0, module/interfaces, ownership, memory, reset, software và cycle accounting |
| [Verification plan](VERIFICATION_PLAN.md) | Gate, scoreboard, assertion dự kiến, coverage, tiêu chí pass/fail và lộ trình P3…P7 |
| [Ma trận truy vết](REQUIREMENTS_TRACEABILITY.md) | Toàn bộ 14 ID P0 và các nghĩa vụ tích hợp P2; bằng chứng Python và gate còn thiếu |
| [Nguồn ma trận](traceability.json) | ID gốc, test selector thực tế và kế hoạch xác minh; không cấp PASS hệ thống bằng Python |
| [Quyết định tích hợp](INTEGRATION_DECISIONS.md) | P2-D01…D08, quyết định nội bộ và các điểm cần thông tin nền tảng |
| [Báo cáo bàn giao](P2_05_HANDOFF_REPORT.md) | Nội dung đã xây dựng và giới hạn kết luận |
| [Mermaid](diagrams/P2_05_NPU_SOC.mmd) | Sơ đồ module logic; khớp block trong MAS |
| [Verifier](verify_handoff.py) | Kiểm truy vết, links, manifest nguồn, chạy regression thật và ghi fingerprint/log |

Từ root project (Python 3.10+, standard library; GCC trên PATH để chạy C11 test):

```powershell
python p2/05_soc_integration_verification/verify_handoff.py --run
python p2/05_soc_integration_verification/verify_handoff.py --check
python -O p2/05_soc_integration_verification/verify_handoff.py --check
```

`--run` chạy riêng từng suite ở Python thường và `-O`: P1-05 **15**, P2-01 **28**, P2-02 **38**, P2-03 **63**, P2-04 discovery **51**, P2-04/P1-03 crosscheck **5**. Chín INT đã nằm trong 51; không cộng lại. Đây là 200 lượt test mỗi chế độ trong sáu suite, có thể chồng phạm vi; không phải 200 yêu cầu độc lập hoặc test P2-05 mới.

Kết quả mới nằm trong [reports/regression.json](reports/regression.json) và log riêng từng suite. Verifier thất bại khi có skip, sai số test, command lỗi, test selector không tồn tại, thiếu ID P0, source/log thay đổi hoặc manifest sai. `--check` kiểm tính toàn vẹn của bằng chứng đã lưu, **không chạy lại regression**. Nếu sửa ma trận, dùng `--render` rồi `--run`; `--render` chỉ sinh Markdown từ JSON, không xác nhận kết quả.

Active P0 is now V0-aligned. All nine P1/P2 package manifests and structured P1 reruns are checked. Current mutable evidence is native WSL; original package bytes remain in the root cleanup snapshot. P3 SystemC/trained and P4 RTL are supplemental execution records, distinct from these six P2 Python suites. Physical SoC sign-off stays open.
