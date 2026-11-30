"""Cross-check the issue #8 firmware host emulation against the RTL layer co-simulation.

Inputs are fresh output directories of:
  layer_cosim.py                   RTL spans per image and layer (jobs/*.out, layer_cosim.json)
  raw_baseline/build.py host       firmware build record (build.json: per-layer job allocation)
  raw_baseline/run.py --mode vgu   firmware diagnostic parity record (summary.json)

Checks:
  1. Each firmware job (M, N, K, mode bits, A/B byte counts, C span) equals the job the RTL ran.
  2. For each VGU layer, the RTL packed spans of the diagnostic images, concatenated in image order,
     have the same length and SHA-256 as the packed spans the firmware emulation recorded.
Usage: python -B compare_firmware.py <cosim dir> <fw build dir> <fw vgu run dir> <out.json>
"""
import hashlib
import json
import sys
from pathlib import Path


def main(cosim, build, run, out):
    cos = json.loads((cosim / "layer_cosim.json").read_text())
    fw_build = json.loads((build / "build.json").read_text())
    fw_run = json.loads((run / "summary.json").read_text())
    jobs = {(r["image"], r["layer"], r["mode"]): r for r in cos["results"]}
    images = cos["images"]
    checks, ok = [], True
    observed_ext = fw_run["passes"]["diagnostic"]["job_ext_ctrl"]
    for index, alloc in enumerate(fw_build["allocation"]):
        layer = alloc["layer"]
        vgu = alloc["post"].startswith("vgu")
        mode = "vgu" if vgu else "raw"
        row = jobs[(images[0], layer, mode)]
        cosim_job = next(l for l in (cosim / "jobs.txt").read_text().splitlines() if l.split()[0] == row["name"])
        f = cosim_job.split()
        got = {"M": int(f[1]), "N": int(f[2]), "K": int(f[3]), "mode_bits": int(f[4], 16),
               "a_bytes": int(f[5]), "b_bytes": int(f[6]), "c_bytes": row["span_bytes"]}
        want = {"M": alloc["M"], "N": alloc["N"], "K": alloc["K"],
                "mode_bits": int(observed_ext[index], 16),
                "a_bytes": alloc["a_bytes"], "b_bytes": alloc["b_bytes"],
                "c_bytes": alloc["c_bytes_vgu"] if vgu else alloc["c_bytes_raw"]}
        same = got == want
        ok &= same
        checks.append({"check": "job geometry", "layer": layer, "firmware": want, "rtl": got, "match": same})
    parity = fw_run["passes"]["diagnostic"]["parity"]
    for layer in ("conv1", "conv2", "conv3", "conv4"):
        key = f"diagnostic.{layer}.packed_c8"
        data = b"".join(bytes.fromhex((cosim / "jobs" / f"{jobs[(i, layer, 'vgu')]['name']}.out").read_text().strip())
                        for i in images)
        fw = parity.get(key)
        same = fw is not None and len(data) == fw["bytes"] and hashlib.sha256(data).hexdigest() == fw["sha256"]
        ok &= same
        checks.append({"check": "packed C spans", "layer": layer, "images": len(images),
                       "rtl_bytes": len(data), "rtl_sha256": hashlib.sha256(data).hexdigest(),
                       "firmware_bytes": fw and fw["bytes"], "firmware_sha256": fw and fw["sha256"], "match": same})
    record = {"status": "PASS" if ok else "FAIL", "cosim_images": images,
              "firmware_executable_sha256": fw_build["executable_sha256"],
              "firmware_sha256": fw_build["firmware_sha256"], "checks": checks}
    out.write_text(json.dumps(record, indent=1) + "\n")
    print(record["status"], *(f"{c['check']}:{c['layer']}={'ok' if c['match'] else 'DIFF'}" for c in checks))
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    sys.exit(main(*(Path(p) for p in sys.argv[1:4]), Path(sys.argv[4])))
