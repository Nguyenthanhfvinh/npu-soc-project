"""Fetch the pinned educational Nangate45 DRC/LVS decks for inspection/use."""
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error

HERE = Path(__file__).resolve().parents[1]
BASE = "https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45/"
dest = HERE / "toolchain/layout_assets/platforms/nangate45"
rows = {}
for name in ["drc/FreePDK45.lydrc", "lvs/FreePDK45.lylvs", "cdl/NangateOpenCellLibrary.cdl"]:
    path = dest / name
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(BASE + name, timeout=120) as response:
            data = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        rows[name] = {"url": BASE + name, "status": "UPSTREAM_FILE_ABSENT", "http_status": 404}
        print(name, "UPSTREAM_FILE_ABSENT", flush=True)
        continue
    path.write_bytes(data)
    rows[name] = {"url": BASE + name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    print(name, len(data), flush=True)
(dest / "checks_provenance.json").write_text(json.dumps(rows, indent=2) + "\n")
