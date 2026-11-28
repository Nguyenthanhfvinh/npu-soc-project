"""Export fixed evaluation bytes and verify full-test accuracy and layer goldens."""

import argparse
import json
from pathlib import Path

from train import forward
import numpy as np

from dataset import BATCHES, LAYERS, ROOT, file_hash, first_per_class, read_batches, write_json
from directed import vectors
from reference import infer


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_array(out, name, value, layout, files):
    value = np.ascontiguousarray(value, dtype=value.dtype.newbyteorder("<"))
    path = out / name
    value.tofile(path)
    files[name] = dict(shape=list(value.shape), layout=layout, dtype=value.dtype.str,
                       bytes=path.stat().st_size, sha256=file_hash(path))


def evaluate(archive, out):
    out.mkdir(parents=True, exist_ok=False)
    checkpoint = ROOT / "checkpoint" / "float.npz"
    artifact = ROOT / "artifacts"
    metadata = read_json(artifact / "model.json")
    training = read_json(ROOT / "checkpoint" / "training.json")
    history = training["history"]
    if [row["epoch"] for row in history] != list(range(1, training["epochs"]+1)):
        raise ValueError("training history is incomplete")
    selected = max(history, key=lambda row: row["validation_correct"])
    if selected["epoch"] != training["selected_epoch"]:
        raise ValueError("checkpoint selection differs from validation history")
    source_hash = file_hash(archive)
    if source_hash != training["archive_sha256"]:
        raise ValueError("archive differs from training source")
    if file_hash(checkpoint) != training["checkpoint_sha256"] or (
        metadata["float_sha256"] != training["checkpoint_sha256"]
        or metadata["int8_sha256"] != file_hash(artifact / "int8.npz")
    ):
        raise ValueError("checkpoint or model provenance mismatch")
    if vectors() != read_json(artifact / "directed.json"):
        raise ValueError("directed vectors differ")
    expected = {t["boundary"]: t for t in read_json(ROOT / "reports" / "derived.json")["tensors"]}
    x, y, test_hash = read_batches(archive, ["test_batch"])
    if x.shape != (10000, 32, 32, 3) or y.shape != (10000,):
        raise ValueError("unexpected full-test shapes")
    sets = dict(board=first_per_class(y, 100), diagnostic=first_per_class(y, 10))
    files = {}
    for name, ids in [("host", slice(None)), *sets.items()]:
        save_array(out, name + ".input.bin", x[ids], "NHWC", files)
        save_array(out, name + ".labels.bin", y[ids], "N", files)
    # Both models consume the serialized test bytes (VGU-I-05).
    x = np.memmap(out / "host.input.bin", dtype=np.int8, mode="r", shape=x.shape)
    y = np.fromfile(out / "host.labels.bin", dtype=np.uint8)
    with np.load(artifact / "int8.npz", allow_pickle=False) as frozen:
        model = dict(frozen)
    with np.load(checkpoint, allow_pickle=False) as frozen:
        params = dict(frozen)
    diagnostic = {k: [] for k in expected if k != "input"}
    all_logits, all_float = [], []
    for start in range(0, len(y), 25):
        batch = x[start:start+25]
        tensors = infer(batch, model, LAYERS)
        if tensors.keys() != expected.keys():
            raise ValueError("reference boundary set differs from VGU-L-08")
        ids = sets["diagnostic"]
        local = ids[(ids >= start) & (ids < start+len(batch))] - start
        for name, spec in expected.items():
            data = tensors[name]
            dtype = {"i8": "|i1", "i32": "<i4", "u8": "|u1"}[spec["dtype"]]
            if data.dtype.str != dtype or list(data.shape[1:]) != spec["shape"]:
                raise ValueError(f"{name}: boundary shape or dtype mismatch")
            if name in diagnostic and len(local):
                diagnostic[name].append(data[local])
        all_logits.append(tensors["logits"])
        float_out, _ = forward(batch.astype(np.float32)/128, params)
        all_float.append(float_out.argmax(1).astype(np.uint8))
    logits = np.concatenate(all_logits)
    predicted = logits.argmax(1).astype(np.uint8)
    float_pred = np.concatenate(all_float)
    for name, chunks in diagnostic.items():
        tensor = np.concatenate(chunks)
        layout = "NHWC" if tensor.ndim == 4 else "N,component"
        save_array(out, "diagnostic." + name + ".bin", tensor, layout, files)
    for name, ids in [("host", slice(None)), ("board", sets["board"])]:
        save_array(out, name + ".logits.bin", logits[ids], "N,class", files)
        save_array(out, name + ".argmax.bin", predicted[ids], "N", files)
    correct = int(np.sum(predicted == y))
    float_correct = int(np.sum(float_pred == y))
    # Integer counts make the percentage-point criterion exact on 10,000 images.
    accuracy = dict(images=len(y), float_correct=float_correct, int8_correct=correct,
                    float_min_correct=7000, int8_min_correct=6900, max_drop_correct=100,
                    float_pass=float_correct >= 7000,
                    int8_pass=correct >= 6900 and correct >= float_correct-100)
    manifest = dict(graph=read_json(ROOT / "graph.json")["name"],
                    source_sha256={name: file_hash(ROOT / name) for name in (
                        "dataset.py", "directed.py", "reference.py", "verify.py", "graph.json")},
                    archive_sha256=source_hash,
                    batch_sha256={**training["training_batch_sha256"], **test_hash},
                    seed=training["seed"], float_sha256=metadata["float_sha256"],
                    int8_sha256=metadata["int8_sha256"],
                    preprocessing="planar RGB uint8 to NHWC int8 pixel minus 128; scale 1/128",
                    splits=dict(training="data_batch_1..5 concatenated [0,45000)",
                                validation="same concatenation [45000,50000)",
                                calibration="data_batch_1 [0,1000)",
                                host="test_batch [0,10000), unshuffled",
                                board="first 100 per class in test order",
                                diagnostic="first 10 per class in test order"),
                    test_indices={k: v.tolist() for k, v in sets.items()},
                    files=files, accuracy=accuracy)
    if set(manifest["batch_sha256"]) != set(BATCHES + ["test_batch"]):
        raise ValueError("incomplete archive provenance")
    write_json(out / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="fresh local artifact directory")
    parser.add_argument("--freeze", action="store_true", help="create initial repository manifest")
    args = parser.parse_args()
    manifest = evaluate(args.archive, args.out)
    record = ROOT / "reports" / "goldens.json"
    if args.freeze:
        if record.exists():
            raise SystemExit("frozen manifest already exists")
        write_json(record, manifest)
    elif manifest != read_json(record):
        raise SystemExit("regenerated manifest differs from reports/goldens.json")
    score = manifest["accuracy"]
    print(f"Float {score['float_correct']}/{score['images']}, "
          f"INT8 {score['int8_correct']}/{score['images']}")
    print(f"{len(manifest['files'])} evaluation files, 15 diagnostic boundaries, "
          "17 scalar cases and 3 directed jobs")
    if not (score["float_pass"] and score["int8_pass"]):
        raise SystemExit("Gate 1 model accuracy criteria failed")
