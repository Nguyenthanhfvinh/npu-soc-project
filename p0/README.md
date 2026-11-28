# P0 — Requirements & Feasibility

| Vị trí | Nội dung | Vai trò |
|---|---|---|
| [requirements/NPU_SoC_P0_V0_BASELINE.md](requirements/NPU_SoC_P0_V0_BASELINE.md) | Baseline V0: INT8 × INT8 → raw INT32, K ≤ 4096, CPU hậu xử lý | Đầu vào cho P1 HAS; trạng thái vẫn là candidate theo tài liệu |
| [requirements/P0_NPU_SOC_REQUIREMENTS.md](requirements/P0_NPU_SOC_REQUIREMENTS.md) | Đặc tả P0-R1, fused output stage, V1a/V1b | Tài liệu cũ để đối chiếu; chưa đồng bộ V0 |
| [reference/](reference/README.md) | Model, config và tests Python P0-R1 | Reference chạy được; chưa phải golden V0 |
| [results/P0_TEST_RESULTS.txt](results/P0_TEST_RESULTS.txt) | Log kết quả đã có trước khi sắp xếp | Bằng chứng lịch sử; không phải kết quả RTL/SoC |

HAS mới nằm tại [P1-01](../p1/01_system_architecture/README.md). Cần đồng bộ numeric contract, config, requirement IDs và test từng tầng trước khi dùng reference hiện có để xác minh V0.


## Technical cleanup — 2026-10-18

The active reference/config/tests are migrated to V0 raw INT32, K4096, K_TILE64 and action cap65536; bias/requant/ReLU are CPU-only. See reference/README.md and its structured verification record. Earlier fused P0-R1 requirements and result logs are historical scope; pre-cleanup bytes are preserved in reports/technical_cleanup_20261018/before/ at root.
