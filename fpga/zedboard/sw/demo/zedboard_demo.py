"""ZedBoard NPU inference demo client (JTAG transport via XSDB).

Examples (from the repo root):
  python fpga/zedboard/sw/demo/zedboard_demo.py builtin                  # 100 images compiled into firmware
  python fpga/zedboard/sw/demo/zedboard_demo.py images digit7.png my_3.jpg
  python fpga/zedboard/sw/demo/zedboard_demo.py mnist --count 10000      # full MNIST test set
  python fpga/zedboard/sw/demo/zedboard_demo.py --host builtin           # no board: WSL host emulation

Options: --nets mlp,cnn  --no-cpu-ref  --std  --pl-mhz 50  --batch 1000

Image preprocessing follows the training contract (p3/04_trained_workloads/train.py):
  white digit on black, 28x28, int8 = uint8 >> 1. Photos/drawings are converted MNIST-style
  (grayscale, auto-invert, crop, resize to 20 px, centre by centre of mass). Needs Pillow for PNG/JPG.
"""
import argparse
import hashlib
import json
import os
import queue
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SW = HERE.parent
ZED = SW.parent
DEV = Path(os.environ["ZB_DEV_ROOT"]).resolve() if "ZB_DEV_ROOT" in os.environ else None
BUILD = DEV / "firmware" if DEV else SW / "build"
SERVER_TCL = ZED / "scripts" / "demo_server.tcl"
DEFAULT_XSDB = Path(r"C:\Xilinx\2025.1\Vitis\bin\xsdb.bat")

CTL_FMT = "<16I"
RES_FMT = "<12I20i"
RES_SIZE = struct.calcsize(RES_FMT)
assert RES_SIZE == 128
F_MLP, F_CNN, F_CPU, F_STD = 1, 2, 4, 8
TICKS_PER_US = 333.333333  # ARM global timer (PERIPHCLK)
MAX_IMAGES = 2048


# ----------------------------------------------------------------------------- preprocessing
def to_int8(img_u8: np.ndarray) -> np.ndarray:
    return (img_u8.astype(np.uint8) >> 1).astype(np.int8)


