# P2-03 — AXI4 DMA Timing, Handshake & Fault Handling (NPU V0)

**Document:** NPU-P2-03-MAS-V0-R0  
**Status:** Proposed MAS / Python behavioral verification; **not RTL verified**  
**Dependencies:** P0 V0 baseline; P1-03 R1; P1-04 R1; P2-01 ABI 1.0 (25 registers); P2-02 R1 (installed by project owner).  
**Scope:** NPU AXI4 read/write engine only; not Cheshire system iDMA.

## 1. Goal and non-goals

Implement a single-job, single-stage, serialized AXI4 DMA to transfer fixed packed GEMM tile buffers. The controller issues `READ_A`, `READ_B`, `WRITE_C` stages; compute/collect take place outside this DMA module. DMA **does not** apply GEMM, valid masks or reorder tensor elements.

**Not in V0:** unaligned, strided, 2D, narrow/partial transfers; multiple AXI IDs, pipelined outstanding bursts, read/write overlap, double buffering, hardware command queue, data cache coherence, timeout-triggered unsafe physical reset.

## 2. Frozen constraints versus assumptions

| Item | V0 proposed contract | Basis |
|---|---|---|
| Stage names | `READ_A`, `READ_B`, `WRITE_C` | P1-03/P1-04 R1 |
| A/B packed stage | 512 B each (8 lanes × 64 K-slots) | P1-03 R1 |
| C packed stage | 256 B, 64 little-endian INT32 words | P1-03 R1 |
| AXI data | 64-bit, `AxSIZE=3` | V0 hypothesis; **verify Cheshire Cfg** |
| Physical addresses | 8-byte aligned; distinct allocated regions | P0/P1-03 policy |
| Burst type | AXI4 INCR, 1–16 beats, 4 KiB bound | V0 limit + AXI4 specification |
| AXI IDs | Single configurable ID per active burst | Simplification; verify ID width at integration |
| Outstanding | At most one burst outstanding; no read/write overlap | V0 architecture decision |
| WSTRB | `8'hFF` on every accepted W beat | Aligned packed V0 transfers |
| Error | On non-OKAY RRESP/BRESP, no successful stage completion | P1-03/P1-04 contract |
| Soft abort | Finish/drain already-offered/accepted burst; issue no next burst | Proposed logical cancellation |
| Completion | `READ_*`: last correct RLAST handshake; `WRITE_C`: last successful B handshake | AXI response lifecycle |

**Source versus project policy:** Arm AXI determines VALID/READY stability, write-response ordering and 4 KiB burst boundaries. The stricter limit of **16 beats**, one outstanding burst and 64-bit data width are **project choices**, not AXI4 protocol maxima. PULP iDMA demonstrates a legalizer/transport/error-handler decomposition, but its implementation is not directly used in this model.

## 3. Structural architecture

```mermaid
flowchart TB
    CTL["P2-01 Command Controller / Stage Interface"] --> VAL["Stage Validator + Address Latch"]
    VAL --> PLAN["Burst Legalizer: 8-byte, <=16 beats, 4KiB split"]
    PLAN --> SEL{Stage type}
    SEL -->|READ_A / READ_B| RD["AXI Read Engine: AR → R"]
    SEL -->|WRITE_C| WR["AXI Write Engine: AW → W → B"]
    RD --> A["A/B Buffer Write Port"]
    C["Packed C Output Buffer Read Port"] --> WR
    RD <-->|AR/R| BUS["AXI4 fabric / DDR memory"]
    WR <-->|AW/W/B| BUS
    RD --> D["Status + Fault + Drain Controller"]
    WR --> D
    D --> CTL
```

The data bus and stage FSM are **sequential**. No requirement of one outstanding AXI request per channel *plus* one concurrent write; the entire DMA serializes one burst at a time.

## 4. Stage interface to controller (abstract, ABI unchanged)

| Signal | Direction at DMA | Semantics |
|---|---|---|
| `stage_valid` | input | New operation available only when not busy |
| `stage_kind` | input | READ_A, READ_B, WRITE_C |
| `stage_addr` | input | Physical/bus address of packed tile/chunk |
| `stage_size` | input | 512 or 256 bytes respectively |
| `stage_ready` | output | Handshake acceptance; snapshots all fields |
| `stage_done` | output | Pulse only after legal full read or successful final B response |
| `stage_error` | output | Response, address or protocol error reported to controller |
| `stage_abort` | input | Stop issuing future bursts, drain in-flight burst |
| `stage_quiesced` | output | No active AXI request/response remains in this DMA model |

