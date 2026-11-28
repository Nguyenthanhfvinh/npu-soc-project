"""Cross-check against installed P1-02/03/04 R1 modules. Requires preceding folders.

Missing sources are recorded as a SKIP, not an unexplained PASS. To run these
checks on your project, preserve p1/02_pe_array_dataflow, p1/03_scratchpad_dma,
and p1/04_control_csr_integration as siblings of p1/05_performance_has_review.
"""
import importlib.util
from pathlib import Path
import sys
import unittest

P1 = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from performance_reference import budget, WORKLOADS
import performance_reference as perf


def load_module(name, file):
    if not file.exists():
        raise unittest.SkipTest(f"required prior-stage R1 source missing: {file}")
    spec=importlib.util.spec_from_file_location(name,str(file))
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


class CrossStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s2=load_module('npu_p102_ref',P1/'02_pe_array_dataflow'/'systolic_reference.py')
        cls.s3=load_module('npu_p103_ref',P1/'03_scratchpad_dma'/'scratchpad_dma_reference.py')
        cls.s4=load_module('npu_p104_ref',P1/'04_control_csr_integration'/'controller_reference.py')

    def test_all_workloads_against_three_versions(self):
        for name,m,n,k in WORKLOADS:
            with self.subTest(shape=name):
                b=budget(m,n,k,name)
                self.assertEqual(b.compute_valid_k_cycles,self.s2.ideal_cycles(m,n,k,dim=8,chunk=64))
                s=self.s3.shapes(m,n,k)
                self.assertEqual((s['output_tiles'],s['k_chunks']),(b.tiles,b.k_chunks))
                self.assertEqual((s['a_size'],s['b_size'],s['c_size']),
                                 (b.packed_a_bytes,b.packed_b_bytes,b.packed_c_bytes))
                # Page-aligned disjoint regions ensure standard 16-beat bursts; use generous regions.
                A,B,C=0x10000000,0x20000000,0x30000000
                p=self.s3.dma_plan(m,n,k,A,B,C)
                c=self.s4.JobConfig(m,n,k,A,B,C)
                self.assertEqual(self.s4.validate_job(c),self.s4.ErrorCode.NONE)
                stages=self.s4.job_actions(c)
                self.assertEqual(len(stages),b.action_count)
                self.assertEqual(len(p),len(stages))
                for x,y in zip(p,stages):
                    self.assertEqual((x.kind,x.tile,x.chunk,x.addr,x.size),
                                     (y.kind,y.tile,y.chunk,y.addr,y.size))
                count=sum(len(self.s3.bursts(x.addr,x.size)) for x in p
                          if x.kind in ('READ_A','READ_B','WRITE_C'))
                self.assertEqual(count,b.bursts_at_page_aligned_bases)

    def test_burst_4k_boundary_caveat(self):
        aligned=self.s3.bursts(0x10000000,512)
        boundary=self.s3.bursts(0x10000FF8,512)
        self.assertEqual(len(aligned),4)
        self.assertGreater(len(boundary),len(aligned))
        self.assertEqual(sum(x.byte_count for x in boundary),512)
        for x in boundary:
            self.assertLessEqual((x.addr % 4096)+x.byte_count,4096)
            self.assertLessEqual(x.beats,16)

    def test_controller_rejects_too_many_actions(self):
        cfg=self.s4.JobConfig(1024,256,4096,0x10000000,0x20000000,0x30000000)
        self.assertEqual(self.s4.validate_job(cfg),self.s4.ErrorCode.BAD_DIM)

    def test_controller_limits_and_action_cap_boundaries(self):
        self.assertEqual((perf.MAX_M,perf.MAX_N,perf.MAX_K,perf.MAX_ACTIONS),
                         (self.s4.MAX_M,self.s4.MAX_N,self.s4.MAX_K,self.s4.MAX_ACTIONS))
        self.assertEqual((perf.D,perf.K_TILE,perf.AXI_BEAT_BYTES,perf.MAX_BURST_BEATS),
                         (self.s3.D,self.s3.K_TILE,self.s3.AXI_BEAT_BYTES,self.s3.MAX_BURST_BEATS))
        cases=[(1024,1,1,True),(1025,1,1,False),
               (1,256,1,True),(1,257,1,False),
               (1024,128,640,True),(1024,128,641,False)]
        for m,n,k,accepted in cases:
            with self.subTest(shape=(m,n,k)):
                b=budget(m,n,k)
                cfg=self.s4.JobConfig(m,n,k,0x10000000,0x20000000,0x30000000)
                self.assertEqual(b.accepted_by_p104_limits,accepted)
                self.assertEqual(self.s4.validate_job(cfg)==self.s4.ErrorCode.NONE,accepted)
        self.assertEqual(budget(1024,128,640).action_count,65536)


if __name__=='__main__': unittest.main()
