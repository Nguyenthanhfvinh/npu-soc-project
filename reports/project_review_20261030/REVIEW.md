# Gap Review of Remaining Project Work — 30 October 2026

These findings reflect the state **prior to the 30 October remediation pass**. Updated status resides in the
[30 October 2026 completion dossier](../project_completion_20261030/STATUS.md).
The freshness mismatches and antenna markers documented below describe the initial review snapshot.

Full-SoC/FPGA and ASIC sign-off are not yet complete. While NPU V0 already has verified
RTL, HAL, CVA6 firmware simulation, and standalone wrapper timing evidence, substantive engineering
work remains across physical integration, candidate-matched FPGA validation, the ASIC flow,
and verification record synchronization.

This review audited repository source code, requirements, documentation, and sealed records. Read-only
`--check` invocations verify evidence integrity rather than rerunning simulations, synthesis,
place-and-route, or hardware tests. In addition, 30 unit tests covering the FPGA reporting and candidate-selection
tools were executed in both normal and Python `-O` modes without restarting paused Vivado runs.

Primary scope covers `NPU_SoC_P0_Starter_Kit` across P0–P4, platform, FPGA, ASIC,
tools, and documentation; pinned Cheshire, Rocket Chip, and SCALE-Sim checkouts are upstream
dependencies/references and are not independently re-audited in full here.

## 1. Established Evidence vs. Open Sign-Off Gaps

| Area | Established Evidence | Remaining Gap for Scope Sign-Off |
| --- | --- | --- |
| NPU V0 core | INT8→INT32 GEMM; tiling/tails; CSR, DMA, IRQ, error, and recovery behavior in simulation | Zero functional TODOs/stubs found in custom code scanned; correctness remains bounded to the recorded test corpus |
| RTL/HAL/firmware | Generic RTL, HAL-driven RTL, CVA6/Cheshire CPU boot, trained MLP/CNN | Revalidate CPU suite on the exact CUT=1 FPGA queue variant; execute on physical hardware |
| NPU FPGA wrapper | OOC 100 MHz closure: WNS +0.885 ns, hold +0.027 ns | Wrapper OOC closure does not close full-SoC timing |
| Full-SoC FPGA | Full-RTL candidate routed with verified DRC, hold, and bus skew | Setup timing and CDC/reset qualification remain open; no candidate accepted for bitstream export |
| ASIC NPU | Standard-cell synthesis, gate replay, route, GDS, and extracted typical-corner STA recorded | Updated P&R driver left downstream physical records STALE; antenna DRC, LVS, formal equivalence, multi-corner STA, and foundry/DFT/power gates remain open |
| Documentation & records | Engineering report, HAS Word/PDF, and verification JSONs | P2/P3 freshness, FPGA summary, and top-level audit are out of sync; HAS predates the 29 October ASIC results |

## 2. Prioritized Action Items

### A. Resynchronize Verification Evidence — Confirmed Freshness Failures

Verifiers for P2-05, P3-01, P3-02, and P3-03 each exited with code 1 in both normal and `-O` modes.
Diffing stored input fingerprints showed a single changed file across all four records:
root `README.md`, with every other recorded input matching bit-for-bit. This indicates stale documentation
bindings rather than a numerical regression in the NPU.

`fpga/vcu118/verify_build.py --check` failed with `Active attempt scope changed` because the
top-level verification record still reflected an active run while `implementation_progress.json`
had transitioned to `FINISHED` after the user stopped `r2`. Consequently,
`tools/csr_width/publish.py --check` failed with `Full FPGA build status differs from its record`.

Resolution requires freezing documentation edits, running the legitimate dependency-ordered refresh chain, and republishing
the FPGA, manifest, and audit records—never hand-editing SHA-256 digests or PASS flags, while preserving historical execution timestamps where only integrity is rechecked.

Evidence: [command results](CHECK_RESULTS.json),
[P2/P3 fingerprint diffs](FINGERPRINT_DIFFS.json),
[FPGA check log](fpga_vcu118_verify_build.py_opt_0.log),
[publisher log](tools_csr_width_publish.py_opt_0.log).

### B. Close Full-SoC Setup Timing at 100 MHz

The latest completed full-SoC candidate, `closure_queue_full`, achieved WNS **−0.394 ns** and
TNS **−695.250 ns** across **5,294 failing setup endpoints** at a 10 ns period.
Passing hold (+0.006 ns), DRC (0), routing (243,397/243,397 nets), and all 14 bus-skew constraints
does not turn setup failure into timing PASS.

