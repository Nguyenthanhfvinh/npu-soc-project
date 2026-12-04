# Gate C decision record

**APPROVED 2026-12-02 by Vinh Thanh Nguyen (project lead).** See the decision log below. The [specification](SPEC.md), [architecture and cost model](ARCHITECTURE.md), [host evidence](reports/C1_CHECKS.md) and [C2/C3 verification plan](VERIFICATION.md) describe the recommended options. C1 authorizes no RTL change, workbook regeneration or implementation sign-off. Existing [A1 decisions](../06_upgrade_profile/PROFILE.md) and [Gate B](../08_window_gen/GATE_B_DECISIONS.md) stand.

## Expected saving under the shipping configuration

Configuration: same bitstream and ELF, VGU on conv1..conv4, WG on, TRIM_K + DMA_PIPE (D2) on, fc10 raw; control = C off, candidate = C on. Model: A1 calibration unchanged, measured B2 VGU+WG D2-on cycles (stalled HP0) and D2-on store costs from the GEMM trace. [cost_model.py](cost_model.py) · [output](reports/cost_model.json)

| Approved C target (A1, 2026-11-30) | Model result, central | Sensitivity range | Status in model |
|---|---:|---:|---|
| ≥2 % lower mean end-to-end latency | 407.5 µs of 4,527 µs = **9.0 %** | 7.6–11.1 % | Met, about 4.5× margin |
| ≥75 % less pooled-layer ARM unpack + pool time | 329.2 µs removed, 6.7 µs added = **98.0 %** | 96.9–98.7 % | Met |
| 18,432 fewer HP0 bytes per image | **18,432 B** (24,576 → 6,144 B of pooled-layer C) | exact | Met with zero margin; structural, independent of timing |
| P95 ≤ control, identical logits/predictions on 1,000 images, 771 correct | Host golden: pooled tensors identical on 1,100 images; WG/FC consumers identical | — | Requires board run (NOT_RUN) |

The B-era A1 estimate was 1.036× for compact pooling on the D2-off VGU control (3.5 %). After B removes most prep time, the same fixed ARM pool/unpack cost is a larger fraction of a smaller image time, hence 9 %. The model has no physical measurement; A2 board timing decides the gate.

## Decisions

