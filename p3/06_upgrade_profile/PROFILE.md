# A1 upgrade decision for the ZedBoard NPU

**Implement B first for CIFAR-10.** Directly generating convolution windows in scratchpad A replaces 1,048,576 Packed-A read bytes per image with as little as 31,744 source bytes. That saves up to **1,016,832 bytes, or 46.0% of VGU-mode HP0 payload**, and removes the four ARM tile-building loops. The estimated VGU end-to-end ceiling is 2.98× for B and 1.036× for C with compact pooled output. C eliminates 18,432 ARM comparisons, but emitting padded FC operands can increase traffic. These are design bounds on the existing job schedule. A2 will measure physical latency.

| Per image | CIFAR raw | CIFAR VGU | MNIST CNN raw | MNIST CNN fused |
|---|---:|---:|---:|---:|
| Existing PL cycles, ideal memory | 495,164 | 421,436 | 20,560 | 16,310 |
| Existing PL cycles, stalled memory | 801,178 | 720,114 | 26,834 | 21,764 |
| Calibrated baseline estimate, ms | 18.22 | 14.32 | 0.6543¹ | 0.4903 |
| B optimistic time saved, ms | 9.51 | 9.51 | 0.1376 | 0.1377 |
| B end-to-end speedup ceiling in central model | 2.09× | 2.98× | 1.27× | 1.39× |
| C optimistic time saved, ms, pooled layers to compact/FC operand | 0 | 0.593 | 0 | 0.123 |
| C end-to-end speedup ceiling in central model | 1.00× | 1.043× | 1.00× | 1.34× |

¹ The MNIST raw total is anchored to the historical board mean. The other three totals are projections. Raw here means the bypass mode still produces INT32. Enabling C requires the quantized output path. The raw columns therefore credit zero standalone C savings. Starting in raw and switching to VGU/fused **and** C is a different comparison. The wider C option that lowers the following convolution is quantified below.

## Measured PL cost

Verilator ran each full-shape job under two AXI memory conditions. CIFAR used one seeded INT8 input and the trained checkpoint. MNIST used the first committed validation image and trained weights. The independent host reference supplied each layer input and the expected output bytes. Each RTL job ran through AXI-Lite and HP0 and its entire C span, including padding, was checked. This isolates job cycles from firmware sequencing. The prior Gate 3b report covers network parity on the frozen CIFAR image sets.

The table gives exact cycle counts for these stimuli at 100 MHz. A and B count cycles with an outstanding read, attributed using the accepted address range. C counts cycles with a write response pending. The collector column counts its scan and drain, including inline requantization in packed modes. The overlap column is compute concurrent with either read. Control, DMA issue, RAM preparation and gaps between bursts also consume cycles, so column sums do not equal elapsed time. The JSON also records the full controller windows for A/B/C and splits the overlap by operand.

