# Coverage witnesses

Each job lists the bins it can witness in the generated `job.txt` and `manifest.json`. The scoreboard credits those bins on a clean result. The manifest records all rejected descriptor classes with their expected error and reason. Dynamic coverage counters count observations in the running testbench. Part 2 must review required closure using the integrated adapter and the actual run results.

| Bin family | Legal witnesses or exclusions |
|---|---|
| Cin, capacities 15 and 16, reject 17 | Full `cin001` through `cin128` at W=8 SAME. W=40 and Cin=24 uses 15 words per slot. W=8 and Cin=128 uses 16. W=136 or Cin=129 at the opposite minimum uses 17 and rejects. |
| (Wout=8), VALID/SAME, minimum height, widest W | W=10 VALID and W=8 SAME. `e_wout7_valid` and `e_wout7_same` reject. Full W=12/H=3 VALID and W=64/H=1 SAME witness Hout=1. W=128/Cin=8 reaches the width limit. |
| Data, padding, taps and straddles | Signed extrema from the W=11/Cin=13 cases, full `impulse0` through `impulse8` by tap-specific weight, VALID Wout=26, and SAME Wout=11. Wout divisible by 8 excludes M-tile row straddles because each row begins on a tile boundary. Wout ≥8 also excludes a single M tile crossing two row boundaries. |
| M/N residues and N replay | `tails0` through `tails7` give M=3(8+tail) and N=8+tail. Multiplication by 3 permutes residues modulo 8. Other cases include one N tile and N>8 with distinct B data per N tile. |
| K index, vk and bank selection | Full Cin sweep generates every final vk from 1 to 64 because gcd(9,64)=1. Cin=57 yields vk=1, Cin=7 yields 63, and Cin=64 yields 64. Multi-chunk jobs exercise k=63/64 and both q parities. In single-bank mode physical bank 1 and legal A writes during active compute are excluded by the architecture. |
| Row-start phases, minimum/large rows, pages and suffix | W=9/Cin=3 has 27 bytes per row. W=11/Cin=13 yields 143 bytes, and W=128/Cin=8 yields 1,024. The full sweep of named geometries includes 8, 512 and >512 bytes per row. `addr_ff8` and `addr_pages` exercise page splits. `aper_last`, `aper_over` and `b_in_suffix` check aligned region and suffix boundaries. The corrected `b_after_suffix` puts B immediately after the live rounded A allocation. Starts for rows with row size a multiple of 8 have phase zero exclusively. |
| Controls and output | `g*_t0p0/g*_t1p1` hold tensor and weights fixed across D2 settings. `x_*` covers individual trim/pipe and ignored broadcast. `legacy_raw*` stages invalid geometry with WG off. `vgu_relu`, `vgu_none_d2`, and `fixed_{legacy,wg}` cover output modes. VGU with N>32 and dual output mode are rejection witnesses. |
| Core error and geometry reason | Both campaigns have 26 rejected descriptors spanning codes 1/2/3/4/9 and reasons 0/1/2/3. `e_empty_and_rowcap`, `e_rowcap_and_mismatch` and `e_misalign_and_geom` exercise precedence. A CSR pad bit encodes exactly 0 or 1, so unsupported software padding is outside the CSR-level state space. |
| Epoch, busy and abort | `pat_a/pat_a_inv` reuse addresses with complemented input. `abort_mid/after_abort` stop and restart at the same addresses. `restage_busy` exercises geometry staging with the active descriptor and busy START rejection. |

The random matrix uses independent xorshift streams for ARREADY, gaps before RVALID, AWREADY, WREADY, delays before BVALID and Lite driver delays. Qualification replays ideal and randomized mode with seeds 1, 2 and 3 per simulator and bank mode. For standalone stub sanity, these switches exercise harness paths only. The stub makes no HP0 requests.

| Dynamic signal or property family | Expected integrated witness |
|---|---|
| HP0 AR/AW/W held under backpressure | Random transport, large row and raw C jobs. The dynamic counters record actual stalled offers. Ideal AR/AW/W stalls are observed when present, with randomized runs supplying required closure. |
| Lite B/R held under backpressure | The directed sequence samples VALID while READY is low, then holds back acceptance while it offers a second request. |
| Lite AW/W/AR held under backpressure | A second legal write or read is offered while the bridge holds the first response. The request remains stable until accepted. |
| HP0 R/B held under backpressure | The lead excluded legal-response stall antecedents from the qualification matrix. P_R_STABLE and P_B_STABLE still run on every stall, including malformed traffic. The malformed RID drain must witness an R stall in the fault suite. |
| HP0 READY on legal offers | P_LEGAL_R_READY and P_LEGAL_B_READY must each execute and pass in every matrix run. TME and isolation preludes, independent response gaps and zero through four read credits exercise readiness. A malformed offer closes classification on both channels until completed recovery or reset. READY-drop controls exercise a clean history and scored successor jobs require legal R and B offers after recovery. |
| AR lengths and boundary | W=8/Cin=1 gives a 1-beat row. `addr_pages` gives long 16-beat bursts and a page-ending burst. |
| Multiple outstanding and R gaps | `addr_pages` uses DMA_PIPE and 1,024-byte rows. Delaying R can accumulate read credits with sufficient pressure. Maximum outstanding is a measured runtime cover item. Serial transport excludes multiple outstanding. |
| Two-bank overlap | Non-final multi-chunk `cin057` or a similar wide-K job may commit to the alternate bank while compute is busy. Single-bank mode excludes this overlap. |
| Rejected, normal and staged CSR paths | Directed CSR reset/probe accesses, legal jobs, every B-D7 rejection case and `restage_busy`. |

The generated bin union proves that a candidate stimulus exists. It cannot prove observation of the events. The proposed `vk=32` witness is Cin=32 in full. A legal shape at the upper geometry limits need not satisfy the action budget at high N, so the sweep holds M and N modest.
