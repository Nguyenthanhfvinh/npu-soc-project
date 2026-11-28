"""Extract Ubuntu Jammy runtime libraries locally for the pinned OpenROAD binary.

Packages are fetched from Ubuntu's official archive. No dpkg install, sudo,
shell startup modification, or system-library replacement is performed.
"""
import hashlib
import json
import lzma
from pathlib import Path
import subprocess
import urllib.request

HERE = Path(__file__).resolve().parents[1]
DEST = HERE / "toolchain/runtime"
ARCHIVE = "https://archive.ubuntu.com/ubuntu/"
DISTRO = "jammy"


def fetch(url, path):
    if not path.exists():
        with urllib.request.urlopen(url, timeout=120) as response:
            path.write_bytes(response.read())
    return path.read_bytes()


def main(requested=None):
    DEST.mkdir(parents=True, exist_ok=True)
    packages = {}
    for component in ("main", "universe"):
        url = ARCHIVE + "dists/" + DISTRO + "/" + component + "/binary-amd64/Packages.xz"
        data = lzma.decompress(fetch(url, DEST / (component + "_Packages.xz"))).decode()
        for block in data.split("\n\n"):
            row = {}
            for line in block.splitlines():
                if line and not line[0].isspace() and ": " in line:
                    key, value = line.split(": ", 1)
                    row[key] = value
            if "Package" in row:
                packages[row["Package"]] = row
    pending = list(requested) if requested is not None else ["tcl-tclreadline", "libpython3.10", "libqt5charts5", "libqt5widgets5", "libqt5gui5", "libqt5core5a"]
    seen = set()
    records = []
    while pending:
        name = pending.pop(0)
        if name in seen:
            continue
        seen.add(name)
        installed = subprocess.run(["dpkg-query", "-W", "-f=${Status}", name], capture_output=True, text=True)
        if installed.returncode == 0 and installed.stdout == "install ok installed":
            continue
        row = packages.get(name)
        if row is None:
            raise RuntimeError("Missing runtime package metadata: " + name)
        path = DEST / Path(row["Filename"]).name
        data = fetch(ARCHIVE + row["Filename"], path)
        digest = hashlib.sha256(data).hexdigest()
        if digest != row["SHA256"]:
            raise RuntimeError("Ubuntu package hash mismatch: " + name)
        subprocess.run(["dpkg-deb", "-x", str(path), str(DEST / "root")], check=True)
        records.append({"package": name, "version": row["Version"], "url": ARCHIVE + row["Filename"], "sha256": digest})
        print("Extracted", name, flush=True)
        for group in (row.get("Pre-Depends", "") + "," + row.get("Depends", "")).split(","):
            alternatives = group.strip().split(" | ")
            names = [x.split()[0].split(":")[0] for x in alternatives if x.strip()]
            if names:
                selected = next((x for x in names if x in packages), None)
                if selected:
                    pending.append(selected)
    (DEST / "provenance.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
