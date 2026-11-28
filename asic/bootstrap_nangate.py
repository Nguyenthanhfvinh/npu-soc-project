"""Fetch a pinned educational Nangate45 platform; no global installation."""
import hashlib
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
REVISION = "7bf5a814e47c54ec6c64692b464d398184d99891"
BASE = "https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/"
FILES = [
    "lib/NangateOpenCellLibrary_typical.lib",
    "lef/NangateOpenCellLibrary.tech.lef",
    "lef/NangateOpenCellLibrary.macro.mod.lef",
    "LICENSE",
    "setRC.tcl",
]


def main():
    dest = HERE / "platform/nangate45"
    rows = {}
    for name in FILES:
        target = dest / name
        url = BASE + REVISION + "/flow/platforms/nangate45/" + name
        req = urllib.request.Request(url, headers={"User-Agent": "npu-asic-bringup"})
        with urllib.request.urlopen(req, timeout=90) as response:
            data = response.read()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        rows[name] = {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        print("Downloaded", name, len(data), flush=True)
    (dest / "provenance.json").write_text(json.dumps({
        "upstream_revision": REVISION,
        "scope": "Educational Nangate45 baseline; no foundry tapeout qualification",
        "files": rows,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