| Job | Ideal total | Stalled total | A pending | B pending | Compute | Read/compute overlap | Collect | C pending | HP0 bytes A = B / C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CIFAR conv1 raw | 95,744 | 135,498 | 35,143 | 35,062 | 11,264 | 0 | 8,192 | 13,581 | 131,072 / 65,536 |
| conv1 VGU | 71,168 | 108,589 | 35,180 | 35,178 | 11,264 | 0 | 9,216 | 4,439 | 131,072 / 16,384 |
| conv2 raw | 173,312 | 284,341 | 105,565 | 105,539 | 49,920 | 38,401 | 8,192 | 13,589 | 393,216 / 65,536 |
| conv2 VGU | 148,736 | 256,979 | 105,370 | 105,442 | 49,920 | 38,400 | 9,216 | 4,439 | 393,216 / 16,384 |
| conv3 raw | 86,656 | 142,065 | 52,788 | 52,676 | 24,960 | 19,201 | 4,096 | 6,777 | 196,608 / 32,768 |
| conv3 VGU | 74,368 | 128,702 | 52,852 | 52,768 | 24,960 | 19,204 | 4,608 | 2,218 | 196,608 / 8,192 |
| conv4 raw | 128,896 | 219,801 | 87,891 | 87,874 | 47,744 | 38,404 | 4,096 | 6,788 | 327,680 / 32,768 |
| conv4 VGU | 116,608 | 206,371 | 87,951 | 87,901 | 47,744 | 38,407 | 4,608 | 2,231 | 327,680 / 8,192 |
| CIFAR fc10, both modes | 10,556 | 19,473 | 8,807 | 8,783 | 5,184 | 4,650 | 64 | 103 | 32,768 / 512 |
| MNIST 676×8×9 raw | 14,280 | 18,497 | 2,238 | 2,233 | 2,210 | 0 | 2,720 | 4,506 | 6,120 / 21,760 |
| MNIST 676×8×9 fused | 10,030 | 13,427 | 2,234 | 2,247 | 2,210 | 0 | 3,060 | 1,466 | 6,120 / 5,440 |
| MNIST 1×10×1352 FC, both modes | 6,280 | 8,337 | 3,795 | 3,784 | 3,452 | 3,260 | 64 | 110 | 21,632 / 512 |

All columns to the right of stalled total except payload are stalled-model cycles. Ideal uses RD_LAT=1 without stalls. Stalled uses RD_LAT=16, the qualification LFSR for AR/R/AW/W, and a delayed B response. These are two points, not a physical DDR latency interval. CIFAR uses EXT_CTRL 0x00 or 0x60 for convolutions, 0x00 for FC. MNIST uses 0x0D or 0x1D, and 0x0D for FC. MNIST broadcast shares the FC A **address** for its two N tiles. The simulation counts two physical reads of the same 10,816 bytes. Model weights are resident but the NPU still reads B on HP0. Ideal CIFAR conv totals reproduce the Gate 3b record exactly. [Cycle counters and source digests](cycles.json) · [Qualification](../05_cifar10_vgu/reports/vgu_qualification.md)

## Firmware work per image

For CIFAR, the prep loop builds a single eight-row tile in cached memory, zeroes the padded K extent, loads each in-bounds input byte, stores it to a strided lane, and copies the tile to uncached DDR once for each N tile. There is no separate full im2col matrix allocation. Input padding is implicit. The table counts logical byte accesses and explicitly distinguishes reads by ARM from HP0 reads by PL.

| Job | In-bounds byte loads = valid tile stores | Neighbor tests | Cached tile zero B | Cached tile read + uncached A write, B each | Raw requant calls / VGU unpack 64-bit reads | Pool result values |
|---|---:|---:|---:|---:|---:|---:|
| conv1 | 26,508 | 9,216 | 65,536 | 131,072 | 16,384 / 2,048 | 0 |
| conv2 | 141,376 | 9,216 | 196,608 | 393,216 | 16,384 / 2,048 | 4,096 |
| conv3 | 33,856 | 2,304 | 49,152 | 196,608 | 8,192 / 1,024 | 0 |
| conv4 | 67,712 | 2,304 | 81,920 | 327,680 | 8,192 / 1,024 | 2,048 |
| fc10 | 2,048 | 0 | 16,384 | 32,768 | 0 / 0 | 0 |

Raw conv post reads 49,152 tile-major INT32 values (196,608 B), applies a per-channel bias and up to one wide multiply, round and clamp per value (nonpositive biased inputs exit early), then writes 49,152 NHWC bytes. VGU post uses 6,144 uncached 64-bit reads and 6,144 eight-byte cached stores. Pooling in both modes uses 24,576 logical INT8 inputs, 18,432 comparisons and 6,144 byte stores. Flatten is a view. FC pack zero-fills 16,384 B, scatters 2,048 bytes at stride eight and copies two padded strips (32,768 B). The head reads ten valid INT32s, adds ten biases and executes ten comparisons including index 0 against itself. Weight packing is one-time, outside inference. The convolution A destination spans 32,768 aligned 32-byte line equivalents; these are address spans, not cache misses or cache-maintenance calls.

