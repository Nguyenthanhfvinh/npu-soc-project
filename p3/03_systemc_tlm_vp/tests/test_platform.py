"""Directed SystemC/TLM tests, using real sockets and independent P3 vectors."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from vp_client import (P301, ROOT, OFFSETS, golden_case, image_commands, program,
                       run_gemm, run_script)


def fixture(name='scalar_positive'):
    spec, payload, expected = golden_case(name)
    j = spec['job']; bases = tuple(int(j[x+'_base'], 16) for x in ('a', 'b', 'c'))
    images = {name: (base, payload[name] if name != 'C' else bytes([0xcc])*len(payload[name]), name == 'C')
              for name, base in zip(('A', 'B', 'C'), bases)}
    return image_commands(j['m'], j['n'], j['k'], bases, payload), images, payload, expected


def cp(trace, label):
    return next(row for row in trace['checkpoints'] if row['label'] == label)


class PlatformTests(unittest.TestCase):
    def test_01_all_25_reset_registers(self):
        schema = json.loads((ROOT/'p2/01_register_abi_interfaces/spec/npu_csr_abi.json').read_text())
        trace, _ = run_script([f'READ {r["offset"]}' for r in schema['registers']])
        self.assertEqual([r['data'] for r in trace['mmio']], [r['reset'] for r in schema['registers']])
        self.assertTrue(all(r['response'] == 1 for r in trace['mmio']))

    def test_02_all_partial_strobes_rejected_without_side_effect(self):
        commands = []
        for strobe in range(16):
            commands += [f'WRITE 12 3 {strobe}', 'READ 12']
        trace, _ = run_script(commands)
        for strobe in range(16):
            write, read = trace['mmio'][2*strobe:2*strobe+2]
            self.assertEqual(write['response'] == 1, strobe == 15)
            self.assertEqual(read['data'], 3 if strobe == 15 else 0)

    def test_03_ro_reserved_decode_and_malformed_tlm(self):
        trace, _ = run_script(['WRITE 0 0 15', 'WRITE 12 4 15', 'WRITE 4 3 15',
            'READ 100', 'READ 1', 'READ_ABS 0x100000000',
            'RAW 1 12 3 15 2 2 0 0', 'RAW 1 12 3 15 4 2 0 0',
            'RAW 2 12 3 15 4 4 0 0', 'RAW 1 12 3 15 4 4 0 1', 'READ 12'])
        self.assertTrue(all(r['response'] < 0 for r in trace['mmio'][:-1]))
        self.assertEqual(trace['mmio'][-1]['data'], 0)

    def test_04_nonzero_csr_base_and_annotated_incoming_delay(self):
        trace, _ = run_script(['CSR_BASE 0x100000000', 'READ_ABS 0', 'READ 0',
                               'RAW 0 0x100000000 0 15 4 4 7 0'])
        self.assertLess(trace['mmio'][0]['response'], 0)
        self.assertEqual(trace['mmio'][1]['data'], 0x4e505530)
        self.assertEqual(trace['mmio'][2]['data'], 0x4e505530)
        self.assertGreaterEqual(trace['mmio'][2]['time_ps']-trace['mmio'][1]['time_ps'], 70000)

    def test_05_actual_csr_matches_installed_reference_requests(self):
        sys.path.insert(0, str(ROOT/'p2/01_register_abi_interfaces'))
        from csr_reference import CSRController, Request
        ref = CSRController(dma_regions=((0, 1 << 64),), csr_addr_bits=64)
        commands = ['ALLOW 0 0xffffffffffffffff', 'READY 0']
        expected = []
        seed = 0x303
        offsets = list(OFFSETS.values()) + [1, 100, 252, 256, 0x100000000]
        for i in range(160):
            seed = (1664525*seed+1013904223) & 0xffffffff
            off = offsets[seed % len(offsets)]
            write = i % 3 != 0
            value = (seed >> 8) & 7
            if i % 13 == 0:
                off, write, value = 4, True, 2
            strobe = 15 if i % 11 else 7
            result = ref.cycle(Request(addr=off, write=write, wdata=value, wstrb=strobe))
            expected.append((result.error, result.rdata if not write else value))
            commands.append(f'WRITE {off} {value} {strobe}' if write else f'READ {off}')
        trace, _ = run_script(commands)
        self.assertEqual([(r['response'] != 1, r['data']) for r in trace['mmio']], expected)

    def test_06_all_21_request_checkpoints_and_exact_action_cap(self):
        cases = json.loads((P301/'vectors/request_cases.json').read_text())['cases']
        self.assertEqual(len(cases), 21)
        for case in cases:
            with self.subTest(case=case['id']):
                job = case['job']
                commands = ['READY 0', f'DMA_BITS {case["address_bits"]}']
                commands += [f'ALLOW {int(lo,16)} {int(hi,16)-1}' for lo, hi in case['regions']]
                commands += program(job['m'], job['n'], job['k'], tuple(int(job[x+'_base'],16) for x in ('a','b','c')))
                commands += ['WRITE 4 1 15', 'READ 20', 'READ 72']
                trace, _ = run_script(commands)
                self.assertEqual(trace['mmio'][-2]['data'], case['expected_error'])
                self.assertEqual(trace['mmio'][-1]['data'], case['expected_actions'])
                self.assertEqual(trace['bursts'], [])

    def test_07_all_20_gemm_vectors_actual_packed_output(self):
        cases = json.loads((P301/'vectors/index.json').read_text())['cases']
        self.assertEqual(len(cases), 20)
        for name in cases:
            with self.subTest(case=name):
                spec, payload, expected = golden_case(name)
                job = spec['job']
                actual, _ = run_gemm(job['m'], job['n'], job['k'],
                    tuple(int(job[x+'_base'],16) for x in ('a','b','c')), payload['A'], payload['B'], expected)
                self.assertEqual(actual, payload['C'])

    def test_08_page_edges_latency_and_ce_stalls_preserve_data(self):
        spec, payload, expected = golden_case('page_edge')
        j = spec['job']
        actual, trace = run_gemm(j['m'],j['n'],j['k'],tuple(int(j[x+'_base'],16) for x in ('a','b','c')),
                                 payload['A'],payload['B'],expected,stalled=True)
        self.assertEqual(actual,payload['C'])
        self.assertGreater(trace['compute_stalls'],0)
        self.assertTrue(any(b['beats']==1 for b in trace['bursts']))

    def test_09_busy_start_snapshot_and_config_ownership(self):
        setup, images, _, _ = fixture()
        trace, _ = run_script(setup+['READY 0','WRITE 4 1 15','TICKS 5','CHECKPOINT offered',
            'WRITE 64 999 15','READ 64','WRITE 4 1 15','READ 24','READ 76','WRITE 24 1 15',
            'READY 1','POLL 6 2000'],images)
        self.assertTrue(cp(trace,'offered')['offered'])
        self.assertEqual(cp(trace,'offered')['accepted'],0)
        self.assertLess(trace['mmio'][10]['response'],0)
        self.assertEqual(trace['mmio'][11]['data'],1)
        self.assertEqual(trace['mmio'][13]['data'],1)
        self.assertEqual(trace['mmio'][14]['data'],1)
        self.assertEqual(trace['checkpoints'][-1]['status'],2)

    def test_10_final_response_precedes_done_and_irq(self):
        setup, images, _, _ = fixture()
        trace, _ = run_script(setup+['LATENCY 5','WRITE 12 1 15','WRITE 4 1 15',
            'WAIT_BURST 10','READ 8','CHECKPOINT waiting_b','POLL 6 5000'],images)
        self.assertEqual(trace['mmio'][-1]['data'],1)
        self.assertEqual(cp(trace,'waiting_b')['irq_status'],0)
        self.assertTrue(cp(trace,'waiting_b')['owned'])
        self.assertGreater(trace['bursts'][-1]['end_ps'],trace['mmio'][-1]['time_ps'])
        self.assertTrue(trace['checkpoints'][-1]['irq'])

    def test_11_w1c_same_completion_is_set_dominant(self):
        setup, images, _, _ = fixture()
        trace, _ = run_script(setup+['WRITE 12 1 15','WRITE 4 1 15','WAIT_COMPLETE 4',
            'WRITE 16 1 15','CHECKPOINT same_edge','WRITE 16 1 15','READ 8'],images)
        self.assertEqual(cp(trace,'same_edge')['status'],2)
        self.assertEqual(cp(trace,'same_edge')['irq_status'],1)
        self.assertTrue(cp(trace,'same_edge')['irq'])
        self.assertEqual(trace['mmio'][-1]['data'],16)

    def test_12_preedge_status_and_start_reject_at_completion(self):
        setup, images, _, _ = fixture()
        for op in ['READ 8','WRITE 4 1 15']:
            with self.subTest(op=op):
                trace, _ = run_script(setup+['WRITE 4 1 15','WAIT_COMPLETE 4',op],images)
                if op.startswith('READ'):
                    self.assertEqual(trace['mmio'][-1]['data'],1)
                else:
                    self.assertEqual(trace['checkpoints'][-1]['rejection'],1)
                self.assertEqual(trace['checkpoints'][-1]['status'],2)
                self.assertEqual(trace['checkpoints'][-1]['jobs'],1)

    def test_13_irq_mask_pending_ack_and_second_job(self):
        setup, images, _, _ = fixture()
        trace, _ = run_script(setup+['WRITE 4 1 15','POLL 6 2000','CHECKPOINT masked',
            'WRITE 12 1 15','CHECKPOINT unmasked','WRITE 16 2 15','CHECKPOINT wrong_ack',
            'WRITE 16 1 15','WRITE 4 1 15','POLL 6 2000'],images)
        self.assertFalse(cp(trace,'masked')['irq'])
        self.assertTrue(cp(trace,'unmasked')['irq'])
        self.assertTrue(cp(trace,'wrong_ack')['irq'])
        self.assertEqual(trace['checkpoints'][-1]['jobs'],2)
        self.assertEqual([a['job_id'] for a in trace['actions']],[1]*5+[2]*5)
        self.assertEqual(len({a['token'] for a in trace['actions']}),10)

    def test_14_read_fault_discards_stage_and_no_compute(self):
        setup, images, _, _ = fixture()
        for ordinal in (0,1,4,5):
            for response in (1,2):
                with self.subTest(ordinal=ordinal,response=response):
                    trace, actual = run_script(setup+[f'FAULT {ordinal} {response} 0','WRITE 4 1 15','POLL 6 2000'],images)
                    self.assertEqual(trace['checkpoints'][-1]['error'],5)
                    self.assertEqual(trace['checkpoints'][-1]['irq_status'],2)
                    self.assertEqual(actual['C'],images['C'][1])
                    self.assertTrue(all(a['kind']<2 for a in trace['actions']))
                    self.assertEqual(len(trace['bursts']),ordinal+1)

    def test_15_write_fault_leaves_partial_c_invalid(self):
        setup, images, payload, _ = fixture('mn9')
        for response in (1,2):
            with self.subTest(response=response):
                trace, actual = run_script(setup+[f'FAULT 19 {response} 0','WRITE 4 1 15','POLL 6 2000'],images)
                final=trace['checkpoints'][-1]
                self.assertEqual((final['status'],final['error'],final['irq_status']),(4,6,2))
                self.assertEqual(actual['C'][:384],payload['C'][:384])
                self.assertEqual(actual['C'][384:],images['C'][1][384:])
                self.assertEqual(len(trace['bursts']),20)

    def test_16_soft_reset_retains_unaccepted_offer(self):
        setup, images, _, _ = fixture()
        trace, actual = run_script(setup+['READY 0','WRITE 12 3 15','WRITE 4 1 15','TICKS 5',
            'WRITE 4 2 15','TICKS 5','CHECKPOINT retained','READY 1','POLL 16 2000'],images)
        self.assertEqual(cp(trace,'retained')['status'],9)
        self.assertTrue(cp(trace,'retained')['offered'])
        self.assertEqual(cp(trace,'retained')['accepted'],0)
        self.assertEqual(len(trace['actions']),1)
        self.assertEqual(len(trace['bursts']),1)
        self.assertEqual(actual['C'],images['C'][1])
        self.assertEqual((trace['checkpoints'][-1]['jobs'],trace['checkpoints'][-1]['irq_enable']),(0,0))

    def test_17_soft_reset_during_reads_drains_one_burst(self):
        setup, images, _, _ = fixture()
        for kind, bursts in [(0,1),(1,5)]:
            with self.subTest(kind=kind):
                trace, actual = run_script(setup+['WRITE 4 1 15',f'WAIT_ACCEPT {kind}',
                    'WRITE 4 2 15','POLL 16 2000'],images)
                self.assertEqual(len(trace['bursts']),bursts)
                self.assertEqual(trace['macs'],0)
                self.assertEqual(actual['C'],images['C'][1])
                self.assertEqual(trace['checkpoints'][-1]['irq_status'],0)

    def test_18_ce_held_compute_reset_retains_owner(self):
        setup, images, _, _ = fixture()
        trace, actual = run_script(setup+['WRITE 4 1 15','WAIT_ACCEPT 2','CE 0','TICKS 5',
            'CHECKPOINT held','WRITE 4 2 15','TICKS 5','CHECKPOINT quiesce','CE 1','POLL 16 2000'],images)
        self.assertTrue(cp(trace,'held')['owned'])
        self.assertEqual(cp(trace,'quiesce')['status'],9)
        self.assertTrue(cp(trace,'quiesce')['owned'])
        self.assertEqual(len(trace['actions']),3)
        self.assertEqual(actual['C'],images['C'][1])
        self.assertGreaterEqual(trace['compute_stalls'],10)

    def test_19_reset_collector_or_write_blocks_following_stage(self):
        setup, images, payload, _ = fixture()
        for kind in (3,4):
            with self.subTest(kind=kind):
                trace, actual = run_script(setup+['WRITE 4 1 15',f'WAIT_ACCEPT {kind}',
                    'WRITE 4 2 15','POLL 16 2000'],images)
                self.assertEqual(trace['checkpoints'][-1]['irq_status'],0)
                self.assertEqual(len(trace['actions']),kind+1)
                self.assertEqual(len(trace['bursts']),8 if kind==3 else 9)
                self.assertEqual(actual['C'][128:],images['C'][1][128:])
                if kind==4:
                    self.assertEqual(actual['C'][:128],payload['C'][:128])

    def test_20_untrusted_completion_holds_owner_no_rearm(self):
        setup, images, _, _ = fixture()
        trace, actual = run_script(setup+['FAULT 0 1 1','WRITE 12 3 15','WRITE 4 1 15','TICKS 100',
            'CHECKPOINT fault','WRITE 16 2 15','WRITE 4 2 15','WRITE 4 1 15','WRITE 64 7 15',
            'TICKS 100','CHECKPOINT still_fault'],images)
        for label in ('fault','still_fault'):
            row=cp(trace,label)
            self.assertEqual((row['status'],row['error'],row['irq_status']),(9,5,2))
            self.assertTrue(row['owned'])
        self.assertEqual(len(trace['actions']),1)
        self.assertEqual(len(trace['bursts']),1)
        self.assertFalse(trace['bursts'][0]['quiesced'])
        self.assertEqual(actual['C'],images['C'][1])
        # Recovery is a separate MMIO/supervisor handshake, not a proof boolean.
        recovered, _ = run_script(setup+['FAULT 0 1 1','WRITE 4 1 15','TICKS 100',
            'WRITE 4096 2 15','CHECKPOINT denied','FABRIC 1 0 0','TICKS 3',
            'READ 4100','FABRIC 1 1 1','TICKS 3','READ 4100','WRITE 4096 2 15',
            'WRITE 4096 4 15','TICKS 3','CHECKPOINT recovered'],images)
        self.assertTrue(cp(recovered,'denied')['owned'])
        self.assertEqual(cp(recovered,'recovered')['status'],16)
        self.assertFalse(cp(recovered,'recovered')['owned'])
        reads=[x['data'] for x in recovered['mmio'] if not x['write'] and int(x['addr'],16)==4100]
        self.assertEqual(reads,[1,3])

    def test_21_memory_payload_geometry_rejected_independently(self):
        trace, _ = run_script(['MEM_PROBE 0 0 0 0','MEM_PROBE 0 0 136 136',
            'MEM_PROBE 0 1 8 8','MEM_PROBE 0 4088 16 16','MEM_PROBE 0 0 8 4'])
        self.assertTrue(all(r<0 for r in trace['memory_probes']))
        self.assertEqual(trace['bursts'],[])

    def test_22_memory_permissions_and_unmapped_transaction_error(self):
        trace, actual = run_script(['MEM_PROBE 1 4096 8 8','MEM_PROBE 0 8192 8 8'],
                                   {'A':(4096,bytes(range(16)),False)})
        self.assertEqual(actual['A'],bytes(range(16)))
        self.assertTrue(all(r<0 for r in trace['memory_probes']))
        self.assertEqual(len(trace['bursts']),2)

    def test_23_soft_reset_dominates_final_completion(self):
        setup, images, _, _ = fixture()
        trace, _ = run_script(setup+['WRITE 12 3 15','WRITE 4 1 15','WAIT_COMPLETE 4','WRITE 4 2 15'],images)
        final=trace['checkpoints'][-1]
        self.assertEqual((final['status'],final['irq_status'],final['jobs'],final['count']),(16,0,0,0))

    def test_24_four_pinned_ledgers_and_actual_output(self):
        from vp_client import vp_gemm
        for m,n,k,expected in [(1,10,1352,9482),(676,8,9,19295),(32,16,128,3976),(64,64,64,18048)]:
            with self.subTest(shape=(m,n,k)):
                actual, ledger=vp_gemm([[1]*k for _ in range(m)],[[1]*n for _ in range(k)])
                self.assertEqual(actual,[[k]*n for _ in range(m)])
                self.assertEqual(ledger['internal_cycles']+ledger['dma_cycles'],expected)
                self.assertGreater(ledger['start_to_terminal_cycles'],expected)


if __name__=='__main__':
    unittest.main()
