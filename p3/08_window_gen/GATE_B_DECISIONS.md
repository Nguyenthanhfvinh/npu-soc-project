# Gate B decision record

**APPROVED 2026-12-01 by Vinh Thanh Nguyen (project lead).** See the decision log below. The [specification](SPEC.md), [architecture and cycle model](ARCHITECTURE.md), [host and CSR evidence](reports/B1_CHECKS.md) and [B2/B3 verification plan](VERIFICATION.md) describe the recommended options. B1 authorizes no RTL change or implementation sign-off.

**Decision required for D2.** The same-option traffic saving is 993 KiB/image with TRIM_K off and 743 KiB with it on. Even completely eliminating the 774 KiB of trimmed legacy convolution A reads cannot save 900 KiB. The previously approved target remains in force until the project lead resolves B-D11. Existing [A1 decisions](../06_upgrade_profile/PROFILE.md) stand.

| ID | Recommended option and rationale | Alternative and trade-off |
|---|---|---|
| B-D1 | Use row commands on the existing HP0 DMA. The 96 CIFAR row commands cost 4,672–12,224 modeled clocks and share the existing drain/isolation path. | Dedicated HP1 reader can overlap B, but adds an AXI master, contention and independent recovery. |
| B-D2 | Use eight LUTRAM banks with four rows and 16 words per bank/slot. Cheap independent read access for eight adjacent pixels. | Eight BRAM banks alleviate distributed-RAM pressure but may consume up to eight RAMB36 blocks at low utilization. |
| B-D3 | Support every integer Cin in the row capacity. E.g., Cin=13 can split a beat across two channel groups. A 512-byte command buffer allows one/two scatter cycles without altering the DMA. The revised model covers irregular channel counts. | Restrict Cin>8 to multiples of eight. Saves staging and second-pass logic, excludes general 13-channel inputs. |
| B-D4 | Specify Wout≥8, pad VALID/SAME, 3×3/s1/d1, row capacity and ordinary GEMM limits as WG-T-03. Four rows bound storage for every legal job. | Support smaller output widths by splitting one M tile into more row segments and enlarging/reloading its working set. Extends coverage and latency. |
| B-D5 | Two gather cycles per word when an M tile crosses a row. MNIST costs 171 extra passes per image. | Duplicate/broaden bank ports to serve two rows in one cycle; increases area and routing. |
| B-D6 | Count a row refill inside the logical READ_A action. Preserve action count, index and validation budget. Expose physical read events separately. | Add public row actions and revise action count and monitoring ABI. More visible progress at higher compatibility cost. |
| B-D7 | Use core geometry error 1 plus prioritized wg_sts.reason, preserving existing command/error handling. | Allocate a new core error code, reducing auxiliary reads but requiring core driver updates. |
| B-D8 | Stage compact NHWC in uncached DMA A. Charge copy and barriers to conv prep. One ownership model works for all four sources. | Write directly from producers into an approved DMA buffer, with cache maintenance or slower uncached producers; benchmark separately. |
| B-D9 | Adopt the pending worksheet and idle enable-bit probe before reading capability. A_BASE serves as the source only in WG mode. | Separate source address pair and standalone enable register simplify tracing simultaneous staging but add registers and driver state. |
| B-D10 | Add a WG-only validation stage and register the span before final range checking. Protect bypass timing and the +0.012 ns baseline margin. | Extend combinational validation without another cycle. Smaller launch latency, higher timing risk. |
| B-D11 | Retain a matched D2-off pair for the approved 900 KiB target, and additionally require/report a matched D2-on pair for the shipping configuration. Proposed D2-on traffic criterion is ≥743 KiB at the specified shapes, with all other approved gates evaluated on that pair. The lead must explicitly approve this two-control interpretation. | Keep a single D2-on control and the original 900 KiB threshold. Record that B alone fails it; achieving it requires a separately authorized reduction of at least 157 KiB in other HP0 traffic. |
| B-D12 | Set B-only route ceilings of +3,000 LUT, +1,300 FF, +1 RAMB36 and +2 DSP over routed VGU. Require 100 MHz, WNS/WHS≥0 and DRC=0. | Gate on an initial synthesis report before fixing resource ceilings. More measured data, less early cost certainty. |

The lead may propose a different option on any row. Record the row IDs, approval scope, revised evidence requirements, date and reviewer when returning APPROVE, REVISE or STOP.

## Decision log

| Date | Rows | Decision | Scope and evidence requirements | Reviewer |
|---|---|---|---|---|
| 2026-12-01 | B-D1 to B-D10 | APPROVE recommended options | B2 implements them as specified in SPEC.md and ARCHITECTURE.md. B3 verifies them against VERIFICATION.md. | Vinh Thanh Nguyen — lead |
| 2026-12-01 | B-D11 | APPROVE two-control criterion | Matched D2-off pair: traffic saving ≥900 KiB/image. Matched D2-on pair (shipping configuration): traffic saving ≥743 KiB/image at the specified shapes. All other approved gates (mean latency −15%, conv prep −70%, P95 ≤ control, identical logits and predictions on 1,000 images, 771 correct) are evaluated on the D2-on pair. | Vinh Thanh Nguyen — lead |
| 2026-12-01 | B-D12 | APPROVE proposed ceilings | B-only over routed VGU: ≤ +3,000 LUT, +1,300 FF, +1 RAMB36, +2 DSP. 100 MHz, WNS ≥ 0, WHS ≥ 0, DRC = 0. | Vinh Thanh Nguyen — lead |
| 2026-12-02 | WG-V-02 | APPROVE existing address precedence | Keep the validation order shared by `fd85deb` and `94e31ee`. Geometry precedes per-operand alignment then wrap in A, B, C order, followed by overlap and aperture. Mixed faults are scored against this order. | Vinh Thanh Nguyen - lead |
| 2026-12-02 | WG-R-01, F-04 | ACCEPT inherited truncated-read limitation | On early RLAST with no remaining beats, retain safe HOLD and require hard reset. Preserve fault readback, suppress DONE and out-of-range writes, and verify a correct successor after reset. When the accepted burst does retire, isolation recovery remains mandatory. | Vinh Thanh Nguyen - lead |
| 2026-12-02 | HP0 P_R_STABLE and P_B_STABLE | CONDITIONAL legal-response exclusion | Exclude the legal-response stall antecedents only after proof and an exercised, clean READY assertion on both paths. A correctly framed continuation after a malformed RID exercised a low RREADY in the fault suite. The complete legal-history proof also remains open. R3 retains both antecedents in the qualification gate. | Vinh Thanh Nguyen - lead |

Gate B authorizes B2 production RTL and B3 independent verification in simulation and synthesis. Board runs and JTAG loads remain deferred to the final bring-up and need separate authorization.

