"""Prove the window-generator golden model byte-identical to the current firmware Packed-A.

  python -B p3/08_window_gen/check_golden.py <verify.py output dir> <fresh work dir>
          [--images 100] [--random 60] [--seed 20261130] [--summary PATH]

Checks for the tensor and operand requirements in SPEC.md:
  1. The CIFAR layer inputs are the frozen diagnostic tensors: every file used is checked against
     its SHA-256 in p3/05_cifar10_vgu/reports/goldens.json.
  2. CIFAR conv1..conv4: for each image, the unmodified firmware pack_input() span (host build of
     baseline.c), reference_span() and generate() are byte-identical over the whole span, and the
     64 bytes after the span are untouched. Every GEN stage's word stream equals the firmware
     bytes at that stage's Packed-A address.
  3. MNIST 28x28x1 valid conv, 100 built-in images: generate() equals the firmware std path over
     the whole span and the production turbo path over every consumed word (words 0..8 of each
     tile); the turbo path leaves words 9..63 unwritten, which the summary records.
  4. Generic shapes: seeded random 3x3/s1/p1 square shapes run through the same firmware function,
     plus non-square and valid-padding shapes against reference_span(); a list of out-of-limit
     shapes must be rejected.
The work directory receives the firmware build, harness executables and binary spans. Only the
JSON summary is meant to be committed.
"""
import argparse
import hashlib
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
sys.path.insert(0, str(HERE))
import golden as G  # noqa: E402