**P2-01 compatibility gate:** This MAS **does not invent or modify the installed 25-register ABI**. A real binding must map the exact `current_action(kind,tile,chunk,addr,size)` schema to these proposed stage signals. The provided `StageAction` and `execute_checked_stage` are a seam only; they are not a verification of the user's installed P2-01 ABI.

**P2-02 compatibility:** DMA finishes `READ_A/READ_B` only after the corresponding packed buffer data is committed; compute launch follows both read-stage completions; `WRITE_C` must read the packed C collector output after `COLLECT`. SRAM clock/read latencies are the responsibility of the P2-02 stage adapter.

## 5. Burst legalizer

Let `ADDR` be 8-byte aligned and `remaining_bytes` a positive multiple of 8. For each burst:

```text
page_remaining_beats = (4096 - (ADDR mod 4096)) / 8
beats = min(remaining_bytes / 8, 16, page_remaining_beats)
AxADDR = ADDR
AxLEN = beats - 1          # AXI4 AxLEN is zero-based
AxSIZE = 3                 # 2^3 = 8 bytes
AxBURST = INCR
ADDR += 8*beats
remaining_bytes -= 8*beats
```

Every burst must stay entirely within one 4 KiB region. Invalid shape, unaligned addresses, zero bytes, or out-of-range addresses are errors before any bus request. A single 512 B stage at an aligned page interior yields 4 × 16-beat bursts; 256 B yields 2 × 16-beat bursts. At `0xFF8`, a 512 B stage starts with one 8-byte burst then continues on the next page.

## 6. Clock/handshake rules

**AXI4 uses five independent channels:** `AR`, `R`, `AW`, `W`, `B`.

- Requester asserts `ARVALID` or `AWVALID` with a latched address/control tuple. While `VALID && !READY`, it **must hold VALID and the payload stable**. Advance to response/data only after handshake.
- On reads, accept each `RVALID && RREADY`. `RRESP` is checked on **every beat**. `RLAST` must match the configured final beat. If a response error occurs, consume/drain the remainder of the current burst before reporting failure; do not start the next burst.
- In V0, write addresses handshake before data starts (allowed ordering restriction); accept every `WVALID && WREADY`; increment the beat counter only on handshakes. Hold WDATA, WSTRB, WLAST during backpressure.
- Wait for `BVALID && BREADY` after the final W beat; non-OKAY `BRESP` is an ERROR. **Do not signal `WRITE_C done` immediately on WLAST.**
- Exactly one burst outstanding, so no multi-ID reordering logic is needed in V0; P2-04 must still specify reset/abort across the SoC boundary.

### Conceptual stage FSM

```mermaid
flowchart TD
  IDLE -->|READ stage| AR_WAIT
  AR_WAIT -->|AR handshake| R_STREAM
  R_STREAM -->|R handshake; more beats| R_STREAM
  R_STREAM -->|last R; more bursts, no fault| AR_WAIT
  R_STREAM -->|last R; final burst| COMPLETE
  IDLE -->|WRITE stage| AW_WAIT
  AW_WAIT -->|AW handshake| W_STREAM
  W_STREAM -->|W beat; not last| W_STREAM
  W_STREAM -->|WLAST handshake| B_WAIT
  B_WAIT -->|B OKAY; more bursts| AW_WAIT
  B_WAIT -->|B OKAY; final burst| COMPLETE
  R_STREAM -->|RRESP/bad RLAST/abort| DRAIN_READ
  W_STREAM -->|abort| DRAIN_WRITE
  B_WAIT -->|BRESP failure/abort| ERROR
  DRAIN_READ -->|last accepted R beat| ERROR
  DRAIN_WRITE -->|last W then B response| ERROR
```

The behavioral Python model implements equivalent progress by retaining the active burst even after abort and stopping when the burst terminates. For a read response error, it drains to the **expected beat count**; malformed RLAST behavior is reported but complete AXI protocol resynchronization is **not proven**.

## 7. Errors, abort and partial results

| Case | Policy | Verification |
|---|---|---|
| Bad alignment/length | Reject before issuing AR/AW | Python PASS |
| Unmapped/readonly memory | Model marks DECERR or write fault | Python PASS; real response mapping open |
| RRESP=SLVERR/DECERR | Drain current burst, invalidate stage, no subsequent burst | Python PASS |
| Bad RLAST position | Report protocol failure; do not accept result | Python PASS |
| BRESP=SLVERR/DECERR | Mark output invalid, no DONE | Python PASS |
| Soft abort during AR/AW/R/W/B | Complete current offered/accepted burst, prevent next | Python PASS at stage model |
| Stall forever | Simulation times out; **does not forcibly reset bus** | Python PASS |
| Unexpected R/B ID or beat reordering | Not modeled (single-ID test adapter) | RTL BFM gate |
| Physical async reset with AXI pending | Not verified; may need isolation/drain coordination | P2-04/P4 gate |
| Partial C written before error | May remain in DDR; **whole inference invalid** | Required driver policy |

