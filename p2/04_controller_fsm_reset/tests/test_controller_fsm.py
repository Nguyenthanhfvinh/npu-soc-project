import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controller_fsm_reference import *


def recover_with_pins(c):
    pins=IsolationPins(c.inflight.token,True,True,True,True,1,0)
    if c.isolation_edge(pins):raise ValueError("Recovery released before two qualified edges")
    return c.isolation_edge(pins)


def mkjob(m=8,n=8,k=1):
    t=((m+7)//8)*((n+7)//8); q=(k+63)//64
    return Job(m,n,k,0x100000,0x300000,0x500000)


def complete(ctl, success=True, quiesced=True, fault=''):
    a=ctl.inflight
    return ctl.step(completion=Completion(a.token,a.kind,success,quiesced,fault))


def execute(ctl, stop_kind=None):
    while ctl.state==State.RUN:
        a=ctl.step(ready=True)
        if stop_kind and a.kind==stop_kind: return a
        complete(ctl)
    return None

class FSMTests(unittest.TestCase):
    def test_full_job(self):
        c=Controller();c.start(mkjob());execute(c)
        self.assertEqual(c.state,State.DONE)
        self.assertEqual(len(c.completed_actions),5)
        self.assertTrue(c.output_valid)
        self.assertTrue(c.acknowledge('DONE'))
        self.assertEqual(c.state,State.IDLE)
    def test_immutability_under_backpressure(self):
        c=Controller(); c.start(mkjob());a=c.action()
        for _ in range(50):
            self.assertIsNone(c.step(ready=False));self.assertEqual(c.action(),a)
        self.assertEqual(c.step(ready=True),a)
        self.assertIsNone(c.step(ready=True))
    def test_start_while_busy_reject(self):
        c=Controller();c.start(mkjob());a=c.action()
        self.assertFalse(c.start(mkjob(8,8,65)));self.assertTrue(c.reject)
        self.assertEqual(c.action(),a)
    def test_start_after_done_requires_ack(self):
        c=Controller();c.start(mkjob());execute(c)
        self.assertFalse(c.start(mkjob()));self.assertTrue(c.acknowledge('DONE'))
        self.assertTrue(c.start(mkjob()))
    def test_issue_sequence_matches_p103_shape(self):
        c=Controller();j=mkjob(1,10,1352);c.start(j)
        kinds=[];actions=[]
        while c.state==State.RUN:
            a=c.step(ready=True);kinds.append(a.kind);actions.append(a.tuple5());complete(c)
        self.assertEqual(len(actions),2*(3*22+2))
        self.assertEqual(actions[0],('READ_A',0,0,j.a_base,512))
        self.assertEqual(actions[1],('READ_B',0,0,j.b_base,512))
        self.assertEqual(actions[2],('COMPUTE',0,0,-1,0))
        self.assertEqual(actions[66],('COLLECT',0,-1,-1,256))
        self.assertEqual(actions[67],('WRITE_C',0,-1,j.c_base,256))
        self.assertEqual(actions[68],('READ_A',1,0,j.a_base+22*512,512))
    def test_cnn_676_action_count(self):
        c=Controller();c.start(mkjob(676,8,9));execute(c)
        self.assertEqual(len(c.completed_actions),425)
        self.assertEqual(c.state,State.DONE)
    def test_no_done_before_write_b_response(self):
        c=Controller();c.start(mkjob());
        for _ in range(4):c.step(ready=True);complete(c)
        self.assertEqual(c.action().kind,'WRITE_C')
        c.step(ready=True)
        for _ in range(200):self.assertFalse(c.done_pending)
        self.assertEqual(c.state,State.RUN)
        complete(c);self.assertTrue(c.done_pending)
    def test_abort_pending_unaccepted(self):
        c=Controller();c.start(mkjob());old=c.action()
        c.soft_reset();self.assertEqual(c.state,State.QUIESCE)
        self.assertTrue(c.stage_valid)
        self.assertEqual(c.action(),old)
        self.assertIsNone(c.step(ready=False))
        self.assertEqual(c.step(ready=True),old)
        self.assertTrue(complete(c))
        self.assertEqual(c.state,State.IDLE)
        self.assertFalse(c.stage_valid)
    def test_abort_mid_read_no_next_stage(self):
        c=Controller();c.start(mkjob(1,10,1352));a=c.step(ready=True)
        c.soft_reset()
        self.assertEqual(c.state,State.QUIESCE)
        self.assertTrue(c.abort_to_adapter)
        self.assertIsNone(c.step(ready=True))
        self.assertTrue(complete(c))
        self.assertEqual(c.state,State.IDLE)
        self.assertFalse(c.output_valid)
    def test_abort_mid_write_no_ghost_done(self):
        c=Controller();c.start(mkjob());execute(c,stop_kind='WRITE_C')
        saved=c.inflight;c.soft_reset();complete(c)
        self.assertEqual(c.state,State.IDLE);self.assertFalse(c.done_pending)
        c.start(mkjob())
        self.assertFalse(c.step(completion=Completion(saved.token,saved.kind,True,True)))
        self.assertEqual(c.state,State.RUN)
    def test_error_read_clean(self):
        c=Controller();c.irq_enable_error=True;c.start(mkjob());c.step(ready=True)
        complete(c,False,True,'RRESP_SLVERR')
        self.assertEqual(c.state,State.ERROR);self.assertTrue(c.irq)
        self.assertFalse(c.output_valid)
        self.assertFalse(c.start(mkjob()))
        self.assertTrue(c.acknowledge('ERROR'));self.assertEqual(c.state,State.IDLE)
    def test_error_write_clean(self):
        c=Controller();c.start(mkjob());execute(c,stop_kind='WRITE_C')
        complete(c,False,True,'BRESP_DECERR')
        self.assertEqual(c.state,State.ERROR);self.assertFalse(c.done_pending)
    def test_fault_hold_no_rearm_without_external_proof(self):
        c=Controller();c.start(mkjob());c.step(ready=True)
        complete(c,False,False,'BAD_RLAST')
        self.assertEqual(c.state,State.FAULT_HOLD);self.assertTrue(c.abort_to_adapter)
        self.assertFalse(c.start(mkjob()))
        self.assertFalse(c.acknowledge('ERROR'))
        c.soft_reset();self.assertEqual(c.state,State.FAULT_HOLD)
        self.assertFalse(c.isolation_edge())
        self.assertTrue(recover_with_pins(c))
        self.assertEqual(c.state,State.IDLE)
    def test_fault_hold_without_reset_to_error_after_proof(self):
        c=Controller();c.start(mkjob());c.step(ready=True)
        complete(c,False,False,'EARLY_RLAST')
        self.assertTrue(recover_with_pins(c))
        self.assertEqual(c.state,State.ERROR)
        self.assertTrue(c.acknowledge('ERROR'))
    def test_stale_token_different_epoch(self):
        c=Controller();c.start(mkjob());old=c.step(ready=True)
        c.soft_reset();complete(c);c.start(mkjob());new=c.step(ready=True)
        self.assertNotEqual(old.token,new.token)
        self.assertFalse(c.step(completion=Completion(old.token,old.kind,True,True)))
        self.assertEqual(c.inflight,new)
    def test_wrong_kind_not_consumed(self):
        c=Controller();c.start(mkjob());a=c.step(ready=True)
        self.assertFalse(c.step(completion=Completion(a.token,'WRITE_C',True,True)))
        self.assertEqual(c.inflight,a)
    def test_irq_level_mask(self):
        c=Controller();c.start(mkjob());execute(c)
        self.assertFalse(c.irq);self.assertTrue(c.done_pending)
        c.irq_enable_done=True;self.assertTrue(c.irq)
        c.irq_enable_done=False;self.assertFalse(c.irq)
    def test_soft_reset_terminal(self):
        c=Controller();c.start(mkjob());execute(c)
        c.soft_reset();self.assertEqual(c.state,State.IDLE)
        self.assertFalse(c.done_pending)
    def test_validation_bounds(self):
        for job in (Job(0,8,1,0,512,1024),Job(1025,8,1,0,512,1024),
                    Job(8,8,4097,0,512,1024), Job(True,8,1,0,512,1024),
                    Job(8,8,1,1,512,1024), Job(8,8,1,0,8,16)):
            with self.subTest(job=job):
                with self.assertRaises(ValueError):Controller().start(job)
    def test_action_cap(self):
        with self.assertRaisesRegex(ValueError,'ACTION_LIMIT'):
            Controller().start(mkjob(1024,256,4096))
    def test_fail_closed_invalid_completion(self):
        c=Controller();c.start(mkjob());c.step(ready=True)
        with self.assertRaises(ValueError):
            c.step(completion=Completion(c.inflight.token,'READ_A',1,True))
        self.assertEqual(c.state,State.RUN)
    def test_bad_boolean_ready(self):
        c=Controller();c.start(mkjob())
        with self.assertRaises(ValueError):c.step(ready=1)
    def test_no_massive_precomputed_actions(self):
        c=Controller();c.start(mkjob(1024,256,64))
        self.assertEqual(c.job.action_count,4096*5)
        self.assertEqual(len(c.completed_actions),0)
    def test_fault_then_soft_reset_waits_proof(self):
        c=Controller();c.start(mkjob());c.step(ready=True)
        complete(c,False,False,'PROTOCOL')
        c.soft_reset()
        self.assertEqual(c.state,State.FAULT_HOLD)
        self.assertTrue(c.error_pending)
    def test_read_error_never_collects(self):
        c=Controller();c.start(mkjob(17,19,65))
        c.step(ready=True);complete(c,False,True,'DECERR')
        self.assertEqual(len(c.completed_actions),0)
        self.assertFalse(c.output_valid)

class ReviewR1Regression(unittest.TestCase):
    def test_r1_p1_stale_completion_does_not_swallow_new_handshake(self):
        c=Controller();c.start(mkjob());offer=c.action()
        stale=Completion((offer.token[0]-1, 0),offer.kind,True,True)
        accepted=c.step(ready=True, completion=stale)
        self.assertEqual(accepted,offer)
        self.assertEqual(c.inflight,offer)
        self.assertEqual(c.stale_count,1)
        self.assertFalse(c.stage_valid)
        self.assertIsNone(c.step(ready=True))
        self.assertTrue(complete(c))
        self.assertEqual(c.action().kind,'READ_B')
    def test_r1_p1_stale_completion_on_quiesce_accept(self):
        c=Controller();c.start(mkjob());offered=c.action();c.soft_reset()
        stale=Completion((-1, 0),offered.kind,True,True)
        self.assertEqual(c.step(ready=True,completion=stale),offered)
        self.assertEqual(c.inflight,offered)
        self.assertEqual(c.state,State.QUIESCE)
        self.assertTrue(complete(c))
        self.assertEqual(c.state,State.IDLE)
    def test_r1_p1_stale_completion_during_inflight_keeps_ownership(self):
        c=Controller();c.start(mkjob());a=c.step(ready=True)
        wrong=Completion((a.token[0]-1,a.token[1]),a.kind,True,True)
        self.assertFalse(c.step(ready=True,completion=wrong))
        self.assertEqual(c.inflight,a)
        self.assertEqual(c.index,0)
    def test_r1_p1_reset_pending_offered_valid_stall_held(self):
        c=Controller();c.start(mkjob());a=c.action()
        for _ in range(7): c.step(ready=False)
        c.soft_reset()
        for _ in range(12):
            self.assertEqual(c.state,State.QUIESCE)
            self.assertTrue(c.stage_valid)
            self.assertEqual(c.action(),a)
            self.assertIsNone(c.step(ready=False))
        self.assertEqual(c.step(ready=True),a)
        self.assertFalse(c.stage_valid)
        self.assertEqual(c.inflight,a)
        self.assertFalse(c.done_pending)
        self.assertEqual(c.state,State.QUIESCE)
        self.assertTrue(complete(c))
        self.assertEqual(c.state,State.IDLE)
    def test_r1_p1_reset_repeated_while_stalled_is_idempotent(self):
        c=Controller();c.start(mkjob());a=c.action()
        c.soft_reset();c.step(ready=False);c.soft_reset()
        self.assertEqual(c.action(),a)
        self.assertTrue(c.stage_valid)
    def test_r1_p1_reset_pending_cannot_accept_new_job(self):
        c=Controller();c.start(mkjob());c.soft_reset()
        self.assertFalse(c.start(mkjob()))
        a=c.step(ready=True)
        self.assertEqual(a.kind,'READ_A')
        self.assertTrue(complete(c))
        self.assertFalse(c.reject) # reset clears rejected START
        self.assertTrue(c.start(mkjob()))
    def test_r1_p2_fault_hold_retains_ownership_on_matching_quiesced(self):
        c=Controller();c.start(mkjob());a=c.step(ready=True)
        self.assertTrue(c.step(completion=Completion(a.token,a.kind,False,False,'BAD_RLAST')))
        self.assertEqual(c.state,State.FAULT_HOLD)
        self.assertEqual(c.inflight,a)
        self.assertFalse(c.step(completion=Completion(a.token,a.kind,True,True)))
        self.assertEqual(c.inflight,a)
        self.assertEqual(c.index,0)
        self.assertTrue(c.error_pending)
        self.assertFalse(c.output_valid)
        self.assertFalse(c.start(mkjob()))
    def test_r1_p2_fault_hold_ignores_repeated_complete_until_recovery(self):
        c=Controller();c.start(mkjob());a=c.step(ready=True)
        complete(c,False,False,'PROTOCOL')
        for _ in range(5):
            self.assertFalse(complete(c,True,True))
            self.assertEqual(c.inflight,a)
        self.assertFalse(c.isolation_edge())
        self.assertEqual(c.inflight,a)
        self.assertTrue(recover_with_pins(c))
        self.assertEqual(c.state,State.ERROR)
        self.assertIsNone(c.inflight)
    def test_r1_p2_hold_reset_requires_explicit_proof(self):
        c=Controller();c.start(mkjob());a=c.step(ready=True)
        complete(c,False,False,'UNPROVEN')
        c.soft_reset()
        self.assertEqual(c.state,State.FAULT_HOLD)
        self.assertFalse(complete(c,True,True))
        self.assertEqual(c.inflight,a)
        self.assertFalse(c.isolation_edge())
        self.assertEqual(c.inflight,a)
        self.assertTrue(recover_with_pins(c))
        self.assertEqual(c.state,State.IDLE)
    def test_r1_p2_abort_pending_completion_without_quiesce_enters_hold(self):
        c=Controller();c.start(mkjob());c.soft_reset();a=c.step(ready=True)
        self.assertTrue(c.step(completion=Completion(a.token,a.kind,False,False,'BUS_OWNED')))
        self.assertEqual(c.state,State.FAULT_HOLD)
        self.assertEqual(c.inflight,a)
    def test_r1_p2_reset_clears_irq_enables_in_idle(self):
        c=Controller();c.irq_enable_done=True;c.irq_enable_error=True
        c.soft_reset()
        self.assertFalse(c.irq_enable_done);self.assertFalse(c.irq_enable_error)
    def test_r1_p2_reset_clears_irq_enables_on_terminal(self):
        c=Controller();c.irq_enable_done=True;c.irq_enable_error=True
        c.start(mkjob());execute(c);c.soft_reset()
        self.assertFalse(c.irq_enable_done);self.assertFalse(c.irq_enable_error)
        self.assertFalse(c.done_pending)
    def test_r1_p2_reset_clears_irq_enables_only_after_quiesce(self):
        c=Controller();c.irq_enable_done=True;c.irq_enable_error=True
        c.start(mkjob());c.step(ready=True);c.soft_reset()
        self.assertTrue(c.irq_enable_done);self.assertTrue(c.irq_enable_error)
        complete(c)
        self.assertFalse(c.irq_enable_done);self.assertFalse(c.irq_enable_error)
    def test_r1_p2_done_ack_preserves_rejection_and_irq_mask(self):
        c=Controller();c.irq_enable_done=True;c.start(mkjob());execute(c)
        self.assertFalse(c.start(mkjob()));self.assertTrue(c.reject)
        self.assertTrue(c.acknowledge('DONE'))
        self.assertTrue(c.reject);self.assertTrue(c.irq_enable_done)
        self.assertFalse(c.done_pending)
        self.assertTrue(c.start(mkjob()))
        self.assertTrue(c.reject) # new START does not overwrite sticky W1C event
        self.assertTrue(c.w1c_reject());self.assertFalse(c.reject)
    def test_r1_p2_error_ack_preserves_rejection_and_irq_mask(self):
        c=Controller();c.irq_enable_error=True;c.start(mkjob());a=c.step(ready=True)
        complete(c,False,True,'SLVERR')
        self.assertFalse(c.start(mkjob()))
        self.assertTrue(c.acknowledge('ERROR'))
        self.assertTrue(c.reject);self.assertTrue(c.irq_enable_error)
        self.assertFalse(c.error_pending)
        c.soft_reset();self.assertFalse(c.reject);self.assertFalse(c.irq_enable_error)
    def test_r1_validation_error_precedes_handshake(self):
        c=Controller();c.start(mkjob());a=c.action()
        bad=Completion(a.token,a.kind,1,True)
        with self.assertRaises(ValueError):c.step(ready=True,completion=bad)
        self.assertTrue(c.stage_valid);self.assertIsNone(c.inflight)
        self.assertEqual(c.action(),a)
    def test_r1_no_same_edge_new_accept_and_complete(self):
        c=Controller();c.start(mkjob());a=c.action()
        accepted=c.step(ready=True,completion=Completion(a.token,a.kind,True,True))
        self.assertEqual(accepted,a)
        self.assertEqual(c.index,0)
        self.assertEqual(c.inflight,a)
        self.assertTrue(complete(c))
        self.assertEqual(c.index,1)

if __name__ == '__main__':unittest.main()
