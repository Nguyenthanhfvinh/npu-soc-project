# MNIST · NPU Lab

**R2 benchmark with real data:** see the [general guide](../README.md).
The launcher is inside the project: `demos\mnist_app\run.cmd`.
The `build`, `benchmark` and `check` commands respectively rebuild the simulator, measure 10 images
for MLP/CNN (3 runs/mode) together with 4 real GEMMs, and check the latest results.
Old simulators are saved in `build_history`; a cache that no longer matches the RTL is rejected.

The desktop app runs locally on Windows and uses the bundled Python/Tkinter. No
pip, Internet or FPGA board is needed to try it. The model comes from the trained INT8 MNIST
set in the project; nothing is retrained when the app opens.

## Open the app

Double-click **`demos\mnist_app\run.cmd`**, or from a terminal in the project root folder:

```powershell
.\demos\mnist_app\run.cmd
```

The app opens with the sample image of the digit 7, the recognition result and the executed RTL measurement for exactly
that image/model. New measurements are saved in `runs/`; they are reused only when the input,
model, sources and artifact hashes still match. The “Saved measurement” line shows the run date and time.

## Try it

1. Select **MLP** or **CNN**.
2. Select a digit 0–9 and press **Sample / Next sample**, or press **Clear** and use the mouse
   to draw a large digit in the center of the canvas. You can also **Open image…** PNG, GIF, PGM or PPM.
3. Press **Recognize**. The app runs the INT8 reference model on the PC CPU,
   and shows the predicted digit and the three largest logits. Logits are raw INT32 scores,
   not probabilities or calibrated confidence.
4. Press **Measure CPU / NPU · RTL** to take a new whole-network measurement for the current image.
   Each run can take a few minutes because the CPU/hardware must be simulated. The app stays
   responsive; the **Cancel measurement** button stops the job and keeps the logs. Closing the app also requests that
   the running measurement stop.
5. Use **Save JSON…** to export the input image, the prediction and the available measurement evidence.
   If RTL has not been measured, the `rtl` field in the report is `null`; no fake numbers are created.

Sample images use the existing tensor as is. Drawings/imported images are reduced to a 20-pixel
bounding box, centered by center of mass in a 28×28 frame, and then converted to INT8
with `pixel >> 1`. The model was trained on MNIST, so freehand drawings or photos
with a different distribution may be misrecognized.

## Three kinds of time are distinguished

- **INT8 reference on PC**: run time of the Python golden model on the PC;
  only for a quick image and model check, not used as the NPU speedup baseline.
- **CVA6 CPU / CPU + NPU**: `rdcycle` cycles from RISC-V firmware actually running
  on the CVA6/Cheshire RTL, converted at the 100 MHz model clock.
- **Simulation waiting time on the PC**: the time the user waits for the compiler and
  simulator. This is not the network's latency on an FPGA.

The RTL measurement runs two separate boots with the same input/model:

| Mode | GEMM | Remaining parts |
|---|---|---|
| CPU | Scalar C with GCC `-O2` on CVA6 | The CPU does everything |
| CPU + NPU | NPU RTL INT8 × INT8 → INT32 | The CPU performs im2col, bias, requant, ReLU, pooling and argmax |

The measured time covers the whole network from the prepared 28×28 tensor: im2col (CNN),
GEMM1, postprocessing, GEMM2, bias and argmax. In NPU mode, GEMM already includes
pack A, HAL/CSR, DMA, polling and unpack C. The logical weights for the CPU and the B matrix
prepacked for the NPU are both loaded beforehand, outside the measured region. Startup, HAL initialization,
image drawing/normalization, golden comparisons and file transfer through WSL are not part of
inference latency. Power, board timing and a CPU using an optimized
GEMM/SIMD library have not been measured.

The firmware outputs 5 tensors: first-layer raw, first-layer ReLU, final FC input, final FC raw
and logits. The backend compares every byte against the independent golden reference and checks the prediction,
counters and NPU traffic (CPU-only must not write through the NPU). A result is PASS only
when both modes and all 5 tensors match.

## Current results — 18–19 November 2026

Sample image of the digit 7 (`validation_i8.bin`, index 70), full-network RTL:

| Model | CVA6 CPU | CPU + NPU | CPU / NPU |
|---|---:|---:|---:|
| MLP 784 → 100 → 10 | 1,051,196 cycles / 10.512 ms | 479,041 cycles / 4.790 ms | **2.194×** |
| CNN Conv3 valid 8 → ReLU → Pool2 → FC10 | 2,810,709 cycles / 28.107 ms | 2,478,650 cycles / 24.787 ms | **1.134×** |

These are the medians of 3 runs/mode for the image of the digit 7. The full set uses 10 fixed images, one
per digit, with 120 inference boots and 24 GEMM boots, all arithmetically PASS.
Accuracy on the 10 images is MLP 9/10, CNN 8/10; this differs from the 100-image evaluation set of P3.
See the [benchmark report](../../reports/benchmark_real_mnist/README.md) and the
[per-image/per-layer results](benchmarks/20261118_164611/RESULTS.md).
Two tests with fake images/weights (including checksum updates), 10 app tests and the independent audit PASS.
The CNN case shows that CPU processing and data transfer/packing can
take most of the total time; the 6.27× GEMM figure is not used in place of the whole-network
speedup. The app keeps the result even when the NPU is slower than the CPU.

Current records:

- [MLP sample 7](runs/validation_mlp/result.json)
- [CNN sample 7](runs/validation_cnn/result.json)
- [GUI → WSL → CPU/NPU → GUI flow check and measurement cancellation](INTERACTIVE_VALIDATION.json)

## Environment and diagnostics

- Tested with Python 3.12 + Tk 8.6 on Windows. Quick recognition uses the Python
  standard library and the existing model artifacts.
- RTL measurement uses Ubuntu WSL, `riscv64-unknown-elf-gcc` and the clean simulator at
  `rtl_build/npu_cheshire` in the app folder. `rtl_build/manifest.json` binds the
  binary SHA256 to the RTL sources, the harness and the snapshot of upstream inputs.
- The NPU RTL is the existing core through the baseline CVA6 simulator; this is not a simulation of the
  post-route CUT=1 netlist or a board measurement. The app firmware is separate in
  `firmware.c` and does not overwrite the old regression firmware.
- On errors, see `app.log`, `runs/<measurement run>/worker.log`, `compile.log`,
  `cpu.log`, `npu.log` and `result.json`. The app can still do quick recognition on the
  PC when WSL is not available.

```powershell
# Open with a console to see Python errors
.\MO_APP_MNIST.cmd console
# Tests for preprocessing, model binding, cache, PNG images, export and UI state
.\MO_APP_MNIST.cmd test
# Recheck one RTL record; does not rerun the simulation
python .\NPU_SoC_P0_Starter_Kit\demos\mnist_app\rtl_backend.py --check .\NPU_SoC_P0_Starter_Kit\demos\mnist_app\runs\validation_mlp\result.json
```

Model source, training provenance and data license:
[P3-04 trained MNIST](../../p3/04_trained_workloads/README.md).
The MNIST subset by Yann LeCun and Corinna Cortes keeps the attribution and the
CC BY-SA 3.0 terms of the original dataset in the project.

## Verifying the RTL path and preventing reference results from being mistaken for RTL results

After the independent audit, the app accepts only the binary from the current clean build.
The cache checks the NPU/SoC RTL sources, simulator binary, ELF, input data,
5 tensors, binary counters and execution JSON. Records from before the checks were
tightened are kept as history; hashes are not updated by hand to make them PASS.
Reopen the app after a code update to use the new checker.

The interface clearly shows **Python reference on PC** when only Recognize is pressed.
After a verified measurement/cached result, the displayed digit comes from the
prediction field output by the NPU firmware and the label changes to **Verified NPU RTL
result**. MACs are counted at the RTL PEs, not inferred from UI waiting time.

MLP must have exactly 79,400 MACs and CNN 62,192 MACs in NPU mode; CPU mode must have
0 NPU MACs. Both modes must retire 6 rdcycle and 2 rdinstret instructions.
The demo uses polling, so there is no ISR claim/complete; the firmware outputs these fields
as 0. The measurement boundary is still the whole network, before golden comparison and export.

`LATEST_AUDIT.txt` points to the audit set, which comprises a fresh run from RTL, inference without loading
the golden reference into the CPU/NPU, a deliberately corrupted golden reference, changing only the NPU packed weights, and
an attempt to inject an unverified simulator. The conclusion report and the log of each
control are kept next to the app code. This is scoped simulation execution evidence,
not a proof for every input or an FPGA board acceptance.
