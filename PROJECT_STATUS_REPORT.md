# NPU SoC Status — 4 December 2026

## Current progress

Documentation reviewed on 4 December 2026 against the integration published on GitHub. The results below are **evidence retained from previous runs**; this documentation update does not rerun simulation, synthesis, implementation, or board tests (**NOT_RUN**). No gate has been self-approved.

| Workstream | Recorded evidence | Open work |
|---|---|---|
| CIFAR-10 integration | VGU, window generator and pool/pack integrated; lead decisions recorded in [Phase E](p3/10_integration/E_SUMMARY.md) | Nine complete cross-block scenarios remain NOT_RUN; reused and skipped runs are listed in [REGRESSION](p3/10_integration/REGRESSION.md) |
| Final FPGA route | Final 4 December entry in [VIVADO_FINAL](p3/10_integration/VIVADO_FINAL.md): PASS, 100 MHz, setup +0.170 ns, hold +0.024 ns, 22,999 Slice LUTs, 16,640 FFs, 4 RAMB36, 14 DSPs, DRC 0 | BIT/XSA/ps7_init hashes recorded; stage matching files before A2 |
| CIFAR-10 performance | [C_SYSQUAL](p3/09_pool_pack/reports/C_SYSQUAL.md) models 11.21 → 4.54 → 4.14 ms/image across successive configurations | Physical latency NOT_RUN; model estimates are not board measurements |
| Board preparation | [A2](p3/06_upgrade_profile/A2.md) prepared on 6 December: 26 loads, O5 gated on `with_consumer_prep`, A-05 on the integrated bitstream, RTL-trace byte evidence accepted; `bringup.py stage` PASS on the final digests | Gate 5 signed off 6 December (plan only); per-load authorization when a board is connected; physical capture NOT_RUN |
| Trace viewer | [Offline viewer](demos/systolic_viewer/README.md): recorded 3×3 and 8×8 baseline traces and scalar GEMM comparison | Source-hash checks require the pinned baseline; viewer validation NOT_RUN in this update |

**Where to resume:** [CIFAR-10 handoff](reports/CIFAR10_RUN_HANDOFF.md). Final routing and endpoint queries are complete according to the final section of `VIVADO_FINAL.md`; earlier “deferred” passages in the Phase E report are historical. Block-design builds on this machine must be launched by the lead from a regular terminal, as recorded in the report.

## Historical baseline — 22 November 2026

The figures and PASS statuses below retain the scope of the November campaign; they do not revalidate the current CIFAR-10 RTL.

Source limitation during the 4 December review: the historical path `fpga/zedboard/sim/questa/build_run.log` below is absent from this checkout. The claim of 132 assertions cannot be reverified from that log in this review (**NOT_RUN**); the original reference is retained for evidence tracing.

On 22 November, the P2-05, P3-01, P3-02, P3-03, P3-04 and ZedBoard regressions were rerun on WSL (all PASS), and the Vivado IP was repackaged and validated. The board was not rerun.

## Completed

INT8 8×8 output-stationary GEMM core, INT32 accumulation, K_TILE=64; ping-pong scratchpad, 64-bit AXI DMA, CSR ABI 1.0, IRQ, isolation/recovery. The CPU handles packing/im2col, bias, requantization, ReLU, pooling and argmax.

ZedBoard PS + PL has run on physical hardware at 100 MHz. Build dated 20 November: setup +0.533 ns, hold +0.035 ns, DRC 0; 12,744 LUT, 10,650 FF, 3 BRAM, 3 DSP. BIT/XSA/ELF are available.

| Model — 10,000 images on the board | Accuracy | CPU/NPU parity | Average CPU | Average NPU path | Speedup |
|---|---:|---:|---:|---:|---:|
| MLP | 97.45% (9,745) | 10,000/10,000 | 1,519.86 µs | 390.75 µs | 3.89× |
| CNN | 97.59% (9,759) | 10,000/10,000 | 904.03 µs | 654.25 µs | 1.38× |

