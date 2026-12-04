# Pool and pack requirements traceability matrix

Property IDs below refer to [pk_props.sv](tb/pk_props.sv) (79 assertions total). Scoreboard checks refer to [pk_tb_top.sv](tb/pk_tb_top.sv). Part 1 verifies standalone compilation, oracle consistency, runner negative controls, R1/R2 targeted fault-injection negative controls, and non-vacuous per-case stub failure only; all real C2 RTL execution and human property reviews remain Part 2 work.

## Requirement traceability (PK-*)

| REQ-ID | SVA properties | Scoreboard checks | Frozen witnesses | Part 2 / remaining scope |
|---|---|---|---|---|
| PK-T-01 | P58, P59 | `CHK_COL_COORD`, `CHK_COL_DATA`, `CHK_COL_COUNT` (non-zero mandatory), `CHK_C_DATA` | All legal `N in {8,16,24,32}`, RELU and NONE, WG off and on. | Bind `obs_col_*` in Part 2 adapter. |
| PK-T-02 | P40, P41 | `CHK_C_DATA`, `CHK_BUF_DATA`, oracle `reference_pool` cross-check | `dir_win00..win11` (RELU/NONE), `dir_all_neg128_none`, `dir_all_equal_none`, `dir_signed_traps`, `env_min_2x8_n8_relu` ramp. | Real RTL simulation in Part 2. |
| PK-T-03 | P24, P40, P41, P65 | `CHK_C_BYTES`, `CHK_C_DATA`, `CHK_DIFF_C`, `CHK_CMD_*` | `Wout=8/128`, `Hout=2`, `M=1024`, `M mod 8=4`, straddles, `Wp*NT=256`, multi-cmd rows, `env_max_actions_65536` (`full`, 65,536 actions), WG on/off x D2 on/off. | Real RTL simulation in Part 2. |
| PK-T-04 | P42, P54, P59, P68 | `CHK_REJECT_STATUS`, `CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_QUIET` | 59 rejected jobs including `rej_chan_n12`, `rej_abi_actions_over_65536` and known-valid VGU coeffs on all VGU rejects, plus `pk_off_raw_fc`. | Real RTL simulation in Part 2. |
| PK-O-01 | P58 | `CHK_C_DATA`, `CHK_COL_DATA`, oracle `pool(requant(acc)) == requant(pool(acc))` | `dir_rounding_ties_{none,relu}`, all legal PK jobs. | Verify collector-to-pool INT8 tap in Part 2. |
| PK-O-02 | P58 | `CHK_C_DATA`, oracle unsigned-mutant negative self-test | `dir_all_neg128_none`, `env_min_2x8_n8_none`, `env_strad_4x12_n24_none`, `dir_win*_none`. | Real RTL simulation in Part 2. |
| PK-B-01 | P57 | `CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_C_DATA` | Every legal PK job including `Wout mod 8 != 0`. | Bind `obs_hold_valid`, `obs_tile_end` in Part 2. |
| PK-B-02 | P58, P60 | `CHK_BUF_ADDR`, `CHK_BUF_DATA`, `CHK_BUF_COUNT` (mandatory), `CHK_PEAK_SLOTS_1_NOT_OBSERVED`, `CHK_PEAK_SLOTS_EXCEEDED`, `CHK_PEAK_SLOTS_2_NOT_OBSERVED` | Non-straddling (`peak_slots_1`) and straddling (`4x12x24`, `6x10x32` `NT=4`, `26x26x8` `NT=1`, `4x36x32`, `8x128x32` slot full). | Bind `obs_buf_*` and poison row-buffer RAM at reset in Part 2. |
| PK-B-03 | P59 | `CHK_BUF_EXTRA`, `CHK_BUF_COUNT`, `CHK_C_BYTES`, `CHK_GUARD` | `M mod 8 = 4` shapes (`6x10x32`, `26x26x8`, `dir_all_equal_none`, `pk_wg0_d2*`). | Verify padded-row suppression in Part 2 RTL. |
| PK-B-04 | P61, P63, P69 | `CHK_EMIT_TILE`, `CHK_EMIT_COUNT`, `CHK_CMD_TILE`, `CHK_EMIT_RD_SEQ/DATA/COUNT`, `CHK_C_WRITE_ONCE` | All legal PK jobs (`NT=1..4`). | Bind `obs_emit_*`, `obs_buf_r*`, `obs_done_pulse` in Part 2. |
| PK-L-01 | P30, P40, P41 | `CHK_C_BYTES`, `CHK_C_WRITE_ONCE`, `CHK_C_DATA`, `CHK_GUARD`, `CHK_GUARD_COUNT` | Every legal PK job with explicit `guards.txt` overlap/init/post checks. | Real RTL simulation in Part 2. |
| PK-L-02 | P40 | `CHK_C_DATA`, CIFAR `pool1`/`pool2` shapes | `env_cifar_p1_32x32_n16`, `env_cifar_p2_16x16_n32`, `wg_cifar_p{1,2}_*`. | Full 100/1,000-image WG/FC consumer qualification in Part 2/3. |
| PK-L-03 | P40, P55 | `CHK_C_DATA`, `CHK_C_BYTES`, `CHK_DIFF_C`, `CHK_GUARD` | `pk_off_vgu_badgeom` -> `pk_on_between` -> `pk_off_vgu_after` -> `pk_off_raw_fc`, plus exact 5,440 B + differential `pk_off_fixed_mnist_{ref,badgeom}`. | Legacy regression parity against pinned B2 traces in Part 2. |
| PK-F-01 | P20..P38, P40, P41, P65, P70, P71 | `CHK_CMD_ADDR/SIZE/BYTES/COUNT`, `CHK_AW_CMD_BOUNDARY`, `CHK_PK_AW_CONTIG`, `CHK_GUARD` | `addr_c_0xff8`, `addr_row_ends_4k`, `env_multicmd_4x40_n32`, `env_w128_h8_n32_full`, randomized backpressure. | Real RTL simulation in Part 2. |
| PK-F-02 | P62, P66, P67, P70 | `CHK_ACTIONS`, `CHK_ACTION_COUNT`, `CHK_ACTION_SEQ`, `CHK_A_READ_BYTES`, `CHK_B_READ_BYTES`, `CHK_LAST_DMA_WR_EXACT`, `CHK_WR_PEND_VS_HP0` | All successful normal jobs, `env_max_actions_65536`, WG on/off, D2 on/off, and the stall-swept `pp_coincident_edge`. | Bind `obs_action_*`, `obs_write_c_active` and `obs_wr_pend`. Score exact accepted A/B R bytes independently of C. |
| PK-F-03 | P33, P34, P37, P43, P56, P71 | `CHK_FINAL_B_CAUSAL`, `CHK_DELAYED_B_NOT_OBSERVED`, `CHK_BRESP_ERR_NOT_INJECTED`, `CHK_BRESP_ERR_STATUS/IRQ` | `final_b_delayed`, `bresp_slverr` (burst `seq_id`-targeted) + `after_bresp_err`. | Real RTL simulation in Part 2. |
| PK-I-01 | P0..P19, P55 | `csr_checks()` (reset, skewed AW/W, AW/W/AR stalls, reserved, RO, partial WSTRB, unmapped SLVERR, idle probe/restore), `CHK_BUSY_COEFF_RESP/PROTECT` | Directed CSR sequence + `restage_{collect,emit}` and the redirected pair. | Old-bitstream probe fallback and firmware refusal (`ST_NO_PK`) in firmware qualification. |
| PK-I-02 | P55, P73–P75 | `CHK_STAGE_READBACK_*`, `CHK_RESTAGE_PHASE_*`, `CHK_BUSY_REJECT_STICKY`, `CHK_BUSY_START_REJECT`, `CHK_RESTAGE_*_HELD`, `CHK_RESTAGE_NOT_TRIGGERED` | `restage_{collect,emit}` and the redirected pair + `*_consume` pairs proving handshake-time phase targeting, non-sticky reject, and next START consuming retained staging. | Real RTL simulation in Part 2. |
| PK-V-01 | P42, P54, P59, P68 | `CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_WG_REASON`, `CHK_REJECT_QUIET` | All 5 reasons, pairwise priority conflicts, `e130f5a` bad-K precedence, `rej_abi_actions_over_65536`, and all three lead-confirmed `d79c4fe` literal validation cases (`rej_abi_m_over_1024`, `rej_abi_n0_pk_ok`, `rej_both_wg_and_pk_bad`). | Real RTL simulation in Part 2 (literal readings confirmed in `d79c4fe`). |
| PK-V-02 | P40, P42, P54, P68 | `CHK_ERROR_CODE`, `CHK_PK_REASON`, `CHK_REJECT_QUIET` (incl. `scratch_we_cnt==0`) | `addr_c_aper_last`, `addr_c_before_b_pooled_fit`, `addr_c_after_b_adj`, `rej_{align,wrap,overlap,aper}_*`, `e130f5a` per-operand align-then-wrap. | Real RTL simulation in Part 2. |
| PK-R-01 | P20, P21, P64 | `CHK_ABORT_NOT_TRIGGERED`, `CHK_ABORT_WRONG_PHASE`, `CHK_ABORT_BUS_COND_NOT_OBSERVED`, `CHK_ISO_NOT_TRIGGERED`, `CHK_ABORT_IDLE/DRAIN/NO_DONE`, `CHK_ISO_ACK/DRAIN/NO_DONE` | `abort_mid_collect`, `abort_mid_emit`, `abort_emit_{aw_stall,w_stall,b_wait}`, `abort_iso_mid` (observed mid-RMW). | Real RTL simulation in Part 2. |
| PK-R-02 | P60, P63, P64, P76–P78 | `CHK_C_DATA`, `CHK_*_PK_STS_CLEAR`, `CHK_*_CAPTURED_GEOMETRY`, `CHK_POOL_DIRTY_EVIDENCE` | `abort_mid_collect`, `idle_recover_dirty_hold`, consecutive legal PK STARTs, `b2b_pat_a` / `b2b_pat_b_comp`, `after_abort_{collect,emit,aw_stall,w_stall,b_wait,iso}`, `after_bresp_err`. | Dirty-state smoke and M05a–g in [C3_P76_FIX.md](../reports/C3_P76_FIX.md). Idle soft reset without controller acknowledgement is open. |
| PK-S-01..03 | P55 | CSR staging order, readback, `guards.txt` 4 KiB post-C guard | Every legal job in TB mirrors driver staging and guard checks. | Host + bare-metal firmware driver integration (NOT_RUN in Part 1). |
| PK-P-01 | P40 | `CHK_C_BYTES` (exact `M*N/4` byte reduction) | CIFAR pool1/pool2 shapes in synthetic campaign. | Matched board pair per C-D10 and Vivado C-D11 ceilings (NOT_RUN in Part 1). |