Run `closure_queue_spread_ui_r2` was stopped at the user's request (`returncode=255`), retaining
placed/physopt checkpoints without a final routed acceptance record; neither intermediate unrouted
numbers nor OOC wrapper timing may substitute for full-SoC closure.

Closing this gate requires completing a full-SoC candidate meeting setup, hold, DRC, bus-skew, and timing coverage
on the exact routed checkpoint (Vivado was not rerun during this read-only review).

Sources: [active timing comparison](../../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md),
[work-in-progress notes](../../fpga/vcu118/reports/WORK_IN_PROGRESS.md),
[full candidate acceptance](../../fpga/vcu118/reports/closure_queue_full_acceptance.json).

### C. Execute the CPU Functional Corpus on the Exact CUT=1 Candidate

`closure_queue_full_execution.json` retains `requires_full_soc_validation=true`, with no dedicated
CPU regression or attestation recorded yet for it or its continuation candidates. Baseline CPU PASS
results do not automatically validate the `CUT_OUP_POP_INP_GNT=1` queue variant.

Once a candidate passes physical timing/DRC gates, `verify_queue_soc.py` must run against that exact
implementation stage (223 boots/mode including 200 trained networks/mode in normal and `-O`), verifying
overlay, checkpoint, and calibration-ELF SHA-256 digests before emitting attestation. Bitstream export
already enforces this check programmatically.

Sources: [candidate CPU runner](../../fpga/vcu118/verify_queue_soc.py),
[bitstream gate](../../fpga/vcu118/run_bitstream.py),
[attestation](../../fpga/vcu118/attest_queue_soc.py).

### D. Complete Physical Reset/CDC Review and DDR4 MIG Isolation

Because `npu_cheshire_fpga_attach.sv` ties `ddr_fence_ack_i=0` and `ddr_commit_i=0` in the absence of
internal MIG commit/retirement/reset producers, physical isolation remains unclosed and `FAULT_HOLD`
retains buffer ownership—an explicit architectural safeguard that must never be bypassed by tying ACK high.

Full closure requires a physical endpoint reset/retirement/response-guard contract proving zero late writes or stale responses
post-recovery (the current MIG BSP also omits target-reset extension `+0x14`).

While the full candidate reduced `no_clock` and unconstrained internal endpoints to 0 (superseding legacy `2`/`63` counts),
`check_timing` still reports `no_input_delay=1`, `no_output_delay=1`, and `partial_input_delay=1`, requiring
dedicated I/O constraint and JTAG/MIG/reset CDC reviews backed by design-specific justification.

Sources: [attachment RTL](../../fpga/vcu118/rtl/npu_cheshire_fpga_attach.sv),
[BSP contract](../../fpga/vcu118/bsp/README.md),
[full candidate check](fpga_vcu118_run_full_queue_build.py_opt_0.log).

### E. VCU118 Hardware Bring-Up and Validation

No physical board execution record exists yet. Bring-up requires an accepted candidate bitstream,
clock-lock and MIG-calibration checks, a JTAG/debug loader workflow, fixture-paired ELFs,
CSR/DMA/PLIC smoke tests, on-board GEMM and MLP/CNN parity verification, and fault/reset testing.

Because current RTL boot simulation jumps directly to entry while bypassing optional boot ROM/LLC stages,
the physical board boot/BSP flow must be validated explicitly rather than loading a bare ELF without its preloaded tensor fixtures.

Sources: [BSP](../../fpga/vcu118/bsp/README.md),
[CPU simulation scope](../../p4/soc_boot/README.md).

### F. System Performance Benchmarking and Matched Baselines

Neither physical board latency/DDR-bandwidth/power measurements nor a matched-scope CPU-only baseline
were recorded at this milestone to substantiate end-to-end speedup claims (simulated firmware cycles include CPU overhead and golden
comparison, while 6.4 GMAC/s is the theoretical peak of 64 PEs at 100 MHz).

Any speedup or energy-efficiency claim requires unified workloads, data layouts, and CPU operators across baselines,
reporting latency, bus traffic, utilization, and power methodology consistently.

### G. Dedicated ASIC Flow Technical Gates

