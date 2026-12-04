# NPU acceleration demo with real data

> Update 22 November 2026: the board has run at 100 MHz, selftest 185/185 and MNIST on 10,000 images. MLP 97.45%, CNN 97.59%; speedup 3.89× / 1.38×. P2–P4 and ZedBoard regressions rerun on 22 November: PASS; the IP package `npu_zynq:1.1` has been repackaged with RTL v2. [Current status and sources](../PROJECT_STATUS_REPORT.md). The older figures, tables and exports below keep their original dates and scope and are not replaced by the new results.

Run from the project root folder, on Windows + Ubuntu WSL:

```powershell
# Build the CVA6/Cheshire + NPU R2 simulator from the current sources
.\demos\mnist_app\run.cmd build
# 10 real images (one image per digit), MLP + CNN, 3 runs/mode
# Then measure 4 GEMMs separately using real activations and weights
.\demos\mnist_app\run.cmd benchmark
# Recheck the latest evidence without rerunning inference
.\demos\mnist_app\run.cmd check
# Open the interactive app: choose an image/model, view measurements or measure a new image
.\demos\mnist_app\run.cmd
```

New results are in `mnist_app/benchmarks/<UTC>/RESULTS.md` and `summary.json`.
`mnist_app/LATEST_BENCHMARK.txt` points to the latest completed result set.
The app finds measurements matching the input/model/sources on its own and does not reuse a cache that no longer matches the RTL.
A rebuild keeps the old simulator in `mnist_app/build_history/`.
The full set comprises 120 inference boots and 24 GEMM boots and can take tens of minutes
because of the full-SoC simulation. Waiting time on the PC is not inference latency.

## Measurement

- The real MNIST images and the INT8 model are already in `p3/04_trained_workloads/artifacts`,
  with a dataset checksum, original image indices and training provenance. Nothing is downloaded or retrained.
- The first available image for each label 0–9 is selected, not chosen by prediction or speed.
- CPU baseline: scalar C with GCC `-O2` on CVA6, not Python on the PC.
- NPU: the CPU packs A, HAL/CSR, AXI DMA, INT8 systolic array, polling, unpack C;
  bias/requant/ReLU/pooling/argmax remain on the CPU and are included in the whole-network time.
- Both the logical weights and the NPU prepacked weights are loaded before the measured region. Boot, GUI,
  drawing preprocessing and golden comparison are outside the measured region.
- Cycles come from `rdcycle` instructions executed on the CPU RTL, with fences at the boundaries.
  3 fresh boots/mode; the median, min/max and every individual measurement are reported.
- `speedup = CPU cycles / CPU+NPU cycles`; less than 1 means the NPU is slower.
  Times in ms converted at 100 MHz are simulated latency, not board measurements.

## Evidence

Each run saves the ELF, input, weights, output, logs, hashes and execution counters.
The whole network checks 5 tensors against an independent golden reference; GEMM compares every INT32 element.
START, DMA and MAC events at the PEs are counted to confirm that the NPU actually computes.
`FAIL`/`CANCELLED` are never presented as successful measurements.

The GEMM benchmark with formula-generated matrices remains in `npu_speedup`; it is a
synthetic check and is not called real MNIST data. The historical tables of 3 November and
15 November are kept separately and do not replace the new R2 evidence.

## Selective runs in WSL

```bash
python3 demos/mnist_app/benchmark_suite.py --digits 7 --repetitions 1
python3 demos/mnist_app/benchmark_suite.py --jobs 12
python3 demos/mnist_app/benchmark_suite.py --check demos/mnist_app/benchmarks/<UTC>/summary.json
python3 demos/npu_speedup/check_results.py --out demos/mnist_app/benchmarks/<UTC>/gemm
python3 demos/npu_speedup/test_real_data.py --out demos/mnist_app/benchmarks/<UTC>/gemm
```

A selective command only verifies the selected images; it does not replace the default 10-image set.
