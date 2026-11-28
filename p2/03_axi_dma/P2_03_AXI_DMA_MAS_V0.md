# P2-03 — AXI DMA Timing, Handshake & Fault MAS (V0, R1)

Document ID: `NPU-P2-03-MAS-V0-R1`. Status: integrated MAS / Python behavioral verification, **not RTL sign-off**. Inputs: installed P1-03/04 R1, P2-01 ABI 1.0 and P2-02 R1. Original R0 sources/logs remain in [archive](archive/README.md).

## 1. Scope and fixed profile

Single-job, single-stage DMA for packed GEMM tiles: READ_A/READ_B each 512 bytes, WRITE_C 256 bytes. Compute/masking/collection remain P2-02. Software handles im2col, packing, bias, activation, pooling and requantization. No CSR offsets, access rules, error numbers or ABI version are changed.

The selected logical transport profile is 64-bit data, 8-byte aligned addresses/lengths, INCR bursts of 1..16 full-width beats, AxSIZE=3, AxLEN=beats-1, no 4KiB crossing, WSTRB=0xff, one offered/in-flight burst, no read/write overlap. This is the NPU DMA, not the Cheshire system iDMA. Physical Cheshire DATA/ADDR/ID widths and clock/reset integration are still parameters to resolve, not facts established by this Python model. ABI addresses remain 64-bit and are checked by P2-01 before launch.

No narrow/strided/unaligned operations, multi-ID or concurrent burst pipeline, double buffering, caches/coherence, hardware queue or forced-reset timeout policy is implemented. DMASession is a generic aligned transport for small directed tests; execute_checked_stage separately requires fixed-size packed stages and validates the five-field descriptor before memory access.

## 2. Architecture

The following matches [the editable diagram](diagrams/P2_03_AXI_DMA_V0.mmd).

```mermaid
flowchart TB
    CTL["P2-01 Command Controller / Stage Interface"] --> VAL["Stage Validator + Accepted Job Snapshot"]
    VAL --> PLAN["Burst Legalizer: 8-byte, <=16 beats, 4KiB split"]
    PLAN --> SEL{Stage type}
    SEL -->|READ_A / READ_B| RD["Read Engine: AR then R"]
    SEL -->|WRITE_C| WR["Write Engine: independent AW and W, then B"]
    RD --> A["A/B Buffer: commit only after successful stage"]
    C["P2-02 Packed C Collector Output"] --> WR
    RD <-->|AR/R| BUS["Behavioral AXI Target / Addressed DDR"]
    WR <-->|AW/W/B| BUS
    RD --> D["Fault / Abort / Quarantine"]
    WR --> D
    D --> CTL
```

## 3. Burst planning and address policy

For current address a and positive beat-aligned remaining size r:

```text
beats = min(r/8, 16, (4096 - (a mod 4096))/8)
AxADDR = a; AxLEN = beats - 1; AxSIZE = 3; AxBURST = INCR
a += beats*8; r -= beats*8
```

Reject alignment, types including booleans, nonpositive length and uint64 overflow before any offer. Page-interior aligned 512-byte stages use 4 bursts, 256-byte stages 2. A stage starting at 0xff8 begins with a single beat, adding a burst to avoid page crossing. P2-01 additionally checks the whole packed A/B/C allocation against platform-supplied RAM regions, address width, alignment and nonoverlap. The transport itself deliberately produces DECERR for unmapped read targets; it does not replace platform allocation validation.

ByteMemory accepts nonempty bytes/bytearray regions with boolean permissions; every read/write requires an unsigned address and positive range within a region. Negative lengths cannot become Python negative slices. Memory read fetches and committed writes are logged per 8-byte beat; a read fetch may precede acceptance of its held R response. Failed reads return DECERR with zero data in the modeled responder; writes into readonly/unmapped memory latch WRITE_ADDRESS and invalidate the stage.

## 4. Independent channel edges and target model

All five channels have their own VALID/READY/payload rows every clock. Handshake is VALID && READY at that edge. The manager's AR/AW/W source values come from outputs() before the edge; no source VALID waits for target READY. Source payload/VALID hold until acceptance independently on each channel.

