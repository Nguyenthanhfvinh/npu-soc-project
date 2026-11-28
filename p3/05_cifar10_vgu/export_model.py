"""Quantize the selected float checkpoint and calibrate per VGU-Q-01..07."""

import argparse
import math
from pathlib import Path

from train import forward  # Float activations only, including calibration maxima.
import numpy as np

from dataset import LAYERS, ROOT, file_hash, read_batches, write_json


def nearest(value):
    return np.copysign(np.floor(np.abs(value) + 0.5), value)


def multiplier(value):
    if not 2**-32 <= value < 1:
        raise ValueError(f"unsupported requant multiplier {value}")
    fraction, exponent = math.frexp(value)
    m0 = math.floor(fraction * 2**31 + 0.5)
    shift = 31 - exponent
    if m0 == 2**31 and shift > 31:
        m0 //= 2
        shift -= 1
    return min(m0, 2**31-1), shift


def quantize(params, maxima):
    model, scales = {}, {}
    sx = 1/128
    for layer in LAYERS:
        name = layer["id"]
        if layer["op"] == "maxpool2d":
            continue
        conv = layer["op"] == "conv2d"
        w = params[name + ".w"].astype(np.float64)
        b = params[name + ".b"].astype(np.float64)
        sw = np.max(np.abs(w), axis=(0, 1, 2) if conv else None) / 127
        if np.any(sw <= 0) or not np.isfinite(sw).all():
            raise ValueError(f"{name}: unsupported zero or nonfinite weight scale")
        qw = nearest(w / sw).clip(-127, 127).astype(np.int8)
        model[name + ".w"] = np.ascontiguousarray(qw.transpose(3, 0, 1, 2) if conv else qw)
        bias = nearest(b / (sx*sw))
        k = math.prod(w.shape[:-1])
        if not np.isfinite(bias).all() or np.any(np.abs(bias) > 2**30):
            raise ValueError(f"{name}: INT32 bias outside VGU-Q-06")
        if np.any(128 * 127 * k + np.abs(bias) >= 2**31):
            raise ValueError(f"{name}: possible INT32 sum overflow")
        model[name + ".bias"] = bias.astype("<i4")
        scales[name] = dict(input=sx, weight=sw.tolist(), bias=(sx*sw).tolist())
        if conv:
            sy = maxima[name] / 127
            if not sy > 0:
                raise ValueError(f"{name}: invalid activation scale")
            pairs = [multiplier(ratio) for ratio in sx*sw/sy]
            model[name + ".m0"] = np.array([m for m, _ in pairs], dtype="<u4")
            model[name + ".shift"] = np.array([s for _, s in pairs], dtype=np.uint8)
            scales[name].update(output=sy, calibration_max=maxima[name], activation="RELU")
            sx = sy
        else:
            scales[name]["logits"] = float(sx*sw)
    return model, scales


def export(archive, checkpoint, out):
    x, _, _ = read_batches(archive, ["data_batch_1"])
    maxima = {}
    with np.load(checkpoint, allow_pickle=False) as params:
        for start in range(0, 1000, 20):
            forward(x[start:start+20].astype(np.float32)/128, params, maxima=maxima)
        model, scales = quantize(params, maxima)
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in ("int8.npz", "model.json")):
        raise FileExistsError("model output already exists")
    np.savez(out / "int8.npz", **model)
    write_json(out / "model.json", dict(
        float_sha256=file_hash(checkpoint), int8_sha256=file_hash(out / "int8.npz"),
        source_sha256={name: file_hash(ROOT / name)
                       for name in ("export_model.py", "dataset.py", "train.py", "graph.json")},
        calibration=dict(batch="data_batch_1", start=0, stop=1000),
        zero_point=0, scales=scales,
        arrays={k: dict(shape=list(a.shape), dtype=a.dtype.str,
                        layout=("OHWI" if k.endswith(".w") and a.ndim == 4 else
                                "KN" if k.endswith(".w") else "output_channel"))
                for k, a in model.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    export(args.archive, args.checkpoint, args.out)
