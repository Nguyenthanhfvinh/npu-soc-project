"""Extract a pinned upstream OpenROAD release locally, without sudo/install."""
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

HERE = Path(__file__).resolve().parents[1]
URL = "https://github.com/Precision-Innovations/OpenROAD/releases/download/2024-12-14/openroad_2.0-17598-ga008522d8_amd64-ubuntu-22.04.deb"
EXPECTED_SHA256 = "40ed178396b0276a5d5dfbbe695c9de9aac9088157a6655be02b39a0cef07207"
dest = HERE / "toolchain"
dest.mkdir(exist_ok=True)
package = dest / URL.rsplit("/", 1)[1]
if not package.exists():
    req = urllib.request.Request(URL, headers={"User-Agent": "npu-asic-bringup"})
    with urllib.request.urlopen(req, timeout=180) as response, package.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
if hashlib.sha256(package.read_bytes()).hexdigest() != EXPECTED_SHA256:
    raise RuntimeError("Pinned OpenROAD package SHA-256 mismatch")
subprocess.run(["dpkg-deb", "-x", str(package), str(dest / "openroad")], check=True)
binary = dest / "openroad/usr/bin/openroad"
result = subprocess.run([str(binary), "-version"], capture_output=True, text=True)
record = {"url": URL, "package_sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
          "version_returncode": result.returncode, "version": result.stdout, "stderr": result.stderr}
(dest / "openroad_provenance.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record), flush=True)
