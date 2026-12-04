# P3-03 — SystemC/TLM LT contract V0 R0

Date: 18 October 2026. A software VP increment on the existing ABI/V0. The PLAT-01…08 physical decisions are unchanged and no new platform addresses are allocated.

## 1. Modules and interfaces

`Host.bus` connects to `Npu.csr` through TLM-2.0 `b_transport`; `Npu.dma` connects to `Memory.socket`. `Npu.irq` is a SystemC signal output updated only by the clock thread. The sequencer/compute and CSR retirement run in separate SC_THREADs of the SystemC kernel. The Python engines are not called to perform DUT work. The probe target in the testbench only forwards malformed memory-payload tests to the same RAM target.

```mermaid
flowchart LR
  Host[Host driver / Python network orchestration] -->|TLM CSR b_transport| CSR[ABI 1.0 target]
  CSR --> Seq[SystemC sequencer / retained owner]
  Seq --> Compute[Functional INT8 GEMM / local buffers]
  Seq --> DMA[TLM DMA initiator]
  DMA -->|bounded INCR burst abstraction| RAM[Addressed RAM target]
  CSR -->|sc_signal bool| IRQ[Host IRQ observation]
  Oracle[Independent P3 golden / frozen artifacts] -. expected only .-> Check[External scoreboard]
  RAM -->|actual C image| Check
  Compute -->|packed output through DMA| RAM
```

The MMIO target handles one request per clock. The incoming delay is consumed with `wait` and delay=0 is returned; no temporal decoupling/DMI. Data is little-endian, exactly 4 B, streaming width 4, with all write bytes enabled; read byte enables do not change the full-word register read, as in the regbus reference. Unmapped/misaligned/outside the window → TLM address error; malformed length/width → burst error; partial write → byte-enable error; RO/reserved/illegal write → command error. Each error has no side effect from that request and does not block independent completions.

The CSR base defaults to 0; tests configure it 256 B-aligned and without overflow; it is not a physical memory map. `DMA_BITS`/`ALLOW` are configuration/harness and add no CSR. Allow intervals are internally inclusive so the last uint64 byte can be represented; Python converts the baseline half-open `[lo,hi)` to `[lo,hi-1]`.

## 2. CSR and completion rules

ID, capabilities, limits, IRQ/W1C, config-only-in-IDLE, sticky START reject and action count/index/job count follow the P2-01 generated header. Validation precedence: dimensions/action cap → A alignment/overflow → B → C → pairwise overlap → DMA width/whole-span allowlist. `128×256×2688` accepts 65,536 actions; K=2689 is rejected. That job is not executed to produce 65,536 actions in the validation test.

Read and write legality use the state before completion. W1C precedes the completion SET; START together with the final completion sees BUSY and is rejected. A result produced exactly at a clock-edge timestamp is only retired on the **edge with the larger timestamp**; it does not depend on which SC_THREAD the kernel evaluates first. Race tests must check through real transport, without calling a fake completion callback from Python.

Stages are generated on demand from the accepted snapshot: `(tile,chunk,READ_A/B/COMPUTE)`, then COLLECT/WRITE_C. Addresses are computed directly with checked uint64; the expected action plan is not loaded into the DUT. Ready is an internal stimulus: while an offer is not yet accepted, the payload/token are kept across soft reset and no DMA is created. Only acceptance runs the engine; completion comes after acceptance. The token is a local ownership monitor, not an AXI ID.

## 3. Memory/DMA abstraction

Each DMA transaction contains 1…16 beats of 8 B, data length ≤128 B, 8 B aligned, not crossing 4 KiB and not wrapping uint64. The DMA splits each stage itself into 512 B A/B or 256 B C. Mapped images have permissions; no dense RAM sized by address is used, so >4 GiB and the end of uint64 can be tested.

