# Gate B (window generator) — open decisions

Status: **PENDING**. Nothing here is approved. This is a partial B1 record. The golden model
and its proof are complete. SPEC.md, the architecture/cycle model, the verification plan and
the CSR workbook proposal are **not written yet**.

## Evidence so far

`golden.py` builds the scratchpad-A operand in two independent ways. `reference_span()` follows
the VGU-L-02/L-06 definition. `generate()` follows the proposed hardware algorithm: aligned row
fetches of at most 512 B, an 8-bank line buffer (bank = column mod 8), 4 row slots, and
one 64-bit word per pass in controller order. `check_golden.py` compiles the unmodified
firmware `pack_input()` (baseline.c) and the MNIST firmware paths into host harnesses. It then
compares the bytes ([reports/golden_summary.json](reports/golden_summary.json)):

- CIFAR conv1..conv4, 100 frozen diagnostic images each (inputs pinned by goldens.json): firmware
  span, reference and generator are byte-identical on the whole span. The guard after the span
  is untouched, and every GEN-stage stream matches.
- MNIST 28x28x1 valid convolution, 100 built-in images: the generator matches the std path on the
  whole span. It also matches the turbo (production) path on every consumed word. The turbo path
  leaves words 9..63 of each tile unwritten. The array never reads them (valid_k = 9).
- 60 seeded generic shapes (M/K tails, straddling tiles, valid padding, non-square shapes)
  pass. Out-of-limit shapes are rejected.
- Ad-hoc mutation controls (kh/kw swap, padding off by one, K order, M-tail mask, 3 slots)
  were detected where they change semantics. Three slots suffice without straddles (CIFAR). The
  valid MNIST convolution needs 4.

## Open decisions (recommendation first)

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| B-D1 | Input fetch path | (a) new controller ROW stage that reuses `npu_axi_dma`/HP0; it is serial but needs no new AXI master. (b) A separate read master on HP1. | (a). CIFAR fetch is 31,744 B (96 commands), estimated ~5k–12k cycles per image. |
| B-D2 | Line buffer | (a) LUTRAM: 8 banks x 64 words x 64 b (4 KiB), row store ceil(W/8)*ceil(Cin/8) <= 16 words, ~0.7k LUT, 0 BRAM. (b) BRAM banks: larger rows, +4..8 RAMB36. | (a) |
| B-D3 | Cin support | (a) Cin <= 8 or Cin % 8 == 0. (b) Any Cin with 2-cycle writes. | (a). It covers CIFAR (3/16/32) and MNIST (1). |
| B-D4 | Shape limits | 3x3, stride 1, dilation 1, pad 0 or 1, Wout >= 8, H/W/Cin <= 255, M <= 1024, K <= 4096 | As listed |
| B-D5 | Straddling tiles (Wout % 8 != 0) | 2 read passes per word, or a wider crossbar | 2 passes (MNIST: 19 of 85 tiles) |
| B-D6 | ACTION_COUNT | ROW stages are not counted, so the count formula and the SVA index+1==count stay unchanged | Not counted |
| B-D7 | Reject reporting | Reuse ERROR_CODE 1 plus a WG status register, or a new code 10 | Reuse 1 |
| B-D8 | Firmware staging of layer inputs into the DMA window | Explicit copy (~101 us/image, A1 estimate) or producers write directly into the window | Decide in SPEC; count it in T_prep |
| B-D9 | CSR | EXT_CTRL bit 7 `wg_en`; `wg_geom` at 0x600 (W[7:0], H[15:8], Cin[23:16], pad[24]); RO cap/status at 0x604/0x608; subsys decode extended | Proposal is still to be entered in the workbook and checked with CSR_Generation.py. The current workbook regenerates `m_zed_ctrl_csr.sv` identically. |
| B-D10 | Validation timing | The tensor span and the M == Hout*Wout / K == 9*Cin checks go in an extra VAL stage, away from the +0.012 ns A-range path | Extra stage |

## Decision log

| Date | Decision | By |
|---|---|---|
| — | none | — |
