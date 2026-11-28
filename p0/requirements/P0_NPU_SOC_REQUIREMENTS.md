> Historical P0-R1 requirements: fused/V1 scope below is superseded for active V0 by NPU_SoC_P0_V0_BASELINE.md. Active p0/reference is now raw INT32/K4096, not this historical fused contract.

# P0 — Configurable RISC-V Tensor NPU SoC: Requirements & Feasibility

**Revision:** P0-R1 | **Date:** 2026-10-14 | **State:** Proposed for review, not signed off  
**Replaces in scope:** P0-R0 CNN-centered requirements; does not modify original artifacts.  
**Design orientation:** independent accelerator IP for FPGA functional validation and potential ASIC implementation.

## 0. Provenance and assumptions

- **[S] External specification/reference:** cited official links in section 12.
- **[D] Engineering decision:** requirements selected by the project, not vendor guarantees.
- **[A] Working assumption:** estimates and provisional parameters that require validation.
- No RTL/FPGA/ASIC performance or compatibility is claimed by this revision.

## 1. System objective [D]

Design a configurable RISC-V **Tensor NPU SoC for AI inference**. CVA6/Cheshire hosts the firmware/runtime and accelerates reusable tensor operations with a custom NPU connected via memory-mapped controls, AXI4 DMA and completion/error interrupts. Support more than one neural-network family without implementing every neural-network operator in hardware.

**End-to-end evidence required**: CPU boots -> runtime loads tensors -> NPU driver submits a GEMM -> DMA transfers operands -> NPU computes -> result is written to system memory -> CPU observes completion -> results agree with quantized reference; repeat within both a small MLP and a small CNN pipeline.

**Not required:** model training, universal inference-graph coverage, a hardware Transformer attention block, Linux driver in the first bare-metal milestone, or measurable ASIC PPA before physical design.

## 2. Workload requirements [D]

| Priority | Workload | Why selected | Passing evidence |
|---|---|---|---|
| Must | Standalone GEMM INT8, including square/skinny/tail shapes | generic tensor-compute primitive | exact integer output and complete DMA transaction sequence |
| Must | Small 2-layer MLP | proves non-CNN neural network inference | end-to-end layer-wise comparison with quantized software baseline |
| Must | Small CNN (e.g. MNIST-like) | exercises convolution lowering and tensor layout | end-to-end layer-wise comparison, Conv mapped to GEMM |
| Should | Small attention subgraph (QK^T -> CPU softmax -> AV) | proves extensibility beyond CNN/MLP | numerical comparison, **not** a Transformer speedup claim |
| Later | MLPerf Tiny workloads | broader standardized benchmarks | benchmark-procedure compliant report, if undertaken |

Reference: ONNX operators (MatMul/Conv/Softmax/LayerNormalization) and MLCommons Tiny, URLs in references.

## 3. Operator contract: accelerator vs software [D]

| Operator | V1 hardware | V1 CPU/runtime | Later expansion |
|---|---|---|---|
| int8 GEMM / matrix dot products | required | driver + reference | batched GEMM, fused kernels |
| Fully Connected | GEMM mapping | reshape / shape checks | workload-aware optimizations |
| Bias, right-shift requantization, clamp, ReLU | desirable fused output stage; required before full model end-to-end claim | same arithmetic in reference | programmable vector engine |
| Conv2D | no dedicated convolution instruction | im2col / packing to GEMM | direct/implicit GEMM lowering |
| Pooling, Argmax | not in compute core | CPU fallback | optional vector/reduction support |
| Element-wise Add/Mul | not required | CPU fallback | vector engine |
| Softmax / LayerNorm | not required | CPU fallback with controlled datatype/precision | reduction/SFU |
| Gather / Scatter | not required | CPU fallback | optional memory engine |
| Training / backward | not supported | not supported | outside present project |

**Rule:** unsupported operators must either be rejected explicitly by the compiler/runtime or scheduled to the CPU with consistent tensor types and scales. Do not silently interpret a float ONNX MatMul as an INT8 hardware operation; use a documented quantization/lowering pass or quantized operators such as MatMulInteger/QLinearMatMul [S].

## 4. Precision & quantization roadmap

### V1a (bring-up numeric contract) [D]

- A and B signed INT8; accumulation signed INT32, optional INT32 bias.
- Zero-point 0 for A and B, output scale via project-defined nonnegative right shift.
- Define exact rounding mode, saturation [-128,127], ReLU order, overflow treatment and intermediate precision; retain the previous P0-R0 numeric contract until replaced by versioned tests.
- Deterministic test vectors must include negative operands, extremes, tail dimensions, K tiling, saturation and shift ties.
- Restrict and validate supported K and bias ranges to avoid undocumented INT32 overflow.

### V1b (model interoperability target; not automatically included in V1a) [D]

