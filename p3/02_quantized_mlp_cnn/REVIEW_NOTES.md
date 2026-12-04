# Review of the P3-02 draft

Status: **record of the review before finalization**, not a hardware sign-off. Cross-checked against [P0 V0](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md), the [P1-05 workload](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md), the [P3-01 golden](../01_golden_model_vectors/golden_reference.py) and the P2 contract. At the time of this review there was no implementation; the user later finalized the profile and synthetic + LCG32. The current contract and status are in [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md) and the [README](README.md).

## Points to clarify before finalization

| Point | Conclusion / proposal |
|---|---|
| Q-06 `bias <= 2^30` | The negative bound is missing. Change to `abs(bias)<=2^30`; validate before execution. `assert` may be lost under `-O`, so use explicit error checks |
| Accumulator bound | With weights excluding -128: the exact bound is `4096*128*127 = 66,584,576`, lower than the core's general bound. After bias the bound is `1,140,326,400`, still <2^31 |
| Q-07 multiplier range | Only the points `M0/2^S` in `[2^-32,1-2^-31]` are representable. No 0, 1 or >1. This limitation must be accepted or the profile corrected before the artifacts |
| Q-09/10 INT64 safety | With the finalized bound, product <2^62; adding half≤2^61 is still <2^63. A C-like path must promote types before adding/multiplying and must not use a signed-negative shift as a shortcut |
| Q-13 vs Q-14 | It must be stated that the final layer is an exception: GEMM+bias→INT32 logits, with no requant/ReLU/pool applied |
| Q-15 two input sources | The INT8 artifact goes in directly. A separate pixel adapter validates 0..255, then >>1; >>1 is not reapplied to the artifact. The -128 test is an INT8 test, not a pixel adapter result |
| MLP hidden | P1-05 uses hidden=128; the new draft uses 100. This is a valid new workload; the hidden-128 budget/sum must not be reused as a measurement of hidden 100 |
| Ties/saturation/pool | Ties must be within the p bound; INT8 saturation has bounds +127/-128; the negative pool test is a standalone operator test because the graph has ReLU before pooling |
| PRNG | The exact splitmix→xorshift seed/state/constants/byte mapping is not pinned. Reusing the P3-01 LCG32 is an alternative, not yet decided |
| Float scope | The float diagnostics section and the sentence “dequantize float later” must be made consistent: optional analysis outside integer inference, meaningful only once scales/provenance are defined |
| Trained vs synthetic | The source of the weights/model must be recorded. A synthetic fixture proves arithmetic functionality, not classification accuracy |

## Computed limits (not a P3-02 test PASS)

- `abs(raw)<=66,584,576`; `abs(raw+bias)<=1,140,326,400` if `abs(bias)<=2^30`.
- Product bound `2,448,832,296,242,380,800 < 2^62`; adding the max half stays within INT64.
- CNN Conv/FC: 425/136 actions.
- MLP batch 1 FC1/FC2: 533/16 actions.
- MLP batch 13 FC1/FC2: 1,066/32 actions.
- All shapes fit the V0 size limits and action cap. No network was executed and no vectors were generated in this review round.

## Proposal for the spec owner to finalize

Keep per-tensor, half-away-from-zero, INT32 final logits and two distinct input APIs as clarified in the draft. Keep the core's full signed INT8; forbid weight -128 only in the network validator. Accept the multiplier range below 1 if the artifacts satisfy it; raise a clear error when a value cannot be represented. Use the hidden-100 graph as a new workload, without modifying the P1-05 results.

The weight provenance, the exact PRNG and the per-layer multipliers remain open. The proposal is to start with **synthetic functional fixtures** and add trained artifacts separately; the PRNG may reuse the pinned LCG32 or fully pin a new algorithm. This is still a proposal that needs confirmation and must not be considered approved.

The P3-01/P1/P2 source files, vectors and evidence are unchanged. The P3-01 `run_verification.py --check` still PASSES before/after adding this draft document; that result does not verify P3-02.