MNIST directly assembles nine 64-bit words from each group of up to eight pixels. It performs 676×9 = 6,084 cached byte loads and shift/OR insertions, then 765 word stores (6,120 B, 255 occupied 32-byte lines at a 512-byte tile stride). There is no padded-stride memset per image. Raw output copies 680 blocks of 32 bytes from uncached C, then pools 5,408 INT32 values and requantizes 1,352 maxima. Fused output copies 170 blocks of 32 bytes and pools 5,408 INT8 values. Both use 4,056 logical comparisons and emit 1,352 zero-extended 64-bit FC staging words, then copy 10,816 B (338 line equivalents) to DMA A. FC reads ten raw INT32s, adds ten biases and performs nine argmax comparisons. Counts describe logical inputs to max, independent of compiler common-subexpression elimination.

**CSR and completion.** CIFAR does one EXT_CTRL write/readback on each of five jobs. VGU adds 48, 48, 96 and 96 coefficient writes, **288 per image**. Raw and packed paths submit the same nine address/dimension writes, START and completion W1C per job, at least one status poll, barriers and the HP0 drain. MNIST has two submits and one EXT_CTRL write/readback before convolution, with an additional write/readback before FC in fused mode. Its historical driver configuration uses polling. Diagnostic table readback, poisoning, tensor exports, JTAG transfers, and weight preload are outside the modeled timed passes. [CIFAR firmware](../05_cifar10_vgu/raw_baseline/baseline.c) · [MNIST firmware](../../fpga/zedboard/sw/zedboard_mnist_app.c) · [Driver](../../fpga/zedboard/sw/zedboard_npu_driver.c)

## Timing calibration and identifiability

The 10,000-row CSV reproduces the summary means within 0.01 µs (per-image CSV times are rounded). CNN raw averaged 654.254 µs including 300.714 µs in PL, leaving 353.540 µs. MLP averaged 390.753 µs including 330.480 µs in PL, leaving 60.272 µs. CNN CPU-only averaged 904.030 µs. These observations give aggregate anchors, without identifying individual ARM stage times. [Board summary](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json) · [Per-image CSV](../../fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv) · [Board evaluation §7](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md)

The central estimate reserves one quarter of the MLP residual (15.068 µs) per job for base configuration, launch, polling boundary, drain and miscellaneous cost outside PL. Relative work units count one cached scalar access, comparison, or shift/OR operation as one unit and one bulk cached eight-byte access as one unit. Uncached scalar or bulk accesses cost four units each. An extra coefficient MMIO write costs eight units and a requant call averages eight. Multiply all units by one fitted scalar so the two MNIST raw jobs reconstruct 353.540 µs outside PL. CIFAR uses that scalar and stalled-model cycles at 100 MHz. MNIST uses its measured raw PL time divided by the corresponding simulated raw count, also applied to the fused projection. Transfer across firmware, caches and instruction mixes is the dominant uncertainty. No x86 time enters the fit. [Executable equations and source counts](estimate.py)

| Calibrated µs per image, central estimate | Conv prep | Base launch/drain + extra config | Conv unpack/copy | ARM requant | Pool | FC pack | FC bias/argmax | PL incl. FC | End-to-end |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CIFAR raw | 6,489 | 75.34 | 1,254 | 2,007 | 250.83 | 135.87 | 0.36 | 8,011.78 | 18,224 |
| CIFAR VGU | 6,489 | 87.10 | 156.77 | 0 | 250.83 | 135.87 | 0.36 | 7,201.14 | 14,321 |
| MNIST raw | 108.76 | 30.14 | 69.40 | 55.20 | 48.30 | 41.40 | 0.35 | 300.71 | 654.25 |
| MNIST fused | 108.76 | 30.22 | 17.35 | 0 | 48.30 | 41.40 | 0.35 | 243.90 | 490.27 |

