# P1-01 — SoC Architecture & Interface

**Trạng thái:** Có bản HAS R0 đề xuất; chưa kiểm chứng bằng build Cheshire, simulation hoặc FPGA.

- [HAS Markdown](P1_01_SYSTEM_ARCHITECTURE_V0.md): sơ đồ SoC, subsystem ownership, giao tiếp Cheshire, DMA flow, giả định và verification gates.
- [Block diagram Mermaid](diagrams/P1_01_SOC_BLOCK_DIAGRAM.mmd): sơ đồ tách từ code block trong HAS, chỉnh sửa được bằng công cụ hỗ trợ Mermaid.
- [Baseline V0](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md): yêu cầu đầu vào.

Sơ đồ trong HAS và file `.mmd` hiện giống nhau. Khi sửa kiến trúc, cập nhật cả hai để tránh sai lệch.

Bản HAS được sao chép từ `D:/Study/doan2/P1_01_SYSTEM_ARCHITECTURE_V0.md`; đường dẫn tới baseline được cập nhật theo cấu trúc project. Bản gốc bên ngoài được giữ nguyên.

Tiếp theo: [P1-02 — PE / array / dataflow](../02_pe_array_dataflow/README.md). Trước khi chốt P1, cần thống nhất trạng thái baseline, cố định revision Cheshire, bổ sung timeout/recovery và đồng bộ reference Python với V0.


## Technical cleanup — 2026-10-18

An active SHA256SUMS.txt now covers this package. All nine P1-01…05/P2-01…04 active package manifests are required by the P2-05 verifier. This adds integrity evidence, not implementation proof.
