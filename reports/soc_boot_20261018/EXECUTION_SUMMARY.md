# CVA6/Cheshire RV64 Firmware — WSL Results

**Current record update:** PASS_CPU_RTL_GATES; started UTC `2026-11-15T09:43:54.715602+00:00`, finished UTC `2026-11-15T11:09:37.126296+00:00`.
Source: [verification.json](verification.json), SHA-256 `f6e6955c30d2de234a503c9bf8ea214855e3c4e6d42378a4d3f7b1c750ca7c41`.
R2 RTL enables ping-pong buffering; earlier timestamps and hashes in historical sections do not establish current freshness.


CPU/RTL gates PASS in both normal and `-O` modes: 0 skips, 0 SVA failures, and 0 hash mismatches across 20 freshness checks.

- Cache carve-out and 64-source PLIC overlays are applied to the pinned source tree, with dependency elaboration PASS.
- Firmware executes on real CVA6 RTL: FENCE, WFI/MEIP, `mtvec` ISR, PLIC source 58 claim/complete, W1C, and MRET.
- Per mode: 223 boots comprising 20 golden vectors, 7 HAL rejections in one boot, 2 target-reset/recovery boots, and 200 trained networks.
- 400 trained GEMM jobs and 2,300 tensor/logit comparisons per mode; MLP 99/100, CNN 97/100.
- 4-burst-slot / 3-beat-stage DDR target model, physical retirement gate, epoch cancellation, and forced reset on a permanently hung target.
- Actual R/B replay positive and negative controls PASS; Yosys temporal induction for retirement/reset authority PASS.
- 3 RAMB36E2 macros, Yosys mapping/check PASS; resource estimates and firmware cycle/bus metrics are recorded in the companion JSON files.

The VCU118 OOC wrapper routes at 100 MHz: R2 WNS +1.209 ns, hold +0.028 ns,
0 DRC errors. See [current timing](../pingpong_20261115/vivado_r4/implementation.json).
The CPU simulation suite bypasses optional LLC/boot ROM while retaining private caches;
it does not constitute a production BSP, silicon DDR validation, full-SoC FPGA timing closure, or physical board sign-off.
Fixed ID 0 does not defend against forged current-epoch responses injected downstream of the trusted generation guard.

See [current status](../../PROJECT_STATUS_REPORT.md),
[pre-R2 audit](../../PROJECT_STATUS_AUDIT.json), [record](verification.json),
[metrics](metrics.json), and [boot suite](../../p4/soc_boot/README.md).
