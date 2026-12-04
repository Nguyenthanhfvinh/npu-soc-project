"""Train the Gate 1 float network with minibatch Adam and validation selection."""

import argparse
import math
import os
import platform
from pathlib import Path

# Pin BLAS parallelism before importing NumPy.
os.environ["OPENBLAS_NUM_THREADS"] = "4"
import numpy as np

from dataset import BATCHES, LAYERS, ROOT, file_hash, read_batches, write_json

SEED = 1731
EPOCHS = 30
BATCH_SIZE = 96
WEIGHT_DECAY = 0.0001


def initialize(rng):
    params = {}
    for layer in LAYERS:
        name = layer["id"]
        if layer["op"] == "conv2d":
            shape = (3, 3, layer["cin"], layer["cout"])
        elif layer["op"] == "fc":
            shape = (layer["in_features"], layer["out_features"])
        else:
            continue
        scale = np.float32(math.sqrt(2 / math.prod(shape[:-1])))
        params[name + ".w"] = rng.standard_normal(shape, dtype=np.float32) * scale
        params[name + ".b"] = np.zeros(shape[-1], dtype=np.float32)
    return params


def patches(x):
    n, h, w, c = x.shape
    pad = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)))
    windows = np.lib.stride_tricks.sliding_window_view(pad, (3, 3), axis=(1, 2))
    return np.ascontiguousarray(windows.transpose(0, 1, 2, 4, 5, 3)).reshape(-1, 9*c)


