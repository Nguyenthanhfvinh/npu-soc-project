<h1 align="center">NPU SoC Starter Kit</h1>
<p align="center"><strong>An 8×8 INT8 systolic accelerator for CNN inference on Zynq-7020</strong></p>
<p align="center">
  <a href="#trace-viewer">Try the demo</a> ·
  <a href="#results">Explore the results</a> ·
  <a href="#architecture">Understand the hardware</a> ·
  <a href="#project-progress">Track progress</a> ·
  <a href="#build-and-verify">Build and verify</a>
</p>

This project follows a CNN workload from a software reference to SystemVerilog RTL and a physical ZedBoard. The ARM processor dispatches jobs and the programmable logic streams signed INT8 operands through 64 processing elements (PEs). Each PE keeps one INT32 partial sum. You can inspect a single multiply–accumulate in the trace viewer or follow an entire inference through the board reports.

[![Recorded 3×3 RTL trace at edge 174, showing the PE array, operands, live output matrix and selected PE waveform](demos/systolic_viewer/preview.png)](demos/systolic_viewer/README.md)

*At edge 174, PE(1,0) adds −36 to its previous sum of −3 while latching the next product, 54. The waveform shows when each value reaches the accumulator.*

## Trace viewer

Download or clone the repository, then open `demos/systolic_viewer/index.html` in a browser. The two recorded traces run offline.

| To explore | In the viewer |
| --- | --- |
| How one PE computes a dot product | Open **3×3**, select an output cell, and press **Next**. Follow the incoming operands, registered product, and accumulator on the same waveform. |
| How the full array fills and drains | Switch to **8×8** and select **C[7,7]**. Its eight products commit on edges **186–193**, ending at **−6521**. |
| How a scalar loop schedules the same work | Choose **Compare with scalar GEMM**, then **Jump to array finish**. Each step pairs one scalar MAC with one RTL edge. |

**Hướng dẫn nhanh.** Mở tệp `index.html` trong thư mục demo sau khi tải repo. Chọn một ô C rồi bấm trực tiếp lên waveform để xem trạng thái của PE tại nhịp đó. Cả hai chế độ nhân ma trận dùng cùng dữ liệu đầu vào. [Hướng dẫn và nguồn trace](demos/systolic_viewer/README.md)

## Results

### MNIST on a physical ZedBoard

The ARM CPU and the accelerated path produced the same predictions on all **10,000 test images** for each network. The programmable logic ran at **100 MHz**, and the board self-test passed **185/185** checks. Latencies below are the recorded whole-network averages per image. [Board measurements and run evidence](fpga/zedboard/reports/board_run/README.md) · [Baseline results](PROJECT_STATUS_REPORT.md)

| Network | Accuracy | CPU | CPU + NPU | Speedup |
| --- | ---: | ---: | ---: | ---: |
| MLP | 97.45% | 1,519.86 µs | 390.75 µs | **3.89×** |
| CNN | 97.59% | 904.03 µs | 654.25 µs | **1.38×** |

### CIFAR-10 extension

The extension adds convolution window generation, an inline vector unit (VGU), and max-pool and pack. Chained RTL simulation matched the frozen reference on the diagnostic images. The full SoC routed at 100 MHz and produced a bitstream and hardware handoff. Physical CIFAR-10 latency remains an open board measurement. [RTL qualification](p3/09_pool_pack/reports/C_SYSQUAL.md) · [Integration summary](p3/10_integration/E_SUMMARY.md)

| Evidence | Result |
| --- | --- |
| Host reference · 10,000 test images | **77.14%** INT8 top-1 accuracy. [Checkpoint evaluation](p3/05_cifar10_vgu/README.md) |
| Modeled inference · fixed DMA policy | **11.21 ms/image** with software windows → **4.54 ms** with hardware windows → **4.14 ms** with inline pool and pack. The model combines simulated PL cycles under AXI stalls with calibrated ARM execution time. [Window generation](p3/08_window_gen/reports/B_SYSQUAL.md) · [Pool and pack](p3/09_pool_pack/reports/C_SYSQUAL.md) |
| Post-route FPGA implementation | **+0.170 ns** worst setup slack at 100 MHz. The design uses 22,999 slice LUTs, 16,640 FFs, 4 RAMB36 and 14 DSPs. [Final implementation report](p3/10_integration/VIVADO_FINAL.md) |

## Architecture

![Baseline NPU on ZedBoard: ARM control, AXI DMA, ping-pong operand memories, 8×8 compute array and result writeback](reports/do_an_npu/has_assets/so_do/01_kien_truc_NPU.png)

*Baseline GEMM data path. The CIFAR-10 extension adds window generation before compute and VGU/pool processing before writeback; the table below describes the extended path.*

