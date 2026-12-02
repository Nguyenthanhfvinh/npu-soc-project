"""Exercise the campaign wrapper with controlled subprocess outcomes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

DV = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DV))
import run_dv


SCENARIOS = {
    # expected classification, wrapper exit, native exit
    "bad_exit": ("PROCESS_EXIT", 1, 7),
    "missing_bins": ("COVERAGE_MISS", 1, 0),
    "missing_antecedent": ("COVERAGE_MISS", 1, 0),
    "no_marker": ("NO_RESULT", 1, 0),
    "timeout": ("TIMEOUT", 1, None),
    "valid": ("PASS", 0, 0),
    "stub_bad_exit": ("PROCESS_EXIT", 1, 7),
    "stub_valid": ("EXPECTED_STUB_FAIL", 0, 0),
}


def run_controlled_wrapper(scenario, build):
    """Keep the run, marker parsing, qualification and wrapper status paths real."""
    stub = scenario.startswith("stub_")
    dut = "stub" if stub else "rtl"
    filelist = build/"adapter.f"
    filelist.write_text("", encoding="utf-8")
    argv = [str(DV/"run_dv.py"), "--dut", dut, "--dut-files", str(filelist),
            "--sim", "questa", "--build-dir", str(build), "--timeout", "1"]
    native_sh = run_dv.sh

    def simulator(cmd, cwd, timeout):
        assert ("+REQUIRE_COV" in cmd) == (not stub)
        assert ("+MAXJOBS=2" in cmd) == stub
        seed = next(arg.split("=")[1] for arg in cmd if arg.startswith("+SEED="))
        bp = next(arg.split("=")[1] for arg in cmd if arg.startswith("+BP="))
        pp = cwd.name[-1]
        jobs = 2 if stub else 75
        hit = 0 if stub else 90 if scenario == "missing_bins" else 91
        unexercised = int(stub or scenario == "missing_antecedent")
        marker = (f"# B3_RESULT {'FAIL' if stub else 'PASS'} jobs={jobs} job_fail={int(stub)} "
                  f"sb_err={int(stub)} sva_fail=0 sva_unexercised={unexercised} "
                  f"cov={hit}/91 seed={seed} bp={bp} pp={pp}")
        program = "import sys, time; "
        if scenario != "no_marker":
            program += f"print({marker!r}, flush=True); "
        if scenario == "timeout":
            program += "time.sleep(5); "
        status = SCENARIOS[scenario][2] or 0
        return native_sh([sys.executable, "-c", program + f"sys.exit({status})"], build, timeout)

    manifest = {"jobs": 75, "required_bins": 91}
    with (
        patch.object(sys, "argv", argv),
        patch.object(run_dv, "sh", simulator),
        patch.object(run_dv, "gen_vectors", return_value=(manifest, True)),
        patch.object(run_dv, "compile_questa", return_value=True),
    ):
        return run_dv.main()


class RunnerTest(unittest.TestCase):
    def test_wrapper_exit_and_evidence(self):
        for scenario, (result, wrapper_exit, native_exit) in SCENARIOS.items():
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                build = Path(directory)
                cmd = [sys.executable, "-B", __file__, "--controlled", scenario, str(build)]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                self.assertEqual(proc.returncode, wrapper_exit, proc.stdout + proc.stderr)
                dut = "stub" if scenario.startswith("stub_") else "rtl"
                path = build/f"results_{dut}_questa_smoke.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["coverage_required"], dut == "rtl")
                runs = data["runs"]
                self.assertEqual(len(runs), 8)
                for run in runs:
                    self.assertEqual(run["result"], result)
                    self.assertEqual(run["native_exit"], native_exit)
                    self.assertEqual(run["timed_out"], scenario == "timeout")
                    self.assertEqual(bool(run["markers"]), scenario != "no_marker")
                    if scenario == "bad_exit":
                        self.assertTrue(run["markers"][0].startswith("B3_RESULT PASS "))
                print(f"{scenario}: 8 x {result}, native exit {native_exit}, wrapper exit {proc.returncode}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--controlled":
        sys.exit(run_controlled_wrapper(sys.argv[2], Path(sys.argv[3])))
    unittest.main()
