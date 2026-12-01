"""Check the retained D2 records against this checkout and report paired PL cycles."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys


PACKAGE = Path(__file__).resolve().parents[2]
ROOT = PACKAGE.parents[1]
sys.path.insert(0, str(PACKAGE / "raw_baseline"))
import build


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_chain(old, gold, manifest_sha, model_sha):
    folder = old / "chain-on"
    record = read_json(folder / "chain.json")
    require(record["manifest_sha256"] == manifest_sha and record["model_sha256"] == model_sha,
            "chain input identity")
    require(digest(folder / "obj/vgu_layer_tb") == record["simulator_sha256"], "chain simulator")
    require((record["status"], record["dma_options"], record["diagnostic_images"],
             record["jobs_per_mode"]) == ("PASS", "on", 100, 500), "chain completion")
    names = {name[len("diagnostic."):-4] for name in gold["files"]
             if name.startswith("diagnostic.")} - {"input", "labels"}
    for mode, boundaries in record["boundaries"].items():
        expected = names if mode == "raw" else {name for name in names
                                                if not re.fullmatch(r"conv[1-4]\.acc", name)}
        require(set(boundaries) == expected, f"{mode} boundary inventory")
        for name, meta in boundaries.items():
            frozen = gold["files"][f"diagnostic.{name}.bin"]
            require(all(meta[k] == frozen[k] for k in ("bytes", "sha256")), f"{mode}/{name}")
        print(f"chain {mode}: {len(boundaries)} boundary digests match")
    require(set(record["boundaries"]) == {"raw", "vgu"}, "chain dispatches")
    for layer in ("conv1", "conv2", "conv3", "conv4", "fc10"):
        log = (folder / layer / "sim.log").read_text(encoding="utf-8")
        require("PASS vgu_layer_tb: 200 jobs," in log, layer)
        jobs = re.findall(r"\[LAYER (\w+)\s*\] DONE .*?ext=(0x[\da-fA-F]+)", log)
        expected_jobs = {f"{mode}_{i:03}": 108 if mode == "vgu" and layer != "fc10" else 12
                         for mode in ("vgu", "raw") for i in range(100)}
        require(len(jobs) == 200 and {k: int(v, 16) for k, v in jobs} == expected_jobs, layer)


def check_firmware(old, gold, model_sha):
    firmware = read_json(old / "fw-host/build.json")
    host = read_json(old / "fw-vgu-on/summary.json")
    require((host["mode"], host["backend"], host["dma_policy"], host["result"]) ==
            ("vgu", "host", "on", "PASS"), "firmware run policy")
    for k in ("model_sha256", "executable_sha256", "firmware_sha256"):
        require(firmware[k] == host[k], k)
    require(firmware["model_sha256"] == model_sha, "firmware model")
    require(firmware["firmware_sha256"] == build.source_digest(
        [build.HERE / "baseline.c", *build.FIRMWARE_SOURCES]), "firmware sources")
    require(all(digest(old / run / firmware["executable"]) == firmware["executable_sha256"]
                for run in ("fw-host", "fw-vgu-on")), "firmware executable")
    require(host["inputs"]["diagnostic.input.bin"] == gold["files"]["diagnostic.input.bin"]["sha256"],
            "firmware diagnostic input")


def check_layers(old, manifest_sha, model_sha):
    records = {}
    for name, simulator, raw_count in (("v100-off", "verilator", 100), ("v100-on", "verilator", 100),
                                       ("q100-on", "questa", 10)):
        folder = old / name
        data = read_json(folder / "layer_cosim.json")
        require((data["status"], data["dma_options"], data["simulator"], data["stall"]) ==
                ("PASS", name.split("-")[1], simulator, False), name)
        require(data["reference_manifest_sha256"] == manifest_sha and data["model_sha256"] == model_sha,
                f"{name} inputs")
        require(data["images"] == list(range(100)) and data["raw_images"] == list(range(raw_count)),
                f"{name} images")
        require(all(digest(ROOT / p) == sha for p, sha in data["sources_sha256"].items()),
                f"{name} sources")
        require(all(r["pass"] for r in data["results"]) and len(data["results"]) == 500 + 4 * raw_count,
                f"{name} job count or parity")
        records[name] = data
    off, on = records["v100-off"], records["v100-on"]
    fields = ("name", "image", "layer", "mode", "m", "n", "k", "span_bytes", "span_sha256")
    groups = defaultdict(list)
    for a, b in zip(off["results"], on["results"], strict=True):
        require(all(a[key] == b[key] for key in fields), a["name"])
        groups[a["layer"], a["mode"]].append((a["total"], b["total"]))
    for setting, record in (("off", off), ("on", on)):
        folder = old / f"v100-{setting}"
        log = (folder / "sim.log").read_text(encoding="utf-8")
        lines = re.findall(r"\[LAYER (\w+)\s*\] DONE .*?ext=(0x[0-9a-f]+).*?total=(\d+) cyc", log)
        for row, (name, ext, cycles) in zip(record["results"], lines, strict=True):
            bits = (0x60 if row["mode"] == "vgu" else 0) | (0xc if setting == "on" else 0)
            require((name, int(ext, 16), int(cycles)) == (row["name"], bits, row["total"]), name)
    off_jobs, on_jobs = [(old / f"v100-{s}/jobs.txt").read_text(encoding="utf-8").splitlines()
                         for s in ("off", "on")]
    for row, off_job, on_job in zip(off["results"], off_jobs, on_jobs, strict=True):
        a, b = off_job.split(), on_job.split()
        require(a[:4] == b[:4] and a[5:7] == b[5:7] and a[0] == row["name"], row["name"])
        for i in (7, 8):
            require(digest(Path(a[i])) == digest(Path(b[i])), f"{a[0]} input {i}")
    for key, samples in groups.items():
        require(len(samples) == 100 and len(set(samples)) == 1, f"{key} count or cycle variation")
        print(*key, *samples[0])
    for mode in ("raw", "vgu"):
        samples = [v[0] for (layer, m), v in groups.items() if m == mode or layer == "fc10"]
        before, after = map(sum, zip(*samples))
        print(f"{mode} cycles/image {before} -> {after} ({100*(before-after)/before:.2f}% reduction)")


def main(old):
    frozen = PACKAGE / "reports/goldens.json"
    manifest_sha, model_sha = digest(frozen), digest(PACKAGE / "artifacts/int8.npz")
    gold = read_json(frozen)
    require(digest(old / "ref/manifest.json") == manifest_sha, "reference manifest")
    for name, meta in gold["files"].items():
        if name.startswith("diagnostic."):
            require(digest(old / "ref" / name) == meta["sha256"], name)
    status = (old / "status.txt").read_text(encoding="utf-8").splitlines()
    for name in ("chain", "q100", "v100on", "v100off"):
        require(f"{name} rc=0" in status, name)
    check_chain(old, gold, manifest_sha, model_sha)
    check_firmware(old, gold, model_sha)
    check_layers(old, manifest_sha, model_sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="original Windows D2 scratch directory")
    main(parser.parse_args().old)
