# B1 architecture and performance budget

**Review status PENDING.** The proposed implementation retains the existing job loop, systolic array and physical A scratchpad. Generated A enters through a new scratch write-data selection at the READ_A stage. A row fetch is a private sub-operation inside that stage. All logic uses the existing PL clock/reset domain.

## 1. Controller and ownership

1. Accept START in the CSR block. Latch the WG job fields and DMA options. For WG jobs only, add a registered validation stage to calculate dense row bytes, output dimensions, M/K checks and compact source end. Use staged shift/add or multi-cycle multiply; keep the existing VAL2 aperture and overlap comparator off the new multiply path. Fit widened arithmetic before narrowing (e.g. 8×8 H·W then ×Cin into 24 bits, end address in 65). Gate all engine starts on final success.
2. Accept one logical READ_A offer and reserve its scratch bank. Before the first q/nt of each mt, identify the valid rows for the lowest and highest output lane. The internal row sequencer borrows the normal DMA port for absent rows in ascending order. A registered destination tag (row/B/legacy-A) qualifies each DMA write beat until command completion. Block concurrent DMA ownership. Keep the external stage identity stable across the refill and generation.
3. Once the required tags are valid, generate words of chunk q into bank q mod 2 (bank 0 in single-bank mode). Mark the bank ready only after the last valid word commits. Logical READ_B then uses the ordinary DMA. COMPUTE takes the completed pair. While a nonfinal chunk computes, the foreground can fill the opposite bank for the next chunk. Single-bank operation serializes reuse. NT repeats traverse resident rows. Final COMPUTE, COLLECT, WRITE_C and tile advance keep the normal order.
4. Split monitoring by logical action and physical transaction. Report READ_A index/tile/chunk to the action monitor; expose a row-command owner and physical byte address for accepted AR transactions to the DMA scoreboard. Credit performance counters from physical handshakes/ownership. Keep any existing compute and isolation gates on both sides of the scratch mux.

**B2 impact.** The changes would touch the generated ZED1 CSR (regenerate only after approval), subsystem decode and capability/status ties in zedboard_npu_subsys, option threading in npu_platform_wrapper/npu_top, validation in npu_csr, stage ownership in npu_controller and the A write/ready selection in npu_top. Add a window sequencer and row-store wrapper to the SoC build and simulation filelists. Reuse npu_axi_dma, npu_scratchpad, npu_compute and the collector interface. The command buffer on the slow scatter path avoids a new backpressure contract inside the existing DMA. B2 must submit a file-level change plan for human approval.

## 2. Four resident rows and eight read banks

Each bank stores 4 row slots × 16 words/slot × 64 bits. Total distributed RAM is 32,768 bits (4 KiB). An input byte maps to the following physical location, where CG=ceil(Cin/8).

```text
bank      = x mod 8
bank_word = 16·(y mod 4) + floor(x/8)·CG + floor(c/8)
byte      = c mod 8
```

The capacity inequality ensures that the last used word of each slot is below 16. Maintain a valid bit and full source-row tag per slot. An eight-lane tile covers at most two adjacent output rows since Wout≥8. Their 3×3 receptive fields cover at most four input rows. The minimum live row advances monotonically, so a row four places older can be evicted before loading its successor. This covers MNIST’s 19 row-straddling tiles as well as the three-row CIFAR case. A fetch publishes a tag only after the final successful command and all scatters for that row have committed.

On input, track pixel/channel counters per accepted byte group. Discard address-alignment bytes outside the row. Write independent byte enables per bank. For Cin≤8 or Cin divisible by 8, each beat touches at most one word address per bank. Every acceptance can scatter in one cycle. Other channel counts can cross a channel-group boundary within one pixel. Stage a complete command (maximum 64 beats × 64 bits = 512 B), then scatter each beat in one or two cycles. For Cin>8 each beat touches at most two adjacent pixels in distinct banks and at most two words in either pixel. Admit the next command only after the buffer drains. This bounds occupancy at 64 even when DMA_PIPE accepts consecutive R beats. The four CIFAR shapes and MNIST use the fast path.

