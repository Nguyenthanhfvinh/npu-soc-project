# P2-05 — Integration decisions, selected Cheshire V0 profile

Date: 2026-10-18. The platform decisions below are now selected, concrete build
contracts. Decision closure is distinct from executed SoC/board acceptance.
Source profile, overlay, HAL, patch and verification evidence:
[platform/cheshire_v0](../../platform/cheshire_v0/README.md).

| ID | Selected P2 contract | Implementation/evidence |
|---|---|---|
| P2-D01 | valid-K, 14-edge mesh drain | P2-02 and P4 registered mesh |
| P2-D02 | A/B 512 B each, one enabled-edge synchronous read; C 256 B | P2-02 and P4 generic RAM/collector |
| P2-D03 | AXI64, aligned8, INCR, ≤16 beats, one burst, AW/W independent | P2-03, P4 actual beat-level simulation |
| P2-D04 | ABI 1.0 / 25 CSRs, full word, pre-edge, set-dominant W1C | Schema, Python/C and P4 CSR replay |
| P2-D05 | retained offer/owner; soft drain; FAULT_HOLD; qualified isolation | Signal protocol and separate supervisor MMIO, P4 guard |
| P2-D06 | nested tile/chunk/op loops; 32-bit count/index; cap65536 | P4 sequencer and exact-cap request |
| P2-D07 | external monitor; no extra core performance CSR | Model ledgers and simulation trace, no physical latency claim |
| P2-D08 | Cheshire/CVA6 profile selected below | HAL host tests/RV64 object; CVA6 execution gate remains open |

## Platform decisions PLAT-01…08

| ID | Locked baseline specification | Status / actual acceptance boundary |
|---|---|---|
| PLAT-01 | Cheshire 292d2c091ffed3e194b0f437b5b3460813905e26; CVA6 4c02b24fe7c04690f626776a92274da24f80d1da; AXI 78831b6feba265d5ee2683bbf42b4150f8a35c43; VCU118 xcvu9p-flga2104-2L-e; DefaultCfg overlay, one core, internal DMA/serial-link/VGA/USB disabled | DECISION CLOSED; source hashes pinned. Full dependency build/SoC boot not established |
| PLAT-02 | CSR [0x03010000,0x03010100), isolation [0x03011000,0x03011100); DRAM simulation baseline 8 MiB at0x80000000; uncached DMA [0x80400000,0x80800000); A0x80400000/B0x80600000/C0x807c0000 for selected workload allocation; whole-span/range/overlap checked | DECISION CLOSED; HAL/map tests and RTL generic address tests. Physical board DDR mapping unmeasured |
| PLAT-03 | address48/data64/masterID2 fixed0/USER2 fixed0; external master port0, xbar input2 (three inputs, outputID4); common100MHz, no CDC/width conversion; AXI INCR/SIZE3, ≤16beat/page boundary; cache/prot/qos/region/lock/ATOP=0 | DECISION CLOSED; local RTL BFM. Cheshire wrapper/full VIP remains an integration gate |
| PLAT-04 | A/B separate 64×64-bit logical 1R1W, sync read one enabled edge/CE-held response; C32×64-bit with 32 sequential collector writes and sync read; accumulator64×INT32 FFs; no double buffering; generic inferred registers initially | DECISION CLOSED; synthesizable wrappers, SRAM primitive mapping/timing still implementation work |
| PLAT-05 | common reset domain, async assert/sync two-edge deassert; soft reset retains live AXI offers; separate isolation REQUEST→two qualified fabric/reset/suppression samples→ACK→RECOVER→RECOVER_ACK→RELEASE. Protocol faults require downstream response-domain reset, not zero-count guess. Global reset of live source requires fabric isolation first | DECISION CLOSED; model/VP/local RTL protocol verified. Authentic downstream isolation/reset producer and physical outstanding proof remain OPEN |
| PLAT-06 | PLIC0x04000000/source58=intr_ext_i[0], M-hart0 context0; CLINT0x02040000, RTC32768Hz. Reserve uncached DMA carve-out by supplied cache-region patch, no cached aliases. RV64 fence iorw,iorw before START/after terminal; single owner; preserve buffers on timeout; capture ERROR_CODE before W1C and complete PLIC claim after device ACK | DECISION CLOSED; C11 HAL host-tested and RV64 cross-compiled; no cache-clean claim from FENCE. Real BSP/IRQ/cache visibility/boot remain OPEN |
| PLAT-07 | approved per-tensor symmetric V0, half-away-from-zero, bias before requant, hiddenINT8/ReLU, finalrawINT32. Trained MNIST MLP784→100→10 and CNN28NHWC→Conv3valid8→ReLU→Pool2→FC10; 100 held-out examples/model, calibration train-only | DECISION CLOSED; reproducible training/artifacts and backend parity in p3/04_trained_workloads; subset accuracy, not population/board proof |
| PLAT-08 | 100MHz/10ns target, VCU118 part above; external RTL traces for ledgers; no extra ABI counters; synthesis before P&R; report CPU/software/bus costs separately | DECISION CLOSED; XDC and generic synthesis evidence. Timing/resources/DDR bandwidth/speedup measurements remain OPEN |

The selected map and ID expansion derive from the pinned source, not synthetic
P3 addresses. Generic verification still tests uint64 and above4GiB arithmetic;
the selected physical wrapper must reject high bits before narrowing to48.

## Recovery authority and firmware lifetime

Software may request isolation, but cannot write ACK or supply a proof boolean.
The hardware guard counts accepted AR/RLAST and AW/B and observes fabric
isolation, old-response suppression and response-domain reset completion.
Malformed RLAST invalidates the drain count and requires the reset acknowledgement.
ACK needs two qualified edges. Timeout/W1C/START/soft reset alone never release a
faulted owner. See the exact [register/signal protocol](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md).

The old report_verified_isolation(True) event is removed from the active Python
FSM and live adapter. IsolationPins/isolation_edge samples explicit signals and
the current owner token; the token remains a model ownership check, not an AXI tag.
The VP and RTL expose a separate supervisor MMIO window without changing ABI1.0.

HAL object compilation is not firmware execution. None of these decision closures
establishes CVA6 boot, real cache/PLIC routing, physical isolation or FPGA timing.
