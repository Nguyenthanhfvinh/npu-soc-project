# P2-05 — Whole-NPU verification plan V0 R0

Status: executable Python regression plus planned VP/RTL/SoC verification. VP-01…VP-09 below are **verification work-package IDs**, not claims that a SystemC VP exists. PYTHON_EVIDENCE means the named installed tests exercise a limited behavioral obligation; PLANNED means no required hardware/software evidence exists. There is no aggregate hardware PASS in this package.

## 1. Entry conditions and sources

Require installed P1-02/03/04/05 and P2-01/02/03/04, unchanged ABI1.0, manifest integrity, generator checks and P2-04 INT-01…09 without skips in normal/-O. The [traceability JSON](traceability.json) maps every P0 baseline ID to concrete existing Python test methods (where applicable), required future gates and an explicit evidence gap. [Generated matrix](REQUIREMENTS_TRACEABILITY.md) is its readable view. No ad-hoc P0 IDs or hidden test renaming is allowed.

The [verifier](verify_handoff.py) executes suites in separate subprocesses, checks exact test totals, rejects skip/expected-failure/unexpected-success, captures command/Python/optimization/stdout/stderr/return code, fingerprints sources and logs, and checks prior manifests. No subprocess output is discarded as PASS merely because execution finished. `--check` validates saved evidence freshness; new source or spec changes require a new `--run`. Test absence or missing GCC is a failure of this handoff gate, not a verified skip.

## 2. Work packages and pass criteria

| Gate | Scope and required stimuli | Scoreboard/assertions and pass rule | Current evidence / gap |
|---|---|---|---|
| VP-01 | CSR reset/read/write/decode; all partial strobes; reserved bits; limits, 65536 boundary, addresses/ranges; W1C/START simultaneous completion | Compare every register and bus result against installed ABI/reference; no alias/truncation/side effects; full snapshot immutability | P2-01 Python/C, INT-09; Regbus RTL BFM and CPU decode OPEN |
| VP-02 | Signed negatives/extremes/random; K1/63/64/65/4096; M/N tails1/7/8/9/17/19; dirty padding; consecutive K chunks; CE hold PRIME/WAVE; collector stalls | Independent P1 golden for all C bytes/padding; one clear/tile; k_valid reads; no MAC before PRIME/full drain; held RAM/skew/PE/acc; collect words0..31 once | P2-02 and INT-01/02/03; actual SRAM/collector port RTL OPEN |
| VP-03 | AW before/after/together with W; slave waits WVALID; AR/R/AW/W/B stalls independently; <=16beats, page edge0xff8; legal SLVERR/DECERR and malformed LAST/premature responses | Independent channel monitor plus accepted address/beat scoreboard; stable VALID/payload; WSTRB/full beat; no 4KiB crossing; B after AW+WLAST; no DONE before final B | P2-03 + INT-03/04/05/07/08; arbitrary targets/ID/CDC/physical adapters OPEN |
| VP-04 | Pinned Cheshire system boots CVA6, accesses actual CSR, launches packed GEMM with low/high addresses, legal/rejected ranges, polling and IRQ | CPU output bytes match independent golden; no A/B corruption/out-of-range writes; actual cache visibility and device ordering; correct IRQ source | Python live data path only; CVA6/Regbus/AXI SoC and BSP OPEN |
| VP-05 | Reset at offered VALID/READYlow, ARstall/Rmiddle, AW/W either order, Wstall, Blast, CEheld and collector; stuck target; early/missing/late beats; stale completion after restart | Offer stable, one owner/accept, no subsequent stage/burst; C invalid on abort; no ghost DONE; FAULT_HOLD cannot be W1C/timeout bypassed; recovery requires physical isolation/outstanding proof | INT-06/07/08/09 + FSM unit; physical reset and hostile-target recovery OPEN |
| VP-06 | Single-owner driver, config/order, repeated jobs, ACK vs reset, delayed/masked IRQ, W1C concurrent event, error logging/timeout | Retain buffers until proven drain; capture code before ACK; no read-modify-write W1C; no stale success or lost pending IRQ; run on CVA6 | Host C header only; driver/interrupt/cache protocol OPEN |
| VP-07 | Versioned MLP FC1/FC2 and small CNN with im2col/bias/activation/pool/requant/CPU fallback | Bit-exact per-layer raw INT32 and quantized outputs against specified rounding/scales, final output and reproducible artifacts | GEMM shapes/P1-05 estimates only; complete MLP/CNN golden/runtime OPEN |
| VP-08 | Ideal/no-stall and stalled buses; CE holds; faults/abort; clocks separately identified; whole inference with CPU costs | Compare existing ledger/report under identical assumptions; record START-to-terminal vs enabled work and byte counters; no double collection or parallel-stall double count | Report --check, P1-05 and INT-01/02; physical counters/end-to-end timing OPEN |
| VP-09 | RTL lint/synthesis, technology wrappers, CDC/reset checks, target FPGA placement/timing and full workload | Reproducible tools/config/constraints, no unresolved correctness violations, constraints met and measured functionality; document resources/bandwidth/speedup rather than infer | No RTL/tool flow/FPGA evidence; OPEN |

## 3. RTL assertion obligations (planned, no SVA files claimed)

