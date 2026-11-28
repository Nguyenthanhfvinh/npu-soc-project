# NPU SoC — P0 Requirements Baseline for V0

**Document ID:** NPU-P0-BASELINE-V0  
**Status:** P0 baseline / candidate for P1 architecture and verification planning  
**Date:** 2026-10-15  
**Project:** Configurable RISC-V Tensor NPU SoC for Multi-Model AI Inference  
**Purpose:** Define an implementable initial system, not an FPGA/ASIC result.

## 1. Terminology and objective

- **P0** is the requirements and feasibility *project phase*.
- **V0** is the initial *product/implementation version*.
- The long-term vision is a configurable NPU used for different neural-network families, rather than a CNN-specific engine.
- **V0 delivery goal:** a CVA6 CPU, memory system, DMA-capable NPU and bare-metal software that jointly execute signed-INT8 GEMM and demonstrate end-to-end MLP and CNN inference by falling back to CPU for unsupported operators.

The CPU/SoC platform is **Cheshire + CVA6**. Rocket Chip is **not** a dependency. Gemmini and NVDLA are architecture references only.

## 2. Decision register

| Decision | V0 baseline | Justification / remaining qualification |
|---|---|---|
| CPU / SoC | Cheshire with CVA6 | Existing RISC-V host and AXI/Regbus extension mechanism [S1][S2] |
| Compute primitive | GEMM / MatMul | Reusable for FC, MLP and Conv2D via `im2col`; many other matrix-heavy workloads [S3] |
| Input operands | signed INT8 x signed INT8 | Low memory/data-movement cost; common accelerator design point [S3][S4] |
| Accumulation and raw result | signed INT32 | Supports accumulation of many signed 8-bit products; aligns with the output type of ONNX `MatMulInteger` [S4] |
| Quantization profile | symmetric zero-points=0, no automatic LiteRT/ONNX compatibility claim | Intentionally limited V0 profile; framework-specific arithmetic requires further specifications [S5] |
| Array architecture | 8x8 systolic array *design baseline* | To be checked against workload utilization, area, timing and bandwidth in P1 |
| Local storage | scratchpad / accumulator memory, parameterized | P1 to decide banks, allocation and capacity; no fixed physical SRAM commitment [S3] |
| CPU control | memory-mapped CSR | Final Regbus adapter/address allocation to be selected in P1 [S2] |
| Data movement | NPU load/store DMA engine as AXI4 initiator (master) | AXI accesses to system memory; avoid CPU copy per tensor element |
| Interrupts | DONE and ERROR | Wired through Cheshire interrupt fabric; exact IRQ assignment in P1 [S2] |
| Software | bare-metal C driver + small custom runtime | Avoid Linux/ONNX complexity before accelerator behavior is proven |
| FPGA/ASIC | RTL technology-independent where practicable; validate on FPGA | Physical resources, macros and performance remain to be measured |

**Status notation:** “Baseline” is an engineering choice for P1 study; it does **not** assert a demonstrated implementation.

## 3. V0 hardware operator contract

### 3.1 Core GEMM

- Operation: `C[M,N] = A[M,K] x B[K,N]`.
- A: row-major, contiguous, signed INT8, shape `M x K`.
- B: row-major, contiguous, signed INT8, shape `K x N`.
- C: row-major, contiguous, signed INT32, shape `M x N`.
- Raw core operation has **no bias, activation, or requantization**. Those steps are performed by CPU software in V0.
- Integer accumulation must be exact for accepted inputs. CPU and RTL reference shall agree *bit-for-bit*.
- The V0 request will reject zero dimensions and unsupported shapes/address alignments instead of silently producing undefined results.
- **Initial system-level numerical bound:** `1 <= K <= 4096` with signed INT8 operands and no inline bias. In the worst signed INT8 positive-product case, `4096 x 16384 = 67,108,864`, which fits in signed INT32. This is an initial safety bound and not a claim that the RTL supports a single 4096-long tile. M and N dimensions, tile K and buffer limits remain part of P1.
- **Large-shape handling:** software tiling is allowed. The division of accumulation between NPU and CPU must be defined before implementation; P1 shall quantify related memory traffic and overhead.