On output, advance (c,kw,kh) with nested terminal-count increments. Keep per-lane (oh,ow) origins and use an increment-and-wrap for row crossings. Avoid runtime division in the issue path. For fixed tap and output row, valid lanes access consecutive input columns, so each bank supplies at most one byte. Rotate bank results into lane order, apply pad/tail masks, and register the assembled word. A straddling tile uses two masked passes, one per output row. Allocate one partial-word register and one output register. Reserve the destination bank for the chunk before the first issue; a registered fill has an exclusive write port. If clocks are held, freeze the whole local pipeline and its address/valid metadata. A completed bank of 64 words is the elastic boundary for compute. Array issue can then consume one 64-bit A word each active K cycle without underrun. No finite FIFO can mask unbounded DDR stalls; compute waits between chunks.

## 3. Transfer and cycle model

The executable model uses page-aligned bases, two command clocks, at most 16 beats per burst, and the 4 KiB split. Let (g,b) be exposed burst overhead and clocks/beat. A read costs 2 + sum(g + beats·b). The fast and delayed scenarios use (2,1) and (16,2). These are service assumptions. They do not predict the effective overlap of AR latency with pipelined outstanding reads. Use observed HP0 timestamps in B3. Row refills precede each new mt; a slow-path command charges scatter after receive. Generation costs vk·passes+2 clocks (issue and drain). B fetch follows generation. COMPUTE lasts vk+17 clocks with enables high. The next chunk can start compute at the later of prior compute completion and next A/B readiness. The first chunk always pays its fill. The model excludes collection, C stores, FC and firmware. [Executable model](cycle_model.py)

| Job | MT×NT×Q | Last vk | Logical A words / bank-read passes | Source commands / HP0 bytes | Packed-A bytes, trim off / on |
|---|---:|---:|---:|---:|---:|
| CIFAR conv1 | 128×2×1 | 27 | 6,912 / 6,912 | 32 / 3,072 | 131,072 / 55,296 |
| CIFAR conv2 | 128×2×3 | 16 | 36,864 / 36,864 | 32 / 16,384 | 393,216 / 294,912 |
| CIFAR conv3 | 32×4×3 | 16 | 18,432 / 18,432 | 16 / 4,096 | 196,608 / 147,456 |
| CIFAR conv4 | 32×4×5 | 32 | 36,864 / 36,864 | 16 / 8,192 | 327,680 / 294,912 |
| MNIST VALID | 85×1×1 | 9 | 765 / 936 | 28 / 896 | 43,520 / 6,120 |

A 28-byte MNIST row needs four aligned beats. Fourteen shared 8-byte boundary beats explain 896 bus bytes for 784 logical input bytes. An arbitrary legal row adds at most 14 alignment bytes, and its two neighbouring rows can only overlap its boundary beats. For CIFAR all rows align and each tensor is read once. CPU writes to stage inputs use the PS path and count in time, separately from HP0.

| CIFAR, four convs | Row service clocks | Inter-chunk compute idle waiting for next A+B | Subtotal incl. initial fills and compute |
|---|---:|---:|---:|
| Fast, trim off | 4,672 | 52,992 | 289,600 |
| Fast, trim on | 4,672 | 45,312 | 271,424 |
| Delayed, trim off | 12,224 | 206,592 | 542,912 |
| Delayed, trim on | 12,224 | 144,000 | 453,184 |

For example, a full nonstraddling chunk needs 66 clocks to generate A, followed by 74 clocks for an aligned full B command in the fast case. Previous full compute occupies 81 clocks. The next COMPUTE waits 59 clocks. A deeper output FIFO cannot remove this sustained service deficit under sequential A/B fill. Credit overlap only when actually concurrent. Reproduce the table with `python -B p3/08_window_gen/cycle_model.py`.

## 4. System targets and review decisions

