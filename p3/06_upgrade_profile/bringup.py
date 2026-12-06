"""Stage a hash-pinned board handoff or capture one approved CIFAR mode using the existing runner."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

BASE = Path(__file__).resolve().parents[1]/"05_cifar10_vgu/raw_baseline"
sys.path.insert(0,str(BASE))
import run as bench

# Final integrated route of 4da1d20 (4 December 2026), p3/10_integration/VIVADO_FINAL.md "Digests".
BIT = "1bb7021f32f810cb0b8cd488f2976e8ff9357e1ba305670f717e54efc0700685"
XSA = "10dd37858b68a72f2338081e95e63be5635f63fc3825fc18de4f8b62f960cd4b"
PS7_INIT = "201e974807d65371f57914804803fbeff5f7cf964d129d42e576945e205bdce5"


def stage(hw,out,bit_sha,xsa_sha):
    impl = bench.read(hw/"implementation.json")
    if (impl["status"] != "PASS_BITSTREAM_AND_XSA_READY" or impl["part"] != "xc7z020clg484-1"
        or impl["freq_mhz"] != 100 or min(impl["setup_slack_ns"],impl["hold_slack_ns"]) < 0
        or impl["drc_errors"] != 0):
        raise ValueError("Route conditions do not meet the board-entry record")
    handoff = dict(route_sha256=bench.digest(hw/"implementation.json"))
    for key,want in (("bitstream",bit_sha),("xsa",xsa_sha)):
        path = (hw/impl[key]).resolve()
        actual = bench.digest(path)
        if actual != want:
            raise ValueError(f"{key} expected {want}, got {actual}")
        handoff[key] = dict(file=str(path),sha256=actual)
    with zipfile.ZipFile(handoff["xsa"]["file"]) as z:
        init = z.read("ps7_init.tcl")
    handoff["ps7_init_sha256"] = hashlib.sha256(init).hexdigest()
    if bit_sha == BIT and handoff["ps7_init_sha256"] != PS7_INIT:
        raise ValueError(f"ps7_init expected {PS7_INIT}, got {handoff['ps7_init_sha256']}")
    out.mkdir(parents=True,exist_ok=False)
    (out/"ps7_init.tcl").write_bytes(init)
    (out/"implementation.json").write_text(json.dumps(handoff,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action",required=True)
    s = sub.add_parser("stage")
    s.add_argument("hardware",type=Path)
    s.add_argument("handoff",type=Path)
    s.add_argument("--bit-sha",default=BIT)
    s.add_argument("--xsa-sha",default=XSA)
    c = sub.add_parser("capture")
    for arg in ("handoff","build","reference","out","xsdb"):
        c.add_argument(arg,type=Path)
    c.add_argument("--mode",required=True,choices=("raw","vgu"))
    a = p.parse_args()
    if a.action == "stage":
        stage(a.hardware,a.handoff,a.bit_sha,a.xsa_sha)
    else:
        if bench.read(a.build/"build.json")["target"] != "board":
            p.error("capture needs a Cortex-A9 board build")
        bench.HW = a.handoff.resolve()
        bench.run(a.build.resolve(),a.reference.resolve(),a.out.resolve(),a.mode,str(a.xsdb.resolve()))
