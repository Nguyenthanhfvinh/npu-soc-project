# Inline 2×2 max-pool and compact NHWC output for the VGU

**C1 proposal · Gate C PENDING · ZedBoard 100 MHz**

One existing VGU convolution job can now also pool its output. The collector still produces one INT8 tile row per output pixel after bias, requantization and clamp. A pool/pack unit pairs those rows horizontally, holds half-pooled rows across M tiles, completes them vertically and writes each finished pooled row to DDR as dense NHWC. The PS receives the pooled tensor directly, with no unpack, pool or repack. That tensor is a legal window-generator source for the next convolution and is byte-identical to the flatten view consumed by the FC packer. The specification applies to every tensor that satisfies the inequalities below, independent of model identity. MNIST stays a legacy regression and is unchanged. [Gate choices](GATE_C_DECISIONS.md) · [Architecture and budgets](ARCHITECTURE.md) · [Verification plan](VERIFICATION.md) · [Host evidence](reports/C1_CHECKS.md)

Inputs: A1 decision record and C targets ([PROFILE.md](../06_upgrade_profile/PROFILE.md)), VGU v1 numerical contract ([SPEC.md](../05_cifar10_vgu/SPEC.md), Gates 1–3), the GEMM trace ([TRACE_REPORT.md](../07_gemm_trace/TRACE_REPORT.md), C-store overlap not approved), and the approved window generator ([SPEC.md](../08_window_gen/SPEC.md), [Gate B](../08_window_gen/GATE_B_DECISIONS.md)). Requirement IDs use the prefix **PK** to avoid confusion with the legacy MNIST post-processor requirements PP-01..PP-05.

## 1. Tensor contract

| ID | Required behavior for an enabled job |
|---|---|
| PK-T-01 | The job is an ordinary GEMM whose rows enumerate a convolution output in raster order: GEMM row r is output pixel (oh,ow) = divmod(r, Wout) and column n is output channel n (VGU-L-02/L-04). Hout·Wout = M. The VGU is enabled (EXT_CTRL.vgu_en = 1) with its existing coefficients, RELU or NONE. The values pooled are the INT8 VGU outputs Y[r][n] exactly as VGU-Q-05..10 define them. |
| PK-T-02 | Operator: max pool, kernel 2×2, stride 2, no padding, no dilation, per channel. P[py][px][n] = max over dy,dx ∈ {0,1} of Y[(2py+dy)·Wout + 2px+dx][n], using signed INT8 comparison. Hp = Hout/2, Wp = Wout/2. Ties need no rule because the value, not the position, is output. |
| PK-T-03 | Supported envelope: Hout and Wout even; 2 ≤ Hout; 8 ≤ Wout ≤ 128; Hout·Wout = M ≤ 1024; N ∈ {8, 16, 24, 32}; all ordinary GEMM, action and VGU limits still apply (N ≤ 32, coefficient ranges). The A operand may be legacy Packed-A or WG (pool is independent of WG). K is unconstrained beyond the GEMM limit. |
| PK-T-04 | Exclusions, rejected by hardware and lowered to the existing ARM path by software: average/global/other pooling, kernels or strides other than 2, odd Hout or Wout (no floor or ceil mode), Wout < 8 (a tile could span three output rows), Wout > 128, N not a multiple of 8 (the output row would end inside a 64-bit beat), raw INT32 output (vgu_en = 0), legacy fixed MNIST mode (cnn_int8 = 1), pooling across jobs, and batch > 1. FC jobs never use pool. |

For example CIFAR conv2 has Hout = Wout = 32, N = 16: the pooled tensor is 16×16×16 = 4,096 B, which is pool1.out and the conv3 input. Conv4 has 16×16, N = 32 and produces pool2.out = flatten, 2,048 B. The legacy MNIST conv output 26×26×8 satisfies the envelope (Wout = 26 straddles tiles, M mod 8 = 4); it is covered as a generic shape only, since MNIST runs in fixed mode.

## 2. Ordering, boundaries and layout