### 3.2 Quantization and model handling

- Hardware GEMM uses *integer-only* operands with zero-point=0 in V0.
- Software may prepare INT8 tensors, apply INT32 bias, choose rounding/saturation and requantize to INT8 for the next layer.
- The **rounding policy, per-layer scales and bit-exact software output** are part of the reference model acceptance contract, not assumed automatically from an external framework.
- The model export path must either convert supported operations into the V0 profile or explicitly fall back to CPU.
- A future release may add asymmetric activation zero-points, per-channel scales, hardware postprocessing and additional arithmetic types [S5].

### 3.3 Explicitly out of scope for V0 hardware

- FP16, BF16, FP32 tensor arithmetic.
- Native Conv2D window generator or direct-convolution engine.
- Vector engine, softmax, layer normalization, pooling, gather/scatter, attention execution, training/backpropagation.
- Full framework compatibility, automatic graph compiler and native ONNX Runtime execution provider.
- Multiple concurrent command queues and multi-tenant scheduling.

## 4. System architecture and interfaces

```text
 AI model / Application
          |
   Custom Runtime
   (operator dispatch)
          |
 Bare-metal NPU Driver (C)
          |
        CVA6 CPU  ----> Interrupt Controller <---- DONE/ERROR
          |
   Cheshire AXI / Regbus interconnect <------ NPU AXI4 Initiator
          |                            |               ^
   System RAM / External Memory       |          NPU DMA/Load-Store
  (input, weights, output, tensors)  |               ^
                                       +--> NPU CSR     |
                                            Controller  v
                                                Scratchpad
                                                    |
                                           8x8 INT8 PE Array
                                                    |
                                              INT32 result
                                                    |
                                               Writeback
```

The drawing is logical, not a literal placement or wiring diagram. NPU control uses an external mapped register target; its read/write DMA uses the AXI4 manager/initiator port. System memory can be modeled RAM in simulation and board-dependent memory in FPGA integration. Cheshire documentation describes external AXI manager and AXI/Regbus subordinate ports [S2].

**V0 driver requirements:** `START`, `BUSY`, `DONE`, `ERROR` semantics, error code and timeout; data buffers must be DMA-addressable with correct CPU/DMA visibility. Linux DMA APIs are a later driver reference, not assumed available in bare metal [S6].

## 5. Workload acceptance matrix

| Workload | NPU part | CPU / software part | V0 acceptance |
|---|---|---|---|
| Standalone GEMM | INT8 x INT8 -> INT32 | Test setup, DMA buffers | Required; bit-exact vs Python golden model |
| MLP | Fully connected GEMMs | ReLU, bias, requantization, inference orchestration | Required; model outputs match defined quantized reference |
| Small CNN | Conv lowered to GEMM | `im2col`, pooling, ReLU, quantization | Required as end-to-end multi-model demonstration |
| Attention subgraph | Optional MatMul | Softmax and any normalization | Research-only, not a V0 sign-off gate |

For MLP/CNN, the first acceptance criterion is functional agreement per layer and for the end-to-end output. **No guaranteed network accuracy or acceleration factor is asserted before training/quantization and measurement.**

## 6. Traceable requirements

