# CVA6/Cheshire RV64 firmware — kết quả WSL

**Cập nhật record hiện tại:** PASS_CPU_RTL_GATES; started UTC `2026-11-15T09:43:54.715602+00:00`, finished UTC `2026-11-15T11:09:37.126296+00:00`.
Nguồn: [verification.json](verification.json), SHA-256 `f6e6955c30d2de234a503c9bf8ea214855e3c4e6d42378a4d3f7b1c750ca7c41`.
RTL R2 bật ping-pong; các thời gian/hash cũ trong phần lịch sử không xác nhận freshness hiện tại.


Gate CPU/RTL PASS thường và -O; 0 skip, 0 SVA failure, 0 hash mismatch qua 20 freshness checks.

- Overlay cache carve-out và 64-source PLIC đã apply vào cây pin, dependency elaboration PASS.
- Firmware thực thi trên CVA6 RTL thật: FENCE, WFI/MEIP, mtvec ISR, PLIC 58 claim/complete, W1C, MRET.
- Mỗi mode: 223 boot gồm 20 golden vectors, 7 HAL rejection trong một boot, 2 target-reset/recovery và 200 trained networks.
- 400 trained GEMM jobs và 2 300 tensor/logit comparisons/mode; MLP 99/100, CNN 97/100.
- DDR 4 burst slot/3 beat stage, physical retirement gate, epoch cancellation và forced reset trên target treo vĩnh viễn.
- Actual R/B replay positive/negative controls PASS; Yosys temporal induction cho retirement/reset authority PASS.
- 3 RAMB36E2, Yosys mapping/check PASS; resource estimates và firmware cycle/bus metrics nằm trong JSON đi kèm.

Wrapper OOC VCU118 đã route tại 100 MHz: R2 WNS +1.209 ns, hold +0.028 ns,
DRC 0 error. Xem [timing hiện hành](../pingpong_20261115/vivado_r4/implementation.json).
CPU suite bypass optional LLC/boot ROM, có private cache;
đây chưa phải production BSP, DDR silicon, full-SoC FPGA timing hoặc board sign-off.
Fixed ID 0 không chống được forged current-epoch response chèn sau trusted generation guard.

Xem [status hiện hành](../../PROJECT_STATUS_REPORT.md),
[audit trước R2](../../PROJECT_STATUS_AUDIT.json), [record](verification.json),
[metrics](metrics.json) và [boot suite](../../p4/soc_boot/README.md).
