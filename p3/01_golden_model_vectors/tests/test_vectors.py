from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vector_package as v
from golden_reference import gemm, logical_i8, logical_i32, pack_c, pack_operands, unpack_c


class VectorTests(unittest.TestCase):
    def test_committed_bundle_is_exactly_reproducible(self):
        index = v.generate(v.HERE / 'vectors', check=True)
        self.assertEqual(len(index['cases']), 20)
        self.assertEqual(index['request_cases'], 21)

    def test_two_generations_have_identical_bytes(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            root = Path(temp)
            v.generate(root / 'one')
            v.generate(root / 'two')
            a = {p.relative_to(root / 'one').as_posix(): p.read_bytes() for p in (root / 'one').rglob('*') if p.is_file()}
            b = {p.relative_to(root / 'two').as_posix(): p.read_bytes() for p in (root / 'two').rglob('*') if p.is_file()}
            self.assertEqual(a, b)

    def test_cli_optimized_checks_same_bytes(self):
        p = subprocess.run([sys.executable, '-O', str(v.HERE / 'generate_vectors.py'), '--check'],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_read_only_check_does_not_create_missing_directory(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            missing = Path(temp) / 'missing'
            with self.assertRaises(ValueError):
                v.generate(missing, check=True)
            self.assertFalse(missing.exists())

    def test_corrupted_payload_rejected_by_consumer_and_generator(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            out = Path(temp)
            v.generate(out)
            path = out / 'scalar_negative/c_packed.bin'
            path.write_bytes(b'\x00' + path.read_bytes()[1:])
            with self.assertRaises(ValueError):
                v.read_case(out, 'scalar_negative')
            with self.assertRaises(ValueError):
                v.generate(out, check=True)

    def test_metadata_and_actions_corruption_rejected(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            out = Path(temp)
            v.generate(out)
            path = out / 'scalar_positive/actions.json'
            path.write_bytes(path.read_bytes() + b' ')
            with self.assertRaises(ValueError):
                v.read_case(out, 'scalar_positive')
            v.generate(out)
            path = out / 'scalar_positive/case.json'
            path.write_bytes(path.read_bytes() + b' ')
            with self.assertRaises(ValueError):
                v.read_case(out, 'scalar_positive')

    def test_extra_files_rejected_without_overwriting(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            out = Path(temp)
            (out / 'keep.txt').write_text('keep', encoding='ascii')
            for check in (False, True):
                with self.assertRaises(ValueError):
                    v.generate(out, check=check)
            self.assertEqual((out / 'keep.txt').read_text(encoding='ascii'), 'keep')
            self.assertFalse((out / 'index.json').exists())

    def test_missing_and_truncated_files_rejected(self):
        with tempfile.TemporaryDirectory(prefix='npu_p301_') as temp:
            out = Path(temp)
            v.generate(out)
            (out / 'scalar_positive/a_packed.bin').unlink()
            with self.assertRaises(ValueError):
                v.generate(out, check=True)
            v.generate(out)
            (out / 'scalar_positive/a_packed.bin').write_bytes(b'')
            with self.assertRaises(ValueError):
                v.read_case(out, 'scalar_positive')

    def test_hex_addresses_preserve_above_53bit_and_uint64_end(self):
        for value in (0, 1 << 32, (1 << 53) + 8, (1 << 64) - 8):
            self.assertEqual(v.parse_hex(v.hex_address(value)), value)
        self.assertEqual(v.parse_hex('0x10000000000000000', end=True), 1 << 64)
        for value in (True, 1 << 53, '0x1', '0xFFFFFFFFFFFFFFFF', '0x10000000000000000'):
            with self.assertRaises(ValueError):
                v.parse_hex(value)

    def test_duplicate_keys_and_nonfinite_json_rejected(self):
        for data in ('{"a":1,"a":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":1e999}', '{"x":1.0}'):
            with self.assertRaises(ValueError):
                v.strict_json(data)

    def test_unsafe_vector_name_rejected(self):
        for name in ('../README', '/tmp', 'a/b', '', True):
            with self.assertRaises(ValueError):
                v.read_case(v.HERE / 'vectors', name)

    def test_every_payload_matches_logical_contract(self):
        root = v.HERE / 'vectors'
        index = v.strict_json((root / 'index.json').read_bytes())
        for name in index['cases']:
            with self.subTest(vector=name):
                case, files = v.read_case(root, name)
                job = v.job_import(case['job'])
                self.assertEqual(gemm(case['a'], case['b']), case['expected_c'])
                self.assertEqual(files['a_rowmajor_i8.bin'], logical_i8(case['a']))
                self.assertEqual(files['b_rowmajor_i8.bin'], logical_i8(case['b']))
                self.assertEqual(files['c_rowmajor_i32.bin'], logical_i32(case['expected_c']))
                self.assertEqual((files['a_packed.bin'], files['b_packed.bin']),
                                 pack_operands(case['a'], case['b'], padding=case['padding_byte']))
                self.assertEqual(files['c_packed.bin'], pack_c(case['expected_c'], job.m, job.n, job.k))
                self.assertEqual(unpack_c(files['c_packed.bin'], job.m, job.n, job.k), case['expected_c'])
