# Fixed-coefficient CNN INT8 output on ZedBoard

Plan version 1. Implementation scope and CSR configuration approved on 2026-11-27. See the execution record in section 7.

## 1. Inputs and scope

The user selected fixed MNIST convolution coefficients, the ZedBoard RTL tree
(`fpga/zedboard/rtl`), and an old/new comparison with retained execution logs.
The architectural baseline is `reports/do_an_npu/NPU_IP_HAS_v1.0.md`, particularly
sections 5, 6 and appendix D. The trained model source is
`p3/04_trained_workloads/artifacts/cnn.json`. The measured baseline and hashes are in
`reports/cnn_int8_postprocess/baseline.log`. The historical run used 10,000 images.
The working directory has no visible root Git metadata. Snapshot the actual RTL
tree before its first edit. The archived build is a separate reference.

## 2. Proposed functional contract

| ID | Existing behavior and source | Proposed behavior |
|---|---|---|
| PP-01 | Turbo CNN calls GEMM with M=676, N=8, K=9, then runs the output loop on ARM (`sw/zedboard_mnist_app.c`, function `run_cnn_npu_turbo`). | A software-selected job mode enables the fixed transform for this convolution only. Default, MLP, final FC and generic GEMM retain raw INT32. An explicitly requested fused job with another shape is rejected before DMA. Snapshot the mode on the same accepted command as the dimensions, before validation. |
| PP-02 | `sw/zedboard_mnist_app.c`, function `requant_relu_elem`, uses a wide bias sum, nearest rounding with ties away from zero, and saturation. | For each valid channel c, form the mathematical product (acc + bias[c]) × 1697394386, divide by 2^39 with the reference rounding, then clamp to [0,127]. Preserve precision for all INT32 accumulators, including extrema. Derive channel constants from the pinned model. |
| PP-03 | `rtl/npu_collector.sv` scans 32 pairs of INT32 values. `rtl/npu_controller.sv` emits a 256-byte C store and advances the tile address by 256. | Pack one 64-bit little-endian output word per tile row, with channel 0 in the low byte. Transfer eight words and advance the C base by 64 bytes per fused tile. Zero the four padding rows of the last tile. The 85 tiles produce 5,440 bytes of C payload. |
| PP-04 | `rtl/npu_csr.sv` validates the C span before starting. The DMA accepts an aligned byte length. | Validate exactly the chosen layout, including overflow, alignment, permitted memory and overlap. Commit completion after the final successful write response. Clear in-flight packed data on reset/recovery and prevent stale data reaching the next job. |
| PP-05 | The Turbo firmware copies 21,760 bytes of raw convolution output, pools in INT32 and requantizes 1,352 maxima. | Consume the packed bytes, max-pool valid pixels in INT8 and pack the existing FC input. Retain raw INT32 final logits. On an older bitstream, the normal Turbo path remains available. A benchmark explicitly requesting fused hardware must fail clearly if capability probing fails. |

## 3. Implementation scope

Paths in this section are relative to `fpga/zedboard/` unless otherwise indicated.