Do not assume a BRESP error rolls back accepted write data. No DMA error should be converted into successful NPU DONE.

## 8. Performance update (no-stall, zero-latency bus responder)

Each accepted AR/AW/B event occupies a clock in the provided **serialized** behavioral model; each R/W beat occupies one clock, in addition to arbitrary stall cycles:

- 512 B READ: 4 × (1 AR + 16 R) = **68 cycles**.
- 256 B WRITE: 2 × (1 AW + 16 W + 1 B) = **36 cycles**.
- For `T=ceil(M/8)*ceil(N/8)` and `Q=ceil(K/64)`, **DMA stage minimum** `T*(136Q + 36)`.
- Combining only with the P2-02 R1 internal compute budget `T*(33+K+15Q)` yields `T*(33+K+15Q+136Q+36)` cycles under strictly serialized stages, **before** controller entry/exit, real memory read/write latency and CPU overhead.

| Workload | P2-02 compute/collect | DMA clock model | Simple serial subtotal |
|---|---:|---:|---:|
| FC (M=1,N=10,K=1352): T=2,Q=22 | 3,430 | 6,056 | 9,486 |
| Conv GEMM (M=676,N=8,K=9): T=85,Q=1 | 4,845 | 14,620 | 19,465 |

These are calculated model quantities, **not FPGA measurements**, and are valid only with the stated instantaneous memory responder and current V0 sequencing. Any AXI latency, backpressure or memory contention increases the cycle count.

## 9. Verification plan / gates

| ID | Test | Status |
|---|---|---|
| DMA-01 | Burst planner 8-byte alignment, INCR<=16, 4KiB rule | Python model PASS |
| DMA-02 | AR/R and AW/W/B full transfer, WLAST/RLAST positions | Python model PASS |
| DMA-03 | Backpressure hold `VALID` + address/data/last | Python trace checker PASS |
| DMA-04 | WAIT BRESP before `WRITE_C` completion | Python PASS |
| DMA-05 | RRESP/BRESP/illegal RLAST error injection | Python PASS |
| DMA-06 | Soft abort with in-flight burst and no next burst | Python PASS |
| DMA-07 | Action tuple `(kind,tile,chunk,addr,size)` check before memory access | Python adapter PASS; actual P2-01 binding OPEN |
| DMA-08 | 85 independent Conv output tiles, packed address mapping | Python DMA-only PASS, **not full CNN** |
| DMA-09 | RTL AXI VIP/backpressure/ID/clock/reset | P4 pending |
| DMA-10 | Cycle timing through chosen Cheshire external port | P4/P5/P7 pending |

## 10. Handoff to P2-04 / RTL

1. Confirm Cheshire `Cfg` parameterization for AXI DATA/ADDR/ID widths and clock/reset domains.
2. Implement actual ready/valid skid/elastic buffers or prove stable signals under all interconnect stalls.
3. Bind stage_done/error and `abort/quiesced` to P2-01 25-register command controller. **No ABI changes without a version bump.**
4. Define physical reset isolation: what happens if a clock or AXI target never responds while a burst is in flight?
5. Add ready/valid assertions and a proper AXI bus functional monitor for unexpected RID/BID, malformed RLAST, BRESP timing and 4KiB violations.
6. Bind A/B buffer writes and C buffer reads to P2-02 R1 actual SRAM port latency and CE semantics; do not double-count compute waves or collectors.
7. Pin source revisions and test generated RTL/VP against the same 85-tile CNN and 1×10×1352 fully connected vectors.

## 11. Sources and attribution

- **[S1] Arm AMBA AXI and ACE Protocol Specification, IHI 0022:** https://developer.arm.com/documentation/ihi0022/latest
- **[S2] Arm AXI4 Protocol Assertions User Guide:** https://documentation-service.arm.com/static/5f106bd90daa596235e808ed
- **[S3] PULP iDMA backend architecture:** https://pulp-platform.github.io/iDMA/architecture/backend/
- **[S4] PULP iDMA performance and limitations:** https://pulp-platform.github.io/iDMA/guides/performance-limitations/
- **[S5] Cheshire Architecture:** https://pulp-platform.github.io/cheshire/um/arch/

All numeric buffer sizes, burst-16 limit, one-in-flight rule, stage FSM, 64-bit assumption and model timings are **project decisions/derivations**, not direct claims that a particular Cheshire instance or iDMA RTL has these parameters.
