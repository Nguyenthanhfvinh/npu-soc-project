"""ZedBoard NPU web demo: draw a digit in the browser, run it on the board over JTAG.

  python fpga/zedboard/sw/demo/zedboard_web.py            # program board, serve http://127.0.0.1:8000
  python fpga/zedboard/sw/demo/zedboard_web.py --host     # no board: WSL host emulation
  options: --port 8000  --pl-mhz 50  --std  --no-browser  --xsdb <path>

The board is programmed once at start-up (same firmware/server as zedboard_demo.py). Each drawing is
preprocessed MNIST-style on the PC, sent as one RUN_IMAGES request, and the per-image result
(prediction, logits, NPU/CPU time, PL cycles, bit-exact flag) is returned as JSON. Every drawing is
logged to reports/board_run/web_<time>_<board|host>/ (PNG + results.jsonl).
Binds to 127.0.0.1 only.
"""
import argparse
import base64
import io
import json
import sys
import tempfile
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zedboard_demo as zd  # noqa: E402

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is required:  python -m pip install pillow")

INDEX = Path(__file__).resolve().parent / "web" / "index.html"
MAX_BODY = 4 * 1024 * 1024


class Engine:
    def __init__(self, a):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.out = zd.ZED / "reports" / "board_run" / f"web_{stamp}_{'host' if a.host else 'board'}"
        self.out.mkdir(parents=True, exist_ok=True)
        self.divs = zd.fclk_divisors(a.pl_mhz)
        self.pl_mhz = 1000.0 / self.divs[0] / self.divs[1] if self.divs else 100.0
        self.flags = zd.F_MLP | zd.F_CNN | zd.F_CPU | (zd.F_STD if a.std else 0)
        self.path = "std" if a.std else "turbo"
        self.lock = threading.Lock()
        self.count = 0
        self.tmp = Path(tempfile.mkdtemp(dir=self.out))
        self.backend = zd.HostBackend() if a.host else zd.XsdbBackend(a.xsdb, self.divs, self.out / "xsdb_demo.log")
        self.log = open(self.out / "results.jsonl", "a", encoding="utf-8")

    def info(self):
        return {"backend": self.backend.name, "pl_mhz": self.pl_mhz, "path": self.path,
                "count": self.count, "log_dir": str(self.out)}

    def infer(self, png: bytes, label):
        src = self.tmp / "in.png"
        # composite onto black so transparent canvas pixels are background
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
        Image.alpha_composite(bg, im).convert("L").save(src)
        try:
            img28 = zd.mnist_style(src)
        except ValueError:
            raise ValueError("khung vẽ trống, hãy vẽ một chữ số") from None
        x = zd.to_int8(img28)[None]
        with self.lock:
            t0 = time.perf_counter()
            rows, _ = self.backend.run(x, 0, 1, self.flags, self.tmp)
            rt_ms = (time.perf_counter() - t0) * 1000.0
            self.count += 1
            n = self.count
        r = rows[0]
        tk = zd.TICKS_PER_US

        def net(pred_i, cpu_i, match_bit, npu_t, cpu_t, cyc_i, lo):
            npu_us, cpu_us = r[npu_t] / tk, r[cpu_t] / tk
            return {"pred": r[pred_i], "cpu_pred": r[cpu_i], "bit_exact": bool(r[5] & match_bit),
                    "npu_us": round(npu_us, 1), "cpu_us": round(cpu_us, 1), "pl_cycles": r[cyc_i],
                    "pl_us": round(r[cyc_i] / self.pl_mhz, 1),
                    "speedup": round(cpu_us / npu_us, 2) if npu_us else None,
                    "logits": list(r[12 + lo:22 + lo])}

        res = {"n": n, "label": label, "roundtrip_ms": round(rt_ms, 1),
               "mlp": net(1, 3, 1, 6, 8, 10, 0), "cnn": net(2, 4, 2, 7, 9, 11, 10),
               "pre_png": base64.b64encode(_png28(img28)).decode()}
        src.replace(self.out / f"{n:04d}_drawn.png")
        Image.fromarray(img28).save(self.out / f"{n:04d}_pre28.png")
        self.log.write(json.dumps({k: v for k, v in res.items() if k != "pre_png"}) + "\n")
        self.log.flush()
        return res

    def close(self):
        self.backend.close()
        self.log.close()


def _png28(img28):
    b = io.BytesIO()
    Image.fromarray(img28).resize((140, 140), Image.NEAREST).save(b, "PNG")
    return b.getvalue()


def make_handler(engine):
    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body, ctype="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/status":
                self._send(200, engine.info())
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/infer":
                return self._send(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length", 0))
            if n <= 0 or n > MAX_BODY:
                return self._send(413, {"error": "bad size"})
            try:
                req = json.loads(self.rfile.read(n))
                data = req["image"].split(",", 1)[-1]
                label = req.get("label")
                label = int(label) if label not in (None, "") else None
                self._send(200, engine.infer(base64.b64decode(data), label))
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except RuntimeError as e:
                self._send(500, {"error": f"board: {e}"})
            except Exception as e:  # noqa: BLE001
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", action="store_true", help="WSL host emulation instead of the board")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--pl-mhz", type=float, default=100.0)
    ap.add_argument("--std", action="store_true", help="NPU ABI 1.0 standard path instead of Turbo")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--xsdb", type=Path, default=zd.DEFAULT_XSDB)
    a = ap.parse_args()
    if a.pl_mhz > 100.0001:
        sys.exit("--pl-mhz must be <= 100")

    print("[web] starting backend (programming the board takes ~15 s)...", flush=True)
    engine = Engine(a)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(engine))
    url = f"http://127.0.0.1:{a.port}/"
    print(f"[web] READY {url}  backend={engine.backend.name}  PL={engine.pl_mhz:.3f} MHz  logs={engine.out}", flush=True)
    print("[web] Ctrl+C to stop", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        engine.close()
        print(f"[web] stopped, {engine.count} drawing(s) logged in {engine.out}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        print("Hint: check J17 cable / SW8 power, close Vivado HW Manager and other demo/bring-up sessions.",
              file=sys.stderr)
        sys.exit(3)
