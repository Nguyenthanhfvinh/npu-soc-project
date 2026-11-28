"""Run only after installing P1-03 R1 at ../03_scratchpad_dma.

Cross-check P1-04 full-job command traces vs P1-03 independently constructed
DMA plans. This tests semantic compatibility, not AXI handshake or RTL.
"""
from pathlib import Path
import sys
import random
import unittest

HERE=Path(__file__).resolve().parent
P103=HERE.parent/'03_scratchpad_dma'
if not (P103/'scratchpad_dma_reference.py').exists():
    raise SystemExit(f'P1-03 R1 not found at {P103}; install this package into project p1/ first')
sys.path.insert(0,str(P103))
from scratchpad_dma_reference import dma_plan, pack_operands, run_ddr_scoreboard, matmul_golden, unpack_outputs
from controller_reference import NPUController, JobConfig, job_actions, program, REG_CONTROL, CTRL_START, Phase


class CrossCheck(unittest.TestCase):
    def test_dma_plan_and_controller_32_shapes(self):
        rng=random.Random(1407)
        shapes=[(1,10,1352),(17,19,21),(8,8,64),(1,1,4096)]
        for _ in range(28):
            shapes.append((rng.randrange(1,33),rng.randrange(1,33),rng.randrange(1,193)))
        for m,n,k in shapes:
            with self.subTest(shape=(m,n,k)):
                cfg=JobConfig(m,n,k,0x100000,0x400000,0x700000)
                seq=job_actions(cfg)
                expected=dma_plan(m,n,k,cfg.a_base,cfg.b_base,cfg.c_base)
                self.assertEqual([(t.kind,t.tile,t.chunk,t.addr,t.size) for t in seq],
                                 [(t.kind,t.tile,t.chunk,t.addr,t.size) for t in expected])
                ctrl=NPUController()
                program(ctrl,cfg)
                ctrl.write(REG_CONTROL,CTRL_START)
                self.assertEqual(tuple(ctrl.actions),seq)
                ctrl.run_until_done()
                self.assertEqual(ctrl.phase,Phase.DONE)

    def test_small_end_to_end_addressed_ddr_data(self):
        a=[[2,-1,3],[-4,5,1]]
        b=[[1,3],[2,-5],[-1,4]]
        cfg=JobConfig(2,2,3,0x100000,0x400000,0x700000)
        plan=dma_plan(cfg.m,cfg.n,cfg.k,cfg.a_base,cfg.b_base,cfg.c_base)
        got,ddr=run_ddr_scoreboard(a,b,plan)
        self.assertEqual(unpack_outputs(got,2,2,3),matmul_golden(a,b))
        c=NPUController(); program(c,cfg); c.write(REG_CONTROL,CTRL_START)
        for p103_action in plan:
            self.assertEqual(c.current_action.kind,p103_action.kind)
            c.complete(p103_action.kind)
        self.assertEqual(c.phase,Phase.DONE)
        self.assertEqual(len(ddr.write_log),1)

if __name__=='__main__':
    unittest.main(verbosity=2)