**Write correction from R0:** Do not wait for AW handshake before offering W. AWVALID and WVALID are asserted independently for the offered burst, so a slave may wait for WVALID before AWREADY without causing deadlock. AW may accept before, together with, or after W, including after the final W beat. AW remains stable until accepted; W beat/index changes only when W handshakes. These dependencies follow [Arm AXI write transport rules, A2.3.2.1](https://documentation-service.arm.com/static/68b03beb01ae952d9559f9eb). A more restrictive outstanding-burst limit does not permit the invalid R0 READY-to-VALID dependency.

Accepted W data arriving before AW is retained in this **behavioral target's** pending queue, at most the current burst's 16 beats. Once AW accepts, buffered data is committed in order exactly once; later W commits on its own acceptance. This queue is responder bookkeeping, not an additional NPU hardware SRAM. BVALID is offered no earlier than the next clock after both AW and the final W handshake. The manager waits BVALID && BREADY and checks BRESP before advancing. A BRESP error never rolls back committed W data.

Read AR accepts before the target can offer R. RDATA/RRESP/RLAST are retained once offered until RREADY, even if r_offer falls meanwhile. Check RRESP on every accepted beat; RLAST must match the final expected beat. Buffer the full stage privately, committing A/B scratchpad ownership only after the entire stage succeeds. A partial or failed stage cannot launch compute with stale/prefix data.

The provided target is instantaneous apart from these edge-order constraints; r_offer/b_offer inject availability delays, READY controls inject backpressure. It is not a real interconnect, arbitrary slave implementation, AXI ID model or VIP. The physical C-buffer read-port latency and A/B beat write-port timing still require RTL adapters.

Logical FSM: reads AR -> R -> next burst or finish; writes WRITE{AW,W progress independently} -> B -> next burst or finish. After any completed current burst, choose the next only if no fault/abort. All requests, WLAST/RLAST, responses and the **pre-edge** burst index are recorded; concurrent AW/W share a cycle number rather than consuming fabricated sequential clocks.

## 5. Protocol checker

protocol_trace_check is independent of DMASession's FSM, not a replay of the engine state. It accepts dense five-channel traces, or sparse per-clock events (missing channels are inactive). It verifies:

- Integer ordered cycle indices, recognized/unique channels, boolean VALID/READY and consistent optional handshake metadata.
- Held VALID/payload per channel across backpressure, even while another channel progresses; no hidden gap while a source is held.
- Offered address geometry, uint64 range, INCR/size/alignment, 1..16 beats and 4KiB boundaries.
- AW/W in any acceptance order, including buffered W before AW, exact beat count, full WSTRB, width and WLAST.
- R only after accepted AR, exact width/response/count/RLAST; B only after AW and final W, even when response READY is low.
- One current transaction context; no read/write overlap under the selected profile.
- By default, end-of-capture must have no pending response, remaining beats, unaddressed W data or held VALID. Missing BRESP and incomplete read traces fail.

require_complete=False is an explicit mode for a deliberately unfinished trace; it retains protocol checks while permitting live outstanding state at the end. A passing prefix is never evidence of completed DMA. Empty traces are rejected. The checker is deliberately not full AXI VIP: no RID/BID, exclusive/atomic responses, reordering, CDC or full interconnect liveness analysis.

## 6. Installed stage mapping and authoritative data path

[AXIGEMMRunner](controller_dma_integration.py) inherits the installed [P2-02 TimingDDRRunner](../02_compute_timing_feeder/controller_compute_integration.py). It preserves the exact [P2-01 stage descriptor](../01_register_abi_interfaces/stage_interface.py), accepted snapshot ownership and the independent P1-03 action plan/golden GEMM. Each live action is checked in all five fields before transport.

| Stage | Data and completion |
|---|---|
| READ_A | Read actual DDR beats; first chunk's clear_acc owns the tile clear; commit all 512 bytes to A scratchpad only on complete success |
| READ_B | Read actual DDR beats; commit all 512 bytes to B scratchpad only on complete success |
| COMPUTE | Existing P2-02 PRIME/CE-held wave engine consumes those exact A/B bytes; sums persist across chunks |
| COLLECT | Existing P2-02 produces the real 256-byte C tile with zero M/N padding |
| WRITE_C | That C tile drives WDATA; only final successful B handshake advances to controller DONE |

The authoritative memory is ImageMemory/ByteMemory, initialized from P1-03 packing and its sentinel C image. No instantaneous parent DDR transfer is replayed after a DMA session. The final C comparison reads the actual beat-written image; A/B images and exact beat/action counts are checked too. Memory write logs now count 32 beats per C tile, not one atomic tile event. P1-03 remains an independent address/data oracle; its source and prior log format stay unchanged.

begin_dma/tick_dma expose partial DMA execution, while step completes one whole active stage. COMPUTE/COLLECT delegate to the installed P2-02 path. The binding uses actual CSRController and canonical describe(); there is no duplicate CSR map. Control operations use the P2-01 behavioral API. The runner is a serialized local cost ledger, not a shared Regbus/AXI/CPU clock simulator and not an implementation of cmd_ready/done_ready backpressure.

## 7. Fault, abort and reset behavior

Legal non-OKAY RRESP drains the expected remainder of its well-formed current burst, discards all accumulated stage data and offers no next burst. BRESP error waits the B handshake, invalidates the job and offers no next burst. Bridge failures map to existing ABI errors 5 (read) or 6 (write). COMPUTE/COLLECT retain 7/8. Errors never become successful stage/job DONE; previously written C is invalid as a whole inference result.

Soft reset enters the existing controller QUIESCE state and requests DMA abort. Already offered/accepted AW/W/AR/R/B must remain stable and drain, even if AW has not yet accepted or W preceded it. Finish this one burst, offer no later burst, then acknowledge the active stage so P2-01 resets instead of raising DONE/ERROR. No new compute/collector starts. A reset before begin_dma still drains the current controller stage already considered offered, matching P2-01's abstraction.

**Malformed RLAST is not ordinary clean drain.** The source might have more/fewer physical beats than expected. The local finite responder model can end its diagnostic stream, but complete=True does not imply quiesced=True: protocol_fault remains latched even if an earlier RRESP fault owns the first-error string. The installed bridge quarantines the session and raises a simulation recovery error without advancing the controller or claiming a clean soft reset. Recovery/isolation/late-response handling is an explicit P2-04/RTL gate, not a new software error code or automatic unsafe reset.

Platform hard reset invalidates the runner's accepted snapshot. Stale tick_dma cannot access memory or complete an identical newly started job, even if JOB_COUNT repeats after reset. Snapshot object identity is Python bookkeeping, not a new bus tag or hardware isolation proof. A permanently stalled target causes simulation TimeoutError while state remains pending; no artificial completion, rollback or forced reset occurs.

## 8. Reproducible cycle budget

With page-aligned packed bases, no stalls and this modeled target:

- Read 512 B: 4*(1 AR+16 R)=**68 clocks**.
- Write 256 B: 2*(16 W+1 B)=**34 clocks**; AW can share the first W edge.
- DMA subtotal: T*(136Q+34), T=ceil(M/8)*ceil(N/8), Q=ceil(K/64).
- Add the unchanged P2-02 internal ledger T*(33+K+15Q), which already includes clear, PRIME and COLLECT. Do not add collection again.

| Shape MxNxK | P2-02 internal | DMA no-stall | Conditional serial subtotal |
|---|---:|---:|---:|
| 1x10x1352 | 3,430 | 6,052 | **9,482** |
| 676x8x9 | 4,845 | 14,450 | **19,295** |
| 32x16x128 | 1,528 | 2,448 | **3,976** |
| 64x64x64 | 7,168 | 10,880 | **18,048** |

These are conditional behavioral clocks, **not measured latency or a physical sign-off bound**. Non-page-aligned bases can add bursts; target stalls, response latency, physical buffer ports, actual bus clocks and CSR/dispatch/software add costs. P2-02 compute stalls also add enabled-edge wait time independently. R0's write=36 and FC/CNN 9,486/19,465 subtotals are historical values in archive, superseded by this independent-channel schedule.

[generate_reports.py](generate_reports.py) executes the transport to obtain read/write cost, imports the actual P2-02 formula and emits [JSON](reports/P2_03_PERF_REPORT.json). --check compares committed bytes to fresh generation. Tests additionally compare all four workload subtotals against actual installed compute+DMA GEMM executions.

## 9. Verification and handoff

63 tests, normal and Python -O, zero skips: 34 original directed cases adapted for the concurrent write schedule, 15 new protocol/validation regressions, 12 live integration cases and 2 report checks. Integration includes full FC 1x10x1352, CNN 676x8x9 (85 tiles), M/N/K tails, random/periodic/READY-dependent stalls, 8-byte-aligned page-edge bases, final B wait, partial input commit prevention, response faults, partial C, reset/drain and stale ownership. Prior P2-01 28-test Python/C and P2-02 38-test suites are rerun in both modes; new logs stay here.

See [integration checklist](P2_01_P2_02_INTEGRATION_CHECKLIST.md) and [R1 change report](REVIEW_FIXES_R1.md). Local MAS/Python integration gate is verified. Open gates: physical AXI widths/IDs and SRAM adapters, RTL assertions/BFM, random channel concurrency beyond this profile, cmd/done handshakes, malformed-target recovery, outstanding reset isolation, SoC IRQ/cache/RISC-V software and FPGA timing. Next P2-04 defines controller hardware and physical reset/drain; no such sign-off is implied here.
