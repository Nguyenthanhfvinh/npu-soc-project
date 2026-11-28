"""Fetch layout stream-out tool/assets in a separate local runtime tree."""
import hashlib
import json
from pathlib import Path
import urllib.request
import bootstrap_runtime

HERE = Path(__file__).resolve().parents[1]
REVISION = "7bf5a814e47c54ec6c64692b464d398184d99891"
bootstrap_runtime.DEST = HERE / "toolchain/layout_native"
bootstrap_runtime.DISTRO = "resolute"
bootstrap_runtime.main(["klayout"])
base = "https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/" + REVISION + "/flow/"
files = ["platforms/nangate45/gds/NangateOpenCellLibrary.gds",
         "platforms/nangate45/FreePDK45.lyt", "platforms/nangate45/FreePDK45.lyp",
         "util/def2stream.py"]
dest = HERE / "toolchain/layout_assets"
rows = {}
for name in files:
    target = dest / name
    target.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(base + name, headers={"User-Agent": "npu-asic-bringup"})
    with urllib.request.urlopen(req, timeout=120) as response:
        data = response.read()
    target.write_bytes(data)
    rows[name] = {"url": base + name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    print("Downloaded", name, len(data), flush=True)
(dest / "provenance.json").write_text(json.dumps(rows, indent=2) + "\n")
