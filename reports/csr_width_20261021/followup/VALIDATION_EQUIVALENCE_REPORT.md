# Bằng chứng validation cũ–mới và regression sau sửa RTL

RTL không thay đổi trong lượt bổ sung này. Bản gốc là đầu vào cố định tools/csr_width/reference;
Verilator chạy cả hai RTL trong cùng miter, so mọi public output trước/sau cạnh clock.
SVA so trực tiếp `gold.validation_error == narrow.validation_error` trên mỗi cạnh clock;
không chỉ so mã lỗi sau START. Các output và snapshot vẫn so trước/sau cạnh clock.
Oracle C++ độc lập dùng uint128 kiểm overflow và thứ tự lỗi; không dùng Python assert.

| Mức kiểm | Thường | -O |
| --- | ---: | ---: |
| Ca biên bổ sung | 561 PASS | 561 PASS |
| Job ngẫu nhiên bổ sung, 4 seed × 10 000 | 40 000 PASS | 40 000 PASS |
| Số cạnh clock so trong lượt bổ sung | 527 293 | 527 293 |

Ca biên bổ sung gồm A/B/C lệch căn 0..7; mọi address-width 1..64 và width invalid;
inclusive uint64 end/carry, biên width, vùng RAM vừa khít/cắt đầu/cuối/đảo chiều;
mọi mask region-valid, overlap/adjacency hai chiều và nhiều lỗi đồng thời.
Mỗi seed phải có đủ kết quả validation 0, 1, 2, 3, 4, 9; không chỉ kiểm job được nhận.

Baseline lockstep đã chạy trước đó: 2 225 ca biên + 262 144 tổ hợp tile/chunk
+ 512 job ngẫu nhiên = 264 881 job/mode, cộng 1 000 000 chu kỳ bus ngẫu nhiên/mode.
Tổng baseline là 4 443 455 clock/mode. Trường JSON `directed_jobs` của baseline
là tổng ba nhóm job trên, không phải số ca biên thuần. Không cộng baseline vào số test mới.

Các record regression sau thay đổi RTL (đã chạy, không phải chỉ kiểm freshness):

| Suite | started_utc | finished_utc | Phạm vi |
| --- | --- | --- | --- |
| RTL | 2026-10-21T13:12:01.337753+00:00 | 2026-10-21T13:13:01.787879+00:00 | 9 nhóm / 70 execution mỗi mode; 20 vector, 21 request, 12 SVA groups |
| HAL_RTL | 2026-10-21T13:13:57.598998+00:00 | 2026-10-21T13:17:52.101161+00:00 | 20 vector, 7 reject, 2 recovery, 200 trained networks / 400 GEMM mỗi mode |
| CPU_RTL | 2026-10-21T13:24:53.705610+00:00 | 2026-10-21T14:45:39.759735+00:00 | 223 execution mỗi mode; 20 vector, 1 boot kiểm 7 reject, 2 recovery, 200 networks |
| P205 | 2026-11-15T08:16:38.674173+00:00 | 2026-11-15T08:16:51.722025+00:00 | p2/05_soc_integration_verification/reports/regression.json |
| P301 | 2026-11-15T08:16:34.182597+00:00 | 2026-11-15T08:17:27.211102+00:00 | p3/01_golden_model_vectors/reports/verification.json |
| P302 | 2026-11-15T08:16:33.291777+00:00 | 2026-11-15T08:20:17.257341+00:00 | p3/02_quantized_mlp_cnn/reports/verification.json |
| P303 | 2026-11-15T08:20:51.618000+00:00 | 2026-11-15T08:22:37.927372+00:00 | p3/03_systemc_tlm_vp/reports/verification.json |

Các record trên chứa fingerprint RTL mới và log SHA-256; hai chế độ đều PASS, zero skip.
Parity CPU trước–sau: mọi observable/cycle của 223 execution/mode giữ nguyên.
Bổ sung này chỉ sửa verification harness, nên không chạy lặp lại corpus CPU đã PASS
với cùng fingerprint RTL. `--check` là kiểm freshness, không phải test execution mới.

Formal bổ trợ đã có: quotient SAT + exhaustive arithmetic + address/error-priority SAT
+ invalid-dimension SAT. Attempt SAT đơn khối timeout không được tính PASS.
Đây không phải unbounded sequential proof toàn SoC hoặc FPGA/board sign-off.

Reproduce trong WSL từ root:

```bash
python tools/csr_width/validate_followup.py --run
python tools/csr_width/validate_followup.py --check
python -O tools/csr_width/validate_followup.py --check
python tools/csr_width/publish.py --check
```

Record mới: `verification.json`, `normal.json`, `optimized.json` và log cùng thư mục.
Bằng chứng baseline/formal/regression nằm ở thư mục cha; JSON ghi hash dependency thực tế.
