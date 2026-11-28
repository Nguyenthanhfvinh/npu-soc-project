"""INT-01..INT-09: actual installed FSM/CSR/compute/AXI data integration.

Run directly from project root, normally and with -O. No mocks or SKIP gates.
"""
import random
import struct
import unittest

from controller_fsm_live_integration import (
    ControllerFSMLiveIntegration, Controller, CSRController, TileWave,
    DMASession, ImageMemory, Signals, Completion, State, Request, OFFSETS,
    abi, reference,
)
from axi_dma_reference import periodic_stalls, protocol_trace_check
from compute_timing_reference import expected_cycles


def recover_with_pins(live):
    from controller_fsm_reference import IsolationPins
    pins=IsolationPins(live.fsm.inflight.token,True,True,True,True,1,0)
    from dataclasses import replace
    for invalid in (replace(pins,owner_token=None),replace(pins,domain_reset_done=False,read_pending=0),
                    replace(pins,old_responses_blocked=False),replace(pins,isolate_req=False)):
        if live.isolation_edge(invalid):raise ValueError('Invalid platform proof released owner')
    if live.isolation_edge(pins):raise ValueError("Recovery released before two fabric samples")
    live.isolation_edge(replace(pins,fabric_isolated=False))
    if live.isolation_edge(pins):raise ValueError('Interrupted qualification was retained')
    return live.isolation_edge(pins)

