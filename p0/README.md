# P0 — Requirements & Feasibility

| Location | Content | Role |
|---|---|---|
| [requirements/NPU_SoC_P0_V0_BASELINE.md](requirements/NPU_SoC_P0_V0_BASELINE.md) | V0 baseline: INT8 × INT8 → raw INT32, K ≤ 4096, CPU postprocessing | Input to the P1 HAS; its status remains candidate according to the document |
| [requirements/P0_NPU_SOC_REQUIREMENTS.md](requirements/P0_NPU_SOC_REQUIREMENTS.md) | P0-R1 specification, fused output stage, V1a/V1b | Older document kept for comparison; not yet synchronized with V0 |
| [reference/](reference/README.md) | P0-R1 Python model, config and tests | Runnable reference; not yet the V0 golden model |
| [results/P0_TEST_RESULTS.txt](results/P0_TEST_RESULTS.txt) | Result log produced before the reorganization | Historical evidence; not an RTL/SoC result |

The new HAS is in [P1-01](../p1/01_system_architecture/README.md). The numeric contract, config, requirement IDs and per-layer tests must be synchronized before the existing reference is used to verify V0.


## Technical cleanup — 2026-10-18

The active reference/config/tests are migrated to V0 raw INT32, K4096, K_TILE64 and action cap65536; bias/requant/ReLU are CPU-only. See reference/README.md and its structured verification record. Earlier fused P0-R1 requirements and result logs are historical scope; pre-cleanup bytes are preserved in reports/technical_cleanup_20261018/before/ at root.
