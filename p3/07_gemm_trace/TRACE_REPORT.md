# GEMM efficiency on the ZedBoard subsystem RTL

**Decision requested.** Qualify the existing TRIM_K and DMA_PIPE settings in the CIFAR firmware before changing the datapath. On diagnostic image 0 the five VGU-path GEMMs fell from 421,436 to 324,932 PL cycles (−22.9%) with nominal HP0 and from 720,236 to 409,350 (−43.2%) with stalled HP0. Every packed output byte matched. For single-image convolution, the next hardware candidate is local B reuse. For independent FC requests that can wait for a batch, eight rows can already share the array.

## CIFAR-10

Each entry sums controller start-to-completion cycles for one invocation per layer. The VGU configuration enables VGU on conv1–4 and returns raw INT32 from fc10 in both paths, as specified by VGU-W-04. Gate 3b issues the baseline jobs with DMA options off. The paired runs change only bits 2 and 3 of EXT_CTRL. The two options were measured together. [Numerical contract](../05_cifar10_vgu/SPEC.md) · [Qualification](../05_cifar10_vgu/reports/vgu_qualification.md)

| HP0 model | Five-job path | Baseline cycles | TRIM_K + DMA_PIPE cycles | Cycles saved | A+B read bytes, before → after | C write bytes |
|---|---|---:|---:|---:|---:|---:|
| Nominal | Raw | 495,164 | 363,332 | 131,832 | 2,162,688 → 1,650,688 | 197,120 |
| Nominal | VGU | 421,436 | 324,932 | 96,504 | 2,162,688 → 1,650,688 | 49,664 |
| Stalled | Raw | 801,442 | 455,205 | 346,237 | 2,162,688 → 1,650,688 | 197,120 |
| Stalled | VGU | 720,236 | 409,350 | 310,886 | 2,162,688 → 1,650,688 | 49,664 |

### Where the cycles go

The two columns of cycle pairs give raw / VGU totals on nominal HP0. The attribution columns refer to the VGU path with both DMA options enabled, including raw fc10. A and B are exposed load-stage cycles while compute is inactive. Store counts only writes preceding a further tile. Utilization is actual useful MACs divided by 64 times total job cycles.

| GEMM (M × N × K) | Baseline raw / VGU | DMA options raw / VGU | Compute active | A wait | B wait | Collect | Store before next tile | Useful PE utilization |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| conv1 1024 × 16 × 27 | 95,744 / 71,168 | 56,832 / 44,032 | 11,264 | 8,192 | 8,192 | 9,728 | 6,120 | 15.70% |
| conv2 1024 × 16 × 144 | 173,312 / 148,736 | 129,792 / 116,992 | 49,920 | 17,664 | 32,256 | 9,728 | 6,120 | 31.51% |
| conv3 256 × 32 × 144 | 86,656 / 74,368 | 64,896 / 58,496 | 24,960 | 8,832 | 16,128 | 4,864 | 3,048 | 31.51% |
| conv4 256 × 32 × 288 | 128,896 / 116,608 | 102,528 / 96,128 | 47,744 | 8,832 | 30,720 | 4,864 | 3,048 | 38.35% |
| fc10 1 × 10 × 2048 | 10,556 / 10,556 | 9,284 / 9,284 | 5,184 | 138 | 3,672 | 68 | 78 | 3.45% |

Conv1 has only 27 K steps. In baseline raw mode, C stores before the next tile consume 35,190 cycles and the two reads consume 39,936 exposed cycles together. With VGU and both DMA options, collection takes longer than either individual read stage. For conv2–4, the largest exposed load stage is B. On stalled HP0 those B waits grow to 47,642, 23,918 and 51,904 cycles respectively. Across the five optimized VGU jobs, 56,018 cycles have an outstanding read, a ready DMA, missing RVALID and an inactive PE engine. That wait is included in the A/B attribution.

Conv1's trimmed read requests split into 512 bursts of 128 bytes and 512 of 88 bytes, averaging 108 bytes/burst. Conv2–4 use 128-byte read bursts throughout. Raw conv1 issues 512 write bursts of 128 bytes. VGU conv1 issues 256 of 64 bytes. The final FC reads 65,536 bytes in 512 bursts for just 20,480 useful MACs. One M row and ten columns across two N tiles limit useful spatial occupancy to 10/128 (7.81%) even before fill, drain or memory wait. [Nominal counters and burst histograms](hp0_nominal.csv) · [Stalled counters](hp0_stalled.csv)

### Legacy and tail workloads

All cycle columns below use nominal HP0. MNIST uses Turbo A-broadcast, TRIM_K and DMA_PIPE with raw INT32 C. This measures the raw convolution that precedes ARM pooling in the historical workload. The odd shapes exercise ordinary ABI packing with both DMA options.

