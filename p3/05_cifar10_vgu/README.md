# P3-05 — VGU v1 CIFAR-10 checkpoint and layer goldens

Specification package for the sequential INT8 CIFAR-10 CNN with an inline VGU
(bias, requantization, clamp/ReLU, INT8 packing after the final K chunk).

| Gate 1 host criterion | Required | Result on all 10,000 test images |
|---|---:|---:|
| Float top-1 (VGU-A-01) | ≥70.00% | 7,707 correct (77.07%) |
| INT8 top-1 (VGU-A-02) | ≥69.00% | 7,714 correct (77.14%) |
| INT8 minus float (VGU-A-02) | ≥−1.00 percentage point | +0.07 percentage point |

Epoch 29 of 30 won checkpoint selection with 3,887/5,000 validation images
correct (77.74%). Calibration and both test scores use those same weights.
The INT8 checkpoint SHA-256 is
`ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2`.
The full-test verification record is [reports/goldens.json](reports/goldens.json).

| File | Content |
|---|---|
| [SPEC.md](SPEC.md) | Graph, input representation, tensor layouts, numerical contract, tails, parity, accuracy, evaluation inputs and timing boundaries with requirement IDs (VGU-W/I/L/Q/T/P/A/E/M). |
| [GATE1_DECISIONS.md](GATE1_DECISIONS.md) | Open decisions D-01..D-10, Gate 1 request and decision log. |
| [graph.json](graph.json) | Machine-readable graph and hardware limits used by the frozen specification. |
| [derive_contract.py](derive_contract.py) | Derives GEMM shapes, schedule, buffer sizes, traffic and numeric bounds. |
| [reports/derived.json](reports/derived.json) | Output of the derivation, checked against graph.json. |

```bash
python p3/05_cifar10_vgu/derive_contract.py --check
```

## Reproduce the host evidence

Set `BUILD` to a scratch directory. Run these commands in this directory with Python 3.11+ and NumPy. Supply the
official Python archive and a fresh output directory on each run. No training
is required to reproduce the goldens.

```sh
curl -fL https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz -o $BUILD/cifar-10-python.tar.gz
python -B test_reference.py -v
python -B directed.py --check
python -B verify.py $BUILD/cifar-10-python.tar.gz --out $BUILD/cifar10-evaluation
```

`verify.py` checks the archive and checkpoint digests, writes NHWC INT8 input
bytes and unsigned labels, reopens the serialized test inputs, executes both
frozen networks on all 10,000 images and compares the resulting manifest to
[reports/goldens.json](reports/goldens.json). A difference in any tensor byte,
selected test index, shape, dtype, correct count or accuracy decision fails
the command. The manifest records SHA-256 for the archive, each source batch
and each exported binary. CIFAR-10 images stay in the local output directory
as required by D-08. Dataset source: [CIFAR-10, Alex Krizhevsky](https://www.cs.toronto.edu/~kriz/cifar.html).

| Local binary prefix | Image order | Payload |
|---|---|---|
| `host.` | Entire test batch in file order | Input, label, ten biased INT32 logits and predicted class per image |
| `board.` | First 100 images per class, in test order | Input, label, ten logits and predicted class per image |
| `diagnostic.` | First ten images per class, in test order | Input, label and every boundary in VGU-L-08, including all four raw INT32 convolutions |

Each binary contains one contiguous array in C order with the image index
first. Look up its dimensions, layout, NumPy dtype string and digest under
`files` in the manifest. Multi-byte values are little-endian. To recover a
single tensor, index the first dimension using its position in the set.
For example, `diagnostic.conv3.out.bin` has shape `[100,16,16,32]`, with
four eight-channel tiles per pixel. The matching source test record is
`test_indices.diagnostic[position]`.

[artifacts/directed.json](artifacts/directed.json) supplies 17 small arithmetic
cases with literal expected NONE and RELU results and a RAW → VGU → RAW job
sequence. Its 10×17 accumulator matrix spans two row tiles and three column
tiles. `packed_hex` covers every byte written by the job, including padded
lanes. [reference.py](reference.py) uses integer channel dot products, separate
pooling, and quotient/remainder rounding. It consumes only the graph, input
bytes and integer parameters. [test_reference.py](test_reference.py) checks
spatial/weight order, pooling, flatten, argmax ties, coefficient limits and
tile bytes against independent small oracles.

## Checkpoint and calibration

[checkpoint/training.json](checkpoint/training.json) pins the training source,
seed, environment, minibatch size, optimizer, per-epoch validation counts and
selected epoch. Training uses the first 45,000 training records and selects the
earliest highest-scoring epoch on the last 5,000. Input values are
`(pixel - 128)/128` in RGB order. The only training augmentation is a random
crop with four pixels of zero padding and a horizontal flip.

[artifacts/model.json](artifacts/model.json) describes the arrays in
[int8.npz](artifacts/int8.npz) and records calibration maxima, activation,
bias and weight scales, zero point, and both checkpoint hashes. Calibration
uses the first 1,000 records of training batch 1. Convolution weights are OHWI,
FC weights are KN in NHWC flatten order, and bias, M0 and shift vectors are
indexed by output channel. Inference uses the frozen integer M0 and shift.

To reproduce the INT8 export directly from the selected float checkpoint, or
to retrain in separate directories using the recorded environment, run

```sh
python -B export_model.py $BUILD/cifar-10-python.tar.gz checkpoint/float.npz $BUILD/cifar10-export
python -B train.py $BUILD/cifar-10-python.tar.gz $BUILD/cifar10-training
```

Compare `$BUILD/cifar10-export/int8.npz` with the SHA-256 in
`artifacts/model.json`. Floating-point training and calibration can depend on
the NumPy/BLAS build and CPU. The integer verification uses the frozen export.
