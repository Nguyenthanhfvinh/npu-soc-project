# NPU SoC V0 Architecture and Operating Flow

This document explains the active implementation cross-referenced against RTL and firmware through
**18 November 2026**, serving as the design and operating-principles reference for the project report.
Consult the [overall status](../../PROJECT_STATUS_REPORT.md),
[ZedBoard 100 MHz implementation](../../fpga/zedboard/README.md),
[engineering progression report](../PROJECT_ENGINEERING_REPORT.md), and
[pre-R2 audit](../../PROJECT_STATUS_AUDIT.json) for verification records.

The diagrams depict the verified RTL simulation configuration. On VCU118, both the OOC wrapper and
the R2 full SoC met 100 MHz timing on 16 November (WNS +0.066 ns, hold +0.011 ns) with the checkpoint-matched
CPU gate PASS (VCU118 bitstream not yet generated). On **ZedBoard Zynq-7020 (`xc7z020clg484-1`)**,
the microarchitecturally optimized `fpga/zedboard` branch achieves **100.0 MHz** on both the OOC wrapper (+0.561 ns WNS)
and the full PS+PL SoC (v2 build on 20 November: +0.533 ns WNS, +0.035 ns WHS, 23.95% LUT, 3 DSP48E1, 3 RAMB36E1), with generated
`.bit`, `.xsa`, and ARM Cortex-A9 `.elf` firmware, and has executed on physical hardware (selftest 185/185, 10,000 MNIST images bit-exact).
In all examples, indices start at 0; "edge" denotes a rising clock edge, and "enabled edge" denotes a rising edge where CE permits advancement.

| Topic | Sections |
| --- | --- |
| CPU/NPU work split and SoC diagram | 1–2 |
| Tiles/chunks, packing, and internal memories | 3–4 |
| Controller, CSR, DMA, systolic array, collector, and IRQ | 5–10 |
| Worked numerical examples and two-network flows | 11–12 |
| Stall/fault/reset behavior and timing interpretation | 13–14 |
| Sources and specifications for citation | 15 |

## 1. Problem Formulation and CPU/NPU Partitioning

The core computes `C[M,N] = A[M,K] × B[K,N]`:

```text
C[m,n] = sum(A[m,k] * B[k,n], k = 0..K-1)
```

A and B are signed INT8, each product is signed 16-bit, and products accumulate into raw signed INT32.
For K≤4,096, the worst-case magnitude does not exceed 67,108,864, fitting comfortably within INT32 without overflow.
The core does not perform bias addition, requantization, ReLU, or pooling.

| CPU / CVA6 Responsibilities | NPU Responsibilities |
| --- | --- |
| Prepare inputs, im2col, layout conversion, and packing | Read packed A/B operands via DMA |
| Program base addresses, M/N/K, and START through HAL | Partition output tiles/K chunks and sequence stages |
| Wait for and service IRQs, errors, and recovery | Compute GEMM across 64 PEs and accumulators |
| Unpack C, add bias, requantize, apply ReLU, pool, argmax | Collect and DMA-write packed raw INT32 C tiles |
| Allocate/retain buffers across full lifetime; enforce uncached/fences | Preserve ownership, backpressure, and fault states per contract |

This boundary allows a single GEMM engine to execute both fully connected layers and im2col-lowered
convolutions. Adding new network topologies or quantization rules on the CPU leaves ABI 1.0 and core
arithmetic untouched, though it does not imply speedup on every shape.

## 2. Full-SoC Architecture: Control, Data, and Interrupt Planes

```mermaid
flowchart TB
    subgraph SOC["SoC configuration used in RTL simulation"]
        CPU["CVA6: RV64 firmware + HAL + CPU operators"]
        FAB["Cheshire AXI interconnect / MMIO bridge"]
        PLIC["PLIC: source 58 → hart 0 M-mode"]
        CLINT["CLINT: timer/software interrupt"]
        subgraph NPU["NPU platform wrapper"]
            CSR["CSR 0x03010000: ABI 1.0 / 25 registers"]
            CTRL["Controller: tile / chunk / stage / owner"]
            COMP["A/B SRAM → systolic compute → C SRAM"]
            DMA["AXI DMA: data 64 / ID 0"]
            GASKET["Isolation gasket: hold / drain / block stale responses"]
            SUP["Supervisor MMIO 0x03011000"]
        end
        DDR["Queued DDR target + commit/reset/generation guard"]
    end
    CPU <-->|"CPU load/store and MMIO"| FAB
    FAB -->|"MMIO decode"| CSR
    FAB -->|"Supervisor MMIO"| SUP
    FAB <-->|"PLIC registers"| PLIC
    FAB <-->|"CLINT registers"| CLINT
    CSR -->|"Snapshot + START"| CTRL
    CTRL -->|"Command / completion"| COMP
    CTRL -->|"Command / completion"| DMA
    COMP <-->|"Operand load / packed C store"| DMA
    DMA <--> GASKET
    GASKET <-->|"DMA master, addr 48 / data 64"| FAB
    FAB <--> DDR
    CSR -->|"DONE/ERROR IRQ"| PLIC
    PLIC -->|"MEIP"| CPU
    CLINT -.->|"MTIP/MSIP, not NPU DONE"| CPU
    SUP -.->|"Isolation / recovery"| GASKET
    SUP -.->|"Target reset / qualification"| DDR
    DDR -.->|"Retirement / idle / fence ACK"| SUP
```

