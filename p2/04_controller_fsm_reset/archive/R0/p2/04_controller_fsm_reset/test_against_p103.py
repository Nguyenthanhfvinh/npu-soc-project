"""Optional cross-check against project-installed P1-03 R1 dma_plan.
Usage from project root: python p2/04_controller_fsm_reset/test_against_p103.py
Requires the P1-03 R1 source and WILL ERROR instead of silently skipping it.
"""
import importlib.util, pathlib, sys, unittest, os
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
from controller_fsm_reference import Job, Controller, Completion, State


def find_p103():
    possibilities = [ROOT/'p1/03_scratchpad_dma/scratchpad_dma_reference.py']
    if os.getenv('P103_PATH'):
        possibilities.insert(0, pathlib.Path(os.environ['P103_PATH']))
    for p in possibilities:
        if p.is_file(): return p
    raise FileNotFoundError('Need installed p1/03_scratchpad_dma/scratchpad_dma_reference.py (R1)')


def load_model():
    p=find_p103()
    spec=importlib.util.spec_from_file_location('p103_reference',p)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    return m

class CrossCheckP103(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.p103=load_model()
    def check_shape(self,m,n,k):
        p=self.p103
        s=p.shapes(m,n,k)
        a=0x200000;b=a+s['a_size']+0x1000;c=b+s['b_size']+0x1000
        j=Job(m,n,k,a,b,c)
        expected=p.dma_plan(m,n,k,a,b,c)
        controller=Controller();controller.start(j)
        observed=[]
        while controller.state == State.RUN:
            act=controller.step(ready=True)
            observed.append(act.tuple5())
            controller.step(completion=Completion(act.token,act.kind,True,True))
        self.assertEqual(observed,[ (x.kind,x.tile,x.chunk,x.addr,x.size) for x in expected ])
        self.assertEqual(controller.state,State.DONE)
    def test_fc(self):self.check_shape(1,10,1352)
    def test_conv(self):self.check_shape(676,8,9)
    def test_tails(self):self.check_shape(17,19,65)
    def test_k_max(self):self.check_shape(8,8,4096)
    def test_32_deterministic_shapes(self):
        for i in range(32):
            m=1+(i*7)%33;n=1+(i*11)%27;k=1+(i*47)%137
            with self.subTest(m=m,n=n,k=k):self.check_shape(m,n,k)
if __name__=='__main__':unittest.main()