## AXI4 / AXI4-Lite protocol clause map (ARM IHI 0022H, ID040120)

| Property IDs | Interface & count | ARM IHI 0022H clause / profile basis |
|---|---|---|
| 0–1, 8–10 | AXI4-Lite (5) | B1.1 / A3.2.2: VALID and payload stability across stalled B, R, AW, W, AR handshakes (**all 5 required**). |
| 2–3, 15–17 | AXI4-Lite (5) | B1.1 / A3.3.1: Write/read response causality and request-credit accounting. |
| 4–5 | AXI4-Lite (2) | B1.1 / A3.4.5: Response encoding restricted to OKAY or SLVERR (ZED1 decode profile). |
| 6–7, 11–14, 18–19 | AXI4-Lite (8) | A2 / A3.2 / B1.1: 4-state known-signal hygiene on active channels and controls. |
| 20–22, 71 | HP0 Write (4) | A3.2.2: AW, W, B VALID and payload stability under backpressure (`P22` active; antecedent exemption **lead-approved for the legal response class**, backed by always-on mandatory `P71 P_B_READY_ON_VALID`). |
| 23–27 | HP0 Write (5) | A3.4.1 & A7.2: 64-bit INCR (`AWSIZE=3`, `AWBURST=1`), `AWLEN<=15`, 4 KiB boundary split, 8-byte alignment, non-exclusive (`PK-F-01`). |
| 28–29, 36, 38 | HP0 Write (4) | A2 / A3.2: Known-signal hygiene on active AW, W, B fields and write controls. |
| 30 | HP0 Write (1) | A3.4.3 & `PK-F-01` / C-D2: Full byte strobes (`WSTRB == 8'hFF`) on every PK write beat. |
| 31–32 | HP0 Write (2) | A3.4.3: Exact `WLAST` placement at beat `awlen` and no W beat overrun. |
| 33–35, 37 | HP0 Write (4) | A3.3.1, A3.4.5, A5.3: B causality on accepted AW and WLAST, `BID == AWID` match, no `EXOKAY`. |
| 39 | HP0 Write (1) | A3.1.2: Reset-release quietness (`!awvalid && !wvalid` at `$rose(rstn)`). |
| 40–43 | HP0 Write (4) | `PK-F-01`, `PK-V-02`, `PK-F-03`: C-span containment, contiguous ascending PK bursts, zero writes on rejection, DONE only after final B. |
| 44–54, 72 | HP0 Read (12) | A3.2.2, A3.4.1, A3.4.5, A7.2: AR/R stability (`P45` active; antecedent exemption **lead-approved for the legal response class**, backed by always-on mandatory `P72 P_R_READY_ON_VALID`), 64-bit INCR, `ARLEN<=15`, 4 KiB split, alignment, non-exclusive, known fields, A/B containment & quiet rejection. |
| 55–70 | CSR / PK Datapath (16) | `PK-I-01/02`, `PK-B-01..04`, `PK-F-01/02`, `PK-V-02`, `PK-R-01`: CSR readback, IRQ causality, hold-empty, row-buffer integrity & slot non-overwrite, emit NT, silent WRITE_C quietness, empty slots at DONE, abort quietness, `<=512 B` command size, continuous multi-command no-tile-overlap (`P66`), semantic `(idx, tile, kind)` action ordering (`P67`), reject scratch quietness (`P68`), emission-read hygiene (`P69`), HP0 write confined to `WRITE_C` (`P70`). |
| 73–76 | Effective validation and pool clear (4) | Validation guard and separate main/extension write antecedents (PK-I-02). Physical pool state clear on START and recovery (PK-R-02). |