Diagram source: [01_soc_architecture.mmd](diagrams/01_soc_architecture.mmd).

**Control path:** The CPU performs MMIO writes across the interconnect/bridge to CSRs. The CSR block validates
the job and latches a configuration snapshot; the controller issues internal commands to DMA, compute, and collector engines.
Command/completion signals remain internal—the CPU does not intervene per stage.

**Data path:** The CPU prepares packed buffers in DDR; the NPU DMA master
reads and writes through the isolation gasket and fabric. The CPU never writes internal A/B SRAMs directly
through a CSR window. This dedicated NPU DMA is distinct from Cheshire's optional system DMA.

**Interrupt path:** CSR latches sticky DONE/ERROR bits and asserts `irq_o` according to the enable mask. PLIC source
58 raises MEIP to hart 0 M-mode. CLINT services timer/software interrupts and does not
substitute for the NPU DONE interrupt path.

**Safety path:** A dedicated MMIO supervisor coordinates REQUEST/RECOVER/RELEASE.
Isolation ACK is hardware-derived from boundary state and DDR retirement/reset qualification, never a
software-writable bit asserting safety by fiat.

| Interface | Selected Implementation |
| --- | --- |
| NPU CSR | Base `0x03010000`, 32-bit MMIO data, full-word writes |
| Supervisor | Base `0x03011000`, separate window from core CSRs |
| NPU DMA master | Platform 48-bit addr / 64-bit data / 2-bit master ID, fixed ID = 0 |
| DDR tensor carve-out | Uncached `[0x80400000,0x80800000)`, 4 MiB |
| PLIC / CLINT | `0x04000000` / `0x02040000` |
| Clock/reset | Common 100 MHz; asynchronous reset assertion, two-edge synchronous deassertion in wrapper |

The generic core validates full uint64 addresses; the wrapper narrows physical addresses to 48 bits only after
width and range checks pass. Within the boot-configured fabric, master-prefix routing maps NPU ID 0
to fabric ID 8; that bus ID must not be confused with a job ID or traffic epoch. There is no asynchronous CDC
adapter in this profile.

## 3. Partitioning Matrices into Output Tiles and K Chunks

Each PE(i,j) computes one element of an 8×8 output tile. When K exceeds 64, an output tile is accumulated
across multiple K chunks of up to 64 elements each:

```text
MT = ceil(M/8)             NT = ceil(N/8)
T  = MT * NT               Q  = ceil(K/64)
t  = mt * NT + nt          // mt outer, nt inner

rows    = min(8, M - 8*mt)
cols    = min(8, N - 8*nt)
valid_k = min(64, K - 64*q)
```

For each `(mt,nt)` tile, chunk index q runs from 0 to Q−1. After Q chunks, the accumulators hold
the complete sum over K for the current tile. Only then does the controller collect and store C before advancing
to the next output tile. R2 enables `ENABLE_PINGPONG=1` by default: COMPUTE on chunk q
runs in the background while READ_A/READ_B for chunk q+1 fill the alternate bank. Bank switching waits until
compute finishes; a load error or abort drains background compute before retiring.
COLLECT/WRITE_C do not overlap across tiles. Setting `ENABLE_PINGPONG=0` restores serialized R1 scheduling.

### 3.1. DDR Layout Differs from Standard Row-Major Matrices

The CPU packs operand images ordered by output tile → K chunk → K-local word → lane.
One 64-bit A word holds eight rows at the same k; one 64-bit B word holds eight columns at the same k.
For K-local index u in 0..63 and lane i/j in 0..7:

```text
addr_A(t,q,u,i) = A_BASE + (t*Q + q)*512 + 8*u + i
addr_B(t,q,u,j) = B_BASE + (t*Q + q)*512 + 8*u + j
addr_C(t,i,j)   = C_BASE + t*256 + 4*(8*i + j)

A_byte = A[8*mt+i, 64*q+u]  if in bounds, else 0
B_byte = B[64*q+u, 8*nt+j]  if in bounds, else 0
```

Byte lane 0 occupies bits `[7:0]`. C is stored as little-endian INT32, row-major across PEs within a tile,
packing two adjacent 32-bit results per 64-bit word. Total byte allocations for a job are:

```text
A_BYTES = T*Q*512
B_BYTES = T*Q*512
C_BYTES = T*256
```

Packed A repeats across N tiles and packed B repeats across M tiles. Because V0 does not detect or
reuse shared operands across output tiles, buffer footprints and bus traffic can exceed the logical
matrix size severalfold. This is a deliberate planner/DMA simplification trade-off, not a
bandwidth-optimal layout.

### 3.2. Tails and Padding

DMA always loads a full 512 B for A and 512 B for B, even when `valid_k=1`. Compute reads
only `valid_k` words, and row/column valid masks gate off lanes outside M/N. While the CPU writes canonical
zero padding, functional correctness is enforced by hardware valid masks so dirty padding bytes never
contribute to MACs. The collector still writes a full 256 B C tile with invalid output lanes forced
to zero, and CPU unpacking extracts only the logical M×N elements without exposing padding to the application.

