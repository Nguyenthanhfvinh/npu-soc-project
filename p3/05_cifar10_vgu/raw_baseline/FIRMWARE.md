# VGU layer dispatch in the ZedBoard firmware (issue #8)

One firmware build runs the frozen CIFAR-10 graph on either path of the same bitstream:

| Mode | conv1..conv4 | fc10 | ARM work after each job |
|---|---|---|---|
| `raw` (G) | raw INT32, 256 B per tile | raw INT32 | unpack, bias + requant + ReLU, pool, re-pack |
| `vgu` (V) | inline VGU, tile-packed INT8, 64 B per tile (VGU-L-07) | raw INT32 (VGU-W-04) | unpack, pool, re-pack; fc10 bias and argmax (VGU-W-05) |

Control word 3 selects raw (bit 0 clear) or VGU (bit 0 set) and the DMA policy.
Use `run.py --dma-options auto|on|off` with either host or board firmware.
The default, `auto`, selects TRIM_K and DMA_PIPE together when both capability bits
read back and clears both otherwise. Explicit `on` requires both bits. Explicit
`off` selects the original full-fetch, single-outstanding path. The public request
values for raw/VGU are 0/1 (auto), 2/3 (off), and 4/5 (on).
Both modes use the same model, input order, buffers and packing code.
A-broadcast stays disabled. Every physical A and B chunk occupies 512 bytes under
ABI 1.0. TRIM_K reads only `valid_k * 8` bytes of each chunk (only a final partial K
chunk is shorter) without changing its address or the next chunk's offset. DMA_PIPE
allows up to four read bursts in flight and one-beat-per-cycle C stores. Per-layer selection comes from `post` in
[graph.json](../graph.json): `vgu_relu` layers use the VGU in V mode, `raw_int32`
layers never do. The build rejects any other `post` value or a VGU layer with N > 32.
Architecture and ABI: [rtl_change_review.md](../../../fpga/zedboard/rtl_change_review.md)
sections 6-7 and [GATE2_DECISIONS.md](../GATE2_DECISIONS.md) (A-01..A-05).

## Driver ABI ([zedboard_npu_driver.h](../../../fpga/zedboard/sw/zedboard_npu_driver.h))

| Function | Behavior |
|---|---|
| `zb_npu_init()` | Probes `EXT_CTRL` with bits 2..6 set. `zb_npu_has_vgu()` is true only if `VGU_EN` and `VGU_RELU` both read back. EXT_CTRL is then cleared. |
| `zb_npu_load_vgu_params(bias, m0, shift, n)` | Writes slots `0..n-1` of `0x43C0_2400/2480/2500`. Returns `-22` for `n` outside 1..32 or null pointers and `-95` without the VGU. A pre-VGU bitstream returns SLVERR at these addresses, so the driver never writes them on that bitstream. Value ranges are left to the NPU, which rejects them at START. |
| `zb_npu_read_vgu_params()` | Reads the tables back. The diagnostic pass uses it to check channel order. |
| `zb_npu_set_ext(bcast, opts, clear)` | Now returns the `EXT_CTRL` readback. It accepts `ZB_EXT_VGU_EN` and `ZB_EXT_VGU_RELU` and drops bits the bitstream does not implement. Existing callers ignore the return value and are unchanged. |
| `zb_npu_read_ext_ctrl()`, `zb_npu_read_ident()` | Return the mode readback and the `NPU_ID`, `ABI_VERSION` and `EXT_ID` values for run records. |

Host emulation (`-DZEDBOARD_HOST_EMULATION`) implements the A-04 contract. VAL1 rejects
`N > 32`, `CNN_INT8` together with `VGU_EN`, and an active channel with M0 outside
[2^30, 2^31-1] or S outside [31, 62], returning `-1` before any C write. Requantization
uses an exact 64-bit product with round half away from zero. RELU clamps to [0,127] and
NONE to [-128,127]. Padded rows and columns are written as 0. Two environment variables
drive the failure paths: `ZB_HOST_NO_VGU=1` emulates a pre-VGU bitstream, and
`ZB_HOST_FAIL_JOB=<n>` fails the n-th job with `-9`.

## Per-job dispatch ([baseline.c](baseline.c))

At model load, the firmware packs B once and V mode validates each VGU layer's tables
(VGU-Q-07/13). The check requires M0 in [2^30, 2^31-1], S in [31, 62], |bias| ≤ 2^30 and
N ≤ 32. Coefficients are never clamped. For each job:

1. **cfg**: in V mode, load the layer's N coefficient slots. In both modes, write
   `EXT_CTRL` and compare its readback with the requested mode and effective DMA
   options. Enabled raw jobs read `0x0c`, including fc10 on either path. Enabled
   VGU+RELU convolutions read `0x6c`. With the pair off these values are 0 and
   `0x60`, respectively.