| ID | Required behavior |
|---|---|
| PK-O-01 | Order per element: acc + bias → ×M0 → round half away → shift → clamp (RELU: [0,127], NONE: [−128,127]) → INT8 → horizontal max → vertical max → pack. Pooling follows requantization, exactly as the firmware does today. Because requant+clamp is monotone (VGU-Q-11) the result also equals requantization of pooled INT32 accumulators, but C never pools INT32. |
| PK-O-02 | NONE activation pools negative values with signed comparison; −128 is the identity. A design that compares unsigned bytes is wrong even though every ReLU CIFAR test would pass (see reports/C1_CHECKS.md negative controls). |
| PK-B-01 | Horizontal pairs (2j, 2j+1) are adjacent lanes of the same M tile. Proof: a tile starts at r = 8·mt (even), so lane i is r even iff i is even; with Wout even a row boundary (r multiple of Wout) is also even, so r and r+1 lie in one row. No horizontal state crosses a tile. |
| PK-B-02 | Vertical pairs cross M tiles and, when Wout·N > 64 B, N tiles. The unit keeps a half-pooled row (even oh) per pooled row py and completes it in place on odd oh. Because Wout ≥ 8, a tile spans at most two output rows, so at most one pooled row completes per tile and at most two pooled rows are live. Rows straddling a tile (Wout mod 8 ≠ 0) are handled lane by lane. |
| PK-B-03 | Padded GEMM rows (r ≥ M, present when M mod 8 = 4) are ignored. Because N mod 8 = 0 there are no padded channel lanes. The VGU still zeroes padded rows (VGU-T-03) on the collector side; nothing derived from them reaches DDR. |
| PK-B-04 | A pooled row py is complete after the tile holding pixel (2py+1, Wout−1) has run its last channel group nt = NT−1. Controller order is mt outer, nt inner (WG-A-01), so that tile is the last contributor. The final tile of the job always completes the last pooled row; no data remains buffered at DONE. |
| PK-L-01 | **Output layout: compact dense NHWC INT8.** Byte P[py][px][n] is at C_BASE + (py·Wp + px)·N + n. There are no row gaps, padding bytes or tails. The C span is exactly Hp·Wp·N = M·N/4 bytes, a multiple of 8. Each pooled row is Wp·N bytes, contiguous, written once. |
| PK-L-02 | The layout equals the WG source contract (WG-T-01) for the next 3×3 layer with H = Hp, W = Wp, Cin = N: dense, channel fastest, A_BASE = C_BASE aligned to 8, size already rounded to 8 so the WG suffix rule adds nothing. It also equals the NHWC flatten view (VGU-L-05) consumed by the FC packer. Both identities are checked byte for byte in [the evidence](reports/C1_CHECKS.md). |
| PK-L-03 | Disabled jobs keep VGU-L-07 tile packing, raw INT32 tile layout and fixed MNIST layout unchanged, irrespective of staged pool geometry. |

## 3. DMA and controller behavior

| ID | Required behavior |
|---|---|
| PK-F-01 | Each pooled row is written by consecutive commands of at most 512 B on the existing HP0 DMA owner (64-bit INCR beats, ≤16 beats per burst, 4 KiB split, WSTRB all ones). The address of row py is C_BASE + py·Wp·N. Rows are emitted in increasing py. Writes never touch bytes outside the C span. |
| PK-F-02 | Preserve MT·NT·(3Q+2) logical actions, their set, and their order. In single-bank mode, actions retire strictly in sequential index order. In ping-pong mode (preserving the existing controller overlap), only a background COMPUTE of a non-final chunk (c < Q−1) may retire after the READ_A/READ_B actions of the next chunk (c+1) of the same tile, and it must report retirement before the next COMPUTE launches and before COLLECT. Retirement may be reported on the next COMPUTE launch edge only when the earlier COMPUTE completed at least one cycle before that launch and its report was deferred because a foreground action retired on its completion edge. A report after the next COMPUTE launch, a launch before actual completion, and a report coincident with or after COLLECT violate the order; every other order is strict. The WRITE_C action of a tile that completes a pooled row issues that row's commands; every other WRITE_C action retires without a physical transaction. A/B reads, compute and collection are unchanged; WG remains selectable. LAST_DMA_WR counts actual write-pending cycles. No write overlaps the next tile (C-store overlap remains unapproved). |
| PK-F-03 | DONE and the normal IRQ assert only after the B response of the final pooled row. A write response error takes the existing job-error path. |

## 4. Proposed programmer interface

The released ZED_CTRL sheet stays authoritative for the shipping design. If Gate C approves, C2 adds a **PK_C1_PROPOSAL** sheet to the [CSR workbook](../../fpga/zedboard/spec/zedboard_postproc_csr.xlsx) with the fields below and regenerates `m_zed_ctrl_csr.sv` from it, as B2 did for WG. Offsets are from ZB_NPU_EXT_BASE (0x43C0_2000). They avoid the performance block (0x000..0x038), the tensor mover (0x100..0x1FF), the VGU tables (0x400..0x57C) and WG (0x600..0x608, with 0x60C reserved for WG growth).

| Offset | Name | Access | Reset | Fields |
|---|---|---|---|---|
| 0x000 | EXT_CTRL | RW | 0 | existing bits 0..7 unchanged; **bit 8 pk_en**: pool/pack the output of the next VGU job |
| 0x700 | PK_GEOM | RW | 0 | [7:0] wout (8..128), [15:8] hout (2..254), [17:16] op (0 = max 2×2/s2; 1..3 reserved), other bits reserved/0 |
| 0x704 | PK_CAP | RO | 0x0020_8001 | [7:0] version = 1, [15:8] max wout = 128, [23:16] max channels = 32 |
| 0x708 | PK_STS | RO | 0 | [2:0] first rejection reason of the last START: 0 clear, 1 mode, 2 op, 3 geometry, 4 M mismatch, 5 channels |