For K=65, chunk 0 has 64 valid K steps, whereas chunk 1 has 1 valid K step while still occupying
512 B of A and 512 B of B in DDR. Hardware never executes 63 extra padded K steps in the final chunk.

## 4. Internal NPU Datapath and Buffer Roles

```mermaid
flowchart LR
    DMA_R["DMA read: READ_A / READ_B"]
    A["A SRAM R2: 2 banks × 64 × 64-bit = 1,024 B"]
    B["B SRAM R2: 2 banks × 64 × 64-bit = 1,024 B"]
    SA["A row skew: lane i delayed by i enabled edges"]
    SB["B column skew: lane j delayed by j enabled edges"]
    PE["8×8 registered PE mesh: A moves right, B moves down"]
    ACC["64 INT32 accumulators in PEs: hold outputs in place"]
    COL["Collector: 32 writes × 64-bit"]
    C["C SRAM: 32 × 64-bit = 256 B"]
    DMA_W["DMA write: WRITE_C"]
    CTRL["Controller + compute CE / valid / first-chunk clear"]
    DMA_R -->|"64 beats per buffer"| A
    DMA_R -->|"64 beats per buffer"| B
    A -->|"Sync read: 8 INT8 / enabled edge"| SA
    B -->|"Sync read: 8 INT8 / enabled edge"| SB
    SA --> PE
    SB --> PE
    PE -->|"MAC: acc += signed A × signed B"| ACC
    ACC -->|"After final K chunk"| COL
    COL --> C
    C -->|"32 beats, with SRAM read latency"| DMA_W
    CTRL -.-> A
    CTRL -.-> B
    CTRL -.-> SA
    CTRL -.-> SB
    CTRL -.-> PE
    CTRL -.-> COL
```

Diagram source: [02_npu_datapath.mmd](diagrams/02_npu_datapath.mmd).

| Component | Capacity / Access Path | Content Lifetime |
| --- | --- | --- |
| A SRAM | R2: two banks × 64 words × 64-bit = 1,024 B; DMA and compute access opposite banks | Two K chunks within the same tile |
| B SRAM | R2: two banks × 64 words × 64-bit = 1,024 B; DMA and compute access opposite banks | Two K chunks within the same tile |
| PE accumulators | 64 × INT32 = 256 B registers | All Q chunks of a single output tile |
| C SRAM | 32 words × 64-bit = 256 B; written by collector, read by DMA | From collect completion until WRITE_C finishes |

Total R2 A/B/C logical SRAM storage is 2,304 B; the 256 B PE accumulators are dedicated registers, not a
second C SRAM. The platform maps the three SRAMs onto three RAMB36E2 macros whose physical capacity exceeds
the logical bytes used.

A and B have independent read ports—one per buffer—allowing compute to consume eight
INT8 A elements and eight INT8 B elements on the same enabled edge rather than time-multiplexing a shared 64-bit
port. SRAM reads are synchronous with one-enabled-edge latency and `rvalid`;
holding CE low freezes the output response. Storage arrays are not bulk-zeroed on reset: reset invalidates
ownership/validity so subsequent stages read only freshly loaded data.

Although the primitive wrapper supports byte write masks, the scratchpad path currently asserts `0xff`
for full-word writes. DMA C writes likewise transfer all eight bytes per beat without using byte strobes to suppress
M/N tail padding. R2 permits DMA writes into the bank opposite active compute reads, with SVA assertions
checking bank collisions and ownership. Setting `ENABLE_PINGPONG=0` preserves serialized R1 behavior.

## 5. Controller: Stage Offer, Acceptance, and Completion

| Kind | Stage | Engine | Payload Bytes | Completion Condition |
| ---: | --- | --- | ---: | --- |
| 0 | READ_A | DMA read | 512 | Entire LOAD_A succeeded and quiesced |
| 1 | READ_B | DMA read | 512 | Entire LOAD_B succeeded and quiesced |
| 2 | COMPUTE | Compute | 0 | All valid K words read and mesh drained |
| 3 | COLLECT | Collector | 256 | C word 31 written |
| 4 | WRITE_C | DMA write | 256 | All write bursts, including valid final B response, completed |

Each stage descriptor also carries tile, chunk, address, rows, cols, valid_k, and clear/last flags.
READ_A/B offsets equal `(t*Q+q)*512`; WRITE_C offsets equal `t*256`.

The RTL controller implements **IDLE → OFFER → OWNED**, plus DRAIN when a DMA error/abort must wait for
background compute to finish, and HOLD when bus quiescence cannot be proven.
R2 retains stage ownership while background compute is active or a completion remains pending.
These controller states are distinct from CSR STATUS phases; do not conflate the two
state sets into a single synthetic FSM diagram.

```text
stage_accept = stage_valid && stage_ready && engine_ready

Per tile:
    acceptance order per q: READ_A → READ_B → COMPUTE
    R2: COMPUTE q runs in background while READ_A / READ_B q+1 target the alternate bank
    then: COLLECT → WRITE_C

S = T * (3*Q + 2)
```