The CSV was recounted: 10,000 rows, no mismatches. XSDB recorded 10 successful batches. Board backend, turbo, PL 100 MHz; host transfer/wall time is a separate scope.

Board selftest: 185 PASS, 0 FAIL, 43 correctly caught SLVERR aborts, 3 IRQs as expected. Includes invalid MMIO/jobs, BUSY/DONE, reset during a job, isolation/recovery, boundary/random shapes and extreme operands.

## Verification sources

- [FPGA build](fpga/zedboard/reports/soc_100mhz/implementation.json).
- [MNIST summary](fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json), [CSV](fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv), [XSDB](fpga/zedboard/reports/board_run/demo_20261120_144217_board/xsdb_demo.log).
- [Selftest UART](fpga/zedboard/reports/board_run/selftest_20261120_162450/uart.log), [XSDB](fpga/zedboard/reports/board_run/selftest_20261120_162450/xsdb.log), [artifact hash](fpga/zedboard/reports/board_run/selftest_20261120_162450/summary.json). The current bitstream SHA256 matches the board record.
- [Questa](fpga/zedboard/sim/questa/build_run.log): 132 assertions, 0 failures, no X/Z in 4,376 cycles.
- [RTL](p4/reports/verification.json), [HAL](p4/platform_integration/reports/verification.json), [CPU RTL](reports/soc_boot_20261018/verification.json): PASS within the scope of each record.
- Rerun on 22 November on WSL, `--check` PASS: [P2-05](p2/05_soc_integration_verification/reports/regression.json), [P3-01](p3/01_golden_model_vectors/reports/verification.json), [P3-02](p3/02_quantized_mlp_cnn/reports/verification.json), [P3-03](p3/03_systemc_tlm_vp/reports/verification.json), [P3-04](p3/04_trained_workloads/reports/verification.json) (MNIST 99/100, 97/100, three bit-exact backends), [ZedBoard regression](fpga/zedboard/reports/verification.json).
- [IP `npu_zynq:1.1`](ip_package/npu_zynq_v1.1/validation/validation.json): RTL v2 repackaged; SoC built from the IP Catalog achieved +0.533/+0.035 ns, 12,744 LUT, DRC 0; `package_ip.py --check` PASS.
- The ZedBoard driver has had a 2 s timeout in IRQ mode since 22 November (Global Timer PPI 27 wakes WFI, returns `-110`; selftest G9 includes a lost-interrupt case), checked by compilation with `-Werror` and simulation regression.

## Open items

- Isolation on ZedBoard confirms only that the AXI/HP0 boundary is idle: `ddr_fence_ack_i` comes from `bnd_idle_w`, `ddr_idle_i`=1, `ddr_commit_i`=0. There is no evidence yet that all earlier writes have completed in DDR (ADR-003).
- ASIC Nangate45 has synthesis, gate simulation, P&R, SPEF, GDS, DRC and EQY/PDR. Typical meets timing; slow setup −5.910 ns and fast hold −0.0384 ns remain open. SRAM macro/foundry sign-off, LVS, DFT/ATPG, IR/EM and workload power analysis are not yet available. [ASIC status](asic/reports/STATUS.md).
- VCU118 is mentioned in historical documentation, but the fpga/vcu118 directory is absent from the current workspace; artifacts have not been verified.
- CDC/RDC/reset qualification, long-term robustness testing and synchronization of exported documents are needed. Finite testing does not cover every transaction sequence.

The FPGA prototype and MNIST demo have evidence of physical hardware runs. According to the 22 November record, the P2–P4 and ZedBoard suites all PASS with `--check`; IP `npu_zynq:1.1` matches RTL v2 at that baseline. The ASIC is not ready for tapeout. The older CVA6 RTL benchmark has its own platform and measurement scope and must not be mixed with the ARM board results.
