"""Small logical and tile-packed jobs for VGU-P-05, independent of the model."""

import argparse
import json

import numpy as np

from dataset import ROOT, write_json
from reference import requant


def pack(rows, width):
    """Little-endian tile row order, including zero M/N tail lanes."""
    m, n = rows.shape
    dtype = np.int8 if width == 1 else "<i4"
    padded = np.zeros(((m+7)//8*8, (n+7)//8*8), dtype=dtype)
    padded[:m, :n] = rows
    return padded.reshape((m+7)//8, 8, (n+7)//8, 8).transpose(0, 2, 1, 3).tobytes()


def vectors():
    lo, hi = 2**30, 2**31-1
    # Literals are expected NONE and RELU results, independent of the reference.
    cases = [
        ("positive tie", 1, 0, lo, 31, 1, 1),
        ("negative tie", -1, 0, lo, 31, -1, 0),
        ("positive below", 3, 0, lo, 33, 0, 0),
        ("positive tie S33", 4, 0, lo, 33, 1, 1),
        ("positive above", 5, 0, lo, 33, 1, 1),
        ("negative below", -3, 0, lo, 33, 0, 0),
        ("negative tie S33", -4, 0, lo, 33, -1, 0),
        ("negative above", -5, 0, lo, 33, -1, 0),
        ("negative tie S62", -2**31, 0, lo, 62, -1, 0),
        ("positive near S62", hi, 0, lo, 62, 0, 0),
        ("minimum accumulator", -2**31, 0, hi, 31, -128, 0),
        ("maximum accumulator", hi, 0, hi, 31, 127, 127),
        ("negative saturation", -257, 0, lo, 31, -128, 0),
        ("negative edge", -255, 0, lo, 31, -128, 0),
        ("positive saturation", 255, 0, lo, 31, 127, 127),
        ("positive edge", 253, 0, lo, 31, 127, 127),
        ("bias before rounding", -4, 5, lo, 31, 1, 1),
    ]
    scalars = []
    for name, acc, bias, m0, shift, none, relu in cases:
        for mode, expected in [(False, none), (True, relu)]:
            actual = int(requant(acc, bias, m0, shift, mode))
            if actual != expected:
                raise ValueError(f"{name}: expected {expected}, got {actual}")
        scalars.append(dict(case=name, acc=acc, bias=bias, m0=m0, shift=shift,
                            expected_none=none, expected_relu=relu))

    # Three column tiles, two row tiles. Give every output channel its own bias.
    m, n = 10, 17
    values = np.arange(m*n, dtype=np.int32).reshape(m, n) - 68
    bias = 3*np.arange(n, dtype=np.int32) + 1
    m0 = lo + 1234567*np.arange(n, dtype=np.int64)
    shift = 31 + np.arange(n) % 3
    out = requant(values, bias, m0, shift, True)
    # Each job consumes the same accumulators, in the stated submission order.
    jobs = [dict(mode=mode, dtype=dtype, packed_hex=pack(rows, width).hex())
            for mode, dtype, rows, width in [("RAW", "<i4", values, 4),
                                             ("VGU_RELU", "|i1", out, 1),
                                             ("RAW", "<i4", values, 4)]]
    return dict(requirements=["VGU-P-05", "VGU-Q-09", "VGU-T-03"], scalar=scalars,
                sequence=dict(shape=[m, n], acc=values.tolist(), bias=bias.tolist(),
                              m0=m0.tolist(), shift=shift.tolist(), jobs=jobs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = ROOT / "artifacts" / "directed.json"
    result = vectors()
    if args.check:
        if json.loads(path.read_text(encoding="utf-8")) != result:
            raise SystemExit("directed vectors differ")
    else:
        path.parent.mkdir(exist_ok=True)
        write_json(path, result)
    print("17 scalar cases in both modes and 3 tile-packed jobs match")
