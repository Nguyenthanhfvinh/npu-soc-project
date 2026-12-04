"""Prove the pool/pack golden model byte-identical to the current firmware pool and repack output.

  python -B p3/09_pool_pack/check_golden.py <verify.py output dir> <fresh work dir>
          [--random 80] [--seed 20261202] [--no-board] [--summary PATH]

Checks for the tensor, layout and output requirements in SPEC.md:
  1. The frozen inputs are pinned: every diagnostic file used is checked against its SHA-256 in
     p3/05_cifar10_vgu/reports/goldens.json. The 1,000-image board set is re-derived with the
     independent integer reference (reference.py) and accepted only if its logits and argmax match
     the pinned board.logits.bin / board.argmax.bin byte for byte.
  2. CIFAR pool1 (conv2) and pool2 (conv4), 100 diagnostic + 1,000 board images: the VGU-L-07 C
     span of the convolution is passed through the unmodified firmware unpack_c8() + pool2() (host
     build of baseline.c), through reference_pool() and through the hardware-order pool_stream().
     All three equal the frozen pool tensor; every C byte is written exactly once.
  3. Consumer contracts: pool1 output equals the firmware WG source staging (stage_compact_input)
     of the next job byte for byte, is a legal WG geometry, and the window-generator golden model
     builds the same Packed-A from it as from the frozen pool1.out. pool2 output equals the frozen
     flatten view and the firmware FC pack (pack_input of fc10) produces the identical Packed-A.
  4. Generic shapes: seeded random legal geometries (non-square, M tails, row-straddling tiles,
     signed values for activation NONE) against reference_pool(); square shapes also through the
     firmware pool2(); the MNIST 26x26x8 output shape; and a list of shapes that must be rejected.
  5. Negative controls: mutated copies of the hardware model (unsigned compare, one row slot, lane
     and channel-group reordering) must be detected; a swap inside a horizontal pair must not be.
The work directory receives the firmware build, harness executable and binary records. Only the
JSON summary is meant to be committed.
"""
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PKG = ROOT / "p3/05_cifar10_vgu"
SW = ROOT / "fpga/zedboard/sw"
WG_DIR = ROOT / "p3/08_window_gen"
sys.path.insert(0, str(HERE))
import golden as G  # noqa: E402


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


