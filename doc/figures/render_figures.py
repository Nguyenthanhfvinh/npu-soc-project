#!/usr/bin/env python3
"""Render the spec figures in this folder.

  *.drawio -> <name>.svg + <name>.png (@2x)  with the draw.io desktop CLI
  *.json5  -> <name>.svg                     with wavedrom-cli 3.2.0
              <name>.png (@2x)               headless Edge/Chrome screenshot of that SVG

Tools (override with environment variables):
  DRAWIO        draw.io desktop executable
  WAVEDROM_CLI  path of wavedrom-cli.js (default: npm/npx cache, else `npx -y wavedrom-cli@3.2.0`)
  BROWSER       Edge or Chrome executable for SVG -> PNG
Usage: python render_figures.py [file ...]      (default: every .drawio and .json5 here)
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAVEDROM_VERSION = "3.2.0"


def first_existing(candidates):
    for c in candidates:
        if c and (Path(c).is_file() or shutil.which(c)):
            return c
    return None


def drawio_exe():
    exe = first_existing([os.environ.get("DRAWIO"), r"C:\Program Files\draw.io\draw.io.exe",
                          "/Applications/draw.io.app/Contents/MacOS/draw.io", "drawio", "draw.io"])
    if not exe:
        sys.exit("draw.io desktop not found (set DRAWIO)")
    return exe


def wavedrom_cmd():
    env = os.environ.get("WAVEDROM_CLI")
    if env:
        return ["node", env]
    caches = [os.path.expandvars(r"%LOCALAPPDATA%\npm-cache\_npx"), os.path.expanduser("~/.npm/_npx")]
    for cache in caches:
        for js in sorted(glob.glob(os.path.join(cache, "*", "node_modules", "wavedrom-cli", "wavedrom-cli.js"))):
            pkg = Path(js).with_name("package.json").read_text(encoding="utf-8")
            if f'"version": "{WAVEDROM_VERSION}"' in pkg:
                return ["node", js]
    return ["npx", "-y", f"wavedrom-cli@{WAVEDROM_VERSION}"]


def browser_exe():
    exe = first_existing([os.environ.get("BROWSER"),
                          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                          r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                          "google-chrome", "chromium", "msedge"])
    if not exe:
        sys.exit("Edge/Chrome not found (set BROWSER)")
    return exe


def render_drawio(src: Path):
    exe = drawio_exe()
    for fmt, extra in (("svg", []), ("png", ["--scale", "2", "--border", "8"])):
        out = src.with_suffix("." + fmt)
        subprocess.run([exe, "--export", "--format", fmt, *extra, "--output", str(out), str(src)],
                       check=True, capture_output=True, timeout=300)
        print(f"{src.name} -> {out.name}")


def svg_size(svg: Path):
    head = svg.read_text(encoding="utf-8")[:4000]
    m = re.search(r'viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)"', head)
    w = re.search(r'\bwidth="([\d.]+)', head)
    h = re.search(r'\bheight="([\d.]+)', head)
    if w and h:
        return float(w.group(1)), float(h.group(1))
    return float(m.group(1)), float(m.group(2))


def render_wave(src: Path):
    svg = src.with_suffix(".svg")
    png = src.with_suffix(".png")
    subprocess.run(wavedrom_cmd() + ["-i", str(src), "-s", str(svg)], check=True, timeout=600,
                   shell=(os.name == "nt" and wavedrom_cmd()[0] == "npx"))
    text = svg.read_text(encoding="utf-8")
    if not text.lstrip().startswith("<!--"):
        svg.write_text(f"<!-- WaveDrom render of {src.name} -->\n" + text, encoding="utf-8")
    w, h = svg_size(svg)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(f'<html><body style="margin:0;background:#fff">'
                        f'<img src="{svg.as_uri()}" width="{w}" height="{h}"></body></html>', encoding="utf-8")
        shot = Path(tmp) / "shot.png"
        subprocess.run([browser_exe(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=2", f"--window-size={int(w) + 8},{int(h) + 8}",
                        f"--user-data-dir={Path(tmp) / 'profile'}", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=120)
        shutil.copyfile(shot, png)
    print(f"{src.name} -> {svg.name}, {png.name}")


def main():
    files = [Path(a).resolve() for a in sys.argv[1:]] or sorted(HERE.glob("*.drawio")) + sorted(HERE.glob("*.json5"))
    for f in files:
        render_drawio(f) if f.suffix == ".drawio" else render_wave(f)


if __name__ == "__main__":
    main()
