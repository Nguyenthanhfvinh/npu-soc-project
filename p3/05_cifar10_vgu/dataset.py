"""CIFAR-10 python archive, official record order and Gate 1 splits."""

import hashlib
import json
import pickle
import tarfile
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
LAYERS = json.loads((ROOT / "graph.json").read_text(encoding="utf-8"))["layers"]
BATCHES = [f"data_batch_{i}" for i in range(1, 6)]
ARCHIVE_MD5 = "c58f30108f718f92721af3b95e74349a"
ARCHIVE_SHA256 = "6d958be074577803d12ecdefd02955f39262c83c16fe9348329d7fe0b5c001ce"


def file_hash(path, algorithm="sha256"):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def read_batches(archive, names):
    # Only deserialize the exact public CIFAR-10 distribution (VGU-I-01).
    if file_hash(archive) != ARCHIVE_SHA256 or file_hash(archive, "md5") != ARCHIVE_MD5:
        raise ValueError("CIFAR-10 archive digest mismatch")
    images, labels, hashes = [], [], {}
    with tarfile.open(archive, "r:gz") as tar:
        for name in names:
            data = tar.extractfile(f"cifar-10-batches-py/{name}").read()
            hashes[name] = hashlib.sha256(data).hexdigest()
            batch = pickle.loads(data, encoding="bytes")
            planar = batch[b"data"].reshape(10000, 3, 32, 32)
            nhwc = np.ascontiguousarray(planar.transpose(0, 2, 3, 1))
            images.append((nhwc ^ np.uint8(128)).view(np.int8))
            labels.append(np.asarray(batch[b"labels"], dtype=np.uint8))
    return np.concatenate(images), np.concatenate(labels), hashes


def first_per_class(labels, count):
    indices = np.sort(np.concatenate([
        np.flatnonzero(labels == c)[:count] for c in range(10)
    ]))
    if len(indices) != 10 * count:
        raise ValueError("insufficient examples in a class")
    return indices