| ID | Required behavior |
|---|---|
| PK-I-01 | Map only the three new aligned words plus EXT_CTRL bit 8. Preserve AXI4-Lite aligned 32-bit access, partial-write rejection, SLVERR for unmapped offsets (including 0x70C and above in the page), read-only PK_CAP/PK_STS and existing coefficient-write protection while busy. An idle driver probes bit 8 by write/read/restore with the other options preserved and reads PK_CAP only after a successful probe. |
| PK-I-02 | On accepted START atomically capture pk_en, PK_GEOM and the C base together with the existing descriptor. Later staging writes affect the next START only. Clear PK_STS on accepted START and on hard/soft recovery. A busy START invokes the existing reject policy. |
| PK-V-01 | Before the first DMA, when pk_en = 1, check in order: (1 mode) vgu_en = 1 and cnn_int8 = 0; (2 op) op = 0; (3 geometry) hout, wout even, hout ≥ 2, 8 ≤ wout ≤ 128; (4 M mismatch) hout·wout = M (widened before compare); (5 channels) N mod 8 = 0 and N ≤ 32. Record the first failing reason. |
| PK-V-02 | Range checks use the pooled C span C_BASE .. C_BASE + M·N/4 − 1 instead of the VGU tile span: 8-byte alignment, 65-bit wrap, inclusive overlap with A (compact WG span or Packed-A span) and B, DMA aperture. Preserve ERROR_CODE priority: geometry/dimension/mode = 1, then for each operand in A, B, C order alignment = 2 followed by wrap = 3 (A alignment, A wrap, B alignment, B wrap, C alignment, C wrap), then overlap = 4, then aperture = 9. If any PK-V-01 check fails, PK_STS records its first failing reason even when an inherited cause of code 1 is also present. PK_STS stays clear only when no PK-V-01 check fails. On any rejection enter ERROR with the error IRQ, zero physical transactions, no scratch writes and no DONE. |
| PK-R-01 | On soft reset, isolation or abort stop new pooled-row emission, suppress normal completion, drain transactions already offered/accepted under the existing DMA ownership contract, and keep stalled AW/W offers stable until handshake or isolation. Partial pooled rows already in DDR are not rolled back; firmware discards all C after an unsuccessful job. |
| PK-R-02 | Clear row-buffer slot ownership, the horizontal hold register, pending emission and captured geometry on reset/recovery and before reuse by a new job. A new job never emits or completes a row from a previous job's buffer contents. |

## 5. Firmware contract

**PK-S-01.** Probe capability once at init. Use the PL path only for a supported job (PK-T-03) with the VGU enabled; otherwise keep the ARM unpack + pool. A benchmark that explicitly requests C on a bitstream without it must fail with a new status (proposed `ST_NO_PK = 18`); an automatic policy falls back silently and records the choice. Write PK_GEOM and read it back before START, set EXT_CTRL = options | VGU bits | WG bit | pk_en and read it back (existing ST_MODE_READBACK). Clear pk_en for every non-pooled job and restore the caller's options after inference.

**PK-S-02.** The C buffer then holds the pooled NHWC tensor (Hp·Wp·N bytes). The next 3×3 convolution with WG uses it as its compact source. The approved WG-S-02 ownership rule stays in force: copy it into the aligned uncached DMA A buffer, barrier, then START, and charge the copy to that layer's prep timer (C-D8 proposes a zero-copy alternative). Without WG, the existing pack_input() reads the tensor as `x`. Before the FC job, copy the 2,048-byte pool2 tensor from uncached C into the cached activation buffer with 64-bit reads and run the existing FC pack unchanged. Charge copies to the stage that consumes them and keep the existing per-layer `pool` timer as the time spent on the pooled tensor (now copy only).

**PK-S-03.** Diagnostic passes poison the pooled C span plus the existing 4 KiB guard, check the guard after the job (ST_DMA_GUARD) and export the pooled span as `poolN.out`. Parity is defined on logical tensors (VGU-P-02); the exported span must equal the reference pool tensor byte for byte. Timed and diagnostic passes stay separate.

**PK-P-01.** Compare the same bitstream and ELF at 100 MHz with C off and on, VGU output, WG on and both DMA options on (the shipping configuration), on matched image IDs, reading back EXT_CTRL for all five jobs. Apply the approved C targets: ≥2% lower mean end-to-end latency, P95 no worse than control, ≥75% less summed pooled-layer ARM unpack + pool time, ≥18,432 fewer HP0 bytes per image, and identical logits and predictions on the 1,000-image set (771 correct). See [C-D10](GATE_C_DECISIONS.md) for the control definition.
