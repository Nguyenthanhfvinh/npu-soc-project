# Phase E summary (`Nguyenthanhfvinh/up-e-int`)

Phase E integrated the Phase B (window generator, WG) and Phase C (pool/pack, PK) work onto one branch and checked it at the pinned RTL. It closes on the lead decisions of 2026-12-03 and 2026-12-04 (reviewer: Vinh Thanh Nguyen - lead). No board was connected, and no bitstream load, JTAG access or hardware server was used. Details: [PLAN.md](PLAN.md), [REGRESSION.md](REGRESSION.md), [VIVADO_FINAL.md](VIVADO_FINAL.md).

## What was integrated

Base `up-b3-p2` `53e91de` (B3 Gate 4). Merged with `--no-ff`, zero conflicts (PLAN Section 1, Section 6.3):

| Branch | Tip | Merge | Content |
|---|---|---|---|
| `up-c2-rtl` | `01c732b` | `07a7992` | C2 RTL pin `4da1d20`, firmware `b60ff17` |
| `up-b-sysqual` | `3696f36` | `579f489` | Phase B system qualification |
| `up-c-sysqual` | `617c5c9` | `0dbc8e0` | Phase C system qualification (`B_SYSQUAL.md`, `C_SYSQUAL.md`) |
| `up-a2-prep` | `3e673f7` | `0f02fdd` | Path scrub, A2 WG bring-up preparation |
| `up-p304-scrub` | `aed5257` | `aed2561` | `p3/04` path scrub and reseal |
| `up-c3-p2-fix2` | `2ba0d4d` | `49f28e6` | C3 DV, Gate 4 of C (evidence `1387b49`) |
| `up-c3-audit3` | `ef894cb` | `1f25363` | C3 audit reports |

The RTL equals `4da1d20`, the firmware sources equal `b60ff17` and the B3 DV files equal `53e91de` (checked after each merge).

## What ran and passed at `4da1d20`

* Host and light items (REGRESSION step 2): `verify_trained`, host firmware 9 cells × 1,100 images (771/1,000), PK cell tests 24/24, golden checks B1/C1, MNIST host 99/100 MLP and 97/100 CNN, Questa subsystem (SVA 191, 0 fails, 0 X/Z). ARM ELF hash difference explained (step 3: random temporary object name; loadable images identical).
* Questa (step 4): GEMM trace nominal exact; stalled trace functionally equal with timing shifts, explained in step 5 (stall LFSR phase, reference recorded on older RTL `5c62d93`); VGU layer cosim 540 jobs PASS, which covers the D2 layer part.
* Questa raw+WG CIFAR chain, 4 cells, 120 jobs, PASS (step 6).
* B3 on the integrated RTL (step 7): Questa matrix 24/24 PASS (frozen adapter elaborates against `4da1d20`), formal depth 20 equal to B3 R3 (`pipe` 120 s timeout as before).
* Partial chained MNIST RTL (step 5): 7 of 8 Verilator modes, cycle-exact to C_SYSQUAL. This is not a PASS of the item.

## Skipped by lead decision (2026-12-04)

Verilator reruns and the C3 matrix were skipped because the integrated RTL equals `4da1d20`, which C3 R4 and its addendum and C_SYSQUAL already simulated on both engines (step 5). Skipped: legacy Verilator regression, chained MNIST RTL, D2 Verilator layer and chain cosim, runner negative controls, CIFAR PK+WG+VGU chains, raw+WG Verilator chains, perf estimate, the B3 Verilator half and directed/burst stages, and the C3 matrix. Gaps that prior evidence does not close: no Verilator run at `4da1d20` for the raw+WG chains or the D2 cosim, and the legacy `verification.json` predates `4da1d20` (steps 5 and 6).

## Accepted limitations

The nine cross-block interactions of PLAN Section 3 (WG/PK/VGU/ping-pong/TME/CSR combinations found by reading code) were accepted as known limitations on 2026-12-03. They are NOT_RUN and no result claims them. Part of item 5 (VGU coefficient write at status 9) is a C3 case; the rest of item 5 stays open.

## Implementation evidence and deferred items

* Accepted implementation evidence: the C2 route of `4da1d20` (22,999 LUT, 16,640 FF, 4 RAMB36, 14 DSP, WNS +0.170 ns, WHS +0.024 ns, 0 failing endpoints, DRC 0), within all PLAN Section 4.3 limits.
* Deferred to immediately before board bring-up: the final full-SoC route, the PK/bypass endpoint queries (Gate 4 of C, C2 open item 1), and the BIT, XSA and `ps7_init` SHA-256 values.
* Open host issue: four Vivado attempts failed in block design on intermittent "couldn't read file" errors for installed files; path length and free memory are ruled out, and Defender on-access scanning is suspected but not proven (VIVADO_FINAL).
* A2 load count: 26 (shipping C cell only), 29 (+ D2-off C cell) or 32 (+ optional WG-off C cell), from the 23-load base (PLAN Section 5). Decided by the lead on 6 December 2026: 26 loads.
* O5 (C2_RESULTS): where the 2,048 B `pool2` copy is charged in the `baseline.c` stage timers. Decided by the lead on 6 December 2026: gated on `with_consumer_prep` (see A2.md).

## Remaining path to the board

1. Done 2026-12-04: final route PASS (identical to C2), endpoint queries with 0 failing paths, BIT/XSA/`ps7_init` digests recorded in VIVADO_FINAL.md. Block-design builds must be started by the lead from an ordinary terminal.
2. (merged into step 1)
3. Done 6 December 2026: 26 loads chosen and O5 settled (see A2.md).
4. Done 6 December 2026: `A2.md`, `pk_pair.py` and `bringup.py` updated with the decisions and the final digests; `pk_pair.py` already existed and `diagnostic.tcl` already covered the PK requests.
5. Done 6 December 2026: Gate 5 signed off by the lead (Vinh Thanh Nguyen) on 6 December 2026 for the prepared 26-load A2 plan. The sign-off approves the plan only; it authorizes no JTAG load, and each load still needs its own authorization.
6. Per-load lead authorization for each JTAG load, when a board is connected.
