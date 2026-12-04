# P3-03 — SystemC/TLM Virtual Platform V0 R0

A real C++17/SystemC VP: host initiator → CSR target → SC_THREAD sequencer/compute → DMA initiator → RAM target, with an `sc_signal<bool>` IRQ. ABI 1.0/25 CSRs and V0 packing are kept. The Python FSM/DMA is not called to produce DUT results; the P3-01 oracle only provides fixtures/expected values.

The gate scope is **loosely timed (LT), transaction/burst-level, host functional**. Each DMA request is one burst of at most 128 B, not crossing 4 KiB. Per-beat AW/W/R/B, SRAM/PE cycle accuracy, the CVA6 ISS, physical reset/isolation and FPGA remain OPEN. VP-01…09 in the P2 plan are not considered fully closed.

- [Contract and architecture](P3_03_SYSTEMC_TLM_CONTRACT.md), [verification mapping](VERIFICATION.md), [implementation report](P3_03_IMPLEMENTATION_REPORT.md).
- [C++ platform](include/platform.hpp), [engines](src/platform.cpp), [host driver](src/script_host.cpp).
- [Python client/scoreboard](vp_client.py), [network host](network_driver.py), [test suite](tests/test_platform.py).
- [Verifier](run_verification.py), [evidence directory](reports/), [diagram](diagrams/P3_03_VP.mmd).

Runs on WSL/Linux with Python 3.10+, CMake 3.18+, GCC/G++ and the SystemC development headers/library. Ubuntu dependencies: `build-essential cmake libsystemc-dev python3`; numpy and a C++ JSON library are not needed. The build finds CMake `SystemCLanguage` automatically, or falls back to the header/library for distros that only ship `libsystemc.so`.

From the project root on WSL:

```bash
python3 p3/03_systemc_tlm_vp/run_verification.py --run
python3 p3/03_systemc_tlm_vp/run_verification.py --check
python3 -O p3/03_systemc_tlm_vp/run_verification.py --check
```

To run directly on the Windows copy mounted in WSL:

```bash
cd /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit
python3 p3/03_systemc_tlm_vp/run_verification.py --run
```

The build directory is in the Linux temp directory; no Windows executable is written. The runner compiles Release (`NDEBUG`) and Debug+UBSan and runs 24 tests in Release normal/-O and Debug+UBSan normal/-O; the two Release modes also run 5 whole networks/10 GEMM/56 tensor comparisons. The subcase count and C++ run count are not a number of new unittests. `--check` checks the source/spec/artifacts/logs/manifest and structured results and does not run native tests. A missing compiler/SystemC/baseline is a FAIL, not a skip.

The entry baseline now recursively checks the mutable P3-02/P3-01/P2-05 native WSL PASS chain; sources, logs and manifests must be fresh. The [old WSL snapshot](../../reports/verification_snapshots/wsl_p302_20261018T091127Z/CAPTURE.json) keeps the history unchanged. The Windows BLOCKED state before the cleanup is preserved in `reports/technical_cleanup_20261018/before/` at the root. Release and Debug+UBSan both run 24 tests in normal/-O; Release additionally runs five synthetic networks per mode. The trained MNIST workload and accuracy are verified separately in [P3-04](../04_trained_workloads/README.md).

The authoritative results are in `reports/verification.json`; PASS is only valid when the three commands above complete and the fingerprints match. The model cost of 10 ns/clock is a testbench assumption, not a finalized Cheshire clock. CPU postprocessing runs as real host C11, not yet CVA6 firmware or trained accuracy.
