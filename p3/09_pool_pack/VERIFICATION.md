# Verification plan for C2 and C3

**Status PENDING.** C1 checks the pooled tensor, layout and consumer contracts on the host. C2 implements the approved requirements and supplies design-side integration checks. C3 is owned by a different agent from C2: it writes independent stimulus, expected results, assertions and coverage. Full RTL qualification, routing, board timing and human approval are NOT_RUN in C1.

## Oracles and observation points

Freeze the approved spec, Gate C record, workbook sheet, image IDs, golden manifest, checkpoint and firmware source hashes before integrating RTL. C3 authors sequences without access to the C2 implementation logic and binds through a separate adapter. **Do not use `golden.pool_stream()` or the cost model as the expected-value oracle**; they encode the proposed algorithm. The oracle is the definition: reshape/max over the logical VGU output (PK-T-02), the compact NHWC address formula (PK-L-01) and the command rules (PK-F-01).

* Logical source: the VGU-L-07 tile stream is observable at the collector row write (tile, row, 8 bytes) and is already checked by the VGU regressions. Scoreboard pool inputs there and, independently, recompute them from accumulators with the frozen VGU reference arithmetic.
* Row-buffer observation: each committed slot write (slot, word, data) against an independent half/full pooled-row model; each emission read sequence. Poison the RAM at reset in simulation so a missing write is visible.
* DDR observation: model disjoint A, B, C and guard allocations. Scoreboard accepted AW bursts, W beats, strobes and B responses. Rebuild C from W transactions; check the entire pooled span, every byte written exactly once, nothing outside it, and the 4 KiB guard. Attribute HP0 payload by direction and address range and compare against M·N/4 per job.
* Network: compare to pinned integer references at all boundaries. With C on, pool1.out and pool2.out are exported directly from the C span; all other boundaries keep their VGU-mode exports. 1,000-image logits/argmax are required in addition to top-1.

## Requirements, properties and stimulus

Each ID needs at least one named assertion or scoreboard check with an antecedent cover. A failing or unexercised required check fails the regression.

| REQ-ID | Property, scoreboard and required cover |
|---|---|
| PK-T-01 | Pool inputs equal VGU outputs of the same job (RELU and NONE); M = Hout·Wout. Cover N = 8, 16, 24, 32 and both activation modes. |
| PK-T-02 | Every pooled byte equals the 2×2 maximum. Directed: single maximum at each of the four window positions; all-equal windows; −128 everywhere; mixed −128/127; ramps by x, y, c. |
| PK-T-03 | Legal-edge shapes: Wout = 8 and 128, Hout = 2, M = 1024, M mod 8 = 4, Wout mod 8 ≠ 0 (straddle), Wp·NT = 256 (slot full), multiple commands per row (Wp·N > 512). Combined with WG on and off, both DMA options. |
| PK-T-04 | Each exclusion rejected before DMA: odd Hout/Wout, Wout = 6 and 130, N = 10 and 40, op = 1..3, vgu_en = 0, cnn_int8 = 1, M mismatch. FC job with pk_en = 0 unaffected. |
| PK-O-01/02 | Signed compare: NONE-mode vectors whose unsigned maximum differs from the signed one. Pool ∘ requant equality on directed accumulators near rounding ties. |
| PK-B-01 | Horizontal hold empty at every tile end; pair lanes always (2j, 2j+1) of one tile. |
| PK-B-02 | Slot reuse only after emission; at most two live slots; straddling tiles complete row py and start py+1 in the same tile. Cover NT = 1 and NT = 4. |
| PK-B-03 | Padded GEMM rows never written to the row buffer or DDR. |
| PK-B-04 | Emission exactly once per pooled row, in the WRITE_C of the last contributing tile (nt = NT−1); none left at DONE. |
| PK-L-01..03 | Byte address formula over the whole span; disabled jobs byte-identical to the pinned VGU/raw/MNIST traces with arbitrary staged PK_GEOM. Alternate VGU→VGU+PK→VGU→raw FC across consecutive jobs. |
| PK-F-01 | Commands ≤512 B, 8-aligned, ascending rows, burst length 1..16, 4 KiB split, WSTRB = 0xFF. Cover a row ending exactly at a 4 KiB boundary and a C base at 0xFF8 of a page. |
| PK-F-02 | Exactly MT·NT·(3Q+2) logical advances; silent WRITE_C stages produce no AW. LAST_DMA_WR matches observed write-pending cycles. |
| PK-F-03 | DONE/IRQ only after the final B response; delayed final B; BRESP error → job error, no DONE. |
| PK-I-01 | Probe/restore of EXT_CTRL bit 8, PK_CAP value, RO behavior, WSTRB partial-write rejection, SLVERR at 0x70C and unmapped page offsets, reset values. Old-bitstream probe fallback and explicit-request refusal in firmware. |
| PK-I-02 | Rewrite PK_GEOM/EXT_CTRL during validation, collection and emission; busy START. Active job unchanged; next job sees new staging. PK_STS cleared on START and recovery. |
| PK-V-01/02 | Each reason alone and in combination (first reason wins); pooled span at the last legal aligned beat, one beat outside the aperture, overlap with compact WG source and Packed-A, wrap. Zero AR/AW/scratch writes on rejection. |
| PK-R-01/02 | Soft reset/isolation during collection, mid-RMW, mid-emission (AW stalled, W stalled, waiting for B). Next job with complementary data at the same C address must not see stale slot data. |
| PK-S-01..03 | Driver programs geometry/options per job, clears pk_en for non-pooled jobs, restores options; diagnostic poison/guard; fallback on absent capability. |
| PK-P-01 | Matched pair per C-D10 with EXT_CTRL readback on all five jobs, per-layer traffic and the four approved C metrics, failures included. |

