# P1-04 — CSR, Command Controller & Interrupt Hardware Architecture Specification (HAS)

**Project:** Configurable RISC-V Tensor NPU SoC  
**Version:** NPU V0 / **Revision:** P1-04 R1  
**Status:** Proposed architecture; Python behavioral tests only; NOT RTL/AXI sign-off  
**Parent baseline:** [P0 V0](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md) + [P1-01 System](../01_system_architecture/P1_01_SYSTEM_ARCHITECTURE_V0.md) + [P1-02 R1 Compute](../02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md) + [P1-03 R1 Scratchpad/DMA](../03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md)

## 1. Objective and scope

Create the V0 control plane joining the Cheshire CPU's memory-mapped configuration interface to one GEMM job at a time. NPU executes only INT8×INT8→raw INT32 GEMM. CPU handles bias/activation/quantization. The control subsystem includes: (a) 32-bit Regbus CSR target; (b) one-command FSM; (c) GEMM request validation; (d) per-stage handshakes with NPU DMA, Compute, Collector; (e) sticky DONE/ERROR IRQ logic and reset/abort handling.

**No command queue, multi-job overlap, DMA/compute overlap, ping-pong buffering or vector engine in V0.** Neither a precise AXI bus-functional model nor RTL is included here.

**Proposed, not yet frozen by MAS:** address offsets and bit definitions in this document are the provisional P1-04 programmer's model. P2 must freeze an ABI with implementation-level timing.

## 2. Block Diagram

```mermaid
flowchart TB
    CPU["CVA6 CPU / Bare-metal Driver"]
    R["Regbus 32-bit CSR Target"]
    RF["Register File - CTRL, STATUS, A/B/C, M/N/K"]
    V["Request Validator"]
    FSM["Command Controller FSM - Single Job"]
    D["NPU DMA - READ_A / READ_B / WRITE_C"]
    COMP["8x8 PE Array - COMPUTE + DRAIN"]
    OUT["Output Collector - 256B packed INT32"]
    IRQ["Sticky DONE/ERROR and IRQ Mask"]
    PLIC["Cheshire external IRQ / PLIC"]
    CPU <-->|MMIO| R
    R <--> RF
    RF --> V --> FSM
    FSM <-->|Stage completion / errors| D
    FSM <-->|Stage completion| COMP
    FSM <-->|Stage completion| OUT
    FSM --> RF
    FSM --> IRQ --> PLIC
    PLIC --> CPU
```

Cheshire supports external Regbus subordinate ports (`reg_ext_slv_req_o`/`reg_ext_slv_rsp_i`) and external IRQ inputs (`intr_ext_i`), subject to `Cfg`. The NPU AXI manager requests enter `axi_ext_mst_req_i`. See [S1–S2]. Cheshire's 32-bit Regbus is unrelated to the V0 assumed **64-bit AXI data width**, which remains an integration choice.

## 3. Programmer's model (proposed offsets)

CSR is addressed as **32-bit words**, offsets measured relative to configured NPU CSR base. `RW` settings writable **only in IDLE** unless stated otherwise; reserved writes and accesses to unmapped or read-only registers shall return a CSR access error at the hardware interface. Python reference represents such failures as `ValueError`.

| Offset | Register | Access | Reset | Semantics |
|---|---|---|---|---|
| `0x000` | NPU_ID | RO | `0x4E505530` | ASCII `NPU0`, illustrative identity |
| `0x004` | CONTROL | WO | 0 | bit 0 START, bit 1 SOFT_RESET; writes are pulses; both=1 invalid |
| `0x008` | STATUS | RO | `0x10` | bit 0 BUSY; bit 1 DONE; bit 2 ERROR; bit 3 QUIESCE; bit 4 IDLE |
| `0x00C` | IRQ_ENABLE | RW anytime | 0 | bit 0 DONE_IE, bit 1 ERROR_IE |
| `0x010` | IRQ_STATUS | RO/W1C | 0 | sticky bit 0 DONE pending, bit 1 ERROR pending |
| `0x014` | ERROR_CODE | RO | 0 | last terminal validation/DMA/compute error |
| `0x018` | REJECT_STATUS | RO/W1C | 0 | bit 0 START was refused because FSM not IDLE; does **not** cancel current job |
| `0x020` | A_ADDR_LO | RW in IDLE | 0 | bits [31:0] of packed A DMA address |
| `0x024` | A_ADDR_HI | RW in IDLE | 0 | bits [63:32] of packed A DMA address |
| `0x028` | B_ADDR_LO | RW in IDLE | 0 | packed B lower 32 |
| `0x02C` | B_ADDR_HI | RW in IDLE | 0 | packed B upper 32 |
| `0x030` | C_ADDR_LO | RW in IDLE | 0 | packed C lower 32 |
| `0x034` | C_ADDR_HI | RW in IDLE | 0 | packed C upper 32 |
| `0x038` | DIM_M | RW in IDLE | 0 | row dimension M |
| `0x03C` | DIM_N | RW in IDLE | 0 | column dimension N |
| `0x040` | DIM_K | RW in IDLE | 0 | reduction dimension K |
| `0x044` | ACTION_INDEX | RO | 0 | index of active/completed conceptual stage |
| `0x048` | ACTION_COUNT | RO | 0 | number of conceptual stages in job |
| `0x04C` | JOB_COUNT | RO | 0 | count of accepted valid START commands; wraps in hardware (TBD) |

