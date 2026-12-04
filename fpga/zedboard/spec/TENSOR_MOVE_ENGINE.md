# Tensor Move Engine (TME) — Concat / Slice / Upsample / Transpose / Reshape

RTL: [`rtl/npu_tensor_mover.sv`](../rtl/npu_tensor_mover.sv) · integration: [`rtl/zedboard_npu_subsys.sv`](../rtl/zedboard_npu_subsys.sv) ·
driver: [`sw/zedboard_tensor_mover.h`](../sw/zedboard_tensor_mover.h) / [`.c`](../sw/zedboard_tensor_mover.c)

## 1. Why a separate block

The NPU DMA has only three fixed commands, `READ_A`, `READ_B`, `WRITE_C`, working on 8×8 tiles / 512 B chunks
(`rtl/npu_controller.sv`). Tensor layout transformations need no computation, only moving bytes with
multi-dimensional addressing. The TME is therefore an independent DDR → DDR DMA placed next to the NPU:

* The GEMM controller/DMA is not modified: the P4 golden replay, SVA and ABI 1.0 are unchanged.
* It shares the `S_AXI_HP0` port: the TME is granted the bus when the NPU gasket has no transaction in flight
  (`!read_pending && !write_pending`) and holds the bus until the job finishes. If the NPU issues a request in the meantime,
  the NPU's `VALID` is held waiting (AXI-legal). Both jobs can start at the same time; results are correct when they
  use non-overlapping memory regions.

## 2. Programming model

A job consists of **two walks** over the same byte stream:

```
walk = { ADDR, RUN, (CNT1,STR1), (CNT2,STR2), (CNT3,STR3), (CNT4,STR4) }
for i4 < CNT4, i3 < CNT3, i2 < CNT2, i1 < CNT1:
    segment = ADDR + i1*STR1 + i2*STR2 + i3*STR3 + i4*STR4, of RUN consecutive bytes
```

Byte *k* of the source walk is written to byte *k* of the destination walk.

* `RUN`, `CNTk` ∈ 1..65535; `STRk` is a signed 32-bit byte stride (0 = repeat, negative = go backwards).
* Both walks must have the same total byte count (≤ 16 MiB), checked at START.
* No alignment required: addresses and lengths are arbitrary at byte granularity (partial bytes are written with `WSTRB`).
* Each burst is checked to lie within the DMA window `[DMA_FIRST, DMA_LAST]` **before it is issued**.

### Formulas for each operation (HWC tensor, `e` = bytes/element)

| Operation | Source | Destination |
| --- | --- | --- |
| Reshape / Flatten | `RUN = total` (or no TME run needed if the byte order is unchanged) | contiguous |
| Concat along C (each input) | contiguous `h·w·Cᵢ·e` | `ADDR = dst + c_off·e`, `RUN = Cᵢ·e`, `(w, C·e)`, `(h, w·C·e)` |
| Concat along H | straight copy to `dst + h_off·w·C·e` | contiguous |
| Slice `[h0:h1, w0:w1, c0:c1]` | `ADDR = src + ((h0·W+w0)·C+c0)·e`, `RUN = (c1-c0)·e`, `(w1-w0, C·e)`, `(h1-h0, W·C·e)` | contiguous |
| Upsample nearest `fy×fx` | `RUN = C·e`, `(fx, 0)`, `(W, C·e)`, `(fy, 0)`, `(H, W·C·e)` | contiguous |
| Transpose 2-D `R×C` | `RUN = e`, `(R, C·e)`, `(C, e)` | contiguous |
| Permute 4-D (e.g. NCHW→NHWC) | `RUN = e` (or the innermost axis if it is unchanged), strides following the permutation | contiguous |

The functions `zb_tme_copy`, `zb_tme_concat_c`, `zb_tme_concat_h`, `zb_tme_slice_hwc`, `zb_tme_upsample_hwc`,
`zb_tme_transpose2d`, `zb_tme_permute4` build these descriptors.

## 3. Register map (`ZB_NPU_EXT_BASE + 0x100`, i.e. `0x43C0_2100`)