class TestControllerFSMLive(unittest.TestCase):
    def make(self, m=1, n=1, k=1, **kwargs):
        a = [[(i*7+q*11)%19-9 for q in range(k)] for i in range(m)]
        b = [[(q*13+j*5)%17-8 for j in range(n)] for q in range(k)]
        live = ControllerFSMLiveIntegration(a, b, dma_regions=((0x100000, 0x800000),), **kwargs)
        self.assertIs(type(live.fsm), Controller)
        self.assertIs(type(live.csr), CSRController)
        self.assertIs(type(live.memory), ImageMemory)
        return live

    def until(self, live, predicate, limit=100000):
        for _ in range(limit):
            if predicate():
                return
            live.step()
        self.fail('live integration did not reach requested boundary')

    def reset_request(self, live):
        return Request(live.csr.csr_base+OFFSETS['CONTROL'], True, abi.CTRL_SOFT_RESET)

    def verify_success(self, live):
        self.assertEqual(live.verify_result(), live.golden)
        self.assertTrue(live.output_valid)
        self.assertEqual(live.fsm.state, State.DONE)
        self.assertEqual(live.csr.phase, abi.Phase.DONE)
        self.assertEqual(live.fsm.index, len(live.expected_plan))
        self.assertEqual(live.read('ACTION_COUNT'), len(live.expected_plan))
        self.assertEqual(len({a.token for a in live.accepted_actions}), len(live.accepted_actions))
        self.assertTrue(all(type(session) is DMASession for session in live.sessions))
        self.assertTrue(all(session.succeeded and session.quiesced for session in live.sessions))
        for session in live.sessions:
            self.assertTrue(protocol_trace_check(session.trace))

    def test_INT_01_fc_live_golden_stage_and_byte_scoreboard(self):
        """INT-01: FC 1x10x1352, actual full tuple/bytes/counts, no fabricated C."""
        live = self.make(1, 10, 1352)
        self.assertEqual(live.run(), live.golden)
        self.verify_success(live)
        self.assertEqual(len(live.accepted_actions), 136)
        self.assertEqual(len(live.sessions), 90)  # 2*(2*22+1)
        self.assertEqual((live.internal_cycles, live.dma_cycles, live.modeled_cycles), (3430, 6052, 9482))
        self.assertEqual(len(live.memory.write_log), 64)
        self.assertEqual(sum(info.useful_macs for info in live.chunk_info), 1*10*1352)

    def test_INT_02_cnn_tails_k_boundary_and_zero_c_padding(self):
        """INT-02: full CNN, M/N/K tails and maximum legal K on real engines."""
        for m, n, k in ((676, 8, 9), (17, 19, 65), (1, 10, 9), (1, 1, 4096)):
            with self.subTest(shape=(m, n, k)):
                live = self.make(m, n, k)
                live.run()
                self.verify_success(live)
                self.assertEqual(live.internal_cycles, expected_cycles(m, n, k))
                self.assertEqual(sum(x.useful_macs for x in live.chunk_info), m*n*k)
                self.assertEqual(sum(cmd.clear_acc for cmd in live.commands), live.shape['output_tiles'])
                packed = live.memory.image('C')
                for tile in range(live.shape['output_tiles']):
                    vals = struct.unpack('<64i', packed[tile*256:(tile+1)*256])
                    mi, ni = divmod(tile, live.shape['n_tiles'])
                    for i in range(8):
                        for j in range(8):
                            if mi*8+i >= m or ni*8+j >= n:
                                self.assertEqual(vals[i*8+j], 0)
                if m == 676:
                    self.assertEqual(len(live.accepted_actions), 425)
                    self.assertEqual((live.internal_cycles, live.dma_cycles, live.modeled_cycles), (4845, 14450, 19295))

    def test_INT_03_stage_stalls_stale_accept_axi_stalls_and_ce_freeze(self):
        """INT-03: acceptance is real, holds/stalls preserve data, no duplicate work."""
        live = self.make(1, 10, 65)
        offer = live.fsm.action()
        for _ in range(12):
            self.assertIsNone(live.step(ready=False).accepted)
            self.assertEqual(live.fsm.action(), offer)
            self.assertEqual(live.sessions, [])
            self.assertEqual(live.memory.read_log, [])
        stale = Completion((offer.token[0]-1, offer.token[1]), offer.kind, True, True)
        edge = live.step(ready=True, completion=stale)
        self.assertEqual(edge.accepted, offer)
        self.assertEqual(live.fsm.inflight, offer)
        self.assertEqual(live.fsm.stale_count, 1)
        self.assertIs(type(live.dma), DMASession)
        self.assertEqual(live.memory.read_log, [])  # no same-edge accept/execute
        self.until(live, lambda: live._active is not None and live._active.kind == 'COMPUTE')
        self.assertIs(type(live.wave), TileWave)
        live.step()  # real PRIME
        snapshot = live.wave.pipeline_state()
        for _ in range(9):
            live.step(ce=False)
            self.assertEqual(live.wave.pipeline_state(), snapshot)
        rng = random.Random(2403)
        def random_pins(current):
            return Signals(**{name: rng.randrange(4) != 0 for name in vars(Signals())})
        live.run(ready_policy=lambda current: current.cycles%5 != 0,
                 pins_policy=random_pins, ce_policy=lambda current: current.cycles%7 != 0)
        self.verify_success(live)
        self.assertGreater(sum(info.cycles_stall for info in live.chunk_info), 8)
        for policy in (
            lambda current: periodic_stalls(current.cycles),
            lambda current: Signals(aw_ready=current.dma.outputs()['W']['valid']) if current.dma is not None else Signals(),
        ):
            other = self.make(1, 10, 65, bases=(0x100ff8, 0x400ff8, 0x700ff8))
            other.run(pins_policy=policy)
            self.verify_success(other)
            self.assertTrue(any(s.bursts[0].beats == 1 for s in other.sessions))

    def test_INT_04_read_response_fault_drains_no_compute_or_commit(self):
        """INT-04: real SLVERR/DECERR -> ABI error 5, no failed input commit."""
        for index, response in ((0, 'SLVERR'), (1, 'DECERR')):
            with self.subTest(index=index, response=response):
                live = self.make(1, 10, 65, dma_faults={index: {'r_error': {(0, 2): response}}})
                live.write('IRQ_ENABLE', abi.IRQ_ERROR)
                self.until(live, lambda: live.fsm.state == State.ERROR)
                session = live.sessions[-1]
                self.assertTrue(session.quiesced)
                self.assertFalse(session.succeeded)
                self.assertEqual(session.bytes_accepted, 128)
                self.assertEqual(len([e for e in session.events if e[0] == 'AR']), 1)
                self.assertEqual(live.read('ERROR_CODE'), 5)
                self.assertTrue(live.irq)
                self.assertTrue(live.fsm.irq)
                self.assertFalse(live.output_valid)
                self.assertIsNone(live.a_spm)
                self.assertIsNone(live.b_spm)
                self.assertFalse(any(a.kind == 'COMPUTE' for a in live.accepted_actions))
                self.assertEqual(live.memory.write_log, [])
                before = len(live.accepted_actions)
                for _ in range(5):
                    live.step()
                self.assertEqual(len(live.accepted_actions), before)

    def test_INT_05_write_response_fault_partial_c_no_done_or_next_tile(self):
        """INT-05: failed real BRESP leaves partial C invalid and stops later tiles."""
        for response in ('SLVERR', 'DECERR'):
            with self.subTest(response=response):
                live = self.make(1, 17, 1, dma_faults={9: {'b_error': {0: response}}})
                live.write('IRQ_ENABLE', abi.IRQ_ERROR | abi.IRQ_DONE)
                self.until(live, lambda: live.fsm.state == State.ERROR)
                self.assertEqual(live.read('ERROR_CODE'), 6)
                self.assertEqual(live.read('IRQ_STATUS'), abi.IRQ_ERROR)
                self.assertEqual(live.fsm.index, 9)
                self.assertEqual(live.read('ACTION_INDEX'), 9)
                self.assertFalse(live.output_valid)
                self.assertEqual(len(live.accepted_actions), 10)
                self.assertEqual(len(live.memory.write_log), 32+16)
                actual = live.memory.image('C')
                self.assertEqual(actual[:256], live.golden[:256])
                self.assertEqual(actual[512:], bytes([0xa5])*256)
                self.assertNotEqual(actual, live.golden)
                self.assertFalse(live.write('CONTROL', abi.CTRL_START).error)
                self.assertEqual(live.read('REJECT_STATUS'), abi.REJECT_BUSY_START)
                self.assertEqual(live.fsm.state, State.ERROR)

    def test_INT_06_soft_reset_offered_and_owned_read_drains_once(self):
        """INT-06: hold offered VALID, then abort a real burst; never new compute."""
        live = self.make(1, 10, 1352)
        live.write('IRQ_ENABLE', 3)
        offer = live.fsm.action()
        live.write('CONTROL', abi.CTRL_SOFT_RESET)
        for _ in range(10):
            self.assertEqual(live.fsm.state, State.QUIESCE)
            self.assertEqual(live.fsm.action(), offer)
            self.assertIsNone(live.step(ready=False).accepted)
            self.assertIsNone(live.dma)
        with self.assertRaises(TimeoutError):
            live.run(ready_policy=lambda current: False, limit=3)
        self.assertEqual(live.fsm.action(), offer)
        self.assertEqual(live.fsm.state, State.QUIESCE)
        self.assertEqual(live.step().accepted, offer)
        session = live.dma
        self.until(live, lambda: live.fsm.state == State.IDLE)
        self.assertTrue(session.abort_requested and session.quiesced)
        self.assertFalse(session.succeeded)
        self.assertEqual(len([e for e in session.events if e[0] == 'AR']), 1)
        self.assertEqual(len(live.accepted_actions), 1)
        self.assertEqual(live.read('IRQ_STATUS'), 0)
        self.assertEqual(live.read('IRQ_ENABLE'), 0)
        self.assertEqual(live.read('JOB_COUNT'), 0)
        self.assertEqual(live.memory.write_log, [])
        for boundary in ('AR', 'R'):
            with self.subTest(boundary=boundary):
                other = self.make(1, 10, 65)
                other.step()  # accept only
                if boundary == 'R':
                    other.step()  # AR, then stall offered response
                pins = Signals(ar_ready=False, r_ready=False)
                other.step(request=self.reset_request(other), pins=pins)
                pending = other.dma
                for _ in range(5):
                    other.step(pins=pins)
                    self.assertEqual(other.fsm.state, State.QUIESCE)
                self.until(other, lambda: other.fsm.state == State.IDLE)
                self.assertTrue(pending.quiesced)
                self.assertEqual(other.read('IRQ_STATUS'), 0)
                self.assertEqual(other.memory.write_log, [])
                self.assertEqual(len(other.accepted_actions), 1)
        # The same FSM must drain the real CE-held compute engine, too.
        compute = self.make(1, 1, 64)
        self.until(compute, lambda: compute._active is not None and compute._active.kind == 'COMPUTE')
        compute.step()  # PRIME
        wave = compute.wave
        snapshot = wave.pipeline_state()
        compute.step(request=self.reset_request(compute), ce=False)
        for _ in range(5):
            compute.step(ce=False)
            self.assertEqual(wave.pipeline_state(), snapshot)
            self.assertEqual(compute.fsm.state, State.QUIESCE)
        self.until(compute, lambda: compute.fsm.state == State.IDLE)
        self.assertEqual(wave.phase, 'CHUNK_DONE')
        self.assertEqual(compute.memory.write_log, [])
        self.assertEqual(compute.read('IRQ_STATUS'), 0)
        stuck = self.make()
        stuck.step()  # accepted READ_A
        stuck.step()  # actual AR accepted, target has not offered R
        owner = stuck.fsm.inflight
        with self.assertRaises(TimeoutError):
            stuck.run(pins_policy=lambda current: Signals(r_offer=False), limit=4)
        self.assertEqual(stuck.fsm.inflight, owner)
        self.assertEqual(stuck.fsm.state, State.RUN)
        self.assertFalse(stuck.dma.complete)
        self.assertFalse(stuck.output_valid)
        stuck.write('CONTROL', abi.CTRL_SOFT_RESET)
        self.until(stuck, lambda: stuck.fsm.state == State.IDLE)

    def test_INT_07_soft_reset_write_aw_w_and_final_b_no_ghost_done(self):
        """INT-07: actual W-before-AW, W stalls and final B drain on reset."""
        for boundary in ('AW', 'W', 'FINAL_B'):
            with self.subTest(boundary=boundary):
                live = self.make(1, 1, 1)
                self.until(live, lambda: live._active is not None and live._active.kind == 'WRITE_C')
                session = live.dma
                if boundary == 'AW':
                    live.step(pins=Signals(aw_ready=False))  # W accepted before AW
                    self.assertEqual(session.bytes_accepted, 8)
                    self.assertEqual(live.memory.write_log, [])
                    hold = Signals(aw_ready=False, w_ready=False)
                elif boundary == 'W':
                    live.step(pins=Signals(w_ready=False))
                    hold = Signals(w_ready=False)
                else:
                    self.until(live, lambda: session.state == 'B' and session.burst_i == 1)
                    hold = Signals(b_offer=False)
                live.step(request=self.reset_request(live), pins=hold)
                for _ in range(7):
                    live.step(pins=hold)
                    self.assertEqual(live.fsm.state, State.QUIESCE)
                    self.assertEqual(live.read('IRQ_STATUS'), 0)
                self.until(live, lambda: live.fsm.state == State.IDLE)
                self.assertTrue(session.abort_requested and session.quiesced)
                self.assertFalse(session.succeeded)
                self.assertFalse(live.output_valid)
                self.assertEqual(live.read('IRQ_STATUS'), 0)
                self.assertEqual(live.read('JOB_COUNT'), 0)
                expected_bursts = 2 if boundary == 'FINAL_B' else 1
                self.assertEqual(len([e for e in session.events if e[0] == 'AW']), expected_bursts)
                self.assertTrue(protocol_trace_check(session.trace))
        collector = self.make()
        self.until(collector, lambda: collector._active is not None and collector._active.kind == 'COLLECT')
        wave = collector.wave
        collector.step(request=self.reset_request(collector))
        self.assertEqual(wave.phase, 'COLLECTED')
        self.assertEqual(len(wave.collector_writes), 32)
        self.assertEqual(collector.fsm.state, State.IDLE)
        self.assertEqual(collector.memory.write_log, [])
        self.assertEqual(collector.read('IRQ_STATUS'), 0)

    def test_INT_08_malformed_rlast_fault_hold_real_dma_and_recovery_gate(self):
        """INT-08: BAD_RLAST cannot be cleared by callback/W1C/reset alone."""
        for injections, reset_pending, reset_before_fault in (
            ({'rlast_override': {(0, 0): True}}, False, False),
            ({'rlast_override': {(0, 15): False}}, True, False),
            ({'r_error': {(0, 0): 'SLVERR'}, 'rlast_override': {(0, 15): False}}, True, False),
            ({'rlast_override': {(0, 15): False}}, True, True),
        ):
            with self.subTest(injections=injections, reset=reset_pending):
                live = self.make(dma_faults={0: injections})
                live.write('IRQ_ENABLE', abi.IRQ_ERROR)
                if reset_before_fault:
                    live.step()
                    live.step()
                    live.step(request=self.reset_request(live), pins=Signals(r_offer=False))
                self.until(live, lambda: live.fsm.state == State.FAULT_HOLD)
                owner = live.fsm.inflight
                session = live.dma
                self.assertIs(type(session), DMASession)
                self.assertTrue(session.complete and session.protocol_fault)
                self.assertFalse(session.quiesced)
                self.assertEqual(live.read('STATUS'), abi.STATUS_BUSY | abi.STATUS_QUIESCE)
                self.assertEqual(live.read('ERROR_CODE'), 5)
                self.assertTrue(live.irq)
                counts = (session.cycles, len(live.memory.read_log), len(live.accepted_actions))
                callback = Completion(owner.token, owner.kind, True, True)
                for _ in range(3):
                    live.step(completion=callback)
                    self.assertEqual(live.fsm.inflight, owner)
                live.write('IRQ_STATUS', abi.IRQ_ERROR)
                live.write('CONTROL', abi.CTRL_START)
                self.assertEqual(live.read('IRQ_STATUS'), abi.IRQ_ERROR)
                self.assertEqual(live.read('REJECT_STATUS'), 1)
                self.assertTrue(live.write('M', 1).error)
                self.assertEqual((session.cycles, len(live.memory.read_log), len(live.accepted_actions)), counts)
                self.assertFalse(live.isolation_edge())
                self.assertEqual(live.fsm.inflight, owner)
                if reset_pending:
                    live.write('CONTROL', abi.CTRL_SOFT_RESET)
                    self.assertEqual(live.fsm.state, State.FAULT_HOLD)
                # Explicit external proof stimulus, NOT fabricated DMA quiescence.
                self.assertTrue(recover_with_pins(live))
                self.assertFalse(session.quiesced)
                self.assertEqual(live.isolation_records[-1][1], owner.token)
                if reset_pending:
                    self.assertEqual(live.fsm.state, State.IDLE)
                    self.assertEqual(live.read('IRQ_ENABLE'), 0)
                    self.assertEqual(live.read('JOB_COUNT'), 0)
                else:
                    self.assertEqual(live.fsm.state, State.ERROR)
                    live.write('IRQ_STATUS', abi.IRQ_ERROR)
                    self.assertEqual(live.fsm.state, State.IDLE)
                    self.assertEqual(live.read('IRQ_ENABLE'), abi.IRQ_ERROR)
                    self.assertEqual(live.read('REJECT_STATUS'), 1)

    def test_INT_09_epochs_irq_w1c_busy_start_and_unproven_completion(self):
        """INT-09: real MMIO edge races, reject/masks, epochs and no forged DONE."""
        for command in ('W1C', 'START', 'STATUS'):
            with self.subTest(command=command):
                live = self.make()
                live.write('IRQ_ENABLE', abi.IRQ_DONE)
                self.until(live, lambda: live.dma is not None and live._active.kind == 'WRITE_C'
                           and live.dma.state == 'B' and live.dma.burst_i == 1)
                owner = live.fsm.inflight
                before = (live.dma.cycles, live.fsm.index, live.read('IRQ_STATUS'))
                with self.assertRaisesRegex(ValueError, 'unproven callback'):
                    live.step(completion=Completion(owner.token, owner.kind, True, True))
                self.assertEqual((live.dma.cycles, live.fsm.index, live.read('IRQ_STATUS')), before)
                if command == 'W1C':
                    request = Request(OFFSETS['IRQ_STATUS'], True, abi.IRQ_DONE)
                elif command == 'START':
                    request = Request(OFFSETS['CONTROL'], True, abi.CTRL_START)
                else:
                    request = Request(OFFSETS['STATUS'])
                edge = live.step(request=request)
                if command == 'STATUS':
                    self.assertEqual(edge.response.rdata, abi.STATUS_BUSY)
                self.verify_success(live)
                self.assertEqual(live.read('IRQ_STATUS'), abi.IRQ_DONE)
                self.assertTrue(live.irq and live.fsm.irq)
                self.assertEqual(live.read('JOB_COUNT'), 1)
                live.write('CONTROL', abi.CTRL_START)  # terminal START rejects too
                live.write('IRQ_STATUS', abi.IRQ_DONE)
                self.assertEqual(live.fsm.state, State.IDLE)
                self.assertEqual(live.read('REJECT_STATUS'), 1)
                self.assertTrue(live.fsm.reject)
                self.assertEqual(live.read('IRQ_ENABLE'), abi.IRQ_DONE)
                self.assertEqual(live.read('JOB_COUNT'), 1)
                live.write('CONTROL', abi.CTRL_START)
                new_offer = live.fsm.action()
                self.assertNotEqual(new_offer.token, owner.token)
                result = live.step(completion=Completion(owner.token, owner.kind, True, True))
                self.assertEqual(result.accepted, new_offer)
                self.assertEqual(live.fsm.inflight, new_offer)
                self.assertEqual(live.fsm.stale_count, 1)
                self.assertEqual(live.memory.read_log, [])
                live.write('REJECT_STATUS', 1)
                self.assertFalse(live.fsm.reject)
                live.run()
                self.verify_success(live)
                self.assertEqual(live.read('JOB_COUNT'), 2)
        # A reset/drain preserves this FSM instance and changes its epoch.
        restarted = self.make()
        first = restarted.step().accepted
        restarted.write('CONTROL', abi.CTRL_SOFT_RESET)
        self.until(restarted, lambda: restarted.fsm.state == State.IDLE)
        same_fsm = restarted.fsm
        restarted.prepare_job([[2]], [[-3]])
        restarted.write('CONTROL', abi.CTRL_START)
        offered = restarted.fsm.action()
        self.assertNotEqual(first.token, offered.token)
        self.assertEqual(first.tuple5(), offered.tuple5())
        stale = Completion(first.token, first.kind, True, True)
        self.assertEqual(restarted.step(completion=stale).accepted, offered)
        self.assertIs(restarted.fsm, same_fsm)
        restarted.run()
        self.verify_success(restarted)
        # Mutation of the live FSM payload is caught before actual DMA traffic.
        mutated = self.make()
        original_action = mutated.fsm.action
        from dataclasses import replace
        mutated.fsm.action = lambda: replace(original_action(), addr=0x100008)
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            mutated.step()
        self.assertEqual(mutated.sessions, [])
        self.assertEqual(mutated.memory.read_log, [])
        self.assertEqual(mutated.memory.write_log, [])
        # Invalid job is rejected by real P2-01 before any sequencer acceptance.
        invalid = self.make(autostart=False)
        invalid.write('M', 0)
        invalid.write('CONTROL', abi.CTRL_START)
        self.assertEqual(invalid.csr.phase, abi.Phase.ERROR)
        self.assertEqual(invalid.read('ERROR_CODE'), 1)
        self.assertEqual(invalid.fsm.state, State.IDLE)
        self.assertEqual(invalid.sessions, [])
        self.assertEqual(invalid.memory.read_log, [])
        invalid.write('CONTROL', abi.CTRL_SOFT_RESET)
        self.assertEqual(invalid.read('IRQ_ENABLE'), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
