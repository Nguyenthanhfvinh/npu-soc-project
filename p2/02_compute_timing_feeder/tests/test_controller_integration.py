from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controller_compute_integration import TimingDDRRunner, CSRController, p
from csr_reference import Request, OFFSETS as R
from compute_timing_reference import expected_cycles


class ControllerComputeTests(unittest.TestCase):
    def controller(self):
        return CSRController(dma_regions=((0x100000,0x800000),))

    def runner(self, m=1,n=1,k=65,stalls=None):
        a = [[(i*7+t*11)%19-9 for t in range(k)] for i in range(m)]
        b = [[(t*13+j*5)%17-8 for j in range(n)] for t in range(k)]
        return TimingDDRRunner(a,b,controller=self.controller(),stall_by_chunk=stalls)

    def advance_compute(self, runner):
        while runner.controller.current_action.kind != 'COMPUTE':
            runner.step()

    def test_live_p201_controller_drives_ddr_fc_tails_and_full_cnn(self):
        for m,n,k in ((1,10,1352),(17,19,65),(676,8,9)):
            with self.subTest(shape=(m,n,k)):
                runner = self.runner(m,n,k)
                self.assertEqual(runner.run(), runner.golden)
                self.assertEqual(runner.internal_cycles,expected_cycles(m,n,k))
                self.assertEqual(runner.controller.phase,p.Phase.DONE)
                self.assertEqual(len(runner.commands),len(runner.expected_plan))
                self.assertEqual(sum(cmd.clear_acc for cmd in runner.commands),runner.s['output_tiles'])
                self.assertEqual(sum(chunk.useful_macs for chunk in runner.chunk_info),m*n*k)

    def test_compute_drain_precedes_collect_and_bresp_precedes_job_done(self):
        runner = self.runner(k=1)
        ctrl = runner.controller
        self.advance_compute(runner)
        runner.begin_compute()
        for _ in range(15):  # 1 prime + 14 of 15 waves
            runner.tick_compute()
            self.assertEqual(ctrl.phase,p.Phase.COMPUTE)
            self.assertEqual(ctrl.irq_status,0)
        runner.tick_compute()
        self.assertEqual(ctrl.phase,p.Phase.COLLECT)
        self.assertEqual(runner.memory.write_log,[])
        runner.step()
        self.assertEqual(ctrl.phase,p.Phase.WRITE_C)
        self.assertEqual(ctrl.irq_status,0)
        runner.step()
        self.assertEqual(ctrl.phase,p.Phase.DONE)
        self.assertEqual(ctrl.irq_status,p.IRQ_DONE)

    def test_stalls_hold_controller_action_and_datapath(self):
        runner = self.runner(stalls={(0,0):{0:5,77:7},(0,1):{14:3}})
        runner.run()
        self.assertEqual(runner.internal_cycles,expected_cycles(1,1,65,15))
        self.assertEqual([x.cycles_stall for x in runner.chunk_info],[12,3])

    def test_partial_compute_ce_freeze_then_resume(self):
        runner = self.runner(k=1)
        self.advance_compute(runner)
        runner.begin_compute()
        runner.tick_compute()
        action = runner.controller.current_action
        before = runner.wave.pipeline_state()
        for _ in range(20):
            runner.tick_compute(False)
            self.assertEqual(runner.wave.pipeline_state(),before)
            self.assertEqual(runner.controller.current_action,action)
        self.assertEqual(runner.run(),runner.golden)
        self.assertEqual(runner.internal_cycles,expected_cycles(1,1,1,20))

    def test_soft_reset_mid_wave_drains_no_collect_store_or_done(self):
        runner = self.runner(k=64)
        self.advance_compute(runner)
        runner.begin_compute()
        for _ in range(6):
            runner.tick_compute()
        ctrl = runner.controller
        self.assertFalse(ctrl.cycle(Request(R['CONTROL'],True,p.CTRL_SOFT_RESET)).error)
        self.assertEqual(ctrl.phase,p.Phase.QUIESCE)
        while runner._active_compute is not None:
            runner.tick_compute()
        self.assertEqual(ctrl.phase,p.Phase.IDLE)
        self.assertEqual(ctrl.irq_status,0)
        self.assertEqual(ctrl.job_count,0)
        self.assertEqual(runner.memory.write_log,[])
        self.assertIsNone(runner.wave)
        with self.assertRaises(ValueError):
            runner.tick_compute()

    def test_hard_reset_revokes_compute_event_ownership(self):
        runner = self.runner()
        self.advance_compute(runner)
        runner.begin_compute()
        runner.tick_compute()
        runner.controller.cycle(reset=True)
        with self.assertRaises(ValueError):
            runner.tick_compute()
        self.assertEqual(runner.controller.phase,p.Phase.IDLE)
        self.assertEqual(runner.memory.write_log,[])
        self.assertEqual(runner.controller.irq_status,0)
        # Same configuration/action and repeated JOB_COUNT=1 after reset must
        # not let this old runner complete the newly accepted job.
        p.program(runner.controller,runner.cfg)
        runner.controller.write(p.REG_CONTROL,1)
        runner.controller.complete('READ_A')
        runner.controller.complete('READ_B')
        self.assertEqual(runner.controller.job_count,1)
        with self.assertRaisesRegex(ValueError,'ownership changed'):
            runner.tick_compute()
        self.assertEqual(runner.controller.phase,p.Phase.COMPUTE)

    def test_soft_reset_before_compute_engine_begins_drains_offered_stage(self):
        runner = self.runner(k=1)
        self.advance_compute(runner)
        runner.controller.cycle(Request(R['CONTROL'],True,p.CTRL_SOFT_RESET))
        self.assertEqual(runner.controller.phase,p.Phase.QUIESCE)
        runner.step()  # current COMPUTE was already offered; no later stage
        self.assertEqual(runner.controller.phase,p.Phase.IDLE)
        self.assertEqual(runner.controller.irq_status,0)
        self.assertEqual(runner.memory.write_log,[])
        self.assertIsNone(runner.wave)

    def test_faults_map_existing_codes_and_stop_before_any_c_write(self):
        for kind,code in (('COMPUTE',7),('COLLECT',8)):
            runner = self.runner(k=1)
            while runner.controller.current_action.kind != kind:
                runner.step()
            runner.step(fail=True)
            self.assertEqual(int(runner.controller.error_code),code)
            self.assertEqual(runner.controller.phase,p.Phase.ERROR)
            self.assertEqual(runner.memory.write_log,[])
            self.assertEqual(runner.controller.irq_status,p.IRQ_ERROR)

    def test_no_compute_before_both_loads_or_collect_before_last_k(self):
        runner = self.runner()
        with self.assertRaises(ValueError):
            runner.begin_compute()
        runner.step()  # READ_A only
        with self.assertRaises(ValueError):
            runner.begin_compute()
        runner.step()  # READ_B
        runner.controller.complete('COMPUTE')  # deliberately bypass wave work
        runner.step()  # second READ_A
        runner.step()  # second READ_B
        runner.controller.complete('COMPUTE')  # bypass again, no valid accumulated result
        with self.assertRaisesRegex(ValueError,'COLLECT before final'):
            runner.step()
        self.assertEqual(runner.memory.write_log,[])

    def test_early_controller_advance_cannot_commit_stale_compute(self):
        runner = self.runner(k=1)
        self.advance_compute(runner)
        runner.begin_compute()
        runner.controller.complete('COMPUTE')  # mutation: controller advanced too early
        with self.assertRaises(ValueError):
            runner.step()
        self.assertEqual(runner.memory.write_log,[])

    def test_invalid_shape_and_rejected_dma_range_cannot_launch(self):
        ctrl = self.controller()
        cfg = p.JobConfig(1025,1,1,0x100000,0x400000,0x700000)
        p.program(ctrl,cfg)
        self.assertFalse(ctrl.cycle(Request(R['CONTROL'],True,1)).error)
        self.assertEqual(ctrl.phase,p.Phase.ERROR)
        self.assertEqual(ctrl.error_code,p.ErrorCode.BAD_DIM)
        ctrl = CSRController(dma_regions=((0x100000,0x100200),))
        with self.assertRaises(ValueError):
            TimingDDRRunner([[1]],[[1]],controller=ctrl)
        self.assertEqual(ctrl.error_code,9)
        self.assertEqual(ctrl.actions,())

    def test_mutated_dma_descriptor_rejected_before_any_read(self):
        class BadAddress(CSRController):
            @property
            def current_action(self):
                action = super().current_action
                return replace(action,addr=action.addr+8) if action is not None and action.kind=='READ_A' else action
        runner = TimingDDRRunner([[1]],[[1]],controller=BadAddress(dma_regions=((0x100000,0x800000),)))
        with self.assertRaisesRegex(ValueError,'action mismatch'):
            runner.step()
        self.assertEqual(runner.memory.read_log,[])


if __name__ == '__main__':
    unittest.main()
