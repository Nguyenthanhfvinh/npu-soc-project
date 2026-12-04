"""Integer reference for VGU-L/Q/P. Inputs are serialized tensors and graph only."""

import numpy as np


def requant(acc, bias, m0, shift, relu):
    """VGU-Q-05..10. Divide magnitudes and compare remainders at half an ulp."""
    m = np.asarray(m0, dtype=np.int64)
    s = np.asarray(shift, dtype=np.int64)
    if np.any((m < 2**30) | (m >= 2**31)) or np.any((s < 31) | (s > 62)):
        raise ValueError("invalid M0 or S")
    wide = np.asarray(acc, dtype=np.int64) + np.asarray(bias, dtype=np.int64)
    # Directed tests include the signed INT32 endpoints.
    if np.any(wide < -2**31) or np.any(wide >= 2**31):
        raise ValueError("biased accumulator outside int32")
    product = wide * m
    divisor = np.left_shift(np.int64(1), s)
    q, rem = np.divmod(np.abs(product), divisor)
    magnitude = q + (rem >= divisor // 2)
    signed = np.where(product < 0, -magnitude, magnitude)
    return signed.clip(0 if relu else -128, 127).astype(np.int8)


def convolution(x, weights):
    """Sum nine integer channel dot products directly on padded NHWC slices."""
    _, h, w, _ = x.shape
    out_channels, kh, kw, _ = weights.shape
    pad = np.pad(x.astype(np.int32), ((0, 0), (kh//2, kh//2), (kw//2, kw//2), (0, 0)))
    acc = np.zeros((*x.shape[:3], out_channels), dtype="<i4")
    for i in range(kh):
        for j in range(kw):
            kernel = np.ascontiguousarray(weights[:, i, j, :].T, dtype=np.int32)
            acc += pad[:, i:i+h, j:j+w] @ kernel
    return acc


def infer(images, model, layers):
    if images.dtype != np.int8 or images.ndim != 4:
        raise ValueError("reference input must be NHWC int8")
    x = images
    tensors = {"input": x}
    for layer in layers:
        name = layer["id"]
        if layer["op"] == "conv2d":
            acc = convolution(x, model[name + ".w"])
            tensors[name + ".acc"] = acc
            x = requant(acc, model[name + ".bias"], model[name + ".m0"],
                        model[name + ".shift"], relu=True)
            tensors[name + ".out"] = x
        elif layer["op"] == "maxpool2d":
            b, h, w, c = x.shape
            k = layer["kernel"]
            x = x.reshape(b, h//k, k, w//k, k, c).max(axis=(2, 4))
            tensors[name + ".out"] = x
        elif layer["op"] == "fc":
            flat = x.reshape(len(x), -1)
            tensors["flatten"] = flat
            acc = flat.astype(np.int32) @ model[name + ".w"].astype(np.int32)
            tensors[name + ".acc"] = acc.astype("<i4")
            logits = acc.astype(np.int64) + model[name + ".bias"]
            if np.any(np.abs(logits) >= 2**31):
                raise ValueError("VGU-Q-12 logit overflow")
            tensors["logits"] = logits.astype("<i4")
            tensors["argmax"] = np.argmax(logits, axis=1).astype(np.uint8).reshape(-1, 1)
        else:
            raise ValueError(f"unknown layer {layer}")
    return tensors
