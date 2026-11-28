import copy
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csr_reference import CSRController, Request, Response, Completion, OFFSETS as R, SPEC, p104 as p


class CSRTests(unittest.TestCase):
    def setUp(self):
        self.c = CSRController(dma_regions=((0x100000, 0x800000),))
        self.cfg = p.JobConfig(1, 10, 65, 0x100000, 0x400000, 0x700000)

    def wr(self, name, value, **kw):
        return self.c.cycle(Request(self.c.csr_base + R[name], True, value, **kw))

    def rd(self, name, **kw):
        return self.c.cycle(Request(self.c.csr_base + R[name]), **kw)

    def program(self, cfg=None):
        cfg = cfg or self.cfg
        for name, base in (('A', cfg.a_base), ('B', cfg.b_base), ('C', cfg.c_base)):
            self.assertFalse(self.wr(name + '_LO', base & 0xffffffff).error)
            self.assertFalse(self.wr(name + '_HI', base >> 32).error)
        for name, value in (('M', cfg.m), ('N', cfg.n), ('K', cfg.k)):
            self.assertFalse(self.wr(name, value).error)

    def start(self, cfg=None):
        self.program(cfg)
        self.assertFalse(self.wr('CONTROL', 1).error)
        self.assertEqual(self.c.phase, p.Phase.READ_A)

    def last_write(self):
        while self.c.action_index < len(self.c.actions) - 1:
            self.c.cycle(completion=Completion(self.c.current_action.kind))
        self.assertEqual(self.c.current_action.kind, 'WRITE_C')

    def test_all_reset_values(self):
        for reg in SPEC['registers']:
            with self.subTest(name=reg['name']):
                self.assertEqual(self.rd(reg['name']), Response(reg['reset']))
        self.assertFalse(self.c.irq)

    def test_decode_no_alias_and_ro_writes_have_no_effect(self):
        for addr in (1, 0x64, 0xfc, 0x100, 0x1000):
            before = copy.deepcopy(self.c.__dict__)
            self.assertEqual(self.c.cycle(Request(addr)), Response(error=True))
            self.assertEqual(self.c.__dict__, before)
        for reg in SPEC['registers']:
            if reg['access'] == 'RO':
                self.assertTrue(self.wr(reg['name'], 0).error)
                self.assertEqual(self.rd(reg['name']).rdata, reg['reset'])

    def test_every_partial_strobe_rejected_without_side_effect(self):
        self.assertFalse(self.wr('M', 3).error)
        for strobe in range(15):
            self.assertTrue(self.wr('M', 7, wstrb=strobe).error)
            self.assertEqual(self.rd('M').rdata, 3)
            # A partial command must not start or reset the controller.
            self.assertTrue(self.wr('CONTROL', 1, wstrb=strobe).error)
            self.assertEqual(self.c.phase, p.Phase.IDLE)
        self.assertFalse(self.wr('M', 7).error)
        self.assertEqual(self.c.cycle(Request(R['M'], wstrb=0)).rdata, 7)

    def test_reserved_bits_and_combined_commands(self):
        for name, value in (('CONTROL', 3), ('CONTROL', 4), ('IRQ_ENABLE', 4), ('IRQ_STATUS', 4), ('REJECT_STATUS', 2)):
            before = copy.deepcopy(self.c.__dict__)
            self.assertTrue(self.wr(name, value).error)
            self.assertEqual(self.c.__dict__, before)
        self.assertFalse(self.wr('CONTROL', 0).error)
        self.assertEqual(self.rd('CONTROL').rdata, 0)

    def test_invalid_start_is_bus_success_and_error_event(self):
        self.assertFalse(self.wr('CONTROL', 1).error)
        self.assertEqual(self.rd('ERROR_CODE').rdata, 1)
        self.assertEqual(self.rd('STATUS').rdata, p.STATUS_ERROR)
        self.assertEqual(self.rd('JOB_COUNT').rdata, 0)
        self.assertFalse(self.c.irq)
        self.wr('IRQ_ENABLE', 2)
        self.assertTrue(self.c.irq)
        self.wr('IRQ_STATUS', 1)  # Wrong event acknowledgement does not release ERROR.
        self.assertEqual(self.c.phase, p.Phase.ERROR)
        self.wr('IRQ_STATUS', 2)
        self.assertEqual(self.c.phase, p.Phase.IDLE)
        self.assertEqual(self.rd('ERROR_CODE').rdata, 0)

    def test_snapshot_and_busy_or_terminal_configuration_rejection(self):
        self.start()
        snapshot = self.c._accepted_job
        for phase in ('busy', 'terminal'):
            for name in ('A_LO', 'A_HI', 'M', 'K'):
                self.assertTrue(self.wr(name, 0).error)
            self.assertEqual(self.c._accepted_job, snapshot)
            self.c.run_until_done()
        self.wr('IRQ_STATUS', 1)
        self.assertFalse(self.wr('A_HI', 1).error)

    def test_success_irq_ack_and_second_job(self):
        self.wr('IRQ_ENABLE', 1)
        self.start()
        self.last_write()
        self.assertFalse(self.c.irq)
        self.c.cycle(completion=Completion('WRITE_C'))
        self.assertEqual(self.rd('STATUS').rdata, p.STATUS_DONE)
        self.assertTrue(self.c.irq)
        self.assertEqual(self.rd('ACTION_INDEX').rdata, 16)
        self.assertEqual(self.rd('ACTION_COUNT').rdata, 16)
        self.wr('CONTROL', 1)
        self.assertEqual(self.rd('REJECT_STATUS').rdata, 1)
        self.wr('REJECT_STATUS', 1)
        self.wr('IRQ_STATUS', 1)
        self.assertFalse(self.c.irq)
        self.assertEqual(self.rd('ACTION_COUNT').rdata, 0)
        self.start()
        self.assertEqual(self.rd('JOB_COUNT').rdata, 2)

    def test_w1c_simultaneous_done_is_set_dominant(self):
        self.start()
        self.last_write()
        self.c.cycle(Request(R['IRQ_STATUS'], True, 1), completion=Completion('WRITE_C'))
        self.assertEqual(self.rd('IRQ_STATUS').rdata, 1)
        self.assertEqual(self.c.phase, p.Phase.DONE)

    def test_w1c_simultaneous_error_is_set_dominant(self):
        self.start()
        self.c.cycle(Request(R['IRQ_STATUS'], True, 2), completion=Completion('READ_A', False))
        self.assertEqual(self.rd('IRQ_STATUS').rdata, 2)
        self.assertEqual(self.rd('ERROR_CODE').rdata, 5)
        self.assertEqual(self.c.phase, p.Phase.ERROR)

    def test_start_same_edge_as_final_completion_sees_busy(self):
        self.start()
        self.last_write()
        self.c.cycle(Request(R['CONTROL'], True, 1), completion=Completion('WRITE_C'))
        self.assertEqual(self.rd('REJECT_STATUS').rdata, 1)
        self.assertEqual(self.rd('JOB_COUNT').rdata, 1)
        self.assertEqual(self.c.phase, p.Phase.DONE)

    def test_read_response_is_pre_edge(self):
        self.start()
        self.last_write()
        rsp = self.rd('STATUS', completion=Completion('WRITE_C'))
        self.assertEqual(rsp.rdata, p.STATUS_BUSY)
        self.assertEqual(self.rd('STATUS').rdata, p.STATUS_DONE)

    def test_bus_error_does_not_suppress_completion(self):
        self.start()
        rsp = self.c.cycle(Request(R['ID'], True, 0), completion=Completion('READ_A'))
        self.assertTrue(rsp.error)
        self.assertEqual(self.c.current_action.kind, 'READ_B')

    def test_irq_enable_same_edge_as_error(self):
        self.start()
        self.c.cycle(Request(R['IRQ_ENABLE'], True, 2), completion=Completion('READ_A', False))
        self.assertTrue(self.c.irq)
        self.wr('IRQ_ENABLE', 0)
        self.assertFalse(self.c.irq)
        self.assertEqual(self.rd('IRQ_STATUS').rdata, 2)

    def test_soft_reset_waits_and_suppresses_final_done(self):
        self.start()
        self.wr('CONTROL', 2)
        self.assertEqual(self.rd('STATUS').rdata, p.STATUS_BUSY | p.STATUS_QUIESCE)
        self.assertEqual(self.c.current_action.kind, 'READ_A')
        self.c.cycle(completion=Completion('READ_A', False))
        self.assertEqual(self.rd('STATUS').rdata, p.STATUS_IDLE)
        self.assertEqual(self.rd('IRQ_STATUS').rdata, 0)
        self.start()
        self.last_write()
        self.c.cycle(Request(R['CONTROL'], True, 2), completion=Completion('WRITE_C'))
        self.assertEqual(self.c.phase, p.Phase.IDLE)
        self.assertEqual(self.rd('JOB_COUNT').rdata, 0)
        self.assertFalse(self.c.irq)

    def test_reset_overrides_request_and_completion(self):
        self.start()
        rsp = self.c.cycle(Request(R['CONTROL'], True, 1), completion=Completion('WRONG'), reset=True)
        self.assertEqual(rsp, Response(ready=False))
        self.test_all_reset_values()

    def test_idle_bus_ignores_payload_and_valid_held_reaccepts(self):
        self.assertEqual(self.c.cycle(Request(-1, wdata=-1, valid=False)), Response())
        self.start()
        self.assertFalse(self.wr('CONTROL', 1).error)
        self.assertEqual(self.rd('REJECT_STATUS').rdata, 1)
        self.assertEqual(self.rd('JOB_COUNT').rdata, 1)

    def test_malformed_simulation_input_does_not_mutate(self):
        self.start()
        bad = (Request(-1), Request(0, wdata=1 << 32), Request(0, wstrb=16), Request(0, write=1))
        for req in bad:
            before = copy.deepcopy(self.c.__dict__)
            with self.assertRaises(ValueError):
                self.c.cycle(req, completion=Completion('READ_A'))
            self.assertEqual(self.c.__dict__, before)
        before = copy.deepcopy(self.c.__dict__)
        with self.assertRaises(ValueError):
            self.c.cycle(Request(R['IRQ_ENABLE'], True, 3), completion=Completion('WRITE_C'))
        self.assertEqual(self.c.__dict__, before)

    def test_dma_regions_validate_full_span_and_address_width(self):
        for regions, bits in ((((0x100000, 0x100200), (0x400000, 0x800000)), 32),
                              (((0, 1 << 32),), 32)):
            self.c = CSRController(dma_regions=regions, dma_addr_bits=bits)
            cfg = self.cfg if len(regions) == 2 else replace(self.cfg, a_base=1 << 32)
            self.program(cfg)
            self.assertFalse(self.wr('CONTROL', 1).error)
            self.assertEqual(self.rd('ERROR_CODE').rdata, 9)
            self.assertEqual(self.c.actions, ())
        self.c = CSRController(dma_regions=((1 << 32, (1 << 32) + 0x800000),))
        cfg = replace(self.cfg, a_base=(1 << 32) + 0x100000,
                      b_base=(1 << 32) + 0x400000, c_base=(1 << 32) + 0x700000)
        self.start(cfg)
        self.assertEqual(self.c.current_action.addr, cfg.a_base)

    def test_job_count_wraps_uint32(self):
        self.c.job_count = 0xffffffff
        self.start()
        self.assertEqual(self.rd('JOB_COUNT').rdata, 0)

    def test_nonzero_csr_base_and_bad_platform_parameters(self):
        self.c = CSRController(dma_regions=((0, 1 << 32),), csr_base=0x40001000)
        self.assertEqual(self.rd('ID').rdata, 0x4e505530)
        self.assertTrue(self.c.cycle(Request(0)).error)
        for kw in ({'dma_regions': ()}, {'dma_regions': ((8, 8),)},
                   {'dma_regions': ((0, 1 << 33),), 'dma_addr_bits': 32},
                   {'dma_regions': ((0, 1024),), 'dma_addr_bits': True},
                   {'dma_regions': ((0, 1024),), 'csr_base': 4},
                   {'dma_regions': ((0, 1024),), 'csr_addr_bits': 7}):
            with self.assertRaises(ValueError):
                CSRController(**kw)


if __name__ == '__main__':
    unittest.main()
