#!/usr/bin/env python3
"""Map FreePDK45 antenna markers (KLayout .lyrdb) to nets of the routed DEF by wire coordinates."""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
lyrdb = (ROOT / "asic/reports/npu_asic_drc_flat.lyrdb").read_text(encoding="utf-8", errors="replace")
markers = []
for item in re.findall(r"<item>.*?</item>", lyrdb, re.S):
    cat = re.search(r"<category>'?([^<']+)'?</category>", item).group(1)
    poly = re.search(r"polygon: \(([^)]*)\)", item).group(1)
    pts = [tuple(round(float(v) * 2000) for v in p.split(",")) for p in poly.split(";")]
    layer = "metal" + re.search(r"METAL(\d+)", cat).group(1)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    markers.append(dict(category=cat, layer=layer, box=(min(xs), min(ys), max(xs), max(ys)), hits=collections.Counter()))

net = None
in_nets = False
point = re.compile(r"\(\s*(\S+)\s+(\S+)(?:\s+\S+)?\s*\)")
with (ROOT / "asic/build/routed.def").open() as f:
    for line in f:
        if line.startswith("NETS "):
            in_nets = True
            continue
        if line.startswith("END NETS"):
            break
        if not in_nets:
            continue
        s = line.strip()
        if s.startswith("- "):
            net = s.split()[1]
        m = re.search(r"(?:ROUTED|NEW)\s+(metal\d+)\s+(.*)", s)
        if not m:
            continue
        layer = m.group(1)
        prev = None
        segs = []
        for x, y in point.findall(m.group(2)):
            if prev is None:
                cur = (int(x), int(y))
            else:
                cur = (prev[0] if x == "*" else int(x), prev[1] if y == "*" else int(y))
                segs.append((prev, cur))
            prev = cur
        for a, b in segs:
            x0, x1 = sorted((a[0], b[0]))
            y0, y1 = sorted((a[1], b[1]))
            for mk in markers:
                if mk["layer"] != layer:
                    continue
                bx0, by0, bx1, by1 = mk["box"]
                # wire centre line lies inside the marker box and overlaps it
                if x0 >= bx0 - 200 and x1 <= bx1 + 200 and y0 >= by0 - 200 and y1 <= by1 + 200:
                    mk["hits"][net] += max(x1 - x0, y1 - y0)

out = []
for mk in markers:
    best = mk["hits"].most_common(3)
    out.append(dict(category=mk["category"], box_dbu=mk["box"], nets=best))
    print(mk["category"], mk["box"], best)
Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n") if len(sys.argv) > 1 else None