def mnist_style(path: Path) -> np.ndarray:
    """Load a PNG/JPG/BMP digit and return a 28x28 uint8 image (white digit on black)."""
    if path.suffix.lower() == ".npy":
        a = np.load(path)
        if a.shape != (28, 28):
            raise ValueError(f"{path}: .npy must be 28x28")
        return a.astype(np.uint8)
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Pillow is required for PNG/JPG input:  python -m pip install pillow")
    g = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
    if g.shape == (28, 28) and g.mean() < 127:  # already MNIST-like
        return g.astype(np.uint8)
    border = np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]])
    if border.mean() > 127:  # dark ink on light paper -> invert
        g = 255.0 - g
    g = g - np.percentile(g, 50)
    g = np.clip(g * (255.0 / max(g.max(), 1.0)), 0, 255)
    ys, xs = np.nonzero(g > 40)
    if len(xs) == 0:
        raise ValueError(f"{path}: no digit found")
    g = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = g.shape
    s = 20.0 / max(h, w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    small = np.asarray(Image.fromarray(g.astype(np.uint8)).resize((nw, nh), Image.LANCZOS), dtype=np.float32)
    canvas = np.zeros((28, 28), np.float32)
    y0, x0 = (28 - nh) // 2, (28 - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = small
    tot = canvas.sum()
    if tot > 0:  # shift centre of mass to the centre, like MNIST
        cy = (canvas.sum(1) * np.arange(28)).sum() / tot
        cx = (canvas.sum(0) * np.arange(28)).sum() / tot
        canvas = np.roll(canvas, (int(round(13.5 - cy)), int(round(13.5 - cx))), axis=(0, 1))
    return np.clip(canvas, 0, 255).astype(np.uint8)


def find_mnist(explicit: str | None) -> Path:
    cands = [Path(explicit)] if explicit else []
    cands.append(Path.home() / "npu-tests" / "datasets" / "mnist.npz")
    if not explicit:
        try:
            w = subprocess.run(["wsl", "-e", "bash", "-c", "wslpath -w ~/npu-tests/datasets/mnist.npz"],
                               capture_output=True, text=True, timeout=30).stdout.strip()
            if w:
                cands.append(Path(w))
        except (OSError, subprocess.SubprocessError):
            pass
    for c in cands:
        if c.is_file():
            return c
    sys.exit("mnist.npz not found; pass --npz <path> (train.py caches it in ~/npu-tests/datasets)")


# ----------------------------------------------------------------------------- backends
class XsdbBackend:
    name = "board"

    def __init__(self, xsdb: Path, divisors: tuple[int, int] | None, log_path: Path):
        if not xsdb.is_file():
            sys.exit(f"xsdb not found: {xsdb}")
        env = dict(os.environ)
        env["PATH"] = str(Path(env.get("SystemRoot", r"C:\Windows")) / "System32") + ";" + env["PATH"]
        cmd = ["cmd", "/c", str(xsdb), str(SERVER_TCL)]
        if divisors:
            cmd += [str(divisors[0]), str(divisors[1])]
        self.log = open(log_path, "w", encoding="utf-8")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, bufsize=1, env=env)
        self.q: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        line = self._expect(("DEMO_READY", "ERR"), 180)
        if line.startswith("ERR"):
            raise RuntimeError(line)
        print(f"[board] {line}")

    def _pump(self):
        for line in self.p.stdout:
            self.log.write(line)
            self.log.flush()
            self.q.put(line.rstrip("\r\n"))
        self.q.put(None)

    def _expect(self, prefixes, timeout):
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = self.q.get(timeout=max(0.1, end - time.time()))
            except queue.Empty:
                break
            if line is None:
                raise RuntimeError("xsdb exited (see xsdb log)")
            if line.startswith("INFO"):
                print(f"[board] {line[5:]}")
            if line.startswith(prefixes):
                return line
        raise RuntimeError(f"timeout waiting for {prefixes}")

    def run(self, images: np.ndarray | None, start: int, count: int, flags: int, tmp: Path):
        res, ctl = tmp / "res.bin", tmp / "ctl.bin"
        for f in (res, ctl):
            f.unlink(missing_ok=True)
        if images is None:
            cmd = f"RUN_BUILTIN {start} {count} {flags} {res.as_posix()} {ctl.as_posix()}"
        else:
            img = tmp / "images.bin"
            img.write_bytes(images.astype(np.int8).tobytes())
            cmd = f"RUN_IMAGES {img.as_posix()} {count} {flags} {res.as_posix()} {ctl.as_posix()}"
        self.p.stdin.write(cmd + "\n")
        self.p.stdin.flush()
        line = self._expect(("DONE", "ERR"), 60 + 0.05 * count)
        if line.startswith("ERR"):
            raise RuntimeError(line)
        return read_outputs(res, ctl)

    def close(self):
        try:
            self.p.stdin.write("QUIT\n")
            self.p.stdin.flush()
            self._expect(("BYE",), 10)
        except Exception:
            pass
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.log.close()


def to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    return f"/mnt/{s[0].lower()}{s[2:]}" if re.match(r"^[A-Za-z]:", s) else s


class HostBackend:
    """Runs the same demo firmware compiled for x86 (behavioural NPU model). Timings are host-clock."""
    name = "host-emulation"

    def __init__(self):
        exe = BUILD / "zedboard_demo_host"
        if not exe.is_file():
            sys.exit("host binary missing: python fpga/zedboard/sw/build_demo_firmware.py --host")
        self.exe = exe

    def run(self, images, start, count, flags, tmp: Path):
        res, ctl = tmp / "res.bin", tmp / "ctl.bin"
        if images is None:
            src = f"builtin:{start}"
        else:
            img = tmp / "images.bin"
            img.write_bytes(images.astype(np.int8).tobytes())
            src = to_wsl(img)
        args = [to_wsl(self.exe), src, str(count), str(flags), to_wsl(res), to_wsl(ctl)]
        cmd = args if sys.platform != "win32" else ["wsl", "-e", *args]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return read_outputs(res, ctl)

    def close(self):
        pass


def read_outputs(res: Path, ctl: Path):
    c = struct.unpack(CTL_FMT, ctl.read_bytes()[:64])
    status, processed, npu_rc = c[8], c[10], c[9]
    data = res.read_bytes() if res.exists() else b""
    rows = [struct.unpack(RES_FMT, data[i * RES_SIZE:(i + 1) * RES_SIZE]) for i in range(processed)]
    if status == 4:
        raise RuntimeError("Fused INT8 was requested but is unavailable on this bitstream")
    if status != 0:
        raise RuntimeError(f"firmware status={status} npu_rc={npu_rc} after {processed} image(s)")
    return rows, c


