# C1 architecture and performance budget

**Review status PENDING.** The proposed implementation keeps the job loop, array, collector and VGU arithmetic. A pool/pack unit taps the collector's packed row stream, owns one two-slot row buffer, and supplies the write data and address of the WRITE_C stage when pk_en is captured. All logic uses the existing PL clock/reset domain.

## 1. Datapath and controller

```text
 accumulators ─► m_cnn_postproc (VGU) ─► collector row word (8 × INT8, one per tile row i)
                                              │
                    pk_en=0: c_ram[i] ◄───────┤ (unchanged VGU-L-07 path)
                                              ▼ pk_en=1
   lane coords (oh,ow) ─► S0 hold even ow ──► S1 hmax8 ──► S2 even oh: write slot[py&1][px·NT+nt]
   (increment & wrap)                                      odd  oh: read → S3 vmax8 → write back
                                                                    │
   WRITE_C stage of the completing tile: row buffer words 0..Wp·NT−1 ─► npu_axi_dma W channel
                                         address C_BASE + py·Wp·N, ≤512 B commands
```

1. **Capture.** At accepted START the CSR block latches pk_en, PK_GEOM and the C base with the rest of the descriptor. For pk jobs a registered validation stage (like WG's VAL_WG1/VAL_WG2, B-D10) computes hout·wout (8×8 bits), compares it with M, checks parity/limits, N mod 8 and N ≤ 32, and forms the pooled span end C_BASE + (M·NT·2) − 1 with a shift (M·N/4 = M·2·NT). The existing aperture/overlap comparator then sees the pooled span; the new arithmetic stays off its path.
2. **Lane coordinates.** Keep the origin (oh0, ow0) of lane 0 for the current mt. On a new mt add 8 to ow0 and subtract Wout once if it overflows (Wout ≥ 8 guarantees at most one wrap). On an N-tile repeat reload the origin. Within the tile, ow increments per row word and wraps to 0 with oh+1. No division. The low bits give px = ow≫1, the row parity and the slot py&1.
3. **Horizontal stage.** An even-ow word is held in one 64-bit register. The next word (same tile by PK-B-01) produces hmax8: eight signed 8-bit compare/selects. Assert that the hold is empty at tile end.
4. **Vertical stage.** Even oh writes hmax8 to the slot address px·NT + nt. Odd oh reads that word, forms vmax8 and writes it back. The RAM is addressed in exactly the compact NHWC byte order of a pooled row, because N = 8·NT makes word px·NT + nt the bytes (px·N + 8nt .. +7). Record "row py complete" when the odd-row lane with ow = Wout−1 is processed and nt = NT−1.
5. **Emission.** The controller offers WRITE_C as today. If the tile completed a row, the unit presents a command list of ⌈Wp·N/512⌉ commands. DMA W data comes from the slot, read sequentially from word 0. The address counter advances by Wp·N per emitted row. Otherwise WRITE_C retires in the next cycle with zero bytes. Commands are internal to the logical WRITE_C action (same principle as WG row fetches inside READ_A, B-D6), so the action count and index are unchanged.
6. **Completion and errors.** DONE follows the final pooled row's B response. Reset/abort clear slot ownership, the hold register and the emission state; HOLD/isolation semantics of npu_axi_dma are reused unchanged.

**C2 impact.** Expected changes: generated ZED1 CSR (new sheet, regenerate only after approval), subsystem decode for 0x700..0x708 and capability/status ties in zedboard_npu_subsys, option threading in npu_platform_wrapper/npu_top, PK validation and pooled C span in npu_csr, WRITE_C byte count and C address progression in npu_controller, the collector-to-c_ram/pool select and DMA write-data select in npu_top, and a new `npu_pool_pack` module plus filelists. npu_axi_dma, npu_collector arithmetic and m_cnn_postproc are reused unchanged. C2 must submit a file-level change plan for human approval before editing RTL.

## 2. Row buffer across M tiles

Two slots × 256 words × 64 bits = 32,768 bits (4 KiB). Slot s holds pooled row py with py mod 2 = s; word px·NT + nt holds channels 8nt..8nt+7 of pooled pixel px. Wp·NT ≤ 64·4 = 256 bounds a slot for every legal job. A slot is reused for row py+2 only after row py was emitted; the golden model asserts this for every tile. Two slots are necessary: when a tile straddles rows 2py+1 and 2py+2 (Wout mod 8 ≠ 0, e.g. MNIST 26 or 12-wide shapes) the same tile completes row py and begins row py+1 before its WRITE_C stage drains row py.

The natural mapping is one RAMB36 in 512×72 simple dual-port mode (one write port for the vertical stage, one read port shared by the vertical read and emission, which never overlap: emission happens in WRITE_C after collection finishes). Use the output register (2-cycle read latency); the collector produces a row word only every fourth cycle, so the RMW has slack. A LUTRAM alternative needs ≈ 680 LUTs (RAM64M, 64×3 bits each) and more routing; reusing the existing c_ram (32 words deep in this build) is not possible without enlarging it.

For the CIFAR jobs a slot uses 32 words (Wp·NT = 16·2 or 8·4). Peak live slots is 1 because Wout = 32 or 16 is a multiple of 8; straddling generic shapes reach 2.

## 3. Cycle and traffic model

The collector's packed stream delivers one row word per four clocks (two channels per clock, four pairs per row). The pool unit needs at most one RMW per two row words, so it adds no collection time, only a drain of up to three clocks after the last row word. WRITE_C changes as follows; (g,b) are the per-command overhead and clocks/beat fitted to the D2-on trace (a 64-byte VGU tile store costs 24 nominal and 32 stalled clocks, i.e. (16,1) and (16,2)). Silent WRITE_C stages are charged two clocks and every tile three drain clocks. [Executable model](cost_model.py) · [Model output](reports/cost_model.json)

| Job | Tiles | Old C writes: commands / bytes | Pooled: rows / commands / bytes | Old store clocks nominal / stalled | New store clocks nominal / stalled |
|---|---:|---:|---:|---:|---:|
| CIFAR conv2 → pool1 | 256 | 256 / 16,384 | 16 / 16 / 4,096 | 6,144 / 8,192 | 2,016 / 2,528 |
| CIFAR conv4 → pool2 | 128 | 128 / 8,192 | 8 / 8 / 2,048 | 3,072 / 4,096 | 1,008 / 1,264 |
| **Both** | 384 | 384 / 24,576 | 24 / 24 / 6,144 | 9,216 / 12,288 | 3,024 / 3,792 |

| Per image, shipping configuration (VGU, WG on, TRIM_K + DMA_PIPE) | Control (C off) | C on | Change |
|---|---:|---:|---:|
| HP0 A reads (WG source 31,744 + FC 32,768) | 64,512 B | 64,512 B | 0 |
| HP0 B reads (trimmed) | 825,344 B | 825,344 B | 0 |
| HP0 C writes (conv1..4 VGU + FC raw 512) | 49,664 B | 31,232 B | **−18,432 B** |
| Total HP0 payload | 939,520 B | 921,088 B | −1.96% |
| ARM unpack + pool on pooled layers (A1 central) | 329.2 µs | 0 | −329.2 µs |
| ARM pool2 copy into cache + 2 × PK_GEOM write/readback | 0 | 6.7 µs | +6.7 µs |
| PL WRITE_C on pooled layers, stalled model | 122.9 µs | 37.9 µs | −85.0 µs |

The modeled shipping baseline is 4,527 µs per image (stalled-model PL 3,795 µs plus A1-calibrated ARM work with WG staging copies). C saves **407.5 µs = 9.0 %** in the central model and 7.6–11.1 % across the A1 sensitivity sweep (ideal/stalled DDR, uncached weight 2/8, base overhead 0/30 µs). The zero-copy handoff of C-D8 would add 13.1 µs (9.3 %). Pooled-layer ARM time falls by 98.0 % net of the added copy. All three approved C targets are therefore met in the model with margin on latency and ARM time; the traffic target is met exactly (it equals the layout difference, 24,576 − 6,144 B), with no margin and no dependence on timing. These are projections from the A1 calibration and measured simulation cycles. Board measurement under A2 replaces them.

## 4. Physical budget

Reference: B2 routed full SoC at RTL 94e31ee: 22,182 LUT, 16,267 FF, 3 RAMB36, 14 DSP, WNS +0.124 ns, WHS +0.065 ns, DRC 0 ([B2 results](../08_window_gen/reports/B2_RESULTS.md)).

| Component | Estimated incremental LUT | FF | Memory/DSP assumption |
|---|---:|---:|---|
| Row buffer, read/write address and slot ownership | 40–80 | 30–60 | 1 RAMB36 (512×72 SDP, output register) |
| hmax8/vmax8 compare-select, hold and pipeline registers | 160–280 | 150–220 | 16 signed 8-bit compare/select |
| Lane coordinate counters, row-complete detect, emission sequencer, address counter | 120–220 | 80–150 | no multiplier |
| CSR words, decode, probe, PK validation stage, pooled-span selection | 150–300 | 60–120 | 0–1 DSP for hout·wout (8×8, LUT multiplier sufficient) |
| **Increment estimate** | **470–880** | **320–550** | **1 RAMB36, 0–1 DSP** |

Proposed C-only review ceilings over routed B2: **+1,000 LUT, +700 FF, +1 RAMB36, +1 DSP**, 100 MHz, WNS ≥ 0, WHS ≥ 0, DRC = 0 (C-D11). The device total stays far below xc7z020 capacity (53,200 LUT, 140 RAMB36). C candidate utilization and timing are NOT_RUN.

## 5. Timing risk at 100 MHz

| Path | Risk | Mitigation |
|---|---|---|
| RAMB36 read → vmax8 → write data | Low if the BRAM output register is used | 2-cycle read latency; the 4-clock row cadence absorbs it |
| hmax8/vmax8 (8 parallel 8-bit signed compares + 64-bit mux) | Low: ≈3 LUT levels | Register both inputs and the result |
| hout·wout = M and pooled span end into the existing VAL2 aperture/overlap comparator | Medium: the inherited VGU margin was +0.012 ns before B; B2 improved WNS to +0.124 ns by splitting WG validation | Dedicated registered PK validation stage; present a registered span end to the comparator (B-D10 pattern) |
| WRITE_C byte count / address select in npu_controller and DMA W-data mux in npu_top | Medium: these paths fan into the DMA command interface | Register the per-tile emit flag and command length one cycle before the stage offer; select W data from a registered source |
| Collector row write fan-out to c_ram and pool unit | Low | Register the row word once at the pool unit input |

Run a fresh full-SoC Vivado 2025.1 implementation and report the worst PK endpoints, RAMB36 inference and the bypass path. OOC numbers alone do not close the gate.