OFFER holds the descriptor payload steady until handshake. OWNED retains stage authority while awaiting completion
from the matching engine. CSR `ACTION_INDEX` increments only upon successful,
quiesced, non-aborted completions. Registered engines never accept and complete a stage on the same clock
edge. Total action count is snapshotted at job start; it equals neither AXI burst count
nor MAC count. Controller `index_o` tracks the foreground stage ordinal and may advance when COMPUTE
launches into the background, so it is not identical to CSR `ACTION_INDEX`.
If background and foreground completions coincide on the same cycle, `stage_advance_o` for the background stage
defers by one cycle via `bg_pending_q` so every completed action is counted exactly once.

Descriptor `clear_o` tags the first READ_A of a tile to document clear ownership. **Actual RTL clears
accumulators upon accepting the tile's first COMPUTE**, gated by
`start_i && clear_acc_i` with `clear_acc_i=(chunk==0)` in `npu_top`. Subsequent COMPUTE
chunks flush only forwarding-valid/skew state while preserving accumulators. Do not misread the
descriptor flag as an extra SRAM-clear cycle or per-chunk accumulator clear.

## 6. CPU/HAL CSR Programming and Job Launch

Offsets below are relative to CSR base `0x03010000`:

| Group | Offset / Role |
| --- | --- |
| ID, CONTROL, STATUS | `0x00`, `0x04`, `0x08`; CONTROL START=1, SOFT_RESET=2 |
| IRQ and errors | IRQ_ENABLE `0x0c`, IRQ_STATUS `0x10`, ERROR_CODE `0x14`, REJECT_STATUS `0x18` |
| Version | ABI_VERSION `0x1c` |
| A/B/C bases | A_LO/HI `0x20/0x24`; B `0x28/0x2c`; C `0x30/0x34` |
| Shape | M `0x38`, N `0x3c`, K `0x40` |
| Progress | ACTION_INDEX `0x44`, ACTION_COUNT `0x48`, JOB_COUNT `0x4c` |
| Capabilities/limits | `0x50` through `0x60`; 25 registers total |

Job submission sequence:

1. The HAL checks dimensions, action cap, alignment, containment within the 4 MiB carve-out,
   and buffer non-overlap. This is software defense-in-depth; CSR hardware validates independently.
2. While IDLE and not isolated, the CPU writes A/B/C low/high words and M/N/K, enabling IRQs
   when using interrupt mode. Operand buffers must already be populated in memory.
3. Execute `fence iorw,iorw` prior to START to enforce MMIO/memory ordering. The carve-out must be uncached
   with no cached alias; a fence does not clean or invalidate caches.
4. On the clock edge accepting a valid START, CSR latches the snapshot, action count, and job ID and enters BUSY,
   asserting registered pulse `start_o`. The controller observes `start_o` on the next edge and
   offers READ_A, which DMA accepts once ready. Do not claim DMA transfers begin on the exact
   clock edge of the CPU START write.
5. Configuration writes while BUSY are rejected. Writing START while BUSY sets sticky `REJECT_STATUS` without
   overwriting the active snapshot or launching a second job. STATUS reads reflect pre-edge state, so reading
   on the completion edge itself may still return BUSY.

Validation enforces strict error precedence: dimensions/cap → A alignment/overflow → B → C →
overlap → address width/RAM allowlist. Multi-error requests therefore deterministically report
the highest-priority error code. Narrowed internal CSR arithmetic still checks full 32-bit raw dimensions
and 64-bit addresses with 65-bit carry.

## 7. DMA: Bursts, Handshakes, and Consumable Data

Each beat transfers 8 B. Bursts are segmented according to:

```text
beats = min(bytes_left/8, 16, (4096 - (address mod 4096))/8)
AXLEN = beats - 1, AXSIZE = 3, AXBURST = INCR
```

The 16-beat cap is a V0 design choice, not an AXI4 protocol limit.
For example, a 512 B transfer starting at page offset `0xff8` issues a 1-beat burst to the 4 KiB boundary,
followed by bursts of 16, 16, 16, and 15 beats—still 64 beats total, split across five bursts;
a page-aligned 512 B LOAD uses four 16-beat bursts.

**Read:** DMA asserts ARVALID/payload and holds them stable until ARREADY. Following the AR handshake,
it receives R beats while checking RRESP, RID, and exact RLAST placement. Valid beats may write into SRAM
as they arrive. If the stage subsequently faults, SRAM may contain a partial prefix, but the controller never
launches COMPUTE on that prefix; only full, error-free READ_A/B completion grants data
validity to the next stage. Do not describe physical SRAM loading as an atomic all-or-nothing write.

**Write:** DMA performs synchronous C SRAM reads, latches WDATA/WLAST, and holds them steady whenever WREADY is low.
AW and W advance independently so slaves accepting W-before-AW or AW-before-W both succeed. Synchronous SRAM read
latency and WDATA holding registers introduce inter-beat bubbles in the current RTL; do not assume back-to-back
single-cycle W beats on every clock.

**Gasket:** The isolation boundary buffers an entire write burst before exposing it to the fabric. It accepts
independent AW/W from the core, then forwards AW/W to the fabric once the address and all W beats are buffered, without
forcing WVALID to wait on AWREADY. Normal B responses back to the core additionally wait on endpoint
`commit_idle_i`, whereas mismatched BID faults immediately. Because of gasket store-and-forward buffering, fabric-side
AXI master traces differ in cycle timing from core-side DMA traces.

