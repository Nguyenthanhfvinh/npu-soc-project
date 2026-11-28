# Native WSL cleanup / verification workflow

Run from the project root with Linux Python, GCC/G++, SystemC/CMake, Verilator,
Yosys and the RV64 unknown-elf compiler installed. NumPy is needed for P0 and
training; inference consumes pinned trained artifacts. No Windows policy change.

`snapshot.py` created the immutable pre-cleanup620-file snapshot and refuses to
overwrite it. Do not rerun it as a normal regression step. Historical Windows
blocked records and old source/manifests are preserved there and in earlier snapshots.

After source/spec changes, finish all edits before starting long evidence runs.
The dependency order for a full refresh is:

```bash
python p2/05_soc_integration_verification/verify_handoff.py --render
python tools/cleanup/run_p204.py
python tools/cleanup/run_p1.py --run
python platform/cheshire_v0/verify_platform.py
python p3/02_quantized_mlp_cnn/run_verification.py --run
python tools/cleanup/finalize_delivery.py
python p3/03_systemc_tlm_vp/run_verification.py --run
python p3/04_trained_workloads/verify_trained.py --run
python p4/run_verification.py --run
python tools/cleanup/publish_execution_summaries.py
python tools/cleanup/audit_all.py --run
```

P3-02 recursively reruns P2-05 and P3-01. Each package runner executes its normal
and optimized test modes itself; SystemC also builds Debug+UBSan for both modes.
Never start the next dependent mutation while a previous runner still verifies
its manifest. Trained and RTL runs may overlap only while their shared source
inputs stay unchanged. Final audit runs16 independent **read-only** freshness
commands, checks original snapshot bytes, P0/P1/P2-04 metadata and all9 manifests,
then writes the root status report/audit. It does not rerun numerical suites.

`refresh_manifests.py` refreshes inventories only when package metadata/docs
changed and P0/P1 executable source/results remain valid. It preserves actual
suite timestamps and refuses stale P0/P1 source. Source changes require a real
rerun, not a hash-only rebind. Likewise, a failed or missing gate is never SKIP/PASS.

`update_docs.py` and `close_traceability_debts.py` are one-time migration helpers,
not regression commands. Their changes are already reflected in active documents.

Local PASS does not close full Cheshire elaboration/boot, real cache/PLIC,
authentic downstream isolation/reset producer, primitive SRAM mapping, post-route
timing/resources or board measurements. PLAT decisions choose the build contract;
their physical acceptance is a separate gate.
