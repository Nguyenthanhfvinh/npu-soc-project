# Window generator mutation plan

Run the unmodified DUT first. Bind the same compiled observation contract and use the frozen stimulus, checks and seeds for every mutant. Apply one change at a time in an isolated build, record the change and its affected requirements, and retain the first failing case, seed, diagnostic and waveform. A compiled mutant is killed only by a targeted functional or protocol failure. Compile/elaboration failures, unrelated assertions and indeterminate timeouts require triage. Equivalent or unreachable mutants require a proof and human review before exclusion.

| ID | Mutation | Expected detection and first witness |
|---|---|---|
| M01 | Reverse the bytes in each committed word | `CHK_A_DATA` on VALID coordinate ramp. WG-T-01 and WG-A-01. |
| M02 | Swap tap axes or reverse tap order | `CHK_A_DATA/C_DATA` on impulse and non-square geometry. WG-T-02. |
| M03 | Use padded channel-group width as Cin, or skip byte scatter at group wrap | `CHK_A_DATA` on Cin=13 or 57. WG-T-01/03. |
| M04 | Drop lane carry into the next output row | `CHK_A_DATA` on MNIST VALID or Wout=11 SAME. WG-A-02. |
| M05 | Permit a stale byte when applying spatial padding or an M-tail mask | `CHK_A_DATA` on signed extrema, border padding or `tails1`. WG-A-02. |
| M06 | Apply the N-tail mask to A, or advance the A origin at the next N tile | `CHK_A_DATA` on `tails1` or any two-N-tile job. WG-A-02. |
| M07 | Advance u and skip or duplicate the last A commit | `CHK_A_ADDR/A_COUNT` at Cin=57. WG-A-03. |
| M08 | Substitute physical bank 0 for bank 1, or use wrong K-chunk parity | `CHK_BANK_PARITY` in ping-pong with Cin=57. WG-A-03/04. |
| M09 | Raise A ready on the first word or bypass the B-ready wait | P28/P29, active-bank write detection or output mismatch. Add exact A/B ready and launch observations before attributing a kill. WG-A-04. |
| M10 | Leave row tags or partial state valid across abort/restart | `CHK_A_DATA/SRC_BEATS` with complementary same-address input, or P31 on a late commit. WG-R-01/02. |
| M11 | Lose a final R beat or publish a partially scattered row | `CHK_A_DATA` on 512+ byte and irregular rows under random stalls. A timeout alone does not identify the defect. WG-F-01 and WG-R-01. |
| M12 | Re-fetch rows for each nt/q, or skip the shared aligned boundary beat | `CHK_SRC_BEATS` on multiple chunks and phase-shifted rows. WG-F-01. |
| M13 | Omit splitting at 4 KiB or mutate a held request | P8–10 or P15–16 with `addr_ff8/addr_pages` and randomized stalls. WG-F-02. |
| M14 | Direct an expanded-A write to DDR | P24 or guard check. WG-F-02. |
| M15 | Enable WG on reset, accept partial geometry write, or drop CSR reserved-bit masking | P54 and directed CSR response/readbacks. WG-C-01 and WG-I-01. |
| M16 | Use live geometry or replace active context on a busy START | `CHK_A_DATA/C_DATA` and `CHK_BUSY_START_REJECT` on `restage_busy`. WG-I-02. |
| M17 | Swap reason priorities, validate after DMA, or ignore rounded suffix | P25/P33 and `CHK_ERROR_CODE/WG_REASON/REJECT_QUIET` across conflicting B-D7 cases. WG-V-01/02. |
| M18 | Ignore TRIM_K for WG B, or apply it to change valid A length | `CHK_B_BYTES/A_COUNT` with same-data D2 pairs. WG-C-02. |
| M19 | Count physical row commands as public actions | `CHK_ACTIONS` when the terminal index changes. An additional per-cycle check is needed for transient incorrect indices. WG-C-03. |
| M20 | Issue DONE before the final successful B response | Delayed final B and an explicit terminal-response causality property. The latter is pending. WG-A-04. |

Part 1 runs only the deliberately inert compile stub. Part 2 must run the real baseline and mutation sweep with evidence under both supported simulator modes, report killed, survived, equivalent and unresolved counts and list the score per requirement. The project requires human-reviewed SVA, real simulation results and at least 85% Yosys mutation score per signed-off requirement.

## Part 2 R2 variants

The source-level runner lists each distinct edit, frozen witness and accepted diagnostic. M09,
M09B and M09L respectively perturb A publication, B publication and the controller's B wait.
M10, M10P and M10F perturb row tags, the partial word and buffered-beat state. M17, M17G and
M17D test the rounded source endpoint, geometry reason priority and premature launch.
M21 through M33 add lane rotation, tap-axis, capacity, scratch address, legacy mux, trim,
action count, staged geometry, busy START, abort, publication and traffic variants.
The R2 report distinguishes diagnostic rates from requirements approval.

WG-S-01/02 and WG-P-01 entries in this runner exercise subsystem-facing contracts. Firmware
publication barriers, layer selection, staging time and image-level performance require
system evidence. The Yosys runner exports a deterministic leaf sample and first checks an
unmutated netlist with the same observations. Sample results carry no requirement-level credit.
