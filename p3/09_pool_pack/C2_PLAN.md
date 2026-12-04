# Phase C2 affected-file plan: inline max-pool and compact NHWC output (PK)

Frozen inputs: [SPEC.md](SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [Gate C record](GATE_C_DECISIONS.md) (C-D1..C-D11 approved 2026-12-02, C-D12 deferred). Base: RTL head 94e31ee plus the C1 package. No unpooled compact mode is implemented.

## 1. Files

### New

| File | Content and boundary |
|---|---|
| `fpga/zedboard/rtl/npu_pool_pack.sv` | Pool/pack unit. Input: collector tile-row words (valid, row index, 64 bits), captured geometry, `n_tile`, C base. Owns lane coordinates, horizontal hold, hmax8, vmax8, the two-slot row buffer (`npu_scratchpad` with 512 words: one RAMB36), the WRITE_C stage handshake for PK jobs, the command sequencer and the DMA write-data read port. |

### RTL changes

| File | Change |
|---|---|
| `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` | Add sheet `PK_C1_PROPOSAL` (WG sheet content + `zed_ctrl[8] pk_en`, `pk_geom` 0x700, `pk_cap` 0x704, `pk_sts` 0x708). The two existing worksheet parts stay byte-identical. |
| `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` | Verbatim generator output of that sheet. No hand edits. |
| `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | Decode 0x700/0x704/0x708 into `ctrl_sel`; tie `pk_cap` (1, 128, 32); thread options and status. `ctrl_busy_lock` stays on the coefficient tables only. |
| `fpga/zedboard/rtl/npu_platform_wrapper.sv` | Thread PK options (default 0) and `pk_sts` reason. |
| `fpga/zedboard/rtl/npu_csr.sv` | Capture `pk_en` + geometry at accepted START; PK checks in the two registered pre-validation stages already used by WG; pooled C last offset registered before VAL1; `pk_sts` reason; clear on START and recovery. |
| `fpga/zedboard/rtl/npu_top.sv` | Instantiate the unit; route WRITE_C (`kind == 4`) of PK jobs to it; select DMA command and write data; keep collector words out of `c_ram` for PK jobs. |
| `fpga/zedboard/scripts/build_zedboard_soc.tcl`, `scripts/ooc_compare.tcl`, `sim/run_regression.py` | Add the new file to explicit filelists. Other flows glob `rtl/*.sv`. |

Unchanged: `npu_controller`, `npu_collector`, `m_cnn_postproc`, `npu_axi_dma`, `npu_compute`, `npu_window_gen`, `npu_window_linebuf`, `npu_assertions`.

### Firmware and tooling

| File | Change |
|---|---|
| `fpga/zedboard/sw/zedboard_npu_driver.{h,c}` | PK bits, probe, `zb_npu_set_pk_geom` / `read_pk_geom` / `read_pk_status`, `zb_npu_set_ext` pass-through, host emulation and `ZB_HOST_NO_PK=1`. |
| `p3/05_cifar10_vgu/raw_baseline/baseline.c` | `PK_ON` = control-word bit 4 and an optional host argument; separate `use_pk`, `copy_pooled` functions; `ST_NO_PK = 18`, `ST_PK_GEOM = 19`. |
| `p3/05_cifar10_vgu/raw_baseline/run.py` | Optional `--pk off/on` (default off): expected `job_ext`, diagnostic record layout. |

### Reports

`p3/09_pool_pack/reports/C2_RESULTS.md`. Self-check benches stay outside the repository so C3 starts from the spec only.

## 2. Datapath and control summary

* A collector row word is consumed when `pk_en` is captured and the row is below `rows`. Even `ow` fills the hold; odd `ow` registers hmax8. Even `oh` writes the slot, odd `oh` reads, forms vmax8, writes back. Coordinates are an increment-and-wrap counter with a per-`mt` origin that is reloaded on each N tile.
* A word is produced every fourth clock and a pair every eighth, so a three-clock RMW never overlaps the next. WRITE_C of a PK job is not accepted until the pipe is empty.
* The tile that completes a row at `nt = NT-1` sets a pending flag (slot). WRITE_C with the flag issues `ceil(Wp*N/512)` commands at a running address; WRITE_C without it completes on the next clock with no DMA command.
* Abort: no command is offered while abort is asserted; a command already accepted is drained by `npu_axi_dma` and its completion returned to the controller.
* Validation: a PK or WG job takes `VAL_WG1 -> VAL_WG2 -> VAL1 -> VAL2`. Stage 1 registers hout*wout and the parity/limit flags, stage 2 resolves the reason and the pooled span. WG and PK results are gated by their own enable.

## 3. Bypass with `pk_en = 0`

1. `pk_en` resets to 0; staged `pk_geom` is ignored, `pk_sts` stays 0.
2. START takes the same states as today (2 validation clocks raw/VGU, 4 with WG); the C span mux selects the existing raw/VGU/MNIST terms.
3. `pk_wr_sel = captured pk_en && kind == 4` is 0, so controller, DMA command, `c_ram` write and read paths are the existing ones; the unit has no valid input and its RAM is never enabled.
4. All formerly unmapped offsets except 0x700/0x704/0x708 still return SLVERR.
5. Firmware default is PK off; record format, header, options and job words are unchanged.

## 4. Interpretations and OPEN notes

| # | Note |
|---|---|
| O1 | `npu_axi_dma` expects write data one clock after its read strobe. The row buffer therefore uses the RAMB36 without its optional output register (ARCHITECTURE section 2 suggested it), and vmax8 is registered instead. Internal only; timing is checked in the routed build. |
| O2 | `golden.reject_reasons()` adds M > 1024 to the M-mismatch reason; PK-V-01 lists only hout*wout = M. RTL follows SPEC: M > 1024 is rejected by the ordinary dimension rule with `pk_sts` clear when hout*wout = M. |
| O2/O3 status | Confirmed by the lead in d79c4fe; no RTL change was needed. |
| O3 | PK-V-01 (5) is N mod 8 = 0 and N <= 32; N = 0 is an ordinary dimension error with `pk_sts` clear. |
| O4 | Core monitor `mon_addr/mon_bytes` of WRITE_C keep the logical VGU tile values for PK jobs; physical commands are visible on the AXI/DMA interface. No external interface effect. |
| O5 | PK-S-02 timers: the pool2 copy is charged to conv4 `pool`; the pool1 staging copy is charged to conv3 `prep`. |
| O6 | With C on, a diagnostic record omits the packed span and unpooled `convN.out` of the pooled layers (they never reach DDR) and keeps `poolN.out`. |
