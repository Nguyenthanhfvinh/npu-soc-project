# P1 — Hardware Architecture Specification (HAS)

Input: [P0 baseline V0](../p0/requirements/NPU_SoC_P0_V0_BASELINE.md). V0 uses INT8 × INT8 → raw INT32 GEMM; bias, requantization and activation are handled on the CPU.

| Step | Content | Status |
|---|---|---|
| [P1-01](01_system_architecture/README.md) | SoC Architecture & Interface | HAS R0 and diagram exist; no build or simulation yet |
| [P1-02](02_pe_array_dataflow/README.md) | PE, MAC, Systolic Array & Dataflow | HAS R1 exists; 19/19 Python tests pass in normal and -O modes |
| [P1-03](03_scratchpad_dma/README.md) | Scratchpad Memory & DMA Architecture | R1 — Python verified (29/29 tests; AXI/RTL pending) |
| [P1-04](04_control_csr_integration/README.md) | Control, CSR, Interrupt & System Integration | HAS R1 exists; 28 unit + 11 integration tests pass in normal and -O modes |
| [P1-05](05_performance_has_review/README.md) | Performance Analysis & HAS Review | R1 review exists, 7 workloads; 15 tests pass in normal and -O modes; no hardware sign-off yet |

P1-02 has an output-stationary model with INT8 validation, K≤4096, multi-output tiling and accumulator retention across K chunks. See the [R1 fix report](02_pe_array_dataflow/REVIEW_FIXES_R1.md) and [HAS R1](02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md).

P1-03 R1 has M/N/K valid masks, a packed DDR layout and an address-based read/write scoreboard; 29 tests pass in normal and -O modes, together with 32 cross-check cases against P1-02. See [HAS R1](03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) and the [R1 fix report](03_scratchpad_dma/REVIEW_FIXES_R1.md).

P1-04 R1 has CSR/FSM/IRQ and a bridge that uses the controller's actual actions to drive DDR step by step. The CNN shape M=676,N=8,K=9 is accepted; the mutation, error and reset tests all pass at the behavioral-model level. See [HAS R1](04_control_csr_integration/P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md) and the [R1 fix report](04_control_csr_integration/REVIEW_FIXES_R1.md).

P1-05 R1 has a [HAS review and performance analysis](05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md), CSV/JSON for 7 workloads and 15 tests cross-checked against the earlier models. MLP/CNN figures sum the NPU stages and do not yet include CPU fallback or actual bus costs.

[P2-01 — register ABI and interfaces](../p2/01_register_abi_interfaces/README.md) has been implemented at the MAS/Python level: ABI 1.0, 25 registers, a JSON schema/C header and 28 Python/C tests passing in normal and `-O` modes. [P2-02 R1 — compute/feeder timing and SRAM](../p2/02_compute_timing_feeder/README.md) has connected the per-edge CE model with the P2-01 controller and the reference DDR; 38 tests pass in both modes, none skipped. [P2-03 R1 — AXI DMA](../p2/03_axi_dma/README.md) has connected the full GEMM chain through the AXI model and fixed independent AW/W and the checker; 63 tests pass in each mode. The next step is P2-04 — hardware controller and reset/drain. AXI/Regbus RTL, reset isolation, IRQ routing and full-system timing remain open gates; there is no evidence yet of P1 hardware sign-off or FPGA validation. The original checklist is kept in [P1 → P2 handoff](05_performance_has_review/P2_HANDOFF_DECISIONS.md).
