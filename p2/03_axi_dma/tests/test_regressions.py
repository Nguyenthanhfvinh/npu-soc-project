from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from axi_dma_reference import *


class RegressionTests(unittest.TestCase):
    def session(self,size=256):
        memory=ByteMemory()
        memory.add(0x4000,bytes(size))
        session=DMASession('WRITE_C',0x4000,size,memory,payload=bytes(range(256))[:size])
        return session,memory

    def test_slave_waiting_for_wvalid_before_awready_does_not_deadlock(self):
        session,memory=self.session()
        session.run(lambda _:Signals(aw_ready=session.outputs()['W']['valid']),limit=100)
        self.assertTrue(session.succeeded)
        self.assertEqual(session.cycles,34)
        self.assertEqual(memory.read(0x4000,256),bytes(range(256)))
        self.assertTrue(protocol_trace_check(session.trace))

    def test_w_before_aw_is_buffered_and_committed_once(self):
        session,memory=self.session(8)
        for _ in range(5):
            session.tick(Signals(aw_ready=False))
        self.assertEqual(session.bytes_accepted,8)
        self.assertEqual(memory.write_log,[])
        self.assertEqual(len(session.pending_writes),1)
        session.tick()  # AW accepts after all W data
        self.assertFalse(session.complete)
        session.tick()  # B, only after both channels completed
        self.assertEqual(len(memory.write_log),1)
        self.assertTrue(protocol_trace_check(session.trace))

    def test_aw_before_w_and_simultaneous_acceptance(self):
        session,_=self.session(8)
        for _ in range(4):
            session.tick(Signals(w_ready=False))
        self.assertTrue(session.aw_accepted)
        self.assertEqual(session.bytes_accepted,0)
        session.run()
        self.assertTrue(protocol_trace_check(session.trace))
        together,_=self.session(8)
        together.tick()
        self.assertEqual({e['channel'] for e in together.trace if e['handshake']},{'AW','W'})
        self.assertFalse(together.complete)

    def test_missing_bresp_rejected_but_explicit_prefix_allowed(self):
        session,_=self.session(8)
        session.tick()
        with self.assertRaisesRegex(ValueError,'incomplete'):
            protocol_trace_check(session.trace)
        self.assertTrue(protocol_trace_check(session.trace,require_complete=False))

    def test_incomplete_read_and_offered_aw_rejected(self):
        memory=ByteMemory();memory.add(0x4000,bytes(16))
        read=DMASession('READ_A',0x4000,16,memory);read.tick();read.tick()
        with self.assertRaisesRegex(ValueError,'incomplete'):
            protocol_trace_check(read.trace)
        write,_=self.session(8);write.tick(Signals(aw_ready=False,w_ready=False))
        with self.assertRaisesRegex(ValueError,'incomplete'):
            protocol_trace_check(write.trace)

    def test_cross_page_and_over_16_beats_rejected(self):
        for payload in ((0xff8,1,3,'INCR'),(0x1000,16,3,'INCR'),(0x1000,-1,3,'INCR'),
                        ((1<<64)-8,1,3,'INCR'),(True,0,3,'INCR')):
            trace=[{'cycle':0,'channel':'AR','valid':True,'ready':True,'payload':payload}]
            with self.subTest(payload=payload),self.assertRaises(ValueError):
                protocol_trace_check(trace,require_complete=False)

    def test_independent_aw_hold_detects_valid_withdrawal_while_w_advances(self):
        session,_=self.session(8)
        session.tick(Signals(aw_ready=False))
        session.tick()
        changed=[dict(e) for e in session.trace]
        row=next(e for e in changed if e['cycle']==1 and e['channel']=='AW')
        row.update(valid=False,payload=None,handshake=False)
        with self.assertRaisesRegex(ValueError,'backpressure'):
            protocol_trace_check(changed,require_complete=False)

    def test_premature_r_or_b_valid_rejected_even_if_not_ready(self):
        for channel,payload in (('R',(bytes(8),OKAY,True)),('B',OKAY)):
            trace=[{'cycle':0,'channel':channel,'valid':True,'ready':False,'payload':payload}]
            with self.subTest(channel=channel),self.assertRaises(ValueError):
                protocol_trace_check(trace,require_complete=False)

    def test_handshake_and_bool_metadata_must_be_consistent(self):
        for extra in ({'handshake':False},{'valid':1},{'ready':'false'},{'channel':'X'}):
            row={'cycle':0,'channel':'AR','valid':True,'ready':True,'payload':(0x4000,0,3,'INCR')}
            row.update(extra)
            with self.assertRaises(ValueError):
                protocol_trace_check([row],require_complete=False)

    def test_abort_with_w_accepted_before_aw_still_drains_address_and_b(self):
        session,memory=self.session()
        session.tick(Signals(aw_ready=False))
        session.abort()
        session.run()
        self.assertFalse(session.succeeded)
        self.assertTrue(session.quiesced)
        self.assertEqual(len([e for e in session.events if e[0]=='AW']),1)
        self.assertEqual(len(memory.write_log),16)
        self.assertTrue(protocol_trace_check(session.trace))

    def test_malformed_rlast_never_claims_clean_quiescence(self):
        memory=ByteMemory();memory.add(0x4000,bytes(16))
        session=DMASession('READ_A',0x4000,16,memory,r_error={(0,0):SLVERR},rlast_override={(0,1):False})
        session.run()
        self.assertFalse(session.quiesced)
        self.assertFalse(session.succeeded)
        self.assertEqual(session.fault,'RRESP_SLVERR')  # first fault is retained
        with self.assertRaisesRegex(ValueError,'RLAST'):
            protocol_trace_check(session.trace)

    def test_invalid_memory_accesses_raise_instead_of_negative_slices(self):
        memory=ByteMemory();memory.add(0x4000,bytes(256))
        for addr,size in ((0x4000,-1),(0x4000,0),(True,8),(0x4000,True),(0x4000,8.0)):
            with self.subTest(addr=addr,size=size),self.assertRaises(ValueError):
                memory.read(addr,size)
        for value in (None,[0]*8,8):
            with self.assertRaises(ValueError):
                memory.write(0x4000,value)

    def test_invalid_signals_do_not_advance_or_write(self):
        session,memory=self.session(8)
        for pins in (Signals(aw_ready=1),Signals(w_ready='false'),Signals(b_offer=None)):
            with self.assertRaises(ValueError):
                session.tick(pins)
            self.assertEqual(session.cycles,0)
            self.assertEqual(memory.write_log,[])
            self.assertEqual(session.trace,[])

    def test_invalid_injections_and_abort_cycle_are_rejected(self):
        memory=ByteMemory();memory.add(0x4000,bytes(8))
        for params in ({'r_error':{(0,1):SLVERR}},{'r_error':{(True,0):SLVERR}},
                       {'b_error':{0:'UNKNOWN'}},{'rlast_override':{(0,0):1}},{'r_error':[]}):
            with self.assertRaises(ValueError):
                DMASession('READ_A',0x4000,8,memory,**params)
        session=DMASession('READ_A',0x4000,8,memory)
        for value in (True,-1,0.5):
            with self.assertRaises(ValueError):
                session.run(abort_cycle=value)

    def test_fixed_stage_adapter_rejects_matching_but_illegal_descriptors(self):
        memory=ByteMemory();memory.add(0x4000,bytes(512))
        for action in (StageAction('READ_A',0,0,0x4000,8),StageAction('READ_A',True,0,0x4000,512),
                       StageAction('WRITE_C',0,1,0x4000,256)):
            with self.assertRaises(ValueError):
                execute_checked_stage(action,action,memory)
        self.assertEqual(memory.read_log,[])
        self.assertEqual(memory.write_log,[])


if __name__=='__main__':
    unittest.main()
