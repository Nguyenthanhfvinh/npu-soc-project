"""Actual RTL directed tests, with independent P3-01 memory/descriptor oracles."""
import json
import unittest
from rtl_client import ROOT,fixture,gemm,requests,script,require

class RTLTests(unittest.TestCase):
 def test_01_twenty_vectors(self):
  for name in json.loads((ROOT/'p3/01_golden_model_vectors/vectors/index.json').read_text())['cases']:
   with self.subTest(vector=name):gemm(name)
 def test_02_twenty_one_requests(self):self.assertEqual(requests(),21)
 def test_03_aw_w_orders_stalls_ce_page(self):
  for order in range(4):
   with self.subTest(order=order):gemm('page_edge',[f'AW_ORDER {order}','STALL_PERIOD 5','CE_PERIOD 7'])
 def test_04_retained_offer_reset(self):
  _,_,_,cmd,images=fixture('scalar_positive')
  t,_=script(cmd+['READY 0','WRITE 4 1 15','TICKS 3','WRITE 4 2 15','TICKS 5','CHECKPOINT held',
    'READY 1','POLL 16 10000'],images)
  held=t['checkpoints'][0];self.assertTrue(held['offered']);self.assertEqual(held['actions'],0)
  self.assertEqual(len(t['actions']),1);self.assertEqual(len(t['bursts']),1)
  self.assertEqual(t['checkpoints'][-1]['status'],16)
 def test_05_reset_owned_dma_compute_collect(self):
  for kind in (0,1,2,3,4):
   with self.subTest(kind=kind):
    _,_,_,cmd,images=fixture('mixed_signed')
    t,_=script(cmd+['WRITE 4 1 15',f'WAIT_ACCEPT {kind}','WRITE 4 2 15','POLL 16 100000'],images)
    self.assertEqual(t['actions'][-1]['kind'],kind);self.assertEqual(t['checkpoints'][-1]['irq_status'],0)
  for gate,signal,kind in [('AR_READY','AR',0),('R_VALID','R_PENDING',0),
                            ('AW_READY','AW',4),('W_READY','W',4),('B_VALID','W_COMPLETE',4)]:
   with self.subTest(reset_stall=gate):
    _,_,_,cmd,images=fixture('mixed_signed')
    t,_=script(cmd+[gate+' 0','WRITE 4 1 15','WAIT_SIGNAL '+signal,'WRITE 4 2 15','TICKS 5',
      'CHECKPOINT stalled',gate+' 1','POLL 16 100000'],images)
    self.assertEqual(t['checkpoints'][0]['status'],9);self.assertTrue(t['checkpoints'][0]['owner'])
    self.assertEqual(t['actions'][-1]['kind'],kind);self.assertEqual(t['checkpoints'][-1]['irq_status'],0)
  _,_,_,cmd,images=fixture('mixed_signed')
  t,_=script(cmd+['WRITE 4 1 15','WAIT_ACCEPT 2','CE 0','TICKS 5','WRITE 4 2 15','TICKS 4',
                  'CHECKPOINT ce_held','CE 1','POLL 16 100000'],images)
  self.assertEqual(t['checkpoints'][0]['status'],9);self.assertEqual(t['actions'][-1]['kind'],2)
 def test_06_read_response_errors_no_compute(self):
  for burst in (0,4):
   for resp in (2,3):
    with self.subTest(burst=burst,resp=resp):
     _,_,_,cmd,images=fixture('mixed_signed')
     t,actual=script(cmd+[f'FAULT {burst} {resp} response','WRITE 4 1 15','POLL 4 100000'],images)
     f=t['checkpoints'][-1];self.assertEqual(f['error'],5);self.assertEqual(f['irq_status'],2)
     self.assertFalse(any(a['kind']>=2 for a in t['actions']));self.assertEqual(actual['C'],images['C'][1])
 def test_07_write_error_partial_invalid(self):
  _,_,_,cmd,images=fixture('mn9')
  # First tile writes burst 8/9; next tile's first write is burst 18.
  for resp in (2,3):
   t,_=script(cmd+[f'FAULT 18 {resp} response','WRITE 4 1 15','POLL 4 200000'],images)
   self.assertEqual(t['checkpoints'][-1]['error'],6);self.assertEqual(t['checkpoints'][-1]['irq_status'],2)
   self.assertEqual(t['actions'][-1]['kind'],4);self.assertEqual(t['actions'][-1]['tile'],1)
 def test_08_fault_hold_hardware_recovery(self):
  for mode in ('early','missing'):
   _,payload,_,cmd,images=fixture('scalar_positive')
   t,actual=script(cmd+[f'FAULT 0 0 {mode}','WRITE 4 1 15','TICKS 100','CHECKPOINT fault',
    'WRITE 16 2 15','WRITE 4 1 15','WRITE 4 2 15','WRITE 4096 2 15','TICKS 4','CHECKPOINT denied',
    'FABRIC 1 0 0','TICKS 3','CHECKPOINT not_blocked','FABRIC 1 1 1','TICKS 3','CHECKPOINT isolated',
    'WRITE 4096 2 15','TICKS 4','WRITE 4096 4 15','TICKS 3','CHECKPOINT recovered',
    'FABRIC 0 0 0',*cmd[3:],'WRITE 4 1 15','POLL 6 100000'],images)
   a,b,c,d,f,final=t['checkpoints'];self.assertTrue(a['owner']);self.assertEqual(a['status'],9)
   self.assertTrue(b['owner']);self.assertFalse(c['isolation_ack']);self.assertTrue(d['isolation_ack'])
   self.assertEqual(f['status'],16);self.assertFalse(f['owner']);self.assertFalse(f['isolate_req'])
   self.assertEqual(d['actions'],1);self.assertEqual(d['bursts'],1)
   self.assertEqual(final['status'],2);self.assertEqual(actual['C'],payload['C'])
 def test_09_mmio_masks_w1c_busy_start(self):
  schema=json.loads((ROOT/'p2/01_register_abi_interfaces/spec/npu_csr_abi.json').read_text())['registers']
  t,_=script([f'READ {x["offset"]}' for x in schema])
  self.assertEqual([x['data'] for x in t['mmio']],[x['reset'] for x in schema])
  for op in ('WRITE 16 1 15','WRITE 4 1 15','READ 8'):
   _,_,_,cmd,images=fixture('scalar_negative')
   t,_=script(cmd+['WRITE 12 3 15','WRITE 4 1 15','WAIT_RETIRE',op,'CHECKPOINT race'],images)
   self.assertEqual(t['checkpoints'][0]['status'],2);self.assertEqual(t['checkpoints'][0]['irq_status'],1)
   if op=='READ 8':self.assertEqual(t['mmio'][-1]['data'],1)
   if op=='WRITE 4 1 15':self.assertEqual(t['checkpoints'][0]['rejection'],1)
  _,_,_,cmd,images=fixture('scalar_negative')
  t,_=script(cmd+['READY 0','WRITE 12 3 15','WRITE 4 1 15','TICKS 3','WRITE 4 1 15','WRITE 64 2 15',
    'READ 8','CHECKPOINT busy','READY 1','POLL 2 100000','WRITE 16 1 15','CHECKPOINT ack','READ 1','WRITE 12 4 15'],images)
  self.assertEqual(t['checkpoints'][0]['rejection'],1);self.assertEqual(t['checkpoints'][1]['status'],16)
  self.assertTrue(t['mmio'][-1]['error']);self.assertTrue(t['mmio'][-2]['error'])

if __name__=='__main__':unittest.main(verbosity=2)