- Evaluate asymmetric per-tensor activation zero-points, symmetric per-axis weight quantization, INT32 bias and per-output-channel scaling.
- Adopt *exact, operator-specific* rounding/scale rules for a **declared subset** of ONNX QLinearMatMul or LiteRT kernels; no general LiteRT compatibility claim.
- Bit-exact verification at accelerator boundaries; compare end-to-end model accuracy with the same quantized CPU reference.

**[S]** LiteRT INT8 uses `(q - zero_point) * scale`, commonly asymmetric activations and symmetric weight zero-points, with per-axis weight support in specified operators. This is more expressive than V1a.

## 5. Architecture boundaries [D]

- **Host:** Cheshire with one CVA6 as baseline; bare-metal initial runtime; Linux an expansion milestone.
- **NPU core:** independent tensor compute, register/control, DMA/load-store, scratchpad/accumulator, interrupt and performance counters.
- **Control plane:** Cheshire external Regbus subordinate or suitable AXI-to-register adapter for CPU MMIO to NPU CSR.
- **Data plane:** NPU AXI4 initiator/master connected through Cheshire external AXI4 manager interface to reach system memory.
- **Completion:** DONE and ERROR become external interrupt sources routed through the SoC interrupt logic.
- **CPU fallback:** operator dispatch in software; memory ownership and synchronization explicit.

[S] Cheshire documentation and `cheshire_soc.sv` expose these extension mechanisms (see references). Exact hardware types/widths are config-dependent and **not fixed in P0**.

## 6. Configurability & tentative performance budget [A]

| Candidate | MAC per cycle, ideal | Peak at *assumed* 100 MHz | Local A+B input feed, ideal |
|---|---:|---:|---:|
| PE 4x4 | 16 | 1.6 GMAC/s | 0.8 GB/s |
| PE 8x8 (baseline) | 64 | 6.4 GMAC/s | 1.6 GB/s |
| PE 16x16 | 256 | 25.6 GMAC/s | 3.2 GB/s |

Assumptions: one signed INT8 MAC per PE per clock, 2*N new operand bytes per cycle for a fully-fed N-by-N systolic array, *100 MHz only for order-of-magnitude exploration*. These values are not FPGA frequency, DRAM bandwidth, sustained NPU throughput or verified PE utilization. Tile filling/draining, memory stalls, SRAM banking and non-square workload shapes lower realized performance. Candidate 8x8 and nominal 96 KiB input/weight/output scratchpad from P0-R0 remain **exploration points**, not requirements.

Feasibility requirements:
1. Compare PE 4x4, 8x8, 16x16 with representative square and skinny matrices.
2. Determine scratchpad/accumulator bank widths and tile M/N/K sizes from actual workloads.
3. Determine AXI data/address widths and memory bandwidth from the chosen Cheshire configuration and FPGA target.
4. Specify data layout, strides, alignment and safe buffer lifetimes; define tiling and partial-sum retention.
5. Keep the core portable by isolating vendor-dependent SRAM and clock/reset implementations.

## 7. Software/firmware contract [D]

- Offline tool converts a *declared model/operator subset* to a simple internal execution plan with tensor descriptors and explicit fallback nodes.
- C/C++ bare-metal runtime loads descriptors, resolves layouts/scales, manages buffer ownership, issues NPU commands and handles completion.
- Driver exposes `init`, `submit`, `wait`, `status`, `error`, and later interrupts and multi-job queuing.
- CSR/descriptor ABI should include version, operation type, input/weight/output **DMA** addresses, shape M/N/K, strides, quantization metadata, status and error fields.
- CPU cache coherency is an explicit platform requirement. The Linux phase must use the Linux DMA API rather than cast CPU virtual pointers to bus addresses [S].
- CPU fallback output must use the same quantized semantics where it feeds/consumes INT8 NPU outputs.

**Not required in V1:** whole ONNX Runtime Execution Provider; possible after functional, numeric and memory correctness are demonstrated.

## 8. Requirement set and verification evidence [D]

| ID | Requirement | Acceptance evidence | Priority |
|---|---|---|---|
| REQ-P0-WL-001 | NPU usable by at least MLP and CNN | two end-to-end quantized pipelines | MUST |
| REQ-P0-WL-002 | Optional attention subgraph feasibility | MatMul on NPU + CPU softmax proof | SHOULD |
| REQ-P0-OP-001 | Signed INT8 GEMM, INT32 accumulate | directed/random exact result vs golden model | MUST |
| REQ-P0-OP-002 | Non-multiple PE tile shapes | odd/skinny matrices, masking test | MUST |
| REQ-P0-OP-003 | Unsupported ops fallback or reject | runtime operator-dispatch tests | MUST |
| REQ-P0-NUM-001 | Versioned numerical semantics | documented rounding/overflow/saturation, bit-exact reference | MUST |
| REQ-P0-MEM-001 | Tensors beyond SRAM capacity | K/M/N tiling plus PSUM continuity | MUST |
| REQ-P0-DMA-001 | Active AXI reads/writes and errors | memory scoreboard, bus backpressure/fault tests | MUST |
| REQ-P0-SYS-001 | Host CSR command and IRQ path | CPU MMIO + IRQ test | MUST |
| REQ-P0-SYS-002 | DMA coherency and valid addresses | documented memory ownership/flush or coherent mappings | MUST |
| REQ-P0-SW-001 | Bare-metal inference runtime | model load, scheduler, fallback and NPU command | MUST |
| REQ-P0-PERF-001 | Representative performance metrics | cycle/MAC/bytes/stall counters and report | MUST |
| REQ-P0-PORT-001 | IP portable across FPGA and ASIC flows | vendor-independent core plus technology abstraction | MUST |
| REQ-P0-FMT-001 | Subset of ONNX/LiteRT numerical interoperability | per-op compatibility suite | LATER |
| REQ-P0-VER-001 | Reproducible builds and tests | pinned source revisions, testcase manifest | MUST |