LAYER_JOB = {"conv1": 0, "conv2": 1, "conv3": 2, "conv4": 3}
GUARD = 64


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(cmd, cwd=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"command failed ({r.returncode}): {cmd}\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def load_frozen(ref):
    gold = json.loads((PKG / "reports/goldens.json").read_text(encoding="utf-8"))
    out, pinned = {}, {}
    for key in ("input", "conv1.out", "pool1.out", "conv3.out"):
        name = f"diagnostic.{key}.bin"
        meta = gold["files"][name]
        data = (ref / name).read_bytes()
        if sha(data) != meta["sha256"]:
            raise SystemExit(f"{name} does not match goldens.json")
        out[key] = np.frombuffer(data, dtype=np.int8).reshape(meta["shape"])
        pinned[name] = meta["sha256"]
    return out, pinned


def build(work):
    fw = work / "fw"
    run([sys.executable, "-B", PKG / "raw_baseline/build.py", "host", fw])
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11", "-DZEDBOARD_HOST_EMULATION"]
    cc = shutil.which("gcc")
    exes = {}
    for name, inc in (("cifar", [f"-I{fw}", f"-I{SW}", f"-I{PKG / 'raw_baseline'}"]),
                      ("mnist", [f"-I{SW}"])):
        exe = work / f"fw_capture_{name}.exe"
        run([cc, *flags, *inc, SW / "zedboard_npu_driver.c", HERE / f"fw_capture_{name}.c", "-o", exe])
        exes[name] = exe
    compiler = run([cc, "--version"]).splitlines()[0]
    return exes, compiler


def stage_words_match(stream, span, g):
    for mt, nt, q, words in stream:
        off = ((mt*g.nt + nt)*g.q + q)*512
        if span[off:off + len(words)] != words:
            return False
    return True


def stats_dict(st):
    return dict(fetch_commands=len(st.fetch_commands), fetch_bytes=st.fetch_bytes,
                write_beats=st.fetch_bytes // 8, write_cycles=st.write_cycles,
                lb_word_writes=st.lb_writes, gen_stages=st.gen_stages,
                gen_words=st.gen_words, gen_passes=st.gen_passes, straddle_tiles=st.straddle_tiles,
                max_resident_rows=st.max_resident_rows)


def check_cifar(exe, frozen, work, images):
    res = {}
    for name, (g, key) in G.CIFAR_LAYERS.items():
        x = frozen[key][:images]
        inp = work / f"{name}.in.bin"
        out = work / f"{name}.fw.bin"
        inp.write_bytes(x.tobytes())
        run([exe, "layer", LAYER_JOB[name], inp, out])
        rec = g.span_bytes + GUARD
        fw = out.read_bytes()
        assert len(fw) == images*rec
        ok = dict(fw_eq_reference=0, fw_eq_generator=0, guard_untouched=0, stage_streams=0)
        digest = hashlib.sha256()
        st0 = None
        for i in range(images):
            span_fw = fw[i*rec:i*rec + g.span_bytes]
            guard = fw[i*rec + g.span_bytes:(i+1)*rec]
            ref = G.reference_span(x[i], g)
            stream, span_gen, st = G.generate(x[i], g)
            st0 = st0 or st
            ok["fw_eq_reference"] += span_fw == ref
            ok["fw_eq_generator"] += span_fw == span_gen
            ok["guard_untouched"] += guard == b"\xa5"*GUARD
            ok["stage_streams"] += stage_words_match(stream, span_fw, g)
            digest.update(span_fw)
        res[name] = dict(shape=dict(H=g.h, W=g.w, Cin=g.cin, pad=g.pad, N=g.n, M=g.m, K=g.k,
                                    Q=g.q, MT=g.mt, NT=g.nt),
                         images=images, span_bytes=g.span_bytes, input_bytes=g.h*g.w*g.cin,
                         **ok, span_sha256_all_images=digest.hexdigest(),
                         generator=stats_dict(st0),
                         pass_=all(v == images for v in ok.values()))
    return res


def check_mnist(exe, work):
    g = G.MNIST_CONV
    out = work / "mnist.fw.bin"
    run([exe, out])
    data = out.read_bytes()
    rec = 784 + 2*g.span_bytes
    images = len(data) // rec
    assert images*rec == len(data) and images == 100
    mask = G.consumed_mask(g)
    ok = dict(std_eq_generator=0, std_eq_reference=0, turbo_consumed_eq_generator=0,
              turbo_unconsumed_untouched=0, stage_streams=0)
    st0 = None
    for i in range(images):
        r = data[i*rec:(i+1)*rec]
        x = np.frombuffer(r[:784], dtype=np.int8).reshape(28, 28, 1)
        turbo = np.frombuffer(r[784:784 + g.span_bytes], dtype=np.uint8)
        std = r[784 + g.span_bytes:]
        stream, span_gen, st = G.generate(x, g)
        st0 = st0 or st
        gen = np.frombuffer(span_gen, dtype=np.uint8)
        ok["std_eq_generator"] += std == span_gen
        ok["std_eq_reference"] += std == G.reference_span(x, g)
        ok["turbo_consumed_eq_generator"] += bool(np.array_equal(turbo[mask], gen[mask]))
        ok["turbo_unconsumed_untouched"] += bool(np.all(turbo[~mask] == 0xA5))
        ok["stage_streams"] += stage_words_match(stream, turbo.tobytes(), g)
    return dict(shape=dict(H=28, W=28, Cin=1, pad=0, N=8, M=g.m, K=g.k, Q=g.q, MT=g.mt, NT=g.nt),
                images=images, consumed_bytes_per_image=int(mask.sum()), span_bytes=g.span_bytes,
                **ok, generator=stats_dict(st0),
                note="turbo path writes words 0..8 of each tile only; words 9..63 keep stale data "
                     "and are never read by the array (valid_k = 9)",
                pass_=all(v == images for v in ok.values()))


def random_shapes(rng, count):
    """Seeded generic shapes inside SPEC.md limits, mixing tails, straddles and channel forms."""
    cins = list(range(1, 65))
    shapes = []
    while len(shapes) < count:
        pad = int(rng.integers(0, 2)) if len(shapes) % 3 == 2 else 1
        cin = int(rng.choice(cins))
        h = int(rng.integers(8 + 2*(1 - pad), 33))
        w = h if len(shapes) % 3 != 1 else int(rng.integers(8 + 2*(1 - pad), 41))
        n = int(rng.integers(1, 41))
        g = G.Geometry(h, w, cin, pad, n)
        if G.reject_reasons(g) or g.span_bytes > 2*1024*1024 or g.q*64 > 2048:
            continue
        shapes.append(g)
    return shapes


def check_generic(exe, work, count, seed):
    rng = np.random.default_rng(seed)
    rows, fails = [], 0
    for idx, g in enumerate(random_shapes(rng, count)):
        x = rng.integers(-128, 128, size=(g.h, g.w, g.cin), dtype=np.int8)
        stream, span_gen, st = G.generate(x, g)
        ref = G.reference_span(x, g)
        row = dict(H=g.h, W=g.w, Cin=g.cin, pad=g.pad, N=g.n, M=g.m, K=g.k,
                   m_tail=g.m % 8, k_tail=g.k % 64, straddle_tiles=st.straddle_tiles,
                   gen_eq_reference=span_gen == ref)
        if g.pad == 1 and g.h == g.w:     # firmware pack_input supports square same-padding only
            inp, out = work / f"rand{idx}.in.bin", work / f"rand{idx}.fw.bin"
            inp.write_bytes(x.tobytes())
            run([exe, "shape", g.h, g.cin, g.n, inp, out])
            fw = out.read_bytes()
            row["fw_eq_generator"] = fw[:g.span_bytes] == span_gen
            row["guard_untouched"] = fw[g.span_bytes:] == b"\xa5"*GUARD
        fails += not all(v for k, v in row.items() if isinstance(v, bool))
        rows.append(row)
    rejects = [G.Geometry(32, 32, 33, 1, 16), G.Geometry(6, 6, 3, 1, 8), G.Geometry(9, 9, 3, 0, 8),
               G.Geometry(16, 16, 3, 2, 8), G.Geometry(40, 40, 3, 1, 8),
               G.Geometry(16, 136, 1, 1, 8), G.Geometry(8, 8, 136, 1, 8),
               G.Geometry(32, 32, 40, 1, 16), G.Geometry(32, 32, 0, 1, 16)]
    rej = [dict(H=g.h, W=g.w, Cin=g.cin, pad=g.pad, reasons=G.reject_reasons(g)) for g in rejects]
    reject_ok = all(r["reasons"] for r in rej)
    return dict(seed=seed, shapes=len(rows),
                firmware_compared=sum("fw_eq_generator" in r for r in rows),
                straddling_shapes=sum(r["straddle_tiles"] > 0 for r in rows),
                m_tail_shapes=sum(r["m_tail"] > 0 for r in rows),
                valid_padding_shapes=sum(r["pad"] == 0 for r in rows),
                non_square_shapes=sum(r["H"] != r["W"] for r in rows),
                failures=fails, cases=rows, rejected=rej, reject_ok=reject_ok,
                pass_=fails == 0 and reject_ok)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref", type=Path)
    ap.add_argument("work", type=Path)
    ap.add_argument("--images", type=int, default=100)
    ap.add_argument("--random", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--summary", type=Path, help="default: summary.json in the fresh work directory")
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=False)
    if a.summary is None:
        a.summary = a.work / "summary.json"
    t0 = time.time()
    frozen, pinned = load_frozen(a.ref)
    exes, compiler = build(a.work)
    cifar = check_cifar(exes["cifar"], frozen, a.work, a.images)
    mnist = check_mnist(exes["mnist"], a.work)
    generic = check_generic(exes["cifar"], a.work, a.random, a.seed)
    sources = {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p.read_bytes()) for p in
               [HERE / "golden.py", HERE / "check_golden.py", HERE / "fw_capture_cifar.c",
                HERE / "fw_capture_mnist.c", PKG / "raw_baseline/baseline.c",
                SW / "zedboard_mnist_app.c", SW / "zedboard_npu_driver.c", SW / "mnist_trained_data.h"]}
    ok = all(v["pass_"] for v in cifar.values()) and mnist["pass_"] and generic["pass_"]
    summary = dict(status="PASS" if ok else "FAIL", compiler=compiler, python=sys.version.split()[0],
                   numpy=np.__version__, pinned_inputs=pinned, source_sha256=sources,
                   cifar=cifar, mnist=mnist, generic=generic,
                   seconds=round(time.time() - t0, 1))
    a.summary.parent.mkdir(parents=True, exist_ok=True)
    a.summary.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(summary["status"], {k: v["pass_"] for k, v in cifar.items()}, "mnist", mnist["pass_"],
          "generic", generic["pass_"], f"{summary['seconds']} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