Individual CIFAR conv prep estimates are 788, 2,880, 1,018 and 1,803 µs. Pool1/pool2 cost 167/84 µs. The executable emits the full per-layer ARM table. The two DDR settings, uncached weights 2/8, requant weights 4/16 and a base overhead of 0/30.136 µs per job give CIFAR raw 13.74–19.79 ms, CIFAR VGU 9.35–16.10 ms and MNIST fused 0.440–0.527 ms. These are sensitivity scenarios rather than statistical confidence intervals. A2 must replace these projections with measured paired times.

## What each candidate can remove

Define an optimistic ceiling as baseline time divided by the surviving time, or 1/(1−saved fraction). Retain the baseline controller schedule outside the selected A or C windows, B reads, unchanged compute and the raw FC head. Measured windows include address issue, beat transfer, wait and retire. An A window can cover background compute. Crediting its entire removal gives an optimistic envelope; a replacement that exposes that compute saves less. Extra service counts below are engineering models for candidate datapaths. Candidate-RTL and board deltas are **NOT_RUN**.

**B, generated scratchpad A.** CIFAR drops 269,452 gather loads and as many strided byte stores, 393,216 zero-fill bytes and 1,048,576 bytes each of staging reads and uncached stores. The one-pass NHWC input requires an ideal minimum of 31,744 B under line reuse, including the input to each convolution. Baseline and ideal candidate total payload are 2,359,808 → 1,342,976 B raw and 2,212,352 → 1,195,520 B VGU. MNIST drops 6,084 gathers/inserts and 765 word stores, with 6,120 → 784 B for convolution A (5,336 B saved). B leaves FC A and all B and C transfers in place. Source staging/cleaning costs depend on memory ownership. A full explicit compact copy would cost an estimated 101 µs on CIFAR and 2.5 µs on MNIST.

These figures compare against the frozen CIFAR configuration, with K trimming, A broadcast and DMA pipelining disabled. K trimming alone would reduce convolution A reads from 1,048,576 to 792,576 bytes on this graph, reducing the direct generator's remaining traffic advantage to 760,832 bytes. Reusing an A address across N tiles saves software copies when firmware selects the matching broadcast layout. Hardware still reads the strip for each N tile. If B rereads each compact source once per N tile, its source traffic becomes 88,064 bytes and it still saves 960,512 bytes versus the frozen configuration. Record the DMA options on both sides of every A2 comparison.

At one eight-lane scratch word per cycle, generating only valid K requires 99,072 CIFAR cycles or 765 MNIST cycles; filling every padded K would take 131,072 or 5,440. The compact source requires at least 3,968 or 98 HP0 beats. Those service demands may overlap each other, compute and B DMA. They are neither automatically added to elapsed time nor freely eliminated. The stalled baseline conv READ_A windows span 301,841 cycles for CIFAR VGU, 301,874 raw, 2,579 for MNIST fused and 2,576 raw. The upper-bound table assumes the replacement is hidden. For a deliberately pessimistic CIFAR VGU example, credit **no PL saving**, serialize 99,072 fill cycles plus 3,968 input beats and charge the 101 µs PS copy: the central model still saves 5.36 ms, about 1.60× end-to-end. A source reread per N tile, command bubbles, spills or a slower clock can reduce this further. Pressure-test valid convolution, same padding, channel tails, row ends, multiple N tiles and bank conflicts before choosing buffer depth.

**C, output layout and 2×2 pooling.** The baseline below is already VGU/fused. Pool occurs after conv2 and conv4 on CIFAR, and after the sole conv on MNIST. A two-element/cycle pool input consumes 12,288 CIFAR or 2,704 MNIST cycles if serialized. With line storage it can consume the existing collector stream concurrently. It must retain previous-row samples across tile boundaries. The chosen layout determines the write service and the CPU work that survives.