**Completion:** WRITE_C is not complete merely because AW or WLAST handshaked; DMA waits for
valid B responses across all bursts, and the controller raises `job_done` only after the final WRITE_C finishes.
In SoC simulation, the queued DDR target asserts B after physical array retirement; a physical board
DDR controller must supply an equivalent commit/idle/fence guarantee rather than mere queue acceptance.

## 8. Systolic Compute: Why A and B Require Lane Skew

PE(i,j) holds the accumulator for `C[8*mt+i,8*nt+j]`. A steps right across PEs while
B steps down, spending one enabled edge per registered hop. Injecting all lanes simultaneously
without skew would cause A and B elements from different K indices to collide inside PEs.

Delaying A row i by i enabled edges prior to row entry and B column j by j enabled edges
prior to column entry—combined with j horizontal hops for A and i vertical hops for B—aligns matching K
tokens at PE(i,j) on the exact same enabled edge:

```text
relative arrival edge = k_local + i + j
acc[i,j] += sign_extend_32(signed8(A) * signed8(B))
```

This is **output-stationary**: partial sums remain resident inside each PE while A and B flow across
the mesh, and accumulators never shift through the array. Valid bits travel alongside operands so MACs occur only when both A-valid
and B-valid are asserted. Up to 64 PEs compute concurrently once the mesh is full on a full tile,
whereas M/N tails, mesh fill/drain, and DMA transfers reduce effective utilization.

### 8.1. Edge-by-Edge Schedule in `npu_compute.sv`

Let E0 denote the clock edge on which COMPUTE is accepted, assuming `CE=1` thereafter:

| Edge | Activity |
| --- | --- |
| E0 | Latch rows/cols/valid_k; flush forwarding/skew valid bits; clear accumulators if chunk 0 |
| E1 | SRAM accepts read for word 0; synchronous read data emerges after the edge; no token-0 MAC yet |
| E2 | PE(0,0) MACs K-local token 0; skew registers begin shifting subsequent lanes |
| E3 | PE(0,0) receives token 1 (if valid); PE(0,1) and PE(1,0) receive token 0 (if lanes in bounds) |
| E(k_local+i+j+2) | PE(i,j) MACs the corresponding K-local token |
| E(valid_k+15) | Full 8×8 mesh budget finishes; `done` holds until consumed by the controller |

Active compute after acceptance spans `valid_k+15` enabled edges: one SRAM-prime edge,
`valid_k` token injection edges, and 14 drain edges (`(8−1)+(8−1)`). On a full 8×8 tile,
PE(7,7) performs the final MAC on the final edge; on M/N tail tiles, the last useful MAC finishes earlier,
but RTL retains the fixed full-mesh drain budget. PRIME/WAVE labels are explanatory aids
rather than RTL enum names—the implementation uses active flags and counters.

Assertion of `done_o` does not mean the collector has run or the job is DONE; the controller must still
consume completion, run COLLECT, and complete WRITE_C. Do not sum this compute edge table alone as
end-to-end CPU/SoC latency without accounting for stage dispatch, handshakes, C SRAM reads, and AXI latency.

### 8.2. When CE Is Low

During active compute, deasserting CE freezes issued/tick counters, SRAM read/response registers,
lane-skew shift registers, PE forwarding/valid registers, and accumulators in lockstep. Freezing PEs while letting the feeder or SRAM
advance would drop or duplicate operand tokens. Restoring `CE=1` resumes cleanly from the exact held token.
Compute CE does not freeze CSR, controller, or DMA logic. The platform wrapper ties
`compute_ce_i=1` and `stage_ready_i=1`; these hold ports serve core-level verification and are not
software-exposed CSR clock gates.

## 9. Collector, Packed C, and Completion IRQs

The collector runs only after the final chunk's COMPUTE finishes. It reads the 64-element accumulator vector
and writes 32 words into C SRAM at one word per enabled edge, finishing at `words=31`. Word w
packs linear lane `2*w` into the lower 32 bits and lane `2*w+1` into the upper 32 bits, where linear lane index is
`i*8+j`. Out-of-bounds M/N lanes remain zero from initial clear and valid masking.

Once COLLECT completes, DMA reads C SRAM and writes all 256 B per tile to DDR. Software must not read
job outputs as a valid inference merely because COLLECT finished or an early tile was written;
only terminal DONE guarantees complete, valid output in memory.

```text
irq_o = OR(IRQ_ENABLE & IRQ_STATUS)
IRQ_STATUS.DONE = bit 0; IRQ_STATUS.ERROR = bit 1
```

`IRQ_STATUS` is sticky W1C, with set-dominance if a new event coincides with a W1C write. Firmware interrupt flow:
MEIP → `mtvec` → verify `mcause` → PLIC claim source 58 → HAL reads STATUS/ERROR prior to ACK,
executes fence and W1C on observed bits → PLIC complete source 58 → `mret`.
PLIC claim/complete does not clear NPU `IRQ_STATUS` automatically. If FAULT_HOLD keeps BUSY asserted, the HAL retains
buffer ownership, and firmware may mask NPU IRQs to prevent re-entering the trap during recovery.

