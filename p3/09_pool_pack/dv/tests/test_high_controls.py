"""Targeted QuestaSim negative controls proving R1 (High-1..4, Medium-4) and R2
(H1, H2, M3, READY-drop P71/P72, non-vacuous LAST_DMA_WR) fixes catch their exact faults.

Compiles pk_neg_peer.sv (test-only fault injector, NOT RTL) + pk_props.sv + pk_tb_top.sv once
and runs one simulation at a time (RAM-safe), asserting:
  - Clean baseline replays pass with 0 scoreboard/SVA errors and nonzero P71/P72 antecedents.
  - Each injected reviewer probe and independent variant fails with its exact targeted diagnostic.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DV = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DV / "oracle"))
import pk_oracle  # noqa: E402


def sh(cmd, cwd, timeout=60):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode(errors="replace")


class HighFixNegativeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="pk_high_neg_"))
        cls.vec_root = cls.tmp / "vec"
        pk_oracle.run(cls.vec_root, "smoke", check=True)
        cls.qdir = cls.tmp / "questa"
        cls.qdir.mkdir(parents=True, exist_ok=True)
        sh(["vlib", "work"], cls.qdir)
        files = [
            str(DV / "tests/pk_neg_peer.sv"),
            str(DV / "tb/pk_props.sv"),
            str(DV / "tb/pk_tb_top.sv"),
        ]
        code, out = sh(["vlog", "-sv", "-work", "work", *files], cls.qdir)
        assert code == 0 and "Errors: 0" in out, out

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_case(self, job, inject, vec_sub="smoke", *, bind_checks=False, lib=None):
        plus = [f"+VEC=../vec/{vec_sub}", f"+ONLY_JOB={job}", f"+INJECT={inject}", "+SEED=1", "+BP=0"]
        if bind_checks:
            plus.append("+CHECK_BIND")
        cmd = ["vsim", "-c", "-onfinish", "stop", "pk_tb_top", *plus,
               "-do", "onerror {quit -code 1}; run -all; quit -code 0"]
        return sh(cmd, lib or self.qdir, timeout=60)

    def test_validation_staging_control(self):
        job = "env_min_2x8_n8_relu"
        code, clean = self.run_case(job, "none")
        self.assertEqual(code, 0, clean)
        self.assertIn("C3_RESULT PASS ", clean)
        for mode, path in (("stage_in_validation", "P_EXT_STAGE_OUTSIDE_VAL"),
                           ("main_stage_in_validation", "P_MAIN_STAGE_OUTSIDE_VAL")):
            code, fault = self.run_case(job, mode)
            self.assertEqual(code, 0, fault)
            self.assertIn("C3_RESULT FAIL ", fault)
            for named in ("P_VAL_NO_STAGE", path):
                self.assertRegex(clean, rf"SVA {named}\s+ante=[1-9]\d*\s+fail=0")
                self.assertRegex(fault, rf"SVA {named}\s+ante=[1-9]\d*\s+fail=[1-9]")

    def test_exact_operand_read_bytes(self):
        job = "env_min_2x8_n8_relu"
        code, clean = self.run_case(job, "none")
        self.assertEqual(code, 0, clean)
        self.assertIn("C3_RESULT PASS ", clean)
        for operand in ("a", "b"):
            with self.subTest(operand=operand):
                code, fault = self.run_case(job, operand + "_read_short")
                self.assertEqual(code, 0, fault)
                self.assertIn("C3_RESULT FAIL ", fault)
                self.assertRegex(fault, rf"SB_COUNT CHK_{operand.upper()}_READ_BYTES 1\b")

    def test_pk_f02_action_order(self):
        job = "pk_wg0_trim0_pipe1"  # Q=2, with room for the bounded reorder
        rc, out = self.run_case(job, "legal_background")
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT PASS ", out)
        rc, out = self.run_case(job, "coincident_ok")
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT PASS ", out)
        self.assertIn("C3_BIN pp_coincident", out)
        for inject, named in (
            ("retire_one_late", "CHK_ACTION_SEQ"),
            ("defer_without_fg", "CHK_ACTION_SEQ"),
            ("wrong_deferred_index", "CHK_ACTION_SEQ"),
            ("collect_same_edge", "CHK_ACTION_SEQ"),
            ("swap_reads", "CHK_ACTION_SEQ"),
            ("launch_too_early", "CHK_ACTION_SEQ"),
            ("collect_too_early", "CHK_ACTION_SEQ"),
            ("launch_same_edge", "CHK_ACTION_SEQ"),
            ("duplicate_action", "CHK_ACTION_SEQ"),
            ("drop_final_act", "CHK_ACTION_COUNT"),
        ):
            with self.subTest(inject=inject):
                rc, out = self.run_case(job, inject)
                self.assertEqual(rc, 0, out)
                self.assertIn("C3_RESULT FAIL ", out)
                self.assertIn(f"SB_COUNT {named} ", out)
                if inject != "drop_final_act":
                    self.assertRegex(out, r"SVA P_ACTION_MONOTONIC\s+ante=\d+\s+fail=[1-9]")

        rc, out = self.run_case(job, "pending_at_done")
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT FAIL ", out)
        self.assertIn("SB_COUNT CHK_ACTION_PENDING_AT_DONE 1", out)

        single = self.tmp / "single"
        single.mkdir()
        sh(["vlib", "work"], single)
        src = [DV / "tests/pk_neg_peer.sv", DV / "tb/pk_props.sv", DV / "tb/pk_tb_top.sv"]
        rc, out = sh(["vlog", "-sv", "+define+C3_SINGLE_BANK", *map(str, src)], single)
        self.assertEqual(rc, 0, out)
        self.assertIn("Errors: 0", out)
        rc, out = self.run_case(job, "none", lib=single)
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT PASS ", out)
        rc, out = self.run_case(job, "legal_background", lib=single)
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT FAIL ", out)
        self.assertIn("SB_COUNT CHK_ACTION_SEQ ", out)

    def test_uncapped_counts_include_late_types(self):
        rc, out = self.run_case("env_cifar_p1_32x32_n16", "sb_count_cap")
        self.assertEqual(rc, 0, out)
        self.assertIn("C3_RESULT FAIL ", out)
        self.assertEqual(out.count(" SB_ERR "), 250)
        self.assertRegex(out, r"SB_COUNT CHK_ACTION_SEQ (?:[3-9]\d{2}|\d{4,})")
        self.assertNotIn("SB_ERR CHK_COL_COUNT", out)
        self.assertIn("SB_COUNT CHK_COL_COUNT 1", out)

    def test_pk_b02_slot_math(self):
        # Enumerate supported row boundaries independently of the closed form.
        for w in range(8, 129, 2):
            for h in range(2, 1024 // w + 1, 2):
                overlaps = any((edge - 1) // 8 == edge // 8 for edge in range(2*w, h*w, 2*w))
                self.assertEqual(pk_oracle.peak_live_slots(h, w), 1 + int(overlaps), (h, w))

    def test_stage1_diagnostics(self):
        for job, injection, diagnostic in (
            ("env_min_2x8_n8_relu", "none", "CHK_RETIRE_BEFORE_ROW_B"),
            ("env_min_2x8_n8_relu", "none", "CHK_OBS_LIVENESS"),
            ("env_min_2x8_n8_relu", "pending_during_read", "CHK_STORE_INTERVAL"),
            ("restage_collect", "ctrl_wrong_phase", "CHK_RESTAGE_PHASE_CTRL"),
            ("abort_iso_mid", "iso_done_leak", "CHK_ABORT_CONTINUOUS_DONE"),
        ):
            with self.subTest(job=job, injection=injection, diagnostic=diagnostic):
                code, out = self.run_case(job, injection, bind_checks=True)
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT FAIL ", out, out)
                self.assertIn(diagnostic, out, out)
        code, out = self.run_case("env_min_2x8_n8_relu", "same_edge_emit")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT PASS ", out, out)

    def test_baselines_pass_cleanly(self):
        for job in ("env_multicmd_4x40_n32", "env_strad_4x12_n24_none",
                    "env_min_2x8_n8_relu", "pk_off_fixed_mnist_ref", "rej_align_c"):
            with self.subTest(job=job):
                code, out = self.run_case(job, "none")
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0", out, out)
                for sva in ("P_AXIL_AW_STABLE", "P_AXIL_W_STABLE", "P_AXIL_AR_STABLE"):
                    self.assertRegex(out, rf"SVA {sva}\s+ante=[1-9]\d*\s+fail=0")
                if job != "rej_align_c":
                    for sva in ("P_B_READY_ON_VALID", "P_R_READY_ON_VALID"):
                        self.assertRegex(out, rf"SVA {sva}\s+ante=[1-9]\d*\s+fail=0")

        # R2 runtime-event baselines (abort_mid_emit, abort_iso_mid, restage_collect)
        for job, credited_bin in (
            ("abort_mid_emit",  "abort_phase_emit"),
            ("abort_iso_mid",   "abort_bus_mid_rmw"),
            ("restage_collect", "restage_phase_collect"),
        ):
            with self.subTest(job=job):
                code, out = self.run_case(job, "none")
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0", out, out)
                self.assertNotIn(f"COV_MISS {credited_bin}", out, out)

    def test_high1_command_boundary_oversize_reorder_overlap_action(self):
        cases = [
            ("env_multicmd_4x40_n32", "burst_cross_cmd",    "CHK_AW_CMD_BOUNDARY"),
            ("env_multicmd_4x40_n32", "oversize_cmd",       "P_CMD_MAX512"),
            ("env_multicmd_4x40_n32", "oversize_cmd",       "CHK_CMD_BYTES"),
            ("env_multicmd_4x40_n32", "reorder_cmd",        "CHK_CMD_ADDR"),
            ("env_multicmd_4x40_n32", "tile_overlap",       "P_NO_TILE_OVERLAP"),
            ("env_multicmd_4x40_n32", "action_reorder",     "P_ACTION_MONOTONIC"),
            # R2 H1 reviewer probe + own variants
            ("env_min_2x8_n8_relu",   "drop_final_act",     "CHK_ACTION_COUNT"),
            ("env_min_2x8_n8_relu",   "wrong_act_kind",     "P_ACTION_MONOTONIC"),
            ("env_min_2x8_n8_relu",   "wrong_act_kind",     "CHK_ACTION_SEQ"),
            ("env_multicmd_4x40_n32", "gap_overlap",        "P_NO_TILE_OVERLAP"),
            ("env_multicmd_4x40_n32", "wr_outside_write_c", "P_WR_IN_WRITE_C"),
        ]
        seen = {}
        for job, inject, expected_diag in cases:
            with self.subTest(job=job, inject=inject, diag=expected_diag):
                key = (job, inject)
                if key not in seen:
                    seen[key] = self.run_case(job, inject)
                code, out = seen[key]
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT FAIL ", out, out)
                self.assertIn(expected_diag, out, out)

    def test_high2_observed_event_gating_and_mandatory_triggers(self):
        # Late abort timer never firing -> MUST FAIL and NOT credit soft_reset_abort
        code, out = self.run_case("abort_mid_collect", "late_abort")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_ABORT_NOT_TRIGGERED", out, out)
        self.assertIn("COV_MISS soft_reset_abort", out, out)

        # R2 H2 reviewer probe: obs_phase=0 during abort_mid_emit -> MUST FAIL (no fallback!)
        code, out = self.run_case("abort_mid_emit", "abort_emit_phase0")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_ABORT_WRONG_PHASE", out, out)
        self.assertIn("COV_MISS abort_phase_emit", out, out)

        # R2 H2 own variant: illegal DONE interrupt during isolation abort -> MUST FAIL
        code, out = self.run_case("abort_iso_mid", "iso_done_leak")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_ISO_NO_DONE", out, out)
        self.assertIn("COV_MISS iso_abort", out, out)

        # R2 H2 own variant: peak_slots_1 never observed on non-straddling PK job -> MUST FAIL
        code, out = self.run_case("env_min_2x8_n8_relu", "no_peak1")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_PEAK_SLOTS_1_NOT_OBSERVED", out, out)
        self.assertIn("COV_MISS peak_slots_1", out, out)

        # An interior pooled-row boundary straddles a tile at 6x10.
        code, out = self.run_case("env_strad_6x10_n32_mt4", "no_peak2")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_PEAK_SLOTS_2_NOT_OBSERVED", out, out)
        self.assertIn("COV_MISS peak_slots_2", out, out)

        # 4x12 straddles an output row with only one legal live slot.
        code, out = self.run_case("env_strad_4x12_n24_none", "extra_peak2")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_PEAK_SLOTS_EXCEEDED", out, out)

        # Configured BRESP error never injected -> MUST FAIL
        code, out = self.run_case("bresp_slverr", "skip_bresp_err")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_BRESP_ERR_NOT_INJECTED", out, out)

    def test_medium3_restage_handshake_phase_and_sticky_reject(self):
        # R2 M3 reviewer probe: sticky/pre-existing REJECT_STATUS before busy START -> MUST FAIL
        code, out = self.run_case("restage_collect", "sticky_reject")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_BUSY_REJECT_STICKY", out, out)

        # R2 M3 own variant: obs_phase leaves target phase before X_PK_GEOM handshake -> MUST FAIL
        code, out = self.run_case("restage_collect", "restage_wrong_phase")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_RESTAGE_PHASE_PK_GEOM", out, out)
        self.assertIn("COV_MISS restage_phase_collect", out, out)

    def test_addendum_ready_drop_and_nonvacuous_last_dma_wr(self):
        # R2 Addendum (2): READY-drop negative controls for always-on P71/P72
        code, out = self.run_case("env_min_2x8_n8_relu", "drop_bready")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("SVA_FAIL P_B_READY_ON_VALID", out, out)

        code, out = self.run_case("env_min_2x8_n8_relu", "drop_rready")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("SVA_FAIL P_R_READY_ON_VALID", out, out)

        # R2 Addendum (3) reviewer probe: disconnected obs_wr_pend=0 with bogus LAST_DMA_WR=1 -> MUST FAIL
        code, out = self.run_case("env_min_2x8_n8_relu", "disconn_wr_pend")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_WR_PEND_OBS", out, out)
        self.assertIn("CHK_LAST_DMA_WR_EXACT", out, out)
        self.assertIn("CHK_WR_PEND_VS_HP0", out, out)

        # R2 Addendum (3) own variant: under-reported obs_wr_pend=1 matching CSR=1 < hp0_wr_busy -> MUST FAIL
        code, out = self.run_case("env_min_2x8_n8_relu", "short_wr_pend")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("CHK_WR_PEND_VS_HP0", out, out)

    def test_high3_mandatory_observation_counts_emit_read_and_reject_scratch(self):
        seen = {}
        for inject, diag in (
            ("drop_col",    "CHK_COL_COUNT"),
            ("drop_buf",    "CHK_BUF_COUNT"),
            ("drop_emit",   "CHK_EMIT_COUNT"),
            ("drop_emit",   "CHK_CMD_COUNT"),
            ("drop_emit",   "CHK_EMIT_RD_COUNT"),
            ("bad_emit_rd", "CHK_EMIT_RD_SEQ"),
            ("bad_emit_rd", "CHK_EMIT_RD_DATA"),
        ):
            with self.subTest(inject=inject, diag=diag):
                if inject not in seen:
                    seen[inject] = self.run_case("env_min_2x8_n8_relu", inject)
                code, out = seen[inject]
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT FAIL ", out, out)
                self.assertIn(diag, out, out)

        code, out = self.run_case("rej_align_c", "reject_scratch")
        self.assertEqual(code, 0, out)
        self.assertIn("C3_RESULT FAIL ", out, out)
        self.assertIn("P_REJECT_NO_SCRATCH", out, out)
        self.assertIn("CHK_REJECT_QUIET", out, out)

    def test_high4_fixed_mnist_data_and_byte_count_checked(self):
        for inject, diag in (("corrupt_mnist", "CHK_C_DATA"), ("short_mnist", "CHK_C_BYTES")):
            with self.subTest(inject=inject, diag=diag):
                code, out = self.run_case("pk_off_fixed_mnist_ref", inject)
                self.assertEqual(code, 0, out)
                self.assertIn("C3_RESULT FAIL ", out, out)
                self.assertIn(diag, out, out)
                self.assertIn("COV_MISS out_fixed", out, out)

    def test_medium4_mislabelled_overlapping_guard_in_guards_txt(self):
        tamper_root = self.vec_root / "smoke_guard_tamper"
        shutil.copytree(self.vec_root / "smoke", tamper_root)
        gfile = tamper_root / "env_min_2x8_n8_relu/guards.txt"
        lines = gfile.read_text(encoding="utf-8").splitlines()
        lines[0] = "10010000"  # live A_BASE!
        gfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, out = self.run_case("env_min_2x8_n8_relu", "none", vec_sub="smoke_guard_tamper")
        self.assertIn("FIXTURE_GUARD_OVERLAP", out, out)


if __name__ == "__main__":
    unittest.main()
