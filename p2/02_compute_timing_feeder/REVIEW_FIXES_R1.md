# P2-02 review and local integration fixes (R1)

Input: `C:/Users/vinh/Downloads/NPU_SoC_P2_02_Compute_Timing_V0_R0`. The supplied ten P2-02 files remain identical in archive/R0; original ZIP-root README and SHA manifest are retained separately. Active files are the corrected R1 package.

| Finding in R0 | R1 correction | Evidence |
|---|---|---|
| Stalls add wall time inside a logical loop; no public held-edge state observation | begin_chunk/step explicitly freezes PRIME/WAVE, RAM pending/ready, skew, forwarding and accumulators; arbitrary positive stall duration | Immutable pipeline snapshots across 23 held edges, including a nonempty mesh; integration resume/reset |
| Feeder uses full per-chunk history lookups | Bounded i/j-lane skew queues and tagged PE operands with K-alignment check | Exact diagonal K=1 MAC schedule, 64-read/64-K contract, unchanged numeric/timing crosschecks |
| ABI unavailable in source runtime; checklist unverified | Add stage-driven bridge using actual P2-01 controller/describe and P1-03 addressed DDR | FC, M/N/K tails, full CNN; premature work, descriptor mutation, faults and reset |
| Reset boundaries require explicit ownership rules when attaching compute | Drain a stage offered before reset, including pre-PRIME; bind runner to the accepted snapshot, not only wrapping JOB_COUNT | Mid-wave and pre-PRIME soft reset; old runner rejected after an identical new job starts following hard reset |
| Silently ignored stall-map keys; unchecked expected_cycles stall_count | Validate all keys/durations before execution; reject boolean/out-of-range inputs | Bad map and duration regressions; strict cycle count inputs |
| Packed types can produce TypeError or accept non-byte sequences | Explicit bytes/bytearray checks with ValueError | Invalid packed inputs checked before tile state mutation |
| Tile permits collect before compute, repeat collect and unlimited cumulative K | Lifecycle checks; full-size nonfinal K chunks; total K<=4096 | Lifecycle and 4096-boundary tests |
| Dynamic crosscheck imports do not register modules for dataclass lookup | Register in sys.modules before execution; clean on import failure | Installed P1-03/P1-05 dataclasses import and tests run in both modes |
| P1 crosschecks excluded from normal discover command | Include them in discovery; add P1-05 reconciliation | 38 discovered tests, including 3 crosschecks, zero skips |
| MAS diagram differs from editable file, including reversed done arrow | Use one identical block with compute_done from array to controller | Byte comparison of Mermaid block/file |
| Provenance says P1-05 R0; ABI metadata assumed missing; manifest points outside folder | Update to installed R1, actual ABI mapping, local manifest and fresh logs | Parent README status, package checksums, unchanged P1/P2-01 manifests |
| Timing could be mistaken for total job latency or universal lower bound | Separate internal ledger from conditional serialized P1-05 extension; count collection once | 3,430/4,845 internal; conditional 9,126/18,445 crosschecked against P1-05 |

Verification commands are in [README](README.md). Normal and optimized runs each pass **38 tests, zero skips**. Standalone P1 crosschecks pass 3/3 (included in 38). The unchanged P2-01 package passes its existing 28 tests, including GCC host C11, in both modes; new logs are stored here. Earlier P1 packages and P2-01 sources/manifests are preserved.

No RTL, AXI signal timing, physical RAM read/write collision behavior, technology macro, clock closure, full-system inference latency or FPGA validation was performed. Failures injected by the bridge are stage events, not a hardware error response BFM. Software reset sequencing is local behavioral evidence, not proof of interconnect isolation.