**Regbus detail pending P2:** write strobes (`wstrb`), valid/ready/error response latency, partial writes, reset synchronization and restrictions for 64-bit addresses under 32/64-bit Cheshire `AddrWidth` must be specified. For V0 initial software, use full 32-bit register accesses and write HI/LO while IDLE. `JOB_COUNT` is diagnostic; its overflow behavior is not yet a hardware commitment.

### 3.1 Status and acknowledgement policy

- START accepted **only in IDLE** and latches an immutable snapshot of current M/N/K/A/B/C registers for that job. No queue and no implicit restart after DONE.
- START while BUSY, DONE, ERROR or QUIESCE sets `REJECT_STATUS.bit0`; leaves active job untouched; does **not** raise a second IRQ/error for the active job.
- After successful **final write response**, transition to DONE and set `IRQ_STATUS.DONE` regardless of `IRQ_ENABLE`. `IRQ_ENABLE` gates the IRQ **output**, not pending status.
- A failed request/stage goes to ERROR and sets `IRQ_STATUS.ERROR`, with a nonzero `ERROR_CODE`. A failed write must never cause DONE.
- CPU acknowledges success with W1C (`IRQ_STATUS=0x1`), or error with W1C (`IRQ_STATUS=0x2`), after the engine is quiescent. Clearing the matching event returns FSM to IDLE; error code clears upon acknowledging ERROR.
- `irq_o = ((IRQ_STATUS & IRQ_ENABLE) != 0)` is a **level**, remains asserted until relevant W1C, not a one-cycle pulse. A dedicated `REJECT_STATUS` is cleared by W1C bit 0, and produces no IRQ.
- No reset of valid accumulators between the K chunks of one output tile. Controller orders next tile only after C writeback.

## 4. Request validation

The controller validates accepted jobs before any DMA request is issued.

- **Numerical contract:** signed INT8 A/B → signed INT32 C, raw GEMM. Symmetric zero-points=0; P1-03 zero-padded packed layout; hardware **M/N/K valid masks** apply regardless of dirty padding bytes.
- **V0 R1 provisional command limits:** `1≤M≤1024`, `1≤N≤256`, `1≤K≤4096`. P0/P1-03 did not already freeze M/N maxima; these are **R1 proposals** for bounded command validation. To prevent unbounded Python-plan allocation, action count must also be <=65,536. A larger shape is rejected with BAD_DIM pending a P2 hardware-counter contract. The selected Conv2D layer M=676,N=8,K=9 is accepted (85 output tiles, 425 stage actions). P2 MUST synchronize P0/driver/tests if limits change.
- `T = ceil(M/8)×ceil(N/8)` output tiles; `Q=ceil(K/64)` K chunks. Packed A/B spans = `T×Q×512` bytes each; packed C = `T×256` bytes.
- A/B/C base addresses aligned to 8 bytes, spans nonoverlapping; 64-bit address range must not overflow. **NOTE:** checking an address in the 64-bit numeric range does not prove it belongs to the permitted SoC physical memory map. That extra authorization/translation check is **P2/SoC-integration pending**.
- V0 DMA continues to use P1-03's aligned 64-bit / at most 16-beat INCR burst planner; boundary splitting at 4 KiB must remain correct. AXI `RRESP`/`BRESP` failures are terminal errors, never ignored.