# ----------------------------------------------------------------------------- reporting
def fclk_divisors(mhz: float):
    if abs(mhz - 100.0) < 1e-6:
        return None
    best = None
    for a in range(1, 64):
        for b in range(1, 64):
            f = 1000.0 / a / b
            if f > 100.0001:
                continue
            key = (abs(f - mhz), abs(a - 5))
            if best is None or key < best[0]:
                best = (key, a, b)
    return best[1], best[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", action="store_true", help="use WSL host emulation instead of the board")
    ap.add_argument("--nets", default="mlp,cnn")
    ap.add_argument("--no-cpu-ref", action="store_true", help="skip CPU reference / bit-exact check")
    ap.add_argument("--std", action="store_true", help="NPU ABI 1.0 standard path instead of Turbo")
    ap.add_argument("--pl-mhz", type=float, default=100.0, help="runtime FCLK0 override (<=100)")
    ap.add_argument("--cnn-output", choices=["auto", "raw", "fused"], default="auto")
    ap.add_argument("--diagnostic", action="store_true", help="CNN-only tensor check and stage timings")
    ap.add_argument("--batch", type=int, default=1000)
    ap.add_argument("--xsdb", type=Path, default=DEFAULT_XSDB)
    ap.add_argument("--out", type=Path, default=None)
    sub = ap.add_subparsers(dest="mode", required=True)
    b = sub.add_parser("builtin")
    b.add_argument("--start", type=int, default=0)
    b.add_argument("--count", type=int, default=100)
    im = sub.add_parser("images")
    im.add_argument("files", nargs="+", type=Path)
    im.add_argument("--label-from-name", action="store_true", help="first digit in file name is the label")
    mn = sub.add_parser("mnist")
    mn.add_argument("--npz", default=None)
    mn.add_argument("--offset", type=int, default=0)
    mn.add_argument("--count", type=int, default=10000)
    a = ap.parse_args()

    flags = (F_MLP if "mlp" in a.nets else 0) | (F_CNN if "cnn" in a.nets else 0)
    if not flags:
        sys.exit("--nets must include mlp and/or cnn")
    if not a.no_cpu_ref:
        flags |= F_CPU
    if a.std:
        flags |= F_STD
    if a.cnn_output == "fused" and (a.std or not flags & F_CNN):
        ap.error("fused output requires the Turbo CNN path")
    if a.diagnostic and (a.std or a.nets != "cnn"):
        ap.error("--diagnostic requires --nets cnn on the Turbo path")
    flags |= {"auto": 0, "raw": 16, "fused": 32}[a.cnn_output]
    if a.diagnostic:
        flags |= 64
    if a.pl_mhz > 100.0001:
        sys.exit("--pl-mhz must be <= 100 (timing closed at 100 MHz)")
    a.batch = max(1, min(a.batch, MAX_IMAGES))

    images, labels, names = None, None, None
    if a.mode == "builtin":
        if a.start < 0 or a.count < 1 or a.start + a.count > 100:
            sys.exit("builtin range must be inside 0..99")
        total = a.count
    elif a.mode == "images":
        imgs, labels, names = [], [], []
        for f in a.files:
            imgs.append(to_int8(mnist_style(f)))
            names.append(f.name)
            m = re.search(r"\d", f.stem) if a.label_from_name else None
            labels.append(int(m.group()) if m else 0xFF)
        images = np.stack(imgs)
        total = len(imgs)
    else:
        npz = find_mnist(a.npz)
        d = np.load(npz, allow_pickle=False)
        x, y = d["x_test"][a.offset:a.offset + a.count], d["y_test"][a.offset:a.offset + a.count]
        if a.offset < 0 or a.count < 1 or len(x) != a.count:
            ap.error("MNIST range must fit the test set")
        images, labels = to_int8(x), [int(v) for v in y]
        total = len(images)
        print(f"[mnist] {npz} test[{a.offset}:{a.offset + total}]")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = a.out or (ZED / "reports" / "board_run" / f"demo_{stamp}_{'host' if a.host else 'board'}")
    out.mkdir(parents=True, exist_ok=True)
    if images is not None and a.mode == "images":
        try:
            from PIL import Image
            for n, im8 in zip(names, images):
                Image.fromarray((im8.astype(np.uint8) << 1)).resize((112, 112), Image.NEAREST).save(out / f"pre_{Path(n).stem}.png")
        except ImportError:
            pass

    divs = fclk_divisors(a.pl_mhz)
    paths = [BUILD / "zedboard_demo_host"] if a.host else [
        BUILD / "zedboard_npu_demo.elf", BUILD / "zedboard_demo_symbols.tcl",
        *((DEV / "hardware" if DEV else ZED / "reports/soc_100mhz") / ("zedboard_soc_wrapper." + ext)
          for ext in ("bit", "xsa"))]
    artifacts = {p.name: {"path": str(p.resolve()), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in paths}
    if not a.host:
        xsa = Path(artifacts["zedboard_soc_wrapper.xsa"]["path"])
        with zipfile.ZipFile(xsa) as handoff:
            artifacts["ps7_init.tcl"] = {"path": f"{xsa}!/ps7_init.tcl",
                                         "sha256": hashlib.sha256(handoff.read("ps7_init.tcl")).hexdigest()}
    (out / "artifacts.json").write_text(json.dumps(artifacts, indent=2), encoding="utf-8")
    run_config = None
    backend = HostBackend() if a.host else XsdbBackend(a.xsdb, divs, out / "xsdb_demo.log")
    rows = []
    t0 = time.time()
    try:
        with tempfile.TemporaryDirectory(dir=out) as td:
            tmp = Path(td)
            for s in range(0, total, a.batch):
                n = min(a.batch, total - s)
                if images is None:
                    r, ctl = backend.run(None, a.start + s, n, flags, tmp)
                else:
                    r, ctl = backend.run(images[s:s + n], 0, n, flags, tmp)
                if len(r) != n: raise RuntimeError(f"Firmware returned {len(r)} of {n} images")
                if (a.cnn_output != "auto" or a.diagnostic) and ctl[1] < 0x10001:
                    raise RuntimeError("This firmware does not support explicit CNN modes")
                config = (ctl[11], ctl[14], bool(ctl[15]) if ctl[1] >= 0x10001 else False)
                if run_config is not None and config != run_config:
                    raise RuntimeError("Firmware mode, DMA options or PL clock changed between batches")
                run_config = config
                if a.cnn_output != "auto" and config[2] != (a.cnn_output == "fused"):
                    raise RuntimeError("Firmware selected an unexpected CNN output layout")
                rows.extend(r)
                print(f"  {len(rows)}/{total} images done")
    finally:
        backend.close()
    wall = time.time() - t0

    # ---- report
    if labels is not None:
        rows = [(labels[i],) + tuple(r[1:]) for i, r in enumerate(rows)]
    pl_mhz = 1000.0 / divs[0] / divs[1] if divs else 100.0
    lines = ["idx,name,label,mlp_npu,cnn_npu,mlp_cpu,cnn_cpu,mlp_bitexact,cnn_bitexact,"
             "mlp_npu_us,cnn_npu_us,mlp_cpu_us,cnn_cpu_us,mlp_pl_cyc,cnn_pl_cyc"]
    for i, r in enumerate(rows):
        nm = names[i] if names else ""
        lines.append(",".join(map(str, [i, nm, r[0], r[1], r[2], r[3], r[4], int(bool(r[5] & 1)), int(bool(r[5] & 2)),
                                        f"{r[6] / TICKS_PER_US:.1f}", f"{r[7] / TICKS_PER_US:.1f}",
                                        f"{r[8] / TICKS_PER_US:.1f}", f"{r[9] / TICKS_PER_US:.1f}", r[10], r[11]])))
    (out / "results.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def net_summary(tag, pred_i, cpu_i, match_bit, npu_t, cpu_t, cyc_i, ran_bit):
        rr = [r for r in rows if r[5] & ran_bit]
        if not rr:
            return None
        lab = [r for r in rr if r[0] != 0xFF]
        sm = {
            "images": len(rr),
            "accuracy": (sum(r[pred_i] == r[0] for r in lab) / len(lab)) if lab else None,
            "correct": sum(r[pred_i] == r[0] for r in lab) if lab else None,
            "bit_exact_vs_cpu": sum(bool(r[5] & match_bit) for r in rr) if flags & F_CPU else None,
            "avg_npu_path_us": sum(r[npu_t] for r in rr) / len(rr) / TICKS_PER_US,
            "avg_cpu_us": (sum(r[cpu_t] for r in rr) / len(rr) / TICKS_PER_US) if flags & F_CPU else None,
            "avg_pl_cycles": sum(r[cyc_i] for r in rr) / len(rr),
        }
        sm["avg_pl_us"] = sm["avg_pl_cycles"] / pl_mhz
        if sm["avg_cpu_us"]:
            sm["speedup_end_to_end"] = sm["avg_cpu_us"] / sm["avg_npu_path_us"]
        return tag, sm

    summary = {"backend": backend.name, "mode": a.mode, "images": len(rows), "flags": flags,
               "npu_path": "std" if a.std else "turbo", "pl_clock_mhz": pl_mhz, "wall_s": round(wall, 2),
               "timing_note": None if not a.host else "host emulation: times are PC clock, not board"}
    summary.update(cnn_output="fused" if run_config[2] else "raw", dma_opts=run_config[1],
                   configured_pl_hz=run_config[0], batch=a.batch, diagnostic=a.diagnostic,
                   offset=getattr(a, "offset", getattr(a, "start", 0)),
                   image_sha256=hashlib.sha256(images.tobytes()).hexdigest() if images is not None else None)
    if a.diagnostic:
        fields = ["pack_ticks", "conv_ticks", "pool_and_fc_pack_ticks", "fc_ticks",
                  "copied_c_bytes", "tensor_mismatches"]
        diag_lines = [",".join(["idx"] + fields)] + [
            ",".join(map(str, [idx, *row[12:18]])) for idx, row in enumerate(rows)]
        (out / "diagnostics.csv").write_text("\n".join(diag_lines) + "\n", encoding="utf-8")
        summary["tensor_mismatches"] = sum(row[17] for row in rows)
    for item in (net_summary("mlp", 1, 3, 1, 6, 8, 10, 0x100), net_summary("cnn", 2, 4, 2, 7, 9, 11, 0x200)):
        if item:
            summary[item[0]] = item[1]
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if len(rows) <= 30:
        print("\n  #  name                 label | MLP  CNN | bit-exact | NPU-path us (MLP/CNN) | CPU us (MLP/CNN)")
        for i, r in enumerate(rows):
            nm = (names[i] if names else f"img{i}")[:20]
            lab = "-" if r[0] == 0xFF else r[0]
            pm = r[1] if r[1] != 0xFF else "-"
            pc = r[2] if r[2] != 0xFF else "-"
            be = ("Y" if r[5] & 1 else "N") + "/" + ("Y" if r[5] & 2 else "N") if flags & F_CPU else "-"
            print(f"{i:3d}  {nm:20s} {lab!s:>5} | {pm!s:>3}  {pc!s:>3} | {be:>9} | "
                  f"{r[6] / TICKS_PER_US:9.1f} / {r[7] / TICKS_PER_US:9.1f} | "
                  f"{r[8] / TICKS_PER_US:7.1f} / {r[9] / TICKS_PER_US:7.1f}")
    print("\n======================== SUMMARY ========================")
    print(f" backend={summary['backend']}  images={len(rows)}  path={summary['npu_path']}  PL={pl_mhz:.3f} MHz")
    for k in ("mlp", "cnn"):
        if k in summary:
            s = summary[k]
            acc = f"{s['correct']}/{s['images']} ({100 * s['accuracy']:.2f}%)" if s["accuracy"] is not None else "n/a"
            be = f"{s['bit_exact_vs_cpu']}/{s['images']}" if s["bit_exact_vs_cpu"] is not None else "n/a"
            sp = f"{s['speedup_end_to_end']:.2f}x" if s.get("speedup_end_to_end") else "n/a"
            print(f" {k.upper()}: accuracy {acc} | bit-exact vs CPU {be} | NPU path {s['avg_npu_path_us']:.1f} us"
                  f" (PL {s['avg_pl_cycles']:.0f} cyc = {s['avg_pl_us']:.1f} us) | CPU {s['avg_cpu_us'] or 0:.1f} us | speedup {sp}")
    if a.host:
        print(" NOTE: host emulation - timings are PC clock, not ZedBoard.")
    print(f" results: {out}")
    bad = bool(summary.get("tensor_mismatches")) or any(k in summary and summary[k]["bit_exact_vs_cpu"] not in (None, summary[k]["images"]) for k in ("mlp", "cnn"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        msg = str(e)
        print(f"\nERROR: {msg}", file=sys.stderr)
        if "no targets" in msg or "connect" in msg:
            print("Hint: board not visible on JTAG - check J17 cable, SW8 power, JP7..JP11 = GND, "
                  "close Vivado Hardware Manager. Run scripts\\bringup.cmd -PreflightOnly.", file=sys.stderr)
        sys.exit(3)
