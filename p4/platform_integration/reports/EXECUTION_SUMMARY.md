# HAL-driven Platform Wrapper — kết quả WSL

**Cập nhật record hiện tại:** PASS; started UTC `2026-11-15T09:40:34.338612+00:00`, finished UTC `2026-11-15T09:43:42.651947+00:00`.
Nguồn: [verification.json](verification.json), SHA-256 `d4901272fd16530be918952475c8657350d0d6a567558af5fe8712b8d95fd6d5`.
RTL R2 bật ping-pong; các thời gian/hash cũ trong phần lịch sử không xác nhận freshness hiện tại.


PASS ở Python thường và -O; 0 skip, 0 SVA failure.

- 20/20 golden GEMM vectors relocated qua HAL, RTL và PLIC source 58.
- 7/7 rejection cases không phát MMIO/DMA, gồm exact-cap fixture vượt 4 MiB.
- 2/2 fault recovery: missing RLAST và B sớm trước physical commit; giữ owner,
  chặn ACK khi chưa sạch, suppress late R/B và chạy job recovery đúng.
- 200 trained networks/mode, 400 actual RTL GEMM jobs, 2 300 intermediate tensors;
  MLP 99/100, CNN 97/100 trên subset held-out đã pin.
- 3 RAMB36E2 production, SRAM byte-mask/CE/read test PASS; Yosys check 0 error.
- Composed gasket/fence bounded safety proof PASS 40 clocks, payload abstraction.
- Generic P4 70 executions/mode và 18 freshness checks PASS.

Đây là host HAL + asserted RTL/PLIC/vendor SRAM + backing-memory commit endpoint.
Chưa boot CVA6, chưa proof DDR silicon/whole-fabric unbounded, chưa FPGA/timing.
Chi tiết và hash: PROJECT_STATUS_AUDIT.json, reports/verification.json.


## Milestone CPU RTL kế tiếp

Suite host HAL ở trên vẫn có phạm vi riêng. Project hiện đã có bộ
[boot CVA6/Cheshire](../../soc_boot/README.md) chạy firmware RV64, ISR và đầy đủ
trained workload trên CPU RTL. Xem [báo cáo mới](../../../reports/soc_boot_20261018/EXECUTION_SUMMARY.md)
và PROJECT_STATUS_REPORT.md để biết gate CPU/DDR reset đã đạt và timing VCU118
còn BLOCKED vì thiếu device support. Không dùng câu “chưa boot CVA6” của suite
host trước để mô tả trạng thái tổng thể hiện tại.