**P0 is not signed off** until all must-have requirements are unambiguous and mapped to test artifacts. These are the *criteria*, not claimed implementation results.

## 9. P0 activities / evidence outputs

1. Create workload inventory: model source/license, exact graph, tensor shapes, operator frequencies, datatype and quantization parameters.
2. Create operator support matrix: hardware, CPU fallback, reject and planned upgrades.
3. Freeze V1a arithmetic reference: independent quantized golden model and test-vector format.
4. Define minimum programming ABI: register/descriptor *fields*, status and error semantics (specific offsets reserved for MAS/P2).
5. Run feasibility analysis: candidate array sizes, SRAM demand, DMA bandwidth and worst-case/skinny utilization.
6. Identify selected SoC revision, simulator/tool versions, target board candidates and clock/memory feasibility; keep unconfirmed decisions explicit.
7. Establish verification plan, acceptance gates, risks and change control with P0-R0/P1-R0.

## 10. Current decision register

| Decision | P0-R1 disposition |
|---|---|
| Use Cheshire/CVA6 | KEEP baseline, subject to build/config feasibility |
| Use Rocket Chip | NOT REQUIRED |
| 8x8 PE, 96 KiB scratchpad | CANDIDATES; no architectural freeze |
| P0-R0 project-specific symmetric quantization | KEEP for V1a bring-up only |
| Required app demo limited to MNIST CNN | REPLACE with MLP + CNN minimum |
| Transformer acceleration | LATER; optional attention subgraph using CPU fallback |
| Vector/SFU blocks | Reserve architectural extensibility, do not implement in V1a |
| R0 HAS document | REVISE after P0-R1 sign-off; do not reuse CNN-only scope unchanged |

## 11. P0 exit gate [D]

P0 can be approved when:
- [ ] V1a scope vs V1b and V2 scope approved by project owner.
- [ ] Reference MLP + CNN models and operator-shape inventory frozen.
- [ ] Golden numeric contract finalized, including unsupported quantization handling.
- [ ] CSR/descriptor requirements and memory/DMA responsibilities specified.
- [ ] Candidate PE/SRAM/AXI sizing and hardware feasibility report reviewed.
- [ ] Every MUST requirement links to future VP/RTL/SoC verification evidence.
- [ ] All critical external dependency revisions and licenses recorded.

No synthesis, board implementation or performance claim is necessary for *P0 requirements review*. Those become later gates.

## 12. Official/reference sources [S]

1. Cheshire official architecture: https://pulp-platform.github.io/cheshire/um/arch/ ; integration: https://pulp-platform.github.io/cheshire/tg/integr/ ; RTL `cheshire_soc.sv`: https://github.com/pulp-platform/cheshire/blob/main/hw/cheshire_soc.sv
2. Gemmini README, systolic array / scratchpad / DMA: https://github.com/ucb-bar/gemmini/blob/master/README.md
3. NVDLA HW Architecture: https://nvdla.org/hw/v1/hwarch.html
4. ONNX operators: https://onnx.ai/onnx/operators/ ; quantized examples: https://onnx.ai/onnx/operators/onnx__MatMulInteger.html ; https://onnx.ai/onnx/operators/onnx__QLinearMatMul.html
5. Google LiteRT INT8 spec: https://developers.google.com/edge/litert/conversion/tensorflow/quantization/quantization_spec
6. ONNX Runtime execution providers: https://onnxruntime.ai/docs/execution-providers/index.html
7. MLCommons Tiny benchmarks: https://mlcommons.org/benchmarks/inference-tiny/
8. Linux DMA API: https://docs.kernel.org/core-api/dma-api.html

### Revision history

- **P0-R0, 2026-10-11:** CNN-centered accelerator, symmetric INT8 GEMM, MNIST-like single demo.
- **P0-R1, 2026-10-14:** multi-model Tensor NPU objective, operator-based execution model, MLP+CNN acceptance, software fallback, quantitative and interoperability gates separated.
