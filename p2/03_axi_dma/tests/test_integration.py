from dataclasses import replace
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from controller_dma_integration import AXIGEMMRunner, CSRController, p
from axi_dma_reference import Signals, periodic_stalls, protocol_trace_check
from csr_reference import Request, OFFSETS as R
from compute_timing_reference import expected_cycles


class IntegrationTests(unittest.TestCase):
    def runner(self,m=1,n=10,k=65,**kwargs):
        a=[[(i*7+t*11)%19-9 for t in range(k)] for i in range(m)]
        b=[[(t*13+j*5)%17-8 for j in range(n)] for t in range(k)]
        ctrl=CSRController(dma_regions=((0x100000,0x800000),))
        return AXIGEMMRunner(a,b,controller=ctrl,**kwargs)

    def advance(self,runner,kind):
        while runner.controller.current_action.kind!=kind:
            runner.step()

    def test_full_fc_cnn_and_tails_use_actual_axi_data_and_compute(self):
        for m,n,k in ((1,10,1352),(676,8,9),(17,19,65),(8,8,1)):
            with self.subTest(shape=(m,n,k)):
                runner=self.runner(m,n,k)
                self.assertEqual(runner.run(),runner.golden)
                t,q=runner.s['output_tiles'],runner.s['k_chunks']
                self.assertEqual(runner.internal_cycles,expected_cycles(m,n,k))
                self.assertEqual(runner.dma_cycles,t*(136*q+34))
                self.assertEqual(len(runner.sessions),t*(2*q+1))
                self.assertEqual(len(runner.commands),len(runner.expected_plan))
                self.assertEqual(runner.controller.phase,p.Phase.DONE)

    def test_random_and_dependency_stalls_preserve_gemm(self):
        rng=random.Random(2301)
        def random_policy(session,t):
            return Signals(**{name:rng.randrange(4)!=0 for name in vars(Signals())})
        def dependent(session,t):
            return Signals(aw_ready=session.outputs()['W']['valid'])
        for policy in (lambda session,t:periodic_stalls(t),random_policy,dependent):
            runner=self.runner(dma_policy=policy,compute_stalls={(0,0):{0:3,77:4}})
            self.assertEqual(runner.run(),runner.golden)
            self.assertEqual(sum(c.cycles_stall for c in runner.chunk_info),7)
            self.assertGreaterEqual(runner.modeled_cycles,expected_cycles(1,10,65,7)+2*(136*2+34))

    def test_8byte_aligned_page_edge_bases_match_golden(self):
        runner=self.runner(1,10,65,bases=(0x100ff8,0x400ff8,0x700ff8))
        self.assertEqual(runner.run(),runner.golden)
        self.assertTrue(any(session.bursts[0].beats==1 for session in runner.sessions))
        self.assertGreater(runner.dma_cycles,2*(136*2+34))

    def test_read_buffer_commits_only_after_entire_stage(self):
        runner=self.runner(k=1)
        runner.begin_dma()
        for _ in range(17):
            runner.tick_dma()
        self.assertEqual(len(runner.sessions[0].stage_data),128)
        self.assertIsNone(runner.a_spm)
        self.assertEqual(runner.controller.phase,p.Phase.READ_A)
        runner.step()
        self.assertEqual(len(runner.a_spm),512)
        self.assertEqual(runner.controller.phase,p.Phase.READ_B)

    def test_final_bresp_stall_cannot_raise_done(self):
        runner=self.runner(n=1,k=1)
        self.advance(runner,'WRITE_C')
        runner.begin_dma()
        session=runner._active_dma
        while not (session.state=='B' and session.burst_i==1):
            runner.tick_dma()
        for _ in range(9):
            runner.tick_dma(Signals(b_offer=False))
            self.assertEqual(runner.controller.phase,p.Phase.WRITE_C)
            self.assertEqual(runner.controller.irq_status,0)
        runner.tick_dma()
        self.assertEqual(runner.controller.phase,p.Phase.DONE)
        self.assertEqual(runner.controller.irq_status,p.IRQ_DONE)

    def test_read_and_write_faults_stop_future_stages_and_map_abi_errors(self):
        for kind,code in (('READ_A',5),('READ_B',5),('WRITE_C',6)):
            runner=self.runner(n=1,k=1)
            self.advance(runner,kind)
            runner.step(fail=True)
            session=runner.sessions[-1]
            self.assertEqual(len([e for e in session.events if e[0] in ('AR','AW')]),1)
            self.assertEqual(int(runner.controller.error_code),code)
            self.assertEqual(runner.controller.phase,p.Phase.ERROR)
            self.assertEqual(runner.controller.irq_status,p.IRQ_ERROR)
            self.assertIsNone(runner.a_spm)
            with self.assertRaises(ValueError):
                runner.step()

    def test_error_after_first_tile_keeps_partial_c_invalid(self):
        runner=self.runner(k=1,dma_faults={9:{'b_error':{0:'SLVERR'}}})
        self.advance(runner,'WRITE_C')
        runner.step()
        first=runner.memory.image('C')[:256]
        while runner.controller.phase not in (p.Phase.DONE,p.Phase.ERROR):
            runner.step()
        self.assertEqual(runner.controller.phase,p.Phase.ERROR)
        self.assertEqual(runner.memory.image('C')[:256],first)
        self.assertNotEqual(runner.memory.image('C'),runner.golden)
        self.assertEqual(len(runner.memory.write_log),32+16)

    def test_soft_reset_during_dma_drains_only_offered_burst_no_ghost_done(self):
        for kind in ('READ_A','WRITE_C'):
            runner=self.runner(n=1,k=1)
            self.advance(runner,kind)
            runner.begin_dma()
            runner.tick_dma()
            runner.controller.cycle(Request(R['CONTROL'],True,p.CTRL_SOFT_RESET))
            while runner._active_dma is not None:
                runner.tick_dma()
            session=runner.sessions[-1]
            self.assertTrue(session.abort_requested)
            self.assertTrue(session.quiesced)
            self.assertEqual(len([e for e in session.events if e[0] in ('AR','AW')]),1)
            self.assertEqual(runner.controller.phase,p.Phase.IDLE)
            self.assertEqual(runner.controller.irq_status,0)
            self.assertEqual(runner.controller.job_count,0)
            self.assertIsNone(runner.wave)

    def test_soft_reset_before_dma_engine_start_drains_offered_stage(self):
        runner=self.runner(n=1,k=1)
        runner.controller.cycle(Request(R['CONTROL'],True,p.CTRL_SOFT_RESET))
        runner.step()
        self.assertEqual(runner.controller.phase,p.Phase.IDLE)
        self.assertEqual(runner.controller.irq_status,0)
        self.assertEqual(runner.memory.write_log,[])

    def test_hard_reset_and_identical_new_job_reject_stale_dma(self):
        runner=self.runner(n=1,k=1)
        runner.begin_dma();runner.tick_dma()
        runner.controller.cycle(reset=True)
        p.program(runner.controller,runner.cfg)
        runner.controller.write(p.REG_CONTROL,p.CTRL_START)
        before=len(runner.memory.read_log)
        with self.assertRaisesRegex(ValueError,'ownership changed'):
            runner.tick_dma()
        self.assertEqual(len(runner.memory.read_log),before)
        self.assertEqual(runner.controller.phase,p.Phase.READ_A)

    def test_all_five_mutated_action_fields_fail_before_transport_access(self):
        for change in ({'kind':'READ_B'},{'tile':1},{'chunk':1},{'addr':0x100008},{'size':504}):
            class LyingController(CSRController):
                @property
                def current_action(self):
                    action=super().current_action
                    return replace(action,**change) if action is not None and action.kind=='READ_A' else action
            ctrl=LyingController(dma_regions=((0x100000,0x800000),))
            runner=AXIGEMMRunner([[1]],[[1]],controller=ctrl)
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,'mismatch'):
                runner.begin_dma()
            self.assertEqual(runner.memory.read_log,[])
            self.assertEqual(runner.memory.write_log,[])

    def test_malformed_read_last_is_quarantined_without_controller_ack(self):
        runner=self.runner(n=1,k=1,dma_faults={0:{'rlast_override':{(0,15):False}}})
        with self.assertRaisesRegex(RuntimeError,'quarantined'):
            runner.step()
        self.assertFalse(runner.sessions[-1].quiesced)
        self.assertEqual(runner.controller.phase,p.Phase.READ_A)
        self.assertEqual(runner.controller.irq_status,0)
        self.assertIsNone(runner.a_spm)
        self.assertEqual(runner.memory.write_log,[])
        runner.controller.cycle(Request(R['CONTROL'],True,p.CTRL_SOFT_RESET))
        with self.assertRaisesRegex(RuntimeError,'quarantined'):
            runner.tick_dma()
        self.assertEqual(runner.controller.phase,p.Phase.QUIESCE)


if __name__=='__main__':
    unittest.main()
