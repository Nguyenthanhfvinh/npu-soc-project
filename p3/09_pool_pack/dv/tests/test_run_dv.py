"""Negative-control and qualification regression for run_dv.py and pk_oracle.py.

Exercises the real subprocess runner, on-disk fixture rehashing, targeted stub signature,
marker parser, assertion scanner, coverage gate, watchdog timeout, JSON evidence output
and wrapper exit code across controlled scenarios.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

DV = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DV))
sys.path.insert(0, str(DV / "oracle"))
import run_dv  # noqa: E402
import pk_oracle  # noqa: E402


SCENARIOS = {
    # scenario: (expected classification, wrapper exit, native exit)
    "bad_exit":             ("PROCESS_EXIT",           1, 7),
    "timeout":              ("TIMEOUT",                1, None),
    "no_marker":            ("NO_RESULT",              1, 0),
    "duplicate_marker":     ("BAD_MARKER",             1, 0),
    "sva_fail_counter":     ("ASSERTION_FAIL",         1, 0),
    "sva_fail_log":         ("ASSERTION_FAIL",         1, 0),
    "missing_bins":         ("COVERAGE_MISS",          1, 0),
    "missing_antecedent":   ("COVERAGE_MISS",          1, 0),
    "valid_rtl":            ("PASS",                   0, 0),
    "stub_bad_exit":        ("PROCESS_EXIT",           1, 7),
    "stub_vacuous_pass":    ("UNEXPECTED_STUB_RESULT", 1, 0),
    "stub_signature_miss":  ("STUB_SIGNATURE_MISS",    1, 0),
    "stub_per_job_miss":    ("STUB_SIGNATURE_MISS",    1, 0),
    "stub_valid":           ("EXPECTED_STUB_FAIL",     0, 0),
    "stub_duplicate_identity": ("STUB_SIGNATURE_MISS", 1, 0),
    "no_ready_evidence":    ("READY_EVIDENCE_MISS",     1, 0),
    "no_validation_evidence":    ("VALIDATION_EVIDENCE_MISS",     1, 0),
}


def run_controlled_wrapper(scenario, build):
    stub = scenario.startswith("stub_")
    dut = "stub" if stub else "rtl"
    filelist = build / "adapter.f"
    filelist.write_text("", encoding="utf-8")
    argv = [str(DV / "run_dv.py"), "--dut", dut, "--dut-files", str(filelist),
            "--sim", "questa", "--build-dir", str(build), "--timeout", "1"]
    native_sh = run_dv.sh

    def simulator(cmd, cwd, timeout):
        assert ("+REQUIRE_COV" in cmd) == (not stub)
        assert ("+MAXJOBS=2" in cmd) == stub
        seed = next(arg.split("=")[1] for arg in cmd if arg.startswith("+SEED="))
        bp = next(arg.split("=")[1] for arg in cmd if arg.startswith("+BP="))
        jobs = 2 if stub else 116
        hit = 0 if stub else (81 if scenario == "missing_bins" else 82)
        unexercised = int(stub or scenario == "missing_antecedent")
        sva_fail = int(scenario == "sva_fail_counter")
        job_fail = int(stub and scenario != "stub_vacuous_pass")
        sb_err = int(stub and scenario != "stub_vacuous_pass")
        verdict = "PASS" if (not stub or scenario == "stub_vacuous_pass") else "FAIL"
        marker = (f"# C3_RESULT {verdict} jobs={jobs} job_fail={job_fail} sb_err={sb_err} "
                  f"sva_fail={sva_fail} sva_unexercised={unexercised} "
                  f"cov={hit}/82 seed={seed} bp={bp}")
        lines = []
        if stub and scenario not in ("stub_signature_miss", "stub_per_job_miss"):
            for tok in run_dv.STUB_CSR_TOKENS:
                lines.append(f"# {tok}")
            lines.append("# [CSR checks] FAIL (2 errors)")
            for jidx in range(2):
                for tok in run_dv.STUB_JOB_TOKENS:
                    lines.append(f"# {tok}")
                ident = 0 if scenario == "stub_duplicate_identity" else jidx
                lines.append(f"# [job {ident} case_{ident}] FAIL (11 errors)")
            for sva_name in run_dv.STUB_REQUIRED_LITE_STALL_SVA:
                lines.append(f"# SVA {sva_name:<24s} ante=2 fail=0")
        elif scenario == "stub_per_job_miss":
            # Full CSR + job 0 diagnostics, but job 1 omits CHK_C_BYTES -> must fail per-case attribution!
            for tok in run_dv.STUB_CSR_TOKENS:
                lines.append(f"# {tok}")
            lines.append("# [CSR checks] FAIL (2 errors)")
            for tok in run_dv.STUB_JOB_TOKENS:
                lines.append(f"# {tok}")
            lines.append("# [job 0 case_0] FAIL (11 errors)")
            for tok in run_dv.STUB_JOB_TOKENS:
                if tok != "CHK_C_BYTES":
                    lines.append(f"# {tok}")
            lines.append("# [job 1 case_1] FAIL (10 errors)")
            for sva_name in run_dv.STUB_REQUIRED_LITE_STALL_SVA:
                lines.append(f"# SVA {sva_name:<24s} ante=2 fail=0")
        elif scenario == "stub_signature_miss":
            lines.append("# CHK_CSR_RESET_PK_CAP")
            lines.append("# [CSR checks] FAIL (1 errors)")
            lines.append("# SVA P_AXIL_AW_STABLE         ante=0 fail=0")
        if scenario == "sva_fail_log":
            lines.append("# SVA_FAIL P_W_FULL_STRB")
        if not stub and scenario != "no_ready_evidence":
            lines.extend(("# SVA P_B_READY_ON_VALID ante=1 fail=0",
                          "# SVA P_R_READY_ON_VALID ante=1 fail=0"))
        if not stub and scenario != "no_validation_evidence":
            lines.extend(("# SVA P_VAL_NO_STAGE ante=4 fail=0",
                          "# SVA P_EXT_STAGE_OUTSIDE_VAL ante=1 fail=0",
                          "# SVA P_MAIN_STAGE_OUTSIDE_VAL ante=1 fail=0"))
        if scenario != "no_marker":
            lines.append(marker)
        if scenario == "duplicate_marker":
            lines.append(marker)
        prog = "import sys, time\n"
        for ln in lines:
            prog += f"print({ln!r}, flush=True)\n"
        if scenario == "timeout":
            prog += "time.sleep(5)\n"
        status = SCENARIOS[scenario][2] or 0
        prog += f"sys.exit({status})\n"
        return native_sh([sys.executable, "-c", prog], build, timeout)

    manifest = {"jobs": 116, "required_bins": 82}
    (build / "smoke").mkdir(exist_ok=True)
    (build / "smoke" / "campaign.txt").write_text("case_0\ncase_1\n", encoding="utf-8")
    with (
        patch.object(sys, "argv", argv),
        patch.object(run_dv, "sh", simulator),
        patch.object(run_dv, "gen_vectors", return_value=(manifest, True)),
        patch.object(run_dv, "verify_fixtures_on_disk", return_value=(True, "mock")),
        patch.object(run_dv, "compile_questa", return_value=True),
    ):
        return run_dv.main()


class RunnerNegativeControlTest(unittest.TestCase):
    def test_all_failure_modes_and_clean_pass(self):
        for scenario, (result, wrapper_exit, native_exit) in SCENARIOS.items():
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                build = Path(directory)
                cmd = [sys.executable, "-B", __file__, "--controlled", scenario, str(build)]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                self.assertEqual(proc.returncode, wrapper_exit, proc.stdout + proc.stderr)
                dut = "stub" if scenario.startswith("stub_") else "rtl"
                data = json.loads((build / f"results_{dut}_questa_smoke.json").read_text(encoding="utf-8"))
                self.assertEqual(data["coverage_required"], dut == "rtl")
                runs = data["runs"]
                self.assertEqual(len(runs), 4)
                for run in runs:
                    self.assertEqual(run["result"], result)
                    self.assertEqual(run["native_exit"], native_exit)
                    self.assertEqual(run["timed_out"], scenario == "timeout")
                    self.assertTrue(run["start_time"] and run["end_time"])
                print(f"{scenario:20s}: 4 x {result:22s} native_exit={native_exit} wrapper_exit={proc.returncode}")

    def test_execution_time_fixture_rehashing_catches_tamper(self):
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory)
            manifest = pk_oracle.run(build, "smoke", check=True)
            ok, detail = run_dv.verify_fixtures_on_disk(build / "smoke", manifest, "smoke")
            self.assertTrue(ok, detail)
            # Tamper with one byte of exp_c.txt -> on-disk rehash must reject!
            target = build / "smoke/env_min_2x8_n8_relu/exp_c.txt"
            orig = target.read_bytes()
            target.write_bytes(orig[:-2] + b"0\n")
            ok_t, msg_t = run_dv.verify_fixtures_on_disk(build / "smoke", manifest, "smoke")
            self.assertFalse(ok_t)
            self.assertIn("exp_c.txt", msg_t)
            target.write_bytes(orig)
            # Tamper with guards.txt -> on-disk rehash must reject!
            gtarget = build / "smoke/env_min_2x8_n8_relu/guards.txt"
            gorig = gtarget.read_bytes()
            gtarget.write_bytes(gorig + b"10010000\n")
            ok_g, msg_g = run_dv.verify_fixtures_on_disk(build / "smoke", manifest, "smoke")
            self.assertFalse(ok_g)
            self.assertIn("guards.txt", msg_g)
            gtarget.write_bytes(gorig)
            # M5 reviewer probe: tamper campaign.txt AND matching manifest.json field -> MUST FAIL vs ORACLE_MANIFEST.md!
            cpath = build / "smoke/campaign.txt"
            corig = cpath.read_bytes()
            c_lines = corig.decode("utf-8").splitlines()
            cpath.write_text("\n".join([c_lines[1], c_lines[0], *c_lines[2:]]) + "\n", encoding="utf-8")
            m_tamper_c = dict(manifest, campaign_sha256=run_dv.sha256_file(cpath))
            ok_c, msg_c = run_dv.verify_fixtures_on_disk(build / "smoke", m_tamper_c, "smoke")
            self.assertFalse(ok_c)
            self.assertIn("ORACLE_MANIFEST.md", msg_c)
            cpath.write_bytes(corig)
            # M5 own variant: tamper required_bins.txt AND matching manifest.json field -> MUST FAIL vs ORACLE_MANIFEST.md!
            rpath = build / "smoke/required_bins.txt"
            rorig = rpath.read_bytes()
            r_lines = rorig.decode("utf-8").splitlines()
            rpath.write_text("\n".join(r_lines[:-1]) + "\n", encoding="utf-8")
            m_tamper_r = dict(manifest, required_bins_sha256=run_dv.sha256_file(rpath))
            ok_r, msg_r = run_dv.verify_fixtures_on_disk(build / "smoke", m_tamper_r, "smoke")
            self.assertFalse(ok_r)
            self.assertIn("ORACLE_MANIFEST.md", msg_r)
            rpath.write_bytes(rorig)
            # M5 pre-simulator rehash: tamper campaign.txt between gen_vectors and simulator launch -> FIXTURE_HASH_MISMATCH!
            orig_gen = run_dv.gen_vectors
            def gen_then_tamper(campaign, bdir):
                m_out, ok_out = orig_gen(campaign, bdir)
                self.assertTrue(ok_out)
                (bdir / campaign / "campaign.txt").write_text("env_min_2x8_n8_relu\n", encoding="utf-8")
                return m_out, ok_out

            argv = [str(DV / "run_dv.py"), "--dut", "stub", "--sim", "questa",
                    "--build-dir", str(build / "prerun"), "--timeout", "1"]
            with (
                patch.object(sys, "argv", argv),
                patch.object(run_dv, "gen_vectors", side_effect=gen_then_tamper),
                patch.object(run_dv, "compile_questa", side_effect=AssertionError("simulator must not compile on tampered fixtures")),
            ):
                rc = run_dv.main()
            self.assertEqual(rc, 1)
            res = json.loads((build / "prerun/results_stub_questa_smoke.json").read_text(encoding="utf-8"))
            self.assertEqual(res["runs"][0]["result"], "FIXTURE_HASH_MISMATCH")

            def compile_then_tamper(dut_files, defines, bdir):
                with (bdir / "smoke" / "case_marker").open("w", encoding="utf-8") as marker:
                    marker.write("compile completed")
                with (bdir / "smoke" / "env_min_2x8_n8_relu" / "exp_c.txt").open("ab") as fixture:
                    fixture.write(b"0\n")
                return True

            argv[argv.index("--build-dir") + 1] = str(build / "postcompile")
            with (
                patch.object(sys, "argv", argv),
                patch.object(run_dv, "compile_questa", side_effect=compile_then_tamper),
                patch.object(run_dv, "run_one", side_effect=AssertionError("fixture changed after compile")),
            ):
                rc = run_dv.main()
            self.assertEqual(rc, 1)
            res = json.loads((build / "postcompile/results_stub_questa_smoke.json").read_text(encoding="utf-8"))
            self.assertEqual(res["runs"][0]["result"], "FIXTURE_HASH_MISMATCH")

    def test_oracle_negative_controls(self):
        with tempfile.TemporaryDirectory() as directory:
            pk_oracle.self_test_negative_controls(Path(directory))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--controlled":
        sys.exit(run_controlled_wrapper(sys.argv[2], Path(sys.argv[3])))
    unittest.main()