Use the existing AXI4/AXI4-Lite protocol checkers (same clause list and version as B3), with at least 20 exercised write-channel assertions: AW/W payload stability under backpressure, WLAST/length, response causality, ID, reset behavior.

## C2 design-side checks (implementer)

1. Submit the affected-file plan for approval; regenerate the CSR only from the approved sheet.
2. Lint/compile with the canonical ZedBoard filelists (Verilator and QuestaSim 10.7c). Unit test the pool unit against the C1 golden model as a **design aid** (not sign-off): CIFAR pool1/pool2 on 100 diagnostic images and the 84 generic shapes in `reports/golden_summary.json`.
3. Subsystem smoke: CIFAR conv2 and conv4 jobs with WG and D2 on, ideal and `--stall`, exact pooled span and guard; existing VGU, WG, TME, isolation and MNIST regressions unchanged (WG-C-01 style bypass parity).
4. Fresh Vivado 2025.1 full-SoC implementation at 100 MHz against the C-D11 ceilings; report RAMB36 inference for the row buffer, worst PK endpoints and the bypass path.

## C3 campaign and gates

1. **Gate C** reviews this package. No production change follows automatically.
2. **C3 directed and constrained random** on Questa and the WSL Verilator subsystem, ideal then randomized independent AXI backpressure, at least three recorded seeds. Tie each coverage bin to a legal witness or an explicit exclusion (e.g. M mod 8 ∈ {0, 4} only, since Hout and Wout are even). Keep failing seed, log and waveform. Require zero scoreboard errors, all antecedents and crosses hit, legacy suites passing, and ≥85 % mutation score per signed-off requirement. Mandatory negative controls: unsigned compare, single slot, emission at every nt, off-by-one row address, missing slot invalidation on reset, lost final B wait. C1 already showed that an unsigned compare and a single slot are invisible on the CIFAR ReLU data and detected only by signed or straddling shapes, and that swapping the two lanes of a pair is equivalent by construction (not a defect).
3. **System qualification** (host and simulation): frozen 100 diagnostic images with pool1/pool2 exported from C, 1,000-image logits/predictions (771 correct), 82/0 host self-test, both C settings on the same build.
4. **Final board gate**, only under separate authorization, per PK-P-01 and C-D10, following A2: same bitstream/ELF, first 100 per class, no warm-up discard, diagnostics and JTAG outside timing. Report mean, median, P95, extremes, paired deltas, per-layer prep/PL/post/pool, and measured payload.

Gate acceptance requires human review of results and any explicitly authorized deviation.