| Standalone C contract | New C bytes on affected layers | HP0 bytes saved per image | ARM work displaced | Optimistic end-to-end ceiling, central model |
|---|---:|---:|---|---:|
| CIFAR pooled compact NHWC for both layers | 4,096 + 2,048 | +18,432 | Pool + unpack of 24,576 bytes. FC pack remains. | 1.036× |
| CIFAR compact pool1, fully packed FC input at pool2 | 4,096 + 32,768 | **−12,288** | Above plus FC pack. Conv3 still builds A. | **1.043×** |
| CIFAR both pooled outputs directly in consumer Packed A | 196,608 + 32,768 | −204,800 | Above plus conv3 prep; emits padded and N-replicated windows. | 1.11× |
| CIFAR all four outputs directly in consumer Packed A | 393,216 + 196,608 + 327,680 + 32,768 | −901,120 | Conv2–4 prep, all unpack/pool and FC pack. Requires downstream window generation at the producer. | 1.61× |
| MNIST compact pooled INT8 | 1,352 | +4,088 | Pool + packed-C copy; software scatters compact values to FC lanes. | ≤1.24× |
| MNIST directly packed FC input | 10,816 | **−5,376** | Pool, packed-C copy, FC staging and software copy. | **1.336×** |

A positive number means fewer HP0 bytes. Direct FC output uses current ABI layouts: two entire CIFAR N strips and one MNIST broadcast strip. Both FC jobs still read their original A payload. Dense FC writes need 4,096 CIFAR or 1,352 MNIST beats. Including pool1, the central CIFAR C candidate needs 4,608 write beats. Its existing two C windows occupy 17,422 cycles. The ceiling credits removed ARM work (465 µs CIFAR or 107 µs MNIST) plus the old C windows less new write service at the bus peak. Add pool compute when exposed, burst setup, row buffering and receiver staging (e.g. ~13 µs to copy compact pool1 into cache). Expanded C can shift work from ARM but requires at least 28,672 or 118,784 write beats for the two broader CIFAR variants. These are best cases assuming no new spills, contention, serialization or timing degradation. An FC input reader accepting dense vectors or an on-chip producer/consumer handoff would change the layout economics and needs a separate interface decision.

For compact C output, the central CIFAR ceiling is 496 µs saved per image. The layout needs at least 768 output beats. A serialized pool costs 123 µs, and copying 6,144 compact bytes into cached buffers costs an estimated 20 µs. That leaves about 353 µs (2.5%) before burst, bank and control overhead. A 2% board target leaves little margin. For MNIST raw-to-fused+C, convolution C changes from 21,760 to 10,816 bytes for direct FC output. On CIFAR raw-to-VGU+C, convolution C changes from 196,608 to 61,440 bytes with the compact-pool1/packed-FC option. The VGU accounts for most of that reduction.

For CIFAR raw, moving to VGU first and then central C gives an illustrative combined ceiling of 18.22/(14.32−0.593) = 1.33× versus raw; MNIST raw to fused+C gives 0.654/(0.490−0.123) = 1.78×. Neither figure measures C in isolation. Across the calibration sweep the optimistic standalone B ceilings are 1.77–2.46× / 2.61–3.96× (CIFAR raw/VGU) and 1.17–1.36× / 1.25–1.51× (MNIST raw/fused). Central-layout C spans 1.039–1.057× on CIFAR VGU and 1.25–1.45× on MNIST fused. B and the expanded-output C compete for the same input packing work. Their ceilings cannot be added.

## DDR im2col through the existing TME

The simulation actually programmed the TME descriptors, waited for DONE, counted HP0 ownership and handshakes, and compared the entire Packed A span to independent ABI packing, with a 128-byte guard. For each kernel tap, the source walker reads in lane-then-channel order and repeats for N tiles. Each 8-lane × Cin group writes contiguous K-major output. MNIST uses contiguous lane runs; its width of 26 requires splits at both tile and row limits. CIFAR starts from a zero-bordered source in DDR and pre-cleared destination tails. These favorable setup conditions exclude PS zero/pad/copy, CSR issue time and subsequent NPU use of Packed A.