| ERROR_CODE | Meaning |
|---|---|
| 0 | NONE |
| 1 | BAD_DIM |
| 2 | BAD_ALIGN |
| 3 | ADDRESS_OVERFLOW |
| 4 | ADDRESS_OVERLAP |
| 5 | DMA_READ_ERROR |
| 6 | DMA_WRITE_ERROR |
| 7 | COMPUTE_ERROR |
| 8 | COLLECT_ERROR |

Codes for timeout, physical memory protection and reset/cancellation fault are deferred to P2. Absent a latency/timer contract, the reference **does not pretend to detect a timeout**.

## 5. Controller FSM, stage contract and reset

```mermaid
flowchart TD
    I["IDLE"] -->|"START"| V["VALIDATE"]
    V -->|"valid"| A["READ_A"]
    V -->|"invalid"| E["ERROR"]
    A -->|"complete"| B["READ_B"]
    B -->|"complete"| C["COMPUTE / WAVE DRAIN"]
    C -->|"more K"| A
    C -->|"last K"| L["COLLECT"]
    L --> W["WRITE_C / WAIT BRESP"]
    W -->|"more tiles"| A
    W -->|"last BRESP"| D["DONE"]
    D -->|"W1C DONE"| I
    E -->|"W1C ERROR"| I
    A -.->|"SOFT_RESET"| Q["QUIESCE"]
    B -.->|"SOFT_RESET"| Q
    C -.->|"SOFT_RESET"| Q
    L -.->|"SOFT_RESET"| Q
    W -.->|"SOFT_RESET"| Q
    Q -->|"active stage drained"| I
```

**Crucial separation of levels:** the chart's VALIDATE is conceptual/combinational in the Python model; P2 decides whether it consumes clock cycles. Likewise a stage completion event stands for a **whole** DMA read request with final response, a whole COMPUTE+drain, completed COLLECT, or AXI write response (`BRESP`) received. It does not simulate `AR/AW/W/R/B` handshakes or outstanding burst lists.

**Normal tile schedule (preserve P1-03 R1):** for each output tile, clear accumulators once; for each K chunk do READ_A → READ_B → COMPUTE/DRAIN; once final chunk completes, COLLECT 256 B → WRITE_C 256 B → wait for successful final response. Repeat tile. Report DONE only when final tile WRITE_C completes.

**Soft reset policy (proposal):** in IDLE/DONE/ERROR, SOFT_RESET reinitializes immediately. While active, it enters QUIESCE, does not issue further operations and waits for the *currently active whole stage* to terminate. Only then resets all configuration/status/IRQ state. Real RTL with multi-beat AXI traffic must drain or safely terminate **all** already-issued transactions; arbitrary asynchronous reset while traffic is pending is **not verified by this model** and cannot be treated as safe merely because Python tests pass.

## 6. Driver sequence

1. Software creates three nonoverlapping DMA-addressable *packed* DDR buffers using P1-03 layout, syncs cache as required by the SoC.
2. CPU programs A_ADDR, B_ADDR, C_ADDR lower/upper words, then M/N/K while IDLE.
3. CPU enables selected interrupts or uses polling; writes `CONTROL.START=1`.
4. CPU does not rewrite configuration or submit next START while BUSY; CPU waits for terminal STATUS.
5. If DONE, CPU W1C acknowledges DONE, synchronizes memory visibility, then unpacks **logical M×N** INT32 results from packed C tiles; software applies bias/ReLU/requantization as needed.
6. If ERROR, CPU reads ERROR_CODE, handles it, W1C acknowledges ERROR after safe drain, and may reprogram/retry.
7. If cancelling an active job, CPU issues SOFT_RESET, waits for `STATUS.IDLE`, and prepares/reprograms the entire job. It must not assume partially written output remains valid.

## 7. Verification matrix

| ID | Test / expected result | Status |
|---|---|---|
| CTL-01 | Reset, RO/RW/W1C, 32-bit validation | Python unit PASS |
| CTL-02 | START latches correct packed-DMA command stages | Python unit + live P1-03 DDR execution PASS |
| CTL-03 | `START while BUSY` rejected without altering job | Python unit PASS |
| CTL-04 | DONE cannot assert before final WRITE_C / BRESP-level completion | Python unit PASS |
| CTL-05 | DONE/ERROR IRQ pending and enable mask independent, W1C ack | Python unit PASS |
| CTL-06 | BAD_DIM, BAD_ALIGN, OVERFLOW, OVERLAP, read/write/collector errors | Python unit PASS |
| CTL-07 | Soft-reset in IDLE/BUSY/WRITE_C waits active whole-stage completion | Python unit PASS; AXI drain pending |
| CTL-08 | Compare (kind,tile,chunk,addr,size) at every controller action for 32 GEMM shapes, then execute that same action against addressed DDR | Python integration PASS |
| CTL-09 | Check full packed DDR C against independent logical GEMM on 32 shapes + full Conv2D M=676,N=8,K=9 | Python integration PASS |
| CTL-10 | Actual Regbus handshake, partial writes, register map decode | **Pending P2/RTL** |
| CTL-11 | AXI RRESP/BRESP and outstanding transaction drain, reset | **Pending P2/RTL** |
| CTL-12 | Actual Cheshire PLIC interrupt route, CPU/driver, caches | **Pending SoC integration** |
| CTL-13 | Timeout, physical address safety, stalls, clocks, FPGA | **Pending P2/P4/P7** |