| Files | Planned change |
|---|---|
| `rtl/npu_collector.sv`, new `rtl/m_cnn_postproc.sv` | Reuse the existing two-accumulator scan. Pipeline two fixed-coefficient lanes, assemble four pairs per packed word, and wait for the last packed write before releasing the collector. Preserve the existing 32-pair completion count. Track actual packed writes separately for verification. |
| `rtl/npu_top.sv`, `rtl/npu_controller.sv`, `rtl/npu_csr.sv`, `rtl/npu_platform_wrapper.sv`, `rtl/zedboard_npu_subsys.sv` | Connect the accepted-job mode, input validation, C span, write length, stride and padded-row indication. Expose a discoverable reset-off feature through the board extension. Capture the pending option at command acceptance so a later control write cannot change the running job. |
| New `spec/zedboard_postproc_csr.xlsx` and its generated extension RTL if required by the CSR flow | Define the proposed board extension mode field in a VLSIT workbook. Assign its encoding after checking the existing ZED1 extension and its software readback. Keep a single source for the field definition and preserve existing control bits and access errors. The workbook and resulting software-visible mapping require human config review before integration. |
| `sw/zedboard_npu_driver.[ch]`, `sw/zedboard_mnist_app.c`, `sw/zedboard_demo_app.c`, `sw/zedboard_demo_protocol.h`, `sw/demo/zedboard_demo.py` | Add capability-aware mode selection, explicit raw/fused benchmark selection, software fallback for normal inference, packed output consumption, and functional host emulation. Record selected mode and active DMA options. Collect tensor checks and ARM stage timings in a separate diagnostic pass to preserve the timed inference boundary. |
| `scripts/build_zedboard_soc.tcl`, `sw/build_demo_firmware.py`, `scripts/demo_server.tcl` | Select the development BIT, ELF, symbols and PS initialization from one isolated output tree. Add the new module to the Vivado filelist. Resolve and log the actual artifact paths and hashes before board execution. |
| `sim/run_regression.py`, `sim/zedboard_subsys_tb.sv`, new `sim/cnn_postproc_properties.sv`, `sim/questa/questa.do` | Include the added module and independent checks. Keep verification expectations derived from the approved contract and trained model. Enable separate simulator output paths. |
| Repository `reports/cnn_int8_postprocess/` and new `scripts/compare_cnn_postproc.py` | Record the source snapshot, per-run evidence and paired comparison. Preserve archived runs and their artifacts. |

The PE array, DMA bus protocol and CPU reference arithmetic can be reused. The
existing shared assertion in `p4/assertions/npu_assertions.sv` checks completion of
32 collector pairs at store start. Keep that condition meaningful and add separate
properties for eight packed writes, last-write ordering and byte addresses.

## 4. Design choice and risks

The selected strategy uses the fixed trained model and two pipelined lanes to
match the pair scan. An eight-lane design could process an entire row together,
but would replicate arithmetic and require a different read schedule. Two lanes
are proposed for the first implementation. Synthesis determines DSP mapping,
pipeline timing and resource cost. Model coefficients are bound to the development
bitstream. Any model change requires regeneration and a new build.

The theoretical reduction of convolution C writes is 16,320 bytes per image
(75%). This excludes input reads, the FC layer, and AXI overhead. The older Turbo
path pools before requantization. Its performance is a stronger comparison than
an unoptimized software loop. The historical summary records Turbo mode but does
not establish the exact DMA option bitmask from that run.

## 5. Proposed validation and evidence

Run commands in an isolated development tree or with explicit development paths.
Each historical script's fixed output locations must be redirected before use.
The following commands include planned CLI additions where stated.

1. Snapshot the active RTL with `vlsit_rtl_change_metrics.py snapshot`. Record
   hashes of the model, selected test images and coefficients. After RTL edits
   run the corresponding `compare` command and report the change percentage.
2. Run the VLSIT RTL rule checker and lint for the changed design, and compile the
   complete ZedBoard filelist. Record existing legacy findings separately from the
   diff. Review PP-01 through PP-05 assertions with antecedent covers before
   treating verification as signed off.
3. Run `python fpga/zedboard/sim/run_regression.py` and the ZedBoard Questa
   testbench in isolated output directories. Check all eight channels, INT32
   extrema, inputs immediately around rounding and saturation transitions, padded
   lanes, byte order, adjacent tile addresses, reset during collection, stalled
   DMA, invalid shape, and consecutive raw/fused/raw jobs. Require zero writes
   beyond the packed buffer and check final-response ordering.
4. Build ARM firmware with `python fpga/zedboard/sw/build_demo_firmware.py`
   and the development bitstream with `vivado -mode batch -source
   fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100` in the isolated tree.
   Retain the post-route setup/hold slack, DRC, LUT, FF, BRAM, DSP, BIT and ELF hashes.