| Conv input | Descriptors | HP0 read bus B | HP0 write bus B / strobed B | TME owns HP0, ideal / stalled cycles | ABI A reread by GEMM, B |
|---|---:|---:|---:|---:|---:|
| CIFAR conv1 | 288 | 442,368 | 55,296 / 55,296 | 168,480 / 260,264 | 131,072 |
| conv2 | 288 | 2,359,296 | 294,912 / 294,912 | 891,072 / 1,357,844 | 393,216 |
| conv3 | 144 | 1,179,648 | 147,456 / 147,456 | 445,536 / 678,976 | 196,608 |
| conv4 | 144 | 2,359,296 | 294,912 / 294,912 | 887,904 / 1,351,694 | 327,680 |
| **CIFAR total** | **864** | **6,340,608** | **792,576 / 792,576** | **2,392,992 / 3,648,778** | **1,048,576** |
| MNIST CNN | 585 | 12,168 | 7,488 / 6,084 | 7,202 / 22,116 | 6,120 |

A CIFAR byte gather uses an entire 64-bit read beat. This descriptor mapping adds 7,133,184 bus bytes versus ARM-prepared A, plus the existing 1,048,576-byte A reread. It consumes 23.93–36.49 ms of exclusive HP0 ownership at 100 MHz, even before running GEMM. TME cannot share HP0 with GEMM during an owned descriptor. Summing the CYCLES CSR gives 2,399,040/3,654,826 total descriptor cycles on CIFAR and 11,297/26,211 on MNIST; ownership excludes seven validation/retirement cycles per descriptor. Programming takes twenty descriptor writes plus START and W1C per job and status polls. A different walk can trade short source reads for sparse destination writes; the measured walk is a working comparison point, not a universal lower bound on the TME. Even with ideal coalescing, materialized data must be written to DDR and read again. [TME contract](../../fpga/zedboard/spec/TENSOR_MOVE_ENGINE.md) · [Reproduction script](simulate.py)

On MNIST, the same mapping adds 19,656 HP0 bus bytes before the 6,120-byte GEMM reread. Ownership alone costs 72–221 µs versus a modeled 109 µs of ARM prep. The 585 descriptors also require 12,870 MMIO writes, excluding status reads.

## Proposed A2 decisions and acceptance targets

The MNIST-era target (2× versus CPU, ≤452 µs) does not carry over. The CIFAR firmware has no CPU-only inference path to divide by, and an absolute latency target would mainly test the calibration extrapolation above. The proposed CIFAR targets are therefore relative to a feature-disabled control on the same bitstream and ELF. A2 converts them to absolute thresholds once it has measured the CIFAR VGU baseline.

1. **B first (recommended).** On the frozen 1,000-image CIFAR set, compare candidate VGU+B with the same build in VGU bypass-of-B mode. Require at least **15% lower mean end-to-end latency**, P95 no greater than baseline, ≥70% less summed convolution prep time, ≥900 KiB fewer HP0 payload bytes/image, and identical logits/argmax on all 1,000 images (771 correct). With the central estimate, 15% corresponds to 2.15 ms/image; the board baseline defines the actual threshold. Keep 100 MHz, identical DMA options and all 100 diagnostic references. Full-route setup/hold must meet zero slack and DRC must be clean. Confirm candidate area budget at architecture review; the inherited VGU WNS is only +0.012 ns.
2. **C after B, or parallel layout prototyping only.** Prefer compact pooled NHWC into the B reader. An independently selectable compact C trial should remove 18,432 HP0 write bytes and ≥75% of measured pooled-layer ARM unpack/pool time, preserve parity, and improve end-to-end mean by ≥2% with no P95 regression on CIFAR. Compare B+C against B separately. A direct FC pack trial must report its extra bus bytes explicitly. Select FC dense-read support only if its measured benefit justifies changing the reader.
3. **TME alternative.** Retain the generic tensor mover for layout operations. The tested DDR im2col path spends more exclusive bus time than the complete estimated VGU inference. An alternative descriptor strategy would need a new measured traffic/time result before changing the order.
4. **Legacy and sign-off.** Preserve MNIST 10,000/10,000 CPU-logit parity per network and historical accuracy (MLP 9,745, CNN 9,759). The physical CIFAR baseline, upgrade timing, new routed resource usage, layout selection, and A2 self-test count disposition remain open. No implementation or release gate is approved by this analysis. [Final bring-up procedure](A2.md)

