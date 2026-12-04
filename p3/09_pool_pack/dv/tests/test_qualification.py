"""Targeted acceptance tests for separately executed endpoint and fault cases."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))
from run_qualification import ENDPOINT, FAULT, POOL_CLEAR, evidence
from qualification_evidence import Revision, clear_ledger, row_inputs, save_ledger, verified_ledger


def run(mark, fail=0):
    return {
        "native_exit": 0,
        "timed_out": False,
        "launch_error": None,
        "markers": [mark],
        "seed": 1,
        "bp": 0,
        "ready_clean": True,
        "validation_clean": True,
        "sva_log_fails": fail,
    }


class ExactAcceptance(unittest.TestCase):
    stats = "\n".join(f"SVA dummy{i} ante=1 fail=0" for i in range(44))
    stats += "\n" + "".join(f"SVA {name} ante=1 fail=0\n" for name in POOL_CLEAR)

    def test_matrix_requires_dirty_credit_for_every_clear_cause(self):
        mark = "C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0 sva_unexercised=0 cov=0/0 seed=1 bp=0"
        log = f"[job 0 ../smoke/{FAULT}] PASS (0 errors)\n" + self.stats
        args = (run(mark), "matrix", [(0, FAULT)], set())
        self.assertEqual(evidence(log, *args), "POOL_DIRTY_EVIDENCE_MISS")
        for counts in ("0 1 1", "1 0 1", "1 1 0", "2 1 1"):
            dirty = " ".join(f"{name}={count}"
                             for name, count in zip(("reset", "recovery", "start"), counts.split()))
            self.assertEqual(evidence(f"{log}C3_POOL_DIRTY {dirty}", *args),
                             "POOL_DIRTY_EVIDENCE_MISS")
        self.assertEqual(evidence(log.replace("P_POOL_RESET_CLEAR", "unused"), *args),
                         "POOL_CLEAR_MISS")
        full = f"{log}C3_POOL_DIRTY reset=1 recovery=1 start=1"
        self.assertEqual(evidence(full, *args), "PASS")
        self.assertEqual(evidence(f"{full}\nC3_POOL_DIRTY reset=1 recovery=1 start=1", *args),
                         "POOL_DIRTY_EVIDENCE_MISS")
        self.assertEqual(evidence(full, *args, split=True), "SHARD_SIGNATURE_MISS")

    def test_endpoint_requires_marker_and_exact_case_without_bins(self):
        mark = "C3_RESULT PASS jobs=1 job_fail=0 sb_err=0 sva_fail=0 sva_unexercised=3 cov=0/103 seed=1 bp=0"
        job = f"[job 74 ../full/{ENDPOINT}] PASS (0 errors)"
        positive = f"C3_ENDPOINT_OK {ENDPOINT} observed=65536 idx=65536 count=65536"
        args = (run(mark), "endpoint", [(74, ENDPOINT)], set())
        self.assertEqual(evidence(f"{job}\n{self.stats}{positive}", *args), "ISOLATED_PASS")
        self.assertEqual(evidence(f"{job}\n{self.stats}", *args), "ENDPOINT_SIGNATURE_MISS")
        self.assertEqual(evidence(f"{job.replace('74', '75')}\n{self.stats}{positive}", *args),
                         "CASE_IDENTITY_MISS")
        self.assertEqual(evidence(f"{job}\n{self.stats}{positive}\nC3_BIN max_actions_65536", *args),
                         "BIN_IDENTITY_MISS")

    def test_fault_requires_exact_named_failure_and_recovery_with_no_bins(self):
        mark = "C3_RESULT FAIL jobs=2 job_fail=0 sb_err=0 sva_fail=1 sva_unexercised=1 cov=0/102 seed=1 bp=0"
        jobs = f"[job 0 ../smoke/{FAULT}] PASS (0 errors)\n" * 2
        positive = (self.stats + "SVA_FAIL P_B_ID_MATCH\nSVA P_B_ID_MATCH ante=2 fail=1\n"
                    "C3_FAULT_RECOVERY_OK bad_bid=1 fault_hold=1 recovered=1")
        args = (run(mark, 1), "fault", [(0, FAULT)] * 2, set())
        self.assertEqual(evidence(jobs + positive, *args), "EXPECTED_FAULT_RECOVERED")
        self.assertEqual(evidence(jobs + positive.replace("P_B_ID_MATCH", "P_B_STABLE"), *args),
                         "FAULT_SIGNATURE_MISS")
        self.assertEqual(evidence(jobs + positive + "\nC3_BIN csr_checks_pass", *args),
                         "BIN_IDENTITY_MISS")

    def test_revision_ledger_rejects_stale_partial_and_modified_evidence(self):
        manifest = {"aggregate_sha256": "fixture", "campaign_sha256": "order",
                    "required_bins_sha256": "bins"}
        revision = Revision("old", False, "source")
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            path = base / "matrix.jsonl"
            log = base / "run.log"
            log.write_text("simulation log\n", encoding="utf-8")
            row = dict(ticket=1, campaign="smoke", **row_inputs(revision, base, manifest, log))
            key = lambda rec: rec["ticket"]
            verify = lambda rev, keys: verified_ledger(path, rev, keys, key, {"smoke": manifest})
            save_ledger(path, [row])
            self.assertEqual(verify(revision, {1}), [row])
            with self.assertRaisesRegex(ValueError, "partial"):
                verify(revision, {1, 2})
            with self.assertRaisesRegex(ValueError, "stale"):
                verify(Revision("new", False, "source"), {1})
            with self.assertRaisesRegex(ValueError, "stale"):
                verify(Revision("old", True, "source"), {1})
            with self.assertRaisesRegex(ValueError, "stale"):
                verify(Revision("old", False, "modified"), {1})
            log.write_text("changed simulation log\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inconsistent evidence"):
                verify(revision, {1})
            clear_ledger(path)
            with self.assertRaises(FileNotFoundError):
                verify(revision, {1})


if __name__ == "__main__":
    unittest.main()
