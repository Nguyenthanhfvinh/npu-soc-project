# CVA6 CPU and CPU + NPU demo

**The new flow uses real MNIST data:** see the [general guide](../README.md).
Run `..\mnist_app\run.cmd benchmark` to measure both the whole network and 4 GEMMs from
trained activations/weights. The formula-generated matrices in
`run_benchmark.py` are a synthetic check. The 3 November results below are history;
the checker rejects them if the current firmware differs from the measured version.

The demo measurements below keep the 3 November baseline and their own scope. The historical R2 benchmark
of 15 November has fences at the phase boundaries: [method and results](../../reports/benchmark_20261111/README.md).
The two sets of measurements are not merged into a single R1/R2 comparison.

Set up and run on the machine on **3 November 2026**: RISC-V firmware benchmark
on the real CVA6/Cheshire RTL and NPU waveform in **QuestaSim 10.7c**.
The NPU uses the existing V0 core unchanged: INT8 × INT8 → INT32, 8×8 PE array, DMA/CSR/IRQ.

## Measured results

| GEMM M × N × K | CPU-only | CPU + NPU | CPU / NPU |
|---|---:|---:|---:|
| 1 × 8 × 64 | 7,942 cycles | 17,616 cycles | 0.451× |
| 8 × 8 × 64 | 52,456 cycles | 25,915 cycles | **2.024×** |
| 13 × 10 × 65 | 106,380 cycles | 53,836 cycles | **1.976×** |
| 16 × 16 × 128 | 386,631 cycles | 81,548 cycles | **4.741×** |
| 32 × 32 × 128 | 1,533,917 cycles | 244,641 cycles | **6.270×** |

Each mode/case was run twice: **20 CPU boots**, results bit-exact against the independent Python
golden reference and repeated cycle counts match. With the 100 MHz model clock, the largest case
corresponds to **15.339 ms → 2.446 ms**. Small cases are slower because of the NPU call overhead;
full tiles and more MAC operations make better use of the 64 PEs.

CPU+NPU measurements **already include pack A, HAL/CSR, DMA, compute, polling and unpack C**.
The static B weights are prepacked offline, as in the existing inference pipeline. CPU-only
uses scalar C GEMM compiled with GCC `-O2`, caches enabled, identical logical data. Each sample
boots fresh; HAL initialization, result output and golden comparison are not included in the measured time.
This is not a comparison against a CPU using an optimized GEMM/SIMD library. This is GEMM
in RTL simulation with the stated DDR model, not a whole-network speedup or
a time measured on an FPGA. The individual phases are in [RESULTS.md](results/RESULTS.md).

## Open the waveform right away

From a terminal in `D:\Study\doan2\npu`:

```powershell
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd gui
```

Or open the demo folder in Explorer, type `cmd` in the address bar and run
`run.cmd gui`. No change to the PowerShell ExecutionPolicy is needed.

Questa compiles the RTL, runs the 8×8×64 case and then keeps the waveform window open. The added groups:

1. **Clock and result**: 10 ns clock, status, IRQ, `passed`.
2. **DMA and controller**: LOAD_A → LOAD_B → COMPUTE → COLLECT → STORE_C;
   AXI read/write signals.
3. **64 PEs computing in parallel**: accumulators PE(0,0), (0,1), (1,0), (7,7).
   Zoom into the `comp_active=1` section to see data flowing through the systolic array.
4. **Collect and store**: gathers the accumulators and writes C back to memory.

The transcript must contain `PASS: production NPU RTL ...`, `64 exact outputs`,
`reads=128 writes=32` and `PASS: NPU SVA failure count = 0`.
`passed` rises to 1 and IRQ DONE is asserted. This case uses a simple AXI memory to view the
datapath: **358 cycles** from the testbench START transaction to DONE; this
number is not used in place of the CVA6 firmware latency in the table above.

The generated wave is at `questa_build/npu_demo.wlf`. To rerun in the same session,
type `restart -f` and then `run -all` in the Transcript.

## Rerun the comparison

```powershell
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd benchmark
```

The command uses Ubuntu WSL, the `riscv64-unknown-elf-gcc` compiler and the existing simulator
`/home/vinh/npu-tests/cheshire-boot-build/npu_cheshire`. It takes a few minutes;
it records the ELF, disassembly, fixtures, counters, logs and SHA256 in `results/`.
The benchmark firmware is separate and does not overwrite the old regression firmware/evidence.

Other commands:

```powershell
# Compile and run Questa in batch mode
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd questa
# Check hashes, results and the speedup computation without rerunning the CPU
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd check
# Run Questa, the benchmark and the result check
.\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\run.cmd all
# Check results and rerun Questa, also checking the waveform/SVA paths
python .\NPU_SoC_P0_Starter_Kit\demos\npu_speedup\verify_setup.py
```

The two repetitions use fresh boots and the same measurement order; they are not hardware performance
statistics. The NPU+driver part of the detailed table spans from submit until the HAL poll
confirms completion; that number is not published separately as pure compute time.

## Project status and remaining limits

[The 30 October review](../../reports/project_review_20261030/REVIEW.md) is the version before
the fixes. [The updated record](../../reports/project_completion_20261030/STATUS.md)
records that FPGA CUT=1 meets 100 MHz timing and that the CPU regression on the correct checkpoint PASSes.
This demo benchmark uses the existing baseline CVA6 simulator, **not** a simulation of the
post-route netlist or a re-acceptance of the FPGA CUT=1 checkpoint.

What was completed on the machine here is running the NPU and demonstrating the GEMM speedup.
Boot/measurement on the VCU118, physical reset/DDR qualification and the formal ASIC gates
still belong to the [part that needs hardware/PDK](../../reports/project_completion_20261030/EXTERNAL_QUALIFICATION.md).
No bitstream was generated or loaded and no timing constraints were changed in this demo round.
