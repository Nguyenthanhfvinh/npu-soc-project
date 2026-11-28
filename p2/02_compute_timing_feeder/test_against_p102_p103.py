"""Cross-stage checks; missing sibling sources SKIP rather than prove a pass.

P102_PATH/P103_PATH/P105_PATH can locate sources outside the project tree.
"""
import importlib.util
import os
from pathlib import Path
import random
import sys
import unittest
from compute_timing_reference import run_gemm, expected_cycles, _pack_chunk

HERE=Path(__file__).resolve()
PROJECT=HERE.parents[2]
def resolve(env, fallback):
    return Path(os.environ[env]) if env in os.environ else PROJECT/fallback

P102=resolve('P102_PATH','p1/02_pe_array_dataflow/systolic_reference.py')
P103=resolve('P103_PATH','p1/03_scratchpad_dma/scratchpad_dma_reference.py')
P105=resolve('P105_PATH','p1/05_performance_has_review/performance_reference.py')

def import_file(name,path):
    if not path.exists():raise unittest.SkipTest(f'optional sibling module not found: {path}')
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    # dataclass annotation lookup requires the module to be registered first.
    sys.modules[name]=obj
    try:
        spec.loader.exec_module(obj)
    except Exception:
        sys.modules.pop(name,None)
        raise
    return obj

class Crosscheck(unittest.TestCase):
    def test_p105_conditional_serialized_budget_reconciliation(self):
        p105=import_file('p105',P105)
        for m,n,k,target in ((1,10,1352,9126),(676,8,9,18445)):
            previous=p105.budget(m,n,k)
            overhead=previous.tiles*(previous.k_chunks+1)
            # Previous total already includes COLLECT. Add only clear + PRIME.
            self.assertEqual(previous.total_valid_k_cycles+overhead,target)
            self.assertEqual(expected_cycles(m,n,k)+previous.dma_beats,target)

    def test_p102_compute(self):
        p102=import_file('p102',P102)
        for m,n,k in ((1,1,1),(1,10,1352),(8,8,64),(9,2,65),(17,19,9)):
            rng=random.Random(m*10000+n*100+k)
            a=[[rng.randrange(-128,128) for _ in range(k)] for _ in range(m)]
            b=[[rng.randrange(-128,128) for _ in range(n)] for _ in range(k)]
            got,cyc,_=run_gemm(a,b)
            exp,ideal=p102.ideal_systolic_gemm(a,b,64,8)
            self.assertEqual(got,exp)
            self.assertEqual(cyc-((m+7)//8)*((n+7)//8)*(1+(k+63)//64+32),ideal)

    def test_p103_packing_and_results(self):
        p103=import_file('p103',P103)
        for m,n,k in ((1,1,1),(1,10,65),(9,2,9),(17,19,21)):
            rng=random.Random(m*100+n*10+k)
            a=[[rng.randrange(-128,128) for _ in range(k)] for _ in range(m)]
            b=[[rng.randrange(-128,128) for _ in range(n)] for _ in range(k)]
            pa,pb=p103.pack_operands(a,b)
            _,_,chunks=run_gemm(a,b)
            self.assertEqual(len(pa),len(chunks)*512)
            self.assertEqual(len(pb),len(chunks)*512)
            q=(k+63)//64; tile=0
            for m0 in range(0,m,8):
                for n0 in range(0,n,8):
                    for ch,k0 in enumerate(range(0,k,64)):
                        ca,cb=_pack_chunk(a,b,m0,n0,k0,k)
                        addr=(tile*q+ch)*512
                        self.assertEqual(ca,pa[addr:addr+512])
                        self.assertEqual(cb,pb[addr:addr+512])
                    tile+=1
            got,_,_=run_gemm(a,b)
            exp=p103.matmul_golden(a,b)
            self.assertEqual(got,exp)

if __name__=='__main__':unittest.main()
