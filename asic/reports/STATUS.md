# ASIC NPU V0 — kết quả thực thi

Rà soát UTC: 2026-11-16T14:40:08.099823+00:00

**Phạm vi:** Nangate45 typical, memory bằng standard cell; chưa nghiệm thu ASIC/tapeout.

| Stage | Trạng thái bằng chứng | Record |
| --- | --- | --- |
| rtl | PASS | [rtl.json](rtl.json) |
| synthesis | PASS | [synthesis.json](synthesis.json) |
| gate | PASS | [gate.json](gate.json) |
| physical | PASS | [physical.json](physical.json) |
| streamout | PASS | [streamout.json](streamout.json) |
| postroute_timing | PASS | [postroute_timing.json](postroute_timing.json) |
| drc | PASS | [drc.json](drc.json) |
| constant_endpoints | PASS | [constant_endpoints.json](constant_endpoints.json) |

Tổng hợp: **128,800 cell**, cell area **250251.470 µm²**.
Cell area là tổng diện tích standard cell, không phải diện tích die hoặc số đo silicon.

Physical timing: `{"setup_wns_ns": 5.55935802, "hold_wns_ns": -0.041026739, "setup_tns_ns": 0.0}`.
Đọc scope/corner/ký sinh trong record; kết quả này chưa thay thế sign-off.

Số vi phạm cuối do router báo: **0**.

Cell area sau P&R theo báo cáo OpenROAD: **312118.0 µm²**; không gồm diện tích khoảng trống của core.

Timing với SPEF OpenRCX sau route: `{"setup_wns_ns": 5.412118462, "hold_wns_ns": 0.001536882, "setup_tns_ns": 0.0}`.
Đây là corner typical và functional steady-state; chưa phải multi-corner sign-off.

Layout: [npu_asic_top.gds](../build/npu_asic_top.gds); đã stream và đọc lại với standard-cell GDS thật.

[Ảnh xem layout từ GDS thật](LAYOUT_PREVIEW.png).

FreePDK45 DRC markers: **0**; chi tiết trong `drc.json` và [`npu_asic_drc_flat.lyrdb`](npu_asic_drc_flat.lyrdb).
Phân tích các marker antenna và ánh xạ net: [ANTENNA_FINDINGS.md](ANTENNA_FINDINGS.md).

Đã phân loại 89 endpoint không có timing là tín hiệu hằng bằng tie/buffer/inverter; không còn endpoint chưa phân loại trong danh sách cảnh báo này.

RTL wrapper: 20 vector, 7 reject, 2 recovery và 200 mạng/400 GEMM mỗi mode thường/-O khi record RTL PASS.
Gate netlist: 20 vector, 7 reject, 2 recovery mỗi mode khi record gate PASS; zero-delay, chưa proof tương đương.

File LVS được cấu hình tham chiếu không có ở revision upstream này; chưa chạy LVS.

Các gate còn mở:

- Foundry PDK and real SRAM decision
- Initial/reset and physical-ECO/DFT equivalence qualification
- DFT/ATPG and memory test
- Reset/CDC/RDC and constraints review
- Extracted multi-corner STA
- Sign-off DRC/LVS/antenna/IR/EM
- Activity-based workload power

Supplemental mapping proof: **PASS_EQY_PDR**.
[EQY/PDR record](eqy_equivalence.json): HDL undef-aware mapping; initial/reset and physical ECO/DFT qualification remain separate.

Three-library PVT timing: **TIMING_OPEN_THREE_PVT_SAME_RC**; same routed RC, no multi-RC/multi-mode sign-off.

| PVT | V | Celsius | Setup WNS ns | Hold WNS ns |
| --- | ---: | ---: | ---: | ---: |
| typ | 1.1 | 25.0 | 5.412118462 | 0.001536882 |
| slow | 0.95 | 125.0 | -5.90952104 | 0.108547285 |
| fast | 1.25 | 0.0 | 6.478652909 | -0.038408888 |

[PVT execution record](pvt.json).