5. Run `python fpga/zedboard/sw/demo/zedboard_demo.py --out <run-dir> mnist
   --offset 0 --count 10000` with the planned raw/fused selector in each board run.
   Keep PL at 100 MHz, identical image order, CPU reference, DMA settings and batch
   size. Preserve logs and per-image CSVs. Compare both modes on the *same*
   development bitstream and report each against the archived build. Use a
   separate diagnostic run to check intermediate activations and transferred bytes.
   Report latency mean, median, P95 and old/new ratio, plus accuracy and logit
   matches. Missing board runs are recorded as NOT_RUN.

## 6. Approval record

The user authorized implementation of the fixed-coefficient strategy, approved CSR v1
and approved SVA v1 for PP-01 through PP-05. The user also approved the simulator
path and timescale corrections and the final nine-bit product-register implementation.
Board benchmark results and release sign-off require separate evidence.

## 7. Execution record

The [evidence directory](../../reports/cnn_int8_postprocess/) contains the historical
reference, the task-start RTL snapshot, the first implementation run and the final build.

| Requirement | Implementation | Evidence |
|---|---|---|
| PP-01 | The generated control CSR implements the approved workbook. The board bridge issues each AXI channel once. The core CSR samples the mode and shape together and rejects invalid fused jobs before launch. | Direct VAL1 mode change, BAD_DIM and AXI readback checks in the subsystem testbench. |
| PP-02 | Two lanes in `m_cnn_postproc.sv` use a 33-bit bias sum and the fixed positive multiplier. After ReLU, limiting the input magnitude to 65,535 preserves every saturated output. Product bits 46 through 38 determine the rounded result. | The independent signed reference checks all channels at both INT32 extrema and across all 128 output transitions. |
| PP-03 | The collector assembles four channel pairs per row. The controller issues one 64-byte write per tile. The collector releases completion after the last packed row writes to scratchpad. | The bus monitor checks 85 contiguous bursts, 680 full-strobe beats, and 5,440 transferred bytes. The scoreboard compares every byte, including all 32 padding bytes. |
| PP-04 | The CSR validates the packed C span with the existing alignment, overflow, overlap and region checks. Recovery clears the pipeline valid bits. DMA retirement still requires the final response. | Tests cover the last legal byte, an eight-byte overrun, overlap, alignment, uint64 overflow, an in-flight collector clear, AXI stalls and final response ordering. |
| PP-05 | The driver probes the mode while idle. Turbo can select packed bytes or raw accumulators. FC and generic GEMM use INT32. The client verifies mode readback and records the artifact hashes, input order and DMA settings. | Both host modes ran the same 10,000 MNIST test images. Separate 100-image diagnostic runs checked all convolution outputs and padding against the CPU reference. |

The complete [RTL change metric](../../reports/cnn_int8_postprocess/final/rtl_change.json)
includes both generated CSR modules. Against 1,924 task-start code lines, 507 added
and 32 deleted lines yield 28.01%. The FPGA PE array and AXI DMA implementation
were reused. The development firmware, host client, testbench and build scripts are
outside the RTL line metric.

### Reproducing the paired board measurement

Run from the repository root in PowerShell with Python, NumPy, XSDB and the MNIST
archive available. Each invocation below selects artifacts in the same development
tree. Use fresh output directories for later repetitions.

```powershell
$env:ZB_DEV_ROOT = (Resolve-Path reports/cnn_int8_postprocess/final).Path
$client = 'fpga/zedboard/sw/demo/zedboard_demo.py'
$archive = 'fpga/zedboard/reports/board_run/demo_20261120_144217_board'
python $client --cnn-output raw --out "$env:ZB_DEV_ROOT/board_raw" mnist --offset 0 --count 10000
python $client --cnn-output fused --out "$env:ZB_DEV_ROOT/board_fused" mnist --offset 0 --count 10000
python $client --nets cnn --diagnostic --cnn-output raw --out "$env:ZB_DEV_ROOT/diag_raw" builtin --count 100
python $client --nets cnn --diagnostic --cnn-output fused --out "$env:ZB_DEV_ROOT/diag_fused" builtin --count 100
python fpga/zedboard/scripts/compare_cnn_postproc.py "$env:ZB_DEV_ROOT/board_raw" "$env:ZB_DEV_ROOT/board_fused" $archive
```
