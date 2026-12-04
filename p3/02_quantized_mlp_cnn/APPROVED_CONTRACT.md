# P3-02 — Approved software quantization/network contract V0 R0

Date: 18 October 2026. The user selected **“Finalize the reviewed profile”** and **“Synthetic + LCG32 pinned in P3-01”**. This approval applies to the software/functional-data profile; it is not an RTL/SoC/FPGA sign-off or a trained-model accuracy sign-off. The [draft](P3_02_QUANTIZATION_NETWORKS_DRAFT.md) and [review](REVIEW_NOTES.md) are kept as history.

## Finalized decisions

| ID | Contract |
|---|---|
| Q-01 | Zero-point = 0 for INT8 input/weights/activations |
| Q-02 | Per-tensor scales; one M0/S per requant layer |
| Q-03 | Network weights in [-127,127], no -128; the core/P3-01 still support full signed INT8 |
| Q-04 | Activations signed INT8 [-128,127] |
| Q-05 | INT32 bias vector per output channel, scale sx*sw, broadcast over M, before requant |
| Q-06 | abs(bias)≤2^30; raw profile abs≤66,584,576; added in INT64, then abs(sum)<2^31, no wrap |
| Q-07 | Integer M0 in [2^30,2^31-1], integer S in [31,62], M=M0/2^S; no multiplier of 0, 1 or >1 |
| Q-08 | M0/S in the artifact are authoritative; rational scale metadata is checked with integers, not re-derived from float |
| Q-09 | INT64 product; abs(product)<2^62; round, then sat8 |
| Q-10 | Half away from zero: with half=2^(S-1), p≥0: (p+half)>>S, p<0: -((-p+half)>>S) |
| Q-11 | Saturate once after rounding to [-128,127] |
| Q-12 | Separate ReLU after requant, max(0,y), still INT8 |
| Q-13 | Hidden layer: GEMM → bias → requant → ReLU; CNN continues with maxpool |
| Q-14 | Final layer: GEMM → bias → INT32 logits; no requant/ReLU. Argmax per row, ties take the smallest index |
| Q-15 | INT8 artifact goes in directly. A separate pixel adapter accepts built-in int 0..255 and returns pixel>>1; no double quantization |

Bounds: abs(raw+bias)≤1,140,326,400 <2^31; product≤2,448,832,296,242,380,800 <2^62. Half≤2^61, so add-half and -p are safe in INT64. The strict symmetric range of Q-06 excludes -2^31; this value cannot be produced from valid input/weights/bias. bool/float/invalid ranges are rejected; the checks do not rely on Python assert and therefore are not lost with `-O`.

## Networks and layout

- MLP: [batch,784] → FC100+bias+requant+ReLU → FC10+bias INT32 → argmax. Two fixtures, batch 1 and 13, with different rows; batch 1 is the first row of batch 13. The GEMMs are 1x100x784/1x10x100 or 13x100x784/13x10x100. This is a new hidden-100 graph; the P1-05 hidden-128 graph is not modified.
- CNN: input NHWC 1x28x28x1 → Conv3x3 valid/stride 1, 8 channels → bias/requant/ReLU NHWC 1x26x26x8 → maxpool 2x2 stride 2 valid → 1x13x13x8 → flatten NHWC 1x1352 → FC10+bias INT32 → argmax. GEMM 676x8x9 and 1x10x1352.
- im2col rows (oh,ow), K (kh,kw,cin) with cin fastest. Conv weights [cout,kh,kw,cin] are transposed into B[K,cout], not simply reshaped. Pooling is per channel. The CPU only postprocesses the logical C after unpack; packed C padding must be zero.
- The actual intermediate of the previous layer is the input of the next layer. Expected tensors are only used for comparison and are never fed into the live path.

## Pinned synthetic fixture

LCG32 identical to P3-01: each tensor resets from its seed; state=(1664525*state+1013904223) mod 2^32; byte=updated_state>>24; filled row-major. Weights take byte%41-20; bias takes byte-128; input pixel byte>>1 **once at export**, after which the input artifact is INT8. The explicit seeds/values are in the models JSON; the generator does not use random/NumPy or search for scales again at run time.

| Tensor | Seed hex |
|---|---|
| MLP W1 / bias1 / W2 / bias2 | 0x30200001 / 0x30200002 / 0x30200003 / 0x30200004 |
| CNN conv W / conv bias / FC W / FC bias | 0x30210001 / 0x30210002 / 0x30210003 / 0x30210004 |
| MLP input, batch 1/13 share the stream | 0x30220001 |
| CNN input | 0x30220002 |

| Hidden layer | M0 | S | Exact multiplier | sx / sw / sy |
|---|---:|---:|---|---|
| MLP FC1 | 1,073,741,824 | 39 | 1/512 | 1 / 1 / 512 |
| CNN Conv1 | 1,073,741,824 | 37 | 1/128 | 1 / 1 / 128 |

Final weight scale=1; logits scale 512 for the MLP and 128 for the CNN. These are fixture parameters pinned within the finalized synthetic scope, not a learned calibration. They satisfy the ratio sx*sw/sy equal to M0/2^S exactly. The generator checks fixed criteria beforehand: ReLU has both zero/nonzero values and ≥4 distinct values; the number of quant values at -128/127 is <1/4 of the total. Coefficients are not auto-tuned to make the regression pass.

## Implementation and scope

The independent Python golden operators use division/remainder for rounding; only the independent P3-01 GEMM is reused. The CPU path is real scalar C11, built with host GCC and called through ctypes; it does not call the golden operators. Only the schema/serialization/profile constants and the input data are shared. Every raw/biased/rounded/INT8/ReLU/pool/flatten/logit/argmax has an expected shape/dtype and expected bytes.

Live uses the existing Controller/CSRController/TileWave/DMASession/ImageMemory directly. No fake FSM/DMA is added, golden C is not loaded into DDR and no successful completion is injected. Actual NPU raw C → separate unpack → C11 CPU ops → pack the input of the next job. The opcodes/errors of the local CPU API are not new CSR ABI error codes.

Host C11 does not prove CVA6 firmware, fences/cache/IRQ or performance. Float diagnostics only compare against the dequantized synthetic network and do not decide integer PASS or classification accuracy. VP/RTL/SoC/FPGA remain OPEN.
