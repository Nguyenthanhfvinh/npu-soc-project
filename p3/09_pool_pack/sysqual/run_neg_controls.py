"""Negative controls for Phase C system qualification simulation runner.

Verifies that sim_common.run_sim_jobs strictly fails (never false-passes) on:
  1. Nonzero simulator exit (+NEG_FATAL -> SimFailure.kind == 'nonzero_exit')
  2. Missing PASS result marker (+NEG_NO_MARKER -> SimFailure.kind == 'missing_marker')
  3. SVA assertion failure (+NEG_ASSERT -> SimFailure.kind == 'assertion_failure', even when
     the testbench still prints the PASS marker and finishes cleanly)
"""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim_common import SimFailure, compile_sim, run_sim_jobs  # noqa: E402

CONTROLS = (
    ("nonzero_exit", "+NEG_FATAL", "nonzero_exit"),
    ("missing_marker", "+NEG_NO_MARKER", "missing_marker"),
    ("assertion_failure", "+NEG_ASSERT", "assertion_failure"),
)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sim", choices=("verilator", "questa", "both"), default="both")
    args = ap.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    sims = ("verilator", "questa") if args.sim == "both" else (args.sim,)
    results = {}

    for sim in sims:
        sdir = out / sim
        sdir.mkdir()
        sim_info = compile_sim(sim, sdir)
        sim_res = {"version": sim_info["version"], "controls": {}}
        for name, plusarg, expected_kind in CONTROLS:
            log = sdir / f"neg_{name}.log"
            try:
                run_sim_jobs(sim_info, None, log, extra_plusargs=(plusarg,))
            except SimFailure as exc:
                if exc.kind != expected_kind:
                    raise RuntimeError(
                        f"{sim}/{name}: expected failure kind {expected_kind!r}, got {exc.kind!r}: {exc}"
                    )
                sim_res["controls"][name] = {
                    "plusarg": plusarg,
                    "expected_kind": expected_kind,
                    "observed_kind": exc.kind,
                    "log": log.name,
                    "status": "PASS_REJECTED_AS_EXPECTED",
                }
                print(f"PASS neg_control {sim}/{name}: properly failed with kind={exc.kind}", flush=True)
            else:
                raise RuntimeError(f"{sim}/{name}: runner FALSE-PASSED negative control ({plusarg})!")
        results[sim] = sim_res

    summary = {"status": "PASS", "simulators": results}
    (out / "neg_controls.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"ALL NEGATIVE CONTROLS PASSED ({', '.join(sims)})")


if __name__ == "__main__":
    main()
