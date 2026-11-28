# P2-04 — Command FSM, Soft Reset, Fault Isolation & Drain (NPU V0)

**Revision:** R1 (2026-10-15) — handshake / reset / ownership / W1C fixes  
**Status:** MAS / R1 FSM plus installed live Python binding. INT-01?INT-09 PASS normal/-O. **NOT** RTL verified, not physical reset proof; P2-05 not started.  
**ABI:** Preserve installed P2-01 ABI **1.0 / 25 registers**. No additional MMIO offset or changed bitfield is proposed here.  
**Dependencies:** P1-03 R1 action-plan/layout; P2-01 ABI 1.0; P2-02 R1 compute/collector completion; P2-03 R1 AXI DMA handshake/error/drain implementation. Installed sources are bound directly by controller_fsm_live_integration.py; no replacement FSM/DMA is introduced.  

## 1. Objective and boundaries

One NPU job at a time. The controller sequences packed INT8 GEMM chunks in an 8x8 output-stationary array with INT32 C results. It MUST prevent new stages after abort/error, and MUST NOT signal DONE until **the final WRITE_C stage has received a successful complete write response from the DMA adapter**.

**Included in Python R1:** single stage at a time, one-stage-at-a-time valid/ready, identity/epoch matching, independent handling of stale completion and fresh acceptance on the same tick, held pending VALID across SOFT_RESET, preserved FAULT_HOLD ownership, CSR event-level reset/ack semantics, fail-closed protocol fault, lossless stage scheduling.  
**NOT included:** full P2-01 register implementation, a physical AXI BFM/VIP, AXI signals, SRAM timing, actual reset synchronizers, hardware recovery of malformed bus traffic, IRQ routing through CVA6/Cheshire or cache coherence. The provided `Completion` is a *trusted assertion supplied by a properly verified adapter*; accepting it in Python cannot establish AXI safety.

## 2. Block diagram

```mermaid
flowchart TB
    CPU["CPU / P2-01 ABI 1.0"] --> FSM["P2-04 R1 Controller FSM"]
    FSM -->|"stage_valid and payload held across reset"| OFFER["Offered Action Register"]
    OFFER -->|"valid and ready acceptance"| OWNER["In-flight Stage Ownership"]
    OWNER --> DMA["P2-03 DMA / P2-02 Compute"]
    DMA -->|"done / fault / quiesced callback"| FSM
    FSM --> QUIESCE["QUIESCE: retain offered or owned stage"]
    QUIESCE -->|"safe accepted drain"| IDLE["SOFT_RESET cleanup and IDLE"]
    FSM --> HOLD["FAULT_HOLD: retain ownership"]
    HOLD -->|"external verified isolation only"| REC["ERROR or reset IDLE"]
    FSM -->|"terminal events"| IRQ["P2-01 W1C DONE/ERROR: preserve IRQ enable and rejection"]
```

Editable diagram is in `diagrams/P2_04_CONTROLLER_FSM.mmd`.

## 3. Command sequencing (frozen V0 order)

Let `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)` and `N_actions=T*(3Q+2)`.

For each flattened output tile `tile=0..T-1`:

```text
for chunk = 0 .. Q-1:
    READ_A  tile, chunk, A_BASE + (tile*Q+chunk)*512, 512
    READ_B  tile, chunk, B_BASE + (tile*Q+chunk)*512, 512
    COMPUTE tile, chunk, no DDR address
COLLECT tile, chunk=-1, 256-byte local C collection
WRITE_C tile, chunk=-1, C_BASE + tile*256, 256
```

P1-03 `dma_plan()` includes COMPUTE/COLLECT, with reserved `addr=-1` for internal stages; `Controller.action()` matches the complete `(kind,tile,chunk,addr,size)` tuple in the cross-check. This sequence **does not** require storing a 65,536-entry hardware command array: generate stages with tile/chunk/op counters.

Current request validation is delegated to the frozen P2-01 implementation. The standalone stage model duplicates the project P1-04 R1 dimensional/address guard only for self-testing:
`1<=M<=1024`, `1<=N<=256`, `1<=K<=4096`, `N_actions<=65536`, 8-byte alignment and nonoverlapping 64-bit A/B/C packed spans. In P2 integration, **the P2-01 ABI/error code mapping remains authoritative**. Do not add a new CSR.

## 4. Internal stage-level handshake and completion