| Offset | Name | Access | Meaning |
| --- | --- | --- | --- |
| `0x00` | `TME_ID` | RO | `0x544D4531` ("TME1") |
| `0x04` | `CTRL` | W / RW | bit0 `START` (pulse), bit1 `ABORT` (pulse), bit2 `IRQ_EN` (readable) |
| `0x08` | `STATUS` | RO + W1C | bit0 `BUSY`, bit1 `DONE` (W1C), bit2 `ERROR` (W1C), bit3 holding the bus, `[15:8]` error code |
| `0x0C` | `CYCLES` | RO | PL cycle count of the most recent job |
| `0x10` | `TOTAL` | RO | byte count of the checked job |
| `0x14` | `CAPS` | RO | `[15:0]` byte FIFO (512), `[19:16]` max outstanding read bursts (4), `[23:20]` write bursts awaiting B (4), `[31:24]` number of dimensions (4) |
| `0x20..0x44` | `SRC_*` | RW | `ADDR, RUN, CNT1, STR1, CNT2, STR2, CNT3, STR3, CNT4, STR4` |
| `0x50..0x74` | `DST_*` | RW | same as above |

Writing a descriptor or `START` while `BUSY` → `SLVERR`; a write without all 4 byte strobes → `SLVERR`; an unmapped
offset → `SLVERR`. The subsystem `irq_o` = NPU interrupt OR (`IRQ_EN` && (`DONE` || `ERROR`)).
Every write to `CTRL` also rewrites `IRQ_EN`, so `START`/`ABORT` must carry bit 2 to keep the interrupt enabled.
`DONE`/`ERROR` (and the interrupt) **appear only once the job has ended** (`BUSY=0`): an error encountered while bursts are still draining is held
in the job's internal register, so neither a W1C nor the ISR can clear it and turn a failed job into `DONE`
(SVA `TME_status_retired`).

**Shared interrupt (SPI 61).** The NPU driver's ISR calls a secondary handler registered by the TME driver
(`zb_tme_set_irq(true)` → `zb_npu_set_aux_irq_handler`). This handler latches and clears the TME's `DONE`/`ERROR`.
The ISR treats GEMM as complete only when the NPU's `IRQ_STATUS` is nonzero. The NPU driver never reads the `0x2100` region itself, so it remains
safe with old bitstreams. `zb_tme_wait()` reads `STATUS`, does the W1C and takes the value latched by the ISR inside an IRQ-masked section (`cpsid i`), so each
completion is received exactly once; it returns 0 only when the job reports `DONE`;
with no job it returns `-ZB_TME_E_ARG`, like the host model.

Error codes: 1 invalid descriptor (RUN/CNT = 0 or > 65535) · 2 source byte total ≠ destination · 3 > 16 MiB ·
4 burst outside the DMA window · 5 `RRESP` error · 6 `BRESP` error · 7 protocol error (`RLAST`/`RID`/`BID`) · 8 ABORT.
Errors 1–3 are detected before any transaction (the driver also checks beforehand with saturating multiplication, so a product
such as `16 × 32768⁴ = 2⁶⁴` does not wrap to 0). Errors 4–8: stop issuing new bursts, wait for all in-flight bursts and then release the
bus; destination data written before the error is not rolled back.

## 4. Microarchitecture

* **Walker ×2** (`npu_tm_walker`): 4-level counter + 4 accumulating pointers (no multiplication); each step outputs the next segment address.
* **Reader**: splits source segments into INCR bursts ≤ 16×8 B, never crossing a 4 KiB boundary; up to 4 read bursts in flight (ID 0,
  returned in order). AR is issued only when the FIFO has room for the whole burst (`RREADY` always = 1, no R back-pressure).
* **512 B byte FIFO**: 8 LUTRAM lanes of 64×8; each R beat writes up to 8 bytes into 8 different lanes at any byte position
  (byte rotation), each W beat reads 8 consecutive bytes from any position.
* **Writer**: AW is issued only when the FIFO already holds all the bytes of the burst ⇒ W never waits for data;
  W goes through one register stage; up to 4 write bursts awaiting B.
* The geometry of the next burst is computed over **2 register stages** (stage 1: segment address, remaining bytes, distance to the
  end of the window; stage 2: burst byte count, last beat, window check, end of segment). After each issue, the `*_age_q` counter
  blocks the next issue for 2 cycles so the values used always reflect the updated walker. A 1-stage version did not meet 100 MHz
  (WNS -0.675 ns, path `r_off → address add → min → window compare`, 20 logic levels).
