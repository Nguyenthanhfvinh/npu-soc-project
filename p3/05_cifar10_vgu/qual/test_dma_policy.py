"""Check firmware auto/strict policy with absent or partial driver-reported DMA capabilities.

Usage: python -B test_dma_policy.py HOST_BUILD REFERENCE FRESH_OUTPUT
The GNU link wrapper applies only to this test executable.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "raw_baseline"))
from build import WORKLOAD, digest, read, write
from run import analyze


def main(build, reference, out):
    meta = read(build / "build.json")
    if (meta["app"], meta["target"]) != ("bench", "host") or not meta["dma_policy_control"]:
        raise ValueError("supply a D2 host benchmark build")
    out.mkdir(parents=True, exist_ok=False)
    wrapper = out / "capabilities.c"
    wrapper.write_text('#include <stdint.h>\n#include <stdlib.h>\n'
                       'uint32_t __wrap_zb_npu_dma_opts_supported(void) {\n'
                       '    return (uint32_t)strtoul(getenv("D2_TEST_CAPS"), NULL, 0);\n'
                       '}\n', encoding="utf-8")
    exe = out / "policy-test.exe"
    command = [*meta["command"][:-2], "-Wl,--wrap=zb_npu_dma_opts_supported", str(wrapper), "-o", str(exe)]
    subprocess.run(command, cwd=build, check=True)
    contract = read(WORKLOAD / "reports/derived.json")
    gold = read(WORKLOAD / "reports/goldens.json")
    evidence = {"command": command, "executable_sha256": digest(exe), "cases": []}
    for caps in (0, 4, 8):
        for mode in ("raw", "vgu"):
            for policy in ("auto", "on"):
                dest = out / f"{caps}-{mode}-{policy}.bin"
                result = subprocess.run([exe, "diagnostic", mode, reference / "diagnostic.input.bin", dest, policy],
                                        env=dict(os.environ, D2_TEST_CAPS=str(caps)), capture_output=True, text=True)
                case = dict(dma_capabilities=caps, mode=mode, policy=policy, returncode=result.returncode)
                if policy == "on":
                    if result.returncode != 15 or dest.exists() or f"detail=0x{caps | 3:08x}" not in result.stderr:
                        raise RuntimeError(f"unexpected strict-on response: {case} {result.stderr}")
                else:
                    result.check_returncode()
                    record = {}
                    analyze(dest.read_bytes(), "diagnostic", mode, meta, contract, gold, reference, out, record)
                    if record["ext_ctrl"] != 0 or record["capabilities"]["dma_opts"] != caps:
                        raise ValueError(f"unexpected auto fallback: {case}")
                    case.update(job_ext_ctrl=record["job_ext_ctrl"], samples=record["samples"])
                evidence["cases"].append(case)
    write(out / "policy.json", dict(status="PASS", **evidence))
    print("PASS absent, TRIM_K-only and DMA_PIPE-only driver reports in raw and VGU dispatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("build", "reference", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    main(args.build.resolve(), args.reference.resolve(), args.out.resolve())
