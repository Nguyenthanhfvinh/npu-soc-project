# P2-03 R1 fix and integration report

The defects found in the review round have been fixed and the DMA model has been connected to the controller/compute models in use. The completed scope is the MAS and the Python model; RTL has not been implemented or verified.

## 1. What was fixed

| R0 issue | R1 change | Test evidence |
|---|---|---|
| WVALID was only driven after the AW handshake completed, which could deadlock | AW and W are driven independently; accepted addresses and accepted W beats are tracked separately | A slave that waits for WVALID before AWREADY completes; AW before W, W before AW and same-clock cases all pass |
| Only one channel line per clock; simultaneous AW/W could not be represented | All five channels are recorded per cycle; the burst index is held before the clock edge | Per-channel checker catches AW changing while W still advances |
| Checker returned True for traces missing BRESP or with unfinished reads | By default, checks that transactions completed and no VALID is left held; a prefix must explicitly set require_complete=False | Traces with missing B, partial reads or a stalled AW are all rejected in completeness checks |
| The independent checker did not check burst limits or 4KiB boundaries | Address payload is checked as soon as VALID is asserted: uint64, 8 B aligned, INCR, SIZE=3, 1..16 beats, no page crossing | Traces reproducing a 17-beat burst and a 4KiB crossing are rejected |
| Wrong responses were only caught at handshake; early VALID was not caught | RVALID is checked after AR and BVALID after both AW/WLAST, including when READY is low | Test with early response VALID while READY=0 |
| README pointed to a nonexistent 03_axi_dma_timing | Commands/paths corrected to p2/03_axi_dma and parent documents updated | Discovery and --check commands run from the project root |
| ByteMemory allowed a negative length to become a Python slice | Checks type, positive length, uint64 range, payload bytes and a boolean write permission | Negative/zero/bool/wrong-type inputs all raise ValueError; memory is not modified |
| Wrong-type signals/injections could be used as booleans or fail late | Booleans, fault position, response code and abort_cycle are checked before the clock advances | Invalid Signals do not advance the cycle, create traces or write DDR |
| A wrong RLAST could finish at the expected beat count and then be treated as drained | protocol_fault is latched separately; quiesced=False and the bridge keeps ownership, requiring recovery instead of confirming a clean reset | Test with an RRESP error first and then a missing RLAST; the controller does not advance and there is no ghost DONE |

## 2. What was integrated

Added [controller_dma_integration.py](controller_dma_integration.py), which uses the existing P2-01 CSRController and P2-02 TimingDDRRunner. Each actual action is checked against the P1-03 plan before DDR is accessed. READ_A/B only deliver data to compute after the whole stage succeeds; the actual output from the collector is placed on WDATA and written per beat. No fake tile is written back to pass the scoreboard.

Verified that packed C is correct and A/B are unchanged for FC 1x10x1352, CNN 676x8x9, tail 17x19x65, 8x8x1 and the two GEMM workloads in the report. Cases include random/periodic stalls, a base near a page boundary, waiting for the final B, read/write errors, partial C, reset before and during DMA, a modified action and a stale completion after reset.

A soft reset stops after the burst currently in flight; no next burst is issued, no new compute/collect runs and no DONE is raised. The wrong-RLAST case is isolated at the model level; there is no physical recovery mechanism yet. Snapshot identity is only a Python ownership guard, not a new bus tag.

## 3. Cycle count update

AW and W can handshake on the same clock edge, so an unstalled 256 B WRITE_C drops from **36 → 34** clocks; a 512 B READ stays at 68 clocks. Updated the MAS, Mermaid, JSON and added [generate_reports.py](generate_reports.py) to generate/check report bytes.

| Workload | R0 serial total | R1 serial total |
|---|---:|---:|
| 1x10x1352 | 9,486 | **9,482** |
| 676x8x9 | 19,465 | **19,295** |
| 32x16x128 | 3,992 | **3,976** |
| 64x64x64 | 18,176 | **18,048** |

These are model clocks with an ideal responder, a page-aligned base and serial stages; they do not include CSR/dispatch/software or actual DDR latency, and they are not FPGA measurements. The P2-02 compute/collector cost is unchanged; the collector is not counted twice.

## 4. Confirmed results

- P2-03: **63/63 tests**, normal and -O, none skipped: 34 earlier tests adjusted for simultaneous AW/W + 15 regression + 12 integration + 2 report checks.
- P2-01: **28/28 Python/C tests** in each mode, none skipped, including the GCC C11 header smoke test.
- P2-02: **38/38 tests** in each mode, none skipped.
- The ABI generator --check and performance report --check match the saved files.
- New logs are in reports/. The P1/P2-01/P2-02 sources, manifests and earlier logs are unchanged; the parent navigation READMEs were updated.
- The 10 original R0 files, including the manifest and logs, are stored in [archive/R0](archive/README.md). The R1 manifest covers the archive as well and does not package caches.

## 5. Not yet confirmed

There is no RTL/VIP, actual Cheshire AXI ID/width/clock configuration, physical SRAM timing, cmd/done backpressure, reset isolation/outstanding recovery, RISC-V cache/IRQ or FPGA validation yet. The next step is P2-04 — the hardware controller and actual reset/drain. There is no change to ABI 1.0 and no claim of hardware sign-off.