| ID | Property | Work package |
|---|---|---|
| SVA-01 | cmd_valid&&!cmd_ready implies next offered VALID/payload stable, including soft reset; retained offer eventually accepts only under stated readiness assumption | VP-01/05 |
| SVA-02 | At most one accepted stage owner; completion requires prior acceptance and matching kind/owner; no accept/complete same edge | VP-01/05 |
| SVA-03 | No newly generated stage/burst after abort/fault; earlier offered transaction remains stable until accepted/drained | VP-03/05 |
| SVA-04 | Each AXI source holds VALID/payload independently; address geometry legal at offer; AW/W may advance independently | VP-03 |
| SVA-05 | B only retires after AW and all W; R count/RLAST exact; failure never produces success | VP-03/05 |
| SVA-06 | Final successful B and local completion precede DONE; intermediate tile/fault/reset never produces DONE | VP-03/05 |
| SVA-07 | CE=0 holds whole compute/read domain; accumulator clear once/tile; chunk sums preserved; invalid lanes never contribute | VP-02 |
| SVA-08 | Full input stage validity required before COMPUTE; all K complete before COLLECT; all32 C words committed before WRITE_C | VP-02/03 |
| SVA-09 | Pre-edge CSR legality/readback; set dominates W1C; IRQ mask does not clear pending; terminal ACK preserves specified state | VP-01/06 |
| SVA-10 | FAULT_HOLD keeps owner and blocks re-arm until authentic platform isolation proof; local timeout/reset/W1C insufficient | VP-05 |
| SVA-11 | Snapshot stable while owned; whole DMA span allowed, no overflow/truncation/overlap; counters represent cap65536 | VP-01/03 |
| SVA-12 | Reset/isolation sequencing prevents unowned writes and stale completions across restart; verify physical outstanding accounting, not Python epoch alone | VP-05/09 |

Separate safety from liveness. No finite completion bound is valid against a permanently unready target without a declared fairness/latency assumption. Simulated timeout reports failure and preserves ownership; it must not be an assertion escape hatch. Assertion reset-disable conditions must not hide violations during soft reset or live traffic; platform reset exemption needs isolation proof.

## 4. Scoreboards and coverage plan

Use independent arithmetic/address oracle from P1-03, plus P1-02 arithmetic for cross-check; do not use DUT C or DUT plan as expected results. Scoreboard every accepted action tuple `(kind,tile,chunk,addr,size)`, AXI address/beat/response, local buffer validity, accumulator clear and C word commit. Compare actual write-observed DDR and untouched input images. Track in-flight owner, error/reset cause and last successful B; a partial trace can be protocol-valid while the job is incomplete.

Functional coverage bins: every stage/state, kind × ready hold, kind × reset, read/write × response code, AW/W acceptance orders, fault × tile0/later, K boundary/tail, M/N padding, page offset0/0xff8, pre-/post-completion MMIO races, IRQ mask/pending combinations, FAULT_HOLD × attempted ACK/START/reset/recovery. Close cross coverage for meaningful reachable combinations, documenting unreachable bins and assumptions. Python directed tests are seeds, not coverage reports.

RTL unit and integrated regressions must report seed list, tool/revision, assertion failures, coverage bins hit/missing and waveform/trace of failures. Random seeds are reproducible and failures minimized. All mandatory bins/properties require reviewed evidence or an explicit justified waiver; a code coverage percentage alone does not pass a protocol obligation. No RTL coverage percentage is reported now.

## 5. Execution and evidence

Run `python p2/05_soc_integration_verification/verify_handoff.py --run`, then `--check` in normal/-O. Six suites yield 15/28/38/63/51/5 each mode. The 51 already includes nine INT and P2-02 already includes its cross-stage groups; do not add standalone duplicates into a unique-test count. Generated ABI and DMA report are checked, never overwritten in sibling packages. P1-05 tests compare committed CSV/JSON to fresh reports.

The report records source/spec/header/manifest fingerprints, local document fingerprints, log hashes and actual suite summaries. It is a reproducible local integrity record, not a signed attestation or physical proof. Full historical regression logs remain in their original packages. New P2-05 logs live only in this folder; earlier manifests and source remain immutable.

## 6. Exit criteria and next phases

P2-05 **documentation/Python evidence gate** closes when all P0 IDs and eight P2 decisions are accounted for, selected contracts agree with installed models/schema, links/Mermaid/generated matrix validate, and all registered suites/generator checks pass with no skip in both modes. The handoff status is CANDIDATE with explicit OPEN gates, not complete P2 physical sign-off.

P3 prepares a V0-aligned golden/vector set and SystemC/TLM VP under the same ABI, including complete quantized MLP/CNN conventions. Existing Python engines are reusable evidence; do not relabel them as a completed VP. P4 implements/tests RTL and closes unit assertions/BFM/SRAM obligations. P5 pins Cheshire/CVA6, map, cache, IRQ and physical reset/isolation, then verifies real firmware submissions. P6 closes runtime/fallback and MLP/CNN outputs. P7 closes FPGA timing/resources/performance. The numbering follows the P0 baseline; some planning/prototyping can overlap, but evidence remains assigned to its actual level.

Resolve [PLAT-01…08](INTEGRATION_DECISIONS.md) before claiming their respective system gates. Any change of arithmetic, packing, stage order, CSR ABI or reset policy requires corresponding contract/version, vector, matrix and regression updates. Synthetic address constants and optimistic cost ledgers cannot close platform decisions.


## Technical cleanup — 2026-10-18

The 12 planned SVA obligation groups now have executable checks in p4/assertions and local RTL modules, plus actual Verilator golden/CSR replay and generic synthesis. See p4/ASSERTION_MAPPING.md at root for implemented safety checks and remaining physical/formal boundaries. PLAT decisions now select an explicit hardware isolation handshake; arbitrary permanently stalled fabric, real cache/PLIC visibility and board timing still require SoC/FPGA gates.