| Matched VGU control and candidate | Full-image HP0 control | Candidate | Reduction | 900 KiB target |
|---|---:|---:|---:|---|
| TRIM_K=0 on both | 2,212,352 B | 1,195,520 B | 1,016,832 B (993 KiB) | 93 KiB margin in model |
| TRIM_K=1 on both | 1,700,352 B | 939,520 B | 760,832 B (743 KiB) | 157 KiB short in model |

Totals include unchanged B and C for every job and FC A. DMA_PIPE changes issue timing without changing payload. With D2 trim enabled, *all* convolution Packed-A reads amount to 774 KiB. A-only changes cannot deliver a 900 KiB reduction at matched settings, even with a free source. Report both rows independently. B-D11 requires explicit project-lead disposition before claiming the traffic gate.

A1 estimates 6.489 ms for the four packing loops and 14.321 ms mean VGU end-to-end on its original control. The 70% prep target leaves 1.947 ms for new prep, versus an estimated 0.101 ms compact copy before cache/barrier overhead. A sensitivity calculation credits zero saved legacy PL cycles and charges all 99,072 generation passes, 4,096 pipeline clocks and 12,224 delayed row clocks as additional work. At 100 MHz that is 1.154 ms. The implied mean saving is 6.489−0.101−1.154=5.234 ms (~37%), compared with the 2.148 ms threshold on that baseline. Applying this projection to D2 would require new baseline times. DDR tail latency, ownership/cache costs, option programming and scheduling can change both mean and P95. The P95 and 771/1000 network parity gates require the complete paired run. [A1 calibration and approved targets](../06_upgrade_profile/PROFILE.md) · [A2 measurement protocol](../06_upgrade_profile/A2.md)

## 5. Physical budget

Amendment 1 used a fresh pre-VGU reference (15,559 LUT, 12,560 FF, 3 RAMB36, 9 DSP). Its accepted VGU increment gives the **B integration baseline** of 19,936 LUT, 15,415 FF, 3 RAMB36 and 13 DSP. Routed WNS/WHS were +0.012/+0.024 ns at 100 MHz, DRC 0. [Amendment 1](../05_cifar10_vgu/GATE2_DECISIONS.md) · [Routed utilization](../05_cifar10_vgu/reports/vgu_qualification.md)

| Component | Estimated incremental LUT | FF | Memory/DSP assumption |
|---|---:|---:|---|
| Eight byte-enabled LUTRAM banks and command staging | 580–900 | 80–180 | 512 LUT6 storage minimum for rows, 64 for staging at 64×1 |
| Scatter, read-bank selection, lane rotation, masks and pipeline | 500–1,050 | 200–450 | Distribution and wide byte mux dominate uncertainty |
| Job arithmetic, address increments, CSR, row tags and control | 400–850 | 220–500 | 0–2 DSP depending on registered geometry multipliers |
| **Increment estimate** | **1,480–2,800** | **500–1,130** | **0 RAMB36**, 0–2 DSP with distributed storage |

Proposed review ceilings are +3,000 LUT, +1,300 FF, +1 RAMB36 and +2 DSP over routed VGU, subject to B-D12. A BRAM alternative needs eight separately addressable read banks; each 64-bit-wide bank can cost a RAMB36 in a simple dual-port mapping, despite low capacity use. Revisit only after synthesis identifies real placement or LUTRAM pressure. Register refill control, the lane mux and the final A-write select. Require a fresh full-SoC 100 MHz route with WNS and WHS ≥0 and DRC 0. B candidate utilization and timing are NOT_RUN.

## Design references

SPOTS demonstrates local activation reuse ahead of a systolic GEMM. The implicit-convolution work motivates deriving operand coordinates without a DDR im2col matrix. FINN’s input generator separates window buffering and output service. Here the legacy scratchpad word order, two-row lane crossings and job scheduler set the bank organization and throughput. [SPOTS](https://arxiv.org/abs/2107.13386) · [Implicit convolution](https://arxiv.org/abs/2110.03901) · [FINN sliding-window implementation](https://github.com/Xilinx/finn-hlslib/blob/master/slidingwindow.h)
