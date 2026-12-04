# P3-03 — SystemC/TLM VP V0 R0 implementation report

Date: 18 October 2026. Handoff scope: a real C++17/SystemC LT VP, CSR/DMA TLM sockets, functional GEMM, addressed memory and host network integration. The sources/ABI/artifacts of the P1/P2/P3-01/02 packages are unchanged.

## Implemented

- CMake finds a SystemC distro or imported target, warnings-as-errors, Release and Debug+UBSan builds on WSL.
- 25 ABI 1.0 CSRs, byte-enable/error response mapping, whole-span checked uint64 allowlist, action cap and pre-edge MMIO/retirement.
- On-demand tile/chunk/stage loops; accepted ownership; actual read/compute/collect/write data through TLM RAM. No Python DUT FSM/DMA or expected-C injection.
- Functional raw INT32 math, one clear per tile, tail masks and output zero padding; serialized collector, explicit nominal/elapsed ledgers.
- Read/write faults, partial C, retained offer and soft-reset drain, conservative FAULT_HOLD without a fake release.
- Host MLP/CNN use the SystemC raw output and actual C11 CPU postprocessing; all intermediates are compared with the P3-02 artifacts.
- Reproducible verifier, structured traces, coverage bins, build/log/source hashes, no-skip matrix and manifest.

Test development caught an evaluation-order bug at a completion timestamp coinciding with a clock edge: the result now retires on the edge with the larger timestamp, so pre-edge read/START and set-dominant W1C do not depend on SC_THREAD ordering. The race tests are kept as regressions. This is a fix to the new VP model, not a fix or change to the baseline ABI.

## How to read the results

The authoritative record is `reports/verification.json`, created by the verifier from real execution. Required coverage: **24 directed tests per Release normal/-O mode**, **24 Debug+UBSan per normal/-O**, **20 GEMM vectors + 21 request checkpoints within the methods**, and **5 networks / 10 GEMM / 56 tensor comparisons per Release mode**. Overlapping groups are not added up into a count of independent requirements.

The actual results are stored in [reports](reports/). The read-only command `python3 p3/03_systemc_tlm_vp/run_verification.py --check` verifies that the record is still PASS and fresh. Changes to source/spec/vectors/logs make the check fail. A command's timestamp is its execution time, not evidence that the documentation was created at the same time.

Entry baseline recursively checks current mutable native WSL P3-02/P3-01/P2-05 PASS. Historical frozen WSL and Windows blocked records remain unchanged in snapshots; they are no longer the sole current baseline binding.

## Still open

LT transaction latency does not model independent AW/W, per-beat stalls/LAST, AXI IDs, CDC or hostile physical outstanding transactions. Functional compute does not model PE/skew/SRAM primitives. `Integrity.quiesced` is a test-target stimulus, not isolation proof; FAULT_HOLD is only released through supervisor MMIO and two qualified fabric/reset/suppression samples; the stimulus pins do not prove the physical fabric. There is no CVA6/Cheshire boot, cache/IRQ controller, real running firmware BSP or FPGA. Trained MNIST host parity/accuracy is verified separately in P3-04.

P3-03 only closes the **host functional SystemC/TLM LT** gate if the record is PASS; it does not close all of VP-01…09/P3 or full P2 sign-off. The next step requires finalizing the platform/ISS and physical interface inputs to build the SoC/firmware VP; RTL/SVA follows the P2-05 obligations kept open.


## Technical cleanup — 2026-10-18

Current verifier binds the refreshed active native WSL chain; Release and Debug+UBSan both run normal/-O. A separate supervisor MMIO/signal protocol replaces a recovery boolean, with two-edge qualification and hardware authority assumptions. Trained MNIST parity/accuracy is a separate P3-04 record; actual beat-level RTL evidence is a separate P4 record.
