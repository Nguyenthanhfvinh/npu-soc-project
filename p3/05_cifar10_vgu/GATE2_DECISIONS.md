# VGU v1 Gate 2 — Inline datapath, coefficient storage and software ABI decision record

Gate 2 reviews and freezes the hardware/software architecture for VGU v1 defined in
[`fpga/zedboard/rtl_change_review.md`](../../fpga/zedboard/rtl_change_review.md) and the
CSR workbook [`fpga/zedboard/spec/zedboard_postproc_csr.xlsx`](../../fpga/zedboard/spec/zedboard_postproc_csr.xlsx):
cycle-level collector-to-VGU interface, two-lane 4-stage pipelined datapath, 32-channel
MMIO coefficient tables, physical output layout (Gate 1 decision D-06), config snapshot and
error handling, legacy `PP-01..PP-05` compatibility, affected filelists, resource/performance
targets, and verification plan for issues #6..#10.

## Status

| Item | Value |
|---|---|
| Gate | 2 — architecture, CSR workbook, affected files, performance criteria and planned checks |
| Requested | 2026-11-28 |
| Decision | **PENDING — awaiting human Gate 2 review** |
| Approved by / date | TBD |
| Scope of review | `fpga/zedboard/rtl_change_review.md` (plan v1) and `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` (sheet `ZED_CTRL`) |

## Key architecture proposals for Gate 2

| ID | Topic | Proposed design | Alternative(s) considered | Rationale |
|---|---|---|---|---|
| **A-01 (D-06)** | Physical VGU output layout | Tile-packed 64 B per 8x8 tile (`packed_C8[t*64 + 8*i + j] = Y[8*mt+i][8*nt+j]`), C span = $T \times 64$ B (`VGU-L-07`). Unpacked to NHWC on ARM in L1 cache during `T_post`. | Strided NHWC row-major DMA writes from NPU or DDR-to-DDR gather/scatter via Tensor Move Engine (`TME1`). | Preserves single 8-beat burst per tile on `S_AXI_HP0` (`npu_controller` + `npu_axi_dma`), avoids fragmenting `N=16/32` tiles into 8-byte single-beat writes, and adds zero extra DDR round-trips. |
| **A-02** | Inline VGU datapath | Two parallel lanes in `m_cnn_postproc.sv` matching the collector's 32-pair scan, 4-stage pipeline at 100 MHz: (1) 33-bit signed `acc + bias[c]` & sign/magnitude split + M/N pad detect, (2) unsigned $32 \times 31 \to 63$-bit product (4 `DSP48E1` total), (3) variable right shift by $S[c]-1$ ($S \in [31, 62]$) & rounding-bit extraction, (4) round-half-away-from-zero increment + `RELU` $[0, 127]$ / `NONE` $[-128, 127]$ saturation + pad zeroing (`8'h00`). | 8-lane row-parallel VGU; or time-sharing 1 lane over 64 cycles. | 2 lanes match `npu_collector`'s existing 64-bit pair scan with only +4 drain cycles per tile (36 vs. 32 cycles) and use exactly 4 `DSP48E1` slices (within the 4-DSP incremental ceiling). |
| **A-03** | Coefficient storage & delivery (`VGU-L-09`) | 32-channel MMIO register tables in `m_zed_ctrl_csr` (`vgu_bias[0..31]` @ `0x43C0_2400`, `vgu_m0[0..31]` @ `0x43C0_2480`, `vgu_shift[0..31]` @ `0x43C0_2500`), indexed during `COLLECT` by `{n_tile_q[1:0], pair[1:0], lane}`. Coefficient writes are locked/ignored by the active job while `BUSY` (or snapshotted at `START`). | B-stream DMA header prefix; or dedicated AXI-Master table fetch. | Zero change to `npu_axi_dma` and `READ_B` addressing (`VGU-L-06`); generated directly by `CSR_Generation.py` v3.4 using `PARAMETERIZED` repeat groups (`count=32, stride=4`). |
| **A-04** | Mode selection, validation & legacy compatibility (`VGU-Q-13`, `PP-01`) | `EXT_CTRL` (`0x43C0_2000`) adds `vgu_en` (`bit 5`) and `vgu_relu` (`bit 6`), keeping `cnn_int8` (`bit 4`) for legacy MNIST `676x8x9`. At `IDLE -> VAL1`, `npu_csr` snapshots mode and dimensions, and for `vgu_en=1` rejects before DMA (`ERROR_CODE = 1`, `STATUS = 4`) if `cnn_int8=1`, `N > 32`, or any active channel $c \in [0, N)$ has $M0[c] \notin [2^{30}, 2^{31}-1]$ or $S[c] \notin [31, 62]$. | Replace `cnn_int8` with `vgu_en` and rewrite MNIST firmware. | Keeps all existing MNIST tests (`zedboard_mnist_app.c`, `zedboard_demo_app.c`, `zedboard_selftest_app.c`, `cnn_postproc_properties.sv`) working without modification. |
| **A-05** | Performance & resource targets (`BASELINE.md`) and simulation/host-first evaluation policy | All design and verification in #6–#9 is evaluated via RTL simulation (QuestaSim 10.7c `vsim -c`, Verilator), host reference/firmware models (`build.py host`, `run.py`), Vitis/XSCT offline compilation (`build.py board`), and Vivado 2025.1 batch synthesis/implementation reports in fresh directories; ZedBoard hardware bring-up occurs only in the final step (#10). Same-design G/V comparison on 1,000 board-set images: mean CPU cost reduction $\ge 0.50 P$, mean `T_e2e` reduction $\ge 0.25 P$, $\text{P95}_V \le \text{P95}_G$ (where $P$ is raw conv post sum; host estimate $P = 197.002\text{ }\mu\text{s}$). Incremental post-route ceilings vs. raw v2 (`12,744` LUT, `10,650` FF, `3` BRAM, `3` DSP): $\le +1,000$ LUTs, $\le +1,500$ FFs, $\le +1$ RAMB36, $\le +4$ DSP48E1, setup/hold slack $\ge 0$ at 100 MHz. | Fixed absolute board microsecond target before board run; or requiring board runs prior to #10. | Relative targets in terms of $P$ and cycle/synthesis reports allow complete qualification in simulation and host models (#6–#9) before physical board measurement in #10. |

## Request

The decision requested is one of:

1. **APPROVE** Gate 2 (`fpga/zedboard/rtl_change_review.md` plan v1 and `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` as written, including A-01..A-05).
2. **REVISE** with listed changes.
3. **STOP** / reject.

## Decision log

| Date | Decision | By | Notes |
|---|---|---|---|
| 2026-11-28 | Gate 2 requested | Architecture review (#5) | Submitted `fpga/zedboard/rtl_change_review.md` v1 and `fpga/zedboard/spec/zedboard_postproc_csr.xlsx`. |
| 2026-11-28 | Approve Gate 2 as written (option 1: A-01..A-05 accepted) | Vinh Thanh Nguyen, project lead (delegated decision) | Frozen for issues #6–#10. D-06 fixed as tile-packed 64 B/tile (`VGU-L-07`). All verification in #6–#9 runs in RTL simulation, host models, offline Vitis/XSCT builds, and batch Vivado reports; hardware bring-up deferred to #10. |
