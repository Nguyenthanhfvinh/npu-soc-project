# CIFAR-10 on ZedBoard — upgrade status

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