Pinned profile PLIC addresses: source 58 priority=`0x040000e8`, enable word containing
source 58=`0x04002004` bit 26, threshold=`0x04200000`, claim/complete=`0x04200004`.
These offsets belong specifically to this pinned Cheshire profile, not generic RISC-V platforms.
The firmware WFI loop guards the interrupt-enable/global-mask window to prevent lost wake-ups.

## 10. End-to-End Job Sequence

```mermaid
sequenceDiagram
    participant CPU as CVA6 / HAL
    participant CSR as CSR / IRQ
    participant CTL as Controller R2
    participant DMA as AXI DMA
    participant MEM as DDR target
    participant BUF as A/B two-bank SRAM + C
    participant PE as Compute / collector
    participant PLIC as PLIC
    CPU->>MEM: Pack A/B into uncached DMA window
    CPU->>CSR: A/B/C, M/N/K, IRQ mask; fence; START
    CSR->>CTL: Validate + valid snapshot
    loop Each output tile
        CTL->>DMA: READ_A / READ_B chunk 0 into bank 0
        DMA->>MEM: AR; receive R / RLAST / RRESP
        DMA->>BUF: Load full operand chunk
        loop Each K chunk q
            CTL->>PE: COMPUTE q, bank q mod 2, valid_k
            par Compute chunk q
                PE->>BUF: Sync read bank q mod 2
                BUF-->>PE: A/B vectors, lane skew, registered hops
                PE-->>CTL: Compute done after full-mesh drain
            and Prefetch if q+1 remains in tile
                CTL->>DMA: READ_A / READ_B q+1 into alternate bank
                DMA->>MEM: AR; R / RLAST / RRESP
                DMA->>BUF: Write bank opposite compute, check errors
                DMA-->>CTL: Load done + quiesced
            end
            Note over CTL,PE: Switch read bank only after compute done; abort/error must drain background compute
        end
        CTL->>PE: COLLECT after final chunk
        PE->>BUF: 32 packed C writes
        CTL->>DMA: WRITE_C 256 B
        DMA->>MEM: Independent AW/W; wait for valid B
        Note over DMA,MEM: Target model completion includes commit fence; physical DDR MIG remains OPEN
    end
    CTL->>CSR: job_done after final WRITE_C
    CSR->>PLIC: Sticky DONE, IRQ if enabled
    PLIC-->>CPU: MEIP / trap
    CPU->>PLIC: Claim 58
    CPU->>CSR: Read status/error, fence, W1C
    CPU->>PLIC: Complete 58
    CPU->>MEM: Fence, unpack C, CPU post-processing
```

Diagram source: [03_job_sequence.mmd](diagrams/03_job_sequence.mmd).

The CPU submits a single job and receives a single terminal completion/IRQ—never per-stage IRQs for
READ_A, READ_B, or COMPUTE. Multi-burst DMA transfers and multi-stage controller schedules remain encapsulated within one job.
In multi-layer networks, the CPU unpacks raw INT32 C, runs post-processing operators, and submits the next layer's
GEMM job. Keep stage completion and job completion clearly separated in technical descriptions.

## 11. Worked Examples: From Arithmetic to Bus Traffic

### 11.1. Small 2×3×5 GEMM

```text
A = [ 1 -2  3  0  4 ]       B = [ 1  0  2 ]
    [-1  2  0  1 -3 ]           [ 0  1 -1 ]
                                [ 2 -1  0 ]
                                [ 1  1  1 ]
                                [-1  2  1 ]

C = [ 3  3  8 ]
    [ 3 -3 -6 ]
```

Here T=1, Q=1, rows=2, cols=3, valid_k=5, S=5, and six PEs produce active outputs.
A word 0 packs bytes `[1,-1,0,0,0,0,0,0]` as `0x000000000000ff01`;
B word 0 packs `[1,0,2,0,0,0,0,0]` as `0x0000000000020001`.
PE(0,0) accumulates `1*1 + (-2)*0 + 3*2 + 0*1 + 4*(-1) = 3`.

DMA still reads 512 B of A and 512 B of B, compute reads only five words per SRAM, and DMA writes
256 B of packed C: word 0=`0x0000000300000003`, word 1=`0x0000000000000008`, and
word 4=`0xfffffffd00000003` holding C[1,0]=3 and C[1,1]=−3.
CPU unpacking extracts only the six logical INT32 outputs (24 B), discarding the remaining padding.

### 11.2. Tail Case 17×19×65

MT=3, NT=3, T=9; Q=2; K tail=1, M tail=1, N tail=3. Each tile executes eight stages:
`RA0 → RB0 → COMP0 → RA1 → RB1 → COMP1 → COLLECT → WRITE_C`, totaling S=72.

| Quantity | Formula | Result |
| --- | --- | ---: |
| Packed A | 9×2×512 | 9,216 B |
| Packed B | 9×2×512 | 9,216 B |
| Packed C | 9×256 | 2,304 B |
| DMA / compute / collect stages | 45 / 18 / 9 | 72 stages total |

Breakdown by stage kind: READ_A=18, READ_B=18, COMPUTE=18, COLLECT=9,
WRITE_C=9 (total 72). DMA accounts for 36 reads + 9 writes = 45 stages—do not double-count
the 9 writes. With page-aligned A/B/C bases, bus traffic comprises 144 read bursts + 18 write bursts
= 162 AXI bursts, distinct from the 72 controller actions. This is an analytical layout calculation, not a new test run.

