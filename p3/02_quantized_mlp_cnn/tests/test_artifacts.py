import ast
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artifact_io import integrity, load_case, safe_file
from generate_artifacts import build, generate
from golden_network import evaluate
from model_schema import validate, validate_input
from network_fixtures import PROFILE, params, inputs, stream
from tensor_io import HERE, strict_json, tensor
from verify_firmware_arrays import compile_arrays


class ArtifactTests(unittest.TestCase):
    def test_profile_matches_user_approved_choices(self):
        self.assertEqual(PROFILE['rounding'], 'half_away_from_zero')
        self.assertEqual(PROFILE['scale_mode'], 'per_tensor')
        self.assertEqual(PROFILE['logits'], 'biased_int32_no_requant')
        self.assertEqual(PROFILE['weight_range'], [-127, 127])
        self.assertEqual(PROFILE['prng']['name'], 'LCG32')

    def test_lcg32_matches_p301_high_byte_stream(self):
        sys.path.insert(0, str(HERE.parent / '01_golden_model_vectors'))
        from fixtures import matrices
        a, b = matrices(2, 3, 4, 301)
        expected = [v + 128 for row in a + b for v in row]
        self.assertEqual(stream(301, len(expected)), expected)
        for seed, count in ((True, 1), (-1, 1), (0, -1)):
            with self.assertRaises(ValueError): stream(seed, count)

    def test_every_artifact_byte_reproduces(self):
        self.assertEqual(generate(HERE / 'artifacts', check=True), 57)
        self.assertEqual(set(integrity(HERE / 'artifacts')['cases']), {'mlp_b1', 'mlp_b13', 'cnn_b1'})

    def test_repeat_generation_in_two_owned_temp_directories(self):
        with tempfile.TemporaryDirectory(prefix='npu_p302_') as temp:
            a, b = Path(temp) / 'one', Path(temp) / 'two'
            generate(a); generate(b)
            one = {p.relative_to(a).as_posix(): p.read_bytes() for p in a.rglob('*') if p.is_file()}
            two = {p.relative_to(b).as_posix(): p.read_bytes() for p in b.rglob('*') if p.is_file()}
            self.assertEqual(one, two)

    def test_corrupt_binary_and_metadata_rejected(self):
        with tempfile.TemporaryDirectory(prefix='npu_p302_') as temp:
            root = Path(temp)
            generate(root)
            path = root / 'cases/cnn_b1/expected/pool.bin'
            path.write_bytes(b'\x00' + path.read_bytes()[1:])
            # Ensure a change even if the original first byte was zero.
            path.write_bytes(path.read_bytes() + b'\x00')
            with self.assertRaises(ValueError): integrity(root)
            with self.assertRaises(ValueError): generate(root, check=True)
            generate(root)
            path = root / 'models/mlp.json'; path.write_bytes(path.read_bytes() + b' ')
            with self.assertRaises(ValueError): load_case(root, 'mlp_b1')

    def test_missing_extra_and_readonly_check_behavior(self):
        with tempfile.TemporaryDirectory(prefix='npu_p302_') as temp:
            root = Path(temp)
            missing = root / 'missing'
            with self.assertRaises(ValueError): generate(missing, check=True)
            self.assertFalse(missing.exists())
            (root / 'keep.txt').write_text('keep', encoding='ascii')
            with self.assertRaises(ValueError): generate(root)
            self.assertEqual((root / 'keep.txt').read_text(encoding='ascii'), 'keep')

    def test_strict_json_rejects_floats_and_duplicate_keys(self):
        for data in ('{"a":1,"a":2}', '{"v":NaN}', '{"v":Infinity}', '{"v":1e999}', '{"v":1.0}'):
            with self.assertRaises(ValueError): strict_json(data)

    def test_artifact_paths_and_unknown_cases_rejected(self):
        for name in ('../outside', '/absolute', 'C:/absolute', 'bad\\path'):
            with self.assertRaises(ValueError): safe_file(HERE / 'artifacts', name)
        with self.assertRaises(ValueError): load_case(HERE / 'artifacts', '../mlp_b1')

    def test_all_expected_tensors_match_frozen_golden(self):
        count = 0
        for name in ('mlp_b1', 'mlp_b13', 'cnn_b1'):
            model, p, inp, expected = load_case(HERE / 'artifacts', name)
            self.assertEqual(evaluate(model, p, inp), expected)
            count += len(expected)
        self.assertEqual(count, 33)

    def test_mlp_batch13_distinct_rows_and_first_row_consistency(self):
        p = params()['mlp']; data = inputs()
        one = evaluate('mlp', p, data['mlp_b1']['input'])
        many = evaluate('mlp', p, data['mlp_b13']['input'])
        self.assertEqual(many['fc2.logits']['data'][:10], one['fc2.logits']['data'])
        rows = [tuple(many['input']['data'][i * 784:(i + 1) * 784]) for i in range(13)]
        self.assertEqual(len(set(rows)), 13)

    def test_fixed_coefficients_and_nondegenerate_distribution(self):
        p = params()
        self.assertEqual(p['mlp']['requant1'], {'M0': 1 << 30, 'S': 39})
        self.assertEqual(p['cnn']['requant_conv'], {'M0': 1 << 30, 'S': 37})
        for stats in integrity(HERE / 'artifacts')['distribution'].values():
            self.assertGreater(stats['relu_nonzero'], 0)
            self.assertLess(stats['relu_nonzero'], stats['values'])
            self.assertGreaterEqual(stats['relu_distinct'], 4)
            self.assertLess(stats['quant_at_endpoint'] * 4, stats['values'])

    def test_parameter_schema_bias_weight_scale_and_input_checks(self):
        for field, value in (('weights1', -128), ('bias1', (1 << 30) + 1)):
            p = copy.deepcopy(params()['mlp']); p[field]['data'][0] = value
            with self.assertRaises(ValueError): validate('mlp', p)
        p = copy.deepcopy(params()['mlp']); p['scales']['hidden_output']['num'] = 1
        with self.assertRaises(ValueError): validate('mlp', p)
        with self.assertRaises(ValueError): validate_input('mlp', tensor([2, 784], [0] * 1568))
        with self.assertRaises(ValueError): tensor([1], [True])

    def test_host_c11_arrays_compile_and_match_binary_fnv(self):
        result = compile_arrays(HERE / 'artifacts')
        self.assertEqual(result['status'], 'PASS')
        self.assertFalse(result['riscv_execution'])

    def test_golden_and_cpu_code_have_separate_dependencies(self):
        for file in ('golden_ops.py', 'golden_network.py'):
            text = (HERE / file).read_text(encoding='utf-8')
            tree = ast.parse(text)
            imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            imports |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            self.assertFalse(imports & {'cpu_path', 'live_network', 'installed_bindings', 'controller_reference'})
        cpu = (HERE / 'cpu_ops.c').read_text(encoding='utf-8')
        self.assertNotIn('golden', cpu)
        self.assertNotIn('float ', cpu)
        self.assertNotIn('double ', cpu)

    def test_float_diagnostic_is_separate_from_integer_acceptance(self):
        from float_diagnostics import run
        data = run(HERE / 'artifacts')
        self.assertTrue(data['diagnostic_only'])
        self.assertFalse(data['affects_integer_pass'])
        self.assertFalse(data['classification_accuracy_claim'])
        self.assertNotIn('status', data)
        self.assertEqual(len(data['cases']), 3)
