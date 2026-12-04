# P3-02 — Quantization rules and sample networks V0

**HISTORICAL RECORD OF DRAFT R0-review.** Review date: 18 October 2026. Source: the user's proposed draft. At the time this draft was written, the profile had not been finalized and there was no implementation. The user later finalized the reviewed profile and synthetic + LCG32; the status/contract in use is in [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md). The empty boxes and pending-decision sentences below are kept as history and do not describe the current implementation status.

Scope: the CPU side and the integer golden around the existing raw INT32 GEMM core. ABI 1.0, the packing/stage contract and the core's full INT8 set are unchanged. The weight limits below apply only to the P3-02 network profile.

## 1. Proposed quantization decisions

| ID | Issue | Proposal after clarification | Finalized? |
|---|---|---|---|
| Q-01 | Zero-point | 0 for INT8 input, weights, activations and output | ☐ |
| Q-02 | Scale | Per-tensor activation/weights in V0; one `(M0,S)` pair per layer with INT8 requant output | ☐ |
| Q-03 | Weights | Symmetric `[-127,127]`, `-128` not accepted in network artifacts; the core/P3-01 still support full signed INT8 | ☐ |
| Q-04 | Activations | Built-in integer INT8 `[-128,127]`; ReLU output is still INT8, values `0..127` | ☐ |
| Q-05 | Bias | INT32 vector per output channel, scale `s_x*s_w`, broadcast over the M rows; added before requant | ☐ |
| Q-06 | Overflow protection | **`abs(bias) <= 2^30`**, not just `bias <= 2^30`. Compute `t=acc_raw+bias` in INT64, then check `abs(t)<2^31`; no wrap and no reliance on Python `assert` | ☐ |
| Q-07 | Multiplier | M0 built-in integer, `2^30 <= M0 < 2^31`; S built-in integer, `31 <= S <= 62`; `M=M0/2^S` | ☐ |
| Q-08 | Canonical source | The `(M0,S)` recorded in the artifact is authoritative for bit-exactness. If scales are stored, use Fraction/rational metadata; do not recompute the multiplier from float at inference | ☐ |
| Q-09 | Requant | `p=t*M0` in INT64, `y=sat8(round_shift(p,S))`; validate bounds before the operations that depend on them | ☐ |
| Q-10 | Rounding | Half away from zero, sign-symmetric, defined in section 2. Half-up is an alternative and has not been finalized as a replacement | ☐ |
| Q-11 | Saturation | Clamp after rounding to `[-128,127]`; no saturation at bias addition | ☐ |
| Q-12 | ReLU | After requant: `max(0,y)`; not converted to UINT8 | ☐ |
| Q-13 | INT8 output layer | GEMM → +bias → requant → ReLU if the graph has one → pool if the graph has one | ☐ |
| Q-14 | Final logits layer | **Exception to Q-13:** GEMM → +bias → keep INT32; no requant/ReLU/pool. Argmax per sample, ties take the smallest index | ☐ |
| Q-15 | Input | The INT8 artifact is the direct inference input and is not quantized again. A separate pixel adapter accepts integers `0..255` and returns `pixel >> 1` (`0..127`); out-of-range/wrong-type input is rejected | ☐ |

All type checks must exclude bool and float on the integer path. The `abs(t)<2^31` policy of Q-06 is a symmetric range stricter than the full INT32 range (excluding `-2^31`); with the bias/profile bounds above, that value cannot be produced from valid input. If the bias-addition API should support the full INT32 range, that must be an explicitly finalized change replacing this policy.

## 2. Bit-exact arithmetic and bounds

Proposed definition, with `p` an INT64 within the checked range and S as in Q-07:

```text
half = 1 << (S - 1)
if p >= 0:
    result = (p + half) >> S
else:
    result = -((-p + half) >> S)
```

A C-like path must multiply/promote to INT64 before adding/multiplying; build the shift constant with an INT64 type; do not right-shift negative numbers in place of the formula above. Both `-p` and the half addition are safe under the stated bounds. The contract checks must still work with Python `-O`.

With the Q-03 weights, `K<=4096`:

```text
abs(acc_raw) <= 4096*128*127 = 66,584,576 < 2^26
abs(t) <= 66,584,576 + 2^30 = 1,140,326,400 < 2^31
abs(p) <= 1,140,326,400*(2^31-1)
       = 2,448,832,296,242,380,800 < 2^62
half <= 2^61
abs(p)+half < 2^63
```

The exactly representable range of Q-07 is **`2^-32 <= M <= 1-2^-31`**, as the discrete points `M0/2^S`, not every rational in the interval. Multipliers of 0, 1 or >1 are not representable. An artifact requiring a multiplier outside the range must be rejected or the profile corrected first; no clipping or implicit left shift. Supporting larger/smaller multipliers requires re-finalizing the S range, the overflow proof and the vectors.

Reference rational scales, if present, must state the relation `ratio=s_x*s_w/s_y` for the requant layer. The artifact must distinguish the intended ratio from the executed multiplier `M0/2^S` and record the selection rule/tolerance if any. Final INT32 logits have scale `s_x*s_w` and need no requant pair. The integer/live golden only uses the stored executed pair.

## 3. Proposed network graphs

### CNN batch 1

| Layer | Tensor / operation | GEMM M × N × K |
|---|---|---|
| Input | `1x28x28x1` INT8 NHWC | — |
| Conv1 | Kernel 3x3, stride 1, valid, 1→8; raw output `26x26x8` | `676x8x9` |
| CPU postprocess | Bias → requant → ReLU, keeping NHWC `26x26x8` | — |
| Max pool | 2x2, stride 2, valid, per channel → `13x13x8` | — |
| Flatten/FC | Flatten NHWC, 10 INT32 logits after bias | `1x10x1352` |

`28-3+1=26`, `26^2=676`, `13*13*8=1352`.

### MLP with tails

| Layer | Batch 1 | Batch 13 variant | Postprocess |
|---|---|---|---|
| FC1 | `1x100x784` | `13x100x784` | Bias → requant → ReLU |
| FC2 | `1x10x100` | `13x10x100` | Bias → INT32 logits → argmax |

Hidden=100 is a **new P3-02 workload**, different from the hidden=128 MLP used in P1-05. Do not overwrite the CSV/JSON or reuse the hidden=128 cycle sum for the new graph. Batch 13 needs distinct samples to observe row-order/M-tail errors; not just one sample repeated.

All proposed jobs are within the V0 action cap:

| Job | T | Q | Actions `T*(3Q+2)` |
|---|---:|---:|---:|
| CNN Conv `676x8x9` | 85 | 1 | 425 |
| CNN FC `1x10x1352` | 2 | 22 | 136 |
| MLP FC1 `1x100x784` | 13 | 13 | 533 |
| MLP FC2 `1x10x100` | 2 | 2 | 16 |
| MLP FC1 batch `13x100x784` | 26 | 13 | 1,066 |
| MLP FC2 batch `13x10x100` | 4 | 2 | 32 |

This is a check of the formula/limits, not a count of executed jobs or a cycle/inference result.

## 4. Layout and tensor transfer

- Activations NHWC row-major; conv weights `[Cout][kh][kw][Cin]`.
- im2col A has rows `(oh,ow)` row-major; K columns in `(kh,kw,cin)` order, cin fastest. `B[k][n]=W[n][kh][kw][cin]` with the same mapping.
- Pooling keeps channels, output in `(oh,ow,c)` NHWC order. Flatten after pooling uses exactly NHWC; FC weights follow the same K order.
- The CPU only postprocesses the **valid logical C after unpack**. Do not add bias to packed padding lanes and then feed them into the next tensor.
- Live path: matrix/packing input → real GEMM through P2 → actual packed C → unpack → CPU postprocess → logical INT8 tensor → repack as the next layer's A. Expected tensors are not read to feed data to the next layer.
- Each transfer stage must compare shape/layout/dtype and every value; raw C, C+bias, rounded/preclip if exported, INT8 requant, ReLU, pool, flatten and logits are clearly named. Batch argmax returns one index per sample.

## 5. Artifacts and reproducible data — pending finalization

