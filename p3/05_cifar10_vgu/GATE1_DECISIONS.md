# VGU v1 Gate 1 — Workload and numerical contract decision record

Gate 1 freezes the workload defined in [SPEC.md](SPEC.md): graph, input
representation, tensor boundaries, numerical profile, parity rules, accuracy
thresholds, evaluation inputs and timing boundaries. Implementation, training,
artifact-producing checks and board runs need their own approvals afterwards.

## Status

| Item | Value |
|---|---|
| Gate | 1 — specification |
| Requested | 2026-11-28 |
| Decision | **APPROVED as written (option 1)** |
| Approved by / date | Vinh Thanh Nguyen (project lead), 2026-11-28 |
| Scope of approval | SPEC.md v0.1 as written; every *Proposed* entry D-01..D-10 accepted. Frozen as v1.0. |

SPEC.md is frozen as v1.0; its requirement IDs may be cited as frozen.

## Open decisions

Each row lists the proposal in SPEC.md and the alternative. Gate 1 approval of
SPEC.md as written accepts every *Proposed* entry unless the decision says otherwise.

| ID | Topic | Proposed | Alternative(s) | Impact |
|---|---|---|---|---|
| D-01 | Checkpoint provenance | Train in repository with a pinned script, seed and dataset hash (SPEC section 10), float32, no external weights. | PyTorch training script (faster, adds a dependency); external pretrained weights (none known for this exact topology). | Determines the artifact manifest and reproducibility evidence. |
| D-02 | Quantization axis of conv weights | Per-output-channel symmetric scales, per-channel M0/S (VGU-Q-02). fc10 per-tensor in all options. | Per-tensor conv weights, one M0/S per layer as in the MNIST profile Q-02. | Per-channel usually costs less accuracy; per-tensor reduces VGU parameter storage to one M0/S per layer. |
| D-03 | Input representation | x_q = p − 128, s_x = 1/128 (VGU-I-03). | x_q = p >> 1 as the MNIST adapter Q-15 (drops one bit, inputs non-negative). | Changes training transform and conv1 bounds. |
| D-04 | Accuracy thresholds | Float ≥ 70.0 %, INT8 ≥ 69.0 % and ≥ float − 1.0 pp on 10,000 test images (VGU-A-01/02). | Other values after a first training run, set before the test set is evaluated. | Pass/fail of the trained model, not of the implementation. |
| D-05 | Board evaluation size | 1,000 images (100 per class), plus a 100-image diagnostic pass (VGU-E-05/06). | Full 10,000 images on board. | Board run time and transfer volume (3,072 B per image). |
| D-06 | Physical VGU output layout | Tile-packed 64 B per tile, extending PP-03 (VGU-L-07). | Row-major NHWC strided writes so ARM pools without unpacking. | Decided at the architecture gate; numerical contract and parity unaffected. |
| D-07 | Shift granularity | Per-channel S[c] in [31,62]. | One shared S per layer with per-channel M0 (simpler VGU shifter; M0 may then fall below 2^30, requiring a widened M0 range). | VGU datapath width and exporter rules. |
| D-08 | Dataset redistribution | Do not commit CIFAR-10 images; commit index lists and hashes, regenerate artifacts from the pinned archive. | Commit the 1,000-image INT8 board subset with attribution. | Repository size and dataset terms. |
| D-09 | Batch normalization | None in v1 training. | Train with batch normalization and fold it into weights/bias before quantization. | Accuracy versus training complexity; inference graph unchanged. |
| D-10 | Model-load work in timing | B packing and parameter tables prepared once at model load, excluded from T_e2e, reported separately (VGU-M-03). | Include per-image weight packing in T_e2e. | Absolute latency; the G/V comparison is affected equally. |

## Request

The decision requested is one of:

1. Approve SPEC.md v0.1 as written, accepting every *Proposed* entry above.
2. Approve with listed changes (name the decision IDs and the chosen alternatives).
3. Reject; specification goes back for revision.

## Decision log

| Date | Decision | By | Notes |
|---|---|---|---|
| 2026-11-28 | Approve SPEC.md v0.1 as written (D-01..D-10 as proposed) | Vinh Thanh Nguyen, project lead | Frozen as v1.0. D-06 physical layout remains for the architecture gate (#5). |
