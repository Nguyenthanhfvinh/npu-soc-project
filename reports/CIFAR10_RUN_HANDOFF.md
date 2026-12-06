# CIFAR-10 on ZedBoard — current handoff

## Current status — 4 December 2026

This section supersedes the 1 December planning status below. It summarizes published records; no simulation, implementation or physical board run was executed during this documentation update (**NOT_RUN in this update**).

| Milestone | Recorded evidence |
|---|---|
| VGU and D2 | [VGU qualification](../p3/05_cifar10_vgu/reports/vgu_qualification.md) and [D2 qualification](../p3/05_cifar10_vgu/reports/d2_qualification.md) |
| Window generator | [Gate 4](../p3/08_window_gen/GATE4_DECISIONS.md) and [system qualification](../p3/08_window_gen/reports/B_SYSQUAL.md) |
| Pool and pack | [Gate 4](../p3/09_pool_pack/GATE4_DECISIONS.md) and [system qualification](../p3/09_pool_pack/reports/C_SYSQUAL.md) |
| Phase E integration | [Summary](../p3/10_integration/E_SUMMARY.md) and [regression](../p3/10_integration/REGRESSION.md), including reused evidence and skipped runs |
| Final FPGA implementation | Final 4 December section of [VIVADO_FINAL](../p3/10_integration/VIVADO_FINAL.md): 100 MHz, setup +0.170 ns, hold +0.024 ns, 22,999 Slice LUTs, 16,640 FFs, 4 RAMB36, 14 DSPs, DRC 0; endpoint queries and artifact hashes recorded |

The final route entry supersedes earlier failed/deferred attempts. The successful block-design build was launched by the lead from an ordinary terminal; follow that launch requirement for future block-design builds on this host.

### Next work, in dependency order

1. **Done 6 December 2026, lead decision: A2 scope.** 26 loads: the 23-load base in [Phase E plan, Section 5](../p3/10_integration/PLAN.md) plus the shipping C cell and its counter pass. A-05 is measured on the integrated bitstream.
2. **Done 6 December 2026, lead decision: O5.** PK-P-01 is gated on the `with_consumer_prep` accounting (the conv3 prep change is charged to the candidate); the as-charged sum is information only. RTL-trace evidence is accepted for the WG and PK HP0 byte criteria. See [C2 results](../p3/09_pool_pack/reports/C2_RESULTS.md).
3. **Done 6 December 2026, A2 preparation.** `pk_pair.py` gates per the decisions (25 tests: 24 pass, 1 skipped); `bringup.py` pins the final BIT/XSA/`ps7_init` digests and `stage` passed on the retained final hardware; `diagnostic.tcl` already covers the PK requests. Reconciled [A2.md](../p3/06_upgrade_profile/A2.md), [diagnostic.tcl](../p3/06_upgrade_profile/diagnostic.tcl) and the existing [pk_pair.py](../p3/06_upgrade_profile/pk_pair.py) with the selected scope and final digests. The integration summary's earlier instruction to add `pk_pair.py` must be read against this existing file; its presence does not establish completed preparation.
4. **Done 6 December 2026, human Gate 5 review.** Gate 5 signed off by the lead (Vinh Thanh Nguyen) on 6 December 2026 for the prepared 26-load A2 plan. The sign-off approves the plan only; it authorizes no JTAG load, and each load still needs its own authorization. Original item: Present the prepared campaign and unresolved limitations for explicit sign-off. Existing Gate B/C/4 decisions do not approve Gate 5.
5. **Physical board campaign.** After per-load authorization, capture matched latency and ARM pooling time and evaluate the approved criteria. Physical CIFAR-10 latency remains **NOT_RUN**.

### Evidence boundaries

- Nine complete cross-block scenarios in [PLAN Section 3](../p3/10_integration/PLAN.md) remain NOT_RUN under recorded lead decisions.
- The regression distinguishes new runs, prior evidence and skipped items. The partial 7-of-8 chained MNIST replay is not a full pass.
- The 11.21 → 4.54 → 4.14 ms/image sequence combines simulated PL cycles with calibrated ARM time; it is not a physical CIFAR-10 board measurement.
- November MNIST board results remain a separate baseline. FPGA implementation does not constitute ASIC timing closure or tapeout sign-off.

## Historical handoff — 1 December 2026

The following branch-local status is retained for provenance and is superseded by the current section above.

Updated 2026-12-01 (UTC+7). All work below is simulation, host or synthesis evidence. Physical board runs and every JTAG load still need separate authorization. Gate B was **APPROVED** on 2026-12-01 (two-control traffic criterion).

## Next steps

1. Gate B decisions are recorded in `p3/08_window_gen/GATE_B_DECISIONS.md` on `Nguyenthanhfvinh/up-int-b1d2`.
2. B2 production RTL, B3 independent verification (`p3/08_window_gen/VERIFICATION.md`) and the CSR debug-JSON fix run in parallel from `Nguyenthanhfvinh/up-int-b1d2`.

## Completed work and evidence

Paths are repository-relative on the named branch.

| Work | Local branch and commit | Recorded result |
|---|---|---|
| A1 profiling | `Nguyenthanhfvinh/up-a1-profile` at `ac75356` | Profiling selected the input window generator as the first upgrade. The VGU v1 Gate 3b approval and its resource deviation are recorded here. See `p3/06_upgrade_profile/PROFILE.md` and `p3/05_cifar10_vgu/GATE3_DECISIONS.md`. |
| D2 DMA qualification | `Nguyenthanhfvinh/up-d2-evidence` at `0283cec` (firmware from `daeb628`) | Both 500-job RTL chains matched the diagnostic reference. Firmware comparisons with Questa and Verilator each satisfied all nine checks. With TRIM_K and DMA_PIPE enabled, simulated PL cycles/image fell from 495,164 to 363,332 in raw mode and from 421,436 to 324,932 in VGU mode. Board latency remains NOT_RUN. See `p3/05_cifar10_vgu/reports/d2_qualification.md`. |
| B1 window generator | `Nguyenthanhfvinh/up-b1-review` at `bda3566` | Model and firmware agreed for 400 CIFAR layer inputs and 100 MNIST images. The proposed CSR elaborated. The CSR generator's debug JSON fails strict parsing for both workbooks; the failure and proposed correction are recorded. See `p3/08_window_gen/reports/B1_CHECKS.md`. |
| B1 + D2 integration | `Nguyenthanhfvinh/up-int-b1d2` at `a586fde` | Merges B1 and D2. Both added `p3/06_upgrade_profile/A2.md` and `diagnostic.tcl`; the D2 versions were kept and the B/C candidate measurement procedure from A1 was retained in `A2.md`. Base for B2/B3. |

## Gate B traffic criterion

The B1 model holds DMA options constant within each control/candidate pair. It predicts a saving of **993 KiB/image with TRIM_K off** and **743 KiB/image with TRIM_K on**. With trimming enabled, replacing 774 KiB of convolution A reads with 31 KiB of compact input reads leaves a **157 KiB/image shortfall** against the original target. See `p3/08_window_gen/ARCHITECTURE.md`.

- **Proposed two-control criterion.** Retain 900 KiB/image for the trim-off pair and adopt 743 KiB/image for the trim-on pair. Evaluate mean inference latency reduction ≥15%, convolution preparation time reduction ≥70%, P95 at or below control, identical logits and predictions across 1,000 images, and 771 correct on the shipping configuration.
- **Original shipping criterion.** Retain 900 KiB/image with trimming enabled. Additional savings of at least 157 KiB/image must come from other traffic, scoped and approved separately.

B2 production RTL, B-specific routing and physical board measurements remain NOT_RUN.