### 11.3. GEMM Layers in the Two Selected Networks

| Layer | M×N×K | T | Q | Final K | Actions |
| --- | --- | ---: | ---: | ---: | ---: |
| MLP FC1 | 1×100×784 | 13 | 13 | 16 | 533 |
| MLP FC2 | 1×10×100 | 2 | 2 | 36 | 16 |
| CNN Conv | 676×8×9 | 85 | 1 | 9 | 425 |
| CNN FC | 1×10×1,352 | 2 | 22 | 8 | 136 |

For CNN FC, T×Q=44: READ_A=44, READ_B=44, COMPUTE=44, COLLECT=2,
WRITE_C=2, totaling 136 actions. Combined READ stages equal 88 because T×Q counts READ_A and
READ_B separately. Buffer sizes are 22,528 B each for A and B, and 512 B for C.

## 12. MLP/CNN Execution Flows and Quantization Boundaries

**MLP:** 784 INT8 inputs → pack A, pair with prepacked weights B → GEMM 1×100×784
→ unpack 100 INT32 → add bias → half-away requantize/clamp INT8 → ReLU → pack next A
→ GEMM 1×10×100 → unpack 10 INT32 → add bias → INT32 logits → argmax.

**CNN:** 28×28×1 NHWC input → CPU im2col 676×9 → GEMM 676×8×9 → raw Conv
26×26×8 → bias/requantize/ReLU → 2×2 stride-2 max pool → 13×13×8 → NHWC flatten
1,352 INT8 → GEMM 1×10×1,352 → add bias → INT32 logits → argmax.

`im2col` orders rows by `(oh,ow)` row-major and K columns by `(kh,kw,cin)` with `cin` varying fastest.
Logical Conv weights `[Cout][kh][kw][Cin]` map to `B[K,N]`. FC flattening preserves
NHWC order matching the trained FC weights. Because layout mismatches still produce numerically legal INT8 tensors
while corrupting inference semantics, dedicated intermediate tensor checkpoints guard every stage.

In active firmware, weight matrices B are prepacked in the load image/artifacts while the
CPU dynamically packs activations A and unpacks C. Pooling into flatten can alias the same byte buffer
since flattening is a pure view reshape; having two logical verification checkpoints does not imply redundant MACs.
Quantized INT8 input artifacts feed directly into inference; the raw pixel `pixel >> 1` adapter is a separate preprocessing
step and must never be applied a second time to already-quantized INT8 inputs.

## 13. Stalls, Faults, Reset, and Isolation Recovery

```mermaid
flowchart TB
    FAULT["Protocol fault / external target watchdog"]
    HOLD["FAULT_HOLD: retain owner and buffer lifetime; no DONE"]
    REQ["Isolation REQUEST: block new admissions, hold exposed frames"]
    DRAIN{"Can target and boundary drain cleanly?"}
    RESET["Reset target/response domain; retire generation; block old commits/replays"]
    CLEAN["Clean queue/gasket + commit fence ACK + no pending commit"]
    QUAL["Qualification across consecutive sample clocks"]
    ACK["Hardware ISOLATED_ACK"]
    REC["HAL sends RECOVER; core recovery ACK while isolated"]
    REL["HAL observes RECOVER_ACK then sends RELEASE"]
    IDLE["IDLE: restore ownership for new jobs"]
    WAIT["Wait / report recovery not met; timeout does not produce ACK"]
    FAULT --> HOLD --> REQ --> DRAIN
    DRAIN -->|"Yes"| CLEAN
    DRAIN -->|"Hung or untrusted drain"| RESET
    RESET --> CLEAN
    CLEAN --> QUAL --> ACK --> REC --> REL --> IDLE
    QUAL -->|"Conditions not met"| WAIT
    WAIT --> CLEAN
```

Diagram source: [04_fault_recovery.mmd](diagrams/04_fault_recovery.mmd).
This diagram represents a cross-module coordination workflow rather than the state enum of a single RTL FSM.

| Scenario | Required Behavior |
| --- | --- |
| Stage VALID while not READY | Hold payload steady; never launch downstream engine before handshake |
| AR/AW/W stalled | Hold VALID/payload until handshake; WDATA/WLAST must not advance with free-running counters |
| CE low during active compute | Freeze RAM response, counters, skew, PEs, and accumulators together, resuming cleanly at the held token |
| Properly framed RRESP SLVERR/DECERR | Drain issued burst, suppress subsequent bursts, block COMPUTE on faulted buffer, report read error code 5 |
| Properly framed BRESP error | Report write error code 6; C may be partially written; suppress DONE and subsequent tiles |
| Early/missing RLAST, wrong ID, unframed response | Protocol fault; distrust drain completion; hold FAULT_HOLD and buffer ownership |
| Soft reset with offered/owned stage or frame | Never retract VALID mid-handshake; finish/drain accepted work without launching new stages/bursts before asserting reset ACK |
| Software poll timeout | Return timeout status while retaining buffer ownership; never assume in-flight transactions stopped |
| W1C/START/soft reset during FAULT_HOLD | Never drop ownership or re-arm autonomously; require qualified isolation and recovery |