| ID | Recommended option and rationale | Alternative and trade-off |
|---|---|---|
| C-D1 | **Compact dense NHWC output for every pooled layer** (PK-L-01). It is exactly the WG source contract for the next conv (pool1 → conv3) and the NHWC flatten for FC (pool2), meets the approved 18,432-byte traffic target and keeps FC pack in firmware (136 µs). | Emit the fully packed FC operand at pool2 (32,768 B written instead of 2,048). Removes FC pack (A1: 1.043× vs 1.036×) but **adds 12,288 HP0 bytes net, failing the approved traffic target**, needs N-strip replication and an FC-only layout mode. Packed conv3 input conflicts with WG (approved) and costs 196,608 B. |
| C-D2 | **Envelope: max 2×2/s2 only; Hout, Wout even; 8 ≤ Wout ≤ 128; M ≤ 1024; N ∈ {8,16,24,32}; VGU mode only.** Every beat is full, a tile spans ≤2 rows, two slots suffice, no byte strobes. Covers CIFAR and common CNN channel counts; others fall back to ARM. | Allow N tails with partial WSTRB, odd sizes with floor mode, or Wout < 8. More generic, but adds strobe logic in npu_axi_dma (fixed 0xFF today), extra slots and validation cases. |
| C-D3 | **Pool after VGU requant/clamp on INT8** (PK-O-01), signed compare, RELU and NONE. Matches the firmware and frozen tensors bit for bit; the INT8 compare is 8 bits wide. | Pool INT32 accumulators before requant (MNIST turbo style, equal by VGU-Q-11). Needs 32-bit compares and a wider buffer (4×) for no numerical gain. |
| C-D4 | **One RAMB36, two slots × 256 × 64 bits** (§2 of ARCHITECTURE). Covers every legal job, including straddling tiles; reads are sequential in NHWC order. | Distributed RAM (≈680 LUT, no BRAM) or a one-slot buffer that stalls straddling tiles until emission. Saves the BRAM, costs LUTs or cycles. |
| C-D5 | **Emit a complete pooled row in the WRITE_C stage of the tile that completes it; other WRITE_C stages retire with zero transactions; keep MT·NT·(3Q+2) actions** (PK-F-02). Contiguous ≤512-byte bursts and unchanged action ABI; no store/compute overlap, which the trace review did not approve. | Write 8-byte pieces per tile (N-strided, 8 single-beat bursts per tile) or overlap pooled writes with the next tile in the background. The first loses bus efficiency; the second needs the unapproved C-store overlap ownership model. |
| C-D6 | **EXT_CTRL bit 8 pk_en plus PK_GEOM/PK_CAP/PK_STS at 0x2700/0x2704/0x2708**, idle probe, captured at START (PK-I-01/02). Mirrors WG; no collision with 0x2000..0x203C, 0x2100..0x21FF, 0x2400..0x257C or 0x2600..0x260C. | Derive pool geometry from WG geometry (Wout = W+2P−2). Saves a register but couples C to WG, which is not enabled on every pooled job (e.g. raw-input layers or unsupported WG shapes). |
| C-D7 | **ERROR_CODE 1 for PK geometry/mode/channel faults plus PK_STS.reason priority** (PK-V-01/02). Preserves the core driver and error ABI exactly as B-D7 did. | New core error code. Fewer auxiliary reads, but a core driver/ABI change. |
| C-D8 | **Keep WG-S-02: copy the pooled tensor into DMA A before the WG job** (4,096 B, 13.1 µs central). No change to the approved ownership model. | Zero-copy: point the next job's A_BASE at the pooled C buffer and alternate C buffers so the next job's C never overlaps its source (validation already rejects overlap). Saves 13.1 µs (0.3 %), changes buffer ownership and needs its own firmware qualification. |
| C-D9 | **Before FC, bulk-copy the 2,048-byte pool2 tensor from uncached C into the cached activation and run the unchanged FC pack** (+6.5 µs). | Let pack_input read the uncached buffer byte by byte (≈ +31 µs), or add a dense FC reader to the NPU (removes FC pack, separate interface decision per A1). |
| C-D10 | **Gate on one matched pair in the shipping configuration**: VGU, WG on, D2 on, C off vs on, same bitstream/ELF, 1,000 frozen images. Apply all approved C targets on that pair. C changes only C writes, which D2 does not trim, so the 18,432-byte saving is identical with D2 off; report a D2-off pair for information only. | Two-control criterion as B-D11 (gate both D2-off and D2-on pairs). Doubles board time without a different traffic outcome. |
| C-D11 | **C-only route ceilings over routed B2: +1,000 LUT, +700 FF, +1 RAMB36, +1 DSP; 100 MHz, WNS/WHS ≥ 0, DRC = 0.** Estimate is +470–880 LUT, +320–550 FF, 1 RAMB36, 0–1 DSP. | Gate on an initial synthesis report before fixing ceilings. More data, less early cost certainty. |
| C-D12 | **Defer an unpooled compact-NHWC output mode (conv1 → conv2, conv3 → conv4).** It would remove the two remaining VGU unpacks (≈78 µs) and their staging copies, but needs a full output row per slot (up to 128 × 32 B = 4 KiB, two RAMB36) and N-strided row assembly. Revisit after C board data. | Include it in C2 now. Larger saving and simpler firmware (every conv output dense), at higher BRAM/verification cost and a broader Gate C scope. |

The lead may propose a different option on any row. Record the row IDs, approval scope, revised evidence requirements, date and reviewer when returning APPROVE, REVISE or STOP.

## Open items recorded by C1

