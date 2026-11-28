from pathlib import Path
import subprocess
import sys
import unittest

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from generate_reports import report_bytes,make_report
from controller_dma_integration import AXIGEMMRunner,CSRController


class ReportTests(unittest.TestCase):
    def test_committed_report_bytes_and_cli_check(self):
        self.assertEqual((HERE/'reports/P2_03_PERF_REPORT.json').read_bytes(),report_bytes())
        subprocess.run([sys.executable,str(HERE/'generate_reports.py'),'--check'],check=True,capture_output=True,text=True)
        report=make_report()
        self.assertEqual((report['read_512_cycles'],report['write_256_cycles']),(68,34))
        self.assertEqual([case['serial_subtotal'] for case in report['cases']],[9482,19295,3976,18048])

    def test_matrix_workload_report_matches_full_installed_execution(self):
        report=make_report()
        for row in report['cases'][2:]:
            m,n,k=map(int,row['shape'].split('x'))
            a=[[1]*k for _ in range(m)]
            b=[[-2]*n for _ in range(k)]
            ctrl=CSRController(dma_regions=((0x100000,0x800000),))
            runner=AXIGEMMRunner(a,b,controller=ctrl)
            self.assertEqual(runner.run(),runner.golden)
            self.assertEqual(runner.internal_cycles,row['p2_02_compute_collector'])
            self.assertEqual(runner.dma_cycles,row['p2_03_dma_no_stall'])
            self.assertEqual(runner.modeled_cycles,row['serial_subtotal'])


if __name__=='__main__':
    unittest.main()
