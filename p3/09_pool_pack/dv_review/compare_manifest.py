"""Replay the independent oracle against archived C3 descriptors and DDR words."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from oracle import Shape, Span, actions, pool_bytes, reject, requant, row_writes


def read_rows(path):
    return [
        tuple(int(token, 16) for token in line.split())
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def read_job(path):
    job = {}
    coef = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, *args = line.split()
        if key == "cov":
            continue
        if key == "vgu_coef":
            channel, bias, multiplier, shift = (int(arg, 16) for arg in args)
            coef[channel] = (bias - 2**32 if bias >= 2**31 else bias, multiplier, shift)
        else:
            job[key] = int(args[0], 16)
    return job, coef


def accumulators(case, job, shape, mt, nt, q):
    memory = dict(read_rows(case / "ddr.txt"))

    def load(base, size):
        return b"".join(memory[a].to_bytes(8, "little") for a in range(base, base + size, 8))

    packed_b = np.frombuffer(load(job["b_base"], nt * q * 512), dtype=np.int8)
    b = packed_b.reshape(nt, q * 64, 8).transpose(1, 0, 2).reshape(q * 64, nt * 8)
    if job["wg_en"]:
        raw = job["wg_geom"]
        width, height, cin, pad = raw & 255, raw >> 8 & 255, raw >> 16 & 255, raw >> 24 & 1
        size = height * width * cin
        x = np.frombuffer(load(job["a_base"], (size + 7) // 8 * 8)[:size], dtype=np.int8)
        x = np.pad(x.reshape(height, width, cin), ((pad, pad), (pad, pad), (0, 0)))
        a = np.stack([
            x[y:y + 3, z:z + 3].reshape(-1)
            for y in range(height + 2 * pad - 2)
            for z in range(width + 2 * pad - 2)
        ])
    else:
        copies = 1 if job["a_bcast"] else nt
        packed_a = np.frombuffer(load(job["a_base"], mt * copies * q * 512), dtype=np.int8)
        a = packed_a.reshape(mt, copies, q * 64, 8)[:, 0].transpose(0, 2, 1).reshape(mt * 8, q * 64)
    return a[:shape.m, :shape.k].astype(np.int64) @ b[:shape.k, :shape.n].astype(np.int64)


def review(case, record):
    j, coef = read_job(case / "job.txt")
    pk, wg = j["pk_geom"], j["wg_geom"]
    shape = Shape(j["m"], j["n"], j["k"], pk >> 8 & 255, pk & 255,
                  bool(j["pk_en"]), bool(j["vgu_en"]), bool(j["cnn_int8"]), pk >> 16 & 3)
    mt, nt, q = (shape.m + 7) // 8, (shape.n + 7) // 8, (shape.k + 63) // 64
    w, h, cin, pad = wg & 255, wg >> 8 & 255, wg >> 16 & 255, wg >> 24 & 1
    src_size = h * w * cin
    a_size = (src_size + 7) // 8 * 8 if j["wg_en"] else mt * (1 if j["a_bcast"] else nt) * q * 512
    b_size = mt * nt * q * 512
    wg_reason = 0
    if j["wg_en"]:
        if not all((w, h, cin)) or w + 2 * pad - 2 < 8 or h + 2 * pad - 2 < 1:
            wg_reason = 1
        elif ((w + 7) // 8) * ((cin + 7) // 8) > 16:
            wg_reason = 2
        elif shape.m != (w + 2 * pad - 2) * (h + 2 * pad - 2) or shape.k != 9 * cin:
            wg_reason = 3
    expected = reject(shape, Span(j["a_base"], a_size), Span(j["b_base"], b_size),
                      j["c_base"], ((0x10000000, 0x11000000),), 32, inherited_fault=bool(wg_reason))
    seen = tuple(record[key] for key in ("exp_err", "exp_pk_reason", "exp_wg_reason"))
    errors = []
    gaps = []
    if (*expected, wg_reason) != seen:
        errors.append(f"validation expected {(*expected, wg_reason)}, manifest {seen}")
    if tuple(j[key] for key in ("exp_err", "exp_pk_reason", "exp_wg_reason")) != seen:
        errors.append("job.txt validation diverges from manifest")
    if j["exp_actions"] != (0 if expected[0] else actions(shape)):
        errors.append("logical action count")
    c = read_rows(case / "exp_c.txt")
    commands = read_rows(case / "exp_cmd.txt")
    if expected[0]:
        if c or commands:
            errors.append("reject schedules physical C traffic")
        return errors, gaps
    if shape.fixed:
        gaps.append("fixed mode expected C values masked")
        if commands:
            errors.append("fixed mode schedules pool commands")
        return errors, gaps
    acc = accumulators(case, j, shape, mt, nt, q)
    if shape.vgu:
        y = np.array([
            [requant(int(acc[i, n]), *coef[n], bool(j["vgu_relu"])) for n in range(shape.n)]
            for i in range(shape.m)
        ], dtype=np.int8)
    if shape.pool:
        payload = pool_bytes(shape, y.tobytes())
        if hashlib.sha256(payload).hexdigest() != record["pooled_sha256"]:
            errors.append("pooled digest")
        schedule = row_writes(shape, j["c_base"])
        expected_commands = [
            (row["mt"] * nt + row["nt"], row["py"], cmd["address"], cmd["bytes"])
            for row in schedule for cmd in row["commands"]
        ]
        if commands != expected_commands:
            errors.append("row commands")
        # The snapshot has command fixtures and no physical burst fixture.
        gaps.append("physical burst layout absent from manifest")
    else:
        tile = np.zeros((mt * 8, nt * 8), dtype=np.int8 if shape.vgu else "<i4")
        tile[:shape.m, :shape.n] = y if shape.vgu else acc
        payload = tile.reshape(mt, 8, nt, 8).transpose(0, 2, 1, 3).tobytes()
        if commands:
            errors.append("bypass schedules pool commands")
    want = [
        (j["c_base"] + i, int.from_bytes(payload[i:i + 8], "little"), 255)
        for i in range(0, len(payload), 8)
    ]
    if c != want or j["exp_c_bytes"] != len(payload) or record["c_span"] != len(payload):
        errors.append("C addresses, bytes, masks or span")
    return errors, gaps


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("campaigns", type=Path, nargs="+")
    args = parser.parse_args()
    failed = False
    for campaign in args.campaigns:
        records = json.loads((campaign / "manifest.json").read_text(encoding="utf-8"))["records"]
        failures = 0
        gaps_by_kind = {}
        for record in records:
            name = record["name"]
            issues, gaps = review(campaign / name, record)
            for issue in issues:
                print(f"{campaign.name}/{name}: {issue}")
            failures += bool(issues)
            for gap in gaps:
                gaps_by_kind[gap] = gaps_by_kind.get(gap, 0) + 1
        print(f"{campaign.name}: {len(records)} descriptors, {failures} mismatches, limitations {gaps_by_kind}")
        failed |= bool(failures)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