1. The CSR workbook sheet PK_C1_PROPOSAL is specified here as a table only; creating it and regenerating `m_zed_ctrl_csr.sv` is a C2 task after approval (the B1 precedent edited the workbook in the spec phase). No generator run was done in C1.
2. The shipping-baseline model uses B2's own stalled-HP0 Verilator model for conv1..conv4 and the trace's stalled model for fc10; the two stall generators differ. Board timing under A2 supersedes both.
3. MNIST legacy fixed mode remains unchanged and rejects pk_en. Moving MNIST to the generic VGU + C path (A1 C ceiling 1.34×) is out of scope and would need its own decision.

## Decision log

| Date | Rows | Decision | Scope and evidence requirements | Reviewer |
|---|---|---|---|---|
| 2026-12-02 | C-D1 to C-D9 | APPROVE recommended options | C2 implements them as specified in SPEC.md and ARCHITECTURE.md; C3 verifies them against VERIFICATION.md. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | C-D10 | APPROVE single matched shipping pair | VGU, WG on, D2 on; C off vs on on the same bitstream and ELF, 1,000 frozen images. A1 C targets apply on that pair: mean latency −2% or better, pooled-layer ARM time −75% or better, HP0 −18,432 B/image, identical logits and predictions, 771 correct. A D2-off pair is reported for information only. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | C-D11 | APPROVE proposed ceilings | C-only over routed B2: ≤ +1,000 LUT, +700 FF, +1 RAMB36, +1 DSP. 100 MHz, WNS ≥ 0, WHS ≥ 0, DRC = 0. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | C-D12 | DEFER (recommended) | Unpooled compact-NHWC output mode is out of C2 scope; revisit after C board data. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | PK-V-01/02 clarification | KEEP existing operand order; PK reason has priority | Mixed address faults follow A, B, C order with alignment then wrap per operand, then overlap, then aperture (same decision as WG-V-02). PK_STS records the first failing PK-V-01 reason even when an inherited code-1 cause coexists. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | PK-V-01/02 literal readings | CONFIRM | M > 1024 with Hout*Wout = M, and N = 0 alone, are inherited code-1 faults with PK_STS = 0. Simultaneous invalid WG and PK geometry records each block's own first failing reason in its own status. golden.py follows this reading. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | HP0 P22/P45 | APPROVE conditional legal-response antecedent exemption | P22 and P45 stability assertions remain enabled. Exclude legal-response antecedents only when P71 and P72 are exercised without failures in every run at the real HP0 boundary and distinct BREADY/RREADY drop controls are killed. Responses following a protocol fault are outside the legal response class until recovery. | Vinh Thanh Nguyen - lead |
| 2026-12-02 | PK-F-02 ping-pong order | APPROVE existing ping-pong retirement order | Preserve existing ping-pong controller behavior (`npu_controller.sv` adds only tile index outputs over `main`). With ping-pong enabled, only a background COMPUTE of a non-final chunk may retire after the READ_A/READ_B actions of the next chunk of the same tile, and it must retire before the next COMPUTE launches and before COLLECT. Every other order is strict, single bank is strictly in index order, and the action set and count `MT*NT*(3Q+2)` are unchanged. | Vinh Thanh Nguyen - lead |
| 2026-12-02 | PK-I-02 validation-phase external staging | APPROVE conditional `restage_phase_val` exclusion only | On the pinned serialized AXI-Lite attachment an external staging or coefficient write cannot take effect during the four validation states. P73–P75 must remain always enabled, with positive validation and effective staging-write antecedents in every run and a killed forced-overlap control. During-job staging, busy START rejection, coefficient protection, next-START capture, COLLECT and EMIT remain mandatory. | Vinh Thanh Nguyen - lead |
| 2026-12-02 | PK-F-02 coincident COMPUTE launch | APPROVE deferred reporting on the next COMPUTE launch edge | Allow coincidence only when the older background COMPUTE actually completed at least one cycle earlier and a foreground retirement deferred its report on that completion edge. Genuine early launch, report after launch, and coincident or late COLLECT remain violations. Preserve all action identities and counts. | Vinh Thanh Nguyen - lead |

Gate C authorizes C2 production RTL (including the PK_C1_PROPOSAL workbook sheet and CSR generation) and C3 independent verification in simulation and synthesis. Board runs and JTAG loads remain deferred to the final bring-up and need separate authorization.