| Requirement ID | Requirement statement | Verification evidence / pass rule |
|---|---|---|
| P0-SYS-001 | CVA6 can read/write NPU CSR over mapped bus | Bare-metal smoke test; read ID, write/read configuration |
| P0-SYS-002 | NPU receives buffer addresses and dimensions | Driver/RTL/VP configuration tests |
| P0-CMP-001 | Signed INT8 GEMM, INT32 exact raw output | Golden vectors including negatives, extremes, and random tensors |
| P0-CMP-002 | Non-multiple-of-array dimensions supported via tiling | Tests with tails in M, N, K |
| P0-CMP-003 | Unsupported requests fail explicitly | Invalid shape, alignment, illegal START, error recovery |
| P0-MEM-001 | Input/weight loads and output stores occur via DMA | AXI traffic monitor and memory contents comparison |
| P0-MEM-002 | CPU can observe DMA-completed results | Bare-metal cache-maintenance/coherence protocol test |
| P0-CTRL-001 | Status/interrupt semantics are deterministic | DONE/ERROR, clear, reset, busy tests |
| P0-SW-001 | Standalone C driver submits GEMM without manual per-element copy | Runtime smoke test |
| P0-AI-001 | MLP model executes correctly end-to-end | Per-layer and final-output reference comparison |
| P0-AI-002 | CNN executes using GEMM + CPU fallback | Per-layer and final-output reference comparison |
| P0-VER-001 | Reference model, VP and RTL share one numerical/command contract | Cross-model regression vectors; written spec/version |
| P0-PERF-001 | Performance data can be recorded | Cycles, DMA bytes, utilization/stalls where instrumented |
| P0-PORT-001 | NPU core avoids hardwired FPGA vendor primitives | Synthesis/code review; vendor adapters at top-level |

## 7. Ordered implementation and deliverable gates

**P0 (this document):** approve objective, work scope and test requirements.  
**P1 HAS:** architecture, PE size alternatives, memory banking/capacity, bandwidth, address decoding, CSR bus and system memory selection.  
**P2 MAS:** module boundaries, exact register map, DMA behavior, state machines, reset/IRQ, clock domains, numeric/tile ABI.  
**P3 Golden Model + VP:** Python GEMM/MLP/CNN references; SystemC/TLM CSR/DMA/compute behavioral model.  
**P4 RTL:** compute, memory, DMA, CSR, unit/SoC verification.  
**P5 SoC integration:** CPU firmware operates NPU through Cheshire; initial memory and interrupt paths work.  
**P6 AI runtime:** bare-metal end-to-end inference and CPU fallback; Linux and ONNX integration are later options.  
**P7 FPGA validation:** measure function, timing, resources, actual bandwidth and speedup; ASIC feasibility after FPGA evidence.

## 8. Items left open by design for P1

1. PE organization: keep 8x8 or revise after resource/utilization analysis against 4x4/16x16.
2. Whether output and partial-sum storage share SRAM; number and size of banks.
3. NPU DMA internal microarchitecture; AXI widths/IDs, burst restrictions and ordering.
4. Actual Cheshire configuration, extension port wiring, memory selection and physical FPGA board.
5. CSR base address, bit fields, IRQ line, buffer alignment and error codes.
6. Hardware/firmware K-tiling ownership; support for accumulations across multiple tiles.
7. Post-processing quantization convention and concrete trained/quantized MLP/CNN models.
8. Performance targets once clock frequency, memory bandwidth, FPGA part and workload are known.

**P0 sign-off means that P1 is authorized to start with this baseline. It does not mean that the open items above are already solved.** Any functional changes to the GEMM arithmetic/profile or system scope must update this baseline and the corresponding test requirements.

## 9. External references (verified authoritative sources)

- [S1] PULP Cheshire source and project description: https://github.com/pulp-platform/cheshire
- [S2] Cheshire architecture and memory/interconnect/interrupt reference: https://pulp-platform.github.io/cheshire/um/arch/
- [S3] UC Berkeley Gemmini documentation, input/accumulator types and scratchpad: https://github.com/ucb-bar/gemmini
- [S4] ONNX `MatMulInteger` spec: https://onnx.ai/onnx/operators/onnx__MatMulInteger.html
- [S5] Google AI Edge LiteRT INT8 quantization specification: https://developers.google.com/edge/litert/quantization/quantization_spec
- [S6] Linux kernel dynamic DMA mapping guide (for future Linux driver): https://docs.kernel.org/core-api/dma-api-howto.html

**Attribution:** all numerical limits, feature/version scope, project requirement IDs and acceptance criteria in this document are engineering decisions or calculations for this project; the references establish component capabilities and relevant external specifications. No RTL, FPGA or ASIC validation is claimed.
