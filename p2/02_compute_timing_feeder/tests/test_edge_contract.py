import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compute_timing_reference as c


class EdgeContractTests(unittest.TestCase):
    def test_ce_freezes_pending_ram_response_skew_pe_and_accumulator(self):
        wave = c.TileWave(8, 8)
        wave.begin_chunk(bytes([2]*512), bytes([3]*512), 2)
        for phase, repetitions in (('PRIME', 5), ('WAVE', 7)):
            self.assertEqual(wave.phase, phase)
            snapshot = wave.pipeline_state()
            start_cycles = wave.total_cycles
            for _ in range(repetitions):
                edge = wave.step(False)
                self.assertEqual(edge.macs, 0)
                self.assertEqual((edge.reads_a, edge.reads_b), (0, 0))
                self.assertEqual(wave.pipeline_state(), snapshot)
            self.assertEqual(wave.total_cycles, start_cycles + repetitions)
            wave.step()
        # Now MAC and next read have advanced. Freeze a nonempty wavefront too.
        snapshot = wave.pipeline_state()
        for _ in range(11):
            wave.step(False)
            self.assertEqual(wave.pipeline_state(), snapshot)
        while wave.phase == 'WAVE':
            wave.step()
        self.assertEqual(wave.acc, [[12]*8 for _ in range(8)])
        self.assertEqual(wave.chunk_info[0].cycles_stall, 23)
        self.assertEqual(wave.total_cycles, 1 + 1 + 16 + 23)
        self.assertEqual(wave.total_mac, 128)

    def test_wave_done_only_on_last_bottom_right_mac(self):
        wave = c.TileWave(8, 8)
        wave.begin_chunk(bytes([2]*512), bytes([3]*512), 1)
        wave.step()  # SRAM prime
        edges = [wave.step() for _ in range(14)]
        self.assertEqual(wave.phase, 'WAVE')
        self.assertEqual(wave.acc[7][7], 0)
        edges.append(wave.step())
        self.assertEqual(wave.phase, 'CHUNK_DONE')
        self.assertEqual(wave.acc[7][7], 6)
        self.assertEqual(sum(edge.macs for edge in edges), 64)
        self.assertEqual([edge.macs for edge in edges], list(range(1,9)) + list(range(7,0,-1)))
        with self.assertRaises(ValueError):
            wave.step()

    def test_multiple_frozen_edges_per_tick_count_and_result(self):
        a, b = [[1]*65], [[-2, 3] for _ in range(65)]
        stalls = {(0,0): {0: 9, 63: 4, 77: 8}, (0,1): {0: 6, 14: 3}}
        got, cycles, trace = c.run_gemm(a, b, stalls)
        self.assertEqual(got, [[-130, 195]])
        self.assertEqual(cycles, c.expected_cycles(1,2,65,30))
        self.assertEqual([chunk.cycles_stall for chunk in trace], [21,9])

    def test_bounded_skew_registers_and_one_read_per_valid_k(self):
        wave = c.TileWave(8,8)
        wave.begin_chunk(bytes([1]*512), bytes([2]*512), 64)
        while wave.phase in ('PRIME','WAVE'):
            self.assertEqual([len(x) for x in wave.a_skew], list(range(8)))
            self.assertEqual([len(x) for x in wave.b_skew], list(range(8)))
            wave.step()
        self.assertEqual(wave.aram.read_count, 64)
        self.assertEqual(wave.bram.read_count, 64)
        self.assertEqual(wave.acc, [[128]*8 for _ in range(8)])

    def test_invalid_stall_keys_and_durations_are_not_silently_ignored(self):
        for spec in ({(1,0): {0}}, {(0,1): {0}}, {(False,0): {0}},
                     {'0': {0}}, {(0,0): {True}}, {(0,0): {0: True}},
                     {(0,0): {0: 0}}, {(0,0): {0: -1}}, {(0,0): {0: 1.5}}):
            with self.subTest(spec=str(spec)), self.assertRaises(ValueError):
                c.run_gemm([[1]], [[1]], spec)

    def test_invalid_packed_buffers_and_ce_raise_valueerror_before_mutation(self):
        for packed in (None, 512, [0]*512, '0'*512, bytes(511)):
            wave = c.TileWave(1,1)
            before = copy.deepcopy(wave.__dict__)
            with self.assertRaises(ValueError):
                wave.begin_chunk(packed, bytes(512), 1)
            self.assertEqual(wave.__dict__, before)
        wave.begin_chunk(bytes(512), bytes(512), 1)
        before = wave.pipeline_state()
        for ce in (0, 1, None, 'yes'):
            with self.assertRaises(ValueError):
                wave.step(ce)
            self.assertEqual(wave.pipeline_state(), before)

    def test_tile_lifecycle_and_cumulative_k_contract(self):
        wave = c.TileWave(1,1)
        with self.assertRaises(ValueError):
            wave.collect_packed()
        wave.begin_chunk(bytes(512), bytes(512), 1)
        with self.assertRaises(ValueError):
            wave.collect_packed()
        with self.assertRaises(ValueError):
            wave.begin_chunk(bytes(512), bytes(512), 1)
        while wave.phase in ('PRIME','WAVE'):
            wave.step()
        with self.assertRaises(ValueError):  # short chunk is final
            wave.run_chunk(bytes(512), bytes(512), 1)
        wave.collect_packed()
        for op in (wave.collect_packed, lambda: wave.run_chunk(bytes(512), bytes(512), 1)):
            with self.assertRaises(ValueError):
                op()
        full = c.TileWave(1,1)
        for _ in range(64):
            full.run_chunk(bytes(512), bytes(512), 64)
        before = full.pipeline_state()
        with self.assertRaises(ValueError):
            full.run_chunk(bytes(512), bytes(512), 1)
        self.assertEqual(full.pipeline_state(), before)

    def test_cycle_formula_rejects_invalid_stall_count(self):
        for value in (-1, True, 1.5, None):
            with self.assertRaises(ValueError):
                c.expected_cycles(1,1,1,value)

    def test_pack_helper_rejects_bad_origins_and_k(self):
        for m0,n0,k0,k in ((1,0,0,1),(0,1,0,1),(0,0,1,1),(0,0,0,2),(True,0,0,1)):
            with self.assertRaises(ValueError):
                c._pack_chunk([[1]], [[1]], m0,n0,k0,k)


if __name__ == '__main__':
    unittest.main()