The sample networks may use small synthetic weights `[-20,20]` for functional checks; there is no trained model/dataset or accuracy claim. If synthetic is chosen, the artifact and every report must state this provenance clearly. Fixed per-layer M0/S are recorded in the artifact, chosen so the output is neither all zero nor all saturated; the distribution check criteria must be defined before the gate is closed.

The PRNG is still an open decision: the user's draft proposes splitmix64→xorshift64*. The algorithm name is not enough to produce reproducible bytes: seed→state, recurrence/constants, width/wrap, output byte extraction, the tensor seed table and the fill order must be finalized. An alternative is to reuse the LCG32 pinned in P3-01; this alternative has not been adopted unilaterally.

The finalized artifact is expected to include:

- Graph/version and synthetic/trained provenance; INT8 input, weights, bias, the M0/S pair of each requant layer; rational scales if used for diagnostics.
- Binary/JSON plus C arrays with explicit types/sizes, little-endian in binary files; seed/PRNG spec and hashes.
- All intermediate tensors and expected logits/argmax from the golden; live inputs kept separate from expected outputs.
- `--check` checks source/spec/artifact freshness, byte reproduction and the manifest; no PASS is assigned to stale data.

## 6. Mandatory verification cases after finalization

- Half-away rounding: 0, ±1; ties `p=±(2k+1)*2^(S-1)` and near-ties within the **valid p range**. With S=62, a tie with k≥1 must not be produced and treated as valid input because it exceeds the bound `abs(p)<2^62`.
- Asymmetric INT8 saturation: output bounds +127/-128, before/at/after the rounding threshold to +128 or -129. Do not treat the two bounds as symmetric ±127 or ±128.
- ReLU at and around 0. Equal-value and all-negative pooling are operator unit cases; the graph has ReLU before pooling, so an all-negative case in the graph becomes zero before pooling.
- Bias 0 and ±2^30; wrong types/out-of-range values are rejected. Extreme raw GEMM reaches ±66,584,576 under the weight profile, together with the pre-bias/bias-sum bounds.
- Input all 0, 127, -128 in the INT8 API; the pixel adapter only accepts 0..255. A separate test checks that the INT8 artifact is not double-quantized.
- im2col and weight reshape use coordinate-numbered tensors to catch K permutations; NHWC flatten after pooling uses patterns that distinguish channel/row/column.
- Argmax ties choose the smallest index; batch M=13 compares each row/sample.
- Compare all intermediate tensors in the golden and the actual live + CPU path, not just logits/argmax.

The valid input path must not implicitly wrap INT32/INT64. Invalid input/parameter cases need explicit error criteria and must not produce output marked as valid.

## 7. Implementation independence and float diagnostics

The golden layers do not import P0/P1/P2 and do not call the CPU path; GEMM reuses the independent P3-01 golden. The integer CPU path is a separate implementation of im2col, bias, requant, ReLU, pool, flatten and argmax; it does not import the golden operators. The artifact schema/constants and the input data may be shared, but not the logic that computes expected values.

Live GEMM uses the implemented P2 models unchanged. The **actual** CPU output of the previous layer is the input of the next layer. C-like/host C11 verification may be added to check INT64 semantics and avoid signed-shift errors; no CVA6 firmware has been built or verified.

A float reference, if chosen, is an **optional diagnostic**, outside the integer inference path and outside the PASS criteria. Errors are only reported when the scales, the source of float weights/input/bias and consistent logit units are defined. If only synthetic integer artifacts are dequantized, state accurately that this is a comparison with the dequantized synthetic network, not accuracy/error against an original trained model. The scope “no float dequantization in core/CPU inference” does not prohibit this diagnostic.

## 8. Conditions for further implementation

The spec owner must finalize at least Q-02/Q-10/Q-14/Q-15, Q-06 as corrected to the absolute value, the Q-07 range and the hidden=100 graph. The synthetic/trained provenance and the PRNG/tensor seed policy must also be finalized before generating artifacts. All Q boxes are still empty.

Only then will the golden/CPU path/artifact/live regression be implemented. The PASS gate will require bit-exact results per tensor, normal/-O, no skips and byte/hash freshness. The SystemC/TLM VP, RTL, FPGA, cache/IRQ and physical isolation remain outside the scope of this P3-02.
