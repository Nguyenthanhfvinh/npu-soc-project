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

BIT = "f19f638b689f2c22efd1426926a15386bac8b221f892b3cd7ad7b6d1fb594c0a"
XSA = "4ea857881b16989d0748f18bdfc4c725a26b9491be8dbd9cc0719e22ed4572d5"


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
