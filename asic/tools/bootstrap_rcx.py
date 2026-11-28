"""Download the RC extraction rules of the pinned Nangate45 platform."""
import hashlib
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45/rcx_patterns.rules"
target = HERE / "platform/nangate45/rcx_patterns.rules"
with urllib.request.urlopen(URL, timeout=120) as response:
    data = response.read()
target.write_bytes(data)
record = {"url": URL, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
(HERE / "reports/rcx_rules_provenance.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record))