**The software reference raises `ValueError` for invalid MMIO accesses**. It does not assert this exception is a 1:1 simulation of the Regbus response timing or exact `error` signal; that requires an explicit hardware adapter model.

### 7.1 R1 additional verification / addressed-memory integration

- **Full Conv2D request:** `M=676, N=8, K=9` (the im2col shape selected for the V0 CNN example) is accepted as **one** controller job. The row dimension upper limit is now **1024**, not 256. The test checks all 85 output tiles, DDR write addresses, logical C, and 425 complete stage actions. An optional software split remains a future optimization, not required for this workload.
- **Live action execution:** `ControllerDDRRunner.step()` obtains the controller's **current_action** and checks the complete tuple `(kind, tile, chunk, addr, size)` against an independent P1-03 R1 `dma_plan`. It then performs *that very action's* read/write using `AddressedDDR` or its compute/collect stage, and only then acknowledges completion to the controller. It **does not** run the DDR scoreboard before START.
- **Mutation/fault tests:** injecting a wrong address for tile 1, corrupting each field in a live action, modifying real DDR input bytes, DMA read/write faults, soft reset during READ_A and WRITE_C, and a fault after the first C tile must all be detected or stop issuing additional stages. Previously written C tiles may remain visible after faults or reset; they are *invalid/partial results* and must never be reported as a completed inference.
- **Limits:** `MAX_ACTIONS=65,536` bounds the reference model's in-memory command sequence. It is a provisional model/configuration limit, **not yet a verified RTL counter or queue depth**. Dimension and address validation run before any DDR transaction.
- **Scope:** stage-level completion callbacks simulate whole transfers and write completion. AXI AR/R/AW/W/B handshake timing, burst credit tracking, actual RRESP/BRESP behavior, concurrent outstanding requests, and physical reset/drain still require P2–P4 verification. Passing these tests does not prove atomic memory writes or a safe asynchronous reset.

## 8. Next steps / open questions before P1 sign-off

- **P1-05** estimate memory+compute+control cycle lower bounds and review remaining architecture risks.
- **P2 MAS** freeze bit fields, legal partial-write policy, address width and memory-region check, outstanding-read/write credits, reset/abort/drain, IRQ crossing/PLIC mapping, and timeout/error recovery.
- **P3 VP** implement SystemC/TLM-2.0 CSR target, DMA initiator, completion scheduling, errors and interrupt endpoints consistent with this versioned Python contract.
- **P4 RTL** add assertions and BFMs for `BVALID/BREADY`, `RRESP/BRESP`, W1C races, re-start, reset during outstanding bursts, illegal MMIO and cache ordering.

## 9. Sources

- [S1] **Cheshire official architecture** — external Regbus/AXI, 32-bit Regbus, interrupt framework: https://pulp-platform.github.io/cheshire/um/arch/
- [S2] **Cheshire RTL** — `axi_ext_mst_req_i`, `reg_ext_slv_req_o`, `intr_ext_i`: https://github.com/pulp-platform/cheshire/blob/main/hw/cheshire_soc.sv
- [S3] **Arm AMBA AXI Specification** — read/write response ordering and write response completion: https://developer.arm.com/documentation/ihi0022/latest
- [P0] P0 NPU V0 Requirements Baseline (project document).
- [P1-02 R1] Output-stationary MAC / K chunk / result semantics (project document).
- [P1-03 R1] Packed tile sizes, validation masks, DMA trace + DDR scoreboard (project document).

**Attribution:** offset map, error codes, limits, FSM policy, sticky IRQ semantics and serialization are *project design proposals*. The official sources establish only the external standard/platform behavior, not these new NPU-specific design details.