WG = load_module("wg_golden", WG_DIR / "golden.py")
GUARD = 64
CONV3_JOB, FC_SHAPE = 2, (8, 8, 32)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(cmd, cwd=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"command failed ({r.returncode}): {cmd}\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def load_diagnostic(ref):
    gold = json.loads((PKG / "reports/goldens.json").read_text(encoding="utf-8"))
    out, pinned = {}, {}
    for key in ("conv2.out", "pool1.out", "conv4.out", "pool2.out", "flatten"):
        name = f"diagnostic.{key}.bin"
        meta = gold["files"][name]
        data = (ref / name).read_bytes()
        if sha(data) != meta["sha256"]:
            raise SystemExit(f"{name} does not match goldens.json")
        out[key] = np.frombuffer(data, dtype=np.int8).reshape(meta["shape"])
        pinned[name] = meta["sha256"]
    return out, pinned


def load_board(ref):
    """Re-derive board-set intermediate tensors with the independent reference; gate on logits."""
    gold = json.loads((PKG / "reports/goldens.json").read_text(encoding="utf-8"))
    pinned = {}
    for name in ("board.input.bin", "board.logits.bin", "board.argmax.bin"):
        if sha((ref / name).read_bytes()) != gold["files"][name]["sha256"]:
            raise SystemExit(f"{name} does not match goldens.json")
        pinned[name] = gold["files"][name]["sha256"]
    sys.path.insert(0, str(PKG))
    from dataset import LAYERS  # noqa: E402
    from reference import infer  # noqa: E402
    with np.load(PKG / "artifacts/int8.npz", allow_pickle=False) as frozen:
        model = dict(frozen)
    x = np.frombuffer((ref / "board.input.bin").read_bytes(), np.int8).reshape(-1, 32, 32, 3)
    t = infer(x, model, LAYERS)
    logits_ok = t["logits"].astype("<i4").tobytes() == (ref / "board.logits.bin").read_bytes()
    argmax_ok = t["argmax"].astype(np.uint8).tobytes() == (ref / "board.argmax.bin").read_bytes()
    if not (logits_ok and argmax_ok):
        raise SystemExit("reference re-derivation of the board set does not match pinned logits")
    pinned["artifacts/int8.npz"] = sha((PKG / "artifacts/int8.npz").read_bytes())
    return {k: t[k] for k in ("conv2.out", "pool1.out", "conv4.out", "pool2.out", "flatten")}, pinned


def build(work):
    fw = work / "fw"
    run([sys.executable, "-B", PKG / "raw_baseline/build.py", "host", fw])
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11", "-DZEDBOARD_HOST_EMULATION"]
    cc = shutil.which("gcc")
    exe = work / "fw_capture_pool.exe"
    run([cc, *flags, f"-I{fw}", f"-I{SW}", f"-I{PKG / 'raw_baseline'}",
         SW / "zedboard_npu_driver.c", HERE / "fw_capture_pool.c", "-o", exe])
    compiler = run([cc, "--version"]).splitlines()[0]
    return exe, compiler


def fw_records(exe, args, records, rec_in, rec_out, work, tag):
    inp, out = work / f"{tag}.in.bin", work / f"{tag}.out.bin"
    inp.write_bytes(b"".join(records))
    run([exe, *args, inp, out])
    data = out.read_bytes()
    assert len(data) == len(records)*rec_out, (tag, len(data))
    return [data[i*rec_out:(i+1)*rec_out] for i in range(len(records))]


def stats_dict(st):
    sizes = sorted({c[2] for c in st.commands})
    return dict(tiles=st.tiles, lane_words=st.lane_words, pad_words=st.pad_words,
                hmax_ops=st.hmax_ops, vmax_ops=st.vmax_ops, buf_writes=st.buf_writes,
                buf_reads=st.buf_reads, straddle_tiles=st.straddle_tiles,
                emitting_tiles=st.emitting_tiles, silent_tiles=st.silent_tiles,
                write_commands=len(st.commands), write_bytes=st.write_bytes,
                write_beats=st.write_bytes // 8, command_sizes=sizes,
                max_live_slots=st.max_live_slots)


def check_layer(exe, name, conv_out, pool_out, flatten, work, tag):
    g, _, _, job = G.CIFAR_POOLS[name]
    images = len(conv_out)
    spans, goldens, st0 = [], [], None
    ok = dict(stream_eq_reference=0, stream_eq_frozen=0, fw_eq_stream=0, span_roundtrip=0)
    for i in range(images):
        stream = G.vgu_tile_stream(conv_out[i], g)
        vgu_span = b"".join(b"".join(w) for _, _, w in stream)
        span, st = G.pool_stream(stream, g)
        span2, _ = G.pool_stream(G.stream_from_span(vgu_span, g), g)
        st0 = st0 or st
        ok["stream_eq_reference"] += span == G.reference_pool(conv_out[i], g).tobytes()
        ok["stream_eq_frozen"] += span == pool_out[i].tobytes()
        ok["span_roundtrip"] += span2 == span
        spans.append(vgu_span)
        goldens.append(span)
    fw = fw_records(exe, ["post", job], spans, g.vgu_span_bytes, g.span_bytes, work, f"{tag}.{name}")
    ok["fw_eq_stream"] = sum(f == s for f, s in zip(fw, goldens))
    res = dict(shape=dict(Hout=g.hout, Wout=g.wout, N=g.n, Hp=g.hp, Wp=g.wp, M=g.m, MT=g.mt,
                          NT=g.nt), images=images, vgu_c_bytes=g.vgu_span_bytes,
               pooled_c_bytes=g.span_bytes, **ok,
               pooled_sha256_all_images=sha(b"".join(goldens)), hw_model=stats_dict(st0))
    cons = {}
    if name == "pool1":
        wg_geom = WG.CIFAR_LAYERS["conv3"][0]
        staged = fw_records(exe, ["stage", CONV3_JOB], [p.tobytes() for p in pool_out],
                            g.span_bytes, g.span_bytes + GUARD, work, f"{tag}.stage3")
        cons["wg_geometry_legal"] = not WG.reject_reasons(wg_geom)
        cons["wg_source_bytes"] = wg_geom.h * wg_geom.w * wg_geom.cin
        cons["fw_stage_eq_pooled_span"] = sum(s[:g.span_bytes] == p for s, p in zip(staged, goldens))
        cons["fw_stage_guard_untouched"] = sum(s[g.span_bytes:] == b"\xa5"*GUARD for s in staged)
        if tag == "diagnostic":
            eq = 0
            for i, span in enumerate(goldens):
                x = np.frombuffer(span, np.int8).reshape(wg_geom.h, wg_geom.w, wg_geom.cin)
                _, gen, _ = WG.generate(x, wg_geom)
                eq += gen == WG.reference_span(pool_out[i], wg_geom)
            cons["wg_generate_eq_reference_from_frozen"] = eq
    else:
        packed = fw_records(exe, ["fcpack"], goldens, g.span_bytes, 32768 + GUARD, work, f"{tag}.fcg")
        frozen = fw_records(exe, ["fcpack"], [f.tobytes() for f in flatten], g.span_bytes,
                            32768 + GUARD, work, f"{tag}.fcf")
        cons["pooled_span_eq_flatten"] = sum(p == f.tobytes() for p, f in zip(goldens, flatten))
        cons["fc_pack_eq_frozen_flatten_pack"] = sum(a == b for a, b in zip(packed, frozen))
        cons["fc_pack_guard_untouched"] = sum(a[32768:] == b"\xa5"*GUARD for a in packed)
    res["consumer"] = cons
    counts = [v for v in ok.values()] + [v for k, v in cons.items() if isinstance(v, int)
                                         and not isinstance(v, bool) and k != "wg_source_bytes"]
    res["pass_"] = all(v == images for v in counts) and cons.get("wg_geometry_legal", True)
    return res


def random_shapes(rng, count):
    shapes = []
    while len(shapes) < count:
        n = int(rng.choice([8, 16, 24, 32]))
        wout = 2*int(rng.integers(4, 65))          # 8..128
        hmax = min(254, 1024 // wout)
        if hmax < 2:
            continue
        hout = 2*int(rng.integers(1, hmax//2 + 1))
        if len(shapes) % 4 == 0:
            hout = wout = 2*int(rng.integers(4, 17))   # square, firmware-comparable, M <= 1024
        g = G.PoolGeometry(hout, wout, n)
        if not G.reject_reasons(g):
            shapes.append(g)
    return shapes


def check_generic(exe, work, count, seed):
    rng = np.random.default_rng(seed)
    rows, fails = [], 0
    shapes = random_shapes(rng, count) + [G.MNIST_POOL, G.PoolGeometry(2, 128, 8),
                                          G.PoolGeometry(32, 32, 32), G.PoolGeometry(4, 12, 24)]
    for idx, g in enumerate(shapes):
        y = rng.integers(-128, 128, size=(g.hout, g.wout, g.n), dtype=np.int8)
        if idx % 5 == 1:
            y[:] = -128                                    # all-minimum, NONE activation
        if idx % 5 == 2:
            y = np.where(rng.random(y.shape) < .5, np.int8(-128), np.int8(127)).astype(np.int8)
        span, st = G.pool_job(y, g)
        row = dict(Hout=g.hout, Wout=g.wout, N=g.n, M=g.m, m_tail=g.m % 8,
                   straddle_tiles=st.straddle_tiles, commands=len(st.commands),
                   max_command=max(c[2] for c in st.commands),
                   stream_eq_reference=span == G.reference_pool(y, g).tobytes())
        if g.hout == g.wout:
            fw = fw_records(exe, ["pool", g.hout, g.n], [y.tobytes()], g.m*g.n, g.span_bytes,
                            work, f"rand{idx}")
            row["fw_eq_stream"] = fw[0] == span
        fails += not all(v for k, v in row.items() if isinstance(v, bool))
        rows.append(row)
    rejects = [
        (G.PoolGeometry(32, 32, 16), dict(vgu_en=False)),          # raw INT32 output
        (G.PoolGeometry(26, 26, 8), dict(cnn_int8=True)),          # legacy fixed MNIST mode
        (G.PoolGeometry(32, 32, 16, op=1), {}),                    # reserved operator
        (G.PoolGeometry(32, 6, 16), {}),                           # Wout < 8
        (G.PoolGeometry(31, 32, 16), {}),                          # odd Hout
        (G.PoolGeometry(32, 30, 16), dict(m=32*32)),               # M mismatch
        (G.PoolGeometry(8, 130, 8), {}),                           # Wout > 128
        (G.PoolGeometry(32, 32, 10), {}),                          # N tail
        (G.PoolGeometry(16, 16, 40), {}),                          # N > VGU table
        (G.PoolGeometry(34, 34, 8), {}),                           # M > 1024
    ]
    rej = [dict(Hout=g.hout, Wout=g.wout, N=g.n, op=g.op, ctx=kw,
                reasons=G.reject_reasons(g, **kw)) for g, kw in rejects]
    reject_ok = all(r["reasons"] for r in rej)
    return dict(seed=seed, shapes=len(rows),
                firmware_compared=sum("fw_eq_stream" in r for r in rows),
                straddling_shapes=sum(r["straddle_tiles"] > 0 for r in rows),
                m_tail_shapes=sum(r["m_tail"] > 0 for r in rows),
                non_square_shapes=sum(r["Hout"] != r["Wout"] for r in rows),
                multi_command_rows=sum(r["commands"] > r["Hout"]//2 for r in rows),
                failures=fails, cases=rows, rejected=rej, reject_ok=reject_ok,
                pass_=fails == 0 and reject_ok)


def negative_controls(seed):
    """Mutate the hardware model and require the reference comparison to notice.

    Shapes: CIFAR pool1 with ReLU-range data, and signed/straddling generic shapes. Returns per
    mutation which population detected it. The pair-lane swap is equivalent by construction
    (max is commutative) and must NOT be detected."""
    rng = np.random.default_rng(seed)
    relu = [G.CIFAR_POOLS["pool1"][0]]
    signed = [G.MNIST_POOL, G.PoolGeometry(4, 12, 24), G.PoolGeometry(10, 20, 32)]
    data = {}
    for g in relu + signed:
        lo = 0 if g in relu else -128
        data[g] = [rng.integers(lo, 128, size=(g.hout, g.wout, g.n), dtype=np.int8) for _ in range(3)]

    def detected(shapes):
        bad = 0
        for g in shapes:
            for y in data[g]:
                try:
                    bad += G.pool_job(y, g)[0] != G.reference_pool(y, g).tobytes()
                except AssertionError:
                    bad += 1
        return bad > 0

    orig_max, orig_stream, orig_slots = G._max8, G.vgu_tile_stream, G.SLOTS

    def reorder(fn):
        return lambda y, g: [(mt, nt, fn(w)) for mt, nt, w in orig_stream(y, g)]

    def swap_groups(y, g):
        s = orig_stream(y, g)
        return [(mt, nt, s[mt*g.nt + (g.nt - 1 - nt)][2]) for mt, nt, _ in s]

    mutations = {
        "unsigned_compare": ("max", lambda a, b: np.maximum(np.frombuffer(a, np.uint8),
                                                            np.frombuffer(b, np.uint8)).tobytes()),
        "single_slot": ("slots", 1),
        "lane_1_2_swap": ("stream", reorder(lambda w: [w[0], w[2], w[1]] + w[3:])),
        "channel_group_swap": ("stream", swap_groups),
        "pair_lane_swap_equivalent": ("stream", reorder(lambda w: [w[1], w[0]] + w[2:])),
    }
    out = {"baseline": dict(relu=detected(relu), signed=detected(signed))}
    for name, (kind, val) in mutations.items():
        if kind == "max": G._max8 = val
        if kind == "slots": G.SLOTS = val
        if kind == "stream": G.vgu_tile_stream = val
        try:
            out[name] = dict(relu=detected(relu), signed=detected(signed))
        finally:
            G._max8, G.vgu_tile_stream, G.SLOTS = orig_max, orig_stream, orig_slots
    expect = {"baseline": False, "pair_lane_swap_equivalent": False}
    ok = all((r["relu"] or r["signed"]) == expect.get(k, True) for k, r in out.items())
    return dict(seed=seed, results=out, pass_=ok)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref", type=Path)
    ap.add_argument("work", type=Path)
    ap.add_argument("--random", type=int, default=80)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--no-board", action="store_true", help="skip the 1,000-image board set")
    ap.add_argument("--summary", type=Path, help="default: summary.json in the fresh work directory")
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=False)
    if a.summary is None:
        a.summary = a.work / "summary.json"
    t0 = time.time()
    diag, pinned = load_diagnostic(a.ref)
    sets = {"diagnostic": diag}
    if not a.no_board:
        board, pinned_b = load_board(a.ref)
        pinned.update(pinned_b)
        sets["board"] = board
    exe, compiler = build(a.work)
    cifar = {}
    for tag, t in sets.items():
        for name, (g, src, dst, _) in G.CIFAR_POOLS.items():
            cifar[f"{tag}.{name}"] = check_layer(exe, name, t[src], t[dst], t["flatten"], a.work, tag)
    generic = check_generic(exe, a.work, a.random, a.seed)
    negative = negative_controls(a.seed)
    sources = {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p.read_bytes()) for p in
               [HERE / "golden.py", HERE / "check_golden.py", HERE / "fw_capture_pool.c",
                WG_DIR / "golden.py", PKG / "raw_baseline/baseline.c", PKG / "reference.py",
                SW / "zedboard_npu_driver.c"]}
    ok = all(v["pass_"] for v in cifar.values()) and generic["pass_"] and negative["pass_"]
    summary = dict(status="PASS" if ok else "FAIL", compiler=compiler, python=sys.version.split()[0],
                   numpy=np.__version__, pinned_inputs=pinned, source_sha256=sources,
                   cifar=cifar, generic=generic, negative_controls=negative, seconds=round(time.time() - t0, 1))
    a.summary.parent.mkdir(parents=True, exist_ok=True)
    a.summary.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(summary["status"], {k: v["pass_"] for k, v in cifar.items()}, "generic", generic["pass_"],
          "negative", negative["pass_"], f"{summary['seconds']} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
