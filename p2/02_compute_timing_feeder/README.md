# P2-02 — Compute Timing, Feeder & SRAM (V0, R1)

Integrated and corrected from the supplied Downloads R0 package. The active model selects **valid-K tails**, one-enabled-edge synchronous A/B reads, a bounded lane-skew/registered 8x8 mesh and 32-cycle packed output collection. It connects to the installed P2-01 ABI 1.0 controller and P1-03 addressed DDR without changing earlier package sources.

- [MAS](P2_02_COMPUTE_TIMING_MAS_V0.md) — selected timing, interfaces, counters and acceptance gates.
- [Compute reference](compute_timing_reference.py) — standard-library Python; begin_chunk/step expose CE-held and enabled clock edges.
- [Controller/DDR bridge](controller_compute_integration.py) — actual P2-01 actions drive loaded operands, compute, collect and output stores.
- [ABI integration checklist](P2_01_ABI_INTEGRATION_CHECKLIST.md) and [R1 review fixes](REVIEW_FIXES_R1.md).
- [Editable diagram](diagrams/P2_02_COMPUTE_TIMING_V0.mmd) — identical to the MAS block.
- `tests/` — **38 tests**: arithmetic, edge state/CE, validation, controller faults/reset and P1 crosschecks.
- `test_against_p102_p103.py` — standalone numerical, packing and P1-05 budget crosschecks (3 tests already included in the 38).
- `P2_02_TEST_RESULTS.txt`, `_OPT.txt`, `P2_02_CROSSCHECK_RESULTS.txt`, `_OPT.txt` — fresh installed-model logs.
- `P2_01_ABI_REGRESSION.txt`, `_OPT.txt` — P2-01's 28-test Python/C regression rerun after integration.
- `SHA256SUMS.txt` — local manifest; [archive](archive/README.md) preserves the original ten R0 files and package-root metadata.

From the project root (Python 3.10+, standard library):

```powershell
python -m unittest discover -s p2/02_compute_timing_feeder/tests -v
python -O -m unittest discover -s p2/02_compute_timing_feeder/tests -v
python p2/02_compute_timing_feeder/test_against_p102_p103.py -v
python -O p2/02_compute_timing_feeder/test_against_p102_p103.py -v
python p2/01_register_abi_interfaces/generate_abi.py --check
python -m unittest discover -s p2/01_register_abi_interfaces/tests -v
python -O -m unittest discover -s p2/01_register_abi_interfaces/tests -v
```

Expected: 38/38 P2-02 and 3/3 standalone crosschecks in both modes, zero skips. P2-01: 28/28, zero skips with GCC installed for its host C11 test. Crosschecks permit P102_PATH/P103_PATH/P105_PATH overrides; absent sources produce SKIP and do not establish verified integration. This installation uses project-relative sources.

Timing is **internal compute/collector only**: `T*(33+K+15Q)+stall_edges`, T=ceil(M/8)*ceil(N/8), Q=ceil(K/64). Results: 3,430 for 1x10x1352; 4,845 for 676x8x9. These exclude DMA/controller/software latency. The MAS reconciles the conditional P1-05 serialized budget without double-counting collection.

A set of stall ticks means one held edge per logical WAVE tick; a dict supplies a positive duration at each tick, e.g. `run_gemm(a,b,{(0,0):{0:5,14:3}})`. Direct `TileWave.step(False)` can freeze PRIME or WAVE, preserving RAM, skew, PE and accumulator state. Unknown tile/chunk keys are rejected.

This is MAS/Python verification. RTL, actual SRAM primitives, AXI/backpressure, platform reset isolation, IRQ/cache integration and FPGA timing remain unverified. Next: **P2-03 — AXI DMA timing/handshakes/errors**. See [P2 status](../README.md).
