# VGU v1 Architecture, CSR Workbook Proposal, and RTL/Firmware Change Plan

Plan version 1. Status: **FROZEN — Gate 2 approved as written (A-01..A-05)** (tracker: issue #1; specification: issue #2 / [SPEC.md](../../p3/05_cifar10_vgu/SPEC.md) v1.0; baseline: issue #4 / [BASELINE.md](../../p3/05_cifar10_vgu/raw_baseline/BASELINE.md); this design: issue #5; decision record: [GATE2_DECISIONS.md](../../p3/05_cifar10_vgu/GATE2_DECISIONS.md)).

---

## 1. Design and input summary

- **RTL root**: [`fpga/zedboard/rtl/`](rtl/)
- **Authoritative numerical specification**: [`p3/05_cifar10_vgu/SPEC.md`](../../p3/05_cifar10_vgu/SPEC.md) v1.0 (frozen at Gate 1; [`GATE1_DECISIONS.md`](../../p3/05_cifar10_vgu/GATE1_DECISIONS.md) D-01..D-10)
- **Prior post-processor plan and implementation**: Sections 11 below (preserved intact as the MNIST legacy regression record for `PP-01..PP-05`) and the NPU architecture specification `NPU_IP_HAS_v1.0` (kept outside this repository)
- **Frozen CIFAR-10 INT8 checkpoint & goldens**: [`p3/05_cifar10_vgu/artifacts/int8.npz`](../../p3/05_cifar10_vgu/artifacts/int8.npz) (`ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2`), [`p3/05_cifar10_vgu/reports/goldens.json`](../../p3/05_cifar10_vgu/reports/goldens.json), and [`p3/05_cifar10_vgu/artifacts/directed.json`](../../p3/05_cifar10_vgu/artifacts/directed.json)
- **Raw baseline profile**: [`p3/05_cifar10_vgu/raw_baseline/BASELINE.md`](../../p3/05_cifar10_vgu/raw_baseline/BASELINE.md) and [`p3/05_cifar10_vgu/raw_baseline/evidence/host-profile.json`](../../p3/05_cifar10_vgu/raw_baseline/evidence/host-profile.json) (physical ZedBoard JTAG runs for issue #4 were deferred by the project lead; all performance figures derived from `host-profile.json` are explicitly labeled as **host emulation estimates**)
- **CSR workbook proposal**: [`fpga/zedboard/spec/zedboard_postproc_csr.xlsx`](spec/zedboard_postproc_csr.xlsx) (sheet `ZED_CTRL`, verified with `CSR_Generation.py` v3.4)

### 1.1 Evaluation of the existing post-processor and reusable IP blocks

1. **Board-specific fixed-coefficient post-processor ([`rtl/m_cnn_postproc.sv`](rtl/m_cnn_postproc.sv) and [`rtl/npu_collector.sv`](rtl/npu_collector.sv))**:
   - Currently processes two INT32 accumulators per PL clock cycle (`i_pair[4:0]` = `0..31`, scanning `r = i_pair[4:2]` in `0..7` and `pair_col = i_pair[1:0]` in `0..3`, i.e. channels `2*pair_col` and `2*pair_col + 1` within the current 8x8 output tile).
   - Hardcodes the eight MNIST `conv1` biases (`-1863, 2573, -51, -324, 1492, -1080, -195, -12`), fixed multiplier `LPARA_MULT = 32'd1697394386`, and fixed shift `S = 39`, with a 16-bit magnitude clamp (`65,535`) valid only for that multiplier/shift pair and `RELU` only.
   - `npu_csr.sv` hardcodes `c_last_off_w = 21'd5439` and rejects `cnn_int8_i` unless `(M, N, K) == (676, 8, 9)`.
   - **Conclusion**: The two-lane collector scan (`words_o = 0..31`), four-pair 64-bit row assembly (`partial_q` + `row_write`), 8-word C-SRAM write (`addr_o = {2'b00, packed_pair[4:2]}`), and 64-byte controller C store (`bytes_o = 10'd64`, `c_cur_q += 64`) are directly reusable. The arithmetic datapath and CSR validation must be generalized for programmable per-channel `(bias[c], M0[c], S[c])`, arbitrary valid shapes with $N \le 32$, `RELU`/`NONE` activation modes, and M/N tail padding (`VGU-T-03`), while keeping `cnn_int8` (`EXT_CTRL[4]`) 100% bit-exact for legacy MNIST regression.

2. **Tensor Move Engine ([`rtl/npu_tensor_mover.sv`](rtl/npu_tensor_mover.sv))**:
   - A byte-granular 4-D strided DDR-to-DDR gather/scatter DMA engine at `0x43C0_2100` (`TME1`) sharing `S_AXI_HP0` with the NPU when the NPU boundary is idle.
   - Because each 8x8 tile row in a multi-N-tile layer (`N = 16` or `32`) spans 8 channels while the logical NHWC row spans 16 or 32 channels, and because the next consumer on ARM either performs `2x2` max-pooling or `3x3` `im2col` + 8-row A-tile packing in cached DDR, an extra uncached DDR-to-DDR TME pass would add memory traffic and latency. Keeping the tile-packed 64-byte VGU DMA store (`D-06` Option A) and unpacking in ARM L1 cache during the next stage's read pass avoids extra HP0 traffic and preserves the single-burst-per-tile NPU DMA contract.

---

## 2. Decision D-06 proposal and requirement comparison

### 2.1 Decision D-06 (physical VGU output layout)

- **Proposed choice (Option A — Tile-packed 64 B per tile, `VGU-L-07`)**:
  - Each 8x8 output tile $t = mt \cdot NT + nt$ produces 8 consecutive 64-bit little-endian words (64 bytes total) at `c_base + t * 64`:
    $$\text{packed\_C8}[t \cdot 64 + 8 \cdot i + j] = Y[8 \cdot mt + i][8 \cdot nt + j] \quad (\text{signed INT8}, \; i, j \in [0, 7])$$
  - Total C write span for a VGU job is $T \cdot 64$ bytes, where $T = \lceil M / 8 \rceil \cdot \lceil N / 8 \rceil$.
  - **Rationale**: Reuses the verified `npu_collector` 8-word C-SRAM write, `npu_controller` 64-byte `WRITE_C` command, and `npu_axi_dma` 8-beat burst logic without splitting bursts across non-contiguous NHWC row strides (`16 B` or `32 B`, which would fragment each 64-byte tile into eight separate 8-byte AXI writes and degrade `S_AXI_HP0` efficiency).

### 2.2 Requirement comparison (`SPEC.md` v1.0 vs. current RTL)

| ID | New requirement (`SPEC.md` v1.0) | Old requirement (`PP-01..05`) | Current RTL behavior (`file:line`) | Intended behavior |
|---|---|---|---|---|
| **VGU-W-03 / VGU-W-04** | Generic sequential INT8 CNN; VGU enabled per job for `conv1..conv4` ($N \in \{16, 32\}$, $M \in \{1024, 256\}$, $K \in \{27, 144, 288\}$) and bypassed for `fc10` (raw INT32). | Fixed MNIST shape `676x8x9` only (`PP-01`). | `npu_csr.sv:249-250` rejects `cnn_int8_i` if `M!=676 \|\| N!=8 \|\| K!=9`; `c_last_off_w` fixed to `5439` (`npu_csr.sv:51`). | Add programmable `vgu_en` (`EXT_CTRL[5]`) and `vgu_relu` (`EXT_CTRL[6]`). Snapshot at `IDLE -> VAL1`. When `vgu_en=1`, allow any valid GEMM shape with $1 \le M \le 1024$, $1 \le N \le 32$, $1 \le K \le 4096$, $\text{actions} \le 65536$, and set `c_last_off_w = {tiles_w - 13'd1, 6'h3f}` ($T \cdot 64 - 1$). |
| **VGU-L-07 / VGU-L-09** | Tile-packed 64 B/tile INT8 output (`D-06`); per-channel `bias` (`INT32[N]`), `M0` (`UINT32[N]`), `shift` (`UINT8[N]`), and activation mode (`RELU` / `NONE`). | Fixed 8-channel constants in `m_cnn_postproc.sv:11,60-68`. | `m_cnn_postproc.sv` indexes a 4-entry `case` by `i_pair[1:0]` with no `n_tile` input. | Store 32-channel tables `vgu_bias[0..31]`, `vgu_m0[0..31]`, `vgu_shift[0..31]` in `m_zed_ctrl_csr` (`0x2400..0x257C`). Snapshot active coefficients at job launch (`start_o`) and index channel $c_0 = \{n\_tile[1:0], pair[1:0], 1'b0\}$ and $c_1 = \{n\_tile[1:0], pair[1:0], 1'b1\}$. |
| **VGU-Q-05..10** | Exact 33-bit signed `acc + bias[c]`, exact 64-bit signed product $p = (\text{acc} + \text{bias}[c]) \cdot M0[c]$ with $M0[c] \in [2^{30}, 2^{31}-1]$, round half away from zero with $S[c] \in [31, 62]$, clamp to $[0, 127]$ (`RELU`) or $[-128, 127]$ (`NONE`). | `PP-02` clamps pre-multiply sum to 16-bit `[0, 65535]` and uses a 47-bit product (`m_cnn_postproc.sv:72-78`). | `m_cnn_postproc.sv:72-81` only supports positive post-ReLU values and fixed shift `39`. | Full 64-bit signed product and programmable variable right shift $S \in [31, 62]$ with exact round-half-away-from-zero for both positive and negative products (`p >= 0 ? (p + half) >> S : -((-p + half) >> S)`), followed by single saturation to `[0, 127]` (`RELU`) or `[-128, 127]` (`NONE`). |
| **VGU-Q-13** | Out-of-contract hardware inputs (e.g. $M0 \notin [2^{30}, 2^{31}-1]$, $S \notin [31, 62]$, $N > 32$, or both `cnn_int8` and `vgu_en` set) rejected before DMA. | `PP-01` rejects bad shape with `ERROR_CODE = 1` (`BAD_DIM`). | `npu_csr.sv:128,249` checks dimensions only. | For `vgu_en=1`, check in `VAL1` that `!cnn_int8_i`, `N <= 32`, and every active channel $c \in [0, N)$ has `M0[c][31:30] == 2'b01` and `S[c] in [31, 62]`. If violated, enter `ERROR` (`STATUS = 4`, `ERROR_CODE = 1`, `IRQ_STATUS[1] = 1`) at `VAL2` with zero DMA transfers. |
| **VGU-T-01..03** | K tails padded with 0 in A/B; M/N tails in VGU mode write **0** to every padded row ($r \ge \text{rows}_i$) and padded column ($c_{\text{lane}} \ge \text{cols}_i$), never `ReLU(requant(bias))`, and padded columns never read a slot outside $[0, N)$. | `PP-03` zeros padded rows (`{1'b0, words_o[4:2]} >= rows_i`); `cols_i` was not wired to `npu_collector`. | `npu_collector.sv:2,21` receives `rows_i` only (`cols_i` absent). | Wire `cols_i(mon_cols_o)` and `n_tile_i(mon_n_tile_o[1:0])` into `npu_collector`. Compute per-lane pad flags `pad_lane0 = (row >= rows_i) \|\| ({pair[1:0], 1'b0} >= cols_i)` and `pad_lane1 = (row >= rows_i) \|\| ({pair[1:0], 1'b1} >= cols_i)`. Clamp channel lookup index or force lane output to `8'd0` when padded. |

---

## 3. Cycle-level interface and inline datapath microarchitecture

### 3.1 Collector-to-VGU interface and pipeline schedule

The collector (`npu_collector`) is triggered by `npu_controller` (`collect_start_o`) only in stage `kind_o == 3'd3`, which occurs **after** `compute_done_i` on the final K chunk (`last_k_q == 1'b1`). For multi-K jobs ($Q > 1$), `kind_o` cycles `READ_A (0) -> READ_B (1) -> COMPUTE (2)` for chunks $q = 0 \dots Q-2$ (with ping-pong background overlap when `ENABLE_PINGPONG=1`), and transitions to `COLLECT (3)` only when chunk $Q-1$ finishes (`npu_controller.sv:138-148`).

| Signal | Direction (from `npu_collector`) | Width | Clock / Qualifier | Description |
|---|---|---:|---|---|
| `clk_i` / `rst_ni` | Input | 1 / 1 | `aclk` (100 MHz PL) | Rising-edge clock and active-low asynchronous reset. |
| `sync_clear_i` | Input | 1 | Synchronous to `clk_i` | Active-high synchronous clear driven by `recovery_ack_o \|\| soft_reset_o`. Immediately clears `active_q`, `draining_q`, `done_o`, `words_o`, and all VGU pipeline `reg_valid` bits. |
| `start_i` / `ready_o` | Input / Output | 1 / 1 | Handshake | `collect_start_o` from `npu_controller`. Accepted when `ready_o == 1` (`!active_q && !draining_q && !done_o`). |
| `done_o` / `done_ready_i` | Output / Input | 1 / 1 | Handshake | Asserted after the final C-SRAM write of the tile (word 31 in raw mode; row 7 / pair 31 write in packed INT8 mode). Cleared when `done_ready_i` is high. |
| `cnn_int8_i` | Input | 1 | Snapshot at `VAL1` | Legacy MNIST fixed-coefficient mode (`676x8x9`). |
| `vgu_en_i` | Input | 1 | Snapshot at `VAL1` | Programmable VGU packed INT8 mode. `packed_mode = cnn_int8_i \|\| vgu_en_i`. |
| `vgu_relu_i` | Input | 1 | Snapshot at `VAL1` | `1`: ReLU clamp `[0, 127]`; `0`: signed INT8 clamp `[-128, 127]` (`NONE`). Forced to `1` when `cnn_int8_i == 1`. |
| `rows_i` / `cols_i` | Input | 4 / 4 | Stable per tile | Valid rows (`1..8`) and valid columns (`1..8`) of the current 8x8 tile from `npu_controller`. |
| `n_tile_i` | Input | 2 | Stable per tile | Output-channel tile index `n_tile_q[1:0]` (`0..3`, supporting up to 4 column tiles = 32 channels). Forced to `2'd0` when `cnn_int8_i == 1`. |
| `accumulators_i` | Input | 2048 | Stable during `COLLECT` | 64 signed INT32 accumulators from `npu_compute`, indexed by `words_o[4:0]*64 +: 64`. |
| `vgu_bias_i` | Input | `32 x 32` | Snapshot at `start_o` | Per-channel signed INT32 biases for channels `0..31`. |
| `vgu_m0_i` | Input | `32 x 32` | Snapshot at `start_o` | Per-channel unsigned 32-bit multipliers $M0[c] \in [2^{30}, 2^{31}-1]$ for channels `0..31`. |
| `vgu_shift_i` | Input | `32 x 6` | Snapshot at `start_o` | Per-channel right-shift exponents $S[c] \in [31, 62]$ for channels `0..31`. |
| `we_o`, `addr_o[4:0]`, `data_o[63:0]` | Output | 1, 5, 64 | To `c_ram` | In raw mode: 32 writes (`addr_o = 0..31`, 256 B). In packed INT8 mode (`cnn_int8_i \|\| vgu_en_i`): 8 writes (`addr_o = 0..7`, 64 B). |
| `words_o[5:0]` | Output | 6 | Monitor / SVA | Counts `0..32` scanned accumulator pairs (`SVA_08_all_words` requires `col_words_i == 32` at `store_start_i`). |

### 3.2 Two-lane pipelined VGU datapath (4-stage pipeline at 100 MHz)

To guarantee positive setup slack at 100 MHz (`10.0 ns` period) on `xc7z020clg484-1` with a full 33-bit $\times$ 32-bit multiply and variable 62-bit shift, the two-lane post-processor (`m_cnn_postproc`) uses a 4-stage pipeline (`reg_valid[3:0]`, latency = 4 cycles from `i_valid` to `o_valid`, 2 DSP48E1 slices per lane = 4 DSP48E1 total):

- **Input cycle (Stage 0 combinational -> Stage 1 FFs `reg_s1_*`)**:
  - For lane $l \in \{0, 1\}$, channel index is:
    $$c_l = \text{cnn\_int8\_i} \; ? \; \{2'b00, \text{i\_pair}[1:0], l[0]\} \; : \; \{\text{i\_n\_tile}[1:0], \text{i\_pair}[1:0], l[0]\}$$
  - Lane padding condition (`VGU-T-03`):
    $$\text{w\_pad}_l = (\{1'b0, \text{i\_pair}[4:2]\} \ge \text{i\_rows}) \;\lor\; (\{1'b0, \text{i\_pair}[1:0], l[0]\} \ge \text{i\_cols})$$
  - When `w_pad_l` is asserted, coefficient muxes are gated to safe defaults (`bias = 0`, `m0 = 32'h4000_0000`, `shift = 6'd31`) so padded columns never depend on unprogrammed channel slots outside $[0, N)$, and `reg_s1_pad[l]` latches `1'b1`.
  - Exact 33-bit signed bias addition (`VGU-Q-06`):
    $$w_{\text{sum}, l} = \{w_{\text{acc}, l}[31], w_{\text{acc}, l}\} + \{w_{\text{bias}, l}[31], w_{\text{bias}, l}\}$$
  - Magnitude and sign extraction for symmetric round-half-away-from-zero (`VGU-Q-09`):
    - Because $M0[c] > 0$, $\text{sign}(p) = \text{sign}(w_{\text{sum}, l})$.
    - Let $w_{\text{neg}, l} = w_{\text{sum}, l}[32]$ and $w_{\text{abs}, l} = w_{\text{neg}, l} \; ? \; (-w_{\text{sum}, l}[31:0]) \; : \; w_{\text{sum}, l}[31:0]$ (unsigned 32-bit magnitude; under `VGU-Q-06`, $|w_{\text{sum}, l}| < 2^{31}$, so $w_{\text{abs}, l} \le 2^{31}$ and fits in 32 bits; specifically `32'd0 - w_sum[31:0]` represents $2^{31}$ as `32'h8000_0000` when $w_{\text{sum}} = -2^{31}$).
    - Register into Stage 1 FFs: `reg_s1_abs[l] <= w_abs`, `reg_s1_neg[l] <= w_neg`, `reg_s1_pad[l] <= w_pad`, `reg_s1_m0[l] <= w_m0[30:0]` (since $M0 \in [2^{30}, 2^{31}-1]$, bit 31 is always 0), `reg_s1_shift[l] <= w_shift`.

- **Stage 1 -> Stage 2 FFs (`reg_s2_*`, Unsigned $32 \times 31 \to 63$-bit Multiply)**:
  - Forms the exact unsigned product $|p|_l = \text{reg\_s1\_abs}[l] \times \text{reg\_s1\_m0}[l]$ (63 bits, max value $2^{31} \times (2^{31}-1) < 2^{62}$, matching `VGU-Q-08`).
  - Synthesizes cleanly into two cascaded `DSP48E1` slices per lane (4 `DSP48E1` total for 2 lanes), with Stage 1 FFs feeding the DSP inputs and Stage 2 FFs (`reg_s2_prod[62:0]`, `reg_s2_neg`, `reg_s2_pad`, `reg_s2_shift[5:0]`) capturing the product.

- **Stage 2 -> Stage 3 FFs (`reg_s3_*`, Variable Right Shift & Rounding Bit Extraction)**:
  - For $S = \text{reg\_s2\_shift}[l] \in [31, 62]$, round-half-away-from-zero computes:
    $$q_{\text{mag}} = (|p|_l + 2^{S-1}) \gg S = \lfloor |p|_l \gg S \rfloor + |p|_l[S-1]$$
  - Rather than building a 63-bit adder before a 63-bit barrel shifter, we shift first by $S - 1$ (`63'(reg_s2_prod >> (reg_s2_shift - 6'd1))`):
    - Bit 0 of the shifted result is the exact rounding half-ulp bit $|p|_l[S-1]$.
    - Bits `[32:1]` are the unrounded quotient $\lfloor |p|_l \gg S \rfloor$.
    - Let `w_q_sat = (|w_shifted[32:9]) ? 8'hff : w_shifted[8:1]` (saturating the unrounded magnitude at 255 before adding the rounding bit, since any quotient $\ge 128$ already saturates INT8) and `w_round_bit = w_shifted[0]`.
    - Register into Stage 3 FFs: `reg_s3_q[7:0] <= w_q_sat`, `reg_s3_rbit <= w_round_bit`, `reg_s3_neg <= reg_s2_neg`, `reg_s3_pad <= reg_s2_pad`.

- **Stage 3 -> Stage 4 FFs (`reg_s4_*` / `o_data`, Rounding Increment & Activation Clamp)**:
  - Rounded magnitude: `w_mag_rounded = 9'(reg_s3_q) + 9'(reg_s3_rbit)` (range `0..256`).
  - Clamp and sign restoration (`VGU-Q-10`, `VGU-T-03`):
    - If `reg_s3_pad`: `w_out = 8'h00`.
    - Else if `reg_s3_neg`:
      - If `i_relu`: `w_out = 8'h00`.
      - Else (`NONE`): if `w_mag_rounded >= 9'd128`, `w_out = 8'h80` (`-128`), else `w_out = -w_mag_rounded[7:0]`.
    - Else (non-negative):
      - If `w_mag_rounded >= 9'd127`, `w_out = 8'd127`, else `w_out = w_mag_rounded[7:0]`.
  - Registered or driven at stage 4 (`o_valid = reg_valid[3]`, `o_pair = reg_pair_3`, `o_data = {w_out_1, w_out_0}`).

### 3.3 Cycle-by-cycle collector timing

1. **Cycle 0**: `start_i && ready_o` asserts. `active_q <= 1`, `words_o <= 0`.
2. **Cycles 1..32**: `active_q == 1`. On cycle $k \in [1, 32]$, `words_o` holds $k-1 \in [0, 31]$, presenting `i_valid = 1`, `i_pair = k-1`, and `i_data = accumulators_i[(k-1)*64 +: 64]` to `m_cnn_postproc`. On cycle 32 (`words_o == 31`), `active_q <= 0`, `words_o <= 32`, `draining_q <= packed_mode`, `done_o <= !packed_mode`.
3. **Cycles 5..36** (with 4-stage VGU pipeline): `o_valid` asserts for `o_pair = 0..31`.
   - When `o_pair[1:0] in {0, 1, 2}`, `partial_q <= {o_data, partial_q[47:16]}`.
   - When `o_pair[1:0] == 2'd3` (cycles 8, 12, 16, 20, 24, 28, 32, 36), `row_write` asserts and writes `{o_data, partial_q}` (64 bits = 8 INT8 channels) to `c_ram` at `addr_o = {2'b00, o_pair[4:2]}` (`0..7`).
4. **Cycle 36**: `o_pair == 5'd31` and `row_write == 1`. The 8th packed row is written to `c_ram[7]`, `draining_q <= 0`, and `done_o <= 1`.
5. **Cycle 37**: `npu_controller` observes `collect_done_i == 1`, advances `index_o`, and transitions `kind_o` from `COLLECT (3)` to `WRITE_C (4)` with `bytes_o = 10'd64` and `c_valid_q == 1` (`col_words == 32`).
6. **Total `COLLECT` duration per tile**: 32 cycles in raw mode; 36 cycles in VGU/packed INT8 mode (+4 cycles per tile).

---

## 4. Authoritative CSR workbook proposal

The workbook [`fpga/zedboard/spec/zedboard_postproc_csr.xlsx`](spec/zedboard_postproc_csr.xlsx) (sheet `ZED_CTRL`, module `m_zed_ctrl_csr`, base address `0x43C0_2000` relative to `M_AXI_GP0`) is extended as follows and verified with `CSR_Generation.py` v3.4:

### 4.1 Register map summary (`0x43C0_2000 .. 0x43C0_2FFF`)

| Offset (from `0x43C0_2000`) | Register | Access | Reset | Repeat Mode / Count / Stride | Description |
|---|---|---|---|---|---|
| `0x000` | `zed_ctrl` | RW / WO | `0x0000_0000` | `NONE` (1) | Control and mode register (`m_zed_ctrl_csr`).<br>`[0] a_broadcast` (RW): reuse A row-strip across N tiles.<br>`[1] perf_clear` (WO, auto-cleared): clear PL performance counters.<br>`[2] trim_k` (RW): fetch only `valid_k * 8` bytes per A/B chunk.<br>`[3] dma_pipe` (RW): pipelined DMA reads (up to 4 bursts) and 1-beat/cycle C writes.<br>`[4] cnn_int8` (RW): legacy fixed MNIST `676x8x9` packed INT8 mode.<br>`[5] vgu_en` (RW): programmable VGU packed INT8 mode.<br>`[6] vgu_relu` (RW): VGU activation clamp (`1` = `RELU [0, 127]`, `0` = `NONE [-128, 127]`).<br>`[31:7] reserved` (RO): read as 0. |
| `0x004` | `EXT_ID` | RO | `0x5A45_4431` | Subsys decode | Fixed ASCII identifier `"ZED1"`. |
| `0x008..0x038` | `PERF_*` / `DMA_*` | RO | — | Subsys decode | Existing cycle counters, `CLK_FREQ_HZ`, `DMA_FIRST`, `DMA_LAST` (unchanged). |
| `0x100..0x174` | `TME_*` | RW / RO | — | Subsys decode | Existing Tensor Move Engine (`0x43C0_2100`, unchanged). |
| `0x400..0x47C` | `vgu_bias[0..31]` | RW | `0x0000_0000` | `PARAMETERIZED`, count=32, stride=`0x4`, max=32 | `[31:0] bias` (RW): signed INT32 bias for output channel $c \in [0, 31]$ (`m_zed_ctrl_csr`). |
| `0x480..0x4FC` | `vgu_m0[0..31]` | RW | `0x0000_0000` | `PARAMETERIZED`, count=32, stride=`0x4`, max=32 | `[31:0] m0` (RW): unsigned 32-bit multiplier $M0[c] \in [2^{30}, 2^{31}-1]$ for channel $c \in [0, 31]$ (`m_zed_ctrl_csr`). |
| `0x500..0x57C` | `vgu_shift[0..31]` | RW | `0x0000_0000` | `PARAMETERIZED`, count=32, stride=`0x4`, max=32 | `[7:0] shift` (RW): right-shift exponent $S[c] \in [31, 62]$ for channel $c \in [0, 31]$; `[31:8] reserved` (RO) (`m_zed_ctrl_csr`). |

### 4.2 Subsystem address routing (`zedboard_npu_subsys.sv`)

Currently `ctrl_sel` in `zedboard_npu_subsys.sv:99` matches `ext_sel && csr_addr[11:0] == 12'h000` and passes `.i_axi_awaddr(12'd0)` / `.i_axi_araddr(12'd0)` to `m_zed_ctrl_csr`.
We widen `ctrl_sel` to:
```systemverilog
wire ctrl_sel = ext_sel && ((csr_addr[11:0] == 12'h000) ||
                            (csr_addr[11:0] >= 12'h400 && csr_addr[11:0] < 12'h580));
```
and connect `.i_axi_awaddr(csr_addr[11:0])` and `.i_axi_araddr(csr_addr[11:0])` on `m_zed_ctrl_csr`.
- All unmapped offsets in `0x2000..0x2FFF` (such as `0x203C..0x20FF`, `0x2178..0x23FF`, `0x2580..0x2FFF`) continue to be handled by `ext_fire_first` or `tm_sel` and return `SLVERR` (`2'b10`), preserving self-test group `G1` (`R EXT 0x03C`, `R EXT 0xFFC`).
- Partial-strobe writes (`wstrb != 4'hf`) to `0x2000` or `0x2400..0x257C` are rejected by `m_zed_ctrl_csr` (`PARA_WRITE_STROBE_MODE = 1` / `REJECT`) with `SLVERR` and zero side effects.

---

## 5. Walkthroughs of required scenarios

### 5.1 Walkthrough 1: 32-channel layer (`conv3`: $M=256, N=32, K=144$)

1. **Configuration before START**:
   - Firmware writes the 32 channel parameters of `conv3` into `vgu_bias[0..31]` (`0x43C0_2400..247C`), `vgu_m0[0..31]` (`0x43C0_2480..24FC`), and `vgu_shift[0..31]` (`0x43C0_2500..257C`).
   - Firmware sets `EXT_CTRL` (`0x43C0_2000`) with `vgu_en = 1`, `vgu_relu = 1`, `cnn_int8 = 0` (bits `[6:5] = 2'b11`, bit `4 = 0`, i.e. `0x60` combined with active DMA options).
   - Firmware writes `A_LO/HI = 0x1000_0000`, `B_LO/HI = 0x1048_0000`, `C_LO/HI = 0x1080_0000`, `M = 256`, `N = 32`, `K = 144`, then writes `CONTROL = 1` (`START`).
2. **Snapshot and validation (`IDLE -> VAL1 -> VAL2 -> BUSY`)**:
   - On `start_req_w` (`IDLE -> VAL1`), `npu_csr` snapshots `m_o=256, n_o=32, k_o=144`, `vgu_en_o=1, vgu_relu_o=1, cnn_int8_o=0`, computes `m_tiles_w = 32`, `n_tiles_w = 4`, `tiles_w = 128`, `chunks_w = 3`, `c_last_off_w = {13'd127, 6'h3f} = 21'd8191` (`8,192 B` C span).
   - Param check verifies `N <= 32`, `!cnn_int8_i`, and for all $c \in [0, 31]$, `vgu_m0[c][31:30] == 2'b01` and `31 <= vgu_shift[c] <= 62`.
   - At `VAL2 -> BUSY`, `start_o` pulses for 1 cycle; `npu_top` latches `vgu_bias_q[0..31]`, `vgu_m0_q[0..31]`, `vgu_shift_q[0..31]` into job-owned snapshot registers so subsequent MMIO writes to `0x2400..0x257C` while `BUSY` cannot corrupt the running job.
3. **Channel-tile iteration (`nt = 0, 1, 2, 3` across each of the 32 row tiles `mt = 0..31`)**:
   - For a given `mt`, `npu_controller` steps `n_tile_q` from `0` to `3` (`nt_q = 4`).
   - `mon_n_tile_o` outputs `n_tile_q[1:0]`:
     - `n_tile_q = 0`: `m_cnn_postproc` selects channels `{2'd0, i_pair[1:0], l}` = channels `0..7`.
     - `n_tile_q = 1`: selects channels `{2'd1, i_pair[1:0], l}` = channels `8..15`.
     - `n_tile_q = 2`: selects channels `{2'd2, i_pair[1:0], l}` = channels `16..23`.
     - `n_tile_q = 3`: selects channels `{2'd3, i_pair[1:0], l}` = channels `24..31`.
   - Each tile writes 64 bytes (`c_cur_q` advances by 64 after each `WRITE_C`), producing $128 \times 64 = 8,192\text{ B}$ in DDR at `0x1080_0000..0x1080_1FFF`.

### 5.2 Walkthrough 2: Partial tile (`M = 10, N = 17` directed sequence in `VGU-P-05`, or any M/N tail)

Consider the `10 x 17` VGU job from `artifacts/directed.json` (`MT = 2`, `NT = 3`, `T = 6` tiles, C span = `384 B`, channels `0..16` valid):
1. **Validation**: `N = 17 <= 32`. Active channels `c = 0..16` are checked for valid `M0[c]` and `S[c]`; unused slots `c = 17..31` are masked off (`c < n_i`) and ignored by validation.
2. **Tile `(mt=0, nt=0)`**: `rows_q = 8`, `cols_q = 8`, `n_tile_q = 0` (channels `0..7`). All 64 lanes are valid (`w_pad_0 = 0`, `w_pad_1 = 0`).
3. **Tile `(mt=0, nt=2)`**: `rows_q = 8`, `cols_q = 1`, `n_tile_q = 2` (channel 16 is valid; columns `1..7` of the tile correspond to channels `17..23`, which are outside $N=17$).
   - When `i_pair[1:0] == 2'd0`:
     - Lane 0 (`col_in_tile = 0 < cols_q=1`): `w_pad_0 = 0`, reads channel 16 parameters `(bias[16], M0[16], S[16])` and computes `requant_relu(acc[r][0], 16)`.
     - Lane 1 (`col_in_tile = 1 >= cols_q=1`): `w_pad_1 = 1`, coefficient index gated to slot 0, output forced to `8'h00` (`VGU-T-03`).
   - When `i_pair[1:0] in {1, 2, 3}` (`col_in_tile in 2..7 >= cols_q=1`):
     - Both `w_pad_0 = 1` and `w_pad_1 = 1`; both lanes output `8'h00` without reading slots `18..23`.
4. **Tile `(mt=1, nt=0)`**: `rows_q = 2` (rows `8..9` valid; rows `10..15` padded), `cols_q = 8`.
   - For `i_pair[4:2] in {0, 1}` (rows `0, 1` of tile): `w_pad = 0`, normal VGU evaluation.
   - For `i_pair[4:2] in {2..7}` (rows `2..7` of tile): `{1'b0, i_pair[4:2]} >= rows_i` asserts `w_pad_0 = 1` and `w_pad_1 = 1`, forcing all 8 bytes of rows `2..7` to `8'h00` (not `ReLU(requant(bias))`).
5. **Tile `(mt=1, nt=2)`**: `rows_q = 2`, `cols_q = 1`. Only `(row in 0..1, col == 0)` produces a live requantized byte; the remaining 62 bytes of the 64-byte tile are exact `8'h00`.

### 5.3 Walkthrough 3: Multi-K job (`conv4`: $M=256, N=32, K=288 \implies Q=5$, last valid $K=32$)

1. **Chunk 0 (`chunk_o = 0`, `valid_k_q = 64`, `last_k_q = 0`)**:
   - `READ_A` fetches 512 B into bank 0 of `a_ram`; `READ_B` fetches 512 B into bank 0 of `b_ram`.
   - `COMPUTE` launches on bank 0 with `clear_acc_i = 1` (`chunk_o == 0`), clearing all 64 PE accumulators and accumulating the first 64 K lanes.
   - Because `can_overlap = ENABLE_PINGPONG && !last_k_q && !abort_o` is true (`npu_controller.sv:61`), `bg_launch` fires immediately: compute runs in the background (`bg_busy_q = 1`, `rd_bank_q = 0`) while the foreground controller advances to `chunk_o = 1` and issues `READ_A(chunk 1)` and `READ_B(chunk 1)` into bank 1 (`wr_bank_o = 1`).
2. **Chunks 1, 2, 3 (`chunk_o = 1..3`, `valid_k_q = 64`, `last_k_q = 0`)**:
   - Each chunk waits for the prior background compute to finish (`compute_ready_i && !bg_busy_q`), then launches `COMPUTE` with `clear_acc_i = 0` (adding to the running INT32 partial sums in the 64 PEs) while overlapping the next chunk's DMA reads into the opposite scratchpad bank.
3. **Final chunk 4 (`chunk_o = 4`, `valid_k_q = 32`, `last_k_q = 1`)**:
   - `READ_A` and `READ_B` fetch the final chunk (with `OPT_TRIM_K=1`, only `32 * 8 = 256 B` are burst-read; with `OPT_TRIM_K=0`, 512 B are read and `npu_compute` only issues `k_valid_i = 32` SRAM reads).
   - Because `last_k_q == 1`, `can_overlap` is `0`: `npu_controller` enters `OWNED` for `COMPUTE(chunk 4)` and waits for `compute_done_i` (after `32 + 16 = 48` cycles).
4. **Collector + VGU (`kind_o = 3'd3`)**:
   - Only after `compute_done_i` on chunk 4 does `npu_controller` transition to `kind_o = 3'd3` (`COLLECT`) and assert `collect_start_o`.
   - `npu_collector` streams the 32 final accumulator pairs through `m_cnn_postproc` using the current tile's `n_tile_q[1:0]`, writes 8 packed 64-bit words to `c_ram[0..7]`, and asserts `col_done`.
5. **Store (`kind_o = 3'd4`) and next tile**:
   - `npu_controller` issues `WRITE_C` for `64` bytes to `c_cur_q`.
   - When `dma_done_i && dma_ok_i && dma_quiesced_i` arrives (after `BVALID && BREADY` on `S_AXI_HP0`), `c_cur_q` increments by `64`, `k_rem_q` reloads `288`, `chunk_o` resets to `0`, and the next tile begins.
   - On tile 127 (`last_tile_q == 1`), `WRITE_C` completion asserts `job_done_o`, setting `STATUS = DONE (2)` and `IRQ_STATUS[0] = 1`.

---

## 6. Config snapshot, error handling, feature detection, and legacy compatibility

1. **Config snapshot (`SVA_11_snapshot` and mid-job immunity)**:
   - At `start_req_w` (`phase_q == IDLE` and `CONTROL == 1` with `!isolate_i`), `npu_csr` captures `m_o, n_o, k_o, a_o, b_o, c_o`, `a_broadcast_o`, `cnn_int8_o`, `vgu_en_o`, and `vgu_relu_o`.
   - Simultaneously (`start_req_w` or `val2_launch_w` before `owner_o` asserts), the 32-channel parameter arrays `vgu_bias`, `vgu_m0`, and `vgu_shift` are latched into job-snapshot registers inside `npu_csr` / `npu_top`.
   - Any write to `EXT_CTRL` (`0x43C0_2000`) or `vgu_bias/m0/shift` (`0x43C0_2400..257C`) while the NPU is `BUSY` updates the pending CSR registers for the *next* job without disturbing the active job.
2. **Error handling and validation priority (`VGU-Q-13`, HAS Section 6.3)**:
   - Validation priority in `npu_csr` remains:
     1. `ERROR_CODE = 1` (`BAD_DIM`):
        - Base dimension or action cap invalid (`M==0 || M>1024 || N==0 || N>256 || K==0 || K>4096 || actions > 65536`), OR
        - `cnn_int8_i && vgu_en_i` (mutually exclusive packed modes), OR
        - `cnn_int8_i && (M != 676 || N != 8 || K != 9)` (legacy fixed MNIST check), OR
        - `vgu_en_i && (N > 32 || vgu_param_bad)` where `vgu_param_bad` is true if any channel $c \in [0, N)$ has `vgu_m0[c][31:30] != 2'b01` ($M0 \notin [2^{30}, 2^{31}-1]$) or `vgu_shift[c] < 8'd31 || vgu_shift[c] > 8'd62` ($S \notin [31, 62]$).
     2. `ERROR_CODE = 2` (`BAD_ALIGN`): `a_o[2:0] != 0 || b_o[2:0] != 0 || c_o[2:0] != 0`.
     3. `ERROR_CODE = 3` (`ADDRESS_OVERFLOW`): 65-bit sum carry on A, B, or C span (where C span is `5440 B` for `cnn_int8`, `T * 64 B` for `vgu_en`, and `T * 256 B` for raw INT32).
     4. `ERROR_CODE = 4` (`ADDRESS_OVERLAP`): pairwise overlap between `[a_o, a_last]`, `[b_o, b_last]`, `[c_o, c_last]`.
     5. `ERROR_CODE = 9` (`DMA_ADDRESS_RANGE`): outside `[DMA_FIRST, DMA_LAST]` or `dma_addr_bits_i`.
   - A rejected job transitions `VAL2 -> ERROR` (`STATUS = 4`, `IRQ_STATUS[1] = 1`), does not increment `JOBS_COMPLETED`, and issues zero AXI DMA transactions.
3. **Reset, abort, and last-write completion**:
   - `SOFT_RESET` or `ISOLATE` during `COLLECT` asserts `sync_clear_i` (`recovery_ack_o || reset_ack`), clearing `active_q`, `draining_q`, `done_o`, `words_o`, and `reg_valid[3:0]` in `m_cnn_postproc`. Because `partial_q` is overwritten across 4 consecutive valid pairs before `row_write` (`packed_valid && packed_pair[1:0] == 2'd3`) can fire, no stale partial data can leak into a subsequent job.
   - `job_done_o` (`STATUS = DONE`) still requires `fg_advance && kind_o == 3'd4 && last_tile_q`, which requires `dma_done_i && dma_ok_i && dma_quiesced_i` after `BVALID && BREADY` on the final write burst (`SVA_06_last_b`).
4. **Feature detection (`zb_npu_init`)**:
   - In `zb_npu_init()`, the driver probes `EXT_CTRL` by writing `ZB_EXT_OPT_TRIM_K | ZB_EXT_OPT_DMA_PIPE | ZB_EXT_CNN_INT8 | ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU` (`0x7C`), reading back `EXT_CTRL`, and then restoring `EXT_CTRL = 0`.
   - `g_vgu_hw = ((probed & (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU)) == (ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU))`.
   - An older bitstream without VGU treats bits `[6:5]` as read-only zero (`reserved`), so `zb_npu_has_vgu()` returns `false`.
5. **Compatibility with legacy modes**:
   - When `vgu_en = 0` and `cnn_int8 = 0`, all GEMM jobs run on the raw INT32 path (`256 B/tile`).
   - When `cnn_int8 = 1` and `vgu_en = 0`, `m_cnn_postproc` uses the hardcoded MNIST `conv1` biases, `LPARA_MULT = 1697394386`, `S = 39`, `RELU = 1`, and `npu_csr` enforces `676x8x9` (`5,440 B`). All existing MNIST applications (`zedboard_mnist_app.c`, `zedboard_demo_app.c`, `zedboard_selftest_app.c`, `p4/test_rtl.py`) remain 100% compatible.

---

## 7. Hardware/software responsibilities and software ABI

### 7.1 Hardware vs. software responsibilities between layers

| Stage | Raw GEMM path (`G`) | VGU path (`V`) |
|---|---|---|
| **One-time model load (`T_load`, excluded from `T_e2e`)** | Pack OHWI/KN weights into resident DDR B buffers (`0x1040_0000..0x1050_7FFF`). | Same B packing (`0x1040_0000..0x1050_7FFF`). Pre-validate per-layer `(bias, M0, shift)` tables. |
| **Layer prep (`T_prep`, on ARM)** | `im2col` (or flatten view for `fc10`) from cached NHWC input activation bank into cached 8-row tile buffer, replicate across `NT` column tiles into `ZB_DMA_A_BUF` (`0x1000_0000`), drain store buffer (`dsb`). | Identical `im2col` and A packing for `conv1..conv4` and `fc10`. Load the layer's `N` channel coefficients (`bias`, `M0`, `shift`) into `0x43C0_2400..257C` and set `EXT_CTRL` (`vgu_en=1, vgu_relu=1` for `conv1..conv4`; `vgu_en=0` for `fc10`). |
| **NPU execution (`T_npu`, on PL)** | Write `A/B/C/M/N/K` and `CONTROL=START`; poll `STATUS` until `DONE`, clear `IRQ_STATUS`, drain `S_AXI_HP0` (`zb_npu_drain_hp0`). Writes `T * 256 B` of INT32 accumulators to `ZB_DMA_C_BUF` (`0x1080_0000`). | Same `START -> DONE -> drain_hp0` sequence. For `conv1..conv4`, inline VGU adds bias, multiplies by `M0[c]`, rounds half away from zero by `S[c]`, clamps to `[0, 127]`, and writes `T * 64 B` of packed INT8 tiles to `ZB_DMA_C_BUF`. For `fc10`, VGU is bypassed (`512 B` raw INT32). |
| **Layer post (`T_post`, on ARM)** | For `conv1..conv4`: read `T * 256 B` INT32 tiles from `ZB_DMA_C_BUF`, unpack `(mt, nt, r, c)` to NHWC `(row, n)`, compute 64-bit `requant_relu(acc, bias[n], m0[n], shift[n])` on ARM, and store INT8 to `activation[bank]`. For `fc10`: add `fc10.bias[0..9]` and compute `argmax`. | For `conv1..conv4`: read `T * 64 B` INT8 tiles from `ZB_DMA_C_BUF` (`packed_c8[tile*64 + (row%8)*8 + (n%8)]`) and unpack directly into cached NHWC `activation[bank]` (`out[row*N + n]`) — **zero arithmetic on ARM**. For `fc10`: add `fc10.bias[0..9]` and compute `argmax` (`VGU-W-05`). |
| **Pooling (`T_pool`, on ARM)** | After `conv2` (`32x32x16 -> 16x16x16`) and `conv4` (`16x16x32 -> 8x8x32`): `2x2` stride-2 max-pool on cached NHWC INT8 tensor into the alternate activation bank. | Identical `2x2` stride-2 max-pool on cached NHWC INT8 tensor (`VGU-W-06`). |

### 7.2 Driver C API additions (`fpga/zedboard/sw/zedboard_npu_driver.h` / `.c`)

```c
/* New ZED1 Extension bits and VGU coefficient table offsets (relative to ZB_NPU_EXT_BASE = 0x43C02000) */
#define ZB_EXT_VGU_EN             UINT32_C(0x20) /* bit5: enable programmable VGU INT8 output */
#define ZB_EXT_VGU_RELU           UINT32_C(0x40) /* bit6: 1 = RELU [0,127], 0 = NONE [-128,127] */
#define ZB_VGU_MAX_CHANNELS       UINT32_C(32)
#define ZB_EXT_VGU_BIAS_BASE      UINT32_C(0x400) /* 32 x INT32  (0x400..0x47C) */
#define ZB_EXT_VGU_M0_BASE        UINT32_C(0x480) /* 32 x UINT32 (0x480..0x4FC) */
#define ZB_EXT_VGU_SHIFT_BASE     UINT32_C(0x500) /* 32 x UINT8  (0x500..0x57C) */

/* Capability probe and VGU coefficient loader */
bool zb_npu_has_vgu(void);
int  zb_npu_load_vgu_params(const int32_t *bias, const uint32_t *m0,
                            const uint8_t *shift, uint32_t channels);
```

- `zb_npu_has_vgu()` returns `true` when the loaded bitstream supports `ZB_EXT_VGU_EN | ZB_EXT_VGU_RELU`.
- `zb_npu_load_vgu_params()` validates `1 <= channels <= 32` and non-null pointers, writes `bias[0..channels-1]`, `m0[0..channels-1]`, and `shift[0..channels-1]` to `ZB_NPU_EXT_BASE + 0x400 / 0x480 / 0x500`, and issues `arm_dsb()`.
- In `ZEDBOARD_HOST_EMULATION` mode, `zb_npu_run_gemm()` emulates the exact hardware contract: it checks `g_vgu_en`, rejects `g_fused && g_vgu_en`, rejects `n > 32` or invalid `M0[c] / S[c]` for $c \in [0, n)$ with `-1` (`BAD_DIM`), computes the exact 64-bit signed product and round-half-away-from-zero shift for each valid lane, clamps to `[0, 127]` (`g_vgu_relu`) or `[-128, 127]` (`!g_vgu_relu`), and writes `0` to every padded row ($r \ge m$) and padded column ($c \ge n$) in the 64-byte tile.

---

## 8. Affected modules and filelists

| Group | File | Planned change | Reason |
|---|---|---|---|
| **CSR spec** | `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` | Add `vgu_en` (`[5]`) and `vgu_relu` (`[6]`) to `zed_ctrl` (`0x000`); add 32-entry parameterized register banks `vgu_bias` (`0x400`), `vgu_m0` (`0x480`), and `vgu_shift` (`0x500`). | Single authoritative VLSIT workbook source for `m_zed_ctrl_csr.sv`. |
| **Generated CSR RTL** | `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` | Regenerate from `zedboard_postproc_csr.xlsx` via `CSR_Generation.py` v3.4. | Exposes `o_zed_ctrl_vgu_en`, `o_zed_ctrl_vgu_relu`, `o_vgu_bias_bias[31:0][31:0]`, `o_vgu_m0_m0[31:0][31:0]`, `o_vgu_shift_shift[31:0][7:0]`. |
| **VGU datapath RTL** | `fpga/zedboard/rtl/m_cnn_postproc.sv` | Extend to 4-stage pipeline supporting both legacy fixed `cnn_int8` mode and programmable 32-channel `vgu_en` mode (`vgu_relu` or `NONE`), per-lane row/column pad zeroing (`i_pad_0`, `i_pad_1`), and `i_n_tile[1:0]` channel indexing. | Implements `VGU-L-07`, `VGU-L-09`, `VGU-Q-05..10`, `VGU-T-03`, and legacy `PP-02`. |
| **Collector RTL** | `fpga/zedboard/rtl/npu_collector.sv` | Accept `vgu_en_i`, `vgu_relu_i`, `cols_i[3:0]`, `n_tile_i[1:0]`, and snapshotted `vgu_bias_i`, `vgu_m0_i`, `vgu_shift_i`. Enable packed 64-B write path on `packed_mode = cnn_int8_i \|\| vgu_en_i` and drain 4-stage pipeline before asserting `done_o`. | Connects 2-lane collector scan to programmable VGU and enforces M/N tail zeroing. |
| **Controller RTL** | `fpga/zedboard/rtl/npu_controller.sv` | Export `n_tile_o[1:0] = n_tile_q[1:0]` for collector channel-tile selection (`cnn_int8_i` port already selects 64-byte `WRITE_C` stride/size when driven by `csr_cnn_int8 \|\| csr_vgu_en`). | Supplies current N-tile index (`0..3`) to the VGU. |
| **Core CSR & Validator RTL** | `fpga/zedboard/rtl/npu_csr.sv` | Add `vgu_en_i`, `vgu_relu_i`, `vgu_bias_i`, `vgu_m0_i`, `vgu_shift_i` inputs and snapshotted outputs; compute `c_last_off_w = vgu_en_i ? {tiles_w - 13'd1, 6'h3f} : cnn_int8_i ? 21'd5439 : {tiles_w - 13'd1, 8'hff}`; check `vgu_en_i` shape ($N \le 32$), mutual exclusion with `cnn_int8_i`, and active-channel $M0[c] \in [2^{30}, 2^{31}-1]$, $S[c] \in [31, 62]$ in `VAL1`. | Implements `VGU-Q-13`, `PP-01`, and `PP-04` before DMA launch. |
| **Top / Wrapper / Subsys RTL** | `fpga/zedboard/rtl/npu_top.sv`, `fpga/zedboard/rtl/npu_platform_wrapper.sv`, `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | Thread VGU control and coefficient buses from `m_zed_ctrl_csr` through `npu_platform_wrapper` and `npu_top` to `npu_csr`, `npu_controller`, and `npu_collector`; widen `ctrl_sel` in `zedboard_npu_subsys.sv` to cover `0x2400..0x257C`. | Connects AXI4-Lite ZED1 extension registers to the NPU core. |
| **Build & Sim Filelists** | `fpga/zedboard/scripts/build_zedboard_soc.tcl`, `fpga/zedboard/scripts/ooc_compare.tcl`, `fpga/zedboard/sim/run_regression.py`, `fpga/zedboard/sim/questa/questa.do` | All modified RTL modules are already in the SoC and simulation filelists (`ooc_compare.tcl` adds `m_cnn_postproc.sv` if OOC wrapper is run). | No new RTL file names are required outside the existing module hierarchy; existing scripts compile cleanly. |
| **Verification (#6, #9)** | `fpga/zedboard/sim/cnn_postproc_properties.sv`, `fpga/zedboard/sim/zedboard_subsys_tb.sv` | Add independent SVA properties and scoreboards for `VGU-L-07`, `VGU-Q-05..13`, `VGU-T-03`, and `VGU-P-05` directed vectors alongside `PP-01..05`. | Independent DV qualification (issues #6 and #9). |
| **Firmware & Runner (#8)** | `fpga/zedboard/sw/zedboard_npu_driver.h`, `fpga/zedboard/sw/zedboard_npu_driver.c`, `p3/05_cifar10_vgu/raw_baseline/baseline.c`, `p3/05_cifar10_vgu/raw_baseline/build.py`, `p3/05_cifar10_vgu/raw_baseline/run.py` | Add VGU capability probe, parameter loader, host emulation, and raw (`G`) vs. VGU (`V`) mode selector for CIFAR-10 sequential inference. | Firmware dispatch and paired benchmark support (issue #8). |

---

## 9. Throughput, latency, and FPGA resource estimates

> **Note on baseline data provenance**: Physical ZedBoard JTAG runs for issue #4 were deferred (`NOT_RUN`). All software timing numbers below are derived from the archived host profile ([`p3/05_cifar10_vgu/raw_baseline/evidence/host-profile.json`](../../p3/05_cifar10_vgu/raw_baseline/evidence/host-profile.json)) and are explicitly labeled as **estimates**. PL cycle counts are exact architectural calculations from the RTL state machines at 100 MHz (`10.0 ns/cycle`).

### 9.1 Per-layer PL cycle and DMA traffic analysis (100 MHz PL clock)

- **Collector cycles per tile**:
  - Raw path (`G`): `32` cycles (`words_o = 0..31`).
  - VGU path (`V`): `36` cycles (`32` scan cycles + `4` pipeline drain cycles).
- **`WRITE_C` DMA cycles per tile**:
  - Raw path (`G`, `256 B` = 32 beats of 64-bit AXI):
    - With `OPT_DMA_PIPE = 0` (3 cycles/beat in `npu_axi_dma.sv:199-204` + two 16-beat bursts): $\approx 32 \times 3 + 6 = 102$ cycles/tile.
    - With `OPT_DMA_PIPE = 1` (1 cycle/beat prefetch FIFO in `npu_axi_dma.sv:206-213`): $\approx 32 + 6 = 38$ cycles/tile.
  - VGU path (`V`, `64 B` = 8 beats of 64-bit AXI, single 8-beat burst):
    - With `OPT_DMA_PIPE = 0`: $\approx 8 \times 3 + 3 = 27$ cycles/tile (**saves $\approx 75$ PL cycles/tile**).
    - With `OPT_DMA_PIPE = 1`: $\approx 8 + 3 = 11$ cycles/tile (**saves $\approx 27$ PL cycles/tile**).
- **Net PL cycle delta per VGU tile** (`COLLECT + WRITE_C`):
  - `OPT_DMA_PIPE = 0`: $+4 - 75 = -71\text{ cycles/tile}$ ($-0.71\text{ }\mu\text{s/tile}$ at 100 MHz).
  - `OPT_DMA_PIPE = 1`: $+4 - 27 = -23\text{ cycles/tile}$ ($-0.23\text{ }\mu\text{s/tile}$ at 100 MHz).

| Layer | Shape ($M \times N \times K$) | Tiles ($T$) | $Q$ | Raw C Write (B) | VGU C Write (B) | Est. PL Cycle Delta (`PIPE=0` / `PIPE=1`) | Host Raw `T_post` Mean ($\mu\text{s}$, est.) | Est. VGU `T_post` Mean ($\mu\text{s}$, est.) |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `conv1` | $1024 \times 16 \times 27$ | 256 | 1 | 65,536 | 16,384 | $-18,176$ / $-5,888$ cyc ($-181.8$ / $-58.9\text{ }\mu\text{s}$) | 61.882 | ~15–20 |
| `conv2` | $1024 \times 16 \times 144$ | 256 | 3 | 65,536 | 16,384 | $-18,176$ / $-5,888$ cyc ($-181.8$ / $-58.9\text{ }\mu\text{s}$) | 70.084 | ~15–20 |
| `conv3` | $256 \times 32 \times 144$ | 128 | 3 | 32,768 | 8,192 | $-9,088$ / $-2,944$ cyc ($-90.9$ / $-29.4\text{ }\mu\text{s}$) | 37.482 | ~8–10 |
| `conv4` | $256 \times 32 \times 288$ | 128 | 5 | 32,768 | 8,192 | $-9,088$ / $-2,944$ cyc ($-90.9$ / $-29.4\text{ }\mu\text{s}$) | 27.554 | ~8–10 |
| `fc10` | $1 \times 10 \times 2048$ | 2 | 32 | 512 | 512 (raw) | $0$ cyc | 0.164 | 0.164 |
| **Total** | **5 jobs** | **770** | — | **197,120** | **49,664** | **$-54,528$ / $-17,664$ cyc** | **$P = 197.002$** (+0.164 fc10) | **~46–60** |

### 9.2 Alignment with performance targets (`BASELINE.md`)

- Let $P$ be the measured mean sum of the four raw convolution post stages (`conv1.post + conv2.post + conv3.post + conv4.post`), excluding pooling.
- In the host baseline (`host-profile.json`), $P = 61.882 + 70.084 + 37.482 + 27.554 = 197.002\text{ }\mu\text{s}$ (estimate), total mean CPU cost is $350.593\text{ }\mu\text{s}$ (estimate), and mean end-to-end latency is $4,839.610\text{ }\mu\text{s}$ (estimate).
- **Target 1 (CPU cost reduction $\ge 0.50 P$)**:
  - Eliminating the 49,152 per-element 64-bit bias+multiply+round+clamp software evaluations per image and reading 49,152 INT8 bytes instead of 196,608 INT32 bytes reduces convolution `T_post` by an estimated $70\%\text{--}75\%$ ($\approx 135\text{--}150\text{ }\mu\text{s}$ saving on host, and an even larger absolute saving on the 667 MHz Cortex-A9 where uncached DDR3 reads dominate `T_post`), exceeding the $0.50 P$ ($98.501\text{ }\mu\text{s}$ host estimate) threshold. (Per-layer CSR coefficient loading takes $32 \times 3 = 96$ MMIO writes across the 4 convolutions $\approx 3\text{--}5\text{ }\mu\text{s}$ on Cortex-A9, or 0 per-image writes if only reloaded on layer transitions, well within the $0.50 P$ budget.)
- **Target 2 (Mean end-to-end latency reduction $\ge 0.25 P$, and $\text{P95}_V \le \text{P95}_G$)**:
  - Combined CPU `T_post` reduction ($\ge 0.50 P$) plus PL `WRITE_C` DMA reduction ($176.6\text{--}545.3\text{ }\mu\text{s}$ fewer PL write cycles across 768 convolution tiles) exceeds the $0.25 P$ ($49.251\text{ }\mu\text{s}$ host estimate) end-to-end latency reduction target while keeping P95 latency strictly below raw P95.

### 9.3 Incremental FPGA resource and timing estimates (`xc7z020clg484-1` @ 100 MHz)

> **Amended 2026-11-29 (Gate 3b):** the baseline and ceilings below are superseded by [GATE2_DECISIONS.md](../../p3/05_cifar10_vgu/GATE2_DECISIONS.md) Amendment 1 (baseline 15,559 LUT / 12,560 FF / 9 DSP; measured increment +4,377 LUT / +2,855 FF / +0 RAMB36 / +4 DSP accepted).

Reference baseline from [`fpga/zedboard/reports/soc_100mhz/implementation.json`](reports/soc_100mhz/implementation.json) (raw v2 SoC build: `12,744` Slice LUTs, `10,650` Slice Registers, `3` RAMB36E1, `3` DSP48E1, setup WNS `+0.533 ns`, hold WHS `+0.035 ns`) and fixed-coefficient post-processor build ([`reports/cnn_int8_postprocess/v1/hardware/utilization_summary.txt`](../../reports/cnn_int8_postprocess/v1/hardware/utilization_summary.txt): `12,981` LUTs, `10,844` FFs, `3` RAMB36E1, `7` DSP48E1, WNS `+0.225 ns`, WHS `+0.034 ns`):

| Resource | Raw v2 Baseline | Proposed Incremental Ceiling (`BASELINE.md`) | VGU v1 Incremental Estimate | Component Breakdown (Estimate) |
|---|---:|---:|---:|---|
| **Slice LUTs** | 12,744 (23.95%) | +1,000 LUTs | **+650 to +900 LUTs** | Two 63-bit right shifters & rounding/clamp logic (~260 LUTs), 32-ch read/snapshot muxes & `VAL1` range comparator (~280 LUTs), `m_zed_ctrl_csr` address decode (~150 LUTs). |
| **Slice FFs** | 10,650 (10.01%) | +1,500 FFs | **+1,100 to +1,450 FFs** | `m_zed_ctrl_csr` 32-ch storage ($32 \times (32 + 32 + 8) = 2,304$ raw bits, or ~1,150 FFs if shift/M0 MSB constants are trimmed / or 0 FFs if mapped to 1 RAMB36/LUTRAM), 4-stage VGU datapath pipeline (~320 FFs). *Note*: To stay comfortably below the +1,500 FF ceiling after synthesis, the active-job snapshot is held by locking coefficient writes while `busy_o == 1` (or snapshotting only when `vgu_en` is active), avoiding a duplicate 2,304-FF shadow bank. |
| **RAMB36E1** | 3 (2.14%) | +1 RAMB36E1 | **0** (or 1 if table in BRAM) | Coefficient table fits in registers/LUTRAM within the LUT/FF ceilings, leaving +1 RAMB36E1 headroom unused (0 incremental BRAM). |
| **DSP48E1** | 3 (1.36%) | +4 DSP48E1 | **+4 DSP48E1** (total 7) | 2 lanes $\times$ 2 cascaded DSP48E1 per $32 \times 31$-bit unsigned multiplier = 4 DSP48E1 (same 7-DSP total as the routed `cnn_int8_postprocess` build). |
| **Timing (100 MHz)** | WNS `+0.533 ns`, WHS `+0.035 ns` | WNS $\ge 0.0\text{ ns}$, WHS $\ge 0.0\text{ ns}$, DRC = 0 | **WNS $+0.15\text{ to }+0.35\text{ ns}$, WHS $\ge +0.03\text{ ns}$** | 4-stage pipeline separates 33-bit bias add (Stage 1), DSP48E1 multiply (Stage 2), 63-bit barrel shift (Stage 3), and rounding/saturation (Stage 4), keeping all data paths $< 7.5\text{ ns}$. |

---

## 10. Planned verification and checks (for issues #6, #7, #8, #9, #10)

Per project lead policy (`msg_7202be17cb35`, `msg_da35ac9a0213`), all design and evaluation through issue #9 is performed entirely in RTL simulation, host-side models, Vitis/XSCT firmware compilation (no hardware connection), and Vivado batch synthesis/implementation reports; ZedBoard hardware bring-up is deferred strictly to the final step (issue #10). No RTL or firmware simulation/synthesis checks have been executed during this architecture phase (except read-only CSR workbook validation with `CSR_Generation.py`).

### 10.1 Installed EDA tools and simulation/host evaluation methodology

| Tool / Environment | Path / Invocation | Role in #6–#9 (No Hardware / No JTAG) |
|---|---|---|
| **QuestaSim 10.7c** | `C:\questasim64_10.7c\win64` (`vlog`, `vsim -c`) | Cycle-accurate SVA verification (`#6`, `#7`, `#9`) using `fpga/zedboard/sim/questa/questa.do` and `tb_zedboard_npu_subsys.sv` with AXI memory model, random `rvalid`/`wready`/`bvalid` stalls, mid-collect soft reset, and directed/full CIFAR-10 layer vectors. |
| **Verilator (WSL)** | `wsl python3 fpga/zedboard/sim/run_regression.py` | Subsystem RTL regression (`tb_zedboard_npu_subsys.sv`), legacy P4 testbenches, MNIST `676x8x9` legacy parity (`PP-01..PP-05`), and CIFAR-10 layer-by-layer bit-exact golden comparisons against `p3/05_cifar10_vgu/reports/goldens.json`. |
| **Host Reference & Firmware Model** | `python -B p3/05_cifar10_vgu/raw_baseline/build.py host <dir>` and `run.py` | Host C executable (`cifar10_raw_bench`) exercising the exact same tile-packed `VGU-L-07` 64 B/tile layout, software NHWC unpack + max-pool + `im2col`, 17 scalar corner cases, `10x17` partial-tile vector, 100-image diagnostic parity across all 15 tensor boundaries, 1,000-image board-set accuracy (`771/1000`), and host `T_post` / `T_e2e` profile comparison between raw (`G`) and VGU (`V`) modes. |
| **Vitis / XSCT 2025.1** | `C:\Xilinx\2025.1\Vitis\bin\xsct.bat` (`arm-none-eabi-gcc`) | Cross-compile bare-metal Cortex-A9 firmware (`build.py board <dir>`) with `-Wall -Wextra -Werror` and verify ELF symbol table, memory map (`0x0010_0000..0x1FFF_FFFF`), and 64-byte DMA alignment without connecting to hardware. |
| **Vivado 2025.1** | `C:\Xilinx\2025.1\Vivado\bin\vivado.bat -mode batch` | Out-of-context / full SoC synthesis and place-and-route (`fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <fresh_dir>`) to measure exact LUT, FF, RAMB36E1, DSP48E1 utilization and 100 MHz setup/hold slack (`WNS`, `WHS`, `DRC`) in a fresh temporary directory before any board touch. |

### 10.2 Issue-by-issue evaluation plan (#6–#10)

| Issue / Phase | Planned Check (Simulation / Host / Synthesis) | Command | Expected Evidence |
|---|---|---|---|
| **#6 DV Properties** | Independent SVA & scoreboard mapping in QuestaSim (`vsim -c`) and Verilator for `VGU-L-07`, `VGU-Q-05..13`, `VGU-T-03`, `VGU-P-05` (17 scalar cases in `RELU`/`NONE` + `10x17` `RAW -> VGU_RELU -> RAW` sequence + illegal $M0/S/N$ rejection + AXI stalls + mid-collect reset + `DONE`/`IRQ` ordering after final `BVALID`). | `vsim -c -do fpga/zedboard/sim/questa/questa.do` and `wsl python3 fpga/zedboard/sim/run_regression.py` | Every assertion passes with non-zero antecedent cover hits; zero out-of-span DDR writes; Gate 3 review table. |
| **#7 RTL Implementation** | VLSIT RTL rule check, QuestaSim/Verilator compile & lint, RTL code-change metric against task-start snapshot, and optional Vivado batch synthesis resource/timing check in a fresh scratch directory. | `python vlsit_rtl_check.py check fpga/zedboard/rtl/m_cnn_postproc.sv fpga/zedboard/rtl/m_zed_ctrl_csr.sv` and `vsim -c` / `verilator --lint-only` | Zero new VLSIT rule errors on VGU modules; full subsystem compiles and passes SVA; `rtl_change.json` recorded. |
| **#8 Firmware Integration** | Host (`gcc`/`clang`) and ARM Cortex-A9 bare-metal (`arm-none-eabi-gcc` via Vitis/XSCT) builds for CIFAR-10 raw (`G`) and VGU (`V`) modes; buffer allocation, capability probe, and DMA range checks (no hardware connection). | `python -B p3/05_cifar10_vgu/raw_baseline/build.py host <dir>` and `build.py board <dir>` | Both executables compile cleanly with `-Wall -Wextra -Werror`; symbol and DMA buffer checks pass. |
| **#9 Integrated Qualification** | Full QuestaSim + Verilator P4 & ZedBoard subsystem regression + 100-image MNIST legacy parity + 100-image CIFAR-10 diagnostic tensor parity (`15` boundaries) + 1,000-image CIFAR-10 board-set parity (`771/1000`) + host `G` vs. `V` stage timing evaluation. | `vsim -c -do ...`, `wsl python3 fpga/zedboard/sim/run_regression.py`, and `python -B p3/05_cifar10_vgu/raw_baseline/run.py ...` | 0 mismatches across all 15 CIFAR-10 boundaries and 100-image MNIST regression; host `T_post` / `T_e2e` savings verified; Gate 3b review record. |
| **#10 SoC Build & Board Speedup** | Step 1 (no board): Vivado 2025.1 100 MHz routed SoC build (`xc7z020clg484-1`) in a fresh build directory verifying post-route utilization and timing. Step 2 (final step only, after explicit JTAG authorization): ZedBoard paired G/V timing comparison. | `C:\Xilinx\2025.1\Vivado\bin\vivado.bat -mode batch -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <dev_dir>` | Routed WNS $\ge 0$, WHS $\ge 0$, DRC = 0, incremental resources within Section 9.3 ceilings; Gate 4/5 records. |

### 10.3 Gate 2 Approval Record

Gate 2 is **APPROVED as written (option 1)** in [`p3/05_cifar10_vgu/GATE2_DECISIONS.md`](../../p3/05_cifar10_vgu/GATE2_DECISIONS.md), freezing:
1. **D-06 Physical Output Layout (`A-01`)**: Tile-packed 64 B/tile INT8 layout (`VGU-L-07`), unpacked to NHWC in ARM cache during post/pool.
2. **Inline VGU Datapath & Coefficient Storage (`A-02`, `A-03`)**: Two-lane, 4-stage pipelined VGU (`m_cnn_postproc.sv`) with 33-bit bias add, $32 \times 31$-bit unsigned multiplier (4 DSP48E1), programmable shift $S \in [31, 62]$ with exact round-half-away-from-zero, `RELU`/`NONE` saturation, per-lane M/N tail zeroing (`VGU-T-03`), and 32-channel MMIO coefficient tables locked while `BUSY`.
3. **Authoritative CSR Workbook (`A-03`, `A-04`)**: [`fpga/zedboard/spec/zedboard_postproc_csr.xlsx`](spec/zedboard_postproc_csr.xlsx) (`EXT_CTRL[5]=vgu_en`, `EXT_CTRL[6]=vgu_relu`, `vgu_bias[0..31]` @ `0x400`, `vgu_m0[0..31]` @ `0x480`, `vgu_shift[0..31]` @ `0x500`).
4. **Affected Files, Performance/Resource Targets, and Simulation/Host-First Verification Plan (`A-05`)**: Sections 8, 9, and 10 above (with all verification through issue #9 conducted in RTL simulation, host models, offline firmware builds, and batch Vivado synthesis, and ZedBoard hardware bring-up deferred strictly to issue #10).

---

## 11. Legacy Fixed-Coefficient MNIST Post-Processor Record (`PP-01..PP-05`)

*(Preserved verbatim from the 2026-11-27 MNIST fixed-coefficient review so legacy traceability remains intact.)*

### 11.1 Inputs and scope

The user selected fixed MNIST convolution coefficients, the ZedBoard RTL tree
(`fpga/zedboard/rtl`), and an old/new comparison with retained execution logs.
The architectural baseline is the NPU architecture specification `NPU_IP_HAS_v1.0` (kept outside this repository), particularly
sections 5, 6 and appendix D. The trained model source is
`p3/04_trained_workloads/artifacts/cnn.json`. The measured baseline and hashes are in
`reports/cnn_int8_postprocess/baseline.log`. The historical run used 10,000 images.

### 11.2 Functional contract (`PP-01..PP-05`)

| ID | Existing behavior and source | Approved behavior |
|---|---|---|
| PP-01 | Turbo CNN calls GEMM with M=676, N=8, K=9, then runs the output loop on ARM (`sw/zedboard_mnist_app.c`, function `run_cnn_npu_turbo`). | A software-selected job mode enables the fixed transform for this convolution only. Default, MLP, final FC and generic GEMM retain raw INT32. An explicitly requested fused job with another shape is rejected before DMA. Snapshot the mode on the same accepted command as the dimensions, before validation. |
| PP-02 | `sw/zedboard_mnist_app.c`, function `requant_relu_elem`, uses a wide bias sum, nearest rounding with ties away from zero, and saturation. | For each valid channel c, form the mathematical product (acc + bias[c]) × 1697394386, divide by 2^39 with the reference rounding, then clamp to [0,127]. Preserve precision for all INT32 accumulators, including extrema. Derive channel constants from the pinned model. |
| PP-03 | `rtl/npu_collector.sv` scans 32 pairs of INT32 values. `rtl/npu_controller.sv` emits a 256-byte C store and advances the tile address by 256. | Pack one 64-bit little-endian output word per tile row, with channel 0 in the low byte. Transfer eight words and advance the C base by 64 bytes per fused tile. Zero the four padding rows of the last tile. The 85 tiles produce 5,440 bytes of C payload. |
| PP-04 | `rtl/npu_csr.sv` validates the C span before starting. The DMA accepts an aligned byte length. | Validate exactly the chosen layout, including overflow, alignment, permitted memory and overlap. Commit completion after the final successful write response. Clear in-flight packed data on reset/recovery and prevent stale data reaching the next job. |
| PP-05 | The Turbo firmware copies 21,760 bytes of raw convolution output, pools in INT32 and requantizes 1,352 maxima. | Consume the packed bytes, max-pool valid pixels in INT8 and pack the existing FC input. Retain raw INT32 final logits. On an older bitstream, the normal Turbo path remains available. A benchmark explicitly requesting fused hardware must fail clearly if capability probing fails. |

### 11.3 Execution record (`PP-01..PP-05`)

The [evidence directory](../../reports/cnn_int8_postprocess/) contains the historical
reference, the task-start RTL snapshot, the first implementation run and the final build.
The complete [RTL change metric](../../reports/cnn_int8_postprocess/final/rtl_change.json)
recorded 507 added and 32 deleted lines against 1,924 task-start code lines (28.01%).