2. **prep**: im2col and A packing (unchanged from issue #4).
3. **gemm**: START to DONE, then the HP0 drain (`zb_npu_profile_gemm`).
4. **post**: G runs the issue #4 INT32 loop. V reads each 8x8 tile row with one 64-bit
   load from the uncached C buffer and scatters it into the cached NHWC activation. It
   performs no arithmetic and never reads padded lanes.
5. **pool**: identical 2x2/s2 INT8 max-pool in both modes. The result feeds the next
   im2col or the fc10 flatten view.

CPU cost is cfg + prep + post + pool. End-to-end time runs from the resident input to the
argmax write (VGU-M-02/04). The timed pass and the diagnostic pass are separate runs.

## Work buffers and DMA bounds

| Buffer | Address | Size | Owner and lifetime |
|---|---|---|---|
| Packed A | `0x1000_0000` | ≤ 393,216 B (conv2) | Rewritten in prep. Read by the NPU in gemm. |
| Resident B, five streams | `0x1040_0000..0x1050_7FFF` | 1,081,344 B | Written once at model load. |
| C | `0x1080_0000` | raw T×256 (≤ 65,536 B), VGU T×64 (≤ 16,384 B) | NPU write. Consumed in post. |
| C guard (diagnostic) | C + span | 4,096 B | Poisoned before each job and checked after it. |
| Control block | `0x10FE_0000` | 28 B | Debugger and firmware. |
| JTAG mailbox | `0x10FF_FF00` | 56 B | Firmware progress and fault state. |
| Activations, tile, INT32 diagnostic scratch | cached `.bss` (`activation` 32,768 B, `tile_a` 16,384 B, `logical_acc` 65,536 B) | | Below `0x0400_0000` (checked from the ELF symbols). |
| Input set / result | `0x0400_0000` / `0x0500_0000` | | Debugger in / out. |

`build.py` checks every job against these ranges. A, B and C must not overlap, and C plus
its guard must end below the control block. The VGU span must equal T×64 and the raw span
T×256 (VGU-L-06/07). The inventory goes to `build.json` under `allocation`, `physical`
and `cached_buffers`. At START the NPU repeats the range check (`ERROR_CODE` 3/4/9).

## Run record and status

The run record header (`CIF2`, 144 B) holds the count, PL clock, effective DMA bits
read back at setup, model
load ticks, mode and capability bits. It also stores `NPU_ID`/`ABI_VERSION`/`EXT_ID`, the
EXT_CTRL readback for each job on image 0, the model SHA-256 and the firmware source
SHA-256. The firmware digest covers `baseline.c`, the driver, `boot_a9.S` and the linker
script, and is computed by `build.py`. `run.py` checks every header field against the
build record, capability probe and requested policy. The summary records the request under
`dma_policy`, the selected bits under `gemm_options`, and individual readbacks under
`passes.*.job_ext_ctrl`. It then adds the executable, input-set and, on
board, BIT/XSA SHA-256 values. Timed records add a `cfg` stage to the issue #4 layout.
In V mode, the diagnostic record stores each VGU layer's full packed C span where the
INT32 accumulator would sit. `run.py` compares that span byte for byte, including padded
lanes, against the frozen `convN.out` rearranged to VGU-L-07 (VGU-P-03). It checks every
other boundary against its frozen SHA-256.

Failures never fall back to the other mode. The status is written to control block word 4
on the board or returned as the exit code on the host. The detail value goes to word 5,
the image index to word 6, and `run.py` records all three under `passes.*.status`:

| Code | Name | Cause |
|---:|---|---|
| 2 | BAD_CONTROL | Unknown pass or mode request. |
| 4 | NPU_INIT | NPU, ABI or ZED1 identity mismatch. |
| 5 | EXT_STATE | Setup EXT_CTRL readback differs from the selected pair, or the PL clock differs from 100 MHz. |
| 6 | JOB_ERROR | The NPU rejected or failed a job. Detail holds the driver code (−1 BAD_DIM … −9 range, −110 timeout). |
| 9 | VGU_UNSUPPORTED | V mode on a bitstream without the VGU capability. |
| 10 | BAD_VGU_PARAMS | Model coefficients are outside the VGU contract. Detail holds the job index. |
| 11 | VGU_PARAM_LOAD | The coefficient write was refused. |
| 12 | MODE_READBACK | The EXT_CTRL readback differs from the job mode. |
| 13 | VGU_PARAM_READBACK | The table readback differs from the model (diagnostic pass). Detail holds the channel. |
| 14 | DMA_GUARD | A write landed past the C span (diagnostic pass). Detail holds the byte offset. |
| 15 | DMA_PAIR_UNSUPPORTED | Explicit on requires TRIM_K and DMA_PIPE. Detail holds the probed capability mask. |

## Reproduce (no board)

Set `REF` to the output of [verify.py](../verify.py) and `BUILD` to a fresh scratch directory.

```sh
python -B build.py host $BUILD/fw-host
for setting in off on; do
  for mode in raw vgu; do
    python -B run.py $BUILD/fw-host "$REF" "$BUILD/fw-$mode-$setting" --mode "$mode" --dma-options "$setting"
  done
  python -B compare.py "$BUILD/fw-raw-$setting" "$BUILD/fw-vgu-$setting" "$BUILD/raw-vgu-$setting.json"
done
for mode in raw vgu; do
  python -B compare.py "$BUILD/fw-$mode-off" "$BUILD/fw-$mode-on" "$BUILD/$mode-dma-ab.json" --dma-ab
done
python -B build.py host $BUILD/vgutest --app vgutest && $BUILD/vgutest/vgutest-host.exe
python -B build.py board $BUILD/fw-arm                    # Vitis 2025.1 arm-none-eabi-gcc
python -B build.py board $BUILD/vgutest-arm --app vgutest
ZB_HOST_NO_VGU=1 python -B run.py $BUILD/fw-host "$REF" $BUILD/fw-novgu --mode vgu     # expect VGU_UNSUPPORTED
ZB_HOST_FAIL_JOB=13 python -B run.py $BUILD/fw-host "$REF" $BUILD/fw-jobfail --mode vgu # expect JOB_ERROR
```

The [A2 board plan](../../06_upgrade_profile/A2.md) specifies the four capture cells,
staged BIT/XSA hashes, per-job counters and physical self-test entry condition.
The [D2 qualification report](../reports/d2_qualification.md) records the enabled and
disabled firmware runs, independent layer simulations and chained RTL evidence.

## Directed self-test ([vgu_selftest.c](vgu_selftest.c))

The self-test builds for host and Cortex-A9 and takes its expected bytes from
[directed.json](../artifacts/directed.json). Its 82 checks cover:

- the 10×17 RAW → VGU_RELU → RAW sequence as an identity GEMM. Every C byte is compared,
  including padded lanes, and no write may land past the span.
- channel order over all 32 slots and four N tiles (y = r + c), RELU and NONE, M tail of 13.
- the 17 scalar cases, including INT32 extrema, ties at S = 31/33/62, saturation and ReLU edges,
  and M0 = 2^30 and 2^31−1. They run as one M = 1, N = 17 job in both activation modes.
- rejection with zero C writes for M0 = 2^30−1, 2^31 and 0, S = 30 and 63, an invalid slot
  that becomes active, N = 33, and CNN_INT8 with VGU_EN. A legal job runs afterwards, and
  invalid slots at c ≥ N are ignored.
- loader argument checks and, on the host, the pre-VGU capability path.

## Evidence (host emulation and offline builds, 29 November 2026)

[evidence/vgu_fw](evidence/vgu_fw) holds the run summaries, the comparison, build records
and the self-test log. Host timings come from CPU emulation of the NPU, so they are not
ZedBoard figures. The VGU emulation also runs inside the `gemm` stage.

| Check | Result |
|---|---|
| Raw mode, 100 diagnostic images | All 15 VGU-L-08 boundaries match the frozen SHA-256 values. |
| VGU mode, 100 diagnostic images | All 11 boundaries outside the accumulators match. The four packed C spans match byte for byte, padded lanes included. Guard bands stay intact. |
| Both modes, 1,000 board-set images | Logits and argmax match the frozen tensors. Both score 771/1000 with identical predictions. |
| Run header checks | Identity, model and firmware digests and per-job mode readback (`0x60` ×4, `0x0` for fc10) pass in both modes. |
| Same-build G/V pairing | Executable, firmware, model, inputs, options and image order match. |
| Host G/V comparison (P = 246.659 µs) | CPU −285.7 µs (limit 0.50P = 123.3 µs), e2e −809.0 µs (limit 0.25P = 61.7 µs), P95 7,913 µs vs 8,098 µs. Conv post falls from 78.5/86.8/47.4/34.0 µs to 1.5/1.8/0.7/0.9 µs. VGU cfg costs 0.18-0.24 µs per conv job on the host. |
| Directed self-test (host) | 82 checks, 0 failures. Four of six injected emulator faults were detected: ignoring the N tile, missing column padding, floor rounding and a missing S range check. The two undetected faults changed only an internal span value and an out-of-bounds table read. |
| Failure paths | `ZB_HOST_NO_VGU=1` gives VGU_UNSUPPORTED (9) on the first job. `ZB_HOST_FAIL_JOB=13` gives JOB_ERROR (6), detail −9, image 2. |
| Cortex-A9 builds | `cifar10.elf` and `vgutest.elf` compile with `-Wall -Wextra -Werror`. The vector table is at `0x0010_0000` and cached buffers sit below `0x0400_0000`. |
| Legacy | MNIST host check: 100% bit-exact, PASS. TME host check: PASS. The MNIST, self-test and demo apps build for Cortex-A9 with `-Werror`, and the MNIST and demo apps build for the host with `-Werror`. |

Not run in this issue: no board pass or JTAG load was performed (issue #10). The RTL
CSR/VGU behavior is verified by issues #6, #7 and #9. When the issue #7 RTL lands, the
same `vgutest` and diagnostic checks apply to it unchanged.