| Conceptual signal | Producer -> consumer | Requirement |
|---|---|---|
| `stage_valid` + full latched action | Controller -> chosen subsystem | Hold all fields constant until a `valid && ready` acceptance edge |
| `stage_ready` | Chosen subsystem -> controller | One stage accepted once; no further stage while one is in flight |
| `stage_kind, tile, chunk, addr, size` | Controller -> subsystem | Match P1-03 packed layout and P2-03 DMA action tuple |
| `stage_done` | Subsystem -> controller | Success only when subsystem's completion contract is met |
| `stage_error` | Subsystem -> controller | Fail terminally; C may be partially written, do not claim DONE |
| `stage_quiesced` | Subsystem -> controller | True only when no outstanding ownership/transfers related to the stage remain |
| `stage_abort` | Controller -> subsystem | Stop future bursts/actions; drain offered/accepted work per P2-03 policy |
| `irq_done/error` | Controller event -> P2-01 IRQ | Sticky IRQ handling/W1C via **existing** ABI 1.0 |

The reference uses an internal `(epoch, stage_index)` identity to reject stale callbacks after reset; **this is NOT an AXI ID and is NOT an additional ABI field**. Actual RTL must guard stale `done/error` pulses with stage busy/ownership/ready state (or a proven equivalent). `stage_done` must not accidentally count a completion from an earlier reset/job.

- For READ_A/READ_B: `stage_done` means all required data is committed to the appropriate scratchpad, no read fault, and last legal R/RLAST accepted.
- For COMPUTE: full valid-K skewed wave drained; CE stalls do not consume logical compute work.
- For COLLECT: all 32 packed output buffer 64-bit writes are complete.
- For WRITE_C: last AXI BRESP handshake accepted and OKAY, **not merely WLAST handshake**. P2-03 R1's independent AW/W handshake rules remain intact.

## 5. FSM and result validity

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> RUN: valid START + snapshot
    RUN --> RUN: accepted stage / successful completion / next action
    RUN --> DONE: final WRITE_C success and quiesced
    RUN --> ERROR: stage failed but fully quiesced
    RUN --> QUIESCE: SOFT_RESET during accepted stage
    RUN --> QUIESCE: SOFT_RESET with pending offered VALID
    RUN --> FAULT_HOLD: protocol fault or unproven quiescence
    QUIESCE --> QUIESCE: held VALID waits READY, then accepted stage drains
    QUIESCE --> IDLE: accepted offered stage safely drained
    QUIESCE --> FAULT_HOLD: no proof of safe drain
    ERROR --> IDLE: ERROR W1C ack (retain IRQ mask/reject)
    DONE --> IDLE: DONE W1C ack (retain IRQ mask/reject)
    FAULT_HOLD --> ERROR: verified external recovery, not aborting
    FAULT_HOLD --> IDLE: verified external recovery with pending SOFT_RESET
