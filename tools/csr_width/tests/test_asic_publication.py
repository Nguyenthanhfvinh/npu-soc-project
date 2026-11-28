"""Central publication must verify ASIC records and retain their academic scope."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from csr_width.current_delivery import asic_reference, queue_cpu_reference, summary_json


class AsicPublicationTests(unittest.TestCase):
    def test_reads_json_after_human_verifier_output(self):
        value = {'baseline_status': 'PASS_EDUCATIONAL_BASELINE'}
        self.assertEqual(summary_json('physical integrity PASS\n' + json.dumps(value, indent=2)), value)

    def test_rejects_truncated_or_wrong_kind_of_json(self):
        for output in ('{\n"baseline_status":', '{"status":"PASS"}', 'PASS only'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                summary_json(output)

    def fixture(self, root, **updates):
        data = dict(checked_utc='old', baseline_status='PASS_EDUCATIONAL_BASELINE',
                    physical_signoff=False, tapeout_ready=False, scope='academic test fixture')
        data.update(updates)
        path = root / 'asic/reports/STATUS.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(data))
        (root / 'asic/summarize.py').write_text('# fixture collector')
        return data

    def test_rejects_a_failing_verifier(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            result = subprocess.CompletedProcess([], 1, '', 'source stale')
            with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                with self.assertRaisesRegex(ValueError, 'verification failed'):
                    asic_reference(root)

    def test_rejects_stale_canonical_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = self.fixture(root)
            live = dict(data, scope='changed stage scope')
            result = subprocess.CompletedProcess([], 0, json.dumps(live), '')
            with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                with self.assertRaisesRegex(ValueError, 'differs'):
                    asic_reference(root)

    def test_rejects_tapeout_or_physical_signoff_claim(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = self.fixture(root, tapeout_ready=True)
            result = subprocess.CompletedProcess([], 0, json.dumps(data), '')
            with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                with self.assertRaisesRegex(ValueError, 'scope'):
                    asic_reference(root)

    def test_only_the_check_timestamp_may_differ(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = self.fixture(root)
            result = subprocess.CompletedProcess([], 0, json.dumps(dict(data, checked_utc='new')), '')
            with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                reference = asic_reference(root)
            self.assertEqual(reference['baseline_status'], 'PASS_EDUCATIONAL_BASELINE')
            self.assertFalse(reference['physical_signoff'])
            self.assertFalse(reference['tapeout_ready'])

    def test_retains_separate_pvt_and_mapping_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            proof = dict(status='PASS_EQY_PDR', physical_signoff=False,
                         initial_state_equivalence_proven=False, path='asic/reports/eqy_equivalence.json')
            pvt = dict(status='TIMING_OPEN_THREE_PVT_SAME_RC', physical_signoff=False,
                       multi_rc=False, multi_mode=False, path='asic/reports/pvt.json')
            data = self.fixture(root, mapping_equivalence=proof, library_pvt_timing=pvt)
            result = subprocess.CompletedProcess([], 0, json.dumps(data), '')
            with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                reference = asic_reference(root)
            self.assertEqual(reference['equivalence'], proof)
            self.assertEqual(reference['library_pvt_timing'], pvt)
            self.assertEqual(reference['baseline_status'], 'PASS_EDUCATIONAL_BASELINE')

    def test_rejects_stale_supplemental_evidence(self):
        for field in ('mapping_equivalence', 'library_pvt_timing'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                data = self.fixture(root, **{field: dict(status='STALE', physical_signoff=False)})
                result = subprocess.CompletedProcess([], 0, json.dumps(data), '')
                with patch('csr_width.current_delivery.subprocess.run', return_value=result):
                    with self.assertRaisesRegex(ValueError, 'supplemental evidence is stale'):
                        asic_reference(root)


class CandidateCpuPublicationTests(unittest.TestCase):
    def fixture(self, root):
        record = root/'fpga/vcu118/reports/queue_cut_soc/verification.json'
        record.parent.mkdir(parents=True)
        checkpoint = root/'fpga/vcu118/build/npu_vcu118_closure_a.dcp'
        checkpoint.parent.mkdir(parents=True)
        checkpoint.write_bytes(b'candidate a')
        execution = root/'fpga/vcu118/reports/closure_a_execution.json'
        execution.write_text('{"candidate":"a"}')
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        row = dict(status='PASS_QUEUE_CUT_SOC_RTL', skip_count=0, physical_signoff=False,
            implementation_stage='closure_a', implementation_checkpoint_sha256=digest(checkpoint),
            inputs={execution.relative_to(root).as_posix(): digest(execution)})
        record.write_text(json.dumps(row))
        return record, checkpoint, row

    def test_preserves_candidate_identity_and_simulation_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            with patch('csr_width.current_delivery.subprocess.run',
                       return_value=subprocess.CompletedProcess([], 0, 'CPU PASS', '')):
                row = queue_cpu_reference(root)
            self.assertEqual(row['implementation_stage'], 'closure_a')
            self.assertFalse(row['physical_signoff'])

    def test_rejects_changed_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, checkpoint, _ = self.fixture(root)
            checkpoint.write_bytes(b'different candidate')
            with patch('csr_width.current_delivery.subprocess.run',
                       return_value=subprocess.CompletedProcess([], 0, 'CPU PASS', '')):
                with self.assertRaisesRegex(ValueError, 'own FPGA checkpoint'):
                    queue_cpu_reference(root)

    def test_cannot_borrow_cpu_result_by_relabeling_a_sibling(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            record, _, row = self.fixture(root)
            other = root/'fpga/vcu118/build/npu_vcu118_closure_b.dcp'
            other.write_bytes(b'candidate b')
            (root/'fpga/vcu118/reports/closure_b_execution.json').write_text('{"candidate":"b"}')
            row.update(implementation_stage='closure_b',
                       implementation_checkpoint_sha256=hashlib.sha256(other.read_bytes()).hexdigest())
            record.write_text(json.dumps(row))
            with patch('csr_width.current_delivery.subprocess.run',
                       return_value=subprocess.CompletedProcess([], 0, 'CPU PASS', '')):
                with self.assertRaisesRegex(ValueError, 'own FPGA checkpoint'):
                    queue_cpu_reference(root)


if __name__ == '__main__':
    unittest.main()
