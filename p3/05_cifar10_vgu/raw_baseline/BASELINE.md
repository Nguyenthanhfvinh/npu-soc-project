# Sequential raw GEMM baseline

The independent CPU reference is [reference.py](../reference.py). The firmware consumes
the same serialized INT8 images, runs conv1, conv2, conv3, conv4 and fc10 in sequence,
and uses each computed activation for the next job. ARM applies per-channel bias,
requantization and ReLU to raw convolution accumulators, pools after conv2 and conv4,
then adds the FC bias and chooses the first maximum. Expected tensors stay on the host.
The build takes weights, coefficients and layer dimensions from the frozen checkpoint
and graph. The driver polls for completion with broadcast, trim, DMA pipeline and
legacy fused post-processing disabled.

## Reproduce the runs

Use Python 3.11+, NumPy, host GCC and a Cortex-A9 bare-metal GCC toolchain. Set
`REF` to the output of [verify.py](../verify.py) and `BUILD` to a fresh scratch directory.
Run from this directory.

```sh
python -B build.py host $BUILD/raw-host
python -B run.py $BUILD/raw-host "$REF" $BUILD/raw-host-run --mode raw
python -B build.py board $BUILD/raw-arm --cc arm-none-eabi-gcc
```

Since issue #8 the same firmware also runs the VGU path (`--mode vgu`); the raw path
keeps the numerics and stage boundaries below and adds a `cfg` stage for the per-job
EXT_CTRL write. See [FIRMWARE.md](FIRMWARE.md). The archived issue #4 evidence was
produced by the earlier raw-only build.

After board authorization, connect the ZedBoard JTAG cable and run the following with
XSDB and its hardware server available. This resets the board and loads the 100 MHz BIT
and raw firmware once for each pass. On Windows, pass the path to Vitis `xsdb.bat`.

```sh
python -B run.py $BUILD/raw-arm "$REF" $BUILD/raw-board-run --mode raw --xsdb xsdb
```

The runner checks the two input files and frozen comparison tensors before launch.
It preserves the exact executable, compiler invocation, UTC timestamps, model and
input hashes, extension readback, and per-pass outputs. Board runs also record the
BIT/XSA digests and FCLK0 divider readback. Keep diagnostic dumps in the local run
directory under Gate 1 decision D-08.

## Buffer ownership and physical bounds

Packed A starts at `0x10000000`. Each group of eight spatial rows is lowered directly
from the live NHWC tensor into a cached tile and copied to every N tile. The temporary
tile is at most 16,384 bytes. B is packed once at model load, including the OHWI-to-KN
permutation and K/lane padding. All five B streams stay resident. The raw tile-major
INT32 C buffer starts at `0x10800000`. The next job reuses A and C only after DONE,
the driver's HP0 drain and software post-processing.

| Job | M × N × K | Actions | A bytes | Resident B start | B bytes | C bytes |
|---|---|---:|---:|---|---:|---:|
| conv1 | 1024 × 16 × 27 | 1,280 | 131,072 | 0x10400000 | 131,072 | 65,536 |
| conv2 | 1024 × 16 × 144 | 2,816 | 393,216 | 0x10420000 | 393,216 | 65,536 |
| conv3 | 256 × 32 × 144 | 1,408 | 196,608 | 0x10480000 | 196,608 | 32,768 |
| conv4 | 256 × 32 × 288 | 2,176 | 327,680 | 0x104b0000 | 327,680 | 32,768 |
| fc10 | 1 × 10 × 2048 | 196 | 32,768 | 0x10500000 | 32,768 | 512 |

Conv2 is the largest single job at 851,968 bytes. Its M equals the limit of 1,024.
The maximum N, K and action count across all jobs are 32, 2,048 and 2,816 against
limits of 256, 4,096 and 65,536. The build checks every job and actual address range.
Resident B ends at `0x10508000` exclusive. Maximum C ends at `0x10810000`, below
the capture control at `0x10fe0000` and system mailbox at `0x10ffff00`. The DMA
window spans 16 MiB. A and B together contribute 2,162,688 read bytes and raw C
197,120 write bytes per image, from the ABI transfer sizes.

Two cached 16,384-byte activation banks alternate at each conv/pool producer.
A pooled bank becomes reusable as soon as the next producer has consumed its input.
Flatten reuses the final pooled NHWC bytes in place. A separate 65,536-byte INT32
scratch records unpacked accumulators only during diagnostics. The ELF and stacks sit
below `0x04000000`, where the debugger stages the input set. The debugger reads the
output beginning at `0x05000000` after firmware cleans the result cache lines.

## Parity and measurement

The untimed pass exports every logical boundary for the first ten images per class.
The timed pass processes the first 100 per class with no warm-up or sample removal.
Each sample spans resident input to argmax. Prep includes im2col and A packing.
GEMM measures the polling START write through DONE observation. Post includes C
unpacking and numerical operations. Pool is timed separately. CPU cost sums prep,
post and pool for all five jobs. CSR setup, HP0 drain and timer overhead remain in
end-to-end latency. Preprocessing is offline in the frozen input export. Weight packing,
debugger transfers and result serialization occur outside per-image measurements.
The board timer runs at 333,333,333 ticks/s. The CSV stores ticks per image and the
summary gives mean, median, P95, minimum and maximum in ticks and microseconds.

Host emulation matched all 15 tensor digests for 100 images and all ten logits and
predictions for 1,000 images, with 771 correct labels. Independent CPU replay matched
the same frozen digests. The host profile includes CPU emulation of packed GEMM.
Its mean elapsed time was 4,839.610 µs and mean prep/post/pool sum was 350.593 µs.
The raw-tile emulator and four CPU reference tests ran successfully.
[Host evidence](evidence/host-profile.json) · [Cortex-A9 build record](evidence/build.json)
· [Cortex-A9 executable](evidence/raw.elf)

| Issue #4 criterion | Evidence on 28 November 2026 | Open item |
|---|---|---|
| Intermediate tensors, logits, predictions and job fit | CPU reference and host firmware parity passed on both fixed sets. The allocation check passed for all five jobs. | Physical ZedBoard parity is `NOT_RUN`. |
| Per-layer and end-to-end profile | Host timings and build options are archived. The Cortex-A9 ELF is ready. | The two JTAG loads were deferred pending explicit board authorization. Physical timings and runtime readback are `NOT_RUN`. |
| Architecture targets and resource budget | Relative latency, CPU and post-route resource targets are proposed below. | Absolute ARM targets require the physical profile. Architecture approval remains open for issue #5. |

## Architecture review proposal

For a same-bitstream G/V comparison, let P be the measured mean sum of the four
raw convolution post stages, excluding pooling. Propose reducing mean CPU cost by
at least 0.50P and mean end-to-end latency by at least 0.25P, with P95 end-to-end
latency at or below raw P95. This reserves half the present post budget for packed
INT8 unpacking and additional margin for VGU configuration and execution. Use the
paired 1,000-image runs, fixed DMA options, per-layer clocks and all parity checks.
The host run gives P = 197.002 µs. Board measurements supply the absolute ARM targets.

Proposed incremental post-route ceilings are 1,000 LUTs, 1,500 FFs, one RAMB36 and
four DSP48E1s, with setup and hold slack at least zero at 100 MHz. Four DSPs allow
a time-shared wide multiply, and one BRAM can hold the channel parameters. Compare
both implementations at the same part, constraints and tool settings. The historical
raw build used 12,744 LUTs, 10,650 FFs, three RAMB36s and three DSPs. These ceilings
and performance targets are proposals for issue #5 architecture review.