## Decision record

| Date | Decision | By |
|---|---|---|
| 2026-11-30 | Order: **B (3x3 window generator) first, C (pool + pack) after B**. TME DDR im2col rejected. | Vinh Thanh Nguyen, project lead |
| 2026-11-30 | CIFAR-10 acceptance targets approved as proposed above (B: >=15% lower mean e2e vs its feature-disabled control, no P95 regression, >=70% less conv prep, >=900 KiB fewer HP0 bytes per image, 771/1000 parity; C: >=2% e2e, >=75% less pooled-layer ARM time, 18,432 fewer HP0 bytes). They replace the MNIST-only target (2x vs CPU, <=452 us). | Vinh Thanh Nguyen, project lead |
| 2026-11-30 | C output layout (compact NHWC vs direct packed FC operand) is decided in C's own specification. | Vinh Thanh Nguyen, project lead |
| 2026-11-30 | Self-test count: accept the split, 78/0 on the ARM build at bring-up plus 82/0 on the host build; recorded in GATE3_DECISIONS.md. | Vinh Thanh Nguyen, project lead |

## Reproduce A1

Run from the repository root. The output path is relative so that WSL and a Windows shell resolve it to the same git-ignored folder; an absolute `/tmp` path given from Git Bash is rewritten to a Windows path and fails. The simulation needs Python 3, NumPy, Verilator 5.032 and a C++ toolchain. Select a fresh output path. Every input job, descriptor, generated scratch testbench, compile transcript, both simulation transcripts and binary spans stay there. The tracked JSON is the summarized result. The estimate program recomputes costs from the source shapes, exact counters and historical board CSV.

```sh
wsl python3 -B p3/06_upgrade_profile/simulate.py fpga/zedboard/build/a1-sim-<fresh>
python -B p3/06_upgrade_profile/estimate.py
python -B p3/05_cifar10_vgu/derive_contract.py --check
python -B p3/04_trained_workloads/verify_trained.py --check
```

Verilator 5.032 completed 12 GEMM spans plus five TME spans per memory model. All bytes, trailing guards and read/overlap counter sums matched. The simulator printed 936,634 cycles for its 12 distinct GEMM jobs under ideal memory and 1,542,080 under stalls. Each FC job is run once and counted in each applicable inference total. Generated transcripts for this run are under `fpga/zedboard/build/a1-resume-1130-01/{ideal,stalled}/sim.log`. An independent rerun into `fpga/zedboard/build/a1-verify-1130/` (58 s wall time) produced an identical `ideal` and `stalled` record, identical source digests and the same expected-span digest; both transcripts end in `PASS vgu_layer_tb`. Rerunning `estimate.py` reproduces every estimate in this report.

Both explicit MNIST host modes matched the CPU logits on all 100 built-in images (MLP 99 correct, CNN 97). The CIFAR host self-test reported 82 checks and zero failures. Fresh Cortex-A9 GCC 13.3.0 builds completed with warnings treated as errors. Benchmark ELF SHA-256 `d33fe882a1a94405bb62de54a247d7458b828f5691bf800c45505bc208276bff`, self-test ELF `616bb4a7c655d2623d609a1c35bd07b14d35775f8f96e3a14ef397b62fd85a90`. Full frozen CIFAR host replay in A1, A2 board captures, candidate RTL, and candidate route/timing are **NOT_RUN**. The archived Gate 3b qualification supplies the network parity evidence on the larger sets.