The target consumes `(beats+1+configured_stall)` clocks before completing. Reads copy from the actual RAM; writes commit the actual payload to RAM at completion. Therefore DONE only follows a successful final write response. A whole read stage is committed to the scratchpad after all bursts succeed; a failed prefix is not computed. A write error leaves the earlier bursts committed, without rolling back C; the whole inference is invalid.

Transactions are atomic per burst, **not an AXI beat BFM**. A stall is target completion latency and does not represent independent AWREADY/WREADY/RVALID/BVALID. Generic/address TLM errors are used as functional error stimuli corresponding to DMA codes 5/6; they do not prove AXI SLVERR/DECERR waveforms.

`Integrity.quiesced=false` is a test extension for untrustworthy results. The DUT keeps FAULT_HOLD/owner, STATUS=BUSY|QUIESCE, IRQ.ERROR and code 5/6; W1C/reset/START do not re-arm. A separate supervisor window at CSR_BASE+0x1000 uses REQUEST/ACK/RECOVER/RECOVER_ACK/RELEASE according to the [isolation protocol](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md). ACK requires two qualifying edges: fabric isolated, old responses blocked and response-domain reset done on a fault; no proof boolean is accepted from the CPU. `FABRIC` only provides stimulus pins from the simulation environment; the physical ACK generator has not been proven. The extension does not emulate RLAST and the LT VP does not count AXI beats; that part has separate P4 RTL evidence.

## 4. Compute and timing

The LT core computes signed INT8 × INT8 with functional tile/chunk loops and a checked INT32 accumulator; invalid M/N/K do not participate. A/B are independent 512 B buffers; the accumulator is cleared once per tile; COLLECT serializes 32 64-bit words over 32 enabled collector ticks, and invalid C lanes are zero. The register mesh/skew/SRAM primitives are not modeled; that obligation still belongs to P2-02/RTL.

CE holds the functional compute progression; periodic CE hold and target latency are recorded separately. The nominal compute/collector cost follows P2-02:

`T × (33 + K + 15Q)`, `T=ceil(M/8)ceil(N/8)`, `Q=ceil(K/64)`.

No-stall DMA is the sum of `beats+1` per burst, as in the P2-03 report. For example, FC/CNN/32×16×128/64×64×64 have nominal serialized ledgers of 9,482 / 19,295 / 3,976 / 18,048. `cycles` covers the whole simulation, including config/polling; `terminal_cycle-job_start_cycle` is the model's START-to-terminal time, plus offer/accept/retire overhead. The nominal ledger is not replaced by the simulation total, and neither is called hardware/inference latency.

The harness clock period is 10 ns with 1 ps resolution; CSR latency and dispatch are VP choices. The C11 CPU process and Python orchestration/file I/O are not part of simulated NPU time. No speedup is inferred.

## 5. Reset and gate limits

A soft reset while an offer is not yet accepted keeps the offer; while the DMA is owned, it drains exactly the bursts already issued, with no next burst. While compute/collector is owned, the local stage completes before the clean reset, with no further store. A reset together with the final completion produces no DONE. A clean reset clears config/counters/IRQ mask according to the ABI; time/trace/monotonic tokens are monitors outside the ABI and add no registers.

R0 has no arbitrary multi-ID traffic, AXI outstanding transactions, physical reset/CDC, external stale callback input, CVA6/Cheshire boot, cache coherence, interrupt controller or BSP. VP-04/06/09 and the physical parts of VP-01/02/03/05/08 are OPEN. The synthetic host network connects the actual raw VP C → C11 bias/requant/ReLU/pool → actual next-layer A; expected activations are not used as input.

Main API sources: [Accellera SystemC](https://github.com/accellera-official/systemc), [build instructions](https://github.com/accellera-official/systemc/blob/main/INSTALL.md), [TLM-2 LRM](https://www.accellera.org/images/downloads/standards/systemc/TLM_2_0_LRM.pdf). Primary internal sources: the P2-01 generated ABI/header, the P2-05 MAS/VP plan, the P3-01 vectors and the P3-02 approved quantization contract.
