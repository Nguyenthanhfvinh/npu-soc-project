import ast
from dataclasses import replace
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import golden_reference as g
from fixtures import BASES, exact_regions


class GoldenTests(unittest.TestCase):
    def test_hand_dot_products_and_no_fused_postprocessing(self):
        self.assertEqual(g.gemm([[-128]], [[-128]]), [[16384]])
        self.assertEqual(g.gemm([[-128]], [[127]]), [[-16256]])
        self.assertEqual(g.gemm([[1, -2, 3], [-4, 5, -6]],
                                [[7, -8, 9], [10, 11, -12], [-13, 14, 15]]),
                         [[-52, 12, 78], [100, 3, -186]])
        self.assertEqual(g.gemm([[-2]], [[3]]), [[-6]])

    def test_k4096_extremes_exact_int32(self):
        self.assertEqual(g.gemm([[-128] * 4096], [[-128] for _ in range(4096)]), [[67108864]])
        self.assertEqual(g.gemm([[-128] * 4096], [[127] for _ in range(4096)]), [[-66584576]])

    def test_chunk_boundary_cancellation_and_zero(self):
        self.assertEqual(g.gemm([[1] * 65], [[1]] * 64 + [[-64]]), [[0]])
        self.assertEqual(g.gemm([[0, 0], [0, 0]], [[-128, 127], [127, -128]]), [[0, 0], [0, 0]])

    def test_tuple_matrices_and_transpose_identity(self):
        self.assertEqual(g.gemm(((2, -3),), ((4,), (5,))), [[-7]])
        a, b = [[1, -2], [3, 4]], [[5, 6], [-7, 8]]
        transposed = lambda m: list(map(list, zip(*m)))
        self.assertEqual(transposed(g.gemm(a, b)), g.gemm(transposed(b), transposed(a)))

    def test_invalid_matrix_shapes(self):
        for a, b in (([], [[1]]), ([[1]], []), ([[]], [[1]]), ([[1], []], [[1]]),
                     ([[1, 2]], [[1]]), ([1], [[1]]), ([[1]], [1]), ('1', [[1]])):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                g.gemm(a, b)

    def test_non_int8_types_and_values(self):
        class IntSubclass(int):
            pass
        for value in (True, False, 1.0, '1', None, -129, 128, IntSubclass(1)):
            for a, b in (([[value]], [[1]]), ([[1]], [[value]])):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    g.gemm(a, b)
        with self.assertRaises(ValueError):
            g.gemm([[1] * 4097], [[1]] * 4097)

    def test_invalid_dimension_and_padding_arguments(self):
        for args in ((0, 1, 1), (1, True, 1), (1, 1, 4097), (1.0, 1, 1)):
            with self.assertRaises(ValueError):
                g.sizes(*args)
        for padding in (-1, 256, True, 1.5):
            with self.assertRaises(ValueError):
                g.pack_operands([[1]], [[2]], padding=padding)

    def test_scalar_binary_layout_hand_bytes(self):
        pa, pb = g.pack_operands([[-128]], [[127]])
        self.assertEqual(pa, b'\x80' + bytes(511))
        self.assertEqual(pb, b'\x7f' + bytes(511))
        self.assertEqual(g.pack_c([[-16256]], 1, 1, 1), b'\x80\xc0\xff\xff' + bytes(252))
        self.assertEqual(g.logical_i8([[-128, -1, 0, 127]]), b'\x80\xff\x00\x7f')
        self.assertEqual(g.logical_i32([[-1, 0x12345678]]), bytes.fromhex('ffffffff78563412'))

    def test_operand_tile_replication_and_k64_offsets(self):
        a = [[0] * 65 for _ in range(9)]
        b = [[0] * 9 for _ in range(65)]
        a[8][64], b[64][8] = -7, 11
        pa, pb = g.pack_operands(a, b)
        self.assertEqual(len(pa), 4096)
        self.assertEqual({i: v for i, v in enumerate(pa) if v}, {2560: 249, 3584: 249})
        self.assertEqual({i: v for i, v in enumerate(pb) if v}, {1536: 11, 3584: 11})

    def test_dirty_padding_only_changes_invalid_bytes(self):
        pa, pb = g.pack_operands([[-1]], [[2]], padding=0xa5)
        self.assertEqual(pa, b'\xff' + b'\xa5' * 511)
        self.assertEqual(pb, b'\x02' + b'\xa5' * 511)

    def test_output_tile_offsets_and_padding_rejection(self):
        c = [[0] * 9 for _ in range(9)]
        c[8][8] = -1
        packed = g.pack_c(c, 9, 9, 1)
        self.assertEqual(packed[768:772], b'\xff' * 4)
        self.assertEqual(g.unpack_c(packed, 9, 9, 1), c)
        bad = bytearray(packed)
        bad[-1] = 1
        with self.assertRaises(ValueError):
            g.unpack_c(bytes(bad), 9, 9, 1)
        for value in (packed[:-1], bytearray(packed)):
            with self.assertRaises(ValueError):
                g.unpack_c(value, 9, 9, 1)

    def test_output_int32_and_shape_validation(self):
        for value in (True, 1 << 31, -(1 << 31) - 1):
            with self.assertRaises(ValueError):
                g.pack_c([[value]], 1, 1, 1)
        with self.assertRaises(ValueError):
            g.pack_c([[1, 2]], 1, 1, 1)

    def test_request_error_precedence(self):
        job = g.Job(1, 1, 1, *BASES)
        full = ((0, g.U64),)
        self.assertEqual(g.validate_job(replace(job, m=0, a_base=3), full), g.Error.BAD_DIM)
        self.assertEqual(g.validate_job(replace(job, a_base=3, b_base=g.U64 - 8), full), g.Error.BAD_ALIGN)
        self.assertEqual(g.validate_job(replace(job, a_base=g.U64 - 8), full), g.Error.ADDRESS_OVERFLOW)
        self.assertEqual(g.validate_job(replace(job, b_base=job.a_base), full), g.Error.ADDRESS_OVERLAP)
        self.assertEqual(g.validate_job(job, ((0, 1 << 16),)), g.Error.DMA_ADDRESS_RANGE)

    def test_job_action_cap_and_uint64_exclusive_end(self):
        full = ((0, g.U64),)
        job = g.Job(128, 256, 2688, 0x100000, 0x2000000, 0x4000000)
        self.assertEqual(g.sizes(job.m, job.n, job.k)['action_count'], 65536)
        self.assertEqual(g.validate_job(job, full), g.Error.NONE)
        self.assertEqual(g.validate_job(replace(job, k=2689), full), g.Error.BAD_DIM)
        end = g.Job(1, 1, 1, BASES[0], BASES[1], g.U64 - 256)
        self.assertEqual(g.validate_job(end, exact_regions(end)), g.Error.NONE)
        self.assertEqual(g.validate_job(replace(end, c_base=g.U64 - 248), full), g.Error.ADDRESS_OVERFLOW)

    def test_malformed_platform_policy_rejected(self):
        job = g.Job(1, 1, 1, *BASES)
        for regions in (None, [], [(1, 1)], [(0, g.U64 + 1)], [(True, 512)], [(0,)], 'ram'):
            with self.subTest(regions=regions), self.assertRaises(ValueError):
                g.validate_job(job, regions)
        for bits in (True, 0, 65, 1.5):
            with self.assertRaises(ValueError):
                g.validate_job(job, ((0, g.U64),), bits)

    def test_page_edge_burst_plan_hand_checkpoint(self):
        bursts = g.burst_plan(0xff8, 512)
        self.assertEqual([(b['addr'], b['beats']) for b in bursts],
                         [(0xff8, 1), (0x1000, 16), (0x1080, 16), (0x1100, 16), (0x1180, 15)])
        self.assertEqual(g.burst_plan(g.U64 - 8, 8)[0]['addr'], g.U64 - 8)
        for addr, size in ((1, 8), (0, 0), (0, 7), (g.U64 - 8, 16), (True, 8), (0, True)):
            with self.assertRaises(ValueError):
                g.burst_plan(addr, size)

    def test_hand_stage_order_and_wire_encoding(self):
        job = g.Job(1, 1, 65, *BASES)
        actions = g.expected_actions(job, exact_regions(job), job_id=7)
        self.assertEqual([a['kind'] for a in actions],
                         ['READ_A', 'READ_B', 'COMPUTE', 'READ_A', 'READ_B', 'COMPUTE', 'COLLECT', 'WRITE_C'])
        self.assertEqual([a['wire']['k_valid'] for a in actions], [64, 64, 64, 1, 1, 1, 0, 0])
        self.assertEqual([a['wire']['clear_acc'] for a in actions], [True] + [False] * 7)
        self.assertEqual(actions[3]['addr'], BASES[0] + 512)
        self.assertIsNone(actions[6]['chunk'])
        self.assertIsNone(actions[6]['addr'])
        self.assertEqual(actions[6]['wire'], dict(kind=3, job_id=7, tile=0, chunk=0, addr=0,
                         byte_count=256, m_valid=1, n_valid=1, k_valid=0, clear_acc=False, last_k=False))
        with self.assertRaises(ValueError):
            g.expected_actions(replace(job, m=0), ((0, g.U64),))

    def test_golden_has_only_stdlib_dependencies(self):
        tree = ast.parse(Path(g.__file__).read_text(encoding='utf-8'))
        modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        modules |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertEqual(modules, {'dataclasses', 'enum', 'struct'})
