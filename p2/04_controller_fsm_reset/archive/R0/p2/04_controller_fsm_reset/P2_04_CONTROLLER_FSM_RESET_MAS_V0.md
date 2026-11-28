# P2-04 — Command FSM, Soft Reset, Fault Isolation & Drain (NPU V0)

**Revision:** R0 (2026-10-15)  
**Status:** MAS / independently tested Python stage-event model. **NOT** RTL verified, not physical reset proof.  
**ABI:** Preserve installed P2-01 ABI **1.0 / 25 registers**. No additional MMIO offset or changed bitfield is proposed here.  
**Dependencies:** P1-03 R1 action-plan/layout; P2-01 ABI 1.0; P2-02 R1 compute/collector completion; P2-03 R1 AXI DMA handshake/error/drain implementation (based on user's review report; R1 source not attached).  

## 1. Objective and boundaries

One NPU job at a time. The controller sequences packed INT8 GEMM chunks in an 8x8 output-stationary array with INT32 C results. It MUST prevent new stages after abort/error, and MUST NOT signal DONE until **the final WRITE_C stage has received a successful complete write response from the DMA adapter**.

**Included in Python:** single stage at a time, one-stage-at-a-time valid/ready, identity/epoch matching, CSR event-level behaviors, soft reset/quiesce at stage boundaries, fail-closed protocol fault, lossless stage scheduling.  
**NOT included:** full P2-01 register implementation, a physical AXI BFM/VIP, AXI signals, SRAM timing, actual reset synchronizers, hardware recovery of malformed bus traffic, IRQ routing through CVA6/Cheshire or cache coherence. The provided `Completion` is a *trusted assertion supplied by a properly verified adapter*; accepting it in Python cannot establish AXI safety.

## 2. Block diagram

```mermaid
flowchart TB
    CPU["CVA6 / NPU Driver"] --> CSR["P2-01 CSR ABI 1.0 (unchanged)"]
    CSR --> SNAP["Command Snapshot / Validation"]
    SNAP --> FSM["P2-04 Stage Sequencer / FSM"]
    FSM --> RD["P2-03 R1 DMA: READ_A / READ_B"]
    FSM --> COMP["P2-02 R1: COMPUTE"]
    FSM --> COL["P2-02 R1: COLLECT"]
    FSM --> WR["P2-03 R1 DMA: WRITE_C"]
    RD -->|stage_done, stage_error, quiesced| FSM
    COMP -->|compute_done or error| FSM
    COL -->|collect_done or error| FSM
    WR -->|final successful BRESP or error| FSM
    FSM --> ERR["Abort / Quiesce / FAULT_HOLD"]
    ERR -->|Stop new stage; drain accepted transfer| RD
    ERR -->|Stop new stage; drain accepted transfer| WR
    FSM -->|DONE / ERROR event| IRQ["P2-01 Sticky IRQ/W1C"]
    IRQ --> CPU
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
    RUN --> IDLE: SOFT_RESET before stage acceptance
    RUN --> FAULT_HOLD: protocol fault or unproven quiescence
    QUIESCE --> IDLE: accepted stage safely drained
    QUIESCE --> FAULT_HOLD: no proof of safe drain
    ERROR --> IDLE: existing ERROR W1C acknowledgement
    DONE --> IDLE: existing DONE W1C acknowledgement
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

**Soft reset (programmatic cancellation):** In IDLE/DONE/ERROR, clear job state immediately, matching P2-01 policy. In RUN with an unaccepted stage, cancel without issuing traffic. In RUN with accepted work, enter QUIESCE, assert `stage_abort`, keep controller/stage ownership until the DMA/compute adapter positively confirms quiescence. Never issue more commands. Only after proof clear state and accept new START.

**Protocol failure or unbounded stall:** If drain cannot be proved (e.g. malformed RLAST with no recoverable protocol boundary), enter FAULT_HOLD. Time elapsed or a Python callback alone is *not* sufficient hardware evidence for quiescence. Physical implementation must define an isolation/recovery protocol with SoC reset/AXI fabric owners, or require higher-level SoC reset with no live transactions. **Do not simply reset AXI manager flops while requests are outstanding.**

**Hardware reset:** The model does not assert that asynchronous `rst_n` safely aborts traffic. RTL/SoC must implement reset sequencing and boundary isolation. Verify reset in read/write active, stalled AR/AW, stalled R/B and partial W; require no ghost DONE and no unowned writes after isolation.

## 6. Critical invariants / RTL SVA plan

| ID | Invariant | Verification gate |
|---|---|---|
| FSM-01 | No new `stage_valid` after entering QUIESCE/FAULT_HOLD | Directed reset/fault + assertions |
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
- `tests/test_controller_fsm.py`: unit tests for action sequence, errors, reset, abort, sticky IRQ and malformed completion.
- `test_against_p103.py`: **requires** installed P1-03 R1 source; runs full tuple comparison for FC, Conv, tails, max K, and 32 deterministic shapes. Raises error (not SKIP) if dependency missing.
- Tests must pass in Python normal and `-O`. Traceable test log and SHA256 generated.

**Important:** Because the user's P2-01/P2-02/P2-03 R1 files are local to their D: drive and not supplied as attachments, this package **does not claim** direct integration test with those R1 sources. The next integration gate is a real adapter from P2-01 live action to P2-03 R1 DMASession and P2-02 R1 TimingDDRRunner, with full action tuple and real DDR byte scoreboard, under reset and error injection.

## 8. P2-04 integration checklist

1. Confirm `p2/01_register_abi_interfaces/` ABI 1.0 schema/header checksum; use its exact status, W1C and write protection rules.
2. Bind `stage_valid/stage_ready` at P2-03 R1 burst-safe action acceptance. Keep AW/W independent.
3. Convert P2-03's `quiesced` result to an internal completion **only when demonstrably safe**. Its reported `protocol_fault` and `quiesced=False` MUST force FAULT_HOLD.
4. Map COMPUTE/COLLECT to P2-02 R1 and confirm `ce=0` freeze and drain-on-abort rules.
5. Reproduce FC 1×10×1352 and Conv2D 676×8×9, and 17×19×65 with the same bytes, addresses and logical C golden reference.
6. Run early-RLAST, missing-RLAST, extra/early BRESP, AW/W independent handshakes, busy-start, reset-in-READ, reset-in-WRITE_C, partial-C error, old `done` after reset.
7. Record both function pass/fail and the exact hardware/RTL outstanding ownership facts; stage-level success alone does not prove physical drain.

## 9. Source provenance

**Existing project design contracts (user supplied / earlier revisions):** P0 V0; P1-03 R1; P1-04 R1; P2-01 ABI 1.0; P2-02 R1; P2-03 R1 description in chat. Test results in this package apply to the **new standalone model**, not those unuploaded installed revisions.

**External specifications/references:**
- Arm AMBA AXI4 protocol: https://developer.arm.com/documentation/ihi0022/latest
- Cheshire SoC architecture: https://pulp-platform.github.io/cheshire/um/arch/
- PULP iDMA backend: https://pulp-platform.github.io/iDMA/architecture/backend/

These sources justify AXI's independent channels and the existence of Cheshire's integration fabric; V0 stage sequencing and FAULT_HOLD reset policy are **project design proposals**.
