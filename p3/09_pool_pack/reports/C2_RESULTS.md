# C2 results: pool/pack RTL, CSR and firmware

Branch `Nguyenthanhfvinh/up-c2-rtl`. Final RTL commit: `4da1d20`. Firmware: `b60ff17`. SPEC clarifications e130f5a and d79c4fe are merged. [Plan](../C2_PLAN.md)

## 1. Status

| Item | Status |
|---|---|
| CSR sheet and generated SV | PASS |
| RTL, pk_en = 1 simulation | PASS (final RTL) |
| Regressions with pk_en = 0 | PASS (final RTL) |
| Firmware builds and host checks | PASS |
| Vivado full SoC, final RTL `4da1d20` | PASS, C-D11 met |

## 2. CSR

Sheet `PK_C1_PROPOSAL` was added to the workbook; the ZED_CTRL and WG_B1_PROPOSAL worksheet parts are byte-identical to the base. The generator (v3.4, commit 0369bf8 on its local `fix-debug-json` branch, SHA-256 `b99adbd6...`) was run unmodified. Strict JSON parsing passed for the debug manifests of all three sheets. The regenerated WG sheet differs from the shipped SV only in its date. Standalone Verilator lint of the new SV: exit 0.

## 3. Simulation on the final RTL

The bench (kept out of the repository) runs jobs through `zedboard_npu_subsys_v`. It checks AW geometry, 4 KiB split, command order, WSTRB, WLAST, payload stability, the write byte count, the span plus guard, the action count, and the output bytes against `golden.py` and frozen pool tensors. All RTL SVA were active.

| Run | Jobs | Byte-exact outputs | Rejects / aborts / errors |
|---|---:|---:|---|
| Verilator ideal, 100 images, up to 84 shapes | 692 | 622 / 622 | 70 pass |
| Verilator randomized stall, 10 images, up to 84 shapes | 242 | 172 / 172 | 70 pass |
| Questa 10.7c randomized stall, 1 image, up to 18 shapes | 131 | 61 / 61 | 70 pass, 0 errors |

The shapes are locally seeded, not the 84 listed in `golden_summary.json`. They include all edges of PK-T-03, straddling rows, M tails, N = 8..32, RELU and NONE, C at page offset 0xFF8, WG and Packed-A, both DMA option settings. The 70 other jobs are 47 rejections (every PK reason alone and in priority combinations, mixed address faults, inherited code-1 faults with and without a PK reason), 11 soft resets, 9 isolations (some with AW, W or B frozen) and 3 BRESP errors. Each reset, isolation and BRESP job is followed by a good job at the same C base. Register checks cover reset values, masks, partial-write rejection, RO fields and SLVERR at 0x270C..0x273C. Two jobs rewrite staging and issue a busy START while active.

CIFAR cycles and HP0 bytes, image 0, VGU + WG:

| Job | C off, ideal / stall clocks | C on, ideal / stall clocks | C bytes off / on | DMA-write clocks off / on (ideal) |
|---|---|---|---|---|
| conv2, D2 on | 119,776 / 134,943 | 115,904 / 129,261 | 16,384 / 4,096 | 2,560 / 576 |
| conv4, D2 on | 97,776 / 113,129 | 95,840 / 110,300 | 8,192 / 2,048 | 1,280 / 288 |
| conv2, D2 off | 132,864 / 190,228 | 126,368 / 182,114 | 16,384 / 4,096 | 2,560 / 576 |
| conv4, D2 off | 108,672 / 155,229 | 105,424 / 151,065 | 8,192 / 2,048 | 1,280 / 288 |

HP0 saving is 18,432 B/image, as required. The ideal C-off clocks equal the B2 report exactly. (Cycle rows were captured on `442ebfb`; the later change affects only the idle-phase clear of captured geometry.)

pk_en = 0 suites on the final RTL:

| Suite | Result |
|---|---|
| Questa subsystem + SVA + X-check | PASS, SVA_TOTAL 191, SVA_FAILS 0, 0 X/Z events over 702,058 cycles |
| Verilator full regression, including MNIST | PASS (exit 0) |
| CIFAR VGU qualification, Questa, D2 on | PASS 58/58 jobs, VGU 40/40, logits 10/10, argmax 10/10 |
| Legacy MNIST `verify_trained.py --check` | PASS (software only) |

