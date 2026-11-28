"""Classify STA's reported unconstrained endpoints using the physical netlist.

Only explicit 0/1 tie cells and buffers/inverters are propagated. Unknown
signals are never assumed constant. This is not a reset or CDC proof.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
from common import HERE, ROOT, BUILD, REPORTS, LIB, save, sha


def main(log):
    script = BUILD / "constant_audit.ys"
    output = BUILD / "physical_constant_audit.json"
    netlist = BUILD / "npu_asic_physical.v"
    script.write_text(f"read_liberty -lib {LIB}\nread_verilog {netlist}\nhierarchy -check -top npu_asic_top\nwrite_json {output}\n")
    result = subprocess.run(["yosys", "-Q", "-T", "-s", str(script)], capture_output=True, text=True)
    (REPORTS / "constant_audit.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    top = json.loads(output.read_text())["modules"]["npu_asic_top"]
    values = {"0": 0, "1": 1}
    for cell in top["cells"].values():
        if cell["type"] in ("LOGIC0_X1", "LOGIC1_X1"):
            for bit in cell["connections"]["Z"]:
                values[bit] = int(cell["type"] == "LOGIC1_X1")
    changed = True
    while changed:
        changed = False
        for cell in top["cells"].values():
            kind = cell["type"]
            if kind.startswith(("BUF_X", "CLKBUF_X", "INV_X")):
                sources = cell["connections"].get("A", [])
                outputs = cell["connections"].get("ZN" if kind.startswith("INV_") else "Z", [])
                if len(sources) != 1 or len(outputs) != 1:
                    continue
                src, dst = sources[0], outputs[0]
                if src in values and dst not in values:
                    values[dst] = values[src] ^ int(kind.startswith("INV_"))
                    changed = True
    ports = {}
    for name, port in top["ports"].items():
        if port["direction"] == "output":
            for index, bit in enumerate(port["bits"]):
                label = name if len(port["bits"]) == 1 else name + "[" + str(index + port.get("offset", 0)) + "]"
                ports[label] = bit
    lines = Path(log).read_text().splitlines()
    endpoints = []
    expected = None
    for index, line in enumerate(lines):
        match = re.search(r"There are (\d+) unconstrained endpoints", line)
        if match:
            expected = int(match[1])
            for following in lines[index + 1:]:
                if not following.startswith("  "):
                    break
                endpoints.append(following.strip())
    if expected is None or expected != len(endpoints):
        raise RuntimeError("STA endpoint list missing/truncated")
    classified = {}
    unresolved = []
    for name in endpoints:
        bit = ports.get(name)
        if bit is None and "/" in name:
            instance, pin = name.rsplit("/", 1)
            cell = top["cells"].get(instance)
            if cell is not None:
                bits = cell["connections"].get(pin, [])
                if len(bits) == 1:
                    bit = bits[0]
        if bit in values:
            classified[name] = values[bit]
        else:
            unresolved.append(name)
    record = {"status": "PASS_CONSTANT_ENDPOINT_CLASSIFICATION" if not unresolved else "UNRESOLVED",
              "inputs": {p.relative_to(ROOT).as_posix(): sha(p) for p in
                         [Path(__file__), Path(log), netlist, LIB]},
              "reported_endpoints": expected, "constant_endpoints": classified,
              "unresolved": unresolved, "scope": "Explicit tie/buffer/inverter classification only; no reset/CDC/liveness sign-off"}
    save(REPORTS / "constant_endpoints.json", record)
    print(record["status"], "constants", len(classified), "unresolved", unresolved)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, default=REPORTS / "postroute_timing.log")
    args = parser.parse_args()
    result = main(args.log)
    raise SystemExit(0 if not result["unresolved"] else 1)
