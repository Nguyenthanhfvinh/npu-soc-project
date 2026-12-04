# NPU SoC Starter Kit

An **8×8 INT8 systolic accelerator** for CNN inference, from SystemVerilog RTL and
software reference models to a Zynq-7020 ZedBoard prototype. The ARM processor
submits matrix multiplication jobs over AXI4-Lite. The NPU fetches operands by DMA
and accumulates signed products in INT32. The CIFAR-10 extension adds convolution
window generation, inline vector processing, and max-pool and pack.

[Explore the demo](demos/systolic_viewer/) · [Hardware architecture](reports/do_an_npu/NPU_IP_HAS_v1.0.md) · [Board results](fpga/zedboard/reports/board_run/README.md) · [Build and run](#getting-started)

## See a matrix product happen

Download or clone the repository and open `demos/systolic_viewer/index.html` in a browser.
The viewer runs offline with two recorded RTL traces. Start with **3×3** to see a dot
product build up in one PE. Switch to **8×8**, select **C[7,7]**, and step through
edges **186–193** to watch its eight products accumulate to **−6521**.

| Preset | Active PEs | Multiply–accumulates | Active RTL window |
| --- | ---: | ---: | --- |
| 3×3 | 9 | 27 | Edges 171–178 |
| 8×8 | 64 | 512 | Edges 171–193 |

Choose **Compare with scalar GEMM** to follow the same inputs through a conventional
three-loop multiplication. Each comparison step pairs one scalar MAC with one RTL
edge. The two schedules produce identical outputs. Physical inference measurements
are reported separately below. [Viewer controls and trace provenance](demos/systolic_viewer/README.md)

**Hướng dẫn nhanh.** Sau khi tải repo, mở `demos/systolic_viewer/index.html`, chọn
ô C và bấm **Next** để theo dõi từng nhịp trên waveform. Chọn **Jump to array finish**
trong chế độ so sánh để xem tại thời điểm mảng hoàn tất, cách nhân tuần tự đã tính
được bao nhiêu phép MAC.

## Project status

| Workload | Evidence | Result |
| --- | --- | --- |
| MNIST baseline | Physical ZedBoard, programmable logic at 100 MHz | On 10,000 images, accuracy was 97.45% for the MLP and 97.59% for the CNN. Both matched the CPU predictions on every image. The board self-test passed 185/185 checks. [Board run report](fpga/zedboard/reports/board_run/README.md) |
| CIFAR-10 upgrade | Host reference, chained RTL simulation, and FPGA implementation | Simulated intermediate tensors and final predictions matched the frozen reference on the diagnostic images tested. The full SoC routed at 100 MHz and produced a bitstream and hardware handoff. The upgrade has yet to run on a physical board. [RTL qualification](p3/09_pool_pack/reports/C_SYSQUAL.md) · [Final route](p3/10_integration/VIVADO_FINAL.md) · [Integration summary](p3/10_integration/E_SUMMARY.md) |

## Key results

| CIFAR-10 metric | Result | Scope and source |
| --- | ---: | --- |
| INT8 top-1 accuracy | 77.14% | Host reference over all 10,000 test images. [Checkpoint evaluation](p3/05_cifar10_vgu/README.md) |
| Latency with software window preparation | 11.21 ms/image | Modeled, VGU enabled. [Window generator comparison](p3/08_window_gen/reports/B_SYSQUAL.md) |
| Latency with hardware window generation | 4.54 ms/image | Modeled, VGU and window generator enabled. [Window generator comparison](p3/08_window_gen/reports/B_SYSQUAL.md) |
| Latency with inline pool and pack | 4.14 ms/image | Modeled, VGU, window generator, and pool and pack enabled. [Pool and pack comparison](p3/09_pool_pack/reports/C_SYSQUAL.md) |
| FPGA resources | 22,999 slice LUTs · 16,640 FFs · 4 RAMB36 · 14 DSPs | Final full-SoC utilization after routing. [Implementation report](p3/10_integration/VIVADO_FINAL.md) |
| Worst setup slack (WNS) | +0.170 ns | Final route at 100 MHz. [Timing report](p3/10_integration/VIVADO_FINAL.md) |

The latency estimates combine simulated programmable-logic cycles under AXI stalls with
a calibrated model of ARM execution time. Both comparisons use the same DMA policy.
Physical end-to-end latency remains unmeasured.

## Architecture

- **Control and data movement.** The processor programs jobs through AXI4-Lite. An AXI DMA
  engine transfers operands and results between DDR and the accelerator. Ping-pong
  scratchpads let one bank receive data while the array consumes the other.
- **Window generator.** For supported convolutions, it reads compact input activations
  and supplies windows to the input scratchpad, avoiding a software-expanded input matrix.
- **Compute array.** The output-stationary systolic array multiplies INT8 operands
  and accumulates each output in INT32. The raw path returns these accumulators to software.
- **Vector unit.** After the final accumulation, the VGU adds bias, requantizes, applies
  clamping or ReLU, and packs INT8 results.
- **Pool and pack.** An optional final stage takes a per-channel maximum and writes a dense,
  channel-last output tensor. The next convolution can use that layout as its window source.

## Repository layout

| Directory | Contents |
| --- | --- |
| [p0/](p0/) | Baseline requirements and feasibility models |
| [p1/](p1/) | Hardware architecture, compute dataflow, scratchpad, and DMA design |
| [p2/](p2/) | Register interface, controller, and microarchitecture contracts |
| [p3/](p3/) | Workload references, CIFAR-10 extensions, and integration evidence |
| [p4/](p4/) | Baseline synthesizable RTL, assertions, and platform integration |
| [fpga/zedboard/](fpga/zedboard/) | Integrated RTL, ARM firmware, board constraints, and build scripts |
| [demos/](demos/) | Offline systolic viewer, MNIST application, and accelerator benchmarks |
| [ip_package/](ip_package/) | Packaged Vivado IP and integration examples |
| [reports/](reports/) | Architecture documentation and historical verification records |

## Getting started

Run the examples from the repository root. The recorded toolchain used Python 3.12
with NumPy, Verilator 5.032 under WSL, QuestaSim 10.7c on Windows, and Vivado 2025.1.
The host regression also uses GCC. [Simulation toolchain](p3/09_pool_pack/reports/C_SYSQUAL.md)
· [FPGA build environment](p3/10_integration/VIVADO_FINAL.md)

### Run the baseline regression

From a WSL shell, run the core, subsystem, and MNIST checks with reports directed
to a scratch directory.

```bash
ZB_SIM_OUT=obj/zb_reg python3 -B fpga/zedboard/sim/run_regression.py
```

The runner checks the baseline vectors, control registers, AXI subsystem, and host MNIST
predictions. [Regression runner](fpga/zedboard/sim/run_regression.py)

### Replay CIFAR-10 through the RTL

Generate the frozen reference export using the checkpoint instructions. In PowerShell,
set `$ref` to that export directory and use fresh output directories for each run.
The example compares hardware pooling enabled and disabled under AXI backpressure.
[Reference export instructions](p3/05_cifar10_vgu/README.md)

```powershell
python -B p3/09_pool_pack/sysqual/run_cifar_chain.py $ref obj/cifar_ship_stall_qs --sim questa --stall --images 0-1 --cells d2on_wgon_pkoff,d2on_wgon_pkon
```

The qualification report includes the larger Verilator replay, runner negative controls,
and the performance-model command. [CIFAR-10 replay script](p3/09_pool_pack/sysqual/run_cifar_chain.py)
· [Reproduction commands](p3/09_pool_pack/reports/C_SYSQUAL.md)

### Build the ZedBoard prototype

From a Windows Command Prompt with Vivado on the path, select a fresh output directory.
The Tcl flow synthesizes, places, and routes the full SoC, then exports the bitstream and XSA.

```bat
vivado.bat -mode batch -nojournal -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 obj/soc_100mhz
```

The script writes reports and board artifacts under the output directory's `hardware/`
subdirectory. [Build script](fpga/zedboard/scripts/build_zedboard_soc.tcl) · [Final build record](p3/10_integration/VIVADO_FINAL.md)

## Verification approach

- **Spec-first tests.** The pool and pack tests derive stimuli and expected values from
  the approved contracts. An independent reference computes convolution, requantization,
  pooling, and output layout. [Reference model and frozen inputs](p3/09_pool_pack/dv/ORACLE_MANIFEST.md)
- **Two simulators.** Verilator replays chained workloads. QuestaSim adds assertions and
  checks for unknown values. The integration record identifies reruns, reused evidence,
  and cases that remain open. [Qualification results](p3/09_pool_pack/reports/C_SYSQUAL.md) · [Integration regression](p3/10_integration/REGRESSION.md)
- **Mutation testing and independent audits.** Deliberate faults challenge the checks.
  Reviewers traced failures to named checks and recomputed scores from the simulation logs.
  [Mutation plan](p3/09_pool_pack/dv/MUTATION_PLAN.md) · [Independent audit](p3/09_pool_pack/reports/C3_AUDIT3.md)
- **Lead review gates.** The project lead records accepted equivalences, waivers, and
  deferred work. Board bring-up requires separate authorization.
  [Pool and pack gate decision](p3/09_pool_pack/GATE4_DECISIONS.md) · [Integration decisions](p3/10_integration/E_SUMMARY.md)

## Documentation index

| Document | Use it for |
| --- | --- |
| [NPU hardware architecture](reports/do_an_npu/NPU_IP_HAS_v1.0.md) | Core architecture and system interfaces |
| [CIFAR-10 workload contract](p3/05_cifar10_vgu/SPEC.md) | Layer graph, tensor layouts, and numerical behavior |
| [Window generator specification](p3/08_window_gen/SPEC.md) | Input geometry, padding, and software fallback |
| [Pool and pack specification](p3/09_pool_pack/SPEC.md) | Supported pooling shapes and output layout |
| [Board measurement plan](p3/06_upgrade_profile/A2.md) | Staging, paired runs, and result capture |

## Limitations and roadmap

- The window generator supports 3×3 convolution with stride 1 and dilation 1. It supports
  up to 1,024 output positions (`M = Hout × Wout`) per job, subject to the other geometry
  limits. Other kernels or strides require software lowering. [Window generator limits](p3/08_window_gen/SPEC.md)
- Inline pooling supports only 2×2 max pooling with stride 2 and no padding. The input to
  the pooling stage must have even height and width. [Pooling limits](p3/09_pool_pack/SPEC.md)
- Nine cross-block interactions remain untested as complete scenarios, including contention
  during window generation and pooled writes. The lead recorded them as open coverage
  limits. [Interaction list](p3/10_integration/PLAN.md) · [Accepted scope](p3/10_integration/E_SUMMARY.md)
- The next hardware milestone is to run matched CIFAR-10 configurations on the ZedBoard
  and measure end-to-end latency and ARM pooling time. [Board measurement plan](p3/06_upgrade_profile/A2.md)

**Author:** Vinh Thanh Nguyen
