# NPU SoC V0 — P1-02 Compute Engine Pack

- `P1_02_COMPUTE_ENGINE_V0.md`: HAS architecture section (proposed design, not RTL sign-off).
- `P1_02_COMPUTE_ENGINE_V0.mmd`: editable Mermaid compute-only diagram.
- `systolic_reference.py`: pure-Python cycle-stepped reference model for 8x8 output-stationary dataflow.
- `P1_02_TEST_RESULTS.txt`: latest local test run (7 cases passed).

Run locally: `python systolic_reference.py` (Python 3, no third-party requirements).

The tests validate only *conceptual functional behavior, operand skew and K-chunk accumulation*; they do not verify synthesized RTL, AXI, timing, area or throughput.

This package follows `P1_01_SYSTEM_ARCHITECTURE_V0.md`, which follows `NPU_SoC_P0_V0_BASELINE.md`.
