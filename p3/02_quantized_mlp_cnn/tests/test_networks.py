from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artifact_io import load_case
from cpu_path import CPUPath
from golden_network import evaluate as golden
from live_network import evaluate, compare, unpack_actual
from network_fixtures import params
from tensor_io import HERE, tensor


class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.cpu = CPUPath()

    @classmethod
    def tearDownClass(cls): cls.cpu.close()

    def test_zero_input_zero_bias_network_uses_actual_engines(self):
        p = copy.deepcopy(params()['mlp'])
        p['bias1']['data'] = [0] * 100; p['bias2']['data'] = [0] * 10
        inp = tensor([1, 784], [0] * 784)
        expected = golden('mlp', p, inp)
        actual, ledger = evaluate('mlp', p, inp, self.cpu)
        self.assertEqual(compare(actual, expected), 10)
        self.assertTrue(all(v == 0 for t in actual.values() for v in t['data']))
        self.assertEqual(actual['argmax']['data'], [0])
        self.assertEqual([x['shape'] for x in ledger], [[1, 100, 784], [1, 10, 100]])

    def test_cpu_second_layer_input_is_actual_relu_not_expected_injection(self):
        model, p, inp, expected = load_case(HERE / 'artifacts', 'mlp_b1')
        wrong_expected = copy.deepcopy(expected); wrong_expected['fc2.input']['data'][0] ^= 1
        actual, ledger = evaluate(model, p, inp, self.cpu)
        self.assertEqual(actual['fc2.input']['data'], actual['fc1.relu']['data'])
        self.assertEqual(compare(actual, expected), 10)
        with self.assertRaises(ValueError): compare(actual, wrong_expected)
        self.assertEqual(len(ledger), 2)

    def test_actual_packed_c_decode_rejects_nonzero_padding(self):
        packed = bytearray(256)
        self.assertEqual(unpack_actual(bytes(packed), 1, 1), [[0]])
        packed[4] = 1
        with self.assertRaises(ValueError): unpack_actual(bytes(packed), 1, 1)

    def test_comparator_checks_intermediate_shape_dtype_and_value(self):
        expected = {'x': tensor([1], [1])}
        for actual in ({'x': tensor([1], [2])}, {'x': tensor([1, 1], [1])}, {'x': tensor([1], [1], 'i32')}, {}):
            with self.assertRaises(ValueError): compare(actual, expected)

    def test_final_logits_are_not_requantized(self):
        for name in ('mlp_b1', 'mlp_b13', 'cnn_b1'):
            model, p, inp, expected = load_case(HERE / 'artifacts', name)
            key = 'fc2.logits' if model == 'mlp' else 'fc.logits'
            self.assertEqual(expected[key]['dtype'], 'i32')
            self.assertGreater(max(abs(v) for v in expected[key]['data']), 127)

    def test_artifact_int8_input_is_not_pixel_converted_twice(self):
        model, p, inp, expected = load_case(HERE / 'artifacts', 'mlp_b1')
        self.assertEqual(golden(model, p, inp)['input'], inp)
        self.assertEqual(expected['input'], inp)
