# VGU v1 integrated qualification (issue #9)

Tracker: issue #1. Frozen inputs: [SPEC.md](../SPEC.md) v1.0 (Gate 1),
[GATE2_DECISIONS.md](../GATE2_DECISIONS.md) A-01..A-05 (Gate 2), the issue #3 goldens
([goldens.json](goldens.json), [directed.json](../artifacts/directed.json)) and the issue #4
raw baseline. Integrated tree: issue #7 RTL + issue #6 DV + issue #8 firmware + issue #5
architecture, merged without conflicts. Every run below used a fresh output directory on
2026-11-29. No board, JTAG or hardware manager was used.

Evidence files are in [qual_evidence/](qual_evidence/). Large tool outputs (wave databases,
Vivado projects, per-job C spans) stay outside git; their locations and digests are listed.

## 1. Summary

| Area | Result |
|---|---|
| Gate 3b: VGU properties bound to the live RTL | **PASS.** `u_vgu_col_props` observes the subsystem `npu_collector`, `u_vgu_bus_props` the real HP0 write channel and IRQ. Reference-driven stimulus removed. |
| QuestaSim subsystem regression (`questa.do`) | **PASS.** See section 3 for SVA, cover-directive and X/Z totals. |
| Verilator regression (`run_regression.py`) | **PASS** after the Gate 3b TB change (it failed to compile before, finding F-02). |
| Randomized Gate 3b stream, 5 seeds | **PASS** on every seed, 60 accepted and 9 rejected jobs per seed. |
| RTL mutation sweep (8 mutants) | New suite kills **8/8**. The previous reference-driven suite killed only 2/8. |
| CIFAR-10 layer co-simulation, 100 diagnostic images | **PASS.** All 400 VGU conv spans, 400 raw conv spans and 100 fc10 jobs byte-exact, logits and argmax 100/100. |
| Firmware (#8) host emulation vs RTL | **PASS.** Same job geometry and mode bits for all five layers. Same SHA-256 for the packed spans of all 100 images in all four VGU layers. |
| Firmware host flow (#8) rerun | **PASS.** Raw and VGU modes, 15 boundaries, 771/1000 in both modes, 82/82 self-test checks. |
| PL cycles per tile | Reproduces issue #7 exactly: −50 cycles/tile with DMA_PIPE, −96 without. |
| MNIST legacy | **PASS** after fix F-04 (`verify_trained.py --check`). 99/100 MLP, 97/100 CNN, unchanged. |
| Vivado 2025.1, 100 MHz, post-route | Timing met (WNS +0.012 ns, WHS +0.024 ns), DRC 0, bitstream written. RAMB36 +0 and DSP +4 are within the ceilings. **LUT +4,377 and FF +2,855 exceed** the +1,000 / +1,500 ceilings (F-07). |

## 2. Gate 3b: what changed in the testbench

Gate 3a approved the issue #6 property modules with one condition
([GATE3_DECISIONS.md](../GATE3_DECISIONS.md)): the VGU checks were driven by
`vgu_drive_collector_tile` and `vgu_run_job_scoreboard`, which put reference values on the
property inputs and in the DDR model. Commit `ec1f030` changes
[zedboard_subsys_tb.sv](../../../fpga/zedboard/sim/zedboard_subsys_tb.sv) as follows. The
property modules in [cnn_postproc_properties.sv](../../../fpga/zedboard/sim/cnn_postproc_properties.sv)
are unchanged.

- **Removed:** `vgu_drive_collector_tile`, `vgu_run_job_scoreboard` and every check that
  compared `vgu_reference` with itself. They are no longer part of any pass criterion.
- **`u_vgu_col_props`** connects to `dut.u_impl.u_npu_wrapper.core.collector`
  (`start_i`, `ready_o`, `done_o`, `done_ready_i`, `vgu_en_i`, `vgu_relu_i`, `rows_i`,
  `cols_i`, `n_tile_i`, `we_o`, `addr_o`, `data_o`, `words_o`, `sync_clear_i`). `start`,
  `we`, `done` and `sync_clear` are gated to the VGU qualification jobs, so legacy MNIST
  fused jobs are not judged against VGU rules. When the live collector starts a tile, the
  expected rows are computed from three sources only: the testbench INT8 GEMM of the A/B
  it wrote, the coefficients it wrote over AXI4-Lite, and `vgu_reference`. No DUT output
  feeds an expectation.
- **`u_vgu_bus_props`** connects to `m_axi_dma_aw*/w*/b*` and `irq_o`. The testbench supplies
  only `job_active`, mode, C base, tile count and the `rejected` window.
- **`u_vgu_unit_props`** (new instance of the same module) checks a second `npu_collector`
  driven directly with INT32 accumulators. It covers values an INT8 GEMM cannot produce
  (−2^31, 2^31−1), `done_ready` backpressure and `sync_clear` mid-scan.
- **Stimulus.** Every subsystem job goes through AXI4-Lite and HP0. Each one compares the
  whole C span, padded lanes included, against the testbench reference and checks 64-byte
  guard bands on both sides. The table below lists the sections.

| Section | Content | Independent expected values |
|---|---|---|
| Unit collector | 17 scalars × 32 slots × NONE/RELU, 24 random INT32 M/N-tail tiles with slots ≥ N poisoned, raw bypass, `done_ready` held low 7 and 3 cycles, `sync_clear` at `words==3` | directed.json scalar expectations + `vgu_reference` |
| Directed 10×17 | RAW → VGU_RELU → RAW (identity A, K=10, slots 17..31 poisoned). The VGU job runs with RD_LAT=20, random stalls and a coefficient write while BUSY. | `packed_hex` bytes of directed.json |
| Channel order | N=32, M=13, y = r + c (RELU) and r + c − 16 (NONE) | closed form |
| Scalars | 17 cases as one M=1, N=17 job, with acc + bias split into a GEMM part and an INT32 bias | directed.json |
| VGU-Q-13 / A-04 | M0 = 2^30−1, 2^31, 0. S = 30, 63. N = 33. CNN_INT8 + VGU_EN. Bad slot active (N=21). A legal job follows, with the bad slot inactive (N=4). | STATUS=4, ERROR_CODE=1, zero C writes |
| Driver MMIO contract | `zb_npu_init` probe (0x7C reads back 0x7C), `zb_npu_set_ext` readbacks, init recovery (IRQ_STATUS=3, REJECT_STATUS=1, SOFT_RESET, poll IDLE) from ERROR and from DONE | zedboard_npu_driver.c board path |
| Multi-K | 16×32×288 (Q=5) for five option sets, plus 9×17×300, with RD_LAT=20 and random stalls | testbench GEMM |
| Abort | SOFT_RESET while tile 3 of a 32×32 VGU job is in the collector, then a clean job | IDLE(16), collector cleared, next job exact |
| Randomized | 32 jobs: M 1..40, N 1..32, K 1..300, RAW/VGU, RELU/NONE, five option sets, RD_LAT 1..24, stalls, BUSY lock probes (`+VGU_SEED`) | testbench GEMM |
| Paired cycles | 8×16×64, 64×16×27 and 16×32×288, raw vs VGU, opts 0x5 and 0xD | performance counters |

`check_hits()` must report non-zero antecedents on all three property instances. For the
seed-default QuestaSim run the live collector saw 295 VGU and 142 raw tile starts, 2,360
packed row writes, all four N tiles (912/704/440/304 row writes), 310 M-tail and 496 N-tail
row writes, and one SOFT_RESET clear followed by eight post-clear writes. On HP0 it saw 292
VGU and 284 raw bursts, 61 AW and 1,024 W stall cycles, 2,748 rejected-window cycles with no
write, and 14 RAW→VGU and 13 VGU→RAW transitions.

### 2.1 Mutation evidence

Eight single-line RTL mutants were built in scratch copies of `fpga/zedboard/rtl` and run with
both testbenches ([mutation.txt](qual_evidence/mutation.txt)).

| Mutant | Gate 3b suite | Previous #6 suite |
|---|---|---|
| M1 collector ignores `n_tile` | killed (`a_vgu_math`, live collector) | survived |
| M2 floor instead of round-half-away | killed (legacy `PP-02` first) | killed (legacy `PP-02`) |
| M3 no N-tail column padding | killed (`a_vgu_col_pad`, live collector) | survived |
| M4 no S ≤ 62 check in VAL1 | killed (S=63 not rejected) | survived |
| M5 `VGU_RELU` ignored | killed (`a_vgu_math`, unit collector) | survived |
| M6 no coefficient lock while BUSY | killed (`a_vgu_math`, live collector) | survived |
| M7 SOFT_RESET does not clear the collector | killed (abort check) | survived |
| M8 no M-tail row padding | killed (legacy fused check first) | killed (legacy fused check) |

The previous suite caught only M2 and M8, through the unchanged MNIST checks that share the
datapath. This confirms the Gate 3a condition. Its VGU checks could not fail on a DUT bug.

## 3. Subsystem regression (QuestaSim 10.7c)

```sh
cd fpga/zedboard/sim/questa
ZB_SIM_OUT=<fresh dir> vsim -c -do questa.do
# extra seeds (same compiled library)
vsim -c -voptargs=+acc work.zedboard_subsys_tb work.zedboard_xcheck +VGU_SEED=<hex> -do "run -all; quit -f"
```

Final run on the committed tree ([questa_final.txt](qual_evidence/questa_final.txt)):

| Item | Result |
|---|---|
| Testbench self-check | `PASS zedboard_subsys_tb` (legacy suite + Gate 3b suite), exit code 0 |
| SVA (assertion directives) | `SVA_TOTAL=177`, `SVA_FAILS=0`. The count was 156 on the #7 tree and 170 on the merged tree before Gate 3b. The new instance `u_vgu_unit_props` adds 7. |
| Cover directives | `COVER_TOTAL=45`, 43 hit. All 34 VGU covers on the three property instances are hit. The two never hit are legacy P4 covers (O-01). |
| `check_hits()` | non-zero on every antecedent of `u_vgu_col_props`, `u_vgu_bus_props`, `u_vgu_unit_props` and `pp_bus` |
| X/Z monitor | `XCHECK PASS: 0 X/Z events over 658,974 checked cycles` |
| Gate 3b jobs | 60 accepted (44 VGU, 16 RAW, 55,040 C bytes compared), 9 rejected |

Four more seeds (`00000001`, `5eed0002`, `c0ffee03`, `1234abcd`) all pass, with 41-49 VGU
and 11-19 RAW jobs per seed ([questa_seeds.txt](qual_evidence/questa_seeds.txt)). Each
simulator's stream is deterministic for a given seed. QuestaSim and Verilator draw different
mixes from the same default seed (44/16 vs 43/17). The cause was not investigated, because
every job is checked against its own reference whatever its shape.

## 4. Verilator regression (5.032, WSL)

```sh
ZB_SIM_OUT=<fresh dir> python3 fpga/zedboard/sim/run_regression.py
```

Final run ([verilator_final.txt](qual_evidence/verilator_final.txt),
[verilator_verification.json](qual_evidence/verilator_verification.json)), exit code 0,
with inputs unchanged during the run:

- P4 core RTL + SVA: 20 golden GEMM vectors, 21 CSR request cases, 9 directed groups, plus
  the VAL1/VAL2 isolation and error-priority script.
- ZedBoard subsystem testbench with the Gate 3b suite: `PASS zedboard_subsys_tb`, 60 accepted
  and 9 rejected VGU-suite jobs.
- 100-image MNIST C parity: MLP 99/100, CNN 97/100, 0 bit-exact mismatches.
- Tensor Move Engine host operator check: PASS.

Before this issue the same command failed on the merged tree (F-02). On the #7 tree alone it
passed ([before_gate3b.txt](qual_evidence/before_gate3b.txt)), but that tree has no VGU test.

## 5. CIFAR-10 layer co-simulation (multi-layer VGU and raw GEMM paths)

```sh
python -B p3/05_cifar10_vgu/verify.py <cifar-10-python.tar.gz> --out <REF>   # digests match goldens.json
python -B p3/05_cifar10_vgu/qual/layer_cosim.py <REF> <out> --images 0-99 --raw-images 0-9  --sim questa
python -B p3/05_cifar10_vgu/qual/layer_cosim.py <REF> <out> --images 0-99 --raw-images 0-99 --sim verilator
python -B p3/05_cifar10_vgu/qual/layer_cosim.py <REF> <out> --images 0-19 --raw-images 0-3  --sim verilator --stall
```

Each job is issued as the firmware issues it: ABI 1.0 layout, A-broadcast, TRIM_K and
DMA_PIPE off, coefficient tables for the layer, EXT_CTRL 0x60 for conv1..conv4 and 0x00 for
fc10. Inputs are the frozen tensors at each layer's input (input, conv1.out, pool1.out,
conv3.out, flatten), so every boundary is checked on its own.

| Run | Jobs | VGU conv spans vs `convN.out` (VGU-L-07) | Raw conv spans vs `convN.acc` | fc10 acc / logits / argmax | Wall time |
|---|---:|---:|---:|---:|---:|
| QuestaSim, 100 images, raw for 10 | 540 | 400/400 | 40/40 | 100/100 each | 693 s |
| Verilator, 100 images, raw for 100 | 900 | 400/400 | 400/400 | 100/100 each | 253 s |
| Verilator, 20 images, RD_LAT=16 + stalls | 116 | 80/80 | 16/16 | 20/20 each | 77 s |

Raw spans also have every padded lane equal to 0. No write landed in the 4 KiB guard after any
span, and the live HP0 bus properties held for every job.

Packed-write byte counts per image (C span written by the NPU):

| Layer | M×N×K | Tiles | VGU bytes | Raw bytes | VGU / raw |
|---|---|---:|---:|---:|---:|
| conv1 | 1024×16×27 | 256 | 16,384 | 65,536 | 0.25 |
| conv2 | 1024×16×144 | 256 | 16,384 | 65,536 | 0.25 |
| conv3 | 256×32×144 | 128 | 8,192 | 32,768 | 0.25 |
| conv4 | 256×32×288 | 128 | 8,192 | 32,768 | 0.25 |
| fc10 (raw in both modes) | 1×10×2048 | 2 | — | 512 | — |
| **Total** | | 770 | **49,664** (incl. fc10) | **197,120** | |

PL cycles per image from `PERF_LAST_TOTAL` (RD_LAT=1, no stalls, firmware options):

| Layer | Raw | VGU | Δ | Δ / tile |
|---|---:|---:|---:|---:|
| conv1 | 95,744 | 71,168 | −24,576 | −96 |
| conv2 | 173,312 | 148,736 | −24,576 | −96 |
| conv3 | 86,656 | 74,368 | −12,288 | −96 |
| conv4 | 128,896 | 116,608 | −12,288 | −96 |
| **conv total** | **484,608** | **410,880** | **−73,728** | |

The issue #7 report quotes −38,400 cycles per image. That figure assumes DMA_PIPE=1, which
gives −50 cycles/tile. The firmware runs with DMA_PIPE=0, which gives −96 cycles/tile. Both
per-tile figures are reproduced exactly by the paired subsystem jobs:

| Shape | Opts | Raw total / wr | VGU total / wr | Δ / tile |
|---|---|---|---|---:|
| 8×16×64 | 0x5 | 822 / 72 | 630 / 20 | −96.0 |
| 8×16×64 | 0xD | 666 / 72 | 566 / 20 | −50.0 |
| 64×16×27 | 0x5 | 4,608 / 576 | 3,072 / 160 | −96.0 |
| 64×16×27 | 0xD | 3,552 / 576 | 2,752 / 160 | −50.0 |
| 16×32×288 | 0x5 | 7,464 / 288 | 6,696 / 80 | −96.0 |
| 16×32×288 | 0xD | 6,408 / 288 | 6,008 / 80 | −50.0 |

These are simulation cycles with an idealized memory. Board latency is measured in issue #10.

## 6. Firmware (#8) cross-check against the RTL

The issue #8 VGU paths had only been checked against the driver's own host emulation of the
Gate 2 contract. Three cross-checks were run against the RTL.

1. **Job geometry and data** ([compare_firmware.py](../qual/compare_firmware.py)). For every
   layer, M/N/K, mode bits (0x60 for conv, 0 for fc10), A/B byte counts and C span size in
   the firmware build record equal the jobs the RTL ran. For each VGU layer, the packed spans
   that the firmware emulation recorded for the 100 diagnostic images have the same length
   and SHA-256 as the RTL spans, concatenated in image order. Result: PASS for both the
   QuestaSim and the Verilator run.
2. **Self-test jobs.** The `vgu_selftest.c` cases (10×17 sequence, 32-slot channel order with
   an M tail of 13, 17 scalars via bias split, the rejection list, inactive slots) run on the
   RTL in the Gate 3b suite with the same shapes and parameters. All pass.
3. **Board-driver MMIO contract.** The non-emulated `zb_npu_init` probe, `zb_npu_set_ext`
   readback and init recovery sequence run on the RTL. All pass. The host emulation never
   exercises this code.

**No divergence was found between the firmware emulation and the RTL.** One
contract difference is not exercised by the frozen model and is recorded as observation O-02.

Firmware host flow rerun (fresh directories, frozen REF):

```sh
python -B build.py host <fw>/host
python -B run.py <fw>/host <REF> <fw>/raw --mode raw
python -B run.py <fw>/host <REF> <fw>/vgu --mode vgu
python -B compare.py <fw>/raw <fw>/vgu <fw>/compare.json
python -B build.py host <fw>/vgutest --app vgutest && <fw>/vgutest/vgutest-host.exe
```

Both modes pass all 15 boundaries on the diagnostic set and score 771/1000 with identical
predictions. All 12 pairing checks pass. The self-test reports `82 checks, 0 failures`. Host
timings are CPU emulation, not ZedBoard figures. See [firmware_host.json](qual_evidence/firmware_host.json).

## 7. Legacy paths

- Raw GEMM: the P4 golden vectors and the subsystem GEMM matrix (ABI 1.0, broadcast, trim,
  pipe, stalls, 4 KB straddles, TME concurrency) pass in both simulators. The raw CIFAR-10
  convolutions are byte-exact on 100 images (section 5).
- MNIST: the fused PP-01..PP-05 checks, the 100-image MLP 99/100 and CNN 97/100 C parity in
  `run_regression.py`, and `verify_trained.py --check` (after F-04) pass.

## 8. Vivado 2025.1 implementation (100 MHz, xc7z020clg484-1)

```sh
vivado -mode batch -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <fresh dir>
```

Both trees were built with the same script, part and tool in fresh directories: the
integrated VGU tree and the pre-VGU tree `f6265c5` (Gate 2 freeze, before issue #7).
Reports are in [vivado_vgu/](qual_evidence/vivado_vgu/) and
[vivado_prevgu/](qual_evidence/vivado_prevgu/).

| Post-route | Pre-VGU (`f6265c5`) | VGU v1 | Δ | Gate 2 ceiling | Verdict |
|---|---:|---:|---:|---:|---|
| Slice LUTs | 15,559 | 19,936 | **+4,377** | ≤ +1,000 | **EXCEEDED** |
| Slice registers | 12,560 | 15,415 | **+2,855** | ≤ +1,500 | **EXCEEDED** |
| RAMB36 (block RAM tiles) | 3 | 3 | +0 | ≤ +1 | met |
| DSP48E1 | 9 | 13 | +4 | ≤ +4 | met |
| Setup WNS / TNS | +0.159 / 0 ns | **+0.012** / 0 ns | | ≥ 0 | met (thin) |
| Hold WHS / THS | +0.029 / 0 ns | +0.024 / 0 ns | | ≥ 0 | met |
| DRC errors | 0 | 0 | | | met |
| Bitstream / XSA | written | written | | | |

Where the growth comes from (`routed_utilization_hier.txt`):

| Instance | Δ LUT | Δ FF | Δ DSP |
|---|---:|---:|---:|
| `u_impl/u_npu_wrapper/core` (collector, `m_cnn_postproc`, `npu_csr` checks, controller) | +745 | +332 | +4 |
| `u_impl/u_zed_ctrl` (`m_zed_ctrl_csr`, generated by CSR_Generation.py v3.4) | **+3,646** | **+2,523** | 0 |
| of which: coefficient register file and decode `(u_zed_ctrl)` | +624 | +2,371 | |
| of which: generator AXI FIFOs `u_axi_wr_cmd_fifo` / `u_axi_rd_cmd_fifo` / `u_axi_rd_rsp_fifo` | +2,118 / +917 / +38 | +118 / +28 / +70 | |
| `u_tensor_mover` (placement variation) | −52 | 0 | 0 |

The inline VGU datapath fits the Gate 2 ceilings. The overage is in the generated
coefficient CSR block. Its 32 × (32 + 32 + 8) table bits alone are 2,304 FFs, more than
the +1,500 FF ceiling, and the generator template adds AXI command FIFOs of about 3,000
LUTs. The Gate 2 baseline row (12,744 LUT, 10,650 FF, 3 DSP) does not match a fresh
build of the frozen pre-VGU tree (15,559 / 12,560 / 9). Measured against the Gate 2 row,
the overage would be larger. Both points are open decisions (D-1, D-2 in
[GATE3_DECISIONS.md](../GATE3_DECISIONS.md) section 5). No RTL was changed here.

The worst setup path (+0.012 ns) is the existing `npu_csr` A-range validation path
`csr/a_o_reg[1] → csr/phase_q_reg[2]`: 15 logic levels, 9.656 ns, 70% routing. It is not
the VGU datapath. Routing grew with the larger design.

The VGU bitstream is kept out of git. A copy is in the git-ignored
`fpga/zedboard/build/vgu_v1_qual/`. SHA-256 `f19f638b689f2c22efd1426926a15386bac8b221f892b3cd7ad7b6d1fb594c0a`,
2,384,034 B. XSA `4ea857881b16989d0748f18bdfc4c725a26b9491be8dbd9cc0719e22ed4572d5`.
Nothing was loaded onto hardware.

## 9. Findings

Each finding was reported before any fix. Each fix is its own commit.

| ID | Source | Finding | Disposition |
|---|---|---|---|
| F-01 | #6 DV | VGU checks were self-consistency only (reference-driven stimulus). With #7 RTL, 6 of 8 VGU mutants survived. | Fixed in `ec1f030` (Gate 3b binding). Evidence in section 2.1. |
| F-02 | #6 DV | Merged tree: `run_regression.py` fails. Verilator 5.032 reports `Internal Error … Unknown node type reached emitter: TYPEDEF 'scalar_vec_t'` for the block-scoped typedef in the #6 VGU suite. Log: [verilator_before.txt](qual_evidence/verilator_before.txt). | Fixed in `ec1f030`. The block was removed with the reference-driven suite. |
| F-03 | #7 report | [vgu_rtl_implementation.md](vgu_rtl_implementation.md) cites a dedicated `tb_vgu_rtl` testbench and subsystem VGU tests. No such file exists in the #7 commit. Its `zedboard_subsys_tb.sv` has no VGU test. On the #7 tree alone, QuestaSim (SVA_TOTAL=156, 0 fails) and Verilator pass, but they exercise only legacy paths. | Report-only. The functional and cycle claims were reproduced independently here (sections 2, 3, 5). The missing testbench should be noted on #7. |
| F-04 | legacy MNIST | `verify_trained.py --check` failed (`Trained record stale/non-PASS`). Five LF sources were recorded with the SHA-256 of a CRLF copy. Their content is identical once CRLF is folded to LF. | Fixed in `3718abb`. Text inputs are hashed with CRLF folded to LF. The record was regenerated by `--run` in WSL. `normal.json`/`optimized.json` are byte-identical, so behaviour is unchanged. `--check` passes on Windows and WSL. Failing log: [mnist_check_before.txt](qual_evidence/mnist_check_before.txt). |
| F-05 | this TB (pre-commit) | The first version of the randomized stream used the low bits of a power-of-two LCG, so its mode and branch choices were degenerate. | Fixed before commit: the generator returns the state rotated by 16. |
| F-06 | Vivado environment | The first three VGU builds stopped in `create_bd_design` / `create_bd_cell` while Vivado loaded its own Tcl (`couldn't read file …/replace_bd_cell.tcl`, `…roe_framer… invalid argument`, `Failed to create TCL scope … module_ref`). Those runs overlapped heavy simulation file I/O. The fourth run, with nothing else running, completed, and so did the pre-VGU build. Logs are kept next to the run directories. | Environment only. No design change. |
| F-07 | #7 RTL vs Gate 2 A-05 | Post-route LUT +4,377 (ceiling +1,000) and FF +2,855 (ceiling +1,500) against a fresh pre-VGU build. The VGU datapath is +745 LUT / +332 FF. The generated `m_zed_ctrl_csr` coefficient block is +3,646 LUT / +2,523 FF. | **Open.** Needs a human decision (D-1). Not fixed: changing the CSR implementation is RTL work outside this issue. |
| F-08 | Gate 2 record | The Gate 2 baseline row (12,744 LUT / 10,650 FF / 3 DSP) does not match a fresh build of the frozen pre-VGU tree (15,559 / 12,560 / 9). | **Open.** Re-baselining is a human decision (D-2). |
| O-01 | legacy P4 | Two P4 reachability covers (`npu_assertions.sv` lines 73-74: fault-hold recovery, compute stall without clock enable) are never hit by the ZedBoard subsystem TB. They predate VGU. | Informational. `questa.do` now prints COVER_ZERO with names. |
| O-02 | firmware/RTL contract | The firmware model check requires \|bias\| ≤ 2^30. The RTL accepts any INT32 bias with an exact 33-bit sum. Values the firmware accepts behave the same on both, so this is a stricter software precondition, not a divergence. | None needed. |

No RTL or firmware semantics were changed in this issue.

## 10. Source and tool digests

[digests.txt](qual_evidence/digests.txt) lists SHA-256 values for every RTL, constraint,
testbench, property, script, firmware source and frozen artifact in the qualified tree. It
also lists the firmware source digest (`66a3adc5…`, the same for host and board builds), the
Cortex-A9 `cifar10.elf` (`ca2509d2…`) and `vgutest.elf` (`5d547e5d…`) from
`build.py board`, the reference manifest, and the BIT/XSA digests.

Tools: QuestaSim 10.7c (win64), Verilator 5.032 (WSL Debian), Vivado/Vitis 2025.1, Python 3
with NumPy, host GCC.

## 11. Gate 3b request and board-entry conditions

See [GATE3_DECISIONS.md](../GATE3_DECISIONS.md) section 5.
