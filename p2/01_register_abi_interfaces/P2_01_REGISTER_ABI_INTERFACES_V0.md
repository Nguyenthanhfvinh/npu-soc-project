# P2-01 — Register ABI & Interface MAS, NPU V0

Revision: R0; software ABI: **1.0**, encoded `0x00010000` (major bits 31:16, minor bits 15:0).

Status: internal implementation contract with executable Python/C checks. User authorization advances this project into P2; it does not constitute hardware or platform sign-off. No RTL is delivered by this increment.

## 1. Scope and inheritance

Inherit [P1-04 R1](../../p1/04_control_csr_integration/P1_04_CSR_CONTROLLER_IRQ_HAS_V0.md) and [P1-05 handoff](../../p1/05_performance_has_review/P2_HANDOFF_DECISIONS.md). Compute remains signed INT8 A/B with zero point zero, exact raw INT32 C, 8x8 output-stationary, K chunks of 64. CPU handles packing/im2col, bias, requantization, activation, pooling and fallback. No performance counter registers are introduced here.

P2-01 fixes D04 (CSR timing, strobes, W1C races, snapshot) and the D06 software-visible limits/counter widths. D08 gets a parameterized CSR window and DMA address policy; physical map/cache/IRQ decisions remain open. D01/D02/D03/D05/D07 need later P2 work.

## 2. Register map and access

The [JSON schema](spec/npu_csr_abi.json) owns all register offsets/reset values/bit positions/error numbers. [Generated register table](reports/registers.md) and [C header](include/npu_csr.h) must match it byte-for-byte. Values are unsigned 32-bit, little-endian; byte offsets use a 256-byte aligned, 256-byte CSR window. CSR base and Regbus address width are platform parameters, not fixed physical addresses. No mirroring by truncating upper address bits is allowed. Offsets `0x064..0x0ff` are unmapped and error, as do misaligned addresses.

- **RO**: writes error, including zero. Undefined read bits are zero.
- **RW**: full-word read/write, reserved write bits must be zero.
- **RW_IDLE**: configuration may change only in IDLE, including LO/HI. BUSY, QUIESCE, DONE and ERROR writes error without effect. Dimension legality is checked at START, not at individual configuration writes.
- **W1P** CONTROL: START bit 0, SOFT_RESET bit 1. Reads zero, writing zero is a no-op; writing both bits or any reserved bit errors.
- **W1C** IRQ_STATUS and REJECT_STATUS: one clears the specified sticky latch, zero preserves it; reserved write bits error. IRQ_STATUS is independent of IRQ_ENABLE.

All writes require `wstrb=4'b1111`; every partial/zero strobe errors and has no CSR side effects. Reads ignore wstrb. This is an intentional full-word-only ABI. Drivers must issue aligned 32-bit stores and W1C writes with explicit masks, without read/modify/write.

Preserved P1 offsets: ID `0x000`, CONTROL `0x004`, STATUS `0x008`, IRQ_ENABLE `0x00c`, IRQ_STATUS `0x010`, ERROR_CODE `0x014`, REJECT_STATUS `0x018`, A/B/C LO/HI `0x020..0x034`, M/N/K `0x038..0x040`, ACTION_INDEX/COUNT/JOB_COUNT `0x044..0x04c`.

Additions: ABI_VERSION `0x01c` (previously unmapped), CAPABILITIES `0x050`, MAX_M/N/K/ACTIONS `0x054..0x060`. CAPABILITIES reset `0xf`: RAW_INT32 bit 0, PACKED_TILES bit 1, LEVEL_IRQ bit 2, FULL_WORD_WRITES bit 3. Existing error numbers 0..8 remain; DMA_ADDRESS_RANGE is 9. These are deliberate extensions, not full behavioral equivalence at formerly unmapped offsets.

## 3. Regbus edge timing

