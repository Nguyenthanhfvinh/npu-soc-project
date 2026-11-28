import sys
from pathlib import Path
import unittest
from dataclasses import replace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from axi_dma_reference import (legalize, Burst, ByteMemory, DMASession, Signals,
                               periodic_stalls, protocol_trace_check, BEAT_BYTES,
                               OKAY, SLVERR, DECERR)

class TestLegalize(unittest.TestCase):
    def test_regular_a(self):
        bs=legalize(0x10000,512)
        self.assertEqual([(b.addr,b.beats) for b in bs],[(0x10000+128*i,16) for i in range(4)])
        self.assertTrue(all(b.axi_len==15 and b.axi_size==3 for b in bs))
    def test_regular_c(self):
        self.assertEqual([x.beats for x in legalize(0x4000,256)],[16,16])
    def test_page_split(self):
        bursts=legalize(0xFF8,512)
        self.assertEqual(bursts[0],Burst(0xFF8,1))
        self.assertTrue(all(b.beats<=16 and b.addr//4096==(b.addr+b.bytes-1)//4096 for b in bursts))
        self.assertEqual(sum(x.bytes for x in bursts),512)
    def test_exact_page(self):
        self.assertEqual(legalize(0x1000,8),[Burst(0x1000,1)])
    def test_invalid_alignment(self):
        for a,s in [(3,512),(0x1000,0),(0x1000,7),(-8,8),(1<<64,8),((1<<64)-8,16)]:
            with self.subTest(a=a,s=s),self.assertRaises(ValueError): legalize(a,s)
    def test_invalid_types(self):
        for a,s in [(0.0,8),(True,8),(0,True),(0,8.0),('0',8),(0,None)]:
            with self.subTest(a=a,s=s),self.assertRaises(ValueError): legalize(a,s)

class TestAxiReadWrite(unittest.TestCase):
    def make(self):
        mem=ByteMemory()
        ab=bytes(i % 256 for i in range(512))
        mem.add(0x10000,ab,False)
        mem.add(0x20000,bytes(512),True)
        return mem,ab
    def test_read_no_stall(self):
        mem,ab=self.make()
        run=DMASession('READ_A',0x10000,512,mem)
        self.assertEqual(run.run(),ab)
        self.assertEqual(run.cycles,4*(1+16))
        self.assertEqual(run.bytes_accepted,512)
        self.assertEqual(len([e for e in run.events if e[0]=='AR']),4)
        self.assertTrue(protocol_trace_check(run.trace))
    def test_read_stalls_stable(self):
        mem,ab=self.make()
        run=DMASession('READ_B',0x10000,512,mem)
        self.assertEqual(run.run(periodic_stalls),ab)
        self.assertGreater(run.cycles,68)
        self.assertTrue(any(x['valid'] and not x['ready'] for x in run.trace))
        self.assertTrue(protocol_trace_check(run.trace))
    def test_write_no_stall(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,256,mem,payload=ab[:256]);run.run()
        self.assertTrue(run.succeeded)
        self.assertEqual(run.cycles,2*(16+1))  # AW and first W may handshake together
        self.assertEqual(mem.read(0x20000,256),ab[:256])
        self.assertTrue(protocol_trace_check(run.trace))
    def test_write_stall(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,256,mem,payload=ab[:256]);run.run(periodic_stalls)
        self.assertEqual(mem.read(0x20000,256),ab[:256])
        self.assertTrue(protocol_trace_check(run.trace))
    def test_write_await_bresp(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,8,mem,payload=ab[:8]);
        run.tick()  # concurrent AW and final W; still wait for B
        self.assertFalse(run.complete)
        for _ in range(5):run.tick(Signals(b_offer=False))
        self.assertFalse(run.complete)
        run.tick();self.assertTrue(run.succeeded)
    def test_read_error_drain_burst(self):
        mem,_=self.make()
        run=DMASession('READ_A',0x10000,512,mem,r_error={(0,2):SLVERR})
        self.assertIsNone(run.run())
        self.assertEqual(run.fault,'RRESP_SLVERR')
        self.assertEqual(run.bytes_accepted,16*8)
        self.assertEqual(len([e for e in run.events if e[0]=='AR']),1)
        self.assertTrue(protocol_trace_check(run.trace))
    def test_write_error_after_data(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,256,mem,payload=ab[:256],b_error={0:SLVERR})
        self.assertIsNone(run.run())
        self.assertEqual(run.fault,'BRESP_SLVERR')
        self.assertEqual(mem.read(0x20000,128),ab[:128])
        self.assertEqual(mem.read(0x20080,128),bytes(128))
        self.assertEqual(len([e for e in run.events if e[0]=='AW']),1)
    def test_read_unmapped(self):
        mem,_=self.make()
        run=DMASession('READ_B',0x30000,512,mem)
        self.assertIsNone(run.run())
        self.assertEqual(run.fault,'RRESP_DECERR')
    def test_write_readonly(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x10000,8,mem,payload=b'12345678')
        self.assertIsNone(run.run())
        self.assertEqual(run.fault,'WRITE_ADDRESS')
        self.assertEqual(mem.read(0x10000,8),ab[:8])
    def test_abort_read_inflight(self):
        mem,_=self.make()
        run=DMASession('READ_A',0x10000,512,mem)
        self.assertIsNone(run.run(abort_cycle=4))
        self.assertFalse(run.succeeded)
        self.assertTrue(run.abort_requested)
        self.assertEqual(len([e for e in run.events if e[0]=='AR']),1)
        self.assertEqual(run.bytes_accepted,16*8)
    def test_abort_read_wait_ar(self):
        mem,_=self.make()
        run=DMASession('READ_A',0x10000,512,mem)
        def delay(t): return Signals(ar_ready=t>=5)
        self.assertIsNone(run.run(delay,abort_cycle=1))
        self.assertEqual(len([e for e in run.events if e[0]=='AR']),1)
        self.assertTrue(protocol_trace_check(run.trace))
    def test_abort_write_midburst(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,256,mem,payload=ab[:256]);run.run(abort_cycle=5)
        self.assertFalse(run.succeeded)
        self.assertEqual(len([e for e in run.events if e[0]=='AW']),1)
        self.assertEqual(len([e for e in run.events if e[0]=='B']),1)
        self.assertEqual(mem.read(0x20000,128),ab[:128])
    def test_bresp_stalled_payload(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,8,mem,payload=ab[:8]);
        run.tick();run.tick(Signals(b_ready=False))
        for _ in range(5):run.tick(Signals(b_offer=False,b_ready=False))
        run.tick()
        self.assertTrue(protocol_trace_check(run.trace))
    def test_illegal_rlast(self):
        mem,_=self.make()
        run=DMASession('READ_A',0x10000,512,mem,rlast_override={(0,0):True})
        self.assertIsNone(run.run())
        self.assertEqual(run.fault,'BAD_RLAST')
    def test_tampered_trace_detected(self):
        mem,ab=self.make()
        run=DMASession('WRITE_C',0x20000,8,mem,payload=ab[:8])
        run.tick(Signals(aw_ready=False))
        run.tick()
        trace=[dict(e) for e in run.trace]
        aw=[e for e in trace if e['channel']=='AW' and e['valid']]
        aw[1]['payload']=(999,0,3,'INCR')
        with self.assertRaisesRegex(ValueError,'backpressure'):protocol_trace_check(trace)
    def test_mutated_address_fail_scoreboard(self):
        mem,ab=self.make()
        # Validly addressed but incorrectly re-targeted transfer cannot match expected source bytes.
        run=DMASession('READ_A',0x20000,256,mem)
        self.assertNotEqual(run.run(),ab[:256])
    def test_stage_invalid(self):
        mem,ab=self.make()
        for kind,pay in [('BAD',None),('WRITE_C',None),('READ_A',b'hi'),('WRITE_C',b'a')]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                DMASession(kind,0x20000,256,mem,payload=pay)
    def test_timeout_not_success(self):
        mem,ab=self.make()
        run=DMASession('READ_A',0x10000,512,mem)
        with self.assertRaises(TimeoutError):run.run(lambda t:Signals(ar_ready=False),limit=10)
        self.assertFalse(run.complete)
        self.assertFalse(run.succeeded)
    def test_r_payload_held_valid(self):
        mem,ab=self.make()
        run=DMASession('READ_A',0x10000,8,mem)
        run.tick() # AR
        run.tick(Signals(r_ready=False)) # present beat stalled
        run.tick(Signals(r_offer=False,r_ready=False))
        run.tick(Signals(r_offer=False,r_ready=True))
        self.assertEqual(bytes(run.stage_data),ab[:8]);self.assertTrue(protocol_trace_check(run.trace))
    def test_memory_overlap(self):
        mem,_=self.make()
        with self.assertRaises(ValueError):mem.add(0x10080,bytes(100))
    def test_multi_region_burst_page(self):
        mem=ByteMemory();data=bytes(i%251 for i in range(512))
        mem.add(0xFF8,data)
        run=DMASession('READ_A',0xFF8,512,mem)
        self.assertEqual(run.run(periodic_stalls),data)
        self.assertTrue(protocol_trace_check(run.trace))


from axi_dma_reference import StageAction, execute_checked_stage
class TestActionAdapter(unittest.TestCase):
    def test_action_read_from_ddr(self):
        mem=ByteMemory();data=bytes(range(128))*4
        mem.add(0x1000,data)
        a=StageAction('READ_A',2,1,0x1000,512)
        session,got=execute_checked_stage(a,a,mem,policy=periodic_stalls)
        self.assertEqual(got,data)
        self.assertTrue(session.succeeded)
    def test_mutate_all_fields(self):
        mem=ByteMemory();data=bytes(range(128))*4;mem.add(0x1000,data)
        expected=StageAction('READ_A',2,1,0x1000,512)
        changed=[('kind','READ_B'),('tile',3),('chunk',2),('addr',0x1008),('size',504)]
        for field,value in changed:
            with self.subTest(field=field):
                actual=replace(expected,**{field:value})
                with self.assertRaisesRegex(ValueError,'action mismatch'):
                    execute_checked_stage(actual,expected,mem)
                self.assertEqual(mem.read(0x1000,512),data)
    def test_write_checked_stage(self):
        mem=ByteMemory();mem.add(0x5000,bytes(256))
        out=bytes(range(256)); a=StageAction('WRITE_C',0,0,0x5000,256)
        sess,_=execute_checked_stage(a,a,mem,payload=out,policy=periodic_stalls)
        self.assertTrue(sess.succeeded)
        self.assertEqual(mem.read(0x5000,256),out)

class TestCNNStageTransfers(unittest.TestCase):
    def test_85_output_tiles_packed_addresses(self):
        # Independent simple address/layout oracle for Conv GEMM M=676,N=8,K=9.
        # 85 output tiles; one 64-position K chunk; DMA only, not compute.
        tile_count=85; mem=ByteMemory()
        a_base,b_base,c_base=0x10000,0x30000,0x50000
        a_img=b"".join(bytes([(tile+3)%256])*512 for tile in range(tile_count))
        b_img=b"".join(bytes([(tile+17)%256])*512 for tile in range(tile_count))
        mem.add(a_base,a_img,False);mem.add(b_base,b_img,False)
        mem.add(c_base,bytes(tile_count*256))
        for tile in range(tile_count):
            for kind,base,image in [('READ_A',a_base,a_img),('READ_B',b_base,b_img)]:
                a=StageAction(kind,tile,0,base+tile*512,512)
                run,result=execute_checked_stage(a,a,mem)
                self.assertTrue(run.succeeded)
                self.assertEqual(result,image[tile*512:(tile+1)*512])
            c=StageAction('WRITE_C',tile,0,c_base+tile*256,256)
            output=bytes([tile%256])*256
            run,_=execute_checked_stage(c,c,mem,payload=output)
            self.assertTrue(run.succeeded)
        for tile in range(tile_count):
            self.assertEqual(mem.read(c_base+tile*256,256),bytes([tile])*256)
        self.assertEqual(mem.read(a_base,len(a_img)),a_img)
        self.assertEqual(mem.read(b_base,len(b_img)),b_img)


class TestProtocolMutation(unittest.TestCase):
    def test_early_wlast_detected(self):
        m=ByteMemory();m.add(0x4000,bytes(16))
        d=DMASession('WRITE_C',0x4000,16,m,payload=bytes(range(16)))
        d.run()
        tr=[dict(e) for e in d.trace]
        for e in tr:
            if e['channel']=='W' and e['valid'] and e['ready']:
                w,s,last=e['payload'];e['payload']=(w,s,True);break
        with self.assertRaisesRegex(ValueError,'WLAST'):protocol_trace_check(tr)
    def test_premature_b_detected(self):
        m=ByteMemory();m.add(0x4000,bytes(16))
        d=DMASession('WRITE_C',0x4000,16,m,payload=bytes(range(16)))
        d.run()
        tr=[dict(e) for e in d.trace]
        e=next(e for e in tr if e['cycle']==1 and e['channel']=='B')
        e.update(valid=True,ready=True,payload='OKAY',handshake=True)
        with self.assertRaisesRegex(ValueError,'premature B'):protocol_trace_check(tr)
    def test_abort_waiting_bresp(self):
        m=ByteMemory();m.add(0x4000,bytes(8))
        d=DMASession('WRITE_C',0x4000,8,m,payload=b'ABCDEFGH')
        d.tick()
        d.tick(Signals(b_offer=False))
        d.abort();d.tick()
        self.assertTrue(d.complete);self.assertFalse(d.succeeded)
        self.assertEqual(m.read(0x4000,8),b'ABCDEFGH')
        self.assertTrue(protocol_trace_check(d.trace))

if __name__=='__main__': unittest.main(verbosity=2)