## 4. Firmware

Host and ARM builds of the benchmark and self-test compile with -Werror. Self-test: 82/0. `run.py` host passes (100 diagnostic images, 1,000 logits/predictions, 771 correct) were byte-exact for WG on and off, each with C off and C on, plus raw with WG on and C on with WG off/D2 on. EXT_CTRL words with C on: 0xec, 0x1ec, 0xec, 0x1ec, 0x0c. `ZB_HOST_NO_PK=1` with C requested exits 18; without the request it runs. Raw mode with C is refused (status 2). `test_dma_policy.py`: PASS.

## 5. Implementation (Vivado 2025.1, 100 MHz)

One complete run of `build_zedboard_soc.tcl` from a fresh output directory on the final RTL. Bitstream and XSA stay out of git.

| Metric | Routed B2 | C2 final | Delta | C-D11 |
|---|---:|---:|---:|---|
| Slice LUT | 22,182 | 22,999 | +817 | <= +1,000 met |
| Slice FF | 16,267 | 16,640 | +373 | <= +700 met |
| RAMB36 | 3 | 4 | +1 | <= +1 met |
| DSP | 14 | 14 | 0 | <= +1 met |
| WNS / WHS | +0.124 / +0.065 ns | +0.170 / +0.024 ns | | >= 0 met (0 of 54,236 endpoints failing) |
| DRC errors / latches / routing errors | 0 / 0 / - | 0 / 0 / 0 | | met |

* No post-route `phys_opt` was needed. Hierarchy: `npu_pool_pack` 300 LUT, 318 FF, 1 RAMB36; `npu_csr` 2,239 LUT, 1,094 FF.
* Row buffer inference: one RAMB36, 512 x 64 simple dual port. The routed checkpoint of the earlier build confirmed RAMB36E1, SDP, 72-bit ports, DOA_REG = 0.
* Worst setup path: `csr/a_sum_v2_q` to `csr/cfg_q` clock enable, +0.170 ns (existing VAL2 path). Worst PK endpoint in the routed path list: `csr/pk_sts_reason_o` clock enable, +0.196 ns, next to the existing `wg_sts` one at the same slack.
* Earlier build of `442ebfb`: +878 LUT, +393 FF, +1 RAMB36, 0 DSP, WNS +0.044 ns, but only after post-route `phys_opt` recovered -0.253 ns. One near-critical path (+0.053 ns) ended on the captured-geometry clock enable; `4da1d20` moves that clear to the registered idle phase. Dedicated endpoint queries on that build: collector to `hmax_q` +0.272 ns, bypass `a_o` to `phase_q` +1.301 ns, VAL2 to `phase_q` +1.170 ns, into `c_sum_v2_q` +2.588 ns.
* Several attempts failed in block design with changing "couldn't read file" errors on installed Vivado files while the host had 1.2-1.7 GB of free memory. They are discarded; only complete runs are reported. The same endpoint query on the final checkpoint was stopped by the host for low memory and is NOT_RUN.

## 6. Incident

Between 11:26 and 11:28 on 2026-12-02 a process-name-wide kill of the Questa kernel was issued while stopping a hung local run. It probably terminated Questa kernels of unrelated runs on the same host. It was reported at once and reruns of runs overlapping 11:25-11:29 were requested by the coordinator. The overlapping local run was discarded; every Questa result above was produced outside that window.

## 7. OPEN and NOT_RUN

1. Dedicated bypass and PK endpoint query on the final routed checkpoint: NOT_RUN (the routed summary and path list above are from the final build).
2. Board runs, A2 and PK-P-01: NOT_RUN, not authorized. Independent C3: not part of C2.
3. `ENABLE_PINGPONG = 0` with PK: NOT_RUN. BRESP, soft reset and isolation were directed, not exhaustive.
4. Plan notes O1, O4, O5 and O6 for review (no RAMB output register; WRITE_C monitor values; copy timer charging; diagnostic record layout). O2 and O3 are confirmed by d79c4fe. With both WG and PK geometry bad, each status latches its own reason (tested).
5. `golden_summary.json` keeps the old reject labels; nothing here cites them.
6. The shared `npu_csr` validation states VAL_WG1/VAL_WG2 are reused by PK jobs; WG behavior and bypass cycle counts are unchanged.
