# C3 R4 addendum

Production RTL is pinned at 4da1d20. R4 (28a37e2), its 48-run matrix,
mutation campaign and scores remain historical evidence. The addendum
contains only the three Verilator watchdog replays and the independent
isolation recovery witness.

## Verilator watchdog replays

The fixed native watchdog was 600 seconds for all six invocations. Each
mutant replay followed its own passing smoke control using the R4
ping-pong bank, seed 1 and ideal backpressure. The original cases had
timed out at 300 seconds. A replay kill requires native exit 0, exactly
one parseable C3_RESULT FAIL marker for the complete 144-job smoke shard,
at least one failure counter and an exact expected named diagnostic.
Diagnostic text alone does not earn credit.

| Variant | R4 result | Clean replay | Addendum mutant replay | Native exit / marker | Expected diagnostic observed |
|---|---|---|---|---|---|
| `M05_state` | UNRESOLVED | PASS (31 s) | KILLED (392 s) | 0 / `C3_RESULT FAIL jobs=144 job_fail=84 sb_err=4987 sva_fail=7 sva_unexercised=0 cov=69/102 seed=1 bp=0` | `P_POOL_RESET_CLEAR`, `P_POOL_START_CLEAR` |
| `M21_busy_launch` | UNRESOLVED | PASS (32 s) | KILLED (405 s) | 0 / `C3_RESULT FAIL jobs=144 job_fail=90 sb_err=5893 sva_fail=5 sva_unexercised=0 cov=68/102 seed=1 bp=0` | `CHK_ACTION_COUNT`, `CHK_BUSY_START_REJECT`, `CHK_C_DATA` |
| `M15_gap_release` | UNRESOLVED | PASS (30 s) | UNRESOLVED (600 s) | 124 / `no result marker` | `CHK_RETIRE_BEFORE_ROW_B`, `P_NO_TILE_OVERLAP` |

The addendum column changes no R4 score or row. M15_outside_store remains
an invalid probe. It started a write while no payload was available, so
the physical HP0 boundary could never offer that prohibited AW. That
variant was not replayed here.

## PK-R-01 and PK-R-02 isolation recovery

The data-independent witness uses Hout=2, Wout=8, M=16, N=8, K=32 and
zero-valued Packed-A/B with legal VGU coefficients. The single pooled
row occupies 32 bytes. The test sees one HP0 AW and four W beats, with
zero payload and full strobes. After WLAST and before BVALID, it requests
isolation over AXI-Lite and waits until isolation is active before
offering the correct-ID OKAY B. This delay is normal responder latency.
The test requires both protocol fault and IRQ to stay deasserted,
with both DONE and ERROR IRQ sources enabled.

On the pinned design the late B drains physical forwarding, but the
isolation boundary does not deliver it to the core. Consequently the
pool can remain in E_WAIT with a pending emission and a live slot even
though the physical write is drained. The wrapper waits for a clean
boundary and the fence before isolation acknowledgement. The test then
issues RECOVER through the CSR and uses the actual controller recovery
acknowledgement to sample the pre-update pending bit, slot vector and
FSM independently. The next rising-edge sample is the first pre-update
observation after that synchronous clear edge, the P77 interpretation of
the PK-R-02 recovery deadline. All three dirty antecedents are mandatory.
A zero or unknown antecedent cannot supply witness credit.

The relevant pinned paths are npu_axi_isolation.sv (physical B retirement
and suppression while isolated), npu_platform_wrapper.sv (clean/fenced
isolation), npu_controller.sv (recovery acknowledgement independent of
the pool), npu_top.sv (acknowledgement routed to synchronous pool clear)
and npu_pool_pack.sv (E_WAIT and the recovery state update). The dropped B cannot complete the pool command through the core DMA. A single K chunk makes this trajectory independent of
ping-pong overlap.

| Engine | Bank | Pinned | Retention mutant |
|---|---|---|---|
| questa | pingpong | PASS (exit 0, `pending=0 live=0 fsm=0`) | KILLED (exit 0, `pending=1 live=1 fsm=2`) |
| questa | single | PASS (exit 0, `pending=0 live=0 fsm=0`) | KILLED (exit 0, `pending=1 live=1 fsm=2`) |
| verilator | pingpong | PASS (exit 0, `pending=0 live=0 fsm=0`) | KILLED (exit 0, `pending=1 live=1 fsm=2`) |
| verilator | single | PASS (exit 0, `pending=0 live=0 fsm=0`) | KILLED (exit 0, `pending=1 live=1 fsm=2`) |

All eight runs observed pending=1, live=1 and
FSM=2 (E_WAIT) on the acknowledgement edge before the state update,
with dirty credit 111. Every mutant emitted all three
clear diagnostics and a FAIL marker with clear_errors=111. All pinned
runs emitted a PASS marker with clear_errors=000. The named field
diagnostics are CHK_REC_ADD_PENDING_CLEAR, CHK_REC_ADD_LIVE_CLEAR
and CHK_REC_ADD_FSM_CLEAR.

The first Questa ping-pong run's native exit and markers were valid.
The launch parser initially left carriage returns in its marker strings.
The same saved transcript was reparsed with normalized line endings,
and its raw log hash was preserved.

PK-R-02 readiness remains open overall. The addendum separately reports
the acknowledged isolation recovery witness and the prior R4 finding
that soft reset can reach IDLE without a controller acknowledgement.
The lead still needs to decide the PK-R-02 deadline for IDLE, DONE and
ERROR. The new recovery witness does not adjudicate those soft-reset
paths or change the R4 mutation score. Gate 4 remains open.

## Reverification and immutable evidence

Run the tracked verifier from the repository root with the three local
evidence directories:

    python p3/09_pool_pack/dv/adapter/verify_r4_addendum.py obj_dir/c3-p76/r4-final obj_dir/c3-p76/r4-audit3 obj_dir/c3-p76/r4-addendum

It checks the c61df6a supplement ledger and both new ledgers at their
recorded source revisions. The shared verifier additionally requires
every SURVIVED mutation to have its full-shard payload: the exact
ordered job list, the endpoint split marker and a clean full-shard
result. Three controls were rejected: smoke-only, smoke relabeled as
full, and missing endpoint split marker. Reverification accepted 20
historical supplemental, six watchdog and eight recovery tickets.

The watchdog runner returned 1 because the gap-release replay timed
out. The recovery runner and evidence verifier returned 0. Raw logs and
ledgers are kept under the addendum evidence directory.

The following byte fingerprints compare the state before and after the
addendum. Each is the SHA-256 of a sorted JSON mapping from repository
relative path to file SHA-256.

| Protected inputs | Paths | Before = after SHA-256 |
|---|---:|---|
| tracked | 38 | `b2a39ce43cb1094fe4d573389d456a9a66b19eea82aaddc623f8eefe3bdda986` |
| frozen fixtures | 2566 | `1fa6fe34dcecfdec7b96de76ce0e59ae7fc2c5f18d9c3f56a60c657ba567a5c8` |
| r4 ledgers | 7 | `02378c79340d4f2d593d7cf16489621b921a2e82c99932475635d4627854837a` |

The RTL diff to 4da1d20 is empty. Production testbench, properties,
adapter, oracle and existing fixtures and evidence ledgers are intact.
The separate fixture, simulator transcripts and verifiable ledgers have
no qualification credit in the historical 48-run set.