| Signal | Direction at NPU | Width | Meaning |
|---|---|---|---|
| clk_i / rst_ni | input | 1 / 1 | Single clock; reset active low, release synchronized by integration |
| req.addr | input | CSR_ADDR_BITS | Full byte address, 8..64 bits, sufficient for platform map |
| req.write / req.valid | input | 1 / 1 | Write select / transaction presented |
| req.wdata / req.wstrb | input | 32 / 4 | Write data and byte enables |
| rsp.rdata | output | 32 | Read value before the accepting edge; zero for write/error/idle |
| rsp.error / rsp.ready | output | 1 / 1 | Error and same-cycle acceptance indication |
| irq_o | output | 1 | Active-high level `(IRQ_ENABLE & IRQ_STATUS) != 0` |

Outside reset this target is zero-wait: ready=1. One transaction occurs on **each** rising edge with valid && ready. Holding valid over two accepting edges causes two transfers. With valid=0, response data/error are zero and request payload has no effect. During reset ready/data/error are zero and no transfer occurs. Decode and read response are combinational; CSR storage changes only at the edge. A read at the edge of completion sees pre-completion STATUS, with DONE visible on the following read.

Bus errors include unmapped/misaligned addresses, RO writes, partial strobes, reserved write bits, invalid CONTROL combinations and forbidden configuration writes. Bus error does not latch ERROR_CODE or IRQ_ERROR. A legal START that fails job validation instead succeeds on Regbus and latches terminal ERROR/IRQ_ERROR with its job error code. An unrelated stage completion still applies on an edge with a bus error.

The executable `cycle()` returns that edge's response and updates state. Out-of-width/non-boolean Python fields or an impossible stage event raise ValueError before mutation; they are malformed simulator inputs, not bus transactions representable on those wires. Hard reset dominates request/event processing.