| Job (M × N × K) | Cycles | A / B wait | Compute active | Collect | Store before next tile | Useful PE utilization |
|---|---:|---:|---:|---:|---:|---:|
| MLP fc1 (1 × 100 × 784) | 24,661 | 897 / 9,048 | 13,065 | 442 | 936 | 4.97% |
| MLP fc2 (1 × 10 × 100) | 776 | 138 / 140 | 268 | 68 | 78 | 2.01% |
| CNN conv (676 × 8 × 9) | 14,280 | 1,190 / 1,190 | 2,210 | 2,890 | 6,552 | 5.33% |
| CNN FC (1 × 10 × 1352) | 6,280 | 138 / 2,418 | 3,452 | 68 | 78 | 3.36% |
| 9 × 9 × 1 | 576 | 24 / 24 | 72 | 136 | 234 | 0.22% |
| 1 × 10 × 65, dirty padding | 706 | 138 / 138 | 198 | 68 | 78 | 1.44% |
| 17 × 19 × 65 | 3,177 | 621 / 621 | 891 | 306 | 624 | 10.33% |

MLP fc1 accounts for 24,661 of 25,437 PL cycles. B delivery and unused PE rows dominate the opportunity. All single-row FCs have zero repeated B commands across M tiles. The CNN conv has 84 repeated B loads (6,048 bytes), but just 1,176 exposed cycles on those loads versus 6,552 blocked by non-final stores. The 9 × 9 × 1 case spends 370 cycles in collection and non-final stores alone. The 17 × 19 × 65 case has 1,242 cycles of exposed A+B loads.

Eight independent MNIST validation inputs run as M=8 take **24,661 + 776 = 25,437 cycles for all eight** on nominal HP0. Both GEMMs transfer the same number of HP0 bytes as the single-image jobs. The eight rows occupy previously padded lanes. The batch produces 635,200 useful MACs (39.02% utilization across the pair). Eight independent launches per layer would require 203,496 nominal PL cycles, giving a saving of 178,059 PL cycles per batch. Stalled HP0 gives 33,389 cycles per batch and 33,360 for the single-image pair at its sampled stall phase. The batch needs eight ready inputs, eight live activation rows and post-processing for each row. Request queue time and ARM costs are outside these measurements.

The 20 November board CSV contains 10,000 images and averages 33,048.0465 MLP PL cycles. At the recorded 100 MHz the summary reports 330.48 µs PL in a 390.75 µs path (84.6%). The simulated totals above are specific to the two TB memory models. No host or ARM timing conversion was used. [Historical CSV](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv) · [Board summary](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json) · [Board evaluation](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md)

## Decision package

1. **Qualify both existing DMA options on CIFAR first (recommended).** The measured VGU savings are 96,504 nominal and 310,886 stalled PL cycles per five jobs. The hardware already implements the options, so this needs zero additional PL resources. A firmware qualification should check capability detection, keep the ABI 1.0 512-byte chunk spacing, enable the bits on raw and VGU dispatch, and verify chained intermediate tensors. MLP batching is a separate, zero-additional-RTL option for throughput-oriented clients.
2. **Prototype B retention for single-image throughput.** With the DMA options on, 2,008 repeated logical B commands account for 776,016 bytes per CIFAR image. Their measured exposed cycles are 8,128 / 32,004 / 15,624 / 29,760 for conv1–4 on nominal HP0. An ideal resident-bank model replaces each repeated stage with one exposed hit cycle and changes no other stage. Its first-order saving is **83,508 nominal cycles** or **131,663 stalled cycles** on the VGU path. Actual savings depend on the new schedule and HP0 arbitration. Retaining all N×K chunks across M in conv4 needs 20 slots × 512 B = 10 KiB with padded addressing. Estimated storage is three RAMB36 in 512 × 64 configurations plus valid bits, address selection and a compute-input mux. Require an explicit per-job guarantee that B is shared across M, invalidate on new job/reset/abort, and preserve the existing generic packed-input path for other jobs and capacity misses.
3. **Overlap C store with the next tile if raw output matters.** Under the optimistic assumption that the whole non-final C write overlaps useful next-tile work, the nominal ceilings are **59,670 raw / 18,414 VGU cycles** per CIFAR image with DMA options on. Corresponding stalled ceilings are 72,777 / 24,075. A second 32 × 64-bit C bank costs 2,048 storage bits, plus descriptor and ownership state. Realizing the ceiling requires independent read/write progress, sufficient HP0 bandwidth and enough work in the following tile. Retire after the final B response and preserve error/abort ordering.
4. **Keep the four-entry read window for these jobs.** The largest aligned read command is 512 bytes, or four 128-byte bursts. Measured occupancy peaks at four with DMA_PIPE and at two for trimmed conv1. Estimated gain from depth eight alone is zero for these aligned jobs with one command in flight. A queue of future commands could change that result, with additional descriptor storage, bank hazards and recovery state. The 56,018 exposed R-wait cycles include DRAM-model latency and data-channel gaps that extra entries alone cannot remove.

