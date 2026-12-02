# Phase B2 Affected-File Plan: Direct 3x3 Window Generator (WG)

**Inputs frozen at Gate B (2026-12-01):** [SPEC.md](SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [GATE_B_DECISIONS.md](GATE_B_DECISIONS.md) (B-D1..B-D12 approved), and sheet `WG_B1_PROPOSAL` of `fpga/zedboard/spec/zedboard_postproc_csr.xlsx`.

---

## 1. Affected Files

### 1.1 New RTL Modules
| File | Purpose and Module Boundary |
|---|---|
| `fpga/zedboard/rtl/npu_window_linebuf.sv` | 8-bank distributed-RAM (LUTRAM) line buffer (`B-D2`): 8 banks x 4 row slots x 16 words x 64 bits = 32,768 bits (4 KiB), organized as 8 independent byte-enabled `64 x 8` simple-dual-port distributed RAMs per bank (`(* ram_style = "distributed" *)`). Exposes a registered single shared 64-bit write port with 3-bit bank select (`wbank_i`, `waddr_i`, `wbe_i`, `wdata_i`, eliminating the 8x8 write crossbar to stay well under B-D12 LUT ceilings) and 8 independent bank read addresses (`raddr_i[7:0]`) with a shared 3-bit channel-byte selector (`rbyte_sel_i`) returning 8 selected bytes (`rdata_byte_o[7:0]`). |
| `fpga/zedboard/rtl/npu_window_gen.sv` | Window generator engine (`B-D1..B-D6`, `WG-T/A/F/R`). Owns the logical `READ_A` stage when `wg_en_i == 1`, borrows `npu_axi_dma` for private row refills in ascending row order (`<= 512` B per command, aligned to 8 B), maintains 4-slot valid bits and row tags (`WG-R-02`), scatters incoming 64-bit R beats via a 1-cycle-per-beat streaming fast path (`Cin % 8 == 0`, with 1-stage input beat register) and a 64x64 distributed-RAM command-staging buffer (`cmd_buf`) + 1-bank-per-cycle scatter path for all `Cin % 8 != 0` (`B-D3`), and generates `valid_k` 64-bit Packed-A words into scratchpad A via a 2-stage registered pipeline (`R1`: LUTRAM read + byte select; `R2`: 8-way barrel rotation + spatial/M-tail masking + optional two-pass merge for straddling M-tiles per `B-D5`). Supports single-bank and ping-pong (`ENABLE_PINGPONG`) modes, immediate abort/soft-reset/isolation drain without publishing partial rows (`WG-R-01`), and full state clear on job start / reset / recovery (`WG-R-02`). |

### 1.2 Modified RTL Files
| File | Change Summary |
|---|---|
| `fpga/zedboard/rtl/m_zed_ctrl_csr.sv` | Regenerated verbatim from `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` sheet `WG_B1_PROPOSAL` using `CSR_Generation.py` v3.4 (`--project NPU_ZedBoard --author 'Vinh (user)'`). Adds `zed_ctrl.wg_en` (`0x000[7]`), `wg_geom` (`0x600`: `w[7:0]`, `h[15:8]`, `cin[23:16]`, `pad[24]`), `wg_cap` (`0x604`: `version[7:0]` RO), and `wg_sts` (`0x608`: `reason[1:0]` RO). No hand edits. |
| `fpga/zedboard/rtl/zedboard_npu_subsys.sv` | Extend `ctrl_sel` to decode only the three aligned extension words `12'h600`, `12'h604`, `12'h608` in addition to `12'h000` and `12'h400..12'h57C` (`WG-I-01`). Leave `ctrl_busy_lock` scoped strictly to VGU coefficient tables (`12'h400..12'h57C`) so `wg_geom` and `zed_ctrl` remain stageable for the next job while BUSY (`WG-I-02`). Tie `i_wg_cap_version = 8'h01` (`WG-I-01`). Wire `o_zed_ctrl_wg_en`, `o_wg_geom_*`, and `i_wg_sts_reason` through `npu_platform_wrapper`. Existing `LAST_TOTAL`, `LAST_RD`, `LAST_OVERLAP` counters already credit physical HP0 activity (`rd_pend_w`) vs total clocks (`WG-C-03`). |
| `fpga/zedboard/rtl/npu_platform_wrapper.sv` | Thread `wg_en_i`, `wg_w_i`, `wg_h_i`, `wg_cin_i`, `wg_pad_i` (with default `0` for backward compatibility) and `wg_sts_reason_o` between `zedboard_npu_subsys` and `npu_top`. |
| `fpga/zedboard/rtl/npu_csr.sv` | Atomically snapshot `wg_en_i`, `wg_w_i`, `wg_h_i`, `wg_cin_i`, `wg_pad_i` on accepted `START` (`WG-I-02`), clearing `wg_sts_reason_o` on accepted `START`, hard/soft reset, and recovery. Add WG-only registered validation stages (`VAL_WG1 -> VAL_WG2 -> VAL1 -> VAL2`, `B-D10`) only when `wg_en_i == 1`, keeping the bypass (`wg_en_i == 0`) path strictly `IDLE -> VAL1 -> VAL2` with identical cycle count and zero added combinational depth in `VAL2`. Evaluate widened `Hout = H + 2P - 2`, `Wout = W + 2P - 2`, `ceil(W/8) * ceil(Cin/8) <= 16`, `M == Hout * Wout`, `K == 9 * Cin`, prioritized `wg_sts.reason` (`1` zero/narrow, `2` row capacity, `3` M/K mismatch, `0` clear for non-geometry errors per `B-D7` / `WG-V-02`), `wg_row_bytes_o = W * Cin`, and rounded compact A last offset `round_up(H * W * Cin, 8) - 1` (`WG-V-01`). Preserve `ERROR_CODE` priority (`1, 2, 3, 4, 9`) and `a_broadcast` independence in WG mode (`WG-C-01`). |
| `fpga/zedboard/rtl/npu_controller.sv` | Export `m_tile_o[7:0]` (`m_tile_q[7:0]`), accept `wg_en_i` and separate `read_a_ready_i` / `read_a_done_i` / `read_a_ok_i` / `read_a_quiesced_i` (default-tied or muxed in `npu_top` so legacy `READ_A` behavior is unchanged when `wg_en_i == 0`). Suppress direct `dma_cmd_valid_o` on `kind_o == 3'd0` when `wg_en_i == 1` while keeping `stage_valid_o`, `stage_accept_o`, `index_o`, `action_count`, `wr_bank_o`, `rd_bank_o`, and `bg_busy_o` 100% compatible (`WG-C-03`, `B-D6`). |
| `fpga/zedboard/rtl/npu_top.sv` | Instantiate `npu_window_gen` (which contains `npu_window_linebuf`). Multiplex `npu_axi_dma` command/done handshakes exclusively between `npu_window_gen` (when `csr_wg_en && mon_kind_o == 3'd0`) and `npu_controller` (`READ_B`, `WRITE_C`, legacy `READ_A`). Maintain a registered 2-bit DMA destination tag (`DEST_LEGACY_A`, `DEST_B`, `DEST_WG_ROW`) latched on DMA command acceptance so row refill beats route exclusively to `npu_window_gen` and never to `a_ram`/`b_ram` (`WG-F-02`). Select `a_ram` write port between `npu_window_gen`'s registered write stream (`csr_wg_en == 1`) and legacy `npu_axi_dma` (`csr_wg_en == 0`). Set `a_valid_q[wr_bank]` on logical `READ_A` completion (`wg_done` in WG mode, `dma_done` in legacy mode, `WG-A-04`). Export non-intrusive monitor wires (`mon_wg_en_o`, `mon_wg_row_dma_o`, `mon_wg_sts_reason_o`) with default-0 inputs for P4 `simulator.cpp` compatibility. |

### 1.3 Build and Simulation Filelists
| File | Change Summary |
|---|---|
| `fpga/zedboard/scripts/build_zedboard_soc.tcl` | Add `npu_window_linebuf.sv` and `npu_window_gen.sv` to `rtl_sv`. |
| `fpga/zedboard/scripts/ooc_compare.tcl` | Add `npu_window_linebuf.sv` and `npu_window_gen.sv` to the OOC filelist. |
| `fpga/zedboard/sim/run_regression.py` | Add `npu_window_linebuf.sv` and `npu_window_gen.sv` to `rtl_core` for P4 `npu_top` compilation (`subsys_tb`, `questa.do`, `vp/CMakeLists.txt`, and `layer_cosim.py` glob `fpga/zedboard/rtl/*.sv` automatically). |

### 1.4 Firmware and Qualification Tooling
| File | Change Summary |
|---|---|
| `fpga/zedboard/sw/zedboard_npu_driver.h` | Define `ZB_EXT_WG_EN` (`0x80`), `ZB_EXT_WG_GEOM` (`0x600`), `ZB_EXT_WG_CAP` (`0x604`), `ZB_EXT_WG_STS` (`0x608`), `ZB_WG_CAP_V1` (`1`), geometry pack helper, and driver APIs (`zb_npu_has_wg`, `zb_npu_wg_version`, `zb_npu_set_wg_geom`, `zb_npu_read_wg_geom`, `zb_npu_read_wg_status`, plus host `zb_host_set_wg_present`). |
| `fpga/zedboard/sw/zedboard_npu_driver.c` | Implement idle enable-bit probe before reading `wg_cap` with save/restore of existing extension bits (`B-D9`, `WG-I-01`, `WG-S-01`); implement `wg_geom` field-range check, write + readback + barrier (`WG-V-02`, `WG-S-02`); extend `zb_npu_set_ext` to preserve `ZB_EXT_WG_EN` when capable; add host-emulation support (`ZEDBOARD_HOST_EMULATION`) implementing full `WG-T/A/V` semantics and `ZB_HOST_NO_WG=1` toggle. |
| `p3/05_cifar10_vgu/raw_baseline/baseline.c` | Add selectable WG dispatch (`WG_OFF=0` / `WG_ON=8` in control word bit 3; optional host CLI arg `wg_off`/`wg_on`) orthogonal to `MODE_RAW`/`MODE_VGU` and `DMA_AUTO`/`DMA_OFF`/`DMA_ON` (`B-D11`). Stage compact dense NHWC inputs into uncached `ZB_DMA_A_BUF` with zeroed rounded suffix and barrier under `t->prep` (`B-D8`, `WG-S-02`); validate geometry in software (`WG-S-01`); program and read back `wg_geom` and `EXT_CTRL` before `START`; disable `ZB_EXT_WG_EN` before `fc10` and restore options after inference; fail with explicit status `ST_NO_WG` if WG is requested on hardware without capability. Preserve 100% backward compatibility when WG is off. |
| `p3/05_cifar10_vgu/raw_baseline/run.py` | Add optional `--wg off|on` (default `off`) support for header/mode readback verification and host/board control-word assembly without altering default behavior. |

### 1.5 Reports and Self-Checks
| File | Purpose |
|---|---|
| `p3/08_window_gen/B2_PLAN.md` | This affected-file plan (first commit). |
| `p3/08_window_gen/reports/B2_RESULTS.md` | Final B2 evidence report: lint/compile, unit handshake & scratch arbitration smoke tests (single-bank and ping-pong), WG Packed-A byte-exactness against `golden.py` on CIFAR layers, existing regressions with WG disabled (Questa + Verilator + CIFAR VGU qual + MNIST), firmware host + ARM build checks, and fresh Vivado 2025.1 100 MHz full-SoC utilization/timing/RAM-inference/DRC results against B-D12 ceilings. |

---

## 2. How Bypass / Shipping Behavior Stays Bit-Exact When WG Is Disabled (`WG-C-01`)

1. **Reset default**: `m_zed_ctrl_csr` resets `zed_ctrl.wg_en` to `1'b0` and `wg_geom` to `32'd0`.
2. **Validation path (`B-D10`)**: When `wg_en_i == 1'b0` at `START`, `npu_csr` transitions directly `IDLE -> VAL1 -> VAL2 -> BUSY/ERROR/QUIESCE` in the exact same 2 validation cycles as baseline, ignoring all staged `wg_geom` fields, keeping `wg_sts.reason == 2'd0`, and adding zero combinational logic to `VAL2`.
3. **Stage and DMA path**: When `csr_wg_en == 1'b0`, `npu_window_gen` remains idle (`wg_dma_sel == 1'b0`), `npu_controller` drives `npu_axi_dma` directly on `READ_A`/`READ_B`/`WRITE_C`, `a_ram` receives `npu_axi_dma` beats directly, and `a_valid_q` sets on `dma_done` identically to the shipping VGU baseline.
4. **AXI4-Lite decode**: Only the three aligned words `0x2600`, `0x2604`, `0x2608` are newly decoded; all previously unmapped addresses continue to return `SLVERR`, and all existing registers (`0x0000..0x0060`, `0x1000..0x10FF`, `0x2000..0x2038`, `0x2100..0x21FF`, `0x2400..0x257C`) keep identical addresses, masks, and timing.
5. **Firmware default**: `baseline.c` defaults to `WG_OFF` (bit 3 = 0), leaving `h.caps`, `h.options`, `h.job_ext`, Packed-A layout, and `test_dma_policy.py` behavior unchanged unless WG is explicitly selected.

---

## 3. Interface Compliance and Open Deviations

Zero deviations from `SPEC.md` or `WG_B1_PROPOSAL` at the external subsystem/CSR/HP0/core interface: `m_zed_ctrl_csr.sv` is regenerated verbatim from sheet `WG_B1_PROPOSAL`, and all register addresses, bit positions, reset values, error codes, `wg_sts.reason` priorities, HP0 row-fetch bounds, and Packed-A byte layouts match `SPEC.md` exactly for independent B3 binding.

Two purely internal microarchitectural refinements were made to close 100 MHz timing and meet B-D12 resource ceilings:
1. **Shared single line-buffer write port (`npu_window_linebuf`)**: Instead of an 8-bank parallel write crossbar (which added ~4,032 LUTs in initial Vivado synthesis), `npu_window_linebuf` uses a single registered 64-bit write port with 3-bit bank select while preserving 8 independent read banks. Fast-path streaming (`1 beat/cycle`) handles all `Cin % 8 == 0` layers (CIFAR `conv2`/`conv3`/`conv4`), while all `Cin % 8 != 0` layers (including `Cin < 8` such as CIFAR `conv1` with `Cin = 3`) use the existing 64x64 distributed-RAM command staging buffer (`cmd_buf`) and 1-bank-per-cycle scatter. Observable `SPEC.md` behavior is identical; the only cycle-model difference relative to `ARCHITECTURE.md` is +1,628 PL cycles (+16.3 us at 100 MHz, ~0.11% of a CIFAR image) on `conv1` (`Cin = 3`). Recorded as an informational OPEN note in `p3/08_window_gen/reports/B2_RESULTS.md`.
2. **Registered `u_zed_ctrl` request stage (`ctrl_req_q` in `zedboard_npu_subsys.sv`)**: Adds 1 wait-state cycle to AXI4-Lite accesses targeting `0x2000`, `0x2400..0x257C`, and `0x2600..0x2608` to cut the `u_axil_bridge/addr_q -> u_zed_ctrl` register-enable timing path. Fully AXI4-Lite compliant with zero ABI or software change.