def forward(x, params, training=False, maxima=None):
    tape = []
    for layer in LAYERS:
        name = layer["id"]
        shape = x.shape
        n, h, w, c = shape
        if layer["op"] == "maxpool2d":
            blocks = x.reshape(n, h//2, 2, w//2, 2, c)
            x = blocks.max(axis=(2, 4))
            if training:
                # First maximum in row-major window order receives the gradient.
                offsets = np.zeros(x.shape, dtype=np.uint8)
                for k in (3, 2, 1):
                    offsets[blocks[:, :, k//2, :, k%2] == x] = k
                offsets[blocks[:, :, 0, :, 0] == x] = 0
                tape.append((layer, shape, offsets))
        elif layer["op"] == "conv2d":
            cols = patches(x)
            weight = params[name + ".w"].reshape(9*c, -1)
            y = cols @ weight
            y += params[name + ".b"]
            np.maximum(y, 0, out=y)
            if training:
                tape.append((layer, shape, cols, y > 0))
            x = y.reshape(n, h, w, -1)
            if maxima is not None:
                maxima[name] = max(maxima.get(name, 0), float(x.max()))
        else:
            flat = x.reshape(n, -1)
            x = flat @ params[name + ".w"] + params[name + ".b"]
            if training:
                tape.append((layer, shape, flat))
    return x, tape


def gradients(logits, labels, params, tape):
    g = np.exp(logits - logits.max(axis=1, keepdims=True))
    g /= g.sum(axis=1, keepdims=True)
    g[np.arange(len(labels)), labels] -= 1
    g /= len(labels)
    grads = {}
    for layer, shape, *cache in reversed(tape):
        name = layer["id"]
        n, h, w, c = shape
        if layer["op"] == "maxpool2d":
            offsets, = cache
            dx = np.empty(shape, dtype=np.float32)
            for k in range(4):
                dx[:, k//2::2, k%2::2] = g * (offsets == k)
            g = dx
            continue
        weights = params[name + ".w"]
        if layer["op"] == "fc":
            flat, = cache
            grads[name + ".w"] = flat.T @ g
            grads[name + ".b"] = g.sum(axis=0)
            g = (g @ weights.T).reshape(shape)
        else:
            cols, active = cache
            g = g.reshape(active.shape) * active
            grads[name + ".w"] = (cols.T @ g).reshape(weights.shape)
            grads[name + ".b"] = g.sum(axis=0)
            if name != LAYERS[0]["id"]:
                dcols = (g @ weights.reshape(-1, weights.shape[-1]).T)
                dcols = dcols.reshape(n, h, w, 3, 3, c)
                dx = np.zeros((n, h+2, w+2, c), dtype=np.float32)
                for i in range(3):
                    for j in range(3):
                        dx[:, i:i+h, j:j+w] += dcols[:, :, :, i, j]
                g = dx[:, 1:-1, 1:-1]
    return grads


def augment(x, rng):
    n, h, w, _ = x.shape
    pad = np.pad(x, ((0, 0), (4, 4), (4, 4), (0, 0)))
    starts = rng.integers(0, 9, size=(2, n, 1, 1))
    flip = rng.integers(0, 2, size=(n, 1, 1))
    rows = starts[0] + np.arange(h)[None, :, None]
    cols = starts[1] + np.where(flip, np.arange(w)[::-1], np.arange(w))
    crop = pad[np.arange(n)[:, None, None], rows, cols]
    return crop.astype(np.float32) / 128


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path, help="new checkpoint directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    x, labels, hashes = read_batches(args.archive, BATCHES)
    archive_sha256 = file_hash(args.archive)
    source_sha256 = {name: file_hash(ROOT / name)
                     for name in ("train.py", "dataset.py", "graph.json")}
    rng = np.random.default_rng(SEED)
    params = initialize(rng)
    first = {k: np.zeros_like(v) for k, v in params.items()}
    second = {k: np.zeros_like(v) for k, v in params.items()}
    step = 0
    best = -1
    history = []
    for epoch in range(1, EPOCHS + 1):
        lr = 0.0001 + 0.0009 * (1 + math.cos(math.pi*(epoch-1)/(EPOCHS-1))) / 2
        order = rng.permutation(45000)
        for start in range(0, len(order), BATCH_SIZE):
            ids = order[start:start+BATCH_SIZE]
            logits, tape = forward(augment(x[ids], rng), params, training=True)
            grads = gradients(logits, labels[ids], params, tape)
            del tape
            step += 1
            alpha = lr * math.sqrt(1-0.999**step) / (1-0.9**step)
            for k, value in params.items():
                grad = grads[k]
                if k.endswith(".w"):
                    grad += WEIGHT_DECAY * value
                first[k] *= 0.9
                first[k] += 0.1 * grad
                second[k] *= 0.999
                second[k] += 0.001 * grad * grad
                value -= alpha * first[k] / (np.sqrt(second[k]) + 1e-8)
        correct = 0
        for start in range(45000, 50000, BATCH_SIZE):
            batch = x[start:start+BATCH_SIZE].astype(np.float32) / 128
            logits, _ = forward(batch, params)
            correct += int(np.sum(logits.argmax(1) == labels[start:start+BATCH_SIZE]))
        history.append(dict(epoch=epoch, lr=lr, validation_correct=correct))
        if correct > best:
            best, selected = correct, epoch
            np.savez(args.out / "float.npz", **params)
        write_json(args.out / "training.json", dict(
            seed=SEED, rng="PCG64", epochs=EPOCHS, batch_size=BATCH_SIZE, weight_decay=WEIGHT_DECAY,
            optimizer="Adam, beta=(0.9,0.999), cosine learning rate", dtype="float32",
            python=platform.python_version(), numpy=np.__version__, platform=platform.platform(),
            blas_threads=os.environ["OPENBLAS_NUM_THREADS"], archive_sha256=archive_sha256,
            source_sha256=source_sha256, training_batch_sha256=hashes, training_records=[0, 45000],
            validation_records=[45000, 50000], selected_epoch=selected, history=history,
            checkpoint_sha256=file_hash(args.out / "float.npz")))
        print(f"epoch {epoch}/{EPOCHS} validation {correct}/5000, best {best}", flush=True)


if __name__ == "__main__":
    main()