The hardware estimates are alternatives and their savings overlap. A production change requires a project-lead decision and new functional and implementation evidence. Experimental RTL, Vivado OOC resource measurement, timing closure for candidates and board execution were **NOT_RUN**. The relevant existing routed baseline and accepted resource deviation are in [Gate 2 Amendment 1](../05_cifar10_vgu/GATE2_DECISIONS.md).

## Reproduction and counter definitions

Run from the repository root with Python, NumPy and QuestaSim 10.7c on PATH. Supply the issue #3 evaluation directory or its official CIFAR-10 archive. An already extracted 3,072-byte diagnostic image 0 in signed NHWC order is also accepted. The measured run used the lossless test image from the pinned dataset mirror and checked its signed-byte SHA-256 plus all nine resulting CIFAR output digests against the Gate 3b record. [Dataset revision](https://huggingface.co/datasets/uoft-cs/cifar10/tree/0b2714987fa478483af9968de7c934580d0bb9a2) · [Frozen output digests](../05_cifar10_vgu/reports/qual_evidence/layer_cosim_questa_100img.json)

```powershell
python -B p3/07_gemm_trace/run_trace.py $cifarInput $freshNominal
python -B p3/07_gemm_trace/run_trace.py $cifarInput $freshStalled --stall
python -B p3/04_trained_workloads/verify_trained.py --check
```

On base `fd85deb`, both trace commands exited 0, each checking 27 complete C spans including padding and the existing TB's 4 KiB trailing guard. The first logged 1,660,917 cycles and the second 2,453,281 over their entire mixed job lists. Each simulation ended with 0 errors and 2 existing tensor-mover port-kind warnings. The individual CIFAR jobs use reference layer inputs to isolate timing. The scope is per-job parity; chained network inference and accuracy come from the earlier qualification. MNIST uses the trained oracle for the first validation image and the first eight for the batch experiment. The separate `--check` exited 0 and validated the saved 100-image-per-network legacy records. [Independent MNIST oracle](../04_trained_workloads/trained_golden.py) · [Golden tail vectors](../01_golden_model_vectors/vectors)

The runner compiles the qualification RTL filelist and the monitor into a fresh Questa library, then elaborates `work.vgu_layer_tb` and `work.gemm_trace` together. Both processes observe the same clock. The nominal HP0 model has RD_LAT=1 and no injected stalls. The stalled model has RD_LAT=16, deterministic LFSR gating of AR/R/AW/W and delayed B. Its LFSR runs across job boundaries, so job order affects its results. [Testbench](../../fpga/zedboard/sim/vgu_layer_tb.sv) · [Monitor](../../fpga/zedboard/sim/trace/gemm_trace.sv) · [Runner](run_trace.py)

| CSV fields | Measurement |
|---|---|
| cycles, pe_cycles, macs, active | Edges after internal job start through final completion inclusive, cross-checked against the hardware performance CSR. Peak capacity is 64 PE slots per edge. Count each PE's enabled, non-flush, both-operands-valid multiply. Check the total against M×N×K. Active includes the engine's fill and drain. |
| a_wait, b_wait, feed_a_miss, feed_b_miss | Exclusive inactive-compute cycles in foreground READ_A or READ_B, including issue and retirement. These are exposed staging delays. The feed counters separately check for a missing scratchpad response on the cycle after an enabled read. Both feed counters are zero on every job. |
| collect, store_next, store_last | Entire collector and C-write controller stages. Store is split by whether another tile remains. Residual job cycles include compute launch and retirement control. |
| repeat_b, repeat_bytes, repeat_wait | Accepted B commands, actual AR bytes and exposed B-stage cycles after the first M tile row. Reuse means the same logical (N tile, K chunk) of the network weights. The packed ABI places the copies at different physical addresses. |
| r_wait, r_wait_exposed, peak_reads | Previously accepted AR outstanding, RREADY high, RVALID low. The exposed subset also requires compute inactive. Peak reads is the largest net number of accepted AR bursts awaiting an accepted RLAST after an edge. |
| ar_bytes, aw_bytes, ar_bursts, aw_bursts, ar_hist, aw_hist | Accepted address-channel events, bytes = (LEN+1) × 2^SIZE. Each histogram maps bytes per burst to burst count. r_bytes counts accepted 64-bit beats. w_bytes counts strobed bytes on accepted W beats. Both totals must reconcile with the address channels and expected payload. |

Only the two summarized job tables are archived. The runner retains compile logs, simulation logs and packed spans in the chosen fresh directory.