Asserting global NPU reset while fabric transactions remain in flight requires system-level coordination
across isolation and reset domains. Toggling NPU reset alone to wipe internal counters is never a valid
substitute for graceful draining or qualified recovery. Target reset in the workflow above is a guarded
endpoint retirement operation, not an uncoordinated reset of a live AXI master.

CSR STATUS encodes IDLE=`0x10`, BUSY=`0x01`, DONE=`0x02`, and terminal ERROR=`0x04`.
Both QUIESCE and FAULT_HOLD present `BUSY|QUIESCE = 0x09` because ABI 1.0 allocates no separate HOLD bit.
Software must never infer buffer safety from pending ERROR alone—the HAL checks BUSY as well.

Supervisor registers: CONTROL at offset `0x00` (REQUEST=1, RECOVER=2, RELEASE=4), STATUS at `0x04`
(request / isolated ACK / recover ACK), `REQUEST_ID` counter at `0x08`, and target-reset extension
at `+0x14` (write 1 while REQUEST is active; read active/done). Because target reset unblocks hung endpoints
so isolation can qualify, it may be issued prior to `ISOLATED_ACK`.
`REQUEST_ID` increments on REQUEST, whereas the wrapper's traffic epoch advances upon qualified ACK; standard AXI
carries no custom epoch sideband.

The gasket blocks new admissions while holding/draining exposed frames. The simulated DDR target models
four burst slots and three beat stages tagged with admission generation through physical array
retirement. Target reset cancels stale-generation entries and retires routing state with
terminal responses while the guard suppresses stale commits and replays. `ISOLATED_ACK` requires multi-sample
boundary/commit qualification and never treats timeouts or zeroed counters as proof once protocol framing is violated.
The 4,096-clock watchdog only triggers fault/isolation entry.

Beats committed prior to a fault are not rolled back. The core retains ownership until `RECOVER_ACK`,
allowing clean buffer reuse only after RELEASE. Physical board deployments require equivalent endpoint reset,
retirement, and response guards; fixed ID = 0 cannot detect forged responses injected with current-epoch metadata downstream of the trusted guard.

## 14. Timing Milestones That Must Not Be Conflated

| Milestone | Meaning |
| --- | --- |
| START accepted | CSR latched configuration snapshot; no output exists yet |
| COMPUTE done | Current chunk drained through the mesh; further chunks or collect/store remain |
| COLLECT done | C SRAM populated; DDR C has not yet been written |
| Final WRITE_C completion | Core may assert `job_done` if no error or abort occurred |
| Qualified isolation ACK | Boundary and endpoint state are safe per recovery contract; not job DONE |
| IRQ serviced | CPU handled pending NPU IRQ and PLIC claim/complete, distinct from core completion cycle |

The P2 internal cycle ledger `T*(33+K+15Q)+stall_edges` models only internal compute/collector
edges (e.g., 3,430 internal cycles for CNN FC and 4,845 for CNN Conv).
Full RTL/SoC execution adds controller dispatch, completion handshakes, C SRAM reads, AW/W bubbles, gasket buffering, fabric/DDR latency,
CPU packing/ISR/post-processing, and golden tensor verification. Cite
[CPU metrics](../soc_boot_20261018/metrics.json) for firmware simulation scope and the
[timing report](../csr_width_20261021/TIMING_REPORT.md) for wrapper clock closure;
never extrapolate hardware speedup or silicon DDR bandwidth from the internal ledger.

## 15. Authoritative References for the Architecture Chapter

| Topic | Reference |
| --- | --- |
| Consolidated core/SoC contract | [Consolidated MAS](../../p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md) |
| Packing, addressing, and padding | [P1-03 HAS](../../p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md) |
| Enabled-edge, skew, and CE model | [P2-02 MAS](../../p2/02_compute_timing_feeder/P2_02_COMPUTE_TIMING_MAS_V0.md) |
| Physical RTL implementation | [RTL top](../../p4/rtl/npu_top.sv), [controller](../../p4/rtl/npu_controller.sv), [compute](../../p4/rtl/npu_compute.sv) |
| DMA and isolation boundary | [DMA](../../p4/rtl/npu_axi_dma.sv), [gasket](../../p4/rtl/npu_axi_isolation.sv) |
| CPU, IRQ, and tensor software path | [HAL](../../platform/cheshire_v0/npu_hal.c), [firmware](../../platform/cheshire_v0/firmware/main.c) |
| Isolation protocol | [Protocol](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md), [CPU boot configuration](../../p4/soc_boot/README.md) |
| Verification and scope bounds | [SVA mapping](../../p4/ASSERTION_MAPPING.md), [validation evidence](../csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md), [status](../../PROJECT_STATUS_REPORT.md) |
| ZedBoard Zynq-7020 100 MHz optimization | [ZedBoard README](../../fpga/zedboard/README.md), [SoC record](../../fpga/zedboard/reports/soc_100mhz/implementation.json), [verification](../../fpga/zedboard/reports/verification.json) |

Worked numerical and traffic examples in this document are analytical derivations from the layout and RTL and must not
be added to test execution counts. When citing PASS results, reference the corresponding suite's JSON record
and preserve the exact scope (reference model, RTL simulation, OOC wrapper, or physical board).
