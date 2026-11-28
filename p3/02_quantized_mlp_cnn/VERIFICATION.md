# P3-02 verification obligations and evidence scope

Software profile approved; numerical PASS is exclusively integer bit-exact. P0/P2 hardware obligations remain open. The two implementations are independent: Python golden operators, C11 CPU operators; only tensor schema/serialization/constants/inputs are shared. Golden GEMM reuses P3-01; actual live GEMM reuses installed P2 FSM/CSR/compute/DMA without replacements.

Current delivery is **BLOCKED_APPLICATION_CONTROL**, not a passing final suite. The last normal record has21 executed tests and1 class-setup error; P2-01 optimized baseline also has a C executable policy error. Preserve these failures; do not interpret coverage plans below or older successful session output as a fresh complete PASS. User chose code/blocked-report handoff. See [implementation report](P3_02_IMPLEMENTATION_REPORT.md).

| Obligation | Evidence | Requirement / remaining gate |
|---|---|---|
| Q-06 signed bounds/no wrap | K4096 with x=-128,w=±127; raw/bias±bounds, native C preflight preserves output on invalid data | P0-CMP-001/003; RV64 execution not proven |
| Q-07…11 requant | Signed ties/near ties, shifts31/32/61/62, invalid product range, extreme M0/S, +127/-128 saturation asymmetry | Bit-exact CPU/golden, no hardware postprocessing added |
| Q-12…15 operators | ReLU±/0, pool equal/all-negative/odd geometry, first-index argmax ties/int32 extremes, all256 pixel inputs and invalid types | CPU fallback semantics; cache/IRQ integration still open |
| Layout | Explicit coordinate multichannel im2col and conv reshape vectors; C copy flatten; actual packed-C padding check | P0-CMP-002/VER-001 |
| Golden/CPU independence | Source import boundaries, native C call counters, host compiler flags/source hashes | Not two calls to one operator implementation |
| Artifact reproducibility | Two temp builds equal, all57 committed files regenerate, corruption/extra/missing/strict JSON tests | P0-VER-001; checksum is not signature |
| Header portability | C11 build/run reads44 arrays, LE byte FNV agrees with binaries | Host C only; not RISC-V firmware |
| Complete synthetic MLP | Batch1/13, FC100/FC10, raw/bias/round/quant/ReLU/logit/argmax all compared | P0-AI-001 functional model evidence; trained application/SoC still open |
| Complete synthetic CNN | im2col/weight mapping, conv, CPU bias/quant/ReLU/pool/flatten, FC and logits all compared | P0-AI-002 functional model evidence; trained accuracy/SoC still open |
| Actual next-layer dependence | Actual C/CPU activation feeds next GEMM; intentionally wrong expected tensor fails comparator | Expected outputs cannot supply inference inputs |

## Reviewed suite counts

43 unittest methods:22 operator,15 artifact/schema/independence/diagnostic-schema and6 network/comparator tests. Subcases include every tie/edge and all declared fixtures. No skip/fallback for GCC or missing modules. Native C builds with `-std=c11 -O2 -Wall -Wextra -Werror -pedantic`; library guards remain active regardless of Python `-O`. Boundary checks use explicit errors, not assert.

Live CLI runs three standard artifact cases and two extra runs with periodic independent stage-ready/CE/AXI stalls and page-edge bases. That is5 complete network executions,10 actual GEMM jobs and56 intermediate comparisons per mode, based on33 distinct expected tensors. Some coverage overlaps unittest; do not add these counts into unique tests/requirements. Every job checks actual accepted5-tuples, exact wire descriptors, burst geometry/traces, type/source identity, original A/B, zero C padding, MAC/clear/beat count, owner/index and final successful DONE.

Compiler/source hashes and per-network native call counts prove the C backend executed. All networks call bias twice, requant once, ReLU once and argmax once; logits are not requantized. CNN additionally calls native im2col/weight matrix/pool. Native pixel adapter is not called on artifact input. Model schema validates weight restriction separately from the full INT8 NPU core.

Generator pins nondegeneracy thresholds before tests: activations include zero/nonzero and at least4 distinct values; quant endpoint count less than1/4 of tensor. Report raw counts, not a classification score. Float diagnostics compare dequantized synthetic reference to integer outputs in common logit units; error magnitude/argmax agreement never determines PASS and is not accuracy on a dataset.

## Evidence chain and runner

`run_verification.py --run` refreshes P3-01, which refreshes P2-05. P2-05 runs six registered suites totaling200 test executions per mode; P3-01 runs38 tests,23 live GEMM runs and21 CSR checks per mode. Those are baseline regressions, not new P3-02 tests. Prior nine INT remain part of P2-04's51 suite.

The P3-02 outer record logs started/finished UTC and elapsed milliseconds for **each** command, actual optimization, executed test IDs, no-skip outcomes, per-tensor hashes, actual GEMM ledgers, compiler/source versions, fingerprints and manifest. `--check` checks current saved evidence and artifact bytes without rerunning inference. Source/spec/artifact/log change or missing coverage fails. Neither synthetic agreement nor a Python isolation callback closes VP/RTL/cache/reset/FPGA gates.

Byte-preserved [P3-01 review snapshots](../../reports/status_snapshots/p3_01_review_20261018/README.md) keep the prior reviewed timestamps/hashes auditable when mutable baseline records refresh. Historical draft/review text is labeled as historical; approved software contract is separate. Full hardware sign-off remains OPEN.
