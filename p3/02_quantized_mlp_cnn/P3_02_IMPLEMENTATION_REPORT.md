> Historical initial Windows delivery report below. Current native WSL PASS is authoritative in reports/verification.json and reports/DELIVERY_STATUS.json; original blocked bytes are retained in the root technical-cleanup before snapshot. References to mutable FAIL/normal logs below describe the earlier Windows run, not current execution.

# P3-02 report — Synthetic quantized MLP/CNN V0 R0

Implementation date: **18 October 2026**. The user finalized the reviewed profile + synthetic/LCG32. Scope: a functional network reference on the Python NPU model and host C11 CPU, not trained-model accuracy or hardware sign-off.

**Handoff status: BLOCKED_APPLICATION_CONTROL; full verification has not PASSED.** The user chose to accept the code and a BLOCKED report instead of changing or bypassing the Windows policy. Structured details are in [DELIVERY_STATUS.json](reports/DELIVERY_STATUS.json).

## Implemented

- An independent Python golden for im2col, weight reshape, bias, requant, ReLU, pool and argmax; GEMM uses the P3-01 golden.
- A separate C11 CPU implementation with INT64 checked arithmetic, host GCC/ctypes; it does not call the golden operators. The C headers/kernels can serve as firmware inputs but have not yet run on CVA6.
- MLP 784→100→10 batch 1/13 and CNN NHWC 28x28x1→Conv8→ReLU→Pool→FC10. Final logits are INT32; ties take the smallest index.
- 57 artifact files, 33 expected intermediate tensors, 44 C arrays, fixed seeds/M0/S/rational scales, checksums and byte regeneration.
- The live network runs GEMM using exactly the existing FSM/CSR/compute/DMA modules; the CPU processes the actual raw output and feeds the actual activation to the next layer. No fake C/golden completion.
- 43 unittests and 5 full network runs per mode; optional dequantized-synthetic float diagnostics, kept separate from the integer PASS.

## Confirmed results

[reports/verification.json](reports/verification.json) is the authoritative execution record, with per-command timestamps, Python mode, compiler/source/log hashes, fingerprints and results. Freshness check command: `python p3/02_quantized_mlp_cnn/run_verification.py --check`.

The final record currently states **FAIL** and must not be described as 43/43 normal/-O PASS. The causes are kept as they were:

- The P2-01 `-O` baseline ran 28 tests, but the C11 header executable hit `WinError 4551: An Application Control policy has blocked this file`; the suite has 1 error. The P2-05/P3-01 refresh chain therefore FAILED.
- When collecting the independent local record, P3-02 normal executed 21 tests, after which the `setUpClass` of OperatorTests hit the same error while loading the C DLL; 22 operator methods were not executed in this collection. The suite FAILED; nothing was skipped to pass the gate.
- In the session before the block, standalone normal 42 tests OK (before adding 1 diagnostic-schema test), standalone `-O` 43 tests OK, and the CLI's 3 complete standard networks matching every intermediate were observed. Those outputs remained within the working session; they are not fabricated into a new full runner JSON and do not replace the failed normal collection.
- The full 5-run normal/optimized matrix has not been fully collected. The coverage rows below are **requirements**, not results achieved by the final record.

The [blocked baseline log](reports/blocked_baseline/P201_optimized_WinError4551.txt), [FAIL baseline record](reports/blocked_baseline/P205_failed_regression.json), [P3-02 normal log](reports/unit_normal.txt) and [normal unit record](reports/unit_normal.json) are preserved. Native was not retried after the user chose the BLOCKED handoff. The data-only generator/golden/diagnostic checks can still run; they do not close the missing C/native gate.

| Group | Requirement per normal/-O mode | Scope |
|---|---:|---|
| Unittest | 43, zero skips | 22 operator + 15 artifact + 6 network/comparator |
| Standard complete networks | 3 | MLP batch 1, MLP batch 13, CNN batch 1 |
| Extra stalled network executions | 2 | MLP batch 1, CNN batch 1; actual stage/CE/AXI stalls |
| Actual GEMM jobs in the 5 runs | 10 | A network run is not counted as a unit test |
| Intermediate comparisons | 56 | 33 distinct expected tensors; every shape/dtype/value must match |
| Artifact byte regeneration | 57 files | Fixed source/seed/coefficients |
| Host C11 array representation | 44 arrays | Compiler + FNV over LE bytes in the unittest |

The table is the R0 coverage to be achieved; PASS/FAIL status and freshness follow the actual record/logs. Overlapping groups are not added up into a count of independent tests. The baseline runs attempted are recorded as FAIL because of the policy; an old PASS snapshot is not used to call them a current PASS.

Fixed distributions (not accuracy): MLP batch 1 ReLU has 10/100 nonzero, 11 values; batch 13 has 143/1,300 nonzero, 57 values; CNN has 1,744/5,408 nonzero, 37 values. The quant endpoints are 5/100, 111/1,300 and 0/5,408 respectively, all below the 1/4 threshold. There is no runtime scale tuning to pass tests.

## Kept unchanged and limits

ABI 1.0/25 CSRs, the GEMM/core profile and the P1/P2-01…04 sources/tests/logs/manifests are unchanged. The P2-05/P3-01 sources and artifacts are unchanged; evidence/logs/manifests were refreshed because the navigation changed. The P3-01 audit snapshot before the refresh is preserved byte for byte, including the UTC/Bangkok timeline and the 7/9 manifest coverage.

Synthetic weights only check the arithmetic/graph/layout; they do not prove a useful model or classification accuracy. Float numbers are only diagnostics of the dequantized synthetic network, not a trained float model. The per-layer cycle ledger excludes real CPU/BSP/cache/DDR and is not end-to-end latency; there is no speedup claim.

The SystemC/TLM VP, RTL/SVA, CVA6 firmware/cache/IRQ, physical SRAM/isolation and FPGA remain OPEN. Closing the P3-02 gate requires an environment/administration that allows the valid C tests, followed by rerunning the full `run_verification.py --run` and `--check` in normal/-O modes, without the agent changing the protection policy. Only after that gate does the VP continue; trained accuracy requires separate artifacts/dataset provenance.