| Stage | Role in the data path |
| --- | --- |
| **ARM control and DMA** | The processor submits a job through AXI4-Lite. AXI DMA brings operands from DDR into ping-pong scratchpads, allowing reads to overlap compute. |
| **Window generator** | For supported convolutions, the hardware forms windows from compact activations, saving the CPU from materializing the expanded input matrix. |
| **Systolic array** | A moves across rows and B moves down columns. Each of the 64 PEs multiplies signed INT8 values and accumulates into INT32. The raw path returns these sums to software. |
| **Vector processing and writeback** | The VGU adds bias, requantizes, clamps or applies ReLU, and packs INT8 results. Optional max pooling writes a dense channel-last tensor for the next layer. |

[Hardware architecture specification](reports/do_an_npu/NPU_IP_HAS_v1.0.md) · [Integrated ZedBoard design](fpga/zedboard/README.md)

## Build and verify

Run the examples from the repository root. The recorded toolchain used Python 3.12
with NumPy, Verilator 5.032 under WSL, QuestaSim 10.7c on Windows, and Vivado 2025.1.
The host regression also uses GCC. [Simulation toolchain](p3/09_pool_pack/reports/C_SYSQUAL.md)
· [FPGA build environment](p3/10_integration/VIVADO_FINAL.md)

<details>
<summary><strong>Run the baseline regression</strong></summary>

From a WSL shell, run the core, subsystem, and MNIST checks with reports directed
to a scratch directory.

```bash
ZB_SIM_OUT=obj/zb_reg python3 -B fpga/zedboard/sim/run_regression.py
```

The runner checks the baseline vectors, control registers, AXI subsystem, and host MNIST
predictions. [Regression runner](fpga/zedboard/sim/run_regression.py)

</details>

<details>
<summary><strong>Replay CIFAR-10 through the RTL</strong></summary>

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

</details>

<details>
<summary><strong>Build the ZedBoard prototype</strong></summary>

From a Windows Command Prompt with Vivado on the path, select a fresh output directory.
The Tcl flow synthesizes, places, and routes the full SoC, then exports the bitstream and XSA.

```bat
vivado.bat -mode batch -nojournal -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 obj/soc_100mhz
```

The script writes reports and board artifacts under the output directory's `hardware/`
subdirectory. [Build script](fpga/zedboard/scripts/build_zedboard_soc.tcl) · [Final build record](p3/10_integration/VIVADO_FINAL.md)

</details>

## Engineering reference

<details>
<summary>Repository map and specifications</summary>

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

| Document | Use it for |
| --- | --- |
| [NPU hardware architecture](reports/do_an_npu/NPU_IP_HAS_v1.0.md) | Core architecture and system interfaces |
| [CIFAR-10 workload contract](p3/05_cifar10_vgu/SPEC.md) | Layer graph, tensor layouts, and numerical behavior |
| [Window generator specification](p3/08_window_gen/SPEC.md) | Input geometry, padding, and software fallback |
| [Pool and pack specification](p3/09_pool_pack/SPEC.md) | Supported pooling shapes and output layout |
| [Board measurement plan](p3/06_upgrade_profile/A2.md) | Staging, paired runs, and result capture |

</details>

<details>
<summary>Verification methods and review evidence</summary>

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

</details>

## Project progress

**Status reviewed: 4 December 2026.** This table summarizes published evidence; this documentation update does not rerun hardware validation. [Project status](PROJECT_STATUS_REPORT.md) · [CIFAR-10 next steps](reports/CIFAR10_RUN_HANDOFF.md)

| Milestone | Recorded progress | Remaining work |
| --- | --- | --- |
| MNIST FPGA baseline | Physical board measurements and 185/185 self-test checks recorded in November | Keep this baseline separate from CIFAR-10 results |
| CIFAR-10 integration | VGU, window generator and pool/pack integrated; qualification and lead decisions recorded | Nine cross-block scenarios remain NOT_RUN |
| Final FPGA implementation | 4 December route: setup +0.170 ns, hold +0.024 ns, DRC 0; endpoint queries and artifact hashes recorded | Stage the exact artifacts for A2 |
| CIFAR-10 board campaign | Measurement plan available; physical latency NOT_RUN | Select 26/29/32 loads, resolve the `pool2` timer attribution, complete A2 preparation and Gate 5 |
| Offline trace viewer | Recorded 3×3 and 8×8 baseline traces with scalar scheduling comparison | Use the pinned baseline for trace verification; the viewer is not a CPU latency benchmark |

**Tiến trình hiện tại.** Phần tích hợp CIFAR-10 và build FPGA đã có báo cáo; phép đo CIFAR-10 trên board vẫn chưa thực hiện. Tiếp theo cần chốt số lượt nạp A2, xác định cách tính thời gian sao chép `pool2`, chuẩn bị đúng artifact và trình Gate 5. Số đo MNIST thuộc chiến dịch board trước đó; thời gian CIFAR-10 hiện là kết quả mô hình.

## Limits and next board measurement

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