**Confirmed freshness failure:** `asic/summarize.py` exited with code 1, marking
`physical`, `streamout`, `postroute_timing`, and `drc` as **STALE** because 1 of the 624 pinned
physical inputs (`asic/physical.py`) changed hash, while `rtl`, `synthesis`, and `gate` remained PASS.
Accordingly, prior STATUS tables showing physical/streamout/timing PASS cannot be cited as currently fresh until
the driver change is reviewed and downstream stages are legitimately refreshed.

Evidence: [ASIC summary log](ASIC_summary.log),
[driver hash diff](ASIC_FINGERPRINT_DIFF.json).

The ASIC flow represents an educational typical-corner Nangate45 baseline using standard-cell memory rather than
tapeout-ready silicon, recording extracted steady-state STA of +5.60929763 ns setup WNS and +0.002397638 ns hold WNS at 10 ns.

Flat full-chip GDS DRC still reports **3 antenna markers**: 2 on `METAL5` (`clk_i`) and 1 on `METAL6` (`rvalid_i`)—confirming
that 0 detail-router violations do not substitute for GDS DRC—while automated diode insertion trials were blocked by missing library antenna ratios.

Remaining ASIC gates: commercial foundry PDK and compiled SRAM macros; RTL-to-netlist formal
equivalence; DFT/ATPG/MBIST; lint, reset/CDC/RDC, and constraint sign-off; multi-corner/multi-RC STA;
foundry DRC/LVS/antenna/IR/EM sign-off (upstream LVS deck absent at pinned revision); workload-activity power;
and expanding zero-delay gate replay beyond vectors/rejects/recoveries.

Sources: [ASIC status](../../asic/reports/STATUS.md),
[antenna findings](../../asic/reports/ANTENNA_FINDINGS.md),
[ASIC scope/gates](../../asic/README.md).

### H. Finalize Deliverable Documentation and Sign-Off Metadata

At this review point, the HAS lacked author, reviewer, owner, and release-approval metadata; the 28 October Word/PDF exports
predated the 29 October ASIC updates; and legacy traceability/README notes still described CPU boot, PLIC, and mapped SRAM
as unverified despite subsequent P4 records—requiring clear separation between historical milestone scope and current project status.

Sources: project dossier and HAS (kept outside this repository),
[P2 traceability](../../p2/05_soc_integration_verification/REQUIREMENTS_TRACEABILITY.md).

## 3. Out-of-Scope Extensions (Not Missing V0 Core Requirements)

- Executing bias, requantization, ReLU, and pooling on the CPU is the frozen V0 architectural contract.
- Linux/ONNX drivers, attention/softmax, multi-precision arithmetic, and cross-tile double buffering/overlap
  are future roadmap extensions rather than unfinished V0 core features.
- MLP 99/100 and CNN 97/100 accuracy figures apply strictly to the 100-image/model held-out subset;
  evaluating all 10,000 MNIST test images is required only if claiming full-dataset accuracy and does not replace bit-exact GEMM verification.
- Absence of standalone `p5`/`p6`/`p7` directories does not imply missing SoC/inference work—those deliverables reside in `p4/soc_boot` and `platform/`, leaving physical FPGA bring-up as the genuine open gate.

## 4. Review Verification Execution Summary

Exact commands, exit codes, durations, and logs are recorded in
[CHECK_RESULTS.json](CHECK_RESULTS.json). Passing NPU/CPU `--check` runs confirm input/artifact hash
integrity rather than running new simulations; likewise, FPGA `--check` verifies record integrity even when setup timing is OPEN,
and `asic/summarize.py` separates record integrity from clean DRC and tapeout readiness.

Across **33 total invocations, 20 exited with code 0 and 13 exited non-zero** (comprising read-only `--check` runs,
two 30-test FPGA tool unit-test runs, and one ASIC summary check—not NPU functional test counts).
The 13 non-zero exits correspond to the four stale P2/P3 verifiers, the top-level publisher, and the FPGA verifier (each in normal and `-O` modes),
plus `asic/summarize.py`, as diagnosed in Sections 2.A and 2.G.

The HAS manifest verified all 60 source hashes and 4 artifact hashes, confirming integrity of the 28 October build
without implying inclusion of newer 29 October ASIC results.

Recommended execution order: freeze docs and refresh stale verification records; close full-SoC timing and the
candidate-matched CPU gate; qualify physical reset/CDC/MIG isolation; and perform hardware bring-up and system benchmarking,
while advancing the standalone ASIC gates in Section 2.G toward target technology requirements.
