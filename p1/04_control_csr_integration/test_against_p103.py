"""Stage-driven P1-04 R1 vs P1-03 R1 DDR/address/data integration tests.

Run: python test_against_p103.py or python -O test_against_p103.py
"""
from dataclasses import replace
import random
import unittest

from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "03_scratchpad_dma"))
import scratchpad_dma_reference as mem
from controller_reference import (
    NPUController, JobConfig, job_actions, Phase, ErrorCode,
    REG_IRQ_STATUS, IRQ_DONE, IRQ_ERROR, REG_CONTROL, CTRL_SOFT_RESET,
)
from controller_ddr_integration import ControllerDDRRunner, action_identity


class FaultyAddressController(NPUController):
    """Mutation test: from tile 1, lie about current_action.addr."""
    @property
    def current_action(self):
        action=super().current_action
        if action is not None and action.tile>=1 and action.kind in ('READ_A','READ_B','WRITE_C'):
            return replace(action,addr=0)
        return action


class IntegrationTests(unittest.TestCase):
    def test_32_shapes_verify_every_stage_and_ddr(self):
        rng=random.Random(1407)
        shapes=[(1,10,1352),(17,19,21),(8,8,64),(1,1,4096)]
        for _ in range(28):
            shapes.append((rng.randrange(1,33),rng.randrange(1,33),rng.randrange(1,193)))
        for m,n,k in shapes:
            with self.subTest(shape=(m,n,k)):
                rng2=random.Random(m*100000+n*100+k)
                a=[[rng2.randrange(-128,128) for _ in range(k)] for _ in range(m)]
                b=[[rng2.randrange(-128,128) for _ in range(n)] for _ in range(k)]
                runner=ControllerDDRRunner(a,b)
                # All five fields verified at EACH stage inside .step(),
                # and the same action's address drives AddressedDDR.
                got=runner.run()
                self.assertEqual(got,runner.golden)
                self.assertEqual(runner.controller.phase,Phase.DONE)
                self.assertEqual(len(runner.executed),len(runner.expected_plan))
                self.assertEqual([item[0] for item in runner.executed],
                                 [action_identity(x) for x in runner.expected_plan])
                self.assertEqual(len(runner.memory.read_log),2*runner.s['output_tiles']*runner.s['k_chunks'])
                self.assertEqual(len(runner.memory.write_log),runner.s['output_tiles'])
                self.assertEqual(runner.controller.read(REG_IRQ_STATUS),IRQ_DONE)

    def test_full_cnn_conv_shape_676x8x9(self):
        m,n,k=676,8,9
        a=[[(i*7+t*11)%19-9 for t in range(k)] for i in range(m)]
        b=[[(t*13+j*5)%17-8 for j in range(n)] for t in range(k)]
        runner=ControllerDDRRunner(a,b)
        self.assertEqual(len(runner.expected_plan),85*5)
        packed=runner.run()
        self.assertEqual(mem.unpack_outputs(packed,m,n,k),mem.matmul_golden(a,b))

    def test_mutated_tile_address_fails_before_ddr_access(self):
        a=[[2,3]]
        b=[[1,2,3,4,5,6,7,8,9,10],[3,4,5,6,7,8,9,10,11,12]]
        r=ControllerDDRRunner(a,b,controller=FaultyAddressController())
        while r.controller.current_action.tile==0:
            r.step()
        prev_reads=len(r.memory.read_log)
        prev_writes=len(r.memory.write_log)
        with self.assertRaisesRegex(ValueError,'controller DMA action mismatch'):
            r.step()
        self.assertEqual(len(r.memory.read_log),prev_reads)
        self.assertEqual(len(r.memory.write_log),prev_writes)
        self.assertNotEqual(r.controller.phase,Phase.DONE)

    def test_read_fault_stops_future_actions(self):
        a=[[1,2,3]];b=[[4],[5],[6]]
        r=ControllerDDRRunner(a,b)
        r.step(fail=True)
        self.assertEqual(r.controller.phase,Phase.ERROR)
        self.assertEqual(r.controller.error_code,ErrorCode.DMA_READ_ERROR)
        self.assertEqual(len(r.executed),1)
        self.assertEqual(r.memory.write_log,[])
        with self.assertRaisesRegex(ValueError,'no action in flight'):
            r.step()

    def test_fault_after_first_output_tile_no_following_write(self):
        a=[[1]];b=[[j for j in range(10)]]
        r=ControllerDDRRunner(a,b)
        while r.controller.current_action.tile==0:
            r.step()
        self.assertEqual(len(r.memory.write_log),1)
        r.step(fail=True)
        self.assertEqual(r.controller.phase,Phase.ERROR)
        self.assertEqual(r.memory.image('C')[256:],bytes([0xA5])*256)
        self.assertEqual(len(r.memory.write_log),1)
        self.assertNotEqual(r.memory.image('C'),r.golden)

    def test_write_fault_stops_without_done(self):
        r=ControllerDDRRunner([[4]],[[5]])
        while r.controller.current_action.kind!='WRITE_C':
            r.step()
        r.step(fail=True)
        self.assertEqual(r.controller.error_code,ErrorCode.DMA_WRITE_ERROR)
        self.assertEqual(r.memory.write_log,[])
        self.assertEqual(r.controller.read(REG_IRQ_STATUS),IRQ_ERROR)

    def test_reset_during_read_drains_one_action_and_stops(self):
        r=ControllerDDRRunner([[2]],[[3]])
        r.step(reset=True)
        self.assertEqual(r.controller.phase,Phase.IDLE)
        self.assertEqual(len(r.executed),1)
        self.assertEqual(len(r.memory.read_log),1)
        self.assertEqual(r.memory.write_log,[])
        with self.assertRaisesRegex(ValueError,'no action in flight'): r.step()

    def test_reset_during_write_drains_no_done(self):
        r=ControllerDDRRunner([[2]],[[3]])
        while r.controller.current_action.kind!='WRITE_C':
            r.step()
        r.step(reset=True)
        self.assertEqual(r.controller.phase,Phase.IDLE)
        self.assertEqual(len(r.memory.write_log),1)
        self.assertEqual(r.controller.read(REG_IRQ_STATUS),0)
        # Physical output may have been written, but reset invalidates the job.


    def test_corrupt_each_action_field_detected(self):
        for key, value in [('kind','READ_B'),('tile',1),('chunk',1),('addr',0x100200),('size',256)]:
            with self.subTest(key=key):
                r=ControllerDDRRunner([[1]],[[2]])
                original=r.controller.current_action
                fake=replace(original,**{key:value})
                # Patch only the *presented* current_action; immutable action
                # queue remains sound. This detects incomplete cross-checkers.
                class CorruptController(NPUController):
                    @property
                    def current_action(self):
                        return fake
                c=CorruptController()
                # Keep original legitimately programmed state.
                c.__dict__.update(r.controller.__dict__)
                r.controller=c
                with self.assertRaisesRegex(ValueError,'controller DMA action mismatch'):
                    r.step()
                self.assertEqual(r.memory.read_log,[])
                self.assertEqual(r.memory.write_log,[])

    def test_ddr_payload_corruption_detected_by_golden(self):
        a=[[1,2,3]]
        b=[[4],[5],[6]]
        r=ControllerDDRRunner(a,b)
        # Corrupt a valid operand, not an ignored padding byte.
        r.memory.regions['A'][1][0]=9
        with self.assertRaisesRegex(ValueError,'independent logical GEMM'):
            r.run()
        self.assertEqual(r.controller.phase,Phase.DONE)
        self.assertNotEqual(r.memory.image('C'),r.golden)

    def test_bad_shape_controller_rejects_before_any_ddr(self):
        c=NPUController()
        cfg=JobConfig(1025,1,1,0x100000,0x400000,0x700000)
        self.assertEqual(c.phase,Phase.IDLE)
        from controller_reference import program,CTRL_START
        program(c,cfg); c.write(REG_CONTROL,CTRL_START)
        self.assertEqual(c.phase,Phase.ERROR)
        self.assertEqual(c.error_code,ErrorCode.BAD_DIM)
        self.assertIsNone(c.current_action)


if __name__=='__main__':
    unittest.main(verbosity=2)
