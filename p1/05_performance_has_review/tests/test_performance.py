"""Independent invariants and handwritten checkpoints for the P1-05 analytical model."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from performance_reference import budget, estimate_at_mhz, write_report, WORKLOADS
import tempfile


class PerformanceBudgetTests(unittest.TestCase):
    def test_fc_golden(self):
        b=budget(1,10,1352)
        self.assertEqual((b.tiles,b.k_chunks,b.macs,b.action_count),(2,22,13520,136))
        self.assertEqual((b.compute_valid_k_cycles,b.dma_beats,b.collect_cycles),(3320,5696,64))
        self.assertEqual((b.total_valid_k_cycles,b.total_fixed_k_cycles),(9080,9192))
        self.assertEqual((b.packed_a_bytes,b.packed_b_bytes,b.packed_c_bytes),(22528,22528,512))
        self.assertEqual(b.dma_bytes,45568)
        self.assertEqual(b.bursts_at_page_aligned_bases,356)

    def test_conv_golden(self):
        b=budget(676,8,9)
        self.assertEqual((b.tiles,b.k_chunks,b.action_count),(85,1,425))
        self.assertEqual((b.compute_valid_k_cycles,b.dma_beats,b.collect_cycles),(1955,13600,2720))
        self.assertEqual((b.total_valid_k_cycles,b.total_fixed_k_cycles),(18275,22950))
        self.assertEqual(b.dma_bytes,108800)
        self.assertEqual(b.macs,48672)

    def test_other_workloads(self):
        self.assertEqual(budget(32,16,128).total_valid_k_cycles,3808)
        self.assertEqual(budget(64,64,64).total_valid_k_cycles,17280)
        self.assertEqual(budget(8,8,1).compute_valid_k_cycles,15)
        self.assertEqual(budget(8,8,1).compute_fixed_k_cycles,78)

    def test_selected_mlp_and_cnn_layer_budgets(self):
        # The selected MLP is FC(784,128) -> FC(128,10), batch size 1.
        mlp1=budget(1,128,784)
        mlp2=budget(1,10,128)
        self.assertEqual((mlp1.macs,mlp1.dma_bytes,mlp1.total_valid_k_cycles,
                          mlp1.total_fixed_k_cycles),(100352,217088,43104,43872))
        self.assertEqual((mlp2.macs,mlp2.dma_bytes,mlp2.total_valid_k_cycles),
                         (1280,4608,952))
        self.assertEqual((mlp1.macs+mlp2.macs,mlp1.dma_bytes+mlp2.dma_bytes,
                          mlp1.total_valid_k_cycles+mlp2.total_valid_k_cycles,
                          mlp1.total_fixed_k_cycles+mlp2.total_fixed_k_cycles),
                         (101632,221696,44056,44824))
        conv=budget(676,8,9)
        fc=budget(1,10,1352)
        self.assertEqual((conv.macs+fc.macs,conv.dma_bytes+fc.dma_bytes,
                          conv.total_valid_k_cycles+fc.total_valid_k_cycles,
                          conv.total_fixed_k_cycles+fc.total_fixed_k_cycles),
                         (62192,154368,27355,32142))
        reported={(m,n,k) for _,m,n,k in WORKLOADS}
        self.assertTrue({(1,128,784),(1,10,128),(676,8,9),(1,10,1352)} <= reported)

    def test_accounting_identities(self):
        for name,m,n,k in WORKLOADS:
            with self.subTest(name=name):
                b=budget(m,n,k,name)
                self.assertEqual(b.dma_bytes,b.packed_a_bytes+b.packed_b_bytes+b.packed_c_bytes)
                self.assertEqual(b.dma_beats*8,b.dma_bytes)
                self.assertEqual(b.total_valid_k_cycles,b.compute_valid_k_cycles+b.dma_beats+b.collect_cycles)
                self.assertGreaterEqual(b.compute_fixed_k_cycles,b.compute_valid_k_cycles)
                self.assertEqual(b.action_count,b.tiles*(3*b.k_chunks+2))
                self.assertLessEqual(b.effective_pe_util_total,b.effective_pe_util_compute)
                self.assertTrue(b.accepted_by_p104_limits)

    def test_shape_command_cap(self):
        self.assertFalse(budget(1025,8,9).accepted_by_p104_limits)
        self.assertFalse(budget(8,257,9).accepted_by_p104_limits)
        self.assertFalse(budget(1024,256,4096).accepted_by_p104_limits)

    def test_invalid_inputs(self):
        for args in ((1.2,8,9),(True,8,9),(0,8,9),(8,8,4097),('8',8,9)):
            with self.subTest(args=args), self.assertRaises(ValueError): budget(*args)
        for f in (0, -5, float('inf'), float('nan'), True):
            with self.subTest(f=f), self.assertRaises(ValueError): estimate_at_mhz(budget(8,8,9),f)

    def test_clock_calculation(self):
        b=budget(1,10,1352)
        e=estimate_at_mhz(b,100)
        self.assertAlmostEqual(e['ideal_valid_k_us'],90.8)
        self.assertAlmostEqual(e['ideal_valid_k_gmac_per_s'],13520*100/(9080*1000))

    def test_report_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            a=write_report(folder)
            csv1=(folder/'P1_05_BUDGET.csv').read_bytes()
            json1=(folder/'P1_05_BUDGET.json').read_bytes()
            b=write_report(folder)
            self.assertEqual(a,b)
            self.assertEqual(csv1,(folder/'P1_05_BUDGET.csv').read_bytes())
            self.assertEqual(json1,(folder/'P1_05_BUDGET.json').read_bytes())

    def test_tracked_reports_match_current_model(self):
        tracked=Path(__file__).resolve().parents[1]/'reports'
        with tempfile.TemporaryDirectory() as tmp:
            generated=Path(tmp)
            write_report(generated,100.0)
            for name in ('P1_05_BUDGET.csv','P1_05_BUDGET.json'):
                with self.subTest(name=name):
                    self.assertEqual((tracked/name).read_bytes(),(generated/name).read_bytes())

    def test_invalid_report_clock_does_not_create_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'not-created'
            for clock in (0,float('nan')):
                with self.subTest(clock=clock), self.assertRaises(ValueError):
                    write_report(folder,clock)
                self.assertFalse(folder.exists())


if __name__=='__main__': unittest.main()
