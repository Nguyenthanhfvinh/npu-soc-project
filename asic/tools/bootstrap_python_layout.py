"""Extract the official KLayout Python wheel locally for headless stream-out."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parents[1]
dest = HERE / "toolchain/python_layout"
dest.mkdir(parents=True, exist_ok=True)
with urllib.request.urlopen("https://pypi.org/pypi/klayout/json", timeout=90) as response:
    metadata = json.load(response)
tag = "cp" + str(sys.version_info.major) + str(sys.version_info.minor)
matches = [row for row in metadata["urls"] if tag + "-" in row["filename"]
           and "manylinux" in row["filename"] and "x86_64" in row["filename"]]
if not matches:
    raise RuntimeError("No compatible official wheel for " + tag + ": " + str([r["filename"] for r in metadata["urls"]]))
row = matches[0]
with urllib.request.urlopen(row["url"], timeout=180) as response:
    data = response.read()
digest = hashlib.sha256(data).hexdigest()
if digest != row["digests"]["sha256"]:
    raise RuntimeError("PyPI wheel hash mismatch")
wheel = dest / row["filename"]
wheel.write_bytes(data)
with zipfile.ZipFile(wheel) as archive:
    archive.extractall(dest)
sys.path.insert(0, str(dest))
import klayout.db as db
print("KLayout Python", metadata["info"]["version"], "Technology", hasattr(db, "Technology"), flush=True)
(dest / "provenance.json").write_text(json.dumps({"version": metadata["info"]["version"],
    "url": row["url"], "sha256": digest, "filename": row["filename"]}, indent=2) + "\n")
