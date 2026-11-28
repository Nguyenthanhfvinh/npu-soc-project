"""A reference rerun cannot replace protected CPU, HAL or RTL execution evidence."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from csr_width.current_delivery import reference_refresh_changes


class ReferenceRefreshTests(unittest.TestCase):
    def test_accepts_only_the_four_reference_report_trees_and_fpga(self):
        paths = [
            'p2/05_soc_integration_verification/reports/regression.json',
            'p3/01_golden_model_vectors/reports/unit_normal.txt',
            'p3/02_quantized_mlp_cnn/reports/live_optimized.json',
            'p3/03_systemc_tlm_vp/reports/verification.json',
            'fpga/vcu118/reports/verification.json',
        ]
        result = reference_refresh_changes(dict.fromkeys(paths, 'old'), dict.fromkeys(paths, 'new'))
        self.assertEqual(result, sorted(paths[:-1]))

    def test_rejects_changed_protected_evidence(self):
        for path in ('p4/reports/normal.json',
                     'p4/platform_integration/reports/verification.json',
                     'p3/04_trained_workloads/reports/verification.json',
                     'platform/cheshire_v0/reports/verification.json'):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Protected'):
                reference_refresh_changes({path: 'old'}, {path: 'new'})

    def test_rejects_added_and_removed_protected_artifacts(self):
        path = 'p4/reports/verification.json'
        with self.assertRaises(ValueError):
            reference_refresh_changes({}, {path: 'new'})
        with self.assertRaises(ValueError):
            reference_refresh_changes({path: 'old'}, {})

    def test_rejects_prefix_lookalikes(self):
        path = 'p3/02_quantized_mlp_cnn/reports_other/verification.json'
        with self.assertRaises(ValueError):
            reference_refresh_changes({path: 'old'}, {path: 'new'})


if __name__ == '__main__':
    unittest.main()