The field names follow the primary [PULP register_interface typedef](https://raw.githubusercontent.com/pulp-platform/register_interface/master/include/register_interface/typedef.svh). The zero-wait timing, error data, strobes and race priorities above are **this project's selected policy**, not a universal requirement of that library.

## 4. Lifecycle, IRQ and race priority

| Phase | STATUS | Config writes | START behavior |
|---|---|---|---|
| IDLE | IDLE bit 4 | Accepted | Validate and snapshot; run or terminal ERROR |
| READ_A/B, COMPUTE, COLLECT, WRITE_C | BUSY bit 0 | Bus error | Ignore; set REJECT_STATUS.BUSY_START |
| QUIESCE | BUSY + QUIESCE bits 0,3 | Bus error | Same rejection |
| DONE | DONE bit 1 | Bus error | Same rejection; software must acknowledge |
| ERROR | ERROR bit 2 | Bus error | Same rejection; software must acknowledge |

The rejection bit's historical name BUSY_START covers every non-IDLE state. It is separate from IRQ_ERROR; it never aborts the accepted job. IRQ_ENABLE changes the level immediately after its accepting edge; masking never discards pending events. DONE waits for the last successful whole WRITE_C completion (including final BRESP), not merely WLAST. DMA/stage faults terminate with ERROR and no DONE; partly written output is invalid.

At each edge: reset first; otherwise evaluate CSR legality against the pre-edge phase, apply CSR write, then apply a valid stage completion. Thus event **set dominates W1C clear** on the same edge. START concurrent with final WRITE_C completion sees BUSY, sets rejection, and completion produces DONE without starting a new job. SOFT_RESET concurrent with completion enters QUIESCE then resets instead of setting DONE/ERROR.

Clearing IRQ_STATUS.DONE while DONE releases to IDLE and clears the current plan/index. Clearing IRQ_STATUS.ERROR while ERROR does likewise and clears ERROR_CODE. Configuration, JOB_COUNT, IRQ_ENABLE and unrelated rejection survive these acknowledgements. Writing an unrelated/zero W1C mask does not release a terminal state. Soft reset in IDLE/DONE/ERROR immediately resets all writable CSRs/counters; in BUSY it enters QUIESCE, waits the active whole stage to finish, then resets all state. Completion failure in QUIESCE is discarded in favor of reset.

The Python active stage represents already offered work. This reference has no AXI outstanding queue or cmd-ready model. Resetting real hardware with traffic pending must use the P2-04 drain/isolation implementation; local register reset alone is not proof that external writes stopped. Platform hard reset must safely reset/isolate the interconnect as well. No abort timeout is selected here.

## 5. Job snapshot, limits and DMA memory map

On accepted START, latch all nine configuration words atomically into one job: M/N/K plus A/B/C LO/HI combined as `(HI << 32) | LO`. LO/HI writes themselves are separate transactions; one driver/lock must own the complete program/START sequence. Bus ordering and a BSP device fence must make all configuration writes visible before START. Once START is accepted, configuration stays immutable through terminal acknowledgement. No live mixed-half address can drive DMA.

V0 limits become the P2-01 software-visible profile: `1<=M<=1024`, `1<=N<=256`, `1<=K<=4096`, and `T*(3*Q+2)<=65536`, where `T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`. The final inequality restricts some otherwise legal dimension combinations. These are command limits, not a 65,536-entry hardware queue. Future RTL uses nested counters/loops. ACTION_INDEX and ACTION_COUNT are **32-bit** so the completed index/count 65,536 is representable; index begins at zero, increments after successful stage completion and equals count on DONE. It remains on the failed stage on ERROR. Terminal acknowledgement resets both to zero. JOB_COUNT counts accepted valid jobs modulo 2^32, including jobs which later fail, and resets on soft/hard reset. No monotonic 64-bit counter is implied.

Packed sizes: A and B each `T*Q*512` bytes, C `T*256` bytes. Bases must be 8-byte aligned, ranges non-overlapping and non-overflowing in 64-bit arithmetic. The model checks these P1 errors first (dimension, then A/B/C base alignment/overflow, then overlap), preserving numbers/priority. P2 then requires each **entire** packed range to fit within one configured half-open DMA RAM region and the chosen DMA address width (1..64). Failure latches code 9 before any stage is offered. Regions must be supplied explicitly by integration, may not include device/CSR regions, and are immutable during a job. The model requires nonempty regions and rejects regions beyond the bus width.

The ABI always exposes 64-bit address pairs even on narrower physical buses; upper bits must be checked, never truncated. A/B/C addresses here are DMA physical addresses. No IOMMU/virtual addressing, cache coherence or access privilege mechanism is introduced. The profile assumes a trusted bare-metal caller; the platform owns access protection. Test addresses such as 0x100000/0x400000/0x700000 and the optional nonzero CSR test base are fixtures only. Cheshire DDR extents, NPU CSR decode and IRQ number remain unassigned.

Software sequence: confirm ID/ABI/capabilities; wait for IDLE; pack and clean A/B and prepare C according to BSP cache rules; write six address halves and M/N/K; configure IRQ_ENABLE; apply device ordering; write START. Poll/handle STATUS and IRQ_STATUS with BSP ordering. On DONE, acknowledge the event and invalidate/read C as required; on ERROR discard C and capture ERROR_CODE before acknowledging. Acknowledge only handled event bits. Never reuse an active buffer or treat a reset/fault as successful inference.

## 6. Controller-to-stage interface

One serialized command channel plus one completion channel, all in clk_i domain. Stage codes: READ_A=0, READ_B=1, COMPUTE=2, COLLECT=3, WRITE_C=4; 5..7 reserved. Local adapter [stage_interface.py](stage_interface.py) checks action identity and emits the payload below.

| Signal/payload | Direction at controller | Width | Contract |
|---|---|---|---|
| cmd_valid / cmd_ready | output / input | 1 / 1 | Command transfers at edge valid && ready |
| cmd.kind | output | 3 | Stage code |
| cmd.job_id | output | 32 | JOB_COUNT value after accepted START; diagnostic token, wraps |
| cmd.tile / cmd.chunk | output | 32 / 32 | Tile index M outer/N inner; chunk zero when unused |
| cmd.addr | output | 64 | DMA address; zero for COMPUTE/COLLECT |
| cmd.byte_count | output | 16 | 512 for reads, 256 for COLLECT/WRITE_C, 0 for COMPUTE |
| cmd.m_valid / cmd.n_valid | output | 4 / 4 | Active rows/cols, 1..8 |
| cmd.k_valid | output | 7 | 1..64 for READ_A/B/COMPUTE; zero for COLLECT/WRITE_C |
| cmd.clear_acc | output | 1 | Only first READ_A of each output tile, chunk=0 |
| cmd.last_k | output | 1 | Last K chunk for READ_A/B/COMPUTE; zero otherwise |
| done_valid / done_ready | input / output | 1 / 1 | Whole-stage completion transfers at edge valid && ready |
| done.kind / done.ok | input | 3 / 1 | Must match outstanding kind; success/failure |

Hold valid and all payload stable under backpressure until handshake, except platform hard reset. At most one stage may be offered/outstanding; issue the next only after completion of the current stage. A command cannot complete before acceptance, nor at that same edge; stage-local work starts after command acceptance. Hold completion stable until accepted, consume once. Unexpected/stale/mismatched completions are design assertion failures, not software error codes. No CDC is implied. Done kind is diagnostic validation; no concurrent reorder is allowed. A soft reset stops offering later stages; already offered work remains stable, is accepted/drained and completes before local reset. Backpressure/timeout verification and physical bus drain are P2-03/04 gates.

READ_A acceptance clears accumulators only when clear_acc=1, then fills A scratchpad; READ_B fills B scratchpad. READ completion requires successful final read response plus all data committed to the respective buffer. COMPUTE success preserves sums across chunks. COLLECT serializes 64 INT32 accumulators into the 256-byte output buffer, zeroing M/N padding; WRITE_C success requires the last successful BRESP. Numeric masks must reject dirty padded input lanes. Non-DMA addr=0 and unused chunk/k fields=0 replace the P1 Python -1 sentinel; this is an explicit wire encoding.

Read address is `A/B_base + (tile*Q+chunk)*512`; write address is `C_base+tile*256`. Stage order is READ_A, READ_B, COMPUTE for each chunk, then COLLECT, WRITE_C per tile. k_valid specifies mathematical validity only. P2-02 still chooses valid-K versus fixed-64 feeder timing, SRAM latency and collector throughput; this ABI does not select either P1-05 cycle budget as measured latency. The adapter tests payloads and stage ordering but does not exercise the ready/valid handshakes above.

## 7. Diagram

The editable [Mermaid file](diagrams/P2_01_INTERFACES.mmd) contains this same block.

```mermaid
flowchart LR
  CPU["CPU / BSP: packing, cache, postprocess"] --> RB["32-bit Regbus CSR target"]
  RB --> CTRL["Job snapshot / serialized controller"]
  CTRL -->|"level IRQ"| CPU
  CTRL -->|"command valid/ready"| STAGE["DMA / compute / collector stages"]
  STAGE -->|"whole-stage completion"| CTRL
  STAGE --> DDR["AXI DMA / platform RAM"]
  CTRL --- POLICY["Integration parameters: CSR base, RAM regions, address widths"]
```

## 8. Provenance and exit gates

The local sibling Cheshire checkout inspected for integration shape is commit `292d2c091ffed3e194b0f437b5b3460813905e26`; `hw/cheshire_soc.sv` selects RegDataWidth=32 and external register slaves, while `hw/include/cheshire/typedef.svh` uses logic[31:0] data / logic[3:0] strobes. Its Bender.lock pins register_interface `5daa85d164cf6b54ad061ea1e4c6f3624556e467` (0.4.5). The public upstream typedef linked above was inspected on master; the locked dependency itself has not been built/validated here. No modifications to Cheshire are made. These observations establish the intended port shape, not a working SoC connection.

P2-01 exit evidence: 25-register table/schema/header, executable reset/busy/clear/race sequences, checked stage payload, P1-03 DDR execution through the P2 controller (including M=676,N=8,K=9), and a GCC C11 host smoke test. See [verification record](VERIFICATION.md). This closes the P2-01 **specification/Python gate**.

Open gates: RTL CSR assertions and Regbus BFM, synthesis/timing, cmd/done random stalls, stage timing/SRAM/tail decisions (P2-02), AXI burst/credit/error engines (P2-03), outstanding-traffic reset/drain (P2-04), RISC-V driver/cache/IRQ and actual platform map (P2-05). No FPGA, physical frequency, end-to-end latency or P1 hardware sign-off claim follows from Python success.