* SVA (`ifndef SYNTHESIS`): FIFO bounds, AR/AW/W stable while waiting for READY, no 4 KiB crossing, issue only while
  owning the bus, clean completion (FIFO empty, no reserved bytes left).

## 5. Verification

`sim/zedboard_subsys_tb.sv` → `run_tme_tests()` / `run_tme_concurrent()` (Verilator, `--assert`). The reference
model expands the two walks into a list of byte addresses and compares **the whole 256 KiB of DDR** after each job
(detecting both extra and missing writes):

* Directed: misaligned copy, concat C (2 parts), slice HWC, upsample 2× (6×5×3 and 13×13×8), transpose int8/int32,
  NCHW→NHWC int16, row flip (negative stride), 9000 B across several 4 KiB pages, 32 KiB copy; with and without 20-cycle DDR
  latency + random stalls on every AXI channel.
* Errors 1/2/3/4 (destination outside the window, source straddling the window boundary) — DDR unchanged; ABORT mid-job → code 8, bus released,
  descriptor lock returns `SLVERR`; IRQ enabled/disabled via W1C.
* 40 random jobs (negative/0 strides, arbitrary alignment, random latency and stalls).
* Protocol errors: injecting an early `RLAST` 4 times → code 7, bus released, then a 32 KiB copy must PASS. SVA `TME_clean_start`
  requires no reserved bytes/pending bursts left when a new job takes the bus (the version before the fix violated this assertion).
* IRQ enabled + `RLAST` error while draining: the interrupt rises only when `BUSY=0`, carrying code 7; after the "ISR" W1C there is no late `DONE`
  (the earlier version that reported errors early failed this case).
* GEMM 9×17×300 and transpose 64×96 run concurrently: both bit-exact, with the TME holding the bus while the NPU job is running.
* `sw/zedboard_tme_host_test.c`: the helper functions compared against naive C implementations (copy, concat C/H, slice, upsample,
  transpose, all 24 4-D permutations).

Run in `sim/run_regression.py` (step 2 and step 4).

## 6. Simulated performance (100 MHz, 64 bit = 8 B/cycle peak)

| Job | DDR latency | B/cycle |
| --- | --- | --- |
| copy 32 KiB | 1 / 20 + stall | 7.07 / 4.82 |
| upsample 2× 13×13×8 → 26×26×8 | 1 / 20 + stall | 2.64 / 1.43 |
| transpose int8 13×21 / 64×96 | 1 / 20 + stall | 0.33 / 0.18 |
| transpose int32 9×11 | 1 | 1.23 |

### Timing and resources (Vivado 2025.1, OOC `zedboard_npu_subsys`, xc7z020clg484-1, 100 MHz, routed)

| | LUT | LUTRAM | FF | DSP | BRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| `u_tensor_mover` | 2,465 | 96 | 1,700 | 2 | 0 |
| `u_npu_wrapper` (NPU) | 11,856 | 0 | 8,513 | 7 | 3 |
| whole subsystem | 14,716 | 96 | 11,095 | 9 | 3 |

WNS **+0.227 ns**, WHS **+0.081 ns**, 0 failing endpoints, 0 DRC errors. The critical path is the update of the TME's reserved-byte
counter (`rp_q → rsv_q`). The size-check multiplier at START preselects CNT one cycle earlier (without this, WNS was only +0.019 ns). This is an OOC run constrained only by the clock (no PS7/AXI Interconnect yet), so it cannot yet replace the figures of the full SoC build.

Transpose with 1-byte elements is latency-bound: each element is a separate read burst, with at most 4 bursts in flight.
If more speed is needed, the next direction is block transpose in internal SRAM (read whole rows, permute on chip).

## 7. Limits and work not yet done

* The bitstream `reports/soc_100mhz/*.bit` **has not been rebuilt** with the TME; the IP package `ip_package/npu_zynq_v1.1` has not been repackaged.
  `scripts/build_zedboard_soc.tcl` has had `npu_tensor_mover.sv` added.
* Not yet run on the board.
* Old bitstreams have no `0x2100` region: reading `TME_ID` returns `SLVERR` → data abort on the Cortex-A9. Only call `zb_tme_*`
  with a bitstream that contains the TME; the rest of the driver and the MNIST application do not touch the TME.
* The TME holds the bus for the whole job: a long job (e.g. a large int8 transpose) makes a concurrently running NPU job wait correspondingly.
* Overlapping source and destination regions: not supported (undefined result).