```

States in the diagram are **logical MAS states**, not imposed RTL state encodings. `RUN` encompasses abstract loading/compute/collect/store stages and can later be split into substates.

### 5.1 Status, IRQ and START policy

- Exactly one active job. `START` while active or terminal-but-unacknowledged is rejected without changing current stage.
- DONE only on final `WRITE_C` successful, quiesced completion. Pending DONE exists independently of IRQ enable; enabling the existing DONE IRQ mask then asserts the level IRQ until acknowledged.
- ERROR only if a failed stage has safely quiesced; a **FAULT_HOLD** state is necessary if malformed RLAST, unaccounted AXI transaction, or uncertain isolation prevents safe re-arming. Sticky error event may be visible, but W1C must **not** bypass this hold.
- `C` written before a fault/reset may remain in DDR, but the **whole output is invalid**. No implicit memory rollback or atomicity is promised.
- CPU cache maintenance and memory visibility after DMA stay subject to SoC memory integration, as in P1-01.

### 5.2 Soft reset vs hardware reset

**Soft reset (programmatic cancellation), R1:** In IDLE/DONE/ERROR, clear job/config/status, **both IRQ enables** and sticky COMMAND_REJECT immediately, matching the P2-01 semantics reported by the project owner. In RUN, whether or not the current action has handshaken, enter QUIESCE. A stage that was already **offered with VALID** is latched as `pending_abort_offer`; keep its full `(kind,tile,chunk,addr,size,token)` and `VALID` stable until `READY` handshake, then retain `inflight` ownership while the adapter drains/aborts. Only a proven `quiesced=True` completion can finish this ordinary soft reset. Do not issue any subsequent action. If the adapter cannot accept the held offer, QUIESCE may wait indefinitely: RTL must define an explicit safe cancellation handshake or acceptance path before sign-off (not implemented here).

**DONE/ERROR W1C acknowledgement (not reset), R1:** clears terminal DONE/ERROR status and re-arms IDLE, **without clearing IRQ enable or sticky COMMAND_REJECT**. A separate command-reject W1C operation (`w1c_reject()` in the behavioral model, with register mapping delegated to P2-01) or SOFT_RESET may clear rejection. Launching a subsequent successful START does not silently clear a prior rejection. W1C simultaneous set/clear precedence remains governed by the actual P2-01 ABI and needs direct integration tests.

**Protocol failure or unbounded stall:** If drain cannot be proved (e.g. malformed RLAST with no recoverable protocol boundary), enter FAULT_HOLD. Time elapsed or a Python callback alone is *not* sufficient hardware evidence for quiescence. Physical implementation must define an isolation/recovery protocol with SoC reset/AXI fabric owners, or require higher-level SoC reset with no live transactions. **Do not simply reset AXI manager flops while requests are outstanding.**

**Hardware reset:** The model does not assert that asynchronous `rst_n` safely aborts traffic. RTL/SoC must implement reset sequencing and boundary isolation. Verify reset in read/write active, stalled AR/AW, stalled R/B and partial W; require no ghost DONE and no unowned writes after isolation.

## 6. Critical invariants / RTL SVA plan

| ID | Invariant | Verification gate |
|---|---|---|
| FSM-01 | No newly generated stage after QUIESCE/FAULT_HOLD; a previously offered stalled VALID may remain asserted until accepted | Directed reset/fault + assertions |
| FSM-02 | Stage payload held through backpressure; accepted at most once | Random stage_ready stall |
| FSM-03 | Done only after final successful WRITE_C / final B | AXI BFM monitors BVALID/BREADY and response |
| FSM-04 | No stage advance after fault or abort | Multi-stage fault injection including tile > 0 |
| FSM-05 | Stale completion from previous epoch cannot advance current stage | Reset plus late callback/intrinsic handshake tests |
| FSM-06 | Full `(kind,tile,chunk,addr,size)` matches P1-03 | Cross-stage action scoreboard |
| FSM-07 | IRQ pending independent from mask; terminal ack re-arms only after quiescence | Regbus W1C simultaneous event tests |
| FSM-08 | `FAULT_HOLD` cannot re-arm until *verified* isolation | malformed RLAST + reset/fault |
| FSM-09 | No changes to P2-01 ABI 1.0 / 25 CSRs | Run `generate_abi.py --check`, C11 smoke test |
| FSM-10 | V0 zero-padding masks and INT32 output unchanged | Per-tile DDR scoreboard from P2-02/03 R1 |

## 7. Verification evidence (this package)

- `controller_fsm_reference.py`: event/clock-indexed stage handshake and cancellation model. No RTL or physical AXI simulation.
- `tests/test_controller_fsm.py`: **42 unit tests**: original 25 updated to honor held pending offer, plus 17 R1 regression tests for concurrent stale completion/handshake, reset with VALID stalled, FAULT_HOLD ownership, IRQ enable and rejection W1C policy, and invalid completion without partial commit.
- `test_against_p103.py`: **5 crosscheck groups**, requires installed P1-03 R1 source; runs full tuple comparison for FC, Conv, tails, max K, and 32 deterministic shapes. Raises error (not SKIP) if dependency missing.
- Tests must pass in Python normal and `-O`. Traceable test log and SHA256 generated.

**Local installation:** P2-01/P2-02/P2-03 R1 sources are available in this project and their unchanged baseline suites were rerun. The new FSM is now directly bound to those actual models; INT-01?INT-09 exercise data, ownership and real MMIO/engine events. See LIVE_INTEGRATION_REPORT.md. The live adapter uses P2-04 acceptance, actual P2-01 CSR, P2-03 DMASession/ImageMemory and P2-02 TileWave directly. Full tuples and actual DDR bytes are scored under reset/error/stall injection; it does not substitute the older runner sequencer for P2-04.

## 8. P2-04 integration checklist

The Python binding below is now implemented and covered by INT-01…INT-09. See the current [completed checklist](P2_01_P2_03_R1_INTEGRATION_CHECKLIST.md) and [live evidence](LIVE_INTEGRATION_REPORT.md). Physical ownership/isolation and RTL obligations in these items remain open; the original standalone-only limitation no longer describes current software integration.

1. Confirm `p2/01_register_abi_interfaces/` ABI 1.0 schema/header checksum; use its exact status, W1C and write protection rules.
2. Bind `stage_valid/stage_ready` at P2-03 R1 burst-safe action acceptance. Keep AW/W independent.
3. Convert P2-03's `quiesced` result to an internal completion **only when demonstrably safe**. Its reported `protocol_fault` and `quiesced=False` MUST force FAULT_HOLD.
4. Map COMPUTE/COLLECT to P2-02 R1 and confirm `ce=0` freeze and drain-on-abort rules.
5. Reproduce FC 1×10×1352 and Conv2D 676×8×9, and 17×19×65 with the same bytes, addresses and logical C golden reference.
6. Run early-RLAST, missing-RLAST, extra/early BRESP, AW/W independent handshakes, busy-start, reset-in-READ, reset-in-WRITE_C, partial-C error, old `done` after reset.
7. Record both function pass/fail and the exact hardware/RTL outstanding ownership facts; stage-level success alone does not prove physical drain.

## 9. Source provenance

**Existing project design contracts (user supplied / earlier revisions):** P0 V0; P1-03 R1; P1-04 R1; P2-01 ABI 1.0; P2-02 R1; P2-03 R1 installed source. The original 42 unit tests cover the R1 FSM. Added nine INT cases connect that FSM to actual installed CSR/compute/DMA, with separate unchanged baseline logs for those source revisions.

**External specifications/references:**
- Arm AMBA AXI4 protocol: https://developer.arm.com/documentation/ihi0022/latest
- Cheshire SoC architecture: https://pulp-platform.github.io/cheshire/um/arch/
- PULP iDMA backend: https://pulp-platform.github.io/iDMA/architecture/backend/

These sources justify AXI's independent channels and the existence of Cheshire's integration fabric; V0 stage sequencing and FAULT_HOLD reset policy are **project design proposals**.

## 10. R1 review closure and non-claims

| User review finding | R1 change | Evidence |
|---|---|---|
| P1 stale completion swallows `valid&&ready` | Pre-edge stage offer captured; stale callback does not short-circuit stage acceptance; simultaneous newly accepted completion cannot retire stage | `test_r1_p1_stale_completion_does_not_swallow_new_handshake`, `test_r1_no_same_edge_new_accept_and_complete` |
| P1 soft reset retracts stalled VALID | QUIESCE retains pending offer/VALID and full payload until handshake; then waits safe drain | `test_abort_pending_unaccepted`, `test_r1_p1_reset_pending_offered_valid_stall_held` |
| P2 FAULT_HOLD drops ownership | Matching callbacks in FAULT_HOLD leave `inflight` untouched; only isolated recovery can release | `test_r1_p2_fault_hold_retains_ownership_on_matching_quiesced` |
| P2 ACK/reset ABI mismatch | Separate terminal W1C/ack and SOFT_RESET flows; reject sticky until explicit W1C/reset; IRQ mask reset on SOFT_RESET | `test_r1_p2_done_ack_preserves_rejection_and_irq_mask`, `test_r1_p2_reset_clears_irq_enables_only_after_quiesce` |
| README mentions missing manifest | `SHA256SUMS.txt` actually packaged at root **and** P2-04 folder | release manifest verification |

**Integration limitation:** Exact P2-01/02/03 sources and ABI JSON are now available locally. Their own regressions and the new nine live INT cases pass in both modes. The Python FSM-to-CSR/AXI/compute gate is closed; physical drain correctness and RTL sign-off remain OPEN. See LIVE_INTEGRATION_REPORT.md for current evidence and LOCAL_UPDATE_REPORT.md for import history. R1 `w1c_reject()` is an event abstraction and does not define a new software-visible CSR.

## 11. Live Python binding and gate closure

The actual modules are composed in [controller_fsm_live_integration.py](controller_fsm_live_integration.py); [test_controller_fsm_live.py](test_controller_fsm_live.py) defines INT-01?INT-09. Controller.step owns acceptance, and only an accepted action can begin an actual DMASession/TileWave operation. Real engine results alone provide matching successful completions. CSRController retains its original software-visible counters/plan as a checked ABI view, not the issue authority. No upstream source or ABI encoding is changed.

The [live report](LIVE_INTEGRATION_REPORT.md) specifies the nine-case matrix, actual source identities, MMIO ordering and collector limitations. FAULT_HOLD projects to existing BUSY|QUIESCE plus ERROR IRQ/code; the still-latched fault dominates W1C and START cannot re-arm. Private CSR error/phase projection is adapter glue for this previously unmapped logical state, not a new CSR implementation. Explicit verified-isolation stimulus calls the existing FSM recovery gate without rewriting the real DMA object's quiesced flag.

Evidence: 9/9 INT normal/-O, zero skips; discovery 51/51 includes original 42 plus the same nine; P1-03 5/5 groups and unchanged P2-01/02/03 baselines 28/38/63 pass in both modes. The selected Python live gate is closed. Collector stays the existing batched 32-write model, and cycles are a local control/cost ledger, not physical SoC timing. Existing section 6 RTL obligations, real isolation/recovery, arbitrary target/ID tests and platform verification remain OPEN. P2-05 whole-NPU MAS/verification synthesis has not been started.


## Technical cleanup — 2026-10-18

Recovery uses typed `IsolationPins` samples via `isolation_edge`, matched to the current owner. Two consecutive identical qualified samples require isolate_req, fabric_isolated, old_responses_blocked and domain_reset_done for FAULT_HOLD. Interrupted/incorrect/zero-count-only evidence cannot release. Physical implementation uses a separate supervisor register/signal protocol in `platform/cheshire_v0/ISOLATION_PROTOCOL.md` (project root). This supersedes the earlier simulated report_verified_isolation boolean; core ABI1.0 remains unchanged.
