from pathlib import Path
import copy
import ctypes
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '01_golden_model_vectors'))
import golden_ops as g
from cpu_path import CPUPath, I32
from model_schema import validate
from network_fixtures import params


class OperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cpu = CPUPath()

    @classmethod
    def tearDownClass(cls):
        cls.cpu.close()

    def test_round_zero_one_and_signed_ties_all_shift_edges(self):
        for s in (31, 32, 61, 62):
            half = 1 << (s - 1)
            pairs = [(0, 0), (1, 0), (-1, 0), (half - 1, 0), (half, 1), (half + 1, 1)]
            if s < 62:
                pairs += [(3 * half - 1, 1), (3 * half, 2), (3 * half + 1, 2)]
            for value, expected in pairs:
                for sign in (1, -1):
                    self.assertEqual(g.round_shift(sign * value, s), sign * expected)
                    self.assertEqual(self.cpu.round_shift(sign * value, s), sign * expected)

    def test_product_domain_boundaries_and_invalid_ties(self):
        for value in (-(1 << 62) + 1, (1 << 62) - 1):
            for s in (31, 62):
                self.assertEqual(self.cpu.round_shift(value, s), g.round_shift(value, s))
        for value in (-(1 << 63), -(1 << 62), 1 << 62, 3 * (1 << 61)):
            for op in (g.round_shift, self.cpu.round_shift):
                with self.assertRaises(ValueError): op(value, 62)

    def test_round_invalid_shift_and_types(self):
        for op in (g.round_shift, self.cpu.round_shift):
            for p, s in ((True, 31), (1.0, 31), (1, True), (1, 30), (1, 63)):
                with self.assertRaises(ValueError): op(p, s)

    def test_sat8_all_boundary_neighbors(self):
        for v, expected in [(-129, -128), (-128, -128), (-127, -127), (0, 0), (126, 126), (127, 127), (128, 127)]:
            self.assertEqual(g.saturate(v), expected)
            self.assertEqual(self.cpu.saturate(v), expected)
        self.assertEqual(self.cpu.saturate(-(1 << 63)), -128)
        self.assertEqual(self.cpu.saturate((1 << 63) - 1), 127)

    def test_requant_asymmetric_saturation_thresholds(self):
        source = [[253, 254, 255, -255, -256, -257]]
        expected = ([[127, 127, 128, -128, -128, -129]], [[127, 127, 127, -128, -128, -128]])
        self.assertEqual(g.requantize(source, 1 << 30, 31), expected)
        self.assertEqual(self.cpu.requantize(source, 1 << 30, 31), expected)

    def test_requant_signs_and_coefficient_extremes(self):
        data = [[-g.SUM_BOUND, -1, 0, 1, g.SUM_BOUND]]
        for mult, shift in ((1 << 30, 31), ((1 << 31) - 1, 31), (1 << 30, 62)):
            self.assertEqual(self.cpu.requantize(data, mult, shift), g.requantize(data, mult, shift))

    def test_requant_invalid_coefficients_and_tensor(self):
        for op in (g.requantize, self.cpu.requantize):
            for m, s in ((0, 31), ((1 << 30) - 1, 31), (1 << 31, 31), (True, 31), (1 << 30, 63)):
                with self.assertRaises(ValueError): op([[1]], m, s)
            for data in ([], [1], [[]], [[0], [1, 2]], [[g.SUM_BOUND + 1]], [[True]]):
                with self.assertRaises(ValueError): op(data, 1 << 30, 31)

    def test_bias_broadcast_zero_and_signed_bounds(self):
        raw, bias = [[1, -2], [3, 4]], [7, -8]
        self.assertEqual(g.bias_add(raw, bias), [[8, -10], [10, -4]])
        self.assertEqual(self.cpu.bias_add(raw, bias), [[8, -10], [10, -4]])
        for sign in (-1, 1):
            r, b = sign * g.RAW_BOUND, sign * (1 << 30)
            self.assertEqual(self.cpu.bias_add([[r]], [b]), [[sign * g.SUM_BOUND]])
            self.assertEqual(g.bias_add([[r]], [b]), [[sign * g.SUM_BOUND]])
        self.assertEqual(self.cpu.bias_add([[0, 0]], [0, 0]), [[0, 0]])

    def test_bias_out_of_profile_does_not_wrap(self):
        for op in (g.bias_add, self.cpu.bias_add):
            for raw, bias in (([[0]], [(1 << 30) + 1]), ([[0]], [-(1 << 30) - 1]),
                              ([[g.RAW_BOUND + 1]], [0]), ([[0]], [True]), ([[1]], [])):
                with self.assertRaises(ValueError): op(raw, bias)

    def test_native_bias_preflight_preserves_output_on_error(self):
        raw = (I32 * 2)(0, 0)
        bias = (I32 * 2)(0, (1 << 30) + 1)
        out = (I32 * 2)(123, 456)
        result = self.cpu.library.npu_bias(raw, 1, 2, bias, out)
        self.assertNotEqual(result, 0)
        self.assertEqual(list(out), [123, 456])

    def test_relu_zero_and_signed_int8(self):
        data = [-128, -1, 0, 1, 127]
        for op in (g.relu, self.cpu.relu):
            self.assertEqual(op(data), [0, 0, 0, 1, 127])
            for bad in (None, [], [128], [True]):
                with self.assertRaises(ValueError): op(bad)

    def test_pixel_adapter_all_uint8_values_and_invalid(self):
        expected = [x // 2 for x in range(256)]
        self.assertEqual(self.cpu.pixels_to_int8(list(range(256))), expected)
        self.assertEqual(g.pixels_to_int8(list(range(256))), expected)
        for op in (g.pixels_to_int8, self.cpu.pixels_to_int8):
            for bad in (None, [-1], [256], [True], [1.0], []):
                with self.assertRaises(ValueError): op(bad)

    def test_im2col_coordinate_order_multichannel_hand_vector(self):
        expected = [[0, 1, 2, 3, 6, 7, 8, 9], [2, 3, 4, 5, 8, 9, 10, 11],
                    [6, 7, 8, 9, 12, 13, 14, 15], [8, 9, 10, 11, 14, 15, 16, 17]]
        for op in (g.im2col, self.cpu.im2col):
            self.assertEqual(op(list(range(18)), 3, 3, 2, 2, 2), expected)

    def test_im2col_invalid_dimensions_and_data(self):
        for op in (g.im2col, self.cpu.im2col):
            for args in (([1], 1, 1, 1, 3, 3), ([1], 0, 1, 1, 1, 1), ([True], 1, 1, 1, 1, 1)):
                with self.assertRaises(ValueError): op(*args)

    def test_weight_mapping_is_not_naive_reshape(self):
        data = list(range(1, 9)) + list(range(-1, -9, -1))
        wanted = [[x, -x] for x in range(1, 9)]
        for op in (g.weights_to_matrix, self.cpu.weights_to_matrix):
            self.assertEqual(op(data, 2, 2, 2, 2), wanted)
            with self.assertRaises(ValueError): op([-128], 1, 1, 1, 1)

    def test_pool_channel_order_ties_and_all_negative(self):
        data = [-5, -9, -1, -8, -3, -7, -2, -6]
        for op in (g.pool2, self.cpu.pool2):
            self.assertEqual(op(data, 2, 2, 2), [-1, -6])
            self.assertEqual(op([7] * 8, 2, 2, 2), [7, 7])
            self.assertEqual(op(list(range(9)), 3, 3, 1), [4])

    def test_pool_bad_shape_rejected(self):
        for op in (g.pool2, self.cpu.pool2):
            for args in (([1], 1, 1, 1), ([1], 2, 2, 1), ([128] * 4, 2, 2, 1)):
                with self.assertRaises(ValueError): op(*args)

    def test_flatten_cpu_copy_preserves_nhwc_sequence(self):
        data = [-128, 127, -3, 4, 11, 12, 13, 14]
        self.assertEqual(self.cpu.copy(data), data)
        self.assertEqual(data, [-128, 127, -3, 4, 11, 12, 13, 14])

    def test_argmax_tie_per_sample_and_int32_extremes(self):
        data = [[5, 5, 4], [-1, -2, -1], [-(1 << 31), (1 << 31) - 1, (1 << 31) - 1]]
        self.assertEqual(g.argmax(data), [0, 0, 1])
        self.assertEqual(self.cpu.argmax(data), [0, 0, 1])
        for op in (g.argmax, self.cpu.argmax):
            for bad in ([], [[]], [[True]], [[1 << 31]]):
                with self.assertRaises(ValueError): op(bad)

    def test_network_weights_restrict_profile_not_core(self):
        p = copy.deepcopy(params()['mlp']); p['weights1']['data'][0] = -128
        with self.assertRaises(ValueError): validate('mlp', p)
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '01_golden_model_vectors'))
        from golden_reference import gemm
        self.assertEqual(gemm([[-128]], [[-128]]), [[16384]])

    def test_profile_raw_extreme_k4096_and_bias(self):
        from golden_reference import gemm
        positive = gemm([[-128] * 4096], [[-127]] * 4096)
        negative = gemm([[-128] * 4096], [[127]] * 4096)
        self.assertEqual((positive[0][0], negative[0][0]), (g.RAW_BOUND, -g.RAW_BOUND))
        for raw, b, endpoint in ((positive, 1 << 30, 127), (negative, -(1 << 30), -128)):
            biased = self.cpu.bias_add(raw, [b])
            self.assertEqual(self.cpu.requantize(biased, 1 << 30, 31)[1], [[endpoint]])

    def test_real_c_backend_records_native_calls(self):
        self.cpu.round_shift(0, 31)
        self.assertGreater(self.cpu.calls['npu_round_shift'], 0)
        self.assertIn('-std=c11', self.cpu.build['flags'])
        self.assertIn('-Werror', self.cpu.build['flags'])
