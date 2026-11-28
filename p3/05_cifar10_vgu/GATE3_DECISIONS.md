# VGU v1 Gate 3 — Independent VGU properties, antecedent coverage, and tensor scoreboards

Gate 3 reviews the independent Design Verification (DV) property package, antecedent coverage monitors, and tensor scoreboards for VGU v1 (issue #6; tracker: issue #1; specification: [SPEC.md](SPEC.md) v1.0; architecture: [rtl_change_review.md](../../fpga/zedboard/rtl_change_review.md) and [GATE2_DECISIONS.md](GATE2_DECISIONS.md) A-01..A-05; directed vectors: [artifacts/directed.json](artifacts/directed.json)).

## Status

| Item | Value |
|---|---|
| Gate | 3 — independent VGU properties, antecedent coverage, and tensor scoreboards |
| Requested | 2026-11-29 |
| Decision | **CONDITIONALLY APPROVED — Gate 3a** (DV infrastructure); Gate 3b pending in #9 |
| Approved by / date | Vinh Thanh Nguyen (project lead), 2026-11-29 |
| Condition | VGU checks so far drive the collector with data computed by `vgu_reference` (`vgu_drive_collector_tile`), i.e. self-consistency of the harness, not DUT verification. Gate 3b requires binding `u_vgu_col_props` / `u_vgu_bus_props` to the real `npu_collector` / `m_cnn_postproc` from #7, excluding reference-driven collector stimulus from the pass criteria, and rerunning the full suite. |
| Scope of review | [`fpga/zedboard/sim/cnn_postproc_properties.sv`](../../fpga/zedboard/sim/cnn_postproc_properties.sv), [`fpga/zedboard/sim/zedboard_subsys_tb.sv`](../../fpga/zedboard/sim/zedboard_subsys_tb.sv), and this requirement-to-property matrix & RTL integration handoff |

## 1. Independence of DV expectations

- `package vgu_reference` in [`fpga/zedboard/sim/cnn_postproc_properties.sv`](../../fpga/zedboard/sim/cnn_postproc_properties.sv) derives all expected outputs strictly from the frozen numerical contract ([`SPEC.md`](SPEC.md) v1.0 sections 3–6) and the approved Gate 2 architecture contract ([`GATE2_DECISIONS.md`](GATE2_DECISIONS.md) `A-01..A-05`), sharing no arithmetic or control code with `m_cnn_postproc.sv`, `npu_collector.sv`, `npu_csr.sv`, or firmware:
  - `requant_elem(acc, bias_c, m0_c, shift_c, relu)` computes the exact 64-bit signed sum `wide_sum = longint'(acc) + longint'(bias_c)` and product `prod = wide_sum * m0_c`, extracts unsigned magnitude `abs_prod`, divides by $2^S$ (`quot = abs_prod >> S`, `rem = abs_prod & ((1 << S) - 1)`), adds `1` when `rem >= 2^(S-1)` (round half away from zero, `VGU-Q-09`), restores sign, and clamps once to `[0, 127]` (`RELU`) or `[-128, 127]` (`NONE`, `VGU-Q-10`).
  - `pack_tile_row(...)` packs 8 adjacent INT8 channels per 64-bit little-endian tile row (`VGU-L-07`, `A-01`) and forces `8'h00` on every padded M-tail row ($8 \cdot mt + r \ge M$) and padded N-tail column ($8 \cdot nt + j \ge N$) without indexing parameter slots outside $[0, N)$ (`VGU-T-03`).
  - `pack_raw_pair(...)` packs 2 adjacent INT32 accumulators per 64-bit little-endian word for raw GEMM jobs (`VGU-L-06`, `VGU-W-04`).
  - `param_ok(...)` and `job_cfg_ok(...)` enforce `VGU-Q-07` and `VGU-Q-13` ($M0[c] \in [2^{30}, 2^{31}-1]$, $S[c] \in [31, 62]$ for active channels $c \in [0, N)$, $N \le 32$, and mutual exclusion between `cnn_int8` and `vgu_en`).
- Legacy MNIST fixed-coefficient properties (`package cnn_reference` and `module cnn_bus_properties` for `PP-01..PP-05`) are preserved unchanged.

## 2. Requirement-to-property and scoreboard matrix

| Requirement / Obligation | Property / Check (`cnn_postproc_properties.sv`) | Natural-Language Summary (`// NL:`) | Antecedent Cover & Hit Enforcement | Scoreboard / Test Case (`zedboard_subsys_tb.sv`) |
|---|---|---|---|---|
| **VGU-Q-05..10, VGU-L-07, A-02** | `vgu_collector_properties :: a_vgu_math` | Every VGU packed C-SRAM write addresses row `0..7` and matches the independent 64-bit signed reference (`requant_elem` + `pack_tile_row`). | `cover(vgu_mode && we && relu_mode)`, `cover(vgu_mode && we && !relu_mode)`; `check_hits()` requires `vgu_row_writes > 0`, `vgu_relu_writes > 0`, `vgu_none_writes > 0`. | All 17 scalar cases from `artifacts/directed.json` in both `NONE` and `RELU` modes across all 32 channels; `10x17` `VGU_RELU` job; 20 constrained-random multi-tile jobs. |
| **VGU-L-09, A-03** | `vgu_collector_properties` N-tile covers & `pack_tile_row` indexing | VGU channel selection indexes all four N-tiles (`n_tile == 0..3`, channels `0..7`, `8..15`, `16..23`, `24..31`) using per-channel `(bias[c], M0[c], S[c])`. | `cover(vgu_mode && we && n_tile == 2'd0..2'd3)`; `check_hits()` requires `vgu_ntile_hits[0..3] > 0`. | 32-channel scalar sweep (`nt = 0..3`), `10x17` 3-N-tile directed sequence (`nt = 0..2`), and 20 constrained-random jobs with $N \in [1, 32]$. |
| **VGU-T-02, VGU-T-03** | `vgu_collector_properties :: a_vgu_row_pad`, `a_vgu_col_pad` | Padded M-tail rows (`row >= rows_valid`) write exact `64'd0` (never `ReLU(requant(bias))`); padded N-tail columns (`cols_valid < 8`) write exact `8'h00` in every byte lane `j >= cols_valid` and never read slots $[N, 31]$. | `cover(vgu_mode && we && row >= rows_valid)`, `cover(vgu_mode && we && cols_valid < 8)`; `check_hits()` requires `vgu_row_tail_writes > 0` and `vgu_col_tail_writes > 0`. | `10x17` directed sequence (`rows_valid = 2` on `mt=1`, `cols_valid = 1` on `nt=2`, slots `17..31` poisoned with illegal `M0=0, S=0, bias=2^30-1`) + random M/N tail jobs. |
| **VGU-L-06, VGU-W-04** | `vgu_collector_properties :: a_raw_math`, `a_raw_done_count` | Raw mode (`!vgu_mode`) bypasses VGU and writes all 32 INT32 accumulator pairs (`addr 0..31`) unchanged, asserting `done` at `words == 32` and `cur_writes == 32`. | `cover(!vgu_mode && we)`, `cover(!vgu_mode && done)`; `check_hits()` requires `raw_tile_starts > 0`, `raw_word_writes > 0`, `raw_done_hits > 0`. | `10x17` `RAW` job 0 and job 2 (`1,536 B` each, bit-exact to `artifacts/directed.json`) + random `RAW` jobs. |
| **SVA-08, VGU-L-07** | `vgu_collector_properties :: a_vgu_done_count` | Collector completion in VGU mode occurs only after 32 scanned pairs (`words == 32`) and 8 packed 64-bit row writes (`cur_writes == 8`). | `cover(vgu_mode && done)`; `check_hits()` requires `vgu_done_hits > 0`. | All VGU directed and random multi-tile jobs. |
| **VGU-P-05, PP-04 (Abort / Reset)** | `vgu_collector_properties :: a_vgu_sync_clear` | Synchronous clear (`sync_clear`) immediately quenches active/draining VGU state (`!we && !done && ready && words == 0`) and prevents stale partial pairs from leaking into subsequent tiles. | `cover(sync_clear)`; `check_hits()` requires `vgu_clear_hits > 0` and `vgu_post_clear_writes > 0`. | Mid-collect `sync_clear` injection at `words == 3` followed by full clean VGU tile verification. |
| **VGU-Q-13, A-04** | `vgu_bus_properties :: a_vgu_reject_no_dma` & `vgu_reference :: job_cfg_ok` | Out-of-contract configurations ($M0 \notin [2^{30}, 2^{31}-1]$, $S \notin [31, 62]$ on active channels $c < N$, $N > 32$, or `cnn_int8 && vgu_en`) are rejected before DMA (`!awvalid && !wvalid`), while unprogrammed slots $c \in [N, 31]$ are masked. | `cover(rejected)`; `check_hits()` requires `reject_hits > 0`. | Directed checks for `cnn_int8 && vgu_en`, `N=33`, `M0=0`, `M0=2^31`, `S=30`, `S=63`, inactive slot masking (`N=4` with bad slot 5), and rejected bus assertion check. |
| **VGU-L-07, VGU-P-03, A-01, SVA-04** | `vgu_bus_properties :: a_vgu_aw_geometry`, `a_vgu_w_beats`, `a_raw_aw_geometry` | Each VGU output tile issues one 8-beat (`64 B`, `awlen=7, awsize=3, awburst=1`) burst at `c_base + 64*tile` within `[c_base, c_base + T*64)` with `wstrb == 8'hff` and `wlast` on beat 7; raw mode issues two 16-beat (`128 B`, `awlen=15`) bursts per tile. | `cover(job_active && vgu_mode && aw_hs)`, `cover(job_active && vgu_mode && w_hs && wlast)`, `cover(job_active && !vgu_mode && aw_hs)`; `check_hits()` requires `vgu_aw_hits > 0`, `vgu_w_hits > 0`, `raw_aw_hits > 0`, `raw_w_hits > 0`. | `10x17` `RAW -> VGU_RELU -> RAW` jobs and 20 random jobs, plus 64-byte pre/post `0xa5` sentinel guard-band verification around `[c_base, c_base + C_span)`. |
| **SVA-04 (Backpressure Stalls)** | `vgu_bus_properties :: a_vgu_aw_hold`, `a_vgu_w_hold` | AXI write address (`AW`) and write data (`W`) channels hold `VALID` and payload stable across slave backpressure (`!awready`, `!wready`). | `cover(job_active && awvalid && !awready)`, `cover(job_active && wvalid && !wready)`; `check_hits()` requires `stall_aw_hits > 0`, `stall_w_hits > 0`. | Stalled `10x17` `VGU_RELU` job and stalled random jobs. |
| **SVA-06, VGU-P-03 (Completion after Final Write)** | `vgu_bus_properties :: a_vgu_done_after_b` | Job completion `irq` asserts only after all expected `AW` bursts, `W` beats, and `B` write responses have retired (`aw_count == exp_bursts && w_count == exp_beats && b_count == exp_bursts`). | `cover(job_active && vgu_mode && irq)`, `cover(job_active && !vgu_mode && irq)`; `check_hits()` requires `vgu_b_hits > 0`, `vgu_irq_hits > 0`, `raw_b_hits > 0`, `raw_irq_hits > 0`. | All VGU and RAW scoreboard jobs. |
| **VGU-P-05 (Mode Transitions)** | `vgu_bus_properties` transition covers (`raw_to_vgu_hits`, `vgu_to_raw_hits`) | Consecutive `RAW -> VGU -> RAW` jobs transition cleanly without state or coefficient leakage. | `cover(vgu_mode && irq && last_completed_mode == 1)`, `cover(!vgu_mode && irq && last_completed_mode == 2)`; `check_hits()` requires `raw_to_vgu_hits > 0` and `vgu_to_raw_hits > 0`. | `10x17` `RAW -> VGU_RELU -> RAW` directed sequence and mixed-mode random job stream. |
| **Legacy PP-01..PP-05 & P2-05 SVA-01..13** | `cnn_bus_properties`, `a_pp_math`, `npu_assertions` (`SVA_01..SVA_13`) | Fixed MNIST `676x8x9` post-processor and core NPU protocol/isolation/ping-pong obligations remain 100% enforced. | `pp_bus.check_hits()` and 170 total SVA properties in QuestaSim (`SVA_FAILS = 0`). | Existing `zedboard_subsys_tb` regression suite. |

## 3. Simulation verification evidence (QuestaSim 10.7c)

Executed in a fresh build directory via `C:\questasim64_10.7c\win64\vsim.exe -c -do questa.do`:

- **Elaborated SVA properties**: `SVA_TOTAL = 170`, `SVA_FAILS = 0`
- **4-state X/Z monitor (`zedboard_xcheck`)**: `XCHECK PASS: 0 X/Z events over 295509 checked cycles`
- **VGU directed & random suite summary**:
  - `[VGU-P-05 scalars              ] PASS 17 directed scalar cases x 2 modes (NONE/RELU) across all 32 channel slots`
  - `[VGU-Q-13 parameter validation ] PASS illegal M0/S/N and cnn_int8+vgu_en rejected before DMA; inactive slots [N..31] masked`
  - `[VGU-P-05 10x17 sequence       ] PASS RAW(1536B) -> VGU_RELU(384B) -> RAW(1536B) bit-exact to artifacts/directed.json`
  - `[VGU random tensor scoreboard  ] PASS 20 constrained-random VGU/RAW multi-tile jobs (M in 1..24, N in 1..32, RELU/NONE, stalls, guard bands)`
  - `[VGU SVA & antecedent coverage ] PASS col(starts=96/44 writes=760/1408 relu/none=480/280 ntiles=312/232/168/48 tails=239/192 clear=1/8) bus(vgu_aw=87 vgu_w=696 vgu_b=87 vgu_irq=16 raw_aw=88 raw_w=1408 raw_b=88 raw_irq=7 rej=1 stalls=19/37 trans=6/6)`
  - All `u_vgu_col_props.check_hits()`, `u_vgu_bus_props.check_hits()`, and `pp_bus.check_hits()` antecedent coverage checks passed with non-zero hits on every required antecedent.

## 4. Handoff criteria for RTL integration (#7) and integrated qualification (#9)

When RTL (#7) and firmware (#8) are integrated in issue #9:
1. **Direct RTL binding**: Connect `u_vgu_col_props` to the live `npu_collector` instance (`vgu_en_i`, `vgu_relu_i`, `rows_i`, `cols_i`, `n_tile_i`, `we_o`, `addr_o`, `data_o`, `words_o`) and `u_vgu_bus_props` to `dut`'s `S_AXI_HP0` write channels (`m_awvalid`, `m_awready`, `m_awaddr`, `m_awlen`, `m_wvalid`, `m_wready`, `m_wstrb`, `m_wlast`, `m_bvalid`, `m_bready`, `irq`) during live AXI4-Lite MMIO VGU jobs (`0x43C0_2000` `EXT_CTRL[6:5]` and `0x43C0_2400..257C` coefficient tables).
2. **Pass criteria for #9 (Gate 3b)**:
   - `SVA_FAILS = 0` across all 170+ SVA properties in QuestaSim (`vsim -c -do questa.do`).
   - Non-zero antecedent coverage verified by `pp_bus.check_hits()`, `u_vgu_col_props.check_hits()`, and `u_vgu_bus_props.check_hits()`.
   - Zero out-of-range DDR writes outside `[c_base, c_base + T*64)` (`VGU-P-03`).
   - Bit-exact match (`tolerance = 0`) on `artifacts/directed.json` (17 scalar cases in `NONE`/`RELU` and `10x17` `RAW -> VGU_RELU -> RAW` sequence), 100-image MNIST legacy parity (`99/100` MLP, `97/100` CNN), 100-image CIFAR-10 diagnostic parity across all 15 `VGU-L-08` tensor boundaries, and 1,000-image CIFAR-10 board-set parity (`771/1000`).

## Request

The decision requested is one of:

1. **APPROVE** Gate 3 (`fpga/zedboard/sim/cnn_postproc_properties.sv`, `fpga/zedboard/sim/zedboard_subsys_tb.sv`, and this requirement-to-property matrix and evidence handoff in `p3/05_cifar10_vgu/GATE3_DECISIONS.md` as written).
2. **REVISE** with listed changes.
3. **STOP** / reject.

## Decision log

| Date | Decision | By | Notes |
|---|---|---|---|
| 2026-11-29 | Gate 3 requested | Design verification (#6) | Submitted independent VGU properties, antecedent monitors, tensor scoreboards, and QuestaSim verification evidence (`SVA_TOTAL=170, SVA_FAILS=0`). |
| 2026-11-29 | Conditional approval (Gate 3a): properties, antecedent monitors, scoreboards and harness accepted | Vinh Thanh Nguyen, project lead | VGU math checks are reference-driven only; Gate 3b (real RTL binding, full rerun) is required in #9 before integrated qualification passes. |
